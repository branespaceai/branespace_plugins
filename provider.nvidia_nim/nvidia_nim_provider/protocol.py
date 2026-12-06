"""Stateless NVIDIA Chat Completions translation for the text and contextual contracts."""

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

from nvidia_nim_provider.api import PLUGIN_ID, PROVIDER_ID, NvidiaNimProviderError, valid_model_id
from nvidia_nim_provider.catalog import TEXT_MODEL_IDS

# NVIDIA documents no accepted image formats for its hosted models. Only PNG
# and JPEG data URIs are sent; other images are refused before anything is sent.
IMAGE_MEDIA_TYPES = frozenset(("image/png", "image/jpeg"))
TEXT_STOPS = {
    "stop": "complete",
    "length": "max_output_tokens",
    "content_filter": "provider_stopped",
}


def user_content(parts):
    """Text-only content is one string; content with images keeps ordered parts.

    Every captured chat reference accepts string content, and six document only a
    string (read 2026-12-05). Text blocks are joined by a blank line.
    """
    if all(part["type"] == "text" for part in parts):
        return "\n\n".join(part["text"] for part in parts)
    return parts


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
            raise NvidiaNimProviderError()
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


def flattened(native):
    return native | {
        "messages": [
            message | {"content": user_content(message["content"])}
            if message["role"] == "user" and type(message["content"]) is list
            else message
            for message in native["messages"]
        ]
    }


def native_request(payload):
    """Return the exact validated request and its complete native representation."""
    try:
        if not isinstance(payload, Mapping):
            raise NvidiaNimProviderError()
        parsed = parse_base(payload)
        value = parsed.payload
        model = selected_model_id(value)
        if not valid_model_id(model):
            raise NvidiaNimProviderError()
        native = {
            "model": model,
            "messages": [{"role": "user", "content": input_parts(value)}],
            "stream": False,
        }
        generation = value.get("generation", {})
        if "max_output_tokens" in generation:
            native["max_tokens"] = generation["max_output_tokens"]
        return parsed, flattened(text_only_body(native))
    except ValueError, TypeError, KeyError, AttributeError, RecursionError:
        raise NvidiaNimProviderError() from None


def response_message(raw, expected_model):
    # NVIDIA's ChatCompletion schema marks the response model optional and says it
    # may differ from a requested alias (read 2026-12-05). A reply without one is
    # accepted; a reply that names a model must name exactly the requested ID, so
    # a reply naming another model is never this request's result (proposed, an
    # owner decision). Reasoning is never output.
    if (
        type(raw) is not dict
        or ("model" in raw and raw["model"] != expected_model)
        or raw.get("error") is not None
        or type(raw.get("choices")) is not list
        or len(raw["choices"]) != 1
    ):
        raise NvidiaNimProviderError()
    choice = raw["choices"][0]
    if type(choice) is not dict or choice.get("index", 0) != 0:
        raise NvidiaNimProviderError()
    message, reason = choice.get("message"), choice.get("finish_reason")
    if type(message) is not dict or message.get("role") != "assistant":
        raise NvidiaNimProviderError()
    # Server-side tool execution would be a hidden external effect of model.infer.
    if any(message.get(name) for name in ("executed_tools", "audio", "images", "function_call")):
        raise NvidiaNimProviderError()
    return message, reason


def translate_response(raw, parsed):
    try:
        message, reason = response_message(raw, selected_model_id(parsed.payload))
        if message.get("tool_calls") or reason not in TEXT_STOPS:
            raise NvidiaNimProviderError()
        refusal = message.get("refusal")
        if refusal is not None and type(refusal) is not str:
            raise NvidiaNimProviderError()
        if refusal or reason == "content_filter":
            text, stop = "", "provider_stopped"
        else:
            stop = TEXT_STOPS[reason]
            text = message.get("content")
            if text is None and stop == "max_output_tokens":
                text = ""
            if type(text) is not str or (stop == "complete" and not text):
                raise NvidiaNimProviderError()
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
        raise NvidiaNimProviderError() from None
