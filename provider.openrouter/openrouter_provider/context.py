"""Explicitly estimated accounting bound to the complete unchanged native request.

OpenRouter documents no token-counting endpoint, so every measurement is an
exposed estimate: the UTF-8 size of the serialized native request plus a
configured reserve per image. It is not a tokenizer or a capacity claim.
"""

import json

from branespace.plugin_api.model_context import (
    TokenCountKind,
    native_request_bytes,
    parse_model_context_facts,
    prepared_native_model_request,
    requested_reasoning_effort,
)

from openrouter_provider.api import (
    CONNECTION_TYPE,
    MAX_INTEGER,
    OpenRouterProviderError,
    parse_json,
    require_settings,
)
from openrouter_provider.catalog import apply_effort, context_facts, image_support, model_card
from openrouter_provider.protocol import has_images, native_request, without_images
from openrouter_provider.transport import OpenRouterHttpTransportError

ACCOUNTING_METHOD = "openrouter.native-json.image-reserve.v1"


def image_reserve(settings, model):
    overrides = parse_json(settings["image_token_estimates"])
    if (
        type(overrides) is not dict
        or len(overrides) > 256
        or any(type(key) is not str or not key or len(key) > 255 for key in overrides)
        or any(
            type(value) is not int or not 1 <= value <= MAX_INTEGER for value in overrides.values()
        )
    ):
        raise OpenRouterProviderError()
    return overrides.get(model, settings["image_token_estimate"])


def estimate_input_tokens(native, settings):
    # Measuring a copy never removes image bytes from the actual request, and
    # base64 transport size is not counted as image text.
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
    return len(native_request_bytes(measured)) + (
        images * image_reserve(settings, native["model"]) if images else 0
    )


def select_image_input(native, card):
    """Card evidence chooses text before dispatch; no error text is reinterpreted."""
    if image_support(card) is not False or not has_images(native):
        return native
    reduced = without_images(native)
    if reduced is None:
        # An image-only request to a text-only model is refused before sending.
        raise OpenRouterHttpTransportError("request_rejected")
    return reduced


def prepare_model_request(request, context):
    connection = context.require_default_connection(CONNECTION_TYPE)
    settings = require_settings(connection.settings)
    _, native = native_request(request.payload, settings)
    card = model_card(connection, native["model"], tools="tools" in native)
    apply_effort(native, card, requested_reasoning_effort(context, settings))
    native = select_image_input(native, card)
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        facts=parse_model_context_facts(context_facts(card)),
        input_tokens=estimate_input_tokens(native, settings),
        kind=TokenCountKind.ESTIMATED,
        method=ACCOUNTING_METHOD,
    )
