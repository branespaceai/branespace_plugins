"""Account capacity and an explicit estimate bind the complete unchanged native request."""

import json

from branespace.plugin_api.model_context import (
    TokenCountKind,
    native_request_bytes,
    parse_model_context_facts,
    prepared_native_model_request,
)

from mistral_provider.api import CONNECTION_TYPE, image_token_reserves
from mistral_provider.catalog import context_facts, require_card, supports
from mistral_provider.codec import native_request
from mistral_provider.protocol import has_images, without_images
from mistral_provider.transport import MistralHttpTransportError

METHOD = "mistral.native-json-bytes.image-reserve.v1"


def image_reserve(settings, model):
    default, overrides = image_token_reserves(settings)
    return overrides.get(model, default)


def estimate_input_tokens(native, settings):
    # Mistral's API exposes no token-count operation. Every UTF-8 byte of the
    # serialized request counts as one token, and each image is replaced by an
    # explicit reserve. Measuring a copy never removes bytes from dispatch.
    measured = json.loads(native_request_bytes(native))
    images = 0
    for message in measured.get("messages", ()):
        content = message.get("content")
        if not isinstance(content, list):
            continue
        for part in content:
            if isinstance(part, dict) and part.get("type") == "image_url":
                images += 1
                part["image_url"] = "<image>"
    return len(native_request_bytes(measured)) + images * image_reserve(settings, native["model"])


def image_input(native, card, *, prepared=False):
    """Never send image bytes to a model whose live card reports no vision support.

    The text alternative carries an explicit notice. A prepared request was
    measured as it is, so it is refused rather than altered at dispatch.
    """
    if not has_images(native) or supports(card, "vision"):
        return native
    alternative = None if prepared else without_images(native)
    if alternative is None:
        raise MistralHttpTransportError("request_rejected")
    return alternative


def prepare_model_request(request, context):
    kind, _, native = native_request(request.payload)
    connection = context.require_default_connection(CONNECTION_TYPE)
    card = require_card(connection, native["model"], tools=kind == "tools")
    native = image_input(native, card)
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        facts=parse_model_context_facts(context_facts(card)),
        input_tokens=estimate_input_tokens(native, connection.settings),
        kind=TokenCountKind.ESTIMATED,
        method=METHOD,
    )
