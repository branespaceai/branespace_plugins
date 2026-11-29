"""Capacity from the account model list and explicit estimates for the exact body."""

import json
from collections.abc import Mapping

from branespace.plugin_api.model_context import (
    TokenCountKind,
    image_free_messages,
    measure_image_input,
    native_request_bytes,
    parse_model_context_facts,
    prepared_native_model_request,
    requested_reasoning_effort,
)

from deepseek_provider import protocol, structured, tools
from deepseek_provider.api import CONNECTION_TYPE, require_settings
from deepseek_provider.catalog import context_facts, effort_fields, image_support, model_cards

# https://api-docs.deepseek.com/guides/vision states an upper bound of 1024 tokens
# per image after resizing; the token usage page calls this an estimate.
IMAGE_TOKEN_RESERVE = 1024
ACCOUNTING_METHOD = "deepseek.native-json-bytes-plus-image-reserve.v1"
# No definitive image-rejection signal is documented, so nothing is caught as one
# and no image-free alternative is ever released after a failed image request.
NO_IMAGE_REJECTION = ()


def build_native(payload):
    """Return the request kind, its validated form and the complete native body."""
    if isinstance(payload, Mapping) and "result_schema" in payload:
        request = structured.parse_request(payload)
        return "structured", request, structured.native_request(request)
    if tools.is_tool_request(payload):
        request = tools.parse_request(payload)
        return "tools", request, tools.native_request(request)
    request_schema, native = protocol.native_request(payload)
    return "text", request_schema, native


def apply_effort(kind, native, card, effort):
    # Tool rounds keep thinking disabled; see tools.native_request.
    if kind != "tools":
        native.update(effort_fields(native["model"], card, effort))


def without_images(native):
    return image_free_messages(native, is_image=lambda part: part.get("type") == "image_url")


def estimate_input_tokens(native):
    """UTF-8 bytes of the serialized body plus the documented per-image bound.

    DeepSeek offers no remote token counter. Bytes over-count its stated ratios
    (about 0.3 tokens per English and 0.6 per Chinese character), so this stays
    an explicitly labelled estimate; base64 image data is never counted as text.
    """
    measured = json.loads(native_request_bytes(native))
    images = 0
    for message in measured.get("messages", ()):
        parts = message.get("content")
        if not isinstance(parts, list):
            continue
        for part in parts:
            if isinstance(part, dict) and part.get("type") == "image_url":
                images += 1
                part["image_url"] = {"url": "<image>"}
    return len(native_request_bytes(measured)) + images * IMAGE_TOKEN_RESERVE


def model_card(connection, model, timeout=10.0):
    return model_cards(connection, timeout).get(model)


def prepare_model_request(request, context):
    kind, _, native = build_native(request.payload)
    connection = context.require_default_connection(CONNECTION_TYPE)
    require_settings(connection.settings)
    # An unlisted model, such as a manually entered or retired alias, keeps
    # unknown capacity and image support instead of borrowing another model's.
    card = model_card(connection, native["model"])
    apply_effort(kind, native, card, requested_reasoning_effort(context, connection.settings))
    supported = image_support(card)
    native, alternative, tokens = measure_image_input(
        native,
        without_images(native) if supported is False else None,
        image_supported=supported,
        rejection=NO_IMAGE_REJECTION,
        measure=lambda body, _remaining: estimate_input_tokens(body),
        timeout=30,
    )
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        image_fallback=alternative,
        facts=parse_model_context_facts(context_facts(card)),
        input_tokens=tokens,
        kind=TokenCountKind.ESTIMATED,
        method=ACCOUNTING_METHOD,
    )
