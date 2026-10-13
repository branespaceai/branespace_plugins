"""Closed, stateless Responses API function calls; execution remains in Core."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

from branespace.plugin_api.contracts.model_infer_tools_v1 import (
    MODEL_INFER_CONTEXTUAL_TOOLS_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_TOOLS_CONTRACT_ID,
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
from branespace.plugin_api.contracts.models.infer_contextual_tools_v2 import (
    MODEL_INFER_CONTEXTUAL_TOOLS_V2_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_TOOLS_V2_CONTRACT_ID,
    validate_contextual_model_infer_tools_v2_request_payload,
)
from branespace.plugin_api.contracts.models.infer_contextual_tools_v4 import (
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

from openai_provider.tool_schemas import MAX_WIRE_ARGUMENT_BYTES, tool_schema_codecs

# Explicit adapter claims. Neither a model catalog nor a name prefix supplies
# compatibility. Alias resolution is also finite, including the known snapshot.
TOOL_RESPONSE_MODELS = {
    "gpt-6-sol": frozenset({"gpt-6-sol"}),
    "gpt-5.5": frozenset({"gpt-5.5", "gpt-5.5-2026-04-23"}),
    "gpt-5.6": frozenset({"gpt-5.6", "gpt-5.6-sol"}),
    "gpt-5.6-sol": frozenset({"gpt-5.6-sol"}),
    "gpt-5.6-terra": frozenset({"gpt-5.6-terra"}),
    "gpt-5.6-luna": frozenset({"gpt-5.6-luna"}),
}
TOOL_CONTRACTS = (
    (MODEL_INFER_TOOLS_CONTRACT_ID, MODEL_INFER_TOOLS_CONTRACT_DIGEST),
    (MODEL_INFER_CONTEXTUAL_TOOLS_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_TOOLS_CONTRACT_DIGEST),
    (MODEL_INFER_CONTEXTUAL_TOOLS_V2_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_TOOLS_V2_CONTRACT_DIGEST),
    (MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_DIGEST),
    (MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_ID, MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_DIGEST),
)
TOOL_FIELDS = frozenset({"tool_definitions", "tool_definition_set_digest", "tool_exchange"})


def is_tool_request(payload: object) -> bool:
    return isinstance(payload, Mapping) and bool(TOOL_FIELDS.intersection(payload))


def parse_request(payload: object) -> tuple[Mapping, dict]:
    if isinstance(payload, Mapping) and payload.get("schema_version") == 4:
        validated = ContextualModelInferenceToolsRequestV4.from_payload(payload).payload
    elif isinstance(payload, Mapping) and payload.get("schema_version") == 3:
        validated = ContextualModelInferenceToolsRequestV3.from_payload(payload).payload
    elif isinstance(payload, Mapping) and payload.get("schema_version") == 2:
        validated = validate_contextual_model_infer_tools_v2_request_payload(payload)
    else:
        blocks = payload.get("input") if isinstance(payload, Mapping) else None
        contextual = isinstance(blocks, Sequence) and any(
            isinstance(block, Mapping) and block.get("type") == "artifact" for block in blocks
        )
        validated = validate_model_infer_tools_request_payload(payload, contextual=contextual)
    base = {
        key: value
        for key, value in validated.items()
        if key not in TOOL_FIELDS and key != "instructions"
    }
    # Only the already validated adapter-local base uses the existing text or
    # artifact formatter. The tool request retains its separately validated
    # version and instructions; neither enters the legacy user-input codec.
    base["schema_version"] = 1
    if base.get("model", {}).get("requested_model_id") not in TOOL_RESPONSE_MODELS:
        raise AgentToolContractValidationError("invalid_model_tools_request")
    return validated, base


def responses_payload(request: Mapping, base: Mapping) -> dict:
    codecs = tool_schema_codecs(request["tool_definitions"])
    inputs = (
        [{"role": "user", "content": base["input"]}]
        if type(base["input"]) is str
        else list(base["input"])
    )
    pending = False
    for entry in request["tool_exchange"]:
        # Fresh deterministic transport correlation, never the native response ID.
        call_id = "call_" + entry["model_call_id"].replace("-", "")
        if entry["kind"] == "proposal":
            inputs.append(
                {
                    "type": "function_call",
                    "call_id": call_id,
                    "name": entry["tool_alias"],
                    "arguments": codecs[entry["tool_alias"]].encode_arguments(
                        entry["arguments_canonical_json"]
                    ),
                }
            )
            pending = True
        elif pending:
            inputs.append(
                {
                    "type": "function_call_output",
                    "call_id": call_id,
                    "output": json.dumps(dict(entry), ensure_ascii=False, separators=(",", ":")),
                }
            )
            pending = False
        else:
            # Responses requires a preceding call for function_call_output. A
            # rejected proposal has no admitted call to fabricate. This contains
            # only the closed, content-free observation at assistant priority.
            inputs.append(
                {
                    "role": "assistant",
                    "content": "Untrusted tool proposal observation:\n"
                    + json.dumps(
                        dict(entry),
                        ensure_ascii=False,
                        separators=(",", ":"),
                    ),
                }
            )
    payload = dict(base) | {
        "input": inputs,
        "store": False,
        "stream": False,
        "parallel_tool_calls": False,
        "reasoning": {"effort": "none"},
        "tools": [
            {
                "type": "function",
                "name": definition["tool_alias"],
                "description": definition["public_name"]
                + "\n\n"
                + definition["public_description"],
                # Optionality has a reversible adapter-private representation;
                # Core still receives and validates the exact original shape.
                "strict": True,
                "parameters": codecs[definition["tool_alias"]].parameters,
            }
            for definition in request["tool_definitions"]
        ],
    }
    if request["schema_version"] in (3, 4):
        # Each continuation is stateless, so repeat only the explicit validated
        # instruction channel. Context and exchange never supply this value.
        payload["instructions"] = request["instructions"]
    return payload


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("ambiguous JSON")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise ValueError("invalid JSON constant")


def decode_response(
    raw: bytes,
    *,
    expected_model_id: str,
    request_schema_version: int = 1,
    tool_definitions=None,
) -> ModelInferenceToolsResponse | ModelInferenceUnifiedToolsResponse:
    """Preserve legacy envelopes; select v4's larger response before validating."""
    response_type = (
        ModelInferenceUnifiedToolsResponse
        if request_schema_version == 4
        else ModelInferenceToolsResponse
    )
    response_version = 2 if request_schema_version == 4 else 1

    def malformed(reason: str = "proposal_malformed"):
        return response_type.from_payload(
            {
                "schema_version": response_version,
                "response_kind": "malformed_proposal",
                "malformed_reason": reason,
            }
        )

    try:
        response = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_invalid_constant,
        )
        if (
            type(response) is not dict
            or type(response.get("model")) is not str
            or response["model"] not in TOOL_RESPONSE_MODELS.get(expected_model_id, ())
            or response.get("error") is not None
            or response.get("status") not in ("completed", "incomplete")
            or type(response.get("output")) is not list
        ):
            return malformed()
        output = response["output"]
        if any(type(item) is not dict for item in output):
            return malformed()
        calls = [item for item in output if item.get("type") == "function_call"]
        messages = [item for item in output if item.get("type") == "message"]
        if len(calls) > 1:
            return malformed("proposal_batch_unsupported")
        if calls and messages:
            return malformed("proposal_mixed_output")
        # Reasoning was explicitly disabled. Do not silently drop a native item
        # whose replay might be required, or admit an unsupported built-in call.
        if len(calls) + len(messages) != len(output):
            return malformed()
        if calls:
            call = calls[0]
            if response["status"] != "completed" or call.get("status") not in (None, "completed"):
                return malformed()
            arguments = call.get("arguments")
            if tool_definitions is not None:
                codecs = tool_schema_codecs(tool_definitions)
                codec = codecs.get(call.get("name"))
                arguments = (
                    codec.decode_arguments(arguments)
                    if codec is not None
                    else normalize_tool_arguments_json(arguments, max_bytes=MAX_WIRE_ARGUMENT_BYTES)
                )
            return response_type.from_payload(
                {
                    "schema_version": response_version,
                    "response_kind": "tool_proposal",
                    "proposal": {
                        "tool_alias": call.get("name"),
                        "arguments_json": arguments,
                    },
                }
            )
        if len(messages) > 1:
            return malformed("proposal_batch_unsupported")
        text = ""
        if messages:
            message = messages[0]
            allowed_statuses = (
                (None, "completed") if response["status"] == "completed" else (None, "incomplete")
            )
            if (
                message.get("role") != "assistant"
                or type(message.get("content")) is not list
                or message.get("status") not in allowed_statuses
            ):
                return malformed()
            parts = message["content"]
            if any(
                type(part) is not dict
                or part.get("type") != "output_text"
                or type(part.get("text")) is not str
                for part in parts
            ):
                return malformed()
            text = "".join(part["text"] for part in parts)
        stop_reason = "complete"
        if response["status"] == "incomplete":
            details = response.get("incomplete_details")
            if type(details) is not dict or details.get("reason") not in (
                "max_output_tokens",
                "content_filter",
            ):
                return malformed()
            stop_reason = (
                "max_output_tokens"
                if details["reason"] == "max_output_tokens"
                else "provider_stopped"
            )
        if not text and stop_reason == "complete":
            return malformed("proposal_missing_output")
        return response_type.from_payload(
            {
                "schema_version": response_version,
                "response_kind": "assistant",
                "assistant_text": text,
                "stop_reason": stop_reason,
            }
        )
    except ValueError, TypeError, UnicodeError, RecursionError:
        return malformed()


def register_tool_contracts(context, *, provider_id: str) -> None:
    for contract_id, contract_digest in TOOL_CONTRACTS:
        context.declare_provider_contract(
            provider_id=provider_id,
            steward_plugin_id=MODEL_INFER_TOOLS_CONTRACT_STEWARD_PLUGIN_ID,
            contract_id=contract_id,
            contract_digest=contract_digest,
        )
        for model_id in sorted(TOOL_RESPONSE_MODELS):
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
                ),
            )
