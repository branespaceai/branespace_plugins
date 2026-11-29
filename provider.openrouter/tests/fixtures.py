"""Synthetic values shaped like OpenRouter's documented API; nothing reaches the service."""

import base64
import hashlib
import json
from contextlib import ExitStack, contextmanager
from types import SimpleNamespace
from unittest.mock import Mock, patch

from openrouter_provider import api, transport

MODEL = "example-author/example-model-7b"
CANONICAL = "example-author/example-model-7b-20261101"
KEY = "synthetic-openrouter-key-not-real"
PRIVATE = "synthetic-private-marker"
MODEL_URL = api.MODEL_URL_PREFIX + MODEL
ATTRIBUTION_HEADERS = (
    "http-referer",
    "x-title",
    "x-openrouter-title",
    "x-openrouter-categories",
)


def request(**changes):
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": "before"}, {"type": "text", "text": "after"}],
        "model": {"requested_model_id": MODEL},
        "generation": {"max_output_tokens": 73},
    } | changes


def structured_request():
    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {"decision": {"type": "string", "enum": ["keep", "discard"]}},
        "required": ["decision"],
    }
    return request(
        result_schema={
            "schema_language": "model.result_schema.v1",
            "schema_canonical_json": json.dumps(schema, sort_keys=True, separators=(",", ":")),
            "max_result_bytes": 256,
        }
    )


def artifact(media_type="image/png"):
    # Fixed valid one-pixel PNG. Contract validation proves the content hash;
    # the provider receives the exact admitted bytes without local reads.
    content = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aGt8AAAAASUVORK5CYII="
    )
    return {
        "type": "artifact",
        "artifact_id": "11111111-1111-4111-8111-111111111111",
        "artifact_version_id": "22222222-2222-4222-8222-222222222222",
        "content_object_id": hashlib.sha256(content).hexdigest(),
        "display_name": "private-local-name.png",
        "media_type": media_type,
        "size_bytes": len(content),
        "encoding": "base64",
        "data": base64.b64encode(content).decode(),
    }


def vision_request():
    payload = request()
    payload["input"].insert(1, artifact())
    return payload


def card(**changes):
    return {
        "id": MODEL,
        "canonical_slug": CANONICAL,
        "name": "Example Model 7B",
        "created": 1764000000,
        "description": "Synthetic catalogue entry.",
        "context_length": 131072,
        "architecture": {
            "modality": "text+image->text",
            "input_modalities": ["text", "image"],
            "output_modalities": ["text"],
            "tokenizer": "Other",
            "instruct_type": None,
        },
        "pricing": {"prompt": "0.0000001", "completion": "0.0000002"},
        "top_provider": {
            "context_length": 131072,
            "max_completion_tokens": 8192,
            "is_moderated": False,
        },
        "per_request_limits": None,
        "supported_parameters": ["max_tokens", "max_completion_tokens", "reasoning"],
        "default_parameters": {},
        "supported_voices": None,
        "endpoints": ["/api/v1/chat/completions", "/api/v1/responses"],
        "links": {"details": "/api/v1/models/example-author/example-model-7b/endpoints"},
        "reasoning": {
            "mandatory": False,
            "default_enabled": False,
            "default_effort": None,
            "supported_efforts": ["high", "medium", "low"],
            "supports_max_tokens": False,
        },
    } | changes


def text_only_card(**changes):
    value = card(**changes)
    value["architecture"] = value["architecture"] | {
        "modality": "text->text",
        "input_modalities": ["text"],
    }
    return value


def completion(text="answer", reason="stop", *, model=MODEL, **message):
    return {
        "id": "gen-synthetic",
        "object": "chat.completion",
        "created": 1764000000,
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text} | message,
                "finish_reason": reason,
                "native_finish_reason": reason,
            }
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16},
    }


def connection(**settings):
    return SimpleNamespace(
        settings=settings,
        connection_id="connection-1",
        require_secret=Mock(return_value=SimpleNamespace(reveal=lambda: KEY)),
    )


def context(bound=None):
    bound = bound or connection()
    return SimpleNamespace(
        require_default_connection=Mock(return_value=bound),
        require_bound_connection=Mock(return_value=bound),
        record_native_stats=Mock(),
    )


class FakeTransport:
    """Stands in for the HTTP child; answers by exact URL and records each request."""

    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def __call__(self, request, *, timeout, max_response_bytes):
        body = None if request.data is None else json.loads(request.data)
        headers = {name.lower(): value for name, value in request.header_items()}
        self.calls.append(
            SimpleNamespace(
                method=request.get_method(),
                url=request.full_url,
                headers=headers,
                body=body,
                timeout=timeout,
                max_response_bytes=max_response_bytes,
            )
        )
        answer = self.routes[request.full_url]
        if callable(answer):
            answer = answer(body)
        if isinstance(answer, BaseException):
            raise answer
        return answer if isinstance(answer, bytes) else json.dumps(answer).encode()

    def urls(self):
        return [call.url for call in self.calls]


@contextmanager
def fake_transport(routes):
    fake = FakeTransport(routes)
    with patch.object(api, "run_openrouter_http_transport_process", new=fake):
        yield fake


def routes(model_card=None, answer=None):
    return {
        MODEL_URL: {"data": card() if model_card is None else model_card},
        api.CHAT_URL: completion() if answer is None else answer,
    }


@contextmanager
def loopback_pins(origin):
    """Point every fixed destination at a disposable local server for one test.

    The child program's own copies are rewritten too, so the real child still
    checks an exact allowlist; only this test's loopback origin is admitted.
    """
    program = transport._HTTP_TRANSPORT_CHILD_PROGRAM
    pins = {
        api.CHAT_URL: origin + "/api/v1/chat/completions",
        api.CATALOG_URL: origin + "/api/v1/models/user?limit=256",
        api.MODEL_URL_PREFIX: origin + "/api/v1/model/",
    }
    for remote, local in pins.items():
        if program.count(repr(remote)) != 1:
            raise AssertionError("child destination pin changed unexpectedly")
        program = program.replace(repr(remote), repr(local))
    chat, listing, model = (pins[api.CHAT_URL], pins[api.CATALOG_URL], pins[api.MODEL_URL_PREFIX])
    with ExitStack() as stack:
        stack.enter_context(patch.object(api, "CHAT_URL", chat))
        stack.enter_context(patch.object(api, "CATALOG_URL", listing))
        stack.enter_context(patch.object(api, "MODEL_URL_PREFIX", model))
        stack.enter_context(patch.object(transport, "_POST_URLS", frozenset((chat,))))
        stack.enter_context(patch.object(transport, "_GET_URLS", frozenset((listing,))))
        stack.enter_context(patch.object(transport, "_MODEL_URL_PREFIX", model))
        stack.enter_context(patch.object(transport, "_HTTP_TRANSPORT_CHILD_PROGRAM", program))
        yield pins


LOOPBACK_GUARD = r"""
import sys
def test_loopback_only(event, args):
    if event == "socket.getaddrinfo" and args[0] not in ("127.0.0.1", "::1"):
        raise RuntimeError("test permits only loopback")
    if event == "socket.connect" and args[1][0] not in ("127.0.0.1", "::1"):
        raise RuntimeError("test permits only loopback")
sys.addaudithook(test_loopback_only)
"""
