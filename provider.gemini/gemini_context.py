"""Count a complete GenerateContentRequest, including its system instructions."""

import json
from collections.abc import Mapping

from branespace.plugin_api.contracts.models.infer_structured_v1 import (
    ModelInferenceStructuredRequest,
)
from branespace.plugin_api.contracts.models.infer_v1 import ModelInferenceRequest, selected_model_id
from branespace.plugin_api.model_context import (
    TokenCountKind,
    model_context_facts_payload,
    parse_model_context_facts,
    prepared_native_model_request,
)

from gemini_api import (
    BASE_URL,
    CONNECTION_TYPE,
    GeminiProviderError,
    credential,
    request_json,
    valid_model_id,
)
from gemini_structured import schema_instruction


def native_request(payload):
    structured = isinstance(payload, Mapping) and "result_schema" in payload
    parsed = (
        ModelInferenceStructuredRequest if structured else ModelInferenceRequest
    ).from_payload(payload)
    model = selected_model_id(parsed.payload)
    if not valid_model_id(model):
        raise GeminiProviderError()
    native = {
        "contents": [{"role": "user", "parts": [{"text": value} for value in parsed.text_inputs]}],
        "generationConfig": {"candidateCount": 1, "responseModalities": ["TEXT"]},
        "store": False,
    }
    if structured:
        native["systemInstruction"] = schema_instruction(parsed)
    generation = parsed.payload.get("generation", {})
    if "max_output_tokens" in generation:
        native["generationConfig"]["maxOutputTokens"] = generation["max_output_tokens"]
    return parsed, native


def prepare_model_request(request, context):
    parsed, native = native_request(request.payload)
    model = selected_model_id(parsed.payload)
    key = credential(context.require_default_connection(CONNECTION_TYPE))
    metadata = request_json(
        url=BASE_URL + "/models/" + model,
        api_key=key,
        timeout=10,
        max_response_bytes=4 * 1024 * 1024,
    )
    facts = parse_model_context_facts(
        model_context_facts_payload(
            model_revision=metadata.get("version"),
            input_token_limit=metadata.get("inputTokenLimit"),
            output_token_limit=metadata.get("outputTokenLimit"),
        )
    )
    # store is an egress policy flag, not a GenerateContentRequest field.
    complete = {key: value for key, value in native.items() if key != "store"}
    complete["model"] = "models/" + model
    from gemini_transport import _HTTP_TRANSPORT_MAX_INPUT_BYTES

    body_budget = _HTTP_TRANSPORT_MAX_INPUT_BYTES * 3 // 4 - 64 * 1024
    if (
        len(json.dumps({"generateContentRequest": complete}, separators=(",", ":")).encode())
        > body_budget
    ):
        return prepared_native_model_request(
            core_request=request.payload,
            native_request=native,
            facts=facts,
            input_tokens=None,
            kind=TokenCountKind.UNSUPPORTED,
            method="gemini.countTokens.generateContentRequest",
        )
    counted = request_json(
        url=BASE_URL + "/models/" + model + ":countTokens",
        api_key=key,
        payload={"generateContentRequest": complete},
        timeout=30,
        max_response_bytes=4 * 1024 * 1024,
    )
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        facts=facts,
        input_tokens=counted.get("totalTokens"),
        kind=TokenCountKind.MEASURED,
        method="gemini.countTokens.generateContentRequest",
    )
