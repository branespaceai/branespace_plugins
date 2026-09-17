"""Exact structured Responses translation; semantic result validation stays in Core."""

from __future__ import annotations

import json

from branespace.plugin_api.contracts.models.infer_structured_v1 import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
    MODEL_INFER_STRUCTURED_REQUEST_SCHEMA_ID,
    MODEL_INFER_STRUCTURED_RESPONSE_SCHEMA_ID,
    ModelInferenceStructuredContractValidationError,
    ModelInferenceStructuredRequest,
    ModelInferenceStructuredResponse,
    canonicalize_model_result_json,
    validate_model_infer_structured_result,
)
from branespace.plugin_api.contracts.models.infer_v1 import MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID

# Finite adapter claims, independent of account listings or ordinary pass-through.
STRUCTURED_RESPONSE_MODELS = {
    "gpt-5.5": frozenset({"gpt-5.5", "gpt-5.5-2026-04-23"}),
    "gpt-5.6": frozenset({"gpt-5.6", "gpt-5.6-sol"}),
    "gpt-5.6-sol": frozenset({"gpt-5.6-sol"}),
    "gpt-5.6-terra": frozenset({"gpt-5.6-terra"}),
    "gpt-5.6-luna": frozenset({"gpt-5.6-luna"}),
}
_WRAPPER_KEY = "result"
_MAX_WIRE_BYTES = 16 * 1024 * 1024


class StructuredTranslationError(ValueError):
    """Fixed content-free request or response translation failure."""


def parse_request(payload: object) -> ModelInferenceStructuredRequest:
    try:
        request = ModelInferenceStructuredRequest.from_payload(payload)
    except ModelInferenceStructuredContractValidationError:
        raise StructuredTranslationError("invalid structured request") from None
    if request.payload["model"]["requested_model_id"] not in STRUCTURED_RESPONSE_MODELS:
        raise StructuredTranslationError("unsupported structured model")
    return request


def responses_payload(request: ModelInferenceStructuredRequest) -> dict:
    # This parses an already bounded, canonical, host-validated schema, making a
    # private native copy. No constraint is dropped and the input is unmodified.
    schema = json.loads(request.payload["result_schema"]["schema_canonical_json"])
    pending = [schema]
    enum_count = 0
    while pending:
        node = pending.pop()
        if "const" in node:
            node["enum"] = [node.pop("const")]
        enum_count += len(node.get("enum", ()))
        if enum_count > 1000:
            raise StructuredTranslationError("unsupported structured schema")
        if node.get("type") == "object":
            if set(node["required"]) != set(node["properties"]):
                raise StructuredTranslationError("unsupported structured schema")
            pending.extend(node["properties"].values())
        elif node.get("type") == "array":
            pending.append(node["items"])
        elif "anyOf" in node:
            pending.extend(node["anyOf"])
    if _wrapped(request):
        schema = {
            "type": "object",
            "properties": {_WRAPPER_KEY: schema},
            "required": [_WRAPPER_KEY],
            "additionalProperties": False,
        }
    payload = {
        "model": request.payload["model"]["requested_model_id"],
        "input": "\n\n".join(request.text_inputs),
        "store": False,
        "text": {
            "format": {"type": "json_schema", "name": "result", "strict": True, "schema": schema}
        },
    }
    if "max_output_tokens" in request.payload.get("generation", {}):
        payload["max_output_tokens"] = request.payload["generation"]["max_output_tokens"]
    return payload


def _wrapped(request: ModelInferenceStructuredRequest) -> bool:
    return request.result_schema.get("type") != "object"


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("ambiguous JSON")
        result[key] = value
    return result


def _invalid_number(value):
    raise ValueError("invalid JSON number")


def _result_integer(value):
    if value == "-0" or not -(1 << 63) <= (number := int(value)) < (1 << 63):
        raise ValueError("invalid JSON integer")
    return number


def _bounded_json(source: str, *, maximum_bytes: int, maximum_depth: int, result: bool = False):
    # Bound nesting and token starts before the recursive native JSON decoder.
    # The final Core pass applies the exact original value-node/byte limits.
    if len(source.encode("utf-8")) > maximum_bytes:
        raise ValueError("oversized JSON")
    depth = nodes = 0
    quoted = escaped = primitive = False
    for char in source:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
            primitive = False
            nodes += 1
        elif char in "[{":
            depth += 1
            nodes += 1
            primitive = False
            if depth > maximum_depth:
                raise ValueError("deep JSON")
        elif char in "]}":
            depth -= 1
            primitive = False
        elif char in ",:" or char.isspace():
            primitive = False
        elif not primitive:
            nodes += 1
            primitive = True
        if nodes > 262_144:
            raise ValueError("oversized JSON")
    return json.loads(
        source,
        object_pairs_hook=_unique_object,
        parse_constant=_invalid_number,
        parse_float=_invalid_number if result else float,
        parse_int=_result_integer if result else int,
    )


def decode_response(raw: bytes, *, request: ModelInferenceStructuredRequest):
    try:
        if type(raw) is not bytes or len(raw) > _MAX_WIRE_BYTES:
            raise ValueError("invalid response")
        response = _bounded_json(
            raw.decode("utf-8"), maximum_bytes=_MAX_WIRE_BYTES, maximum_depth=16
        )
        model_id = request.payload["model"]["requested_model_id"]
        if (
            type(response) is not dict
            or type(response.get("model")) is not str
            or response["model"] not in STRUCTURED_RESPONSE_MODELS[model_id]
            or response.get("error") is not None
            or type(response.get("output")) is not list
        ):
            raise ValueError("invalid response")
        status = response.get("status")
        if status == "incomplete":
            details = response.get("incomplete_details")
            reason = details.get("reason") if type(details) is dict else None
            outcome = {
                "max_output_tokens": "max_output_tokens",
                "content_filter": "provider_stopped",
            }.get(reason)
            if outcome is None:
                raise ValueError("invalid completion")
            return _response(request, outcome)
        if status != "completed" or response.get("incomplete_details") is not None:
            raise ValueError("invalid completion")
        messages = []
        for item in response["output"]:
            if type(item) is not dict:
                raise ValueError("invalid output")
            if item.get("type") == "reasoning":
                continue
            if item.get("type") != "message":
                raise ValueError("unsupported output")
            messages.append(item)
        if len(messages) != 1:
            raise ValueError("ambiguous output")
        message = messages[0]
        content = message.get("content")
        if (
            message.get("role") != "assistant"
            or message.get("status") != "completed"
            or type(content) is not list
            or len(content) != 1
            or type(content[0]) is not dict
        ):
            raise ValueError("invalid message")
        block = content[0]
        if block.get("type") == "refusal" and type(block.get("refusal")) is str:
            return _response(request, "refused")
        if block.get("type") != "output_text" or type(block.get("text")) is not str:
            raise ValueError("invalid output")
        text = block["text"]
        if _wrapped(request):
            wrapped = _bounded_json(
                text, maximum_bytes=request.max_result_bytes + 64, maximum_depth=9, result=True
            )
            if type(wrapped) is not dict or set(wrapped) != {_WRAPPER_KEY}:
                raise ValueError("invalid wrapper")
            text = json.dumps(wrapped[_WRAPPER_KEY], ensure_ascii=False, separators=(",", ":"))
        value = canonicalize_model_result_json(text, maximum_bytes=request.max_result_bytes)
        return _response(request, "complete", value)
    except (
        ValueError,
        UnicodeError,
        TypeError,
        KeyError,
        RecursionError,
        ModelInferenceStructuredContractValidationError,
    ):
        raise StructuredTranslationError("invalid structured response") from None


def _response(request, outcome, value=None):
    payload = {
        "schema_version": 1,
        "outcome": outcome,
        "usage": {},
        "provider_trace": {
            "provider_id": "ai.branespace.provider.openai.default",
            "provider_plugin_id": "ai.branespace.provider.openai",
            "request_schema": MODEL_INFER_STRUCTURED_REQUEST_SCHEMA_ID,
            "response_schema": MODEL_INFER_STRUCTURED_RESPONSE_SCHEMA_ID,
        },
    }
    if outcome == "complete":
        payload["value_canonical_json"] = value
    response = ModelInferenceStructuredResponse.from_payload(payload)
    return validate_model_infer_structured_result(request, response)


def register_structured_contract(context, *, provider_id: str) -> None:
    context.declare_provider_contract(
        provider_id=provider_id,
        steward_plugin_id=MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=MODEL_INFER_STRUCTURED_CONTRACT_ID,
        contract_digest=MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    )
