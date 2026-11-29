"""Stateless Chat Completions translation for the text and image contracts."""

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

from deepseek_provider.api import (
    PLUGIN_ID,
    PROVIDER_ID,
    DeepSeekProviderError,
    DeepSeekProviderUnavailable,
    require_model_id,
    valid_model_id,
)

# https://api-docs.deepseek.com/guides/vision: JPEG, PNG, GIF and WebP inline.
IMAGE_MEDIA_TYPES = frozenset(("image/jpeg", "image/png", "image/gif", "image/webp"))
# Server-side search and URL tools are never declared by this adapter.
_SERVER_TOOL_FIELDS = ("server_tool_calls", "annotations")


def user_content(blocks):
    """Ordered text and admitted inline image parts; no artifact identity leaves."""
    parts = []
    for block in blocks:
        if block["type"] == "text":
            parts.append({"type": "text", "text": block["text"]})
        elif block["media_type"] in IMAGE_MEDIA_TYPES and block["encoding"] == "base64":
            parts.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{block['media_type']};base64,{block['data']}"},
                }
            )
        else:
            # Never reinterpret other attachment bytes as text or instructions.
            raise DeepSeekProviderError("unsupported contextual media type")
    return parts


def parse_request(payload):
    contextual = isinstance(payload, Mapping) and any(
        isinstance(block, Mapping) and block.get("type") == "artifact"
        for block in payload.get("input", ())
    )
    if contextual:
        return ContextualModelInferenceRequest.from_payload(payload), (
            MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID
        )
    return ModelInferenceRequest.from_payload(payload), MODEL_INFER_REQUEST_SCHEMA_ID


def native_request(payload):
    """Return the request schema and complete native body for text or image input."""
    parsed, request_schema = parse_request(payload)
    value = parsed.payload
    native = {
        "model": require_model_id(selected_model_id(value)),
        "messages": [{"role": "user", "content": user_content(value["input"])}],
        "stream": False,
    }
    generation = value.get("generation", {})
    if "max_output_tokens" in generation:
        native["max_tokens"] = generation["max_output_tokens"]
    return request_schema, native


def response_message(raw):
    """Validate the closed parts of one non-streaming completion envelope."""
    if (
        type(raw) is not dict
        or raw.get("object") != "chat.completion"
        or not valid_model_id(raw.get("model"))
        or type(raw.get("choices")) is not list
        or len(raw["choices"]) != 1
    ):
        raise DeepSeekProviderError()
    # The response name is protocol metadata, never proof of the remote model.
    choice = raw["choices"][0]
    if type(choice) is not dict or choice.get("index", 0) != 0:
        raise DeepSeekProviderError()
    message, reason = choice.get("message"), choice.get("finish_reason")
    if type(message) is not dict or message.get("role") != "assistant":
        raise DeepSeekProviderError()
    for field in ("content", "reasoning_content", "refusal"):
        if message.get(field) is not None and type(message[field]) is not str:
            raise DeepSeekProviderError()
    if any(message.get(field) for field in _SERVER_TOOL_FIELDS):
        raise DeepSeekProviderError()
    if reason == "insufficient_system_resource":
        raise DeepSeekProviderUnavailable()
    # reasoning_content is private chain-of-thought. It is checked for shape
    # only and never returned, persisted or sent back in a later request.
    return message, reason


def final_text(message, reason):
    """Map one assistant message without tool calls to text and a closed stop."""
    if message.get("tool_calls"):
        raise DeepSeekProviderError()
    text = message.get("content")
    if message.get("refusal") or reason == "content_filter":
        return "", "provider_stopped", bool(message.get("refusal"))
    if reason == "stop":
        if not isinstance(text, str) or not text:
            raise DeepSeekProviderError()
        return text, "complete", False
    if reason == "length":
        return text or "", "max_output_tokens", False
    raise DeepSeekProviderError()


def translate_response(raw, *, request_schema):
    try:
        text, stop, _ = final_text(*response_message(raw))
        return ModelInferenceResponse.from_payload(
            {
                "schema_version": 1,
                "output": [{"type": "text", "text": text}],
                "stop_reason": stop,
                "usage": {},
                "provider_trace": {
                    "provider_id": PROVIDER_ID,
                    "provider_plugin_id": PLUGIN_ID,
                    "request_schema": request_schema,
                    "response_schema": MODEL_INFER_RESPONSE_SCHEMA_ID,
                },
            }
        ).payload
    except DeepSeekProviderError:
        raise
    except ValueError, TypeError, KeyError, RecursionError:
        raise DeepSeekProviderError() from None


def register_contracts(context):
    for contract_id, contract_digest in (
        (MODEL_INFER_CONTRACT_ID, MODEL_INFER_CONTRACT_DIGEST),
        (MODEL_INFER_CONTEXTUAL_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST),
        (MODEL_INFER_STRUCTURED_CONTRACT_ID, MODEL_INFER_STRUCTURED_CONTRACT_DIGEST),
    ):
        context.declare_provider_contract(
            provider_id=PROVIDER_ID,
            steward_plugin_id=MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
            contract_id=contract_id,
            contract_digest=contract_digest,
        )
