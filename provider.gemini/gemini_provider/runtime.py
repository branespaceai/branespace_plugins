"""Text and structured Gemini inference through the existing provider-owned Core contracts."""

from collections.abc import Mapping
from contextlib import suppress

from branespace.plugin_api.contracts.models.infer_contextual_v1 import (
    MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_CONTRACT_ID,
    MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID,
    ContextualModelInferenceContractValidationError,
    ContextualModelInferenceRequest,
)
from branespace.plugin_api.contracts.models.infer_structured_v1 import (
    ModelInferenceStructuredContractValidationError,
)
from branespace.plugin_api.contracts.models.infer_v1 import (
    MODEL_INFER_CAPABILITY_NAME,
    MODEL_INFER_CONTRACT_DIGEST,
    MODEL_INFER_CONTRACT_ID,
    MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
    MODEL_INFER_REQUEST_SCHEMA_ID,
    MODEL_INFER_RESPONSE_SCHEMA_ID,
    ModelInferenceContractValidationError,
    ModelInferenceResponse,
    selected_model_id,
)
from branespace.plugin_api.model_context import model_native_payload, send_on_model_connection
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from gemini_provider.api import (
    BASE_URL,
    CONNECTION_TYPE,
    PLUGIN_ID,
    PROVIDER_ID,
    GeminiProviderError,
    credential,
    request_json,
)
from gemini_provider.context import (
    apply_thinking_preference,
    count_input,
    model_metadata,
    native_request,
    prepare_model_request,
    without_images,
)
from gemini_provider.discovery import resolve_account_catalog, resolve_model_options
from gemini_provider.structured import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
    structured_result,
)
from gemini_provider.transport import GeminiHttpTransportError, GeminiImageInputUnsupported

STOPPED = frozenset(
    (
        "SAFETY",
        "RECITATION",
        "LANGUAGE",
        "OTHER",
        "BLOCKLIST",
        "PROHIBITED_CONTENT",
        "SPII",
        "ESCALATION",
        "PUP_LIMITED_DISABLED",
    )
)


def register(context):
    from gemini_provider.images import register as register_images

    register_images(context)
    from gemini_provider.embedding import register as register_embedding

    register_embedding(context)
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name=MODEL_INFER_CAPABILITY_NAME,
        risk_class="high",
        handler=handle_model_infer,
        model_request_preparer=prepare_model_request,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=MODEL_INFER_CONTRACT_ID,
        contract_digest=MODEL_INFER_CONTRACT_DIGEST,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=MODEL_INFER_STRUCTURED_CONTRACT_ID,
        contract_digest=MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=MODEL_INFER_CONTEXTUAL_CONTRACT_ID,
        contract_digest=MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST,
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


def handle_model_infer(request, context):
    try:
        structured = isinstance(request.payload, Mapping) and "result_schema" in request.payload
        parsed, payload = native_request(request.payload)
        model = selected_model_id(parsed.payload)
        connection = context.require_default_connection(CONNECTION_TYPE)
        apply_thinking_preference(payload, model, context, connection)
        payload = model_native_payload(context, request.payload, payload)

        def send(bound, body, remaining):
            return request_json(
                url=BASE_URL + "/models/" + model + ":generateContent",
                api_key=credential(bound),
                payload=body,
                timeout=remaining,
                max_response_bytes=4 * 1024 * 1024,
            )

        def verify_target(bound, remaining):
            if getattr(context, "model_request_prepared", False) is True:
                return model_metadata(bound, model, min(10, remaining)).get("version")
            return None

        raw = send_on_model_connection(
            context,
            request.payload,
            payload,
            alternative=without_images(payload),
            connection_type=CONNECTION_TYPE,
            connection=connection,
            rejection=GeminiImageInputUnsupported,
            send=send,
            measure=lambda bound, body, left: count_input(bound, model, body, left)[0],
            verify_target=verify_target,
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
        if structured:
            result = structured_result(parsed, result)
        report_usage(context, raw)
        return result
    except (
        ModelInferenceContractValidationError,
        ModelInferenceStructuredContractValidationError,
        ContextualModelInferenceContractValidationError,
    ):
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    except GeminiHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except PermissionError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    except TimeoutError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.TIMEOUT)
    except GeminiProviderError, ValueError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def translate_response(response, *, request_schema=MODEL_INFER_REQUEST_SCHEMA_ID):
    if type(response) is not dict or "error" in response:
        raise GeminiProviderError()
    candidates = response.get("candidates", [])
    feedback = response.get("promptFeedback", {})
    if type(candidates) is not list or type(feedback) is not dict:
        raise GeminiProviderError()
    if (
        not candidates
        and type(feedback.get("blockReason")) is str
        and feedback["blockReason"] in STOPPED
    ):
        return result_payload("", "provider_stopped", request_schema=request_schema)
    if len(candidates) != 1 or type(candidates[0]) is not dict:
        raise GeminiProviderError()
    candidate = candidates[0]
    reason = candidate.get("finishReason")
    if type(reason) is not str or reason not in STOPPED | {"STOP", "MAX_TOKENS"}:
        raise GeminiProviderError()
    content = candidate.get("content", {})
    if type(content) is not dict or content.get("role", "model") != "model":
        raise GeminiProviderError()
    parts = content.get("parts", [])
    if type(parts) is not list:
        raise GeminiProviderError()
    text = []
    for part in parts:
        if (
            type(part) is not dict
            or set(part) - {"text", "thought", "thoughtSignature"}
            or type(part.get("text")) is not str
            or ("thought" in part and type(part["thought"]) is not bool)
            or ("thoughtSignature" in part and type(part["thoughtSignature"]) is not str)
        ):
            raise GeminiProviderError()
        if not part.get("thought", False):
            text.append(part["text"])
    if reason == "STOP" and not text:
        raise GeminiProviderError()
    stop = (
        "complete"
        if reason == "STOP"
        else ("max_output_tokens" if reason == "MAX_TOKENS" else "provider_stopped")
    )
    return result_payload("".join(text), stop, request_schema=request_schema)


def result_payload(text, stop, *, request_schema=MODEL_INFER_REQUEST_SCHEMA_ID):
    try:
        return ModelInferenceResponse.from_payload(
            {
                "schema_version": 1,
                "output": [{"type": "text", "text": text}],
                "stop_reason": stop,
                "usage": {},
                "provider_trace": {
                    "provider_id": PROVIDER_ID,
                    "provider_plugin_id": PLUGIN_ID,
                    "request_schema": request_schema,
                    "response_schema": MODEL_INFER_RESPONSE_SCHEMA_ID,
                },
            }
        ).payload
    except ModelInferenceContractValidationError:
        raise GeminiProviderError() from None


def report_usage(context, response):
    record = getattr(context, "record_native_stats", None)
    usage = response.get("usageMetadata")
    if (
        not callable(record)
        or type(usage) is not dict
        or not {"promptTokenCount", "candidatesTokenCount"} <= set(usage)
    ):
        return
    values = tuple(
        usage.get(field, 0)
        for field in ("promptTokenCount", "candidatesTokenCount", "thoughtsTokenCount")
    )
    if any(type(value) is not int or not 0 <= value <= 2**53 - 1 for value in values):
        return
    inputs, generated, thoughts = values
    if generated + thoughts > 2**53 - 1:
        return
    with suppress(Exception):
        record({"ai.tokens.input": inputs, "ai.tokens.output": generated + thoughts})
