"""Inert registration and exact ordinary model capability execution."""

from collections.abc import Mapping
from contextlib import suppress

from branespace.plugin_api.contracts.models.embed_v1 import (
    MODEL_EMBED_CONTRACT_DIGEST,
    MODEL_EMBED_CONTRACT_ID,
    MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
)
from branespace.plugin_api.model_context import model_native_payload, send_on_model_connection
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from llamacpp_provider.api import (
    CONNECTION_TYPE,
    EMBEDDING_PROVIDER_ID,
    PROVIDER_ID,
    LlamaCppProviderError,
    authentication,
    base_url,
    request_json,
)
from llamacpp_provider.catalog import (
    require_model,
    resolve_account_catalog,
    resolve_model_options,
    response_model_ids,
    served_model,
)
from llamacpp_provider.context import NO_IMAGE_REJECTION, measure_input, prepare_model_request
from llamacpp_provider.embedding import handle_model_embed, resolve_embedding_options
from llamacpp_provider.protocol import (
    has_images,
    native_request,
    register_contracts,
    translate_response,
    without_images,
)
from llamacpp_provider.transport import LlamaCppHttpTransportError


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
        provider_class="local_runtime",
        data_egress_class="local_process",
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
        provider_class="local_runtime",
        data_egress_class="local_process",
        connection_type_id=CONNECTION_TYPE,
    )
    context.declare_model_provider_options(
        provider_id=EMBEDDING_PROVIDER_ID,
        resolver=resolve_embedding_options,
    )


def handle_model_infer(request, context):
    try:
        parsed, native = native_request(request.payload)
    except LlamaCppProviderError:
        # A request this adapter cannot express (an image format llama-server
        # does not decode, for example) is refused before anything is read or sent.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    try:
        # Core's prepared request is released before the connection is resolved, so
        # every refusal from here on is a definite failure with nothing sent.
        native = model_native_payload(context, request.payload, native)
        connection = context.require_default_connection(CONNECTION_TYPE)
        base_url(connection.settings)
        authentication(connection.settings)
    except Exception:
        # No usable connection or settings: nothing is read or sent.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    try:
        model = native["model"]
        # A fresh read immediately before disclosure: the server must still serve it.
        served = require_model(served_model(connection), model)
        alternative = without_images(native)
        if has_images(native) and alternative is None and not served["vision"]:
            # Image-only input for a model without reported vision: nothing is sent.
            return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
        raw = send_on_model_connection(
            context,
            request.payload,
            native,
            alternative=alternative,
            connection=connection,
            connection_type=CONNECTION_TYPE,
            rejection=NO_IMAGE_REJECTION,
            image_supported=served["vision"],
            send=lambda bound, body, left: request_json(
                connection=bound, path="v1/chat/completions", payload=body, timeout=left
            ),
            measure=lambda bound, body, _left: measure_input(body, bound.settings)[0],
            timeout=300,
        )
        result = translate_response(
            raw, parsed, response_model_ids=response_model_ids(served, model)
        )
        record_usage(context, raw)
        return result
    except PermissionError:
        # A missing, revoked or malformed key while authentication is required.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    except TimeoutError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.TIMEOUT)
    except LlamaCppHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def record_usage(context, raw):
    usage = raw.get("usage", {})
    if not isinstance(usage, Mapping):
        return
    inputs, outputs = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if any(type(value) is not int or not 0 <= value <= 2**53 - 1 for value in (inputs, outputs)):
        return
    with suppress(Exception):
        context.record_native_stats({"ai.tokens.input": inputs, "ai.tokens.output": outputs})
