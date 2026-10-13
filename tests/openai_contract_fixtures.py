from __future__ import annotations

import base64
import hashlib
import json
from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any

from branespace.plugin_api.contracts.models.embed_v1 import (
    ModelEmbeddingRequest,
    ModelEmbeddingVectorSpace,
)

import openai_provider

OPENAI_PLUGIN_ID = "ai.branespace.provider.openai"
OPENAI_INFERENCE_PROVIDER_ID = "ai.branespace.provider.openai.default"
OPENAI_EMBEDDING_PROVIDER_ID = "ai.branespace.provider.openai.embedding"
OPENAI_IMAGE_GENERATION_PROVIDER_ID = "ai.branespace.provider.openai.image_generation"
OPENAI_WEB_SEARCH_PROVIDER_ID = "ai.branespace.provider.openai.web_search"
OPENAI_CONNECTION_TYPE_ID = "ai.branespace.provider.openai.connection.account"
OPENAI_EMBEDDING_SMALL = "text-embedding-3-small"
OPENAI_EMBEDDING_LARGE = "text-embedding-3-large"
OPENAI_EMBEDDING_DIMENSIONS = {
    OPENAI_EMBEDDING_SMALL: 1_536,
    OPENAI_EMBEDDING_LARGE: 3_072,
}
NON_SECRET_TEST_VALUE = "not-a-real-credential"


def model_request(
    text: str = "hello openai",
    *,
    model_id: str = "gpt-5.5",
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": text}],
        "generation": {"max_output_tokens": 64},
        "model": {"requested_model_id": model_id},
        "metadata": {},
    }


def contextual_artifact_block(
    *,
    content: bytes,
    artifact_id: str,
    version_id: str,
    display_name: str,
    media_type: str,
) -> dict[str, object]:
    return {
        "type": "artifact",
        "artifact_id": artifact_id,
        "artifact_version_id": version_id,
        "content_object_id": hashlib.sha256(content).hexdigest(),
        "display_name": display_name,
        "media_type": media_type,
        "size_bytes": len(content),
        "encoding": "base64",
        "data": base64.b64encode(content).decode("ascii"),
    }


def contextual_request(
    *,
    image: bytes,
    document: bytes,
    model_id: str = "gpt-5.6",
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "input": [
            {"type": "text", "text": "Use both selected attachments."},
            contextual_artifact_block(
                content=image,
                artifact_id="11111111-1111-4111-8111-111111111111",
                version_id="22222222-2222-4222-8222-222222222222",
                display_name="image.png",
                media_type="image/png",
            ),
            contextual_artifact_block(
                content=document,
                artifact_id="33333333-3333-4333-8333-333333333333",
                version_id="44444444-4444-4444-8444-444444444444",
                display_name="notes.txt",
                media_type="text/plain",
            ),
        ],
        "generation": {"max_output_tokens": 64},
        "model": {"requested_model_id": model_id},
        "metadata": {},
    }


def stream_event(event: Mapping[str, object]) -> bytes:
    return ("data: " + json.dumps(event) + "\n\n").encode("utf-8")


def embedding_request(
    *texts: str,
    purpose: str = "retrieval_document",
    model_id: str = OPENAI_EMBEDDING_SMALL,
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": text} for text in texts],
        "purpose": purpose,
        "model": {"requested_model_id": model_id},
        "metadata": {},
    }


def resolved_target(*, model_id: str, dimensions: int) -> dict[str, object]:
    return {
        "revision_kind": "provider_managed",
        "revision_id": model_id,
        "dimensions": dimensions,
        "query_preprocessing_id": "openai.embedding.raw_text.v1",
        "document_preprocessing_id": "openai.embedding.raw_text.v1",
        "normalization": "unit_l2",
    }


def vector_space(
    *,
    model_id: str = OPENAI_EMBEDDING_SMALL,
) -> ModelEmbeddingVectorSpace:
    return ModelEmbeddingVectorSpace.from_parts(
        provider_id=OPENAI_EMBEDDING_PROVIDER_ID,
        provider_plugin_id=OPENAI_PLUGIN_ID,
        provider_artifact_digest="sha256:" + "a" * 64,
        model_id=model_id,
        **resolved_target(
            model_id=model_id,
            dimensions=OPENAI_EMBEDDING_DIMENSIONS[model_id],
        ),
    )


def unit_vector(dimensions: int, *, hot_index: int = 0) -> list[float]:
    values = [0.0] * dimensions
    values[hot_index] = 1.0
    return values


def openai_embedding_response(
    *,
    model_id: str,
    indexed_vectors: tuple[tuple[object, object], ...],
) -> dict[str, object]:
    return {
        "object": "list",
        "model": model_id,
        "data": [
            {
                "object": "embedding",
                "index": index,
                "embedding": values,
            }
            for index, values in indexed_vectors
        ],
        "usage": {"prompt_tokens": 1, "total_tokens": 1},
    }


def translate_embedding_response(
    *,
    response: Mapping[str, object],
    texts: tuple[str, ...],
    model_id: str = OPENAI_EMBEDDING_SMALL,
) -> Mapping[str, object]:
    return openai_provider._model_embedding_response_from_openai_response(
        response,
        model_request=ModelEmbeddingRequest.from_payload(
            embedding_request(*texts, model_id=model_id)
        ),
        vector_space=vector_space(model_id=model_id),
    )


class RecordingActivityContext:
    def __init__(self) -> None:
        self.activity: list[tuple[str, dict[str, object]]] = []

    def emit_activity(self, kind: str, payload: dict[str, object]) -> None:
        self.activity.append((kind, payload))


class ProviderOperationContext(RecordingActivityContext):
    def __init__(
        self,
        *,
        credential_value: str = NON_SECRET_TEST_VALUE,
        settings: Mapping[str, object] | None = None,
        activity_available: bool = False,
        embedding_vector_space: ModelEmbeddingVectorSpace | None = None,
    ) -> None:
        super().__init__()
        self.activity_available = activity_available
        self.connection = SimpleNamespace(
            connection_id="openai-fixture-connection",
            settings={} if settings is None else dict(settings),
            require_secret=lambda name: SimpleNamespace(reveal=lambda: credential_value),
        )
        if embedding_vector_space is not None:
            self.operation_binding_context = SimpleNamespace(vector_space=embedding_vector_space)
        self.default_connection_requests: list[str] = []
        self.bound_connection_requests = 0

    def require_default_connection(self, connection_type_id: str):
        self.default_connection_requests.append(connection_type_id)
        return self.connection

    def require_bound_connection(self):
        self.bound_connection_requests += 1
        return self.connection


class RecordingTransport:
    def __init__(self, response: bytes = b"", *, chunks: tuple[bytes, ...] = ()) -> None:
        self.response = response
        self.chunks = chunks
        self.calls: list[dict[str, Any]] = []

    def __call__(
        self,
        request,
        *,
        timeout,
        max_response_bytes=None,
        on_chunk=None,
        max_input_bytes=None,
    ) -> bytes:
        self.calls.append(
            {
                "url": request.full_url,
                "method": request.method,
                "timeout": timeout,
                "max_response_bytes": max_response_bytes,
                "headers": {name.casefold(): value for name, value in request.header_items()},
                "body": (
                    None if request.data is None else json.loads(request.data.decode("utf-8"))
                ),
            }
        )
        if max_input_bytes is not None:
            self.calls[-1]["max_input_bytes"] = max_input_bytes
        if on_chunk is not None:
            for chunk in self.chunks:
                on_chunk(chunk)
        return self.response


class RecordingRegistrationContext:
    def __init__(self) -> None:
        self.capabilities: list[dict[str, Any]] = []
        self.contracts: list[dict[str, Any]] = []
        self.inference_authorities: list[dict[str, Any]] = []
        self.embedding_authorities: list[dict[str, Any]] = []
        self.agent_tool_authorities: list[dict[str, Any]] = []
        self.options: list[dict[str, Any]] = []
        self.agent_tool_options: list[dict[str, Any]] = []
        self.account_catalogs: list[dict[str, Any]] = []
        self.tool_compatibilities: list[object] = []

    def declare_model_tool_contract_compatibility(self, *, facet) -> None:
        self.tool_compatibilities.append(facet)

    def provide_capability(self, **kwargs) -> None:
        self.capabilities.append(dict(kwargs))

    def declare_provider_contract(self, **kwargs) -> None:
        self.contracts.append(dict(kwargs))

    def declare_model_inference_authority(self, **kwargs) -> None:
        self.inference_authorities.append(dict(kwargs))

    def declare_model_embedding_authority(self, **kwargs) -> None:
        self.embedding_authorities.append(dict(kwargs))

    def declare_agent_tool_authority(self, **kwargs) -> None:
        self.agent_tool_authorities.append(dict(kwargs))

    def declare_model_provider_options(self, **kwargs) -> None:
        self.options.append(dict(kwargs))

    def declare_agent_tool_provider_options(self, **kwargs) -> None:
        self.agent_tool_options.append(dict(kwargs))

    def declare_model_provider_account_catalog(self, **kwargs) -> None:
        self.account_catalogs.append(dict(kwargs))
