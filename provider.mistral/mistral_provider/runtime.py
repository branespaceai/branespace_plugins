"""Inert registration and exact Mistral model capability execution."""

from collections.abc import Mapping
from contextlib import suppress

from branespace.plugin_api.contracts.models.embed_v1 import (
    MODEL_EMBED_CONTRACT_DIGEST,
    MODEL_EMBED_CONTRACT_ID,
    MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
)
from branespace.plugin_api.model_context import model_native_payload
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from mistral_provider.api import (
    CHAT_URL,
    CONNECTION_TYPE,
    EMBEDDING_PROVIDER_ID,
    MAX_SAFE_INTEGER,
    PROVIDER_ID,
    MistralProviderError,
    request_json,
)
from mistral_provider.catalog import (
    require_card,
    resolve_account_catalog,
    resolve_model_options,
    response_model_ids,
)
from mistral_provider.codec import native_request, translate_response
from mistral_provider.context import image_input, prepare_model_request
from mistral_provider.embedding import handle_model_embed, resolve_embedding_options
from mistral_provider.protocol import register_contracts
from mistral_provider.tools import register_tool_contracts
from mistral_provider.transport import MistralHttpTransportError

INFERENCE_TIMEOUT_SECONDS = 300
INFERENCE_MAX_RESPONSE_BYTES = 16 * 1024 * 1024


def register(context):
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name="model.infer",
        risk_class="high",
        handler=handle_model_infer,
        model_request_preparer=prepare_model_request,
    )
    register_contracts(context, provider_id=PROVIDER_ID)
    register_tool_contracts(context, provider_id=PROVIDER_ID)
    context.declare_model_inference_authority(
        provider_id=PROVIDER_ID,
        provider_class="cloud_api",
        data_egress_class="external_provider",
        connection_type_id=CONNECTION_TYPE,
    )
    context.declare_model_provider_options(provider_id=PROVIDER_ID, resolver=resolve_model_options)
    context.declare_model_provider_account_catalog(
        provider_id=PROVIDER_ID,
        resolver=resolve_account_catalog,
    )
    context.provide_capability(
        provider_id=EMBEDDING_PROVIDER_ID,
        capability_name="model.embed",
        risk_class="high",
        handler=handle_model_embed,
    )
    context.declare_provider_contract(
        provider_id=EMBEDDING_PROVIDER_ID,
        steward_plugin_id=MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=MODEL_EMBED_CONTRACT_ID,
        contract_digest=MODEL_EMBED_CONTRACT_DIGEST,
    )
    context.declare_model_embedding_authority(
        provider_id=EMBEDDING_PROVIDER_ID,
        provider_class="cloud_api",
        data_egress_class="external_provider",
        connection_type_id=CONNECTION_TYPE,
    )
    context.declare_model_provider_options(
        provider_id=EMBEDDING_PROVIDER_ID,
        resolver=resolve_embedding_options,
    )


def _failure(code):
    return CapabilityProviderFailure(code)


def _failure_for(error):
    if isinstance(error, PermissionError):
        return _failure(CapabilityProviderFailureCode.ACCESS_DENIED)
    if isinstance(error, TimeoutError):
        return _failure(CapabilityProviderFailureCode.TIMEOUT)
    if isinstance(error, MistralHttpTransportError):
        return _failure(CapabilityProviderFailureCode(error.failure_code))
    return _failure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def handle_model_infer(request, context):
    try:
        kind, parsed, native = native_request(request.payload)
    except Exception:
        # Invalid or unsupported requests are refused before any connection,
        # credential or network access.
        return _failure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    prepared = getattr(context, "model_request_prepared", False) is True
    model = native["model"]
    try:
        # Core accepts a typed result for a prepared request only after this
        # handler has taken it, so it is taken before the connection and any
        # network read. Taking it sends nothing.
        native = model_native_payload(context, request.payload, native)
        if not isinstance(native, Mapping) or native.get("model") != model:
            raise MistralProviderError()
    except Exception as error:
        return _failure_for(error)
    try:
        connection = context.require_default_connection(CONNECTION_TYPE)
    except Exception:
        return _failure(CapabilityProviderFailureCode.ACCESS_DENIED)
    try:
        card = require_card(connection, model, tools=kind == "tools")
        native = image_input(native, card, prepared=prepared)
        raw = request_json(
            connection=connection,
            url=CHAT_URL,
            payload=native,
            timeout=INFERENCE_TIMEOUT_SECONDS,
            max_response_bytes=INFERENCE_MAX_RESPONSE_BYTES,
        )
        result = translate_response(kind, raw, parsed, response_model_ids(card, model))
    except Exception as error:
        return _failure_for(error)
    record_usage(context, raw)
    return result


def record_usage(context, raw):
    usage = raw.get("usage", {})
    if not isinstance(usage, Mapping):
        return
    inputs, outputs = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if any(
        type(value) is not int or not 0 <= value <= MAX_SAFE_INTEGER for value in (inputs, outputs)
    ):
        return
    # Telemetry cannot turn a received result into an uncertain retry.
    with suppress(Exception):
        context.record_native_stats({"ai.tokens.input": inputs, "ai.tokens.output": outputs})
