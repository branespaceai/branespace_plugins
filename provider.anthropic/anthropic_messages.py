"""Translate the closed Core inference contract to Anthropic Messages."""

from __future__ import annotations

import json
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

PROVIDER_ID = "ai.branespace.provider.anthropic.default"
PLUGIN_ID = "ai.branespace.provider.anthropic"
CONNECTION_TYPE_ID = PLUGIN_ID + ".connection.account"
MESSAGES_URL = "https://api.anthropic.com/v1/messages"
CATALOG_URL = "https://api.anthropic.com/v1/models?limit=256"
API_VERSION = "2023-06-01"
DEFAULT_MAX_OUTPUT_TOKENS = 4096
RASTER_MEDIA_TYPES = frozenset(("image/jpeg", "image/png", "image/gif", "image/webp"))


class AnthropicProviderError(ValueError):
    """A content-safe adapter failure."""


def require_model_id(value: object) -> str:
    if (
        type(value) is not str
        or not value
        or value != value.strip()
        or len(value) > 255
        or any(ord(character) < 33 or ord(character) > 126 for character in value)
    ):
        raise AnthropicProviderError("invalid model id")
    return value


def require_settings(value: object) -> None:
    if not isinstance(value, Mapping) or set(value) - {"base_url", "reasoning_effort"}:
        raise AnthropicProviderError("unsupported connection settings")
    endpoint = value.get("base_url", "https://api.anthropic.com")
    if not isinstance(endpoint, str) or endpoint.removesuffix("/") not in (
        "https://api.anthropic.com",
        "https://api.anthropic.com/v1",
        MESSAGES_URL,
    ):
        raise AnthropicProviderError("unsupported provider endpoint")


def request_payload(payload: object) -> tuple[dict[str, object], str]:
    contextual = isinstance(payload, Mapping) and any(
        isinstance(block, Mapping) and block.get("type") == "artifact"
        for block in payload.get("input", ())
    )
    parsed = (
        ContextualModelInferenceRequest.from_payload(payload)
        if contextual
        else ModelInferenceRequest.from_payload(payload)
    )
    model_id = require_model_id(selected_model_id(parsed.payload))
    content = []
    for block in parsed.payload["input"]:
        if block["type"] == "text":
            content.append({"type": "text", "text": block["text"]})
        elif block["media_type"] in RASTER_MEDIA_TYPES:
            content.append(
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": block["media_type"],
                        "data": block["data"],
                    },
                }
            )
        else:
            # Never reinterpret arbitrary attachment bytes as instructions.
            raise AnthropicProviderError("unsupported contextual media type")
    generation = parsed.payload.get("generation", {})
    native = {
        "model": model_id,
        "max_tokens": generation.get("max_output_tokens", DEFAULT_MAX_OUTPUT_TOKENS),
        "messages": [{"role": "user", "content": content}],
        "stream": False,
    }
    return native, (
        MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID if contextual else MODEL_INFER_REQUEST_SCHEMA_ID
    )


def decode_json(data: bytes) -> dict[str, object]:
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError
            result[key] = value
        return result

    def invalid_constant(_):
        raise ValueError

    try:
        result = json.loads(
            data.decode("utf-8"), object_pairs_hook=object_pairs, parse_constant=invalid_constant
        )
    except ValueError, UnicodeError, RecursionError:
        raise AnthropicProviderError("provider response was invalid") from None
    if type(result) is not dict:
        raise AnthropicProviderError("provider response was invalid")
    return result


def message_content(response: dict[str, object]) -> tuple[list[str], str]:
    if response.get("type") != "message" or response.get("role") != "assistant":
        raise AnthropicProviderError("provider response was invalid")
    require_model_id(response.get("model"))
    blocks = response.get("content")
    if type(blocks) is not list:
        raise AnthropicProviderError("provider response was invalid")
    texts = []
    for block in blocks:
        if type(block) is not dict:
            raise AnthropicProviderError("provider response was invalid")
        if block.get("type") == "text" and type(block.get("text")) is str:
            texts.append(block["text"])
        elif block.get("type") == "thinking" and all(
            type(block.get(key)) is str for key in ("thinking", "signature")
        ):
            # Single-turn text inference exposes only final text. No signatures
            # are persisted or reconstructed into a subsequent native exchange.
            continue
        elif block.get("type") == "redacted_thinking" and type(block.get("data")) is str:
            continue
        else:
            raise AnthropicProviderError("unsupported provider response block")
    stop = response.get("stop_reason")
    if stop not in (
        "end_turn",
        "max_tokens",
        "stop_sequence",
        "refusal",
    ):
        raise AnthropicProviderError("unsupported provider stop reason")
    return texts, stop


def response_payload(response: dict[str, object], *, request_schema: str) -> dict[str, object]:
    texts, stop = message_content(response)
    stop_reason = {
        "end_turn": "complete",
        "max_tokens": "max_output_tokens",
        "stop_sequence": "provider_stopped",
        "refusal": "provider_stopped",
    }[stop]
    if not texts and stop == "end_turn":
        raise AnthropicProviderError("provider response has no final text")
    result = {
        "schema_version": 1,
        "output": [{"type": "text", "text": "\n\n".join(texts)}],
        "stop_reason": stop_reason,
        "usage": {},
        "provider_trace": {
            "provider_id": PROVIDER_ID,
            "provider_plugin_id": PLUGIN_ID,
            "request_schema": request_schema,
            "response_schema": MODEL_INFER_RESPONSE_SCHEMA_ID,
        },
    }
    ModelInferenceResponse.from_payload(result)
    return result


def record_usage(context, response: dict[str, object]) -> None:
    usage = response.get("usage")
    if type(usage) is not dict or not {"input_tokens", "output_tokens"} <= set(usage):
        return
    values = [
        usage.get(key, 0)
        for key in (
            "input_tokens",
            "cache_creation_input_tokens",
            "cache_read_input_tokens",
            "output_tokens",
        )
    ]
    if any(type(value) is not int or not 0 <= value <= 2**53 - 1 for value in values):
        return
    input_tokens = sum(values[:3])
    if input_tokens > 2**53 - 1:
        return
    try:
        context.record_native_stats(
            {"ai.tokens.input": input_tokens, "ai.tokens.output": values[3]}
        )
    except Exception:
        # Telemetry cannot turn a received result into an uncertain retry.
        return
