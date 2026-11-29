"""Documented embedding identity; no dimension or revision is guessed from a model call."""

import base64
import math
import struct

from branespace.plugin_api.contracts.models.embed_v1 import (
    ModelEmbeddingRequest,
    ModelEmbeddingResponse,
    ModelEmbeddingVectorSpace,
    validate_model_embed_response_for_vector_space,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from mistral_provider.api import (
    CONNECTION_TYPE,
    EMBEDDING_PROVIDER_ID,
    EMBEDDINGS_URL,
    PLUGIN_ID,
    MistralProviderError,
    request_json,
)
from mistral_provider.transport import MistralHttpTransportError

# Mistral's text-embeddings guide: mistral-embed returns 1024 dimensions for every
# input. The identity also names the global endpoint this version calls.
EMBEDDING_MODELS = {"mistral-embed": 1024}
PREPROCESSING = "mistral.embedding.raw-text.unit-l2.v1"
EMBEDDING_TIMEOUT_SECONDS = 120
EMBEDDING_MAX_RESPONSE_BYTES = 16 * 1024 * 1024


def resolved_target(model):
    dimensions = EMBEDDING_MODELS.get(model) if type(model) is str else None
    if dimensions is None:
        raise MistralProviderError()
    return {
        "revision_kind": "provider_managed",
        "revision_id": "mistral.global." + model,
        "dimensions": dimensions,
        "query_preprocessing_id": PREPROCESSING,
        "document_preprocessing_id": PREPROCESSING,
        "normalization": "unit_l2",
    }


def resolve_embedding_options(query, context):
    # Secretless and static: the documented model list needs no account access.
    del context
    requested = getattr(query, "requested_model_id", None)
    limit = getattr(query, "max_options", None)
    if type(limit) is not int or not 1 <= limit <= 256:
        raise MistralProviderError()
    candidates = sorted(EMBEDDING_MODELS) if requested is None else [requested]
    return {
        "schema_id": "model.provider_options.v1",
        "provider_id": EMBEDDING_PROVIDER_ID,
        "capability_name": "model.embed",
        "options": tuple(
            {
                "model_id": model,
                "availability": "available" if model in EMBEDDING_MODELS else "unavailable",
                "resolved_target": resolved_target(model) if model in EMBEDDING_MODELS else None,
            }
            for model in candidates[:limit]
        ),
    }


def bound_vector_space(context, model):
    space = getattr(getattr(context, "operation_binding_context", None), "vector_space", None)
    if type(space) is not ModelEmbeddingVectorSpace:
        raise MistralProviderError()
    payload = space.payload
    if (
        payload["provider_id"] != EMBEDDING_PROVIDER_ID
        or payload["provider_plugin_id"] != PLUGIN_ID
        or payload["model_id"] != model
        or any(payload[key] != value for key, value in resolved_target(model).items())
    ):
        raise MistralProviderError()
    return space


def encode_vector(value, dimensions):
    if (
        type(value) is not list
        or len(value) != dimensions
        or any(type(item) not in (int, float) for item in value)
    ):
        raise MistralProviderError()
    values = [float(item) for item in value]
    if any(not math.isfinite(item) for item in values):
        raise MistralProviderError()
    norm = math.hypot(*values)
    if not math.isfinite(norm) or norm <= 0:
        raise MistralProviderError()
    try:
        packed = b"".join(struct.pack("<f", item / norm) for item in values)
    except OverflowError, struct.error:
        raise MistralProviderError() from None
    return base64.b64encode(packed).decode("ascii")


def translate_response(raw, request, space):
    rows = raw.get("data")
    if (
        raw.get("model") != request.requested_model_id
        or type(rows) is not list
        or len(rows) != len(request.text_inputs)
    ):
        raise MistralProviderError()
    indexed = {}
    for row in rows:
        if (
            type(row) is not dict
            or row.get("object", "embedding") != "embedding"
            or type(row.get("index")) is not int
            or not 0 <= row["index"] < len(rows)
            or row["index"] in indexed
        ):
            raise MistralProviderError()
        indexed[row["index"]] = encode_vector(row.get("embedding"), space.dimensions)
    response = ModelEmbeddingResponse.from_payload(
        {
            "schema_version": 1,
            "vectors": [{"data": indexed[index]} for index in range(len(rows))],
            "vector_space": dict(space.payload),
        }
    )
    return validate_model_embed_response_for_vector_space(request, response, space).payload


def handle_model_embed(request, context):
    try:
        parsed = ModelEmbeddingRequest.from_payload(request.payload)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    try:
        # The host-sealed vector space must match before any credential or network use.
        space = bound_vector_space(context, parsed.requested_model_id)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    try:
        connection = context.require_default_connection(CONNECTION_TYPE)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    try:
        raw = request_json(
            connection=connection,
            url=EMBEDDINGS_URL,
            timeout=EMBEDDING_TIMEOUT_SECONDS,
            payload={
                "model": parsed.requested_model_id,
                "input": list(parsed.text_inputs),
                "encoding_format": "float",
            },
            max_response_bytes=EMBEDDING_MAX_RESPONSE_BYTES,
        )
        return translate_response(raw, parsed, space)
    except MistralHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
