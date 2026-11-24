"""Inert registration and exact ordinary model capability execution."""

from collections.abc import Mapping
from contextlib import suppress

from branespace.plugin_api.contracts.models.embed_v1 import (
    MODEL_EMBED_CONTRACT_DIGEST,
    MODEL_EMBED_CONTRACT_ID,
    MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
)
from branespace.plugin_api.model_context import (
    model_native_payload,
    parse_model_context_facts,
    send_on_model_connection,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from vllm_provider.api import CONNECTION_TYPE, EMBEDDING_PROVIDER_ID, PROVIDER_ID, request_json
from vllm_provider.context import measure_input, prepare_model_request
from vllm_provider.discovery import (
    context_facts,
    model_cards,
    resolve_account_catalog,
    resolve_model_options,
    response_model_ids,
)
from vllm_provider.embedding import handle_model_embed, resolve_embedding_options
from vllm_provider.protocol import (
    native_request,
    register_contracts,
    translate_response,
    without_images,
)
from vllm_provider.transport import VllmHttpTransportError, VllmImageInputUnsupported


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
        native = model_native_payload(context, request.payload, native)
        connection = context.require_default_connection(CONNECTION_TYPE)
        model = native["model"]
        cards = model_cards(connection)
        aliases = response_model_ids(cards, model)
        card = cards[model]

        def verify_target(bound, remaining):
            fresh = model_cards(bound, min(10, remaining))
            if response_model_ids(fresh, model) != aliases or any(
                fresh[model].get(field) != card.get(field)
                for field in ("root", "parent", "max_model_len")
            ):
                raise VllmHttpTransportError("resource_unavailable")

        def recount(bound, body, remaining):
            facts = parse_model_context_facts(context_facts(card))
            return measure_input(bound, body, facts, remaining, plain=False)[0]

        raw = send_on_model_connection(
            context,
            request.payload,
            native,
            alternative=without_images(native),
            connection=connection,
            connection_type=CONNECTION_TYPE,
            rejection=VllmImageInputUnsupported,
            verify_target=verify_target,
            send=lambda bound, body, left: request_json(
                connection=bound, path="v1/chat/completions", payload=body, timeout=left
            ),
            measure=recount,
            timeout=300,
        )
        result = translate_response(raw, parsed, response_model_ids=aliases)
        record_usage(context, raw)
        return result
    except PermissionError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    except TimeoutError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.TIMEOUT)
    except VllmHttpTransportError as error:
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
