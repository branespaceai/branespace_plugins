"""Ordinary model capability contribution for Vertex."""

from collections.abc import Mapping
from contextlib import suppress

from branespace.plugin_api.contracts.models.infer_contextual_v1 import (
    MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_CONTRACT_ID,
    MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID,
    ContextualModelInferenceRequest,
)
from branespace.plugin_api.contracts.models.infer_v1 import (
    MODEL_INFER_CONTRACT_DIGEST,
    MODEL_INFER_CONTRACT_ID,
    MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
    MODEL_INFER_REQUEST_SCHEMA_ID,
    selected_model_id,
)
from branespace.plugin_api.model_context import (
    TokenCountKind,
    measure_image_input,
    model_native_payload,
    parse_model_context_facts,
    prepared_native_model_request,
    send_on_model_connection,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from vertex_provider.api import CONNECTION_TYPE, PROVIDER_ID, VertexProviderError, request_json
from vertex_provider.discovery import resolve_account_catalog, resolve_model_options
from vertex_provider.protocol import native_request, translate_response, without_images
from vertex_provider.structured import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
    structured_result,
)
from vertex_provider.transport import VertexHttpTransportError, VertexImageInputUnsupported


def register(context):
    from vertex_provider.images import register as register_images

    register_images(context)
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
        (MODEL_INFER_STRUCTURED_CONTRACT_ID, MODEL_INFER_STRUCTURED_CONTRACT_DIGEST),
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
        connection_type_id=CONNECTION_TYPE,
    )
    context.declare_model_provider_options(provider_id=PROVIDER_ID, resolver=resolve_model_options)
    context.declare_model_provider_account_catalog(
        provider_id=PROVIDER_ID, resolver=resolve_account_catalog
    )


def count_input(connection, model, native, timeout):
    count_payload = {name: value for name, value in native.items() if name != "generationConfig"}
    counted = request_json(
        connection=connection, path=model + ":countTokens", payload=count_payload, timeout=timeout
    )
    return counted.get("totalTokens")


def prepare_model_request(request, context):
    parsed, native, _ = native_request(request.payload)
    model = selected_model_id(parsed.payload)
    connection = context.require_default_connection(CONNECTION_TYPE)
    native, alternative, tokens = measure_image_input(
        native,
        without_images(native),
        rejection=VertexImageInputUnsupported,
        timeout=30,
        measure=lambda body, left: count_input(connection, model, body, left),
    )
    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        image_fallback=alternative,
        facts=parse_model_context_facts(None),
        input_tokens=tokens,
        kind=TokenCountKind.MEASURED,
        method="vertex.countTokens",
    )


def handle_model_infer(request, context):
    try:
        parsed, native, path = native_request(request.payload)
        native = model_native_payload(context, request.payload, native)
        connection = context.require_default_connection(CONNECTION_TYPE)
        raw = send_on_model_connection(
            context,
            request.payload,
            native,
            alternative=without_images(native),
            connection_type=CONNECTION_TYPE,
            connection=connection,
            rejection=VertexImageInputUnsupported,
            send=lambda bound, body, left: request_json(
                connection=bound, path=path, payload=body, timeout=left
            ),
            measure=lambda bound, body, left: count_input(
                bound, selected_model_id(parsed.payload), body, left
            ),
            timeout=300,
        )
        result = translate_response(
            raw,
            request_schema=(
                MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID
                if isinstance(parsed, ContextualModelInferenceRequest)
                else MODEL_INFER_REQUEST_SCHEMA_ID
            ),
        )
        if isinstance(request.payload, Mapping) and "result_schema" in request.payload:
            result = structured_result(parsed, result)
        record_usage(context, raw)
        return result
    except PermissionError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    except TimeoutError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.TIMEOUT)
    except VertexHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except ValueError, TypeError, KeyError, VertexProviderError, RecursionError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def record_usage(context, raw):
    usage = raw.get("usage", raw.get("usageMetadata", {}))
    if not isinstance(usage, Mapping):
        return
    inputs = usage.get("prompt_tokens", usage.get("inputTokens", usage.get("promptTokenCount")))
    outputs = usage.get(
        "completion_tokens", usage.get("outputTokens", usage.get("candidatesTokenCount"))
    )
    if any(type(v) is not int or not 0 <= v <= 2**53 - 1 for v in (inputs, outputs)):
        return
    thoughts = usage.get("thoughtsTokenCount", 0)
    if type(thoughts) is not int or not 0 <= thoughts <= 2**53 - 1 - outputs:
        return
    with suppress(Exception):
        context.record_native_stats(
            {"ai.tokens.input": inputs, "ai.tokens.output": outputs + thoughts}
        )
