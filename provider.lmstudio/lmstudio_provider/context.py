"""Loaded capacity and explicit estimates bind the complete unchanged native request."""

import json

from branespace.plugin_api.model_context import (
    TokenCountKind,
    measure_image_input,
    native_request_bytes,
    parse_model_context_facts,
    prepared_native_model_request,
)

from lmstudio_provider.api import CONNECTION_TYPE, LmStudioProviderError, parse_json
from lmstudio_provider.catalog import context_facts, model_instances, require_instance

ESTIMATE_METHOD = "lmstudio.native-json.image-reserve.v1"
# LM Studio documents no image-rejection error. The loaded model's reported
# vision capability decides before any disclosure, so no exception can
# authorize a second, image-free dispatch after a failed one.
NO_IMAGE_REJECTION = ()


def image_reserve(settings, model):
    default = settings.get("image_token_estimate", 4096)
    raw = settings.get("image_token_estimates", "{}")
    if type(raw) is not str or len(raw) > 65536:
        raise LmStudioProviderError()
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
        raise LmStudioProviderError()
    return overrides.get(model, default)


def estimate_input_tokens(native, settings):
    # Measuring a copy never removes image bytes or schema from actual dispatch.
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


def measure_input(native, settings):
    # LM Studio's HTTP APIs document no token counter: UTF-8 size of the complete
    # native request plus explicit per-image reserves, labelled as an estimate.
    return estimate_input_tokens(native, settings), TokenCountKind.ESTIMATED, ESTIMATE_METHOD


def prepare_model_request(request, context):
    from lmstudio_provider.protocol import native_request, without_images

    _, native = native_request(request.payload)
    connection = context.require_default_connection(CONNECTION_TYPE)
    instance = require_instance(
        model_instances(connection), native["model"], "llm", tools="tools" in native
    )
    native, alternative, (tokens, kind, method) = measure_image_input(
        native,
        without_images(native),
        rejection=NO_IMAGE_REJECTION,
        timeout=30,
        image_supported=instance["vision"],
        measure=lambda body, _left: measure_input(body, connection.settings),
    )
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        image_fallback=alternative,
        facts=parse_model_context_facts(context_facts(instance)),
        input_tokens=tokens,
        kind=kind,
        method=method,
    )
