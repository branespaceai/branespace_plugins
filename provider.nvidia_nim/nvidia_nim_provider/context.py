"""Estimate-only accounting bound to the complete, unchanged native request.

NVIDIA's hosted API documents no token-counting operation. The estimate is the
UTF-8 size of the native JSON with image data replaced by a placeholder, plus an
exposed per-image reserve. It is never a tokenizer result or a capacity guarantee.
"""

import json
from collections.abc import Mapping

from branespace.plugin_api.model_context import (
    TokenCountKind,
    native_request_bytes,
    parse_model_context_facts,
    prepared_native_model_request,
)

from nvidia_nim_provider.api import (
    CONNECTION_TYPE,
    MAX_SAFE_INTEGER,
    NvidiaNimProviderError,
    parse_json,
    require_settings,
)
from nvidia_nim_provider.catalog import context_facts
from nvidia_nim_provider.codec import native_request

# NVIDIA documents no per-image token cost for its hosted models. This is a
# conservative placeholder, not a vendor figure.
DEFAULT_IMAGE_TOKEN_ESTIMATE = 4096
ACCOUNTING_METHOD = "nvidia_nim.native-json-bytes.image-reserve.v1"


def image_reserve(settings, model):
    default = settings.get("image_token_estimate", DEFAULT_IMAGE_TOKEN_ESTIMATE)
    raw = settings.get("image_token_estimates", "{}")
    if type(raw) is not str or len(raw) > 65536:
        raise NvidiaNimProviderError()
    overrides = parse_json(raw)
    if (
        type(overrides) is not dict
        or len(overrides) > 256
        or any(
            type(key) is not str or not key or key != key.strip() or len(key) > 255
            for key in overrides
        )
        or any(
            type(value) is not int or not 1 <= value <= MAX_SAFE_INTEGER
            for value in (default, *overrides.values())
        )
    ):
        raise NvidiaNimProviderError()
    return overrides.get(model, default)


def estimate_input_tokens(native, settings):
    # Measuring a copy never removes image bytes, tools or schema from dispatch.
    measured = json.loads(native_request_bytes(native))
    images = 0
    for message in measured.get("messages", ()):
        parts = message.get("content")
        if not isinstance(parts, list):
            continue
        for part in parts:
            if isinstance(part, Mapping) and part.get("type") == "image_url":
                images += 1
                part["image_url"] = {"url": "<image>"}
    reserve = image_reserve(settings, native["model"]) if images else 0
    return len(native_request_bytes(measured)) + images * reserve


def prepare_model_request(request, context):
    _, _, native = native_request(request.payload)
    connection = context.require_default_connection(CONNECTION_TYPE)
    settings = require_settings(connection.settings)
    # Preparation is local: nothing is read from NVIDIA. The model list is not
    # in the API reference, omits models the reference documents and reports no
    # context window, so it neither gates a request nor supplies capacity. Core
    # uses its fallback or the user's per-model override. A documented max_tokens
    # cap is reported as the output token limit, so Core's prepared requests never
    # ask for more.
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        facts=parse_model_context_facts(context_facts(native["model"])),
        input_tokens=estimate_input_tokens(native, settings),
        kind=TokenCountKind.ESTIMATED,
        method=ACCOUNTING_METHOD,
    )
