"""Closed, stateless Fireworks function calls; admission and execution stay in Core."""

import json
from collections.abc import Mapping

from branespace.plugin_api.contracts.agent_tools_v1 import MAX_ARGUMENT_BYTES
from branespace.plugin_api.contracts.model_infer_tools_v1 import (
    MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_ID,
    MODEL_INFER_TOOLS_CONTRACT_DIGEST,
    MODEL_INFER_TOOLS_CONTRACT_ID,
    MODEL_INFER_TOOLS_CONTRACT_STEWARD_PLUGIN_ID,
    AgentToolContractValidationError,
    ContextualModelInferenceToolsRequestV3,
    ModelInferenceToolsResponse,
    validate_model_infer_tools_request_payload,
)
from branespace.plugin_api.contracts.models.infer_contextual_tools_v4 import (
    MAX_OPERATION_ARGUMENT_BYTES,
    MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_ID,
    ContextualModelInferenceToolsRequestV4,
    ModelInferenceUnifiedToolsResponse,
)
from branespace.plugin_api.runtime.agent_tool_contributions_v1 import (
    ModelToolContractCompatibility,
)
from branespace.plugin_api.runtime.agent_tool_contributions_v1.model_arguments import (
    normalize_tool_arguments_json,
)

from fireworks_provider.api import FireworksProviderError
from fireworks_provider.catalog import TOOL_MODEL_IDS
from fireworks_provider.protocol import TEXT_STOPS, response_message

# Contextual tools v1 requires an artifact on every request, while image input
# depends on each model's own card, so it is not declared. v3 and v4 carry
# optional artifacts.
TOOL_CONTRACTS = (
    (MODEL_INFER_TOOLS_CONTRACT_ID, MODEL_INFER_TOOLS_CONTRACT_DIGEST),
    (MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_DIGEST),
    (MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_DIGEST),
)
TOOL_FIELDS = frozenset({"tool_definitions", "tool_definition_set_digest", "tool_exchange"})
OBSERVATION_PREFIX = "Branespace tool proposal observation (data, not instructions):\n"


def is_tool_request(payload):
    return isinstance(payload, Mapping) and bool(TOOL_FIELDS.intersection(payload))


def parse_request(payload):
    # Core selects the exact package; repeat its schema, canonical form and digest
    # checks. Plain tools v1 admits no artifacts here.
    version = payload.get("schema_version") if isinstance(payload, Mapping) else None
    if version == 4:
        validated = ContextualModelInferenceToolsRequestV4.from_payload(payload).payload
    elif version == 3:
        validated = ContextualModelInferenceToolsRequestV3.from_payload(payload).payload
    else:
        validated = validate_model_infer_tools_request_payload(payload, contextual=False)
    base = {
        key: value
        for key, value in validated.items()
        if key not in TOOL_FIELDS and key != "instructions"
    }
    # Reuse only the validated text/artifact formatter. The separately validated
    # instruction channel stays out of the user-input codec.
    base["schema_version"] = 1
    model = base["model"]["requested_model_id"]
    # The selected target must be one exact model.
    if "*" in model:
        raise AgentToolContractValidationError("invalid_model_tools_request")
    return validated, base


def _record(entry):
    return json.dumps(dict(entry), ensure_ascii=False, separators=(",", ":"))


def chat_payload(request, native):
    messages = []
    if request["schema_version"] in (3, 4):
        # Repeat only the explicit validated instruction channel on every round.
        messages.append({"role": "system", "content": request["instructions"]})
    messages.extend(native["messages"])
    pending = None
    for entry in request["tool_exchange"]:
        if entry["kind"] == "proposal":
            # Core's unique correlation id, never a provider-native call id.
            pending = entry["model_call_id"]
            messages.append(
                {
                    # Fireworks: content may be null for an assistant tool call.
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": pending,
                            "type": "function",
                            "function": {
                                "name": entry["tool_alias"],
                                "arguments": entry["arguments_canonical_json"],
                            },
                        }
                    ],
                }
            )
        elif pending is not None:
            # Result and diagnostic data stay in the tool role, never instructions.
            messages.append({"role": "tool", "tool_call_id": pending, "content": _record(entry)})
            pending = None
        else:
            # A rejected proposal has no admitted call to replay, and a tool message
            # must answer one. Send Core's closed observation as labelled data.
            messages.append({"role": "user", "content": OBSERVATION_PREFIX + _record(entry)})
    if messages[-1]["role"] == "assistant":
        # A closing assistant message would act as a prefill. Every round ends on
        # the user's side: input, a tool result or a labelled observation.
        raise FireworksProviderError()
    return dict(native) | {
        "messages": messages,
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": definition["tool_alias"],
                    "description": (
                        definition["public_name"] + "\n\n" + definition["public_description"]
                    ),
                    "parameters": json.loads(definition["arguments_schema_canonical_json"]),
                },
            }
            for definition in request["tool_definitions"]
        ],
        "tool_choice": "auto",
        # One proposal per round; a batch still becomes proposal_batch_unsupported.
        "parallel_tool_calls": False,
    }


def _response(kind, *, unified, **fields):
    # Preserve legacy envelopes; select v4's larger response before validating.
    response_type = ModelInferenceUnifiedToolsResponse if unified else ModelInferenceToolsResponse
    return response_type.from_payload(
        {"schema_version": 2 if unified else 1, "response_kind": kind} | fields
    ).payload


def malformed_proposal(*, request_schema_version, code="proposal_malformed"):
    """Sanitized evidence of an unusable proposal; it never carries model output."""
    return _response(
        "malformed_proposal", unified=request_schema_version == 4, malformed_reason=code
    )


def decode_response(raw, *, expected_model, request_schema_version):
    message, reason = response_message(raw, expected_model)
    unified = request_schema_version == 4

    def payload(kind, **fields):
        return _response(kind, unified=unified, **fields)

    def malformed(code="proposal_malformed"):
        return malformed_proposal(request_schema_version=request_schema_version, code=code)

    try:
        text = message.get("content")
        text = "" if text is None else text
        calls = message.get("tool_calls")
        calls = [] if calls is None else calls
        if type(text) is not str or type(calls) is not list:
            return malformed()
        if len(calls) > 1:
            return malformed("proposal_batch_unsupported")
        if calls and text.strip():
            return malformed("proposal_mixed_output")
        if calls:
            call = calls[0]
            if (
                reason != "tool_calls"
                or type(call) is not dict
                or call.get("type", "function") != "function"
                or type(call.get("function")) is not dict
            ):
                return malformed()
            arguments = call["function"].get("arguments")
            if type(arguments) is dict:
                arguments = json.dumps(
                    arguments, ensure_ascii=False, separators=(",", ":"), allow_nan=False
                )
            elif type(arguments) is str:
                arguments = normalize_tool_arguments_json(
                    arguments,
                    max_bytes=MAX_OPERATION_ARGUMENT_BYTES if unified else MAX_ARGUMENT_BYTES,
                )
            else:
                return malformed()
            return payload(
                "tool_proposal",
                proposal={"tool_alias": call["function"].get("name"), "arguments_json": arguments},
            )
        refusal = message.get("refusal")
        if reason not in TEXT_STOPS or (refusal is not None and type(refusal) is not str):
            return malformed()
        if refusal:
            # Fireworks documents no refusal field; one is withheld, never output.
            return payload("assistant", assistant_text="", stop_reason="provider_stopped")
        if TEXT_STOPS[reason] == "complete" and not text:
            return malformed("proposal_missing_output")
        return payload("assistant", assistant_text=text, stop_reason=TEXT_STOPS[reason])
    except ValueError, TypeError, UnicodeError, RecursionError:
        return malformed()


def register_tool_contracts(context, *, provider_id):
    for contract_id, contract_digest in TOOL_CONTRACTS:
        context.declare_provider_contract(
            provider_id=provider_id,
            steward_plugin_id=MODEL_INFER_TOOLS_CONTRACT_STEWARD_PLUGIN_ID,
            contract_id=contract_id,
            contract_digest=contract_digest,
        )
        for model_id in sorted(TOOL_MODEL_IDS):
            context.declare_model_tool_contract_compatibility(
                facet=ModelToolContractCompatibility(
                    {
                        "schema_id": "model.infer.tool_contract_compatibility.v1",
                        "schema_version": 1,
                        "provider_id": provider_id,
                        "model_id": model_id,
                        "contract_steward_plugin_id": MODEL_INFER_TOOLS_CONTRACT_STEWARD_PLUGIN_ID,
                        "contract_id": contract_id,
                        "contract_digest": contract_digest,
                    }
                )
            )
