"""Preparation binds the complete native request with an explicit local estimate.

xAI offers no counter for a complete Responses request (its tokenize endpoint
takes plain text only), so this adapter sends no extra content to count it. The
estimate is the UTF-8 size of the serialized request with each image replaced by
an explicit per-image reserve. It is labelled an estimate, never a measurement.
"""

import json

from branespace.plugin_api.model_context import (
    TokenCountKind,
    model_context_facts_payload,
    native_request_bytes,
    parse_model_context_facts,
    prepared_native_model_request,
)

from xai_provider.api import (
    CONNECTION_TYPE,
    XaiProviderError,
    context_window,
    image_input_support,
    language_model,
    parse_json,
    require_settings,
)
from xai_provider.protocol import native_request, without_images

ACCOUNTING_METHOD = "xai.responses.utf8-bytes-plus-image-reserve.v1"
DEFAULT_IMAGE_TOKEN_ESTIMATE = 4096


def image_reserve(settings, model):
    default = settings.get("image_token_estimate", DEFAULT_IMAGE_TOKEN_ESTIMATE)
    raw = settings.get("image_token_estimates", "{}")
    if type(raw) is not str or len(raw) > 65536:
        raise XaiProviderError()
    overrides = parse_json(raw)
    if (
        type(overrides) is not dict
        or len(overrides) > 256
        or any(type(key) is not str or not key or len(key) > 255 for key in overrides)
        or any(
            type(value) is not int or not 1 <= value <= 2**53 - 1
            for value in (default, *overrides.values())
        )
    ):
        raise XaiProviderError()
    return overrides.get(model, default)


def estimate_input_tokens(native, settings):
    # Measuring a copy never removes image bytes or other fields from dispatch.
    measured = json.loads(native_request_bytes(native))
    images = 0
    for item in measured.get("input", ()):
        parts = item.get("content") if isinstance(item, dict) else None
        if not isinstance(parts, list):
            continue
        for part in parts:
            if isinstance(part, dict) and part.get("type") == "input_image":
                images += 1
                part["image_url"] = "<image>"
    reserve = image_reserve(settings, native["model"])
    return len(native_request_bytes(measured)) + images * reserve


def select_image_input(connection, native):
    """Use the text alternative only when account metadata says images are unsupported."""
    alternative = without_images(native)
    if alternative is None:
        return native
    supported = image_input_support(language_model(connection, native["model"]))
    return alternative if supported is False else native


def prepare_model_request(request, context):
    _, _, native = native_request(request.payload)
    connection = context.require_default_connection(CONNECTION_TYPE)
    require_settings(connection.settings)
    facts = parse_model_context_facts(
        model_context_facts_payload(
            context_window_tokens=context_window(connection, native["model"])
        )
    )
    native = select_image_input(connection, native)
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        facts=facts,
        input_tokens=estimate_input_tokens(native, connection.settings),
        kind=TokenCountKind.ESTIMATED,
        method=ACCOUNTING_METHOD,
    )
