"""Ordinary model capability contribution for Bedrock."""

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
)
from branespace.plugin_api.model_context import (
    TokenCountKind,
    model_native_payload,
    native_request_bytes,
    parse_model_context_facts,
    prepared_native_model_request,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from bedrock_provider.api import CONNECTION_TYPE, PROVIDER_ID, BedrockProviderError, request_json
from bedrock_provider.discovery import resolve_account_catalog, resolve_model_options
from bedrock_provider.image_accounting import estimate_input_tokens
from bedrock_provider.protocol import native_request, selected_model_id, translate_response
from bedrock_provider.structured import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
    structured_result,
)
from bedrock_provider.transport import BedrockHttpTransportError


def register(context):
    from bedrock_provider.images import register as register_images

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


def prepare_model_request(request, context):
    parsed, native, path = native_request(request.payload)
    # Pin the account during preparation, even when counting is local.
    connection = context.require_default_connection(CONNECTION_TYPE)
    # The runtime endpoint does not report the selected deployment's capacity.
    # Leave it unknown so the exact configured per-model/fallback policy applies.
    facts = parse_model_context_facts(None)
    tokens, kind, method = (
        len(native_request_bytes(native)),
        TokenCountKind.ESTIMATED,
        "bedrock.native-json.utf8-bytes",
    )

    estimated = connection.settings.get("use_image_token_estimates", False)
    if type(estimated) is not bool:
        raise BedrockProviderError()
    if isinstance(parsed, ContextualModelInferenceRequest) and estimated:
        tokens = estimate_input_tokens(
            native, connection.settings, selected_model_id(parsed.payload)
        )
        method = "bedrock.native-text.configured-image-tokens.v1"
    elif isinstance(parsed, ContextualModelInferenceRequest):
        count_input = {key: native[key] for key in ("messages", "system") if key in native}
        counted = request_json(
            connection=connection,
            path=path.removesuffix("/converse") + "/count-tokens",
            payload={"input": {"converse": count_input}},
            timeout=30,
        )
        tokens, kind, method = (
            counted.get("inputTokens"),
            TokenCountKind.MEASURED,
            "bedrock.countTokens.converse",
        )

    return prepared_native_model_request(
        core_request=request.payload,
        native_request=native,
        facts=facts,
        input_tokens=tokens,
        kind=kind,
        method=method,
    )


def handle_model_infer(request, context):
    try:
        parsed, native, path = native_request(request.payload)
        native = model_native_payload(context, request.payload, native)
        connection = context.require_default_connection(CONNECTION_TYPE)
        raw = request_json(connection=connection, path=path, payload=native, timeout=300)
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
    except BedrockHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except ValueError, TypeError, KeyError, BedrockProviderError, RecursionError:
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
