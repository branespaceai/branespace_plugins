"""Stateless OpenRouter Chat Completions translation for admitted model contracts."""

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

from openrouter_provider import tools
from openrouter_provider.api import (
    PLUGIN_ID,
    PROVIDER_ID,
    OpenRouterProviderError,
    provider_preferences,
    raise_body_error,
    routable_model_id,
)
from openrouter_provider.structured import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
    ModelInferenceStructuredRequest,
    schema_instruction,
    structured_result,
)

IMAGE_TYPES = frozenset(("image/png", "image/jpeg", "image/webp", "image/gif"))
# Endpoints with 8,192 or fewer context tokens compress prompts by default,
# removing messages from the middle. Every request turns that off explicitly.
NO_PROMPT_COMPRESSION = {"id": "context-compression", "enabled": False}
UNSUPPORTED_OUTPUT = ("tool_calls", "function_call", "images", "audio", "annotations")


def input_parts(payload):
    """Only already-validated inline image artifacts cross this boundary."""
    parts = []
    for block in payload["input"]:
        if block["type"] == "text":
            parts.append({"type": "text", "text": block["text"]})
        elif block["media_type"] in IMAGE_TYPES:
            parts.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{block['media_type']};base64,{block['data']}"},
                }
            )
        else:
            raise OpenRouterProviderError()
    return parts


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


def parse_request(payload):
    """Validate the exact request and build its native form, without settings."""
    try:
        if not isinstance(payload, Mapping):
            raise OpenRouterProviderError()
        if tools.TOOL_FIELDS.intersection(payload):
            parsed = tools.parse(payload)
        elif "result_schema" in payload:
            parsed = ModelInferenceStructuredRequest.from_payload(payload)
        elif any(block.get("type") == "artifact" for block in payload.get("input", ())):
            parsed = ContextualModelInferenceRequest.from_payload(payload)
        else:
            parsed = ModelInferenceRequest.from_payload(payload)
        value = parsed.payload
        model = selected_model_id(value)
        if not routable_model_id(model):
            raise OpenRouterProviderError()
        if isinstance(parsed, ModelInferenceStructuredRequest):
            messages = [
                {"role": "system", "content": schema_instruction(parsed)},
                {
                    "role": "user",
                    "content": [{"type": "text", "text": text} for text in parsed.text_inputs],
                },
            ]
        else:
            messages = [{"role": "user", "content": input_parts(value)}]
        native = {
            "model": model,
            "messages": messages,
            "stream": False,
            "plugins": [dict(NO_PROMPT_COMPRESSION)],
        }
        generation = value.get("generation", {})
        if "max_output_tokens" in generation:
            native["max_completion_tokens"] = generation["max_output_tokens"]
        if tools.TOOL_FIELDS.intersection(value):
            native.update(tools.chat_fields(value, native["messages"]))
        return parsed, native
    except ValueError, TypeError, KeyError, AttributeError, RecursionError:
        raise OpenRouterProviderError() from None


def with_preferences(native, settings):
    preferences = provider_preferences(settings)
    if "tools" in native:
        preferences["require_parameters"] = True
    return native | {"provider": preferences} if preferences else native


def native_request(payload, settings):
    parsed, native = parse_request(payload)
    return parsed, with_preferences(native, settings)


def response_message(raw, aliases, *, tool_request=False):
    if type(raw) is not dict:
        raise OpenRouterProviderError()
    if raw.get("error") is not None:
        raise_body_error(raw)
    choices = raw.get("choices")
    if (
        type(aliases) is not frozenset
        or type(raw.get("model")) is not str
        or raw["model"] not in aliases
        or type(choices) is not list
        or len(choices) != 1
    ):
        raise OpenRouterProviderError()
    choice = choices[0]
    if type(choice) is not dict or choice.get("index", 0) != 0:
        raise OpenRouterProviderError()
    if choice.get("error") is not None:
        raise_body_error(choice)
    message, reason = choice.get("message"), choice.get("finish_reason")
    if type(message) is not dict or message.get("role") != "assistant":
        raise OpenRouterProviderError()
    if any(
        message.get(field)
        for field in UNSUPPORTED_OUTPUT
        if field != "tool_calls" or not tool_request
    ):
        raise OpenRouterProviderError()
    return message, reason


def message_text(message):
    content = message.get("content")
    if content is None or type(content) is str:
        return content
    if type(content) is list and all(
        type(part) is dict and part.get("type") == "text" and type(part.get("text")) is str
        for part in content
    ):
        return "".join(part["text"] for part in content)
    raise OpenRouterProviderError()


def translate_response(raw, parsed, *, response_model_ids):
    """Translate the selected contract output and keep private reasoning in the adapter."""
    try:
        tool_request = bool(tools.TOOL_FIELDS.intersection(parsed.payload))
        message, reason = response_message(raw, response_model_ids, tool_request=tool_request)
        if tool_request:
            return tools.response(parsed.payload, message, reason, message_text(message))
        if reason not in ("stop", "length", "content_filter"):
            raise OpenRouterProviderError()
        text = message_text(message)
        refusal = message.get("refusal")
        if refusal is not None and type(refusal) is not str:
            raise OpenRouterProviderError()
        structured = isinstance(parsed, ModelInferenceStructuredRequest)
        if refusal:
            text, stop = "", "refused" if structured else "provider_stopped"
        elif reason == "content_filter":
            text, stop = "", "provider_stopped"
        elif reason == "length":
            text, stop = text or "", "max_output_tokens"
        elif text:
            stop = "complete"
        else:
            raise OpenRouterProviderError()
        if structured:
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
        raise OpenRouterProviderError() from None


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
