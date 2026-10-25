"""Measure the complete Messages request under its existing model authority."""

import json
from collections.abc import Mapping

from branespace.plugin_api.model_context import (
    TokenCountKind,
    model_context_facts_payload,
    parse_model_context_facts,
    prepared_native_model_request,
)

import anthropic_structured
from anthropic_messages import CONNECTION_TYPE_ID, decode_json, request_payload


def native_request(payload):
    if isinstance(payload, Mapping) and "result_schema" in payload:
        return anthropic_structured.request_payload(anthropic_structured.parse_request(payload))
    return request_payload(payload)[0]


def prepare_model_request(request, context):
    from anthropic_provider import _request, run_anthropic_http_transport_process

    native = native_request(request.payload)
    connection = context.require_default_connection(CONNECTION_TYPE_ID)
    model = native["model"]
    metadata = decode_json(
        run_anthropic_http_transport_process(
            _request(connection, url="https://api.anthropic.com/v1/models/" + model),
            timeout=10.0,
        )
    )
    facts = parse_model_context_facts(
        model_context_facts_payload(
            model_revision=metadata.get("id"),
            context_window_tokens=metadata.get("max_input_tokens"),
            output_token_limit=metadata.get("max_tokens"),
        )
    )
    count_payload = {
        key: value for key, value in native.items() if key not in {"max_tokens", "stream"}
    }
    from branespace_anthropic_http_transport import _HTTP_TRANSPORT_MAX_INPUT_BYTES

    body_budget = _HTTP_TRANSPORT_MAX_INPUT_BYTES * 3 // 4 - 64 * 1024
    if len(json.dumps(count_payload, separators=(",", ":")).encode()) > body_budget:
        return prepared_native_model_request(
            core_request=request.payload,
            native_request=native,
            facts=facts,
            input_tokens=None,
            kind=TokenCountKind.UNSUPPORTED,
            method="anthropic.messages.count_tokens",
        )
    counted = decode_json(
        run_anthropic_http_transport_process(
            _request(
                connection,
                url="https://api.anthropic.com/v1/messages/count_tokens",
                payload=count_payload,
            ),
            timeout=30.0,
        )
    )
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        facts=facts,
        input_tokens=counted.get("input_tokens"),
        kind=TokenCountKind.ESTIMATED,
        method="anthropic.messages.count_tokens",
    )
