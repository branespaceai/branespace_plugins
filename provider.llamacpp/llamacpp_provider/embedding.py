"""A separate embedding server with an explicit configured vector identity.

No dimensions or revisions are guessed from names. The embedding server never
inherits the inference server's address or token.
"""

import base64
import hashlib
import json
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

from llamacpp_provider.api import (
    CONNECTION_TYPE,
    EMBEDDING_PROVIDER_ID,
    PLUGIN_ID,
    LlamaCppProviderError,
    authentication,
    base_url,
    parse_json,
    request_json,
    valid_model_id,
)
from llamacpp_provider.catalog import embedding_model_id
from llamacpp_provider.transport import LlamaCppHttpTransportError

PREPROCESSING = "llamacpp.embedding.raw-text.unit-l2.v1"


def configured_models(settings):
    raw = settings.get("embedding_models", "{}")
    if type(raw) is not str or len(raw) > 65536:
        raise LlamaCppProviderError()
    models = parse_json(raw)
    if type(models) is not dict or len(models) > 256:
        raise LlamaCppProviderError()
    for model, configuration in models.items():
        if (
            not valid_model_id(model)
            or type(configuration) is not dict
            or (
                set(configuration) != {"revision", "dimensions"}
                or not valid_model_id(configuration["revision"])
                or type(configuration["dimensions"]) is not int
                or not 1 <= configuration["dimensions"] <= 8192
            )
        ):
            raise LlamaCppProviderError()
    return models


def resolved_target(settings, model):
    configuration = configured_models(settings).get(model)
    if configuration is None:
        raise LlamaCppProviderError()
    # The identity binds the embedding server's endpoint, exact model identifier
    # and the operator's revision label; llama.cpp reports no weight digest.
    digest = hashlib.sha256(
        json.dumps(
            [base_url(settings, "embedding"), model, configuration["revision"]],
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    return {
        "revision_kind": "provider_managed",
        "revision_id": "llamacpp.deployment." + digest,
        "dimensions": configuration["dimensions"],
        "query_preprocessing_id": PREPROCESSING,
        "document_preprocessing_id": PREPROCESSING,
        "normalization": "unit_l2",
    }


def resolve_embedding_options(query, context):
    requested, limit = (
        getattr(query, "requested_model_id", None),
        getattr(query, "max_options", None),
    )
    if type(limit) is not int or not 1 <= limit <= 256:
        raise LlamaCppProviderError()
    settings = context.require_bound_connection_settings()
    models = configured_models(settings)
    base_url(settings, "embedding")
    candidates = sorted(models) if requested is None else [requested]
    return {
        "schema_id": "model.provider_options.v1",
        "provider_id": EMBEDDING_PROVIDER_ID,
        "capability_name": "model.embed",
        "options": tuple(
            {
                "model_id": model,
                "availability": "available" if model in models else "unavailable",
                "resolved_target": resolved_target(settings, model) if model in models else None,
            }
            for model in candidates[:limit]
        ),
    }


def bound_vector_space(context, settings, model):
    space = getattr(getattr(context, "operation_binding_context", None), "vector_space", None)
    if type(space) is not ModelEmbeddingVectorSpace:
        raise LlamaCppProviderError()
    payload = space.payload
    if (
        payload["provider_id"] != EMBEDDING_PROVIDER_ID
        or payload["provider_plugin_id"] != PLUGIN_ID
    ):
        raise LlamaCppProviderError()
    if payload["model_id"] != model or any(
        payload[key] != value for key, value in resolved_target(settings, model).items()
    ):
        raise LlamaCppProviderError()
    return space


def encode_vector(value, dimensions):
    if (
        type(value) is not list
        or len(value) != dimensions
        or any(type(item) not in (int, float) for item in value)
    ):
        raise LlamaCppProviderError()
    values = [float(item) for item in value]
    if any(not math.isfinite(item) for item in values):
        raise LlamaCppProviderError()
    norm = math.hypot(*values)
    if not math.isfinite(norm) or norm <= 0:
        raise LlamaCppProviderError()
    return base64.b64encode(b"".join(struct.pack("<f", item / norm) for item in values)).decode()


def translate_response(raw, request, space, *, allowed_response_models=None):
    rows = raw.get("data")
    allowed = (
        frozenset((request.requested_model_id,))
        if allowed_response_models is None
        else allowed_response_models
    )
    if (
        type(allowed) is not frozenset
        or request.requested_model_id not in allowed
        or raw.get("model") not in allowed
        or type(rows) is not list
        or (len(rows) != len(request.text_inputs))
    ):
        raise LlamaCppProviderError()
    indexed = {}
    for row in rows:
        if (
            type(row) is not dict
            or type(row.get("index")) is not int
            or (not 0 <= row["index"] < len(rows) or row["index"] in indexed)
        ):
            raise LlamaCppProviderError()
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
        model = parsed.requested_model_id
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    try:
        connection = context.require_default_connection(CONNECTION_TYPE)
        base_url(connection.settings, "embedding")
        authentication(connection.settings, "embedding")
    except Exception:
        # No usable connection or embedding server settings: nothing is read or sent.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    try:
        space = bound_vector_space(context, connection.settings, model)
        # A fresh read immediately before disclosure: the embedding server must
        # still serve exactly this model.
        if embedding_model_id(connection) != model:
            raise LlamaCppHttpTransportError("resource_unavailable")
        raw = request_json(
            connection=connection,
            path="v1/embeddings",
            timeout=120,
            payload={
                "model": model,
                "input": list(parsed.text_inputs),
                "encoding_format": "float",
            },
            max_response_bytes=16 * 1024 * 1024,
            server="embedding",
        )
        return translate_response(raw, parsed, space)
    except PermissionError:
        # A missing, revoked or malformed embedding key while authentication is required.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    except LlamaCppHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
