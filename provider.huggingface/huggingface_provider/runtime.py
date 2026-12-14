"""Inert registration and exact Hugging Face router capability execution."""

from collections.abc import Mapping
from contextlib import suppress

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

from huggingface_provider.api import (
    CHAT_URL,
    CONNECTION_TYPE,
    MAX_SAFE_INTEGER,
    PROVIDER_ID,
    HuggingFaceProviderError,
    request_json,
    require_settings,
)
from huggingface_provider.catalog import model_route, resolve_account_catalog, resolve_model_options
from huggingface_provider.codec import native_request, routed_request, translate_response
from huggingface_provider.context import prepare_model_request
from huggingface_provider.tools import register_tool_contracts
from huggingface_provider.transport import HuggingFaceHttpTransportError

INFERENCE_TIMEOUT_SECONDS = 120
BASE_CONTRACTS = (
    (MODEL_INFER_CONTRACT_ID, MODEL_INFER_CONTRACT_DIGEST),
    (MODEL_INFER_CONTEXTUAL_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST),
    (MODEL_INFER_STRUCTURED_CONTRACT_ID, MODEL_INFER_STRUCTURED_CONTRACT_DIGEST),
)


def register(context):
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name="model.infer",
        risk_class="high",
        handler=handle_model_infer,
        model_request_preparer=prepare_model_request,
    )
    for contract_id, contract_digest in BASE_CONTRACTS:
        context.declare_provider_contract(
            provider_id=PROVIDER_ID,
            steward_plugin_id=MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
            contract_id=contract_id,
            contract_digest=contract_digest,
        )
    register_tool_contracts(context, provider_id=PROVIDER_ID)
    context.declare_model_inference_authority(
        provider_id=PROVIDER_ID,
        provider_class="cloud_api",
        data_egress_class="external_provider",
        connection_type_id=CONNECTION_TYPE,
    )
    context.declare_model_provider_options(provider_id=PROVIDER_ID, resolver=resolve_model_options)
    context.declare_model_provider_account_catalog(
        provider_id=PROVIDER_ID, resolver=resolve_account_catalog
    )


def _failure(code):
    return CapabilityProviderFailure(code)


def handle_model_infer(request, context):
    try:
        kind, parsed, native = native_request(request.payload)
    except HuggingFaceProviderError:
        return _failure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    except Exception:
        return _failure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    prepared = getattr(context, "model_request_prepared", False) is True
    try:
        # Take Core's prepared request before any step that can refuse. A refusal
        # after consumption is a definite pre-dispatch failure; an unconsumed
        # prepared request would make Core record the outcome as unknown.
        native = model_native_payload(context, request.payload, native)
        connection = context.require_default_connection(CONNECTION_TYPE)
        require_settings(connection.settings)
    except Exception:
        return _failure(CapabilityProviderFailureCode.ACCESS_DENIED)
    try:
        if not prepared:
            # Preparation already applied the router's evidence to the prepared
            # body. A direct call reads the same list here, before anything is sent.
            row, entries = model_route(connection, native["model"])
            native = routed_request(kind, native, row, entries)
        # Exactly one dispatch. A failure after it may have run is never retried.
        raw = request_json(
            connection=connection,
            url=CHAT_URL,
            payload=native,
            timeout=INFERENCE_TIMEOUT_SECONDS,
        )
        result = translate_response(kind, parsed, raw)
    except PermissionError:
        return _failure(CapabilityProviderFailureCode.ACCESS_DENIED)
    except TimeoutError:
        return _failure(CapabilityProviderFailureCode.TIMEOUT)
    except HuggingFaceHttpTransportError as error:
        return _failure(CapabilityProviderFailureCode(error.failure_code))
    except Exception:
        return _failure(CapabilityProviderFailureCode.PROVIDER_FAILED)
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
