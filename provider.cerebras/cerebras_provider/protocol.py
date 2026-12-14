"""Stateless Cerebras Chat Completions translation for the text and contextual contracts."""

from collections.abc import Mapping

from branespace.plugin_api.contracts.models.infer_contextual_v1 import (
    MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID,
    ContextualModelInferenceRequest,
)
from branespace.plugin_api.contracts.models.infer_v1 import (
    MODEL_INFER_REQUEST_SCHEMA_ID,
    MODEL_INFER_RESPONSE_SCHEMA_ID,
    ModelInferenceRequest,
    ModelInferenceResponse,
    selected_model_id,
)
from branespace.plugin_api.model_context import image_free_messages

from cerebras_provider.api import PLUGIN_ID, PROVIDER_ID, CerebrasProviderError, valid_model_id
from cerebras_provider.catalog import TEXT_MODEL_IDS

# Cerebras accepts base64 PNG or JPEG data URIs only; other images are refused
# before anything is sent.
IMAGE_MEDIA_TYPES = frozenset(("image/png", "image/jpeg"))
TEXT_STOPS = {
    "stop": "complete",
    "length": "max_output_tokens",
    "content_filter": "provider_stopped",
}


def input_parts(payload):
    """Only already-validated inline image artifacts cross this boundary."""
    parts = []
    for block in payload["input"]:
        if block["type"] == "text":
            parts.append({"type": "text", "text": block["text"]})
        elif block["media_type"] in IMAGE_MEDIA_TYPES:
            parts.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{block['media_type']};base64,{block['data']}"},
                }
            )
        else:
            # Never reinterpret arbitrary attachment bytes as model input.
            raise CerebrasProviderError()
    return parts


def parse_base(payload):
    contextual = any(
        isinstance(block, Mapping) and block.get("type") == "artifact"
        for block in payload.get("input", ())
    )
    request_type = ContextualModelInferenceRequest if contextual else ModelInferenceRequest
    return request_type.from_payload(payload)


def without_images(native):
    return image_free_messages(native, is_image=lambda part: part.get("type") == "image_url")


def text_only_body(native):
    """A documented text model gets Core's notice, not image bytes."""
    if native["model"] in TEXT_MODEL_IDS:
        reduced = without_images(native)
        if reduced is not None:
            return reduced
    return native


def native_request(payload):
    """Return the exact validated request and its complete native representation."""
    try:
        if not isinstance(payload, Mapping):
            raise CerebrasProviderError()
        parsed = parse_base(payload)
        value = parsed.payload
        model = selected_model_id(value)
        if not valid_model_id(model):
            raise CerebrasProviderError()
        native = {
            "model": model,
            "messages": [{"role": "user", "content": input_parts(value)}],
            "stream": False,
        }
        generation = value.get("generation", {})
        if "max_output_tokens" in generation:
            native["max_completion_tokens"] = generation["max_output_tokens"]
        return parsed, text_only_body(native)
    except ValueError, TypeError, KeyError, AttributeError, RecursionError:
        raise CerebrasProviderError() from None


def response_message(raw, expected_model):
    # Cerebras names the model used. A response naming another model is never
    # accepted as this request's result, and its reasoning field is never output.
    if (
        type(raw) is not dict
        or raw.get("model") != expected_model
        or raw.get("error") is not None
        or type(raw.get("choices")) is not list
        or len(raw["choices"]) != 1
    ):
        raise CerebrasProviderError()
    choice = raw["choices"][0]
    if type(choice) is not dict or choice.get("index", 0) != 0:
        raise CerebrasProviderError()
    message, reason = choice.get("message"), choice.get("finish_reason")
    if type(message) is not dict or message.get("role") != "assistant":
        raise CerebrasProviderError()
    # Server-side tool execution would be a hidden external effect of model.infer.
    if any(message.get(name) for name in ("executed_tools", "audio", "images", "function_call")):
        raise CerebrasProviderError()
    return message, reason


def translate_response(raw, parsed):
    try:
        message, reason = response_message(raw, selected_model_id(parsed.payload))
        if message.get("tool_calls") or reason not in TEXT_STOPS:
            raise CerebrasProviderError()
        refusal = message.get("refusal")
        if refusal is not None and type(refusal) is not str:
            raise CerebrasProviderError()
        if refusal or reason == "content_filter":
            text, stop = "", "provider_stopped"
        else:
            stop = TEXT_STOPS[reason]
            text = message.get("content")
            if text is None and stop == "max_output_tokens":
                text = ""
            if type(text) is not str or (stop == "complete" and not text):
                raise CerebrasProviderError()
        return ModelInferenceResponse.from_payload(
            {
                "schema_version": 1,
                "output": [{"type": "text", "text": text}],
                "stop_reason": stop,
                "usage": {},
                "provider_trace": {
                    "provider_id": PROVIDER_ID,
                    "provider_plugin_id": PLUGIN_ID,
                    "request_schema": (
                        MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID
                        if isinstance(parsed, ContextualModelInferenceRequest)
                        else MODEL_INFER_REQUEST_SCHEMA_ID
                    ),
                    "response_schema": MODEL_INFER_RESPONSE_SCHEMA_ID,
                },
            }
        ).payload
    except ValueError, TypeError, KeyError, RecursionError:
        raise CerebrasProviderError() from None
