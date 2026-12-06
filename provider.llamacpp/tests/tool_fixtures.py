"""Synthetic, inert functions and settled tool exchanges for the provider boundary."""

from branespace.plugin_api.contracts.agent_tools_v1 import (
    AgentToolArgumentsSchema,
    AgentToolDefinition,
    tool_definition_set_digest,
)
from branespace.plugin_api.contracts.models.infer_contextual_tools_v4 import (
    UnifiedOperationArgumentsSchema,
    create_unified_operation_definition,
    unified_tool_definition_set_digest,
)
from fixtures import request

ALIAS = "tool_0001"
CALL = "11111111-1111-4111-8111-111111111111"
NOTE = "Synthetic untrusted result."
INSTRUCTIONS = "Keep the result short."
SCHEMA = {
    "type": "object",
    "properties": {"count": {"type": "integer", "minimum": 1, "maximum": 10}},
    "required": ["count"],
    "additionalProperties": False,
}


def tool_request(version=1, exchange=()):
    definition = AgentToolDefinition.create(
        tool_alias=ALIAS,
        public_name="Count",
        public_description="Count synthetic entries.",
        arguments_schema=AgentToolArgumentsSchema(SCHEMA),
    )
    definitions = [dict(definition.payload)]
    scope = "sha256:" + "1" * 64
    if version == 4:
        operation = create_unified_operation_definition(
            tool_alias="operation_0001",
            public_name="Count",
            public_description="Count synthetic entries.",
            arguments_schema=UnifiedOperationArgumentsSchema(SCHEMA),
        )
        definitions.insert(0, dict(operation))
        digest = unified_tool_definition_set_digest(scope, "sha256:" + "2" * 64, definitions)
    else:
        digest = tool_definition_set_digest(scope, definitions)
    payload = request() | {
        "schema_version": version,
        "tool_definitions": definitions,
        "tool_exchange": list(exchange),
        "tool_definition_set_digest": digest,
    }
    if version >= 3:
        payload["instructions"] = INSTRUCTIONS
    return payload


def native_call(name=ALIAS, arguments='{"count":2}'):
    return {
        "id": "call_fixture_1",
        "type": "function",
        "function": {"name": name, "arguments": arguments},
    }


def settled_exchange():
    return [
        {
            "schema_version": 1,
            "kind": "proposal",
            "model_call_id": CALL,
            "tool_alias": ALIAS,
            "arguments_canonical_json": '{"count":1}',
        },
        {
            "schema_version": 1,
            "kind": "success",
            "model_call_id": CALL,
            "tool_alias": ALIAS,
            "settlement": "succeeded",
            "content_class": "text",
            "text_content": NOTE,
        },
        {
            "schema_version": 1,
            "kind": "failure",
            "model_call_id": "22222222-2222-4222-8222-222222222222",
            "tool_alias": "unknown",
            "settlement": "failed",
            "failure_kind": "rejected",
            "effect_certainty": "no_effect",
            "stage": "proposal",
            "recovery": "repair",
            "diagnostic_code": "proposal_malformed",
        },
    ]
