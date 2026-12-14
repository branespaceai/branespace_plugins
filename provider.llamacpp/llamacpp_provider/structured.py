"""Native JSON Schema requests with independent closed-contract validation."""

import json

from branespace.plugin_api.contracts.models.infer_structured_v1 import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
    MODEL_INFER_STRUCTURED_REQUEST_SCHEMA_ID,
    MODEL_INFER_STRUCTURED_RESPONSE_SCHEMA_ID,
    ModelInferenceStructuredRequest,
    ModelInferenceStructuredResponse,
    canonicalize_model_result_json,
    validate_model_infer_structured_result,
)

from llamacpp_provider.api import PLUGIN_ID, PROVIDER_ID, LlamaCppProviderError


def structured_format(request):
    # The OpenAI wrapper form that llama-server documents as accepted (read
    # 2026-12-05). Its grammar-constrained sampling is optional evidence; Core
    # validates every result against the exact schema.
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "branespace_result",
            "schema": json.loads(request.payload["result_schema"]["schema_canonical_json"]),
        },
    }


def structured_result(request, text, outcome):
    try:
        payload = {
            "schema_version": 1,
            "outcome": outcome,
            "usage": {},
            "provider_trace": {
                "provider_id": PROVIDER_ID,
                "provider_plugin_id": PLUGIN_ID,
                "request_schema": MODEL_INFER_STRUCTURED_REQUEST_SCHEMA_ID,
                "response_schema": MODEL_INFER_STRUCTURED_RESPONSE_SCHEMA_ID,
            },
        }
        if outcome == "complete":
            payload["value_canonical_json"] = canonicalize_model_result_json(
                text, maximum_bytes=request.max_result_bytes
            )
        result = ModelInferenceStructuredResponse.from_payload(payload)
        return validate_model_infer_structured_result(request, result).payload
    except ValueError, TypeError, UnicodeError, RecursionError:
        raise LlamaCppProviderError() from None


__all__ = (
    "MODEL_INFER_STRUCTURED_CONTRACT_ID",
    "MODEL_INFER_STRUCTURED_CONTRACT_DIGEST",
    "ModelInferenceStructuredRequest",
    "structured_format",
    "structured_result",
)
