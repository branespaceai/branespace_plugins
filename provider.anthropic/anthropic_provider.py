"""Anthropic inference and scoped account catalog through public Core contracts."""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Mapping

from branespace.plugin_api.contracts.models.infer_contextual_v1 import (
    MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_CONTRACT_ID,
)
from branespace.plugin_api.contracts.models.infer_structured_v1 import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
)
from branespace.plugin_api.contracts.models.infer_v1 import (
    MODEL_INFER_CONTRACT_DIGEST,
    MODEL_INFER_CONTRACT_ID,
    MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
)
from branespace.plugin_api.model_context import model_native_payload
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

import anthropic_structured
from anthropic_context import prepare_model_request
from anthropic_discovery import catalog_maximum, catalog_payload, resolve_options
from anthropic_messages import (
    API_VERSION,
    CATALOG_URL,
    CONNECTION_TYPE_ID,
    MESSAGES_URL,
    PROVIDER_ID,
    AnthropicProviderError,
    decode_json,
    record_usage,
    request_payload,
    require_settings,
    response_payload,
)
from branespace_anthropic_http_transport import (
    AnthropicHttpTransportError,
    run_anthropic_http_transport_process,
)


def register(context) -> None:
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name="model.infer",
        risk_class="high",
        handler=handle_model_infer,
        model_request_preparer=prepare_model_request,
    )
    for contract_id, digest in (
        (MODEL_INFER_CONTRACT_ID, MODEL_INFER_CONTRACT_DIGEST),
        (MODEL_INFER_CONTEXTUAL_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST),
        (
            MODEL_INFER_STRUCTURED_CONTRACT_ID,
            MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
        ),
    ):
        context.declare_provider_contract(
            provider_id=PROVIDER_ID,
            steward_plugin_id=MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
            contract_id=contract_id,
            contract_digest=digest,
        )
    context.declare_model_inference_authority(
        provider_id=PROVIDER_ID,
        provider_class="cloud_api",
        data_egress_class="external_provider",
        connection_type_id=CONNECTION_TYPE_ID,
    )
    context.declare_model_provider_options(provider_id=PROVIDER_ID, resolver=resolve_options)
    context.declare_model_provider_account_catalog(
        provider_id=PROVIDER_ID, resolver=resolve_catalog
    )


def _request(connection, *, url: str, payload=None):
    require_settings(connection.settings)
    secret = connection.require_secret("api_key").reveal()
    if type(secret) is not str or not secret or any(ord(c) < 32 or ord(c) > 126 for c in secret):
        raise AnthropicProviderError("provider credential unavailable")
    return urllib.request.Request(
        url,
        data=None if payload is None else json.dumps(payload, allow_nan=False).encode("utf-8"),
        headers={
            "x-api-key": secret,
            "anthropic-version": API_VERSION,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="GET" if payload is None else "POST",
    )


def handle_model_infer(request, context):
    try:
        structured = None
        if isinstance(request.payload, Mapping) and "result_schema" in request.payload:
            structured = anthropic_structured.parse_request(request.payload)
            native = anthropic_structured.request_payload(structured)
            schema = None
        else:
            native, schema = request_payload(request.payload)
    except ValueError, TypeError, KeyError, RecursionError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    try:
        connection = context.require_default_connection(CONNECTION_TYPE_ID)
        native = model_native_payload(context, request.payload, native)
        request = _request(connection, url=MESSAGES_URL, payload=native)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    try:
        raw = run_anthropic_http_transport_process(request, timeout=120.0)
        response = decode_json(raw)
        result = (
            anthropic_structured.response_payload(response, request=structured)
            if structured is not None
            else response_payload(response, request_schema=schema)
        )
    except AnthropicHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except ValueError, TypeError, KeyError, RecursionError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    record_usage(context, response)
    return result


def resolve_catalog(query, context):
    maximum = catalog_maximum(query)
    try:
        connection = context.require_bound_connection()
        request = _request(connection, url=CATALOG_URL)
        raw = run_anthropic_http_transport_process(
            request, timeout=10.0, max_response_bytes=4 * 1024 * 1024
        )
        return catalog_payload(decode_json(raw), maximum=maximum)
    except Exception:
        # Discovery has no provider-failure result contract. Never expose a
        # secret reference, HTTP error body, or native endpoint diagnostics.
        raise AnthropicProviderError("provider catalog unavailable") from None
