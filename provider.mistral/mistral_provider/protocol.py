"""Stateless Mistral Chat Completions primitives for admitted model contracts."""

from collections.abc import Mapping

from branespace.plugin_api.contracts.models.infer_contextual_v1 import (
    MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_CONTRACT_ID,
    MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID,
    ContextualModelInferenceRequest,
)
from branespace.plugin_api.contracts.models.infer_structured_v1 import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
)
from branespace.plugin_api.contracts.models.infer_v1 import (
    MODEL_INFER_CONTRACT_DIGEST,
    MODEL_INFER_CONTRACT_ID,
    MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
    MODEL_INFER_REQUEST_SCHEMA_ID,
    MODEL_INFER_RESPONSE_SCHEMA_ID,
    ModelInferenceRequest,
    ModelInferenceResponse,
    selected_model_id,
)
from branespace.plugin_api.model_context import image_free_messages

from mistral_provider.api import PLUGIN_ID, PROVIDER_ID, MistralProviderError, valid_model_id

# Mistral's vision guide: PNG, JPEG, WEBP and single-frame GIF.
IMAGE_MEDIA_TYPES = frozenset(("image/png", "image/jpeg", "image/webp", "image/gif"))
# model_length means the model's total context window ended the output.
STOP_REASONS = {
    "stop": "complete",
    "length": "max_output_tokens",
    "model_length": "max_output_tokens",
}


def content_parts(blocks):
    """Only already-validated text and inline image artifacts cross this boundary."""
    parts = []
    for block in blocks:
        if block["type"] == "text":
            parts.append({"type": "text", "text": block["text"]})
        elif (
            block["type"] == "artifact"
            and block["media_type"] in IMAGE_MEDIA_TYPES
            and block["encoding"] == "base64"
        ):
            # The documented inline form: a base64 data URL string. No artifact
            # identity, display name, file path or remote URL is sent.
            parts.append(
                {
                    "type": "image_url",
                    "image_url": f"data:{block['media_type']};base64,{block['data']}",
                }
            )
        else:
            raise MistralProviderError()
    return parts


def parse_base(payload):
    contextual = any(
        isinstance(block, Mapping) and block.get("type") == "artifact"
        for block in payload.get("input", ())
    )
    return (ContextualModelInferenceRequest if contextual else ModelInferenceRequest).from_payload(
        payload
    )


def base_native(value):
    model = selected_model_id(value)
    if not valid_model_id(model):
        raise MistralProviderError()
    native = {
        "model": model,
        "messages": [{"role": "user", "content": content_parts(value["input"])}],
        "stream": False,
    }
    generation = value.get("generation", {})
    if "max_output_tokens" in generation:
        native["max_tokens"] = generation["max_output_tokens"]
    return native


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


def assistant_message(raw, aliases):
    if (
        type(aliases) is not frozenset
        or not aliases
        or not all(valid_model_id(value) for value in aliases)
        or type(raw) is not dict
        or raw.get("model") not in aliases
        or type(raw.get("choices")) is not list
        or len(raw["choices"]) != 1
    ):
        raise MistralProviderError()
    choice = raw["choices"][0]
    if type(choice) is not dict or choice.get("index", 0) != 0:
        raise MistralProviderError()
    message, reason = choice.get("message"), choice.get("finish_reason")
    if (
        type(message) is not dict
        or message.get("role") != "assistant"
        or message.get("prefix") not in (None, False)
        or type(reason) is not str
    ):
        raise MistralProviderError()
    return message, reason


def message_text(message):
    content = message.get("content")
    if content is None:
        return ""
    if type(content) is str:
        return content
    if type(content) is not list:
        raise MistralProviderError()
    texts = []
    for chunk in content:
        if type(chunk) is not dict:
            raise MistralProviderError()
        if chunk.get("type") == "text" and type(chunk.get("text")) is str:
            texts.append(chunk["text"])
        elif chunk.get("type") == "thinking" and type(chunk.get("thinking")) is list:
            # Private reasoning stays inside the adapter; it is never output.
            continue
        else:
            raise MistralProviderError()
    return "".join(texts)


def text_response(raw, parsed, aliases):
    message, reason = assistant_message(raw, aliases)
    if message.get("tool_calls") or reason not in STOP_REASONS:
        raise MistralProviderError()
    stop = STOP_REASONS[reason]
    text = message_text(message)
    if stop == "complete" and not text:
        raise MistralProviderError()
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


def register_contracts(context, provider_id=PROVIDER_ID):
    for contract_id, contract_digest in (
        (MODEL_INFER_CONTRACT_ID, MODEL_INFER_CONTRACT_DIGEST),
        (MODEL_INFER_CONTEXTUAL_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST),
        (MODEL_INFER_STRUCTURED_CONTRACT_ID, MODEL_INFER_STRUCTURED_CONTRACT_DIGEST),
    ):
        context.declare_provider_contract(
            provider_id=provider_id,
            steward_plugin_id=MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
            contract_id=contract_id,
            contract_digest=contract_digest,
        )
