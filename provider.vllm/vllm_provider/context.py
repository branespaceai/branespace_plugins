"""Serving capacity and counting bind the complete unchanged native request."""

import json
from collections.abc import Mapping

from branespace.plugin_api.model_context import (
    TokenCountKind,
    measure_image_input,
    model_context_facts_payload,
    native_request_bytes,
    parse_model_context_facts,
    prepared_native_model_request,
)

from vllm_provider.api import CONNECTION_TYPE, VllmProviderError, parse_json, request_json
from vllm_provider.discovery import context_facts, require_model
from vllm_provider.transport import VllmImageInputUnsupported


def image_reserve(settings, model):
    default = settings.get("image_token_estimate", 4096)
    raw = settings.get("image_token_estimates", "{}")
    if type(raw) is not str or len(raw) > 65536:
        raise VllmProviderError()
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
        raise VllmProviderError()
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


def plain_text_chat(native):
    if "tools" in native or "response_format" in native:
        return False
    for message in native["messages"]:
        content = message.get("content")
        if isinstance(content, str):
            continue
        if not isinstance(content, list) or any(
            not isinstance(part, Mapping) or part.get("type") != "text" for part in content
        ):
            return False
    return True


def measure_input(connection, native, facts, timeout, *, plain):
    mode = connection.settings.get("native_token_counting", True)
    if type(mode) is not bool:
        raise VllmProviderError()
    estimate = estimate_input_tokens(native, connection.settings)
    if not mode:
        tokens, kind, method = (
            estimate,
            TokenCountKind.ESTIMATED,
            "vllm.native-json.image-reserve.v1",
        )
    else:
        # /tokenize runs the same chat preprocessing for model/messages. It does
        # not accept response_format/tool_choice; those paths never claim exactness.
        counting = {
            "model": native["model"],
            "messages": native["messages"],
            "add_generation_prompt": True,
        }
        if "tools" in native:
            counting["tools"] = native["tools"]
        raw = request_json(
            connection=connection,
            path="tokenize",
            payload=counting,
            timeout=timeout,
            max_response_bytes=32 * 1024 * 1024,
        )
        count, limit = raw.get("count"), raw.get("max_model_len")
        if (
            type(count) is not int
            or not 0 <= count <= 2**53 - 1
            or (limit is not None and (type(limit) is not int or not 1 <= limit <= 2**53 - 1))
        ):
            raise VllmProviderError()
        if limit is not None:
            existing = facts.context_window_tokens
            facts = parse_model_context_facts(
                model_context_facts_payload(
                    context_window_tokens=limit if existing is None else min(existing, limit)
                )
            )
        if plain:
            tokens, kind, method = count, TokenCountKind.MEASURED, "vllm.tokenize.chat.v1"
        else:
            # Preserve both measured template overhead and estimates for fields
            # which are absent from tokenizer schema / image accounting evidence.
            tokens = count + estimate
            kind, method = TokenCountKind.ESTIMATED, "vllm.tokenize-plus-native-estimate.v1"
    return tokens, kind, method, facts


def prepare_model_request(request, context):
    from vllm_provider.protocol import native_request, without_images

    _, native = native_request(request.payload)
    connection = context.require_default_connection(CONNECTION_TYPE)
    card = require_model(connection, native["model"])
    serving = parse_model_context_facts(context_facts(card))
    plain = plain_text_chat(native)
    native, alternative, (tokens, kind, method, facts) = measure_image_input(
        native,
        without_images(native),
        rejection=VllmImageInputUnsupported,
        timeout=30,
        measure=lambda body, left: measure_input(connection, body, serving, left, plain=plain),
    )
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        image_fallback=alternative,
        facts=facts,
        input_tokens=tokens,
        kind=kind,
        method=method,
    )
