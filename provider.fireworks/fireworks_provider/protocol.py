"""Stateless Fireworks Chat Completions translation for the text and contextual contracts."""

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

from fireworks_provider.api import PLUGIN_ID, PROVIDER_ID, FireworksProviderError, valid_model_id
from fireworks_provider.catalog import image_support
from fireworks_provider.transport import FireworksHttpTransportError

# Formats in the vision guide's known limitations that Core can supply inline.
# WebP is not listed, so it is never sent.
IMAGE_MEDIA_TYPES = frozenset(("image/png", "image/jpeg", "image/gif"))
# The documented finish reasons other than tool_calls and the legacy
# function_call. Anything else fails closed.
TEXT_STOPS = {"stop": "complete", "length": "max_output_tokens"}
# The assistant-message fields Fireworks documents are role, content,
# reasoning_content, tool_calls and tool_call_id. These would be hidden effects.
HIDDEN_EFFECT_FIELDS = ("executed_tools", "audio", "images", "function_call")
OWN_MODEL_PREFIX = "accounts/fireworks/models/"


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
            raise FireworksProviderError()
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


def select_image_input(native, card):
    """Image bytes go only to a model whose own card declares image input."""
    if image_support(card) or not has_images(native):
        return native
    reduced = without_images(native)
    if reduced is None:
        # Only images would remain for a text-only model: refuse before sending.
        raise FireworksHttpTransportError("request_rejected")
    return reduced


def native_request(payload):
    """Return the exact validated request and its complete native representation."""
    try:
        if not isinstance(payload, Mapping):
            raise FireworksProviderError()
        parsed = parse_base(payload)
        value = parsed.payload
        model = selected_model_id(value)
        if not valid_model_id(model):
            raise FireworksProviderError()
        native = {
            "model": model,
            "messages": [{"role": "user", "content": input_parts(value)}],
            "stream": False,
        }
        generation = value.get("generation", {})
        if "max_output_tokens" in generation:
            # Without it Fireworks applies its own default of 2,048 tokens.
            native["max_tokens"] = generation["max_output_tokens"]
        return parsed, native
    except ValueError, TypeError, KeyError, AttributeError, RecursionError:
        raise FireworksProviderError() from None


def response_model_ids(model):
    """Names a reply may carry for this request: the resource name or, for
    Fireworks' own models, the short ID its docs show in the reply's model field."""
    if model.startswith(OWN_MODEL_PREFIX):
        return frozenset((model, model[len(OWN_MODEL_PREFIX) :]))
    return frozenset((model,))


def response_message(raw, expected_model):
    # A response naming another model is never accepted as this request's
    # result, and reasoning_content is never output.
    if (
        type(raw) is not dict
        or type(raw.get("model")) is not str
        or raw["model"] not in response_model_ids(expected_model)
        or raw.get("error") is not None
        or type(raw.get("choices")) is not list
        or len(raw["choices"]) != 1
    ):
        raise FireworksProviderError()
    choice = raw["choices"][0]
    if type(choice) is not dict or choice.get("index", 0) != 0:
        raise FireworksProviderError()
    message, reason = choice.get("message"), choice.get("finish_reason")
    if type(message) is not dict or message.get("role") != "assistant":
        raise FireworksProviderError()
    if any(message.get(name) for name in HIDDEN_EFFECT_FIELDS):
        raise FireworksProviderError()
    return message, reason


def translate_response(raw, parsed):
    try:
        message, reason = response_message(raw, selected_model_id(parsed.payload))
        if message.get("tool_calls") or reason not in TEXT_STOPS:
            raise FireworksProviderError()
        refusal = message.get("refusal")
        if refusal is not None and type(refusal) is not str:
            raise FireworksProviderError()
        if refusal:
            # Fireworks documents no refusal field; one is withheld, never output.
            text, stop = "", "provider_stopped"
        else:
            stop = TEXT_STOPS[reason]
            text = message.get("content")
            if text is None and stop == "max_output_tokens":
                text = ""
            if type(text) is not str or (stop == "complete" and not text):
                raise FireworksProviderError()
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
        raise FireworksProviderError() from None
