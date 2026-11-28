"""Strict wire schemas preserve the supplied portable tool contract."""

from __future__ import annotations

import copy
import json
import unittest

import test_function_tools as fixtures
from branespace.plugin_api.contracts.agent_tools_v1 import (
    AgentToolArgumentsSchema,
    AgentToolContractValidationError,
    AgentToolDefinition,
    tool_definition_set_digest,
)
from branespace.plugin_api.contracts.models.infer_contextual_tools_v4 import (
    UnifiedOperationArgumentsSchema,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailureCode
from test_function_tools import (
    MODEL,
    exchange,
    instruction_request,
    native_call,
    native_message,
    native_response,
    request_payload,
    tool_fields,
    unified_exchange,
    unified_request,
)

from openai_function_tools import decode_response
from openai_provider.tool_schemas import MAX_WIRE_ARGUMENT_BYTES, ToolSchemaCodec


def object_schema(properties, required=()):
    return {
        "type": "object",
        "properties": properties,
        "required": list(required),
        "additionalProperties": False,
    }


def definition(schema):
    return dict(
        AgentToolDefinition.create(
            tool_alias="tool_0001",
            public_name="Synthetic test tool",
            public_description="Only a disposable test fixture.",
            arguments_schema=AgentToolArgumentsSchema(schema),
        ).payload
    )


def codec(schema):
    return ToolSchemaCodec(definition(schema))


def parse_wire(value):
    return json.loads(value)


class FunctionSchemaCodecTests(unittest.TestCase):
    invoke = fixtures.OpenAIFunctionToolTests.invoke

    def test_output_limited_function_calls_log_the_cause_without_argument_fragments(self):
        incomplete = native_response([native_call('{"label":"private diagnostic sentinel')]) | {
            "status": "incomplete",
            "incomplete_details": {"reason": "max_output_tokens"},
        }
        with self.assertLogs("openai_function_tools", level="WARNING") as captured:
            result = decode_response(
                json.dumps(incomplete).encode(),
                expected_model_id=MODEL,
                tool_definitions=tool_fields()["tool_definitions"],
            )
        self.assertEqual(result.payload["malformed_reason"], "proposal_malformed")
        self.assertIn("max_output_tokens", captured.output[0])
        self.assertNotIn("private", str(captured.output))
        for status, details in (
            ("completed", {"reason": "max_output_tokens"}),
            ("incomplete", {"reason": "content_filter"}),
            ("incomplete", {"reason": "private diagnostic sentinel"}),
            ("incomplete", []),
        ):
            with (
                self.subTest(status=status, details=details),
                self.assertNoLogs("openai_function_tools"),
            ):
                result = decode_response(
                    json.dumps(
                        incomplete | {"status": status, "incomplete_details": details}
                    ).encode(),
                    expected_model_id=MODEL,
                    tool_definitions=tool_fields()["tool_definitions"],
                )
                self.assertEqual(result.payload["response_kind"], "malformed_proposal")

    def test_omission_and_explicit_null_remain_distinct_recursively(self):
        schema = object_schema(
            {
                "required_null": {"type": "null"},
                "optional_null": {"type": "null"},
                "text": {"type": "string", "maxLength": 100},
                "nested": object_schema({"nullable": {"type": "null"}}),
                "items": {
                    "type": "array",
                    "items": object_schema({"nullable": {"type": "null"}}),
                    "maxItems": 3,
                },
                "nulls": {"type": "array", "items": {"type": "null"}, "maxItems": 3},
            },
            ["required_null"],
        )
        original = definition(schema)
        saved = copy.deepcopy(original)
        adapter = ToolSchemaCodec(original)
        values = (
            {"required_null": None},
            {"required_null": None, "optional_null": None},
            {"required_null": None, "nested": {}},
            {"required_null": None, "nested": {"nullable": None}},
            {"required_null": None, "text": "null is text", "items": [{}, {"nullable": None}]},
            {"required_null": None, "nulls": [None, None]},
        )
        wire_values = []
        for value in values:
            with self.subTest(value=value):
                wire = adapter.encode_arguments(json.dumps(value))
                self.assertEqual(parse_wire(adapter.decode_arguments(wire)), value)
                wire_values.append(wire)
        self.assertEqual(len(set(wire_values)), len(values))
        self.assertEqual(original, saved)
        optional = adapter.parameters["properties"]["optional_null"]
        self.assertEqual(optional["type"], "object")
        self.assertEqual(optional["required"], ["present", "value"])
        self.assertEqual(
            parse_wire(wire_values[0])["optional_null"], {"present": False, "value": None}
        )
        self.assertEqual(
            parse_wire(wire_values[1])["optional_null"], {"present": True, "value": None}
        )

    def test_constraints_and_names_survive_nullable_encoding(self):
        adapter = codec(
            object_schema(
                {
                    "present": {"type": "boolean", "const": False},
                    "value": {"type": "integer", "const": 2, "minimum": 1, "maximum": 2},
                    "list": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["a", "b"]},
                        "minItems": 1,
                        "maxItems": 2,
                    },
                }
            )
        )
        self.assertEqual(adapter.parameters["required"], ["list", "present", "value"])
        self.assertFalse(adapter.parameters["additionalProperties"])
        self.assertEqual(adapter.parameters["properties"]["present"]["anyOf"][0]["const"], False)
        self.assertEqual(adapter.parameters["properties"]["value"]["anyOf"][0]["const"], 2)
        original = {"present": False, "value": 2, "list": ["a"]}
        self.assertEqual(
            parse_wire(adapter.decode_arguments(adapter.encode_arguments(json.dumps(original)))),
            original,
        )
        for bad in ({"value": 3}, {"present": True}, {"list": []}, {"list": ["c"]}):
            wire = parse_wire(adapter.encode_arguments("{}")) | bad
            with self.subTest(bad=bad), self.assertRaises(AgentToolContractValidationError):
                adapter.decode_arguments(json.dumps(wire))

    def test_only_exact_added_markers_can_restore_omission(self):
        adapter = codec(object_schema({"x": {"type": "null"}}))
        for wire in (
            {},
            {"x": None},
            {"x": {"present": 0, "value": None}},
            {"x": {"present": False, "value": "private"}},
            {"x": {"present": False, "value": None, "extra": None}},
            {"x": {"present": False, "value": None}, "extra": None},
        ):
            with self.subTest(wire=wire), self.assertRaises(AgentToolContractValidationError):
                adapter.decode_arguments(json.dumps(wire))
        self.assertEqual(adapter.decode_arguments('{"x":{"present":false,"value":null}}'), "{}")
        self.assertEqual(
            adapter.decode_arguments('{"x":{"present":true,"value":null}}'), '{"x":null}'
        )

    def test_original_numeric_and_object_rejections_are_not_coerced(self):
        adapter = codec(object_schema({"x": {"type": "integer"}}, ["x"]))
        for raw in (
            '{"x":-0}',
            '{"x":1.0}',
            '{"x":1e0}',
            '{"x":true}',
            '{"x":9223372036854775808}',
            '{"x":NaN}',
            '{"x":1,"x":2}',
            '{"x":1,"extra":null}',
            '{"x":null}',
            "{}",
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                adapter.decode_arguments(raw)
        for number in (-(2**63), 2**63 - 1):
            raw = json.dumps({"x": number})
            self.assertEqual(parse_wire(adapter.decode_arguments(raw)), {"x": number})
        with self.assertRaises(AgentToolContractValidationError):
            adapter.encode_arguments('{"x":1,"extra":null}')

    def test_native_marker_expansion_does_not_expand_original_argument_bound(self):
        schema = object_schema({"x": {"type": "string", "maxLength": 100_000}}, ["x"])
        # Unified native operations and selected functions keep distinct bounds.
        operation = ToolSchemaCodec(
            {
                "tool_alias": "operation_0002",
                "arguments_schema_canonical_json": UnifiedOperationArgumentsSchema(
                    schema
                ).canonical_json,
            }
        )
        wire = json.dumps({"x": "a" * 70_000})
        self.assertEqual(len(parse_wire(operation.decode_arguments(wire))["x"]), 70_000)
        selected = codec(object_schema({"x": {"type": "string", "maxLength": 65_536}}, ["x"]))
        with self.assertRaises(AgentToolContractValidationError):
            selected.decode_arguments(json.dumps({"x": "a" * 65_536}))
        with self.assertRaises(AgentToolContractValidationError):
            operation.decode_arguments(" " * (MAX_WIRE_ARGUMENT_BYTES + 1))

    def test_all_contract_versions_replay_the_same_strict_wire_history(self):
        requests = (
            request_payload(exchange()),
            request_payload(exchange()) | {"schema_version": 2},
            instruction_request(exchange()),
            unified_request(unified_exchange()),
        )
        for request in requests:
            with self.subTest(version=request["schema_version"]):
                saved = copy.deepcopy(request)
                result, calls, _ = self.invoke(request, native_response([native_message()]))
                self.assertEqual(result["response_kind"], "assistant")
                body = calls[0]["body"]
                prior = next(item for item in body["input"] if item.get("type") == "function_call")
                self.assertEqual(parse_wire(prior["arguments"]), {"count": 1, "label": None})
                self.assertTrue(all(item["strict"] for item in body["tools"]))
                self.assertEqual(request, saved)

    def test_complete_json_formatting_is_recovered_but_ambiguity_is_not(self):
        definitions = tool_fields()["tool_definitions"]
        for raw in ("{count:1,label:null,}", '```json\n{"count":1,"label":null}\n```'):
            result = decode_response(
                json.dumps(native_response([native_call(raw)])).encode(),
                expected_model_id=MODEL,
                tool_definitions=definitions,
            )
            self.assertEqual(result.result.arguments_json, '{"count":1}')
        for raw in (
            "{count:1,label:null",
            "{count:1,label:null}{count:2,label:null}",
            "{count:1,count:2,label:null}",
            "{count:1.0,label:null}",
            "{count:true,label:null}",
            "{count:1,label:null,unknown:null}",
        ):
            with self.subTest(raw=raw):
                result = decode_response(
                    json.dumps(native_response([native_call(raw)])).encode(),
                    expected_model_id=MODEL,
                    tool_definitions=definitions,
                )
                self.assertEqual(result.payload["response_kind"], "malformed_proposal")
                self.assertNotIn(raw, json.dumps(dict(result.payload)))

    def test_expanded_history_obeys_response_node_bound_without_disabling_small_values(self):
        item_schema = object_schema({f"field{i}": {"type": "null"} for i in range(64)})
        item = definition(
            object_schema(
                {
                    "items": {
                        "type": "array",
                        "maxItems": 256,
                        "items": item_schema,
                    }
                },
                ["items"],
            )
        )
        adapter = ToolSchemaCodec(item)
        small = '{"items":[{}]}'
        self.assertEqual(adapter.decode_arguments(adapter.encode_arguments(small)), small)
        original = json.dumps({"items": [{}] * 256}, separators=(",", ":"))
        self.assertLess(len(original), 2000)
        with self.assertRaisesRegex(
            AgentToolContractValidationError, "strict_tool_history_limit_exceeded"
        ):
            adapter.encode_arguments(original)
        expanded_item = {f"field{i}": {"present": False, "value": None} for i in range(64)}
        wire = json.dumps({"items": [expanded_item] * 256}, separators=(",", ":"))
        self.assertLess(len(wire), MAX_WIRE_ARGUMENT_BYTES)
        with self.assertRaises(AgentToolContractValidationError):
            adapter.decode_arguments(wire)
        frames = exchange()[:2]
        frames[0] = frames[0] | {"arguments_canonical_json": original}
        payload = request_payload(frames) | {
            "tool_definitions": [item],
            "tool_definition_set_digest": tool_definition_set_digest("sha256:" + "1" * 64, [item]),
        }
        result, calls, context = self.invoke(payload, {})
        self.assertEqual(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
        self.assertEqual(calls, [])
        self.assertEqual(context.default_connection_requests, [])
        # The exact same schema and one representable history entry still work.
        frames[0] = frames[0] | {"arguments_canonical_json": small}
        result, calls, _ = self.invoke(
            payload | {"tool_exchange": frames}, native_response([native_message()])
        )
        self.assertEqual(result["response_kind"], "assistant")
        self.assertEqual(len(calls), 1)

    def test_core_specific_string_constraint_is_rejected_without_silent_widening(self):
        schema = object_schema({"x": {"type": "string", "maxLength": 100, "unpadded": True}}, ["x"])
        portable = UnifiedOperationArgumentsSchema(schema)
        with self.assertRaisesRegex(
            AgentToolContractValidationError, "unsupported_strict_tool_schema"
        ):
            ToolSchemaCodec(
                {
                    "tool_alias": "operation_0002",
                    "arguments_schema_canonical_json": portable.canonical_json,
                }
            )

    def test_supported_core_schema_over_native_enum_limit_fails_before_egress(self):
        # Per-property enum bounds permit this finite portable catalogue shape.
        properties = {
            f"x{i}": {"type": "string", "enum": [f"v{j}" for j in range(32)]} for i in range(32)
        }
        item = definition(object_schema(properties))
        payload = request_payload() | {
            "tool_definitions": [item],
            "tool_definition_set_digest": tool_definition_set_digest("sha256:" + "1" * 64, [item]),
        }
        result, calls, context = self.invoke(payload, {})
        self.assertEqual(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
        self.assertEqual(calls, [])
        self.assertEqual(context.default_connection_requests, [])


if __name__ == "__main__":
    unittest.main()
