"""Inert registration and exact model capability execution."""

from collections.abc import Mapping
from contextlib import suppress

from branespace.plugin_api.model_context import (
    model_native_payload,
    requested_reasoning_effort,
    send_on_model_connection,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from deepseek_provider import protocol, structured, tools
from deepseek_provider.api import (
    CHAT_URL,
    CONNECTION_TYPE,
    INFERENCE_TIMEOUT_SECONDS,
    PROVIDER_ID,
    DeepSeekProviderUnavailable,
    decode_json,
    http_request,
    require_settings,
)
from deepseek_provider.catalog import image_support, resolve_account_catalog, resolve_model_options
from deepseek_provider.context import (
    NO_IMAGE_REJECTION,
    apply_effort,
    build_native,
    estimate_input_tokens,
    model_card,
    prepare_model_request,
    without_images,
)
from deepseek_provider.transport import (
    DeepSeekHttpTransportError,
    run_deepseek_http_transport_process,
)


def register(context):
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name="model.infer",
        risk_class="high",
        handler=handle_model_infer,
        model_request_preparer=prepare_model_request,
    )
    protocol.register_contracts(context)
    tools.register_tool_contracts(context, provider_id=PROVIDER_ID)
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
        kind, parsed, native = build_native(request.payload)
    except ValueError, TypeError, KeyError, RecursionError:
        # Invalid or unsupported requests never reach the connection or the vault.
        return _failure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    prepared = getattr(context, "model_request_prepared", False) is True
    if prepared:
        # Core accepts a typed result for a prepared request only after this
        # handler took the exact prepared body, so it is taken before any
        # connection access, as in the vLLM template. Taking it is not sending it.
        try:
            native = model_native_payload(context, request.payload, native)
        except Exception:
            return _failure(CapabilityProviderFailureCode.ACCESS_DENIED)
    try:
        connection = context.require_default_connection(CONNECTION_TYPE)
        require_settings(connection.settings)
        card = None
        if not prepared:
            effort = requested_reasoning_effort(context, connection.settings)
            if (effort is not None and kind != "tools") or without_images(native) is not None:
                # Direct callers get the same model-list evidence as preparation.
                try:
                    card = model_card(connection, native["model"])
                except DeepSeekHttpTransportError, ValueError:
                    card = None
                apply_effort(kind, native, card, effort)
    except Exception:
        return _failure(CapabilityProviderFailureCode.ACCESS_DENIED)
    try:

        def send(bound, body, remaining):
            try:
                outgoing = http_request(bound, url=CHAT_URL, payload=body)
            except Exception:
                raise PermissionError("model connection unavailable") from None
            return run_deepseek_http_transport_process(outgoing, timeout=remaining)

        raw = send_on_model_connection(
            context,
            request.payload,
            native,
            alternative=without_images(native),
            connection=connection,
            connection_type=CONNECTION_TYPE,
            rejection=NO_IMAGE_REJECTION,
            send=send,
            measure=lambda _bound, body, _remaining: estimate_input_tokens(body),
            image_supported=image_support(card),
            timeout=INFERENCE_TIMEOUT_SECONDS,
        )
        response = decode_json(raw)
        if kind == "structured":
            result = structured.translate_response(response, request=parsed)
        elif kind == "tools":
            result = tools.translate_response(response)
        else:
            result = protocol.translate_response(response, request_schema=parsed)
    except PermissionError:
        return _failure(CapabilityProviderFailureCode.ACCESS_DENIED)
    except TimeoutError:
        return _failure(CapabilityProviderFailureCode.TIMEOUT)
    except DeepSeekHttpTransportError as error:
        return _failure(CapabilityProviderFailureCode(error.failure_code))
    except DeepSeekProviderUnavailable:
        return _failure(CapabilityProviderFailureCode.PROVIDER_UNAVAILABLE)
    except Exception:
        return _failure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    record_usage(context, response)
    return result


def record_usage(context, response):
    usage = response.get("usage")
    if not isinstance(usage, Mapping):
        return
    inputs, outputs = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if any(type(value) is not int or not 0 <= value <= 2**53 - 1 for value in (inputs, outputs)):
        return
    # Telemetry cannot turn a received result into an uncertain retry.
    with suppress(Exception):
        context.record_native_stats({"ai.tokens.input": inputs, "ai.tokens.output": outputs})
