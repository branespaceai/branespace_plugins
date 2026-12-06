"""Stateless llama-server Chat Completions translation for admitted model contracts."""

from collections.abc import Mapping

from branespace.plugin_api.contracts.models.infer_contextual_v1 import (
    MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_CONTRACT_ID,
    MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID,
    ContextualModelInferenceRequest,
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

from llamacpp_provider import tools
from llamacpp_provider.api import PLUGIN_ID, PROVIDER_ID, LlamaCppProviderError, valid_model_id
from llamacpp_provider.structured import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
    ModelInferenceStructuredRequest,
    structured_format,
    structured_result,
)

# llama-server decodes images with stb_image (JPEG, PNG, TGA, BMP, GIF, ...;
# read 2026-12-05), which has no WebP. Other formats are refused before sending.
IMAGE_MEDIA_TYPES = frozenset(("image/png", "image/jpeg", "image/gif"))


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
            raise LlamaCppProviderError()
    return parts


def user_content(parts):
    """Adjacent text blocks become one part joined by a blank line.

    How llama-server and each model's chat template join separate text parts
    is not documented. Text-only content is one plain string.
    """
    merged = []
    for part in parts:
        if part["type"] == "text" and merged and merged[-1]["type"] == "text":
            merged[-1] = {"type": "text", "text": merged[-1]["text"] + "\n\n" + part["text"]}
        else:
            merged.append(part)
    if len(merged) == 1 and merged[0]["type"] == "text":
        return merged[0]["text"]
    return merged


def flattened(native):
    return native | {
        "messages": [
            message | {"content": user_content(message["content"])}
            if message["role"] == "user" and type(message["content"]) is list
            else message
            for message in native["messages"]
        ]
    }


def _parse_base(payload):
    contextual = any(block.get("type") == "artifact" for block in payload.get("input", ()))
    return (ContextualModelInferenceRequest if contextual else ModelInferenceRequest).from_payload(
        payload
    )


def _is_image(part):
    return isinstance(part, Mapping) and part.get("type") == "image_url"


def without_images(native):
    reduced = image_free_messages(native, is_image=_is_image)
    return None if reduced is None else flattened(reduced)


def has_images(native):
    return any(
        isinstance(message, Mapping)
        and isinstance(message.get("content"), list)
        and any(_is_image(part) for part in message["content"])
        for message in native.get("messages", ())
    )


def native_request(payload):
    """Return the exact validated request and its complete native representation."""
    try:
        if not isinstance(payload, Mapping):
            raise LlamaCppProviderError()
        tool_request = bool(tools.TOOL_FIELDS.intersection(payload))
        if tool_request:
            parsed = tools.parse(payload)
        elif "result_schema" in payload:
            parsed = ModelInferenceStructuredRequest.from_payload(payload)
        else:
            parsed = _parse_base(payload)
        value = parsed.payload
        model = selected_model_id(value)
        if not valid_model_id(model) or (tool_request and "*" in model):
            raise LlamaCppProviderError()
        native = {
            "model": model,
            "messages": [{"role": "user", "content": user_content(input_parts(value))}],
            "stream": False,
        }
        generation = value.get("generation", {})
        if "max_output_tokens" in generation:
            # llama-server reports `max_tokens` among its generation settings.
            native["max_tokens"] = generation["max_output_tokens"]
        if isinstance(parsed, ModelInferenceStructuredRequest):
            native["response_format"] = structured_format(parsed)
        if tool_request:
            native.update(tools.chat_fields(value, native["messages"]))
        return parsed, native
    except ValueError, TypeError, KeyError, AttributeError, RecursionError:
        raise LlamaCppProviderError() from None


def response_message(raw, expected_model, response_model_ids=None):
    # The response names the requested model, which the pre-dispatch read proved
    # is the one model the server serves. Nothing replaces it in the request.
    aliases = frozenset({expected_model}) if response_model_ids is None else response_model_ids
    if (
        type(aliases) is not frozenset
        or expected_model not in aliases
        or not all(valid_model_id(value) for value in aliases)
    ):
        raise LlamaCppProviderError()
    if (
        type(raw) is not dict
        or type(raw.get("model")) is not str
        or raw["model"] not in aliases
        or raw.get("error") is not None
        or type(raw.get("choices")) is not list
        or len(raw["choices"]) != 1
    ):
        raise LlamaCppProviderError()
    choice = raw["choices"][0]
    if type(choice) is not dict or choice.get("index", 0) != 0 or choice.get("error") is not None:
        raise LlamaCppProviderError()
    message, reason = choice.get("message"), choice.get("finish_reason")
    if type(message) is not dict or message.get("role") != "assistant":
        raise LlamaCppProviderError()
    if message.get("audio") or message.get("images") or message.get("function_call"):
        raise LlamaCppProviderError()
    return message, reason


def translate_response(raw, parsed, *, response_model_ids=None):
    try:
        message, reason = response_message(
            raw, selected_model_id(parsed.payload), response_model_ids
        )
        if tools.TOOL_FIELDS.intersection(parsed.payload):
            return tools.response(parsed.payload, message, reason, message.get("content"))
        if message.get("tool_calls") or reason not in ("stop", "length", "content_filter"):
            raise LlamaCppProviderError()
        text = message.get("content")
        refusal = message.get("refusal")
        if refusal is not None and type(refusal) is not str:
            raise LlamaCppProviderError()
        if refusal or reason == "content_filter":
            text, stop = "", "provider_stopped"
        else:
            stop = "complete" if reason == "stop" else "max_output_tokens"
            if type(text) is not str or (stop == "complete" and not text):
                raise LlamaCppProviderError()
        if isinstance(parsed, ModelInferenceStructuredRequest):
            return structured_result(parsed, text, stop)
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
        raise LlamaCppProviderError() from None


def register_contracts(context, provider_id=PROVIDER_ID):
    for contract_id, contract_digest in (
        (MODEL_INFER_CONTRACT_ID, MODEL_INFER_CONTRACT_DIGEST),
        (MODEL_INFER_CONTEXTUAL_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST),
        (MODEL_INFER_STRUCTURED_CONTRACT_ID, MODEL_INFER_STRUCTURED_CONTRACT_DIGEST),
        *tools.TOOL_CONTRACTS,
    ):
        context.declare_provider_contract(
            provider_id=provider_id,
            steward_plugin_id=MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
            contract_id=contract_id,
            contract_digest=contract_digest,
        )
