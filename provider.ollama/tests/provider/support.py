from __future__ import annotations

import http.client
import importlib.util
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

from branespace.plugin_api.contracts.models.embed_v1 import (
    ModelEmbeddingRequest,
    ModelEmbeddingVectorSpace,
)

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = PLUGIN_ROOT / "plugin.json"
PROVIDER_PATH = PLUGIN_ROOT / "ollama_provider" / "runtime.py"
TRANSPORT_PATH = PLUGIN_ROOT / "ollama_provider" / "transport.py"
TRANSPORT_MODULE_NAME = "ollama_provider.transport"

OLLAMA_PLUGIN_ID = "ai.branespace.provider.ollama"
OLLAMA_PROVIDER_ID = "ai.branespace.provider.ollama.local"
OLLAMA_INFERENCE_PROVIDER_ID = OLLAMA_PROVIDER_ID
OLLAMA_EMBEDDING_PROVIDER_ID = "ai.branespace.provider.ollama.embedding"
OLLAMA_CONNECTION_TYPE_ID = "ai.branespace.provider.ollama.connection.runtime"
OLLAMA_EMBEDDING_MODEL_ID = "qwen3-embedding:0.6b"
OLLAMA_INFERENCE_MODEL_ID = "qwen3:0.6b"
OLLAMA_EMBEDDING_DIMENSIONS = 1_024
OLLAMA_EMBEDDING_PREPROCESSING_ID = "ollama.embedding.utf8_chunks_weighted_l2.v1.ctx8192"
OLLAMA_DEFAULT_BASE_URL = "http://localhost:11434/api"
MODEL_PROVIDER_OPTIONS_SCHEMA_ID = "model.provider_options.v1"
DIGEST_A = "a" * 64
DIGEST_B = "b" * 64


@dataclass(frozen=True)
class ModelProviderOptionsQuery:
    requested_model_id: str | None
    max_options: int
    include_input_support: bool = False


def manifest_mapping() -> dict[str, Any]:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def load_ollama_transport_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location(TRANSPORT_MODULE_NAME, TRANSPORT_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError("unable to load the Ollama transport module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_ollama_provider_module(*, use_process_transport: bool = False) -> ModuleType:
    transport = load_ollama_transport_module()
    spec = importlib.util.spec_from_file_location(
        "branespace_provider_ollama_test_runtime",
        PROVIDER_PATH,
    )
    if spec is None or spec.loader is None:
        raise AssertionError("unable to load the Ollama provider module")
    module = importlib.util.module_from_spec(spec)
    previous_transport = sys.modules.get(TRANSPORT_MODULE_NAME)
    sys.modules[TRANSPORT_MODULE_NAME] = transport
    try:
        spec.loader.exec_module(module)
    finally:
        if previous_transport is None:
            sys.modules.pop(TRANSPORT_MODULE_NAME, None)
        else:
            sys.modules[TRANSPORT_MODULE_NAME] = previous_transport
    if not use_process_transport:
        _install_in_process_transport(module, transport)
    return module


def _install_in_process_transport(module: ModuleType, transport: ModuleType) -> None:
    class RejectRedirects(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, request, file_pointer, code, message, headers, new_url):
            del request, code, message, headers, new_url
            file_pointer.close()
            raise module.OllamaProviderRuntimeError("provider HTTP failure")

    def run(request, *, timeout, on_chunk=None, max_input_bytes=None):
        try:
            opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({}),
                RejectRedirects(),
            )
            with opener.open(request, timeout=timeout) as response:
                body = module._read_ollama_response_body(response)
                if on_chunk is not None:
                    on_chunk(body)
                return body
        except module.OllamaProviderRuntimeError as exc:
            raise transport.OllamaHttpTransportError(str(exc)) from None
        except TimeoutError as exc:
            raise transport.OllamaHttpTransportError("provider timeout") from exc
        except urllib.error.HTTPError as exc:
            try:
                if 400 <= exc.code < 600:
                    raise transport.OllamaHttpErrorResponse("provider HTTP failure") from None
                raise transport.OllamaHttpTransportError("provider HTTP failure") from None
            finally:
                exc.close()
        except urllib.error.URLError as exc:
            message = (
                "provider timeout"
                if isinstance(exc.reason, TimeoutError)
                else "provider network failure"
            )
            raise transport.OllamaHttpTransportError(message) from exc
        except (http.client.HTTPException, OSError) as exc:
            raise transport.OllamaHttpTransportError("provider network failure") from exc

    module._RejectOllamaRedirects = RejectRedirects
    module._run_ollama_http_transport_process = run


def required_provider_callable(provider: ModuleType, name: str):
    candidate = getattr(provider, name, None)
    if not callable(candidate):
        raise AssertionError(f"Ollama provider must define callable {name}")
    return candidate


def only_call(calls: list[dict[str, Any]], provider_id: str) -> dict[str, Any]:
    matches = [call for call in calls if call.get("provider_id") == provider_id]
    if len(matches) != 1:
        raise AssertionError(f"expected one registration for {provider_id}, got {len(matches)}")
    return matches[0]


def assert_options_envelope(
    testcase: unittest.TestCase,
    *,
    envelope: object,
    provider_id: str,
    capability_name: str,
) -> None:
    testcase.assertIs(type(envelope), dict)
    if type(envelope) is not dict:
        return
    testcase.assertEqual(envelope.get("schema_id"), MODEL_PROVIDER_OPTIONS_SCHEMA_ID)
    testcase.assertEqual(envelope.get("provider_id"), provider_id)
    testcase.assertEqual(envelope.get("capability_name"), capability_name)
    testcase.assertIs(type(envelope.get("options")), tuple)


class RecordingRegistrationContext:
    def __init__(self) -> None:
        self.capability_calls: list[dict[str, Any]] = []
        self.contract_calls: list[dict[str, Any]] = []
        self.inference_authority_calls: list[dict[str, Any]] = []
        self.embedding_authority_calls: list[dict[str, Any]] = []
        self.options_calls: list[dict[str, Any]] = []
        self.tool_compatibilities: list[object] = []

    def declare_model_tool_contract_compatibility(self, *, facet) -> None:
        self.tool_compatibilities.append(facet)

    def provide_capability(self, **kwargs) -> None:
        self.capability_calls.append(dict(kwargs))

    def declare_provider_contract(self, **kwargs) -> None:
        self.contract_calls.append(dict(kwargs))

    def declare_model_inference_authority(self, **kwargs) -> None:
        self.inference_authority_calls.append(dict(kwargs))

    def declare_model_embedding_authority(self, **kwargs) -> None:
        self.embedding_authority_calls.append(dict(kwargs))

    def declare_model_provider_options(self, **kwargs) -> None:
        self.options_calls.append(dict(kwargs))


class FakeModelInferRequest:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload


class FakeRuntimeConnection:
    def __init__(self, settings: Mapping[str, object]) -> None:
        self.settings = settings


class FakeOllamaContext:
    activity_available = False

    def __init__(self, *, settings: Mapping[str, object]) -> None:
        self.connection = FakeRuntimeConnection(settings)
        self.requested_connection_type_ids: list[str] = []

    def require_default_connection(self, connection_type_id: str) -> FakeRuntimeConnection:
        self.requested_connection_type_ids.append(connection_type_id)
        if connection_type_id != OLLAMA_CONNECTION_TYPE_ID:
            raise AssertionError(f"unexpected connection type id: {connection_type_id}")
        return self.connection


class FakeOptionsContext:
    def __init__(self, *, settings: Mapping[str, object]) -> None:
        self.settings = settings
        self.require_calls = 0

    def require_bound_connection_settings(self) -> Mapping[str, object]:
        self.require_calls += 1
        return self.settings


class FakeEmbeddingInvocationContext:
    def __init__(
        self,
        *,
        settings: Mapping[str, object],
        vector_space: ModelEmbeddingVectorSpace,
    ) -> None:
        self.connection = SimpleNamespace(settings=settings)
        self.operation_binding_context = SimpleNamespace(vector_space=vector_space)
        self.requested_connection_type_ids: list[str] = []

    def require_default_connection(self, connection_type_id: str):
        self.requested_connection_type_ids.append(connection_type_id)
        if connection_type_id != OLLAMA_CONNECTION_TYPE_ID:
            raise AssertionError(f"unexpected connection type id: {connection_type_id}")
        return self.connection


class FakeHTTPResponse:
    def __init__(self, payload: Mapping[str, object] | bytes) -> None:
        self._body = (
            payload
            if isinstance(payload, bytes)
            else json.dumps(payload, allow_nan=True).encode("utf-8")
        )

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        del exc_type, exc, traceback
        return False

    def read(self, amount: int = -1) -> bytes:
        return self._body if amount < 0 else self._body[:amount]


class RecordingOllamaHTTP:
    def __init__(
        self,
        response: dict[str, object] | bytes,
        *,
        show_response: dict[str, object] | None = None,
        tags_response: dict[str, object] | None = None,
    ) -> None:
        self._response = response
        self._show_response = show_response or {
            "capabilities": ["completion"],
            "model_info": {},
        }
        self._tags_response = tags_response or {
            "models": [
                {
                    "name": "llama3.2:test",
                    "model": "llama3.2:test",
                    "digest": DIGEST_A,
                }
            ]
        }
        self.calls: list[dict[str, object]] = []

    def __call__(self, request, *, timeout: int):
        body = None if request.data is None else json.loads(request.data.decode("utf-8"))
        headers = {key.lower(): value for key, value in request.header_items()}
        self.calls.append(
            {
                "url": request.full_url,
                "method": request.get_method(),
                "timeout": timeout,
                "headers": headers,
                "body": body,
            }
        )
        if request.full_url.endswith("/tags"):
            response = self._tags_response
        elif request.full_url.endswith("/show"):
            response = self._show_response
        else:
            response = self._response
        return FakeHTTPResponse(response)


class RecordingOllamaOpener:
    def __init__(self, http: RecordingOllamaHTTP) -> None:
        self._http = http

    def open(self, request, *, timeout: int):
        return self._http(request, timeout=timeout)


class RedirectResponse:
    def __init__(self) -> None:
        self.closed = False

    def close(self) -> None:
        self.closed = True


class SizedOllamaHTTPResponse:
    def __init__(self, body: bytes, *, headers: dict[str, str]) -> None:
        self._body = body
        self.headers = headers
        self.read_amounts: list[int] = []

    def read(self, amount: int) -> bytes:
        self.read_amounts.append(amount)
        return self._body[:amount]


class ClosableOllamaHTTPResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback) -> bool:
        del exc_type, exc, traceback
        self.close()
        return False

    def close(self) -> None:
        self.closed = True

    def read(self, amount: int) -> bytes:
        return self._body[:amount]


class StaticOllamaOpener:
    def __init__(self, response: ClosableOllamaHTTPResponse) -> None:
        self._response = response

    def open(self, request, *, timeout: int):
        del request, timeout
        return self._response


class RaisingOllamaOpener:
    def __init__(self, error: Exception) -> None:
        self._error = error

    def open(self, request, *, timeout: int):
        del request, timeout
        raise self._error


class TrackingOllamaHTTPError(urllib.error.HTTPError):
    def __init__(self, sentinel: str = "provider body marker") -> None:
        super().__init__(
            "http://127.0.0.1:11434/api/generate",
            500,
            sentinel,
            {},
            None,
        )
        self.was_closed = False

    def close(self) -> None:
        self.was_closed = True
        super().close()


class RecordingJSONServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, response_body: bytes) -> None:
        self.response_body = response_body
        self.request_bodies: list[bytes] = []
        super().__init__(("127.0.0.1", 0), RecordingJSONHandler)

    @property
    def url(self) -> str:
        host, port = self.server_address
        return f"http://{host}:{port}"


class RecordingJSONHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        content_length = int(self.headers.get("Content-Length", "0"))
        self.server.request_bodies.append(self.rfile.read(content_length))
        response_body = self.server.response_body
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(response_body)))
        self.end_headers()
        self.wfile.write(response_body)

    def log_message(self, format, *args) -> None:
        del format, args


@contextmanager
def running_json_server(response: dict[str, object]):
    try:
        server = RecordingJSONServer(json.dumps(response, separators=(",", ":")).encode())
    except PermissionError as exc:
        raise unittest.SkipTest("loopback sockets are unavailable") from exc
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def tag_model(model_id: str, digest: str) -> dict[str, object]:
    return {
        "name": model_id,
        "model": model_id,
        "modified_at": "2026-07-18T00:00:00Z",
        "size": 1,
        "digest": digest,
        "details": {},
    }


def show_model(
    *,
    capabilities: list[object],
    dimensions: int | None = None,
    context_length: int = 8192,
) -> dict[str, object]:
    architecture = "qwen3"
    model_info: dict[str, object] = {"general.architecture": architecture}
    model_info[f"{architecture}.context_length"] = context_length
    if dimensions is not None:
        model_info[f"{architecture}.embedding_length"] = dimensions
    return {
        "capabilities": capabilities,
        "model_info": model_info,
        "details": {},
    }


class RouteOllamaHTTP:
    def __init__(
        self,
        *,
        tags_response: Mapping[str, object] | None = None,
        show_responses: Mapping[str, Mapping[str, object]] | None = None,
        default_show_response: Mapping[str, object] | None = None,
        embed_response: Mapping[str, object] | None = None,
        maximum_show_calls: int | None = None,
    ) -> None:
        self.tags_response = tags_response or {"models": []}
        self.show_responses = dict(show_responses or {})
        self.default_show_response = default_show_response
        self.embed_response = embed_response
        self.maximum_show_calls = maximum_show_calls
        self.calls: list[dict[str, Any]] = []
        self._show_call_count = 0

    def open(self, request, *, timeout: int):
        body = None if request.data is None else json.loads(request.data.decode("utf-8"))
        self.calls.append(
            {
                "url": request.full_url,
                "method": request.get_method(),
                "timeout": timeout,
                "body": body,
            }
        )
        if request.full_url.endswith("/tags"):
            if request.get_method() != "GET" or body is not None:
                raise AssertionError("/api/tags must use GET without a body")
            return FakeHTTPResponse(self.tags_response)
        if request.full_url.endswith("/show"):
            if request.get_method() != "POST" or type(body) is not dict:
                raise AssertionError("/api/show must use POST JSON")
            self._show_call_count += 1
            if (
                self.maximum_show_calls is not None
                and self._show_call_count > self.maximum_show_calls
            ):
                raise AssertionError("Ollama catalog inspection exceeded its bound")
            model_id = body.get("model")
            if type(model_id) is not str:
                raise AssertionError("/api/show requires an exact model id")
            response = self.show_responses.get(model_id, self.default_show_response)
            if response is None:
                raise urllib.error.HTTPError(request.full_url, 404, "missing", {}, None)
            return FakeHTTPResponse(response)
        if request.full_url.endswith("/embed"):
            if request.get_method() != "POST" or type(body) is not dict:
                raise AssertionError("/api/embed must use POST JSON")
            if self.embed_response is None:
                raise AssertionError("unexpected /api/embed call")
            return FakeHTTPResponse(self.embed_response)
        raise AssertionError(f"unexpected Ollama endpoint: {request.full_url}")


class SequencedTagsOllamaHTTP(RouteOllamaHTTP):
    def __init__(
        self,
        *,
        tag_responses: tuple[Mapping[str, object], ...],
        show_responses: Mapping[str, Mapping[str, object]],
    ) -> None:
        if not tag_responses:
            raise ValueError("at least one tags response is required")
        super().__init__(tags_response=tag_responses[0], show_responses=show_responses)
        self._tag_responses = tag_responses
        self._tag_response_index = 0

    def open(self, request, *, timeout: int):
        if request.full_url.endswith("/tags"):
            index = min(self._tag_response_index, len(self._tag_responses) - 1)
            self.tags_response = self._tag_responses[index]
            self._tag_response_index += 1
        return super().open(request, timeout=timeout)


class FailOnOpenOllamaHTTP:
    def __init__(self) -> None:
        self.calls = 0

    def open(self, request, *, timeout: int):
        del request, timeout
        self.calls += 1
        raise AssertionError("invalid loopback settings must fail before HTTP")


def model_request_payload(
    input_text: tuple[str, ...],
    model_id: str,
    max_output_tokens: int | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "schema_version": 1,
        "input": [{"type": "text", "text": text} for text in input_text],
        "model": {"requested_model_id": model_id},
        "metadata": {},
    }
    if max_output_tokens is not None:
        payload["generation"] = {"max_output_tokens": max_output_tokens}
    return payload


def resolved_target(*, digest: str = DIGEST_A, dimensions: int) -> dict[str, object]:
    return {
        "revision_kind": "immutable",
        "revision_id": f"sha256:{digest}",
        "dimensions": dimensions,
        "query_preprocessing_id": OLLAMA_EMBEDDING_PREPROCESSING_ID,
        "document_preprocessing_id": OLLAMA_EMBEDDING_PREPROCESSING_ID,
        "normalization": "unit_l2",
    }


def vector_space(
    *,
    digest: str = DIGEST_A,
    dimensions: int = OLLAMA_EMBEDDING_DIMENSIONS,
    model_id: str = OLLAMA_EMBEDDING_MODEL_ID,
) -> ModelEmbeddingVectorSpace:
    return ModelEmbeddingVectorSpace.from_parts(
        provider_id=OLLAMA_EMBEDDING_PROVIDER_ID,
        provider_plugin_id=OLLAMA_PLUGIN_ID,
        provider_artifact_digest="sha256:" + "c" * 64,
        model_id=model_id,
        **resolved_target(digest=digest, dimensions=dimensions),
    )


def embedding_request(
    *texts: str,
    model_id: str = OLLAMA_EMBEDDING_MODEL_ID,
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": text} for text in texts],
        "purpose": "retrieval_document",
        "model": {"requested_model_id": model_id},
        "metadata": {},
    }


def unit_vector(dimensions: int, *, hot_index: int = 0) -> list[float]:
    values = [0.0] * dimensions
    values[hot_index] = 1.0
    return values


def embedding_provider_response(
    vectors: list[object],
    *,
    model_id: str = OLLAMA_EMBEDDING_MODEL_ID,
) -> dict[str, object]:
    return {
        "model": model_id,
        "embeddings": vectors,
        "total_duration": 1,
        "load_duration": 1,
        "prompt_eval_count": 1,
    }


def translate_embedding(
    provider: ModuleType,
    *,
    response: Mapping[str, object],
    texts: tuple[str, ...],
) -> Mapping[str, object]:
    return provider._model_embedding_response_from_ollama_response(
        response,
        model_request=ModelEmbeddingRequest.from_payload(embedding_request(*texts)),
        vector_space=vector_space(),
    )


def assert_sanitized_translation_failure(
    testcase: unittest.TestCase,
    *,
    provider: ModuleType,
    response: Mapping[str, object],
    texts: tuple[str, ...],
) -> None:
    with testcase.assertRaises(provider.OllamaProviderRuntimeError) as raised:
        translate_embedding(provider, response=response, texts=texts)
    testcase.assertNotIn("provider body sentinel", str(raised.exception))
    testcase.assertLessEqual(len(str(raised.exception)), 128)
