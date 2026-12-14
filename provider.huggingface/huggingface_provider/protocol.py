"""Stateless router Chat Completions translation for the text and contextual contracts."""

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

from huggingface_provider.api import (
    PLUGIN_ID,
    PROVIDER_ID,
    HuggingFaceProviderError,
    valid_model_id,
)

# The chat-completion specification documents image_url parts but no formats.
# PNG and JPEG are the only inline formats sent.
IMAGE_MEDIA_TYPES = frozenset(("image/png", "image/jpeg"))
# The specification leaves finish_reason an open string. These OpenAI-compatible
# values, plus tool_calls for tool rounds, are accepted; anything else fails closed.
TEXT_STOPS = {
    "stop": "complete",
    "length": "max_output_tokens",
    "content_filter": "provider_stopped",
}
# Server-side tools, web citations or non-text output would be hidden effects.
HIDDEN_EFFECT_FIELDS = ("executed_tools", "annotations", "audio", "images", "function_call")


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
            raise HuggingFaceProviderError()
    return parts


def parse_base(payload):
    contextual = any(
        isinstance(block, Mapping) and block.get("type") == "artifact"
        for block in payload.get("input", ())
    )
    request_type = ContextualModelInferenceRequest if contextual else ModelInferenceRequest
    return request_type.from_payload(payload)


def has_images(native):
    return any(
        isinstance(message.get("content"), list)
        and any(
            isinstance(part, Mapping) and part.get("type") == "image_url"
            for part in message["content"]
        )
        for message in native.get("messages", ())
    )


def without_images(native):
    return image_free_messages(native, is_image=lambda part: part.get("type") == "image_url")


def native_request(payload):
    """Return the exact validated request and its complete native representation."""
    try:
        if not isinstance(payload, Mapping):
            raise HuggingFaceProviderError()
        parsed = parse_base(payload)
        value = parsed.payload
        model = selected_model_id(value)
        if not valid_model_id(model):
            raise HuggingFaceProviderError()
        native = {
            "model": model,
            "messages": [{"role": "user", "content": input_parts(value)}],
            "stream": False,
        }
        generation = value.get("generation", {})
        if "max_output_tokens" in generation:
            # The chat-completion specification names the output budget max_tokens.
            native["max_tokens"] = generation["max_output_tokens"]
        return parsed, native
    except ValueError, TypeError, KeyError, AttributeError, RecursionError:
        raise HuggingFaceProviderError() from None


def response_message(raw):
    # The reply's model field is not compared: Hugging Face documents no rule for
    # how a routed reply names its model. Reasoning fields are never output.
    if (
        type(raw) is not dict
        or ("model" in raw and type(raw["model"]) is not str)
        or raw.get("error") is not None
        or type(raw.get("choices")) is not list
        or len(raw["choices"]) != 1
    ):
        raise HuggingFaceProviderError()
    choice = raw["choices"][0]
    if type(choice) is not dict or choice.get("index", 0) != 0:
        raise HuggingFaceProviderError()
    message, reason = choice.get("message"), choice.get("finish_reason")
    if type(message) is not dict or message.get("role") != "assistant":
        raise HuggingFaceProviderError()
    if any(message.get(name) for name in HIDDEN_EFFECT_FIELDS):
        raise HuggingFaceProviderError()
    return message, reason


def translate_response(raw, parsed):
    try:
        message, reason = response_message(raw)
        if message.get("tool_calls") or reason not in TEXT_STOPS:
            raise HuggingFaceProviderError()
        refusal = message.get("refusal")
        if refusal is not None and type(refusal) is not str:
            raise HuggingFaceProviderError()
        if refusal or reason == "content_filter":
            # A refusal or filtered output is withheld, never returned as text.
            text, stop = "", "provider_stopped"
        else:
            stop = TEXT_STOPS[reason]
            text = message.get("content")
            if text is None and stop == "max_output_tokens":
                text = ""
            if type(text) is not str or (stop == "complete" and not text):
                raise HuggingFaceProviderError()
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
        raise HuggingFaceProviderError() from None
