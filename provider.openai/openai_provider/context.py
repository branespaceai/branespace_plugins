"""Responses-native counting; unknown model capacities stay explicitly unknown."""

import json
from collections.abc import Mapping

from branespace.plugin_api.model_context import (
    ModelContextFacts,
    TokenCountKind,
    prepared_native_model_request,
)

COUNT_URL = "https://api.openai.com/v1/responses/input_tokens"
_COUNT_FIELDS = frozenset(
    (
        "conversation",
        "input",
        "instructions",
        "model",
        "parallel_tool_calls",
        "personality",
        "previous_response_id",
        "reasoning",
        "text",
        "tool_choice",
        "tools",
        "truncation",
    )
)


def native_request(payload):
    from openai_function_tools import is_tool_request, parse_request, responses_payload

    from . import _model_inference_request, _openai_request_payload

    if isinstance(payload, Mapping) and "result_schema" in payload:
        from openai_structured_outputs import parse_request, responses_payload

        native = responses_payload(parse_request(payload))
    elif is_tool_request(payload):
        parsed, base = parse_request(payload)
        native = responses_payload(parsed, _openai_request_payload(_model_inference_request(base)))
    else:
        native = _openai_request_payload(_model_inference_request(payload))
    native["truncation"] = "disabled"
    return native


def prepare_model_request(request, context):
    from . import OPENAI_CONNECTION_TYPE_ID, _openai_organization_id, _post_openai_json

    native = native_request(request.payload)
    if (
        getattr(context, "model_response_streaming", False) is True
        and "tool_definitions" not in request.payload
        and "result_schema" not in request.payload
    ):
        native["stream"] = True
    connection = context.require_default_connection(OPENAI_CONNECTION_TYPE_ID)
    count_payload = {key: value for key, value in native.items() if key in _COUNT_FIELDS}
    from branespace_openai_http_transport import _HTTP_TRANSPORT_MAX_INPUT_BYTES

    # A counter request must fit its existing transport frame (base64 plus
    # headers). Oversize input is reduced locally before any counter disclosure.
    body_budget = _HTTP_TRANSPORT_MAX_INPUT_BYTES * 3 // 4 - 64 * 1024
    if len(json.dumps(count_payload, separators=(",", ":")).encode()) > body_budget:
        return prepared_native_model_request(
            core_request=request.payload,
            native_request=native,
            facts=ModelContextFacts("openai.models.capacity-unreported"),
            input_tokens=None,
            kind=TokenCountKind.UNSUPPORTED,
            method="openai.responses.input_tokens",
        )
    counted = _post_openai_json(
        url=COUNT_URL,
        payload=count_payload,
        api_key=connection.require_secret("api_key").reveal(),
        organization_id=_openai_organization_id(connection.settings),
        timeout=30,
    )
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        facts=ModelContextFacts("openai.models.capacity-unreported"),
        input_tokens=counted.get("input_tokens"),
        kind=TokenCountKind.MEASURED,
        method="openai.responses.input_tokens",
    )
