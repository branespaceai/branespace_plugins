"""Count a complete GenerateContentRequest, including its system instructions."""

import json
from collections.abc import Mapping
from functools import lru_cache
from importlib.resources import files

from branespace.plugin_api.contracts.models.infer_contextual_v1 import (
    ContextualModelInferenceRequest,
)
from branespace.plugin_api.contracts.models.infer_structured_v1 import (
    ModelInferenceStructuredRequest,
)
from branespace.plugin_api.contracts.models.infer_v1 import ModelInferenceRequest, selected_model_id
from branespace.plugin_api.model_context import (
    TokenCountKind,
    image_free_messages,
    measure_image_input,
    model_context_facts_payload,
    parse_model_context_facts,
    prepared_native_model_request,
    requested_reasoning_effort,
)

from gemini_provider.api import (
    BASE_URL,
    CONNECTION_TYPE,
    GeminiProviderError,
    credential,
    request_json,
    valid_model_id,
)
from gemini_provider.structured import schema_instruction
from gemini_provider.transport import GeminiImageInputUnsupported


def input_parts(parsed):
    parts = []
    for block in parsed.payload["input"]:
        if block["type"] == "text":
            parts.append({"text": block["text"]})
        elif block["media_type"] in {
            "image/png",
            "image/jpeg",
            "image/webp",
            "image/heic",
            "image/heif",
        }:
            parts.append({"inlineData": {"mimeType": block["media_type"], "data": block["data"]}})
        else:
            raise GeminiProviderError()
    return parts


def native_request(payload):
    structured = isinstance(payload, Mapping) and "result_schema" in payload
    contextual = isinstance(payload, Mapping) and any(
        isinstance(block, Mapping) and block.get("type") == "artifact"
        for block in payload.get("input", ())
    )
    # A structured-text contract never silently widens to accept attachments.
    request_type = (
        ModelInferenceStructuredRequest
        if structured
        else ContextualModelInferenceRequest
        if contextual
        else ModelInferenceRequest
    )
    parsed = request_type.from_payload(payload)
    model = selected_model_id(parsed.payload)
    if not valid_model_id(model):
        raise GeminiProviderError()
    native = {
        "contents": [{"role": "user", "parts": input_parts(parsed)}],
        "generationConfig": {"candidateCount": 1, "responseModalities": ["TEXT"]},
    }
    if structured:
        native["systemInstruction"] = schema_instruction(parsed)
    generation = parsed.payload.get("generation", {})
    if "max_output_tokens" in generation:
        native["generationConfig"]["maxOutputTokens"] = generation["max_output_tokens"]
    return parsed, native


@lru_cache(maxsize=1)
def thinking_levels():
    raw = files(__package__).joinpath("thinking_levels.json").read_text(encoding="utf-8")
    return json.loads(raw)["models"]


def apply_thinking_preference(native, model, context, connection):
    effort = requested_reasoning_effort(context, connection.settings)
    if effort and effort in thinking_levels().get(model, ()):
        native["generationConfig"]["thinkingConfig"] = {"thinkingLevel": effort.upper()}


def without_images(native):
    return image_free_messages(
        native,
        messages="contents",
        parts="parts",
        text_type=None,
        is_image=lambda part: part.get("inlineData", {}).get("mimeType", "").startswith("image/"),
    )


def model_metadata(connection, model, timeout=10):
    return request_json(
        url=BASE_URL + "/models/" + model,
        api_key=credential(connection),
        timeout=timeout,
        max_response_bytes=4 * 1024 * 1024,
    )


def count_input(connection, model, native, timeout):
    from gemini_provider.transport import _HTTP_TRANSPORT_MAX_INPUT_BYTES

    payload = {"generateContentRequest": {**native, "model": "models/" + model}}
    body_budget = _HTTP_TRANSPORT_MAX_INPUT_BYTES * 3 // 4 - 64 * 1024
    if len(json.dumps(payload, separators=(",", ":")).encode()) > body_budget:
        return None, TokenCountKind.UNSUPPORTED
    counted = request_json(
        url=BASE_URL + "/models/" + model + ":countTokens",
        api_key=credential(connection),
        payload=payload,
        timeout=timeout,
        max_response_bytes=4 * 1024 * 1024,
    )
    return counted.get("totalTokens"), TokenCountKind.MEASURED


def prepare_model_request(request, context):
    parsed, native = native_request(request.payload)
    model = selected_model_id(parsed.payload)
    connection = context.require_default_connection(CONNECTION_TYPE)
    apply_thinking_preference(native, model, context, connection)
    metadata = model_metadata(connection, model)
    facts = parse_model_context_facts(
        model_context_facts_payload(
            model_revision=metadata.get("version"), input_token_limit=metadata.get("inputTokenLimit"),
            output_token_limit=metadata.get("outputTokenLimit"),
        )
    )
    native, alternative, (tokens, kind) = measure_image_input(
        native,
        without_images(native),
        rejection=GeminiImageInputUnsupported,
        timeout=30,
        measure=lambda body, left: count_input(connection, model, body, left),
    )
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        image_fallback=alternative,
        facts=facts,
        input_tokens=tokens,
        kind=kind,
        method="gemini.countTokens.generateContentRequest",
    )
