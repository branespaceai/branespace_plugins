"""Measure the complete Messages request under its existing model authority."""

import json
from collections.abc import Mapping
from urllib.parse import quote

from branespace.plugin_api.model_context import (
    TokenCountKind,
    image_free_messages,
    measure_image_input,
    model_context_facts_payload,
    parse_model_context_facts,
    prepared_native_model_request,
    requested_reasoning_effort,
)

import anthropic_structured
from anthropic_messages import CONNECTION_TYPE_ID, decode_json, request_payload


def native_request(payload):
    if isinstance(payload, Mapping) and "result_schema" in payload:
        return anthropic_structured.request_payload(anthropic_structured.parse_request(payload))
    return request_payload(payload)[0]


def model_metadata(connection, model, timeout=10.0):
    from anthropic_provider import _request, run_anthropic_http_transport_process

    return decode_json(
        run_anthropic_http_transport_process(
            _request(connection, url="https://api.anthropic.com/v1/models/" + quote(model, safe="")),
            timeout=timeout,
        )
    )


def apply_effort(native, metadata, effort):
    capabilities = metadata.get("capabilities")
    if not isinstance(capabilities, Mapping):
        return
    levels = capabilities.get("effort")
    if isinstance(levels, Mapping) and levels.get("supported") is True:
        support = levels.get(effort)
        if isinstance(support, Mapping) and support.get("supported") is True:
            native.setdefault("output_config", {})["effort"] = effort


def without_images(native):
    return image_free_messages(native, is_image=lambda part: part.get("type") == "image")


def supports_image_input(metadata):
    if not isinstance(metadata.get("id"), str) or not metadata["id"]:
        return None
    capabilities = metadata.get("capabilities")
    image_input = capabilities.get("image_input") if isinstance(capabilities, Mapping) else None
    supported = image_input.get("supported") if isinstance(image_input, Mapping) else None
    return supported if type(supported) is bool else None


def count_input(connection, native, timeout):
    from anthropic_provider import _request, run_anthropic_http_transport_process
    from branespace_anthropic_http_transport import _HTTP_TRANSPORT_MAX_INPUT_BYTES

    payload = {key: value for key, value in native.items() if key not in {"max_tokens", "stream"}}
    body_budget = _HTTP_TRANSPORT_MAX_INPUT_BYTES * 3 // 4 - 64 * 1024
    if len(json.dumps(payload, separators=(",", ":")).encode()) > body_budget:
        return None, TokenCountKind.UNSUPPORTED
    counted = decode_json(
        run_anthropic_http_transport_process(
            _request(
                connection,
                url="https://api.anthropic.com/v1/messages/count_tokens",
                payload=payload,
            ),
            timeout=timeout,
        )
    )
    return counted.get("input_tokens"), TokenCountKind.ESTIMATED


def prepare_model_request(request, context):
    from branespace_anthropic_http_transport import AnthropicImageInputUnsupported

    native = native_request(request.payload)
    connection = context.require_default_connection(CONNECTION_TYPE_ID)
    metadata = model_metadata(connection, native["model"])
    apply_effort(native, metadata, requested_reasoning_effort(context, connection.settings))
    facts = parse_model_context_facts(
        model_context_facts_payload(
            model_revision=metadata.get("id"),
            context_window_tokens=metadata.get("max_input_tokens"),
            output_token_limit=metadata.get("max_tokens"),
        )
    )
    native, alternative, (tokens, kind) = measure_image_input(
        native,
        without_images(native),
        image_supported=supports_image_input(metadata),
        rejection=AnthropicImageInputUnsupported,
        measure=lambda body, left: count_input(connection, body, left),
        timeout=30,
    )
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        image_fallback=alternative,
        facts=facts,
        input_tokens=tokens,
        kind=kind,
        method="anthropic.messages.count_tokens",
    )
