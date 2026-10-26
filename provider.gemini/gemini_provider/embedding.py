"""Ordered, non-truncating Gemini text embeddings through the ordinary contract."""

import base64
import math
import struct
from time import monotonic

from branespace.plugin_api.contracts.models.embed_v1 import (
    MODEL_EMBED_CONTRACT_DIGEST,
    MODEL_EMBED_CONTRACT_ID,
    MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
    ModelEmbeddingRequest,
    ModelEmbeddingResponse,
    ModelEmbeddingVectorSpace,
    validate_model_embed_response_for_vector_space,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from gemini_provider.api import (
    BASE_URL,
    CONNECTION_TYPE,
    PLUGIN_ID,
    GeminiProviderError,
    credential,
    request_json,
)
from gemini_provider.transport import GeminiHttpTransportError

PROVIDER_ID = PLUGIN_ID + ".embedding"
# Explicit protocol compatibility, not invented model context capacities.
MODELS = ("gemini-embedding-001", "gemini-embedding-2")
DIMENSIONS = 3072


def target(model):
    if model not in MODELS:
        raise GeminiProviderError()
    recipe = (
        "gemini.embedding.task_type.v1"
        if model.endswith("001")
        else "gemini.embedding.search_prefix.v1"
    )
    return {
        "revision_kind": "provider_managed",
        "revision_id": model,
        "dimensions": DIMENSIONS,
        "query_preprocessing_id": recipe + ".query",
        "document_preprocessing_id": recipe + ".document",
        "normalization": "unit_l2",
    }


def register(context):
    context.provide_capability(
        provider_id=PROVIDER_ID, capability_name="model.embed", risk_class="high", handler=handle
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=MODEL_EMBED_CONTRACT_ID,
        contract_digest=MODEL_EMBED_CONTRACT_DIGEST,
    )
    context.declare_model_embedding_authority(
        provider_id=PROVIDER_ID,
        provider_class="cloud_api",
        data_egress_class="external_provider",
        connection_type_id=CONNECTION_TYPE,
    )
    context.declare_model_provider_options(provider_id=PROVIDER_ID, resolver=options)


def options(query, context):
    del context
    model, limit = getattr(query, "requested_model_id", None), getattr(query, "max_options", None)
    if type(limit) is not int or not 1 <= limit <= 256:
        raise GeminiProviderError()
    models = MODELS if model is None else (model,)
    return {
        "schema_id": "model.provider_options.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.embed",
        "options": tuple(
            {
                "model_id": value,
                "availability": "available" if value in MODELS else "unavailable",
                "resolved_target": target(value) if value in MODELS else None,
            }
            for value in models[:limit]
        ),
    }


def native_input(model, text, purpose):
    config = {"outputDimensionality": DIMENSIONS, "autoTruncate": False}
    if model == "gemini-embedding-001":
        config["taskType"] = (
            "RETRIEVAL_QUERY" if purpose == "retrieval_query" else "RETRIEVAL_DOCUMENT"
        )
    else:
        prefix = (
            "task: search result | query: "
            if purpose == "retrieval_query"
            else "title: none | text: "
        )
        text = prefix + text
    return {
        "model": "models/" + model,
        "content": {"parts": [{"text": text}]},
        "embedContentConfig": config,
    }


def handle(request, context):
    try:
        parsed = ModelEmbeddingRequest.from_payload(request.payload)
        model = parsed.requested_model_id
        expected = target(model)
        space = context.operation_binding_context.vector_space
        if type(space) is not ModelEmbeddingVectorSpace:
            raise GeminiProviderError()
        identity = space.payload
        if (
            identity["provider_id"] != PROVIDER_ID
            or identity["provider_plugin_id"] != PLUGIN_ID
            or identity["model_id"] != model
            or any(identity[name] != value for name, value in expected.items())
        ):
            raise GeminiProviderError()
        deadline = monotonic() + 300
        vectors = []
        for text in parsed.text_inputs:
            # Reacquire the scoped connection for every dispatch. Each input is
            # sent individually: Embedding 2 aggregates multiple content parts.
            connection = context.require_default_connection(CONNECTION_TYPE)
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise GeminiHttpTransportError("timeout")
            raw = request_json(
                url=BASE_URL + "/models/" + model + ":embedContent",
                api_key=credential(connection),
                payload=native_input(model, text, parsed.purpose),
                timeout=remaining,
                max_response_bytes=1024 * 1024,
            )
            values = raw.get("embedding", {}).get("values")
            if (
                type(values) is not list
                or len(values) != DIMENSIONS
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in values)
            ):
                raise GeminiProviderError()
            norm = math.sqrt(math.fsum(float(value) * float(value) for value in values))
            if not math.isfinite(norm) or norm <= 0:
                raise GeminiProviderError()
            packed = struct.pack("<" + "f" * DIMENSIONS, *(value / norm for value in values))
            vectors.append({"data": base64.b64encode(packed).decode("ascii")})
        response = ModelEmbeddingResponse.from_payload(
            {"schema_version": 1, "vectors": vectors, "vector_space": dict(identity)}
        )
        return validate_model_embed_response_for_vector_space(
            parsed, response, vector_space=space
        ).payload
    except GeminiHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except ValueError, TypeError, KeyError, AttributeError, OverflowError, GeminiProviderError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
