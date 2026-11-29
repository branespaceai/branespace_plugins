"""Inert registration and exact model capability execution for the xAI provider."""

from contextlib import suppress

from branespace.plugin_api.model_context import model_native_payload
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from xai_provider import images
from xai_provider.api import (
    CONNECTION_TYPE,
    INFERENCE_TIMEOUT_SECONDS,
    PROVIDER_ID,
    XaiProviderError,
    request_json,
    require_settings,
)
from xai_provider.context import prepare_model_request, select_image_input
from xai_provider.discovery import resolve_account_catalog, resolve_model_options
from xai_provider.protocol import (
    native_request,
    record_usage,
    register_contracts,
    translate_response,
)
from xai_provider.transport import XaiHttpTransportError


def register(context):
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name="model.infer",
        risk_class="high",
        handler=handle_model_infer,
        model_request_preparer=prepare_model_request,
    )
    register_contracts(context, provider_id=PROVIDER_ID)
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
    images.register(context)


def handle_model_infer(request, context):
    try:
        kind, parsed, native = native_request(request.payload)
    except XaiProviderError:
        # Invalid or unsupported input is rejected before any connection access.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    prepared = getattr(context, "model_request_prepared", False) is True
    if prepared:
        # Core accepts a typed result for a prepared request only after this
        # handler took custody of it, so custody comes before the connection is
        # read. Taking custody is local: nothing has been sent yet. When Core
        # refuses the release, it reports that refusal itself.
        try:
            native = model_native_payload(context, request.payload, native)
        except Exception:
            return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    try:
        connection = context.require_default_connection(CONNECTION_TYPE)
        require_settings(connection.settings)
    except Exception:
        # The scoped connection is missing, changed or unusable: no request is sent.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    try:
        if not prepared:
            # Unknown support keeps the original images; no guess is made.
            with suppress(XaiHttpTransportError, XaiProviderError, TimeoutError):
                native = select_image_input(connection, native)
        # One dispatch only. An uncertain outcome is reported, never retried.
        raw = request_json(
            connection=connection,
            path="/responses",
            payload=native,
            timeout=INFERENCE_TIMEOUT_SECONDS,
        )
        result = translate_response(kind, parsed, raw)
    except PermissionError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    except TimeoutError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.TIMEOUT)
    except XaiHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    record_usage(context, raw)
    return result
