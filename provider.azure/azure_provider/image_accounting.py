"""Explicit image token estimates for endpoints without an image tokenizer.

Image encodings are transport bytes, not text tokens. The per-image reserve is
an exposed estimate; exact-model overrides are independent of context capacity.
No input bytes are removed from the actual immutable dispatch request.
"""

import json
from collections.abc import Mapping

from branespace.plugin_api.model_context import native_request_bytes

DEFAULT_IMAGE_TOKEN_ESTIMATE = 4096


def image_token_estimate(settings, model):
    default = settings.get("image_token_estimate", DEFAULT_IMAGE_TOKEN_ESTIMATE)
    value = settings.get("image_token_estimates", "{}")
    if type(value) is not str or len(value) > 65536:
        raise ValueError("invalid image accounting settings")

    def unique(pairs):
        result = {}
        for key, item in pairs:
            if key in result:
                raise ValueError("duplicate image accounting setting")
            result[key] = item
        return result

    values = json.loads(value, object_pairs_hook=unique)
    if (
        type(values) is not dict
        or len(values) > 256
        or any(
            type(key) is not str or not key or key != key.strip() or len(key) > 255
            for key in values
        )
        or any(
            type(item) is not int or not 1 <= item <= 2**53 - 1
            for item in (default, *values.values())
        )
    ):
        raise ValueError("invalid image accounting settings")
    return values.get(model, default)


def estimate_input_tokens(native, settings):
    # Copy just for measurement. The caller seals the original complete request.
    measured = json.loads(native_request_bytes(native))
    count = 0
    for message in measured.get("messages", ()):
        for block in message.get("content", ()):
            if isinstance(block, Mapping) and block.get("type") == "image_url":
                block["image_url"]["url"] = "<image>"
                count += 1
    reserve = image_token_estimate(settings, native["model"]) if count else 0
    return len(native_request_bytes(measured)) + count * reserve
