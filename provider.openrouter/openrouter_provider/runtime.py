"""Inert registration and exact ordinary model capability execution."""

from collections.abc import Mapping
from contextlib import suppress

from branespace.plugin_api.model_context import model_native_payload, requested_reasoning_effort
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from openrouter_provider import api
from openrouter_provider.api import CONNECTION_TYPE, PROVIDER_ID, require_settings
from openrouter_provider.catalog import (
    apply_effort,
    image_support,
    model_card,
    resolve_account_catalog,
    resolve_model_options,
    response_model_ids,
)
from openrouter_provider.context import prepare_model_request, select_image_input
from openrouter_provider.protocol import (
    has_images,
    parse_request,
    register_contracts,
    translate_response,
    with_preferences,
)
from openrouter_provider.transport import OpenRouterHttpTransportError

INFERENCE_TIMEOUT_SECONDS = 300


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
        provider_id=PROVIDER_ID,
        resolver=resolve_account_catalog,
    )


def failure(code):
    return CapabilityProviderFailure(CapabilityProviderFailureCode(code))


def handle_model_infer(request, context):
    try:
        parsed, native = parse_request(request.payload)
    except Exception:
        return failure("request_rejected")
    prepared = getattr(context, "model_request_prepared", False) is True
    if prepared:
        # Core accepts a typed result only once the exact prepared request has
        # been released to this handler, so it is taken before any network
        # read, as in the templates. Releasing it is not sending it.
        try:
            native = model_native_payload(context, request.payload, native)
        except Exception:
            return failure("access_denied")
    try:
        connection = context.require_default_connection(CONNECTION_TYPE)
        settings = require_settings(connection.settings)
    except Exception:
        return failure("access_denied")
    try:
        model = native["model"]
        card = model_card(connection, model, tools="tools" in native)
        if not prepared:
            native = with_preferences(native, settings)
            apply_effort(native, card, requested_reasoning_effort(context, settings))
            native = select_image_input(native, card)
        elif has_images(native) and image_support(card) is False:
            # The card dropped image input after preparation: send nothing.
            raise OpenRouterHttpTransportError("request_rejected")
        raw = api.request_json(
            connection=connection,
            url=api.CHAT_URL,
            payload=native,
            timeout=INFERENCE_TIMEOUT_SECONDS,
        )
        result = translate_response(raw, parsed, response_model_ids=response_model_ids(card, model))
    except PermissionError:
        return failure("access_denied")
    except TimeoutError:
        return failure("timeout")
    except OpenRouterHttpTransportError as error:
        return failure(error.failure_code)
    except Exception:
        return failure("provider_failed")
    record_usage(context, raw)
    return result


def record_usage(context, raw):
    usage = raw.get("usage", {})
    if not isinstance(usage, Mapping):
        return
    inputs, outputs = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if any(type(value) is not int or not 0 <= value <= 2**53 - 1 for value in (inputs, outputs)):
        return
    with suppress(Exception):
        # Telemetry cannot turn a received result into an uncertain retry.
        context.record_native_stats({"ai.tokens.input": inputs, "ai.tokens.output": outputs})
