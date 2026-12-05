"""Function tools through stateless Responses calls; Core keeps execution and authority."""

import hashlib
import json
import unittest
from unittest.mock import Mock

from branespace.plugin_api.contracts.model_infer_tools_v1 import ModelInferenceToolsResponse
from branespace.plugin_api.contracts.models.infer_contextual_tools_v4 import (
    ModelInferenceUnifiedToolsResponse,
)
from fixtures import (
    CALL,
    INSTRUCTIONS,
    MODEL,
    NON_REASONING,
    SCHEMA,
    UNLISTED,
    UNTRUSTED,
    definitions,
    dumps,
    exchange,
    function_call,
    message,
    reasoning,
    response,
    tool_request,
)

from xai_provider.api import XaiProviderError
from xai_provider.evidence import model_cards
from xai_provider.protocol import native_request, translate_response
from xai_provider.tools import CONTINUE_AFTER_EXCHANGE, TOOL_CONTRACTS, register_tool_contracts

DOCUMENTED = (
    "grok-4.20-0309-non-reasoning",
    "grok-4.20-0309-reasoning",
    "grok-4.3",
    "grok-4.6",
    "grok-4.7",
)

CLOSING_TURN = {
    "role": "user",
    "content": [{"type": "input_text", "text": CONTINUE_AFTER_EXCHANGE}],
}


def rejected_proposal():
    return {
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
    }


def unified_request():
    # Independent fixture construction under the exact published digest domains.
    def digest(protocol, value):
        raw = json.dumps(
            {"protocol": protocol, "value": value},
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        return "sha256:" + hashlib.sha256(raw).hexdigest()

    tools = definitions(2)
    definition = {
        "tool_alias": "operation_0001",
        "public_name": "Bound operation",
        "public_description": "Declared operation.",
        "arguments_schema_digest": digest(
            "agent.operation.arguments_schema.v1", json.loads(SCHEMA.canonical_json)
        ),
        "arguments_schema_canonical_json": SCHEMA.canonical_json,
    }
    tools.append(
        definition
        | {
            "definition_digest": digest(
                "agent.run.sequential.bound_operation_definition.v1", definition
            )
        }
    )
    tools.sort(key=lambda item: item["tool_alias"])
    return tool_request(version=3) | {
        "schema_version": 4,
        "tool_definitions": tools,
        "tool_definition_set_digest": digest(
            "agent.tool.unified_definition_set.v1",
            {
                "saved_profile_tool_binding_set_digest": "sha256:" + "1" * 64,
                "agent_run_binding_digest": "sha256:" + "2" * 64,
                "tool_definitions": tools,
            },
        ),
    }


class ToolRequestTests(unittest.TestCase):
    def test_compatibility_is_declared_only_for_documented_exact_ids(self):
        context = Mock()
        register_tool_contracts(context, provider_id="ai.branespace.provider.xai.default")
        declared = {
            (call.kwargs["facet"].payload["model_id"], call.kwargs["facet"].payload["contract_id"])
            for call in context.declare_model_tool_contract_compatibility.call_args_list
        }
        self.assertEqual(
            declared, {(model, contract) for model in DOCUMENTED for contract, _ in TOOL_CONTRACTS}
        )
        aliases = {
            alias for card in model_cards()["language"].values() for alias in card["aliases"]
        }
        self.assertFalse(aliases & {model for model, _ in declared})
        self.assertEqual(len(context.declare_provider_contract.call_args_list), len(TOOL_CONTRACTS))

    def test_wildcards_image_generators_and_their_aliases_are_rejected_before_dispatch(self):
        for model in (
            "grok-*",
            "grok-imagine-image",
            "grok-imagine-image-2026-03-02",
            "grok-imagine-image-2.0",
        ):
            with self.subTest(model=model), self.assertRaises(XaiProviderError):
                native_request(tool_request(model=model))
        with self.assertRaises(XaiProviderError):
            native_request(tool_request(model=UNLISTED) | {"compatibility_verified": True})

    def test_tool_catalogue_uses_reversible_strict_parameters_and_no_parallel_calls(self):
        kind, _, native = native_request(tool_request())
        self.assertEqual(kind, "tools")
        self.assertIs(native["parallel_tool_calls"], False)
        self.assertIs(native["store"], False)
        self.assertIs(native["stream"], False)
        self.assertEqual(native["model"], MODEL)
        (tool,) = native["tools"]
        self.assertEqual(set(tool), {"type", "name", "description", "parameters"})
        self.assertEqual((tool["type"], tool["name"]), ("function", "tool_0001"))
        self.assertEqual(tool["description"], "Read notes\n\nRead local notes.")
        self.assertEqual(tool["parameters"]["required"], ["count", "label"])
        self.assertEqual(tool["parameters"]["properties"]["label"]["anyOf"][1], {"type": "null"})
        self.assertNotIn("instructions", native)
        self.assertNotIn("tool_choice", native)

    def test_instruction_channel_carries_only_the_validated_instructions(self):
        payload = tool_request(version=3)
        payload["input"][0]["text"] = UNTRUSTED
        _, _, native = native_request(payload)
        self.assertEqual(native["instructions"], INSTRUCTIONS)
        self.assertEqual(native["input"][0]["content"][0]["text"], UNTRUSTED)
        self.assertNotIn(UNTRUSTED, native["instructions"])

    def test_history_is_assistant_data_for_reasoning_models_and_unverified_reasoning_modes(self):
        for model in (MODEL, UNLISTED, "grok-4.7-latest", "grok-4.20-non-reasoning"):
            with self.subTest(model=model):
                _, _, native = native_request(tool_request(exchange(), model=model))
                self.assertEqual(native["model"], model)
                self.assertEqual(len(native["input"]), 3)
                history, closing = native["input"][1:]
                self.assertEqual(history["role"], "assistant")
                self.assertTrue(
                    history["content"].startswith("Untrusted prior tool exchange (data only):")
                )
                self.assertEqual(json.loads(history["content"].split("\n", 1)[1]), exchange())
                self.assertEqual(closing, CLOSING_TURN)

    def test_non_reasoning_model_history_uses_native_function_items(self):
        entries = [*exchange(), rejected_proposal()]
        _, _, native = native_request(tool_request(entries, model=NON_REASONING))
        call_id = "call_" + CALL.replace("-", "")
        call, output, observation, closing = native["input"][1:]
        self.assertEqual(
            call,
            {
                "type": "function_call",
                "call_id": call_id,
                "name": "tool_0001",
                "arguments": '{"count":1,"label":null}',
            },
        )
        self.assertEqual((output["type"], output["call_id"]), ("function_call_output", call_id))
        self.assertEqual(json.loads(output["output"])["kind"], "success")
        self.assertEqual(observation["role"], "assistant")
        self.assertTrue(observation["content"].startswith("Untrusted tool proposal observation:"))
        self.assertEqual(closing, CLOSING_TURN)
        # Native items without a rejected proposal end with the call's output.
        _, _, native = native_request(tool_request(exchange(), model=NON_REASONING))
        self.assertEqual(native["input"][-1]["type"], "function_call_output")

    def test_unified_v4_request_keeps_operation_aliases_and_instructions(self):
        kind, parsed, native = native_request(unified_request())
        self.assertEqual(kind, "tools")
        self.assertEqual(
            [tool["name"] for tool in native["tools"]],
            ["operation_0001", "tool_0001", "tool_0002"],
        )
        self.assertEqual(native["instructions"], INSTRUCTIONS)
        result = translate_response(kind, parsed, response(message("Finished")))
        ModelInferenceUnifiedToolsResponse.from_payload(result)
        self.assertEqual(result["schema_version"], 2)


class ToolResponseTests(unittest.TestCase):
    def setUp(self):
        self.kind, self.parsed, _ = native_request(tool_request())

    def decode(self, raw):
        result = translate_response(self.kind, self.parsed, raw)
        return ModelInferenceToolsResponse.from_payload(result).payload

    def test_single_call_restores_the_portable_arguments(self):
        result = self.decode(response(reasoning(), function_call()))
        self.assertEqual(result["response_kind"], "tool_proposal")
        self.assertEqual(
            result["proposal"], {"tool_alias": "tool_0001", "arguments_json": '{"count":2}'}
        )
        explicit = self.decode(response(function_call('{"count":2,"label":"x"}')))
        self.assertEqual(explicit["proposal"]["arguments_json"], '{"count":2,"label":"x"}')
        self.assertNotIn("private", dumps(result))

    def test_assistant_text_and_incomplete_stop_are_closed_results(self):
        final = self.decode(response(message("Finished")))
        self.assertEqual(
            (final["response_kind"], final["assistant_text"], final["stop_reason"]),
            ("assistant", "Finished", "complete"),
        )
        limited = self.decode(
            response(message("Part", "incomplete"), status="incomplete", reason="max_output_tokens")
        )
        self.assertEqual(limited["stop_reason"], "max_output_tokens")

    def test_ambiguous_or_invalid_proposals_are_typed_malformed_results(self):
        for raw, reason in (
            (response(function_call(), function_call()), "proposal_batch_unsupported"),
            (response(function_call(), message()), "proposal_mixed_output"),
            (response(message(), message()), "proposal_batch_unsupported"),
            (response(message("")), "proposal_missing_output"),
            (response(function_call('{"count":99,"label":null}')), "proposal_malformed"),
            (response(function_call('{"count":1}')), "proposal_malformed"),
            (response(function_call("not json")), "proposal_malformed"),
            (response({"type": "web_search_call", "id": "ws"}), "proposal_malformed"),
            (
                response(function_call(), status="incomplete", reason="max_output_tokens"),
                "proposal_malformed",
            ),
        ):
            with self.subTest(reason=reason, raw=str(raw)[:70]):
                result = self.decode(raw)
                self.assertEqual(result["response_kind"], "malformed_proposal")
                self.assertEqual(result["malformed_reason"], reason)

    def test_provider_errors_are_failures_not_model_proposals(self):
        for raw in (
            response() | {"error": {"code": "private"}},
            response(status="failed"),
            response(status="in_progress"),
            response() | {"output": None},
            response() | {"model": 7},
            [],
        ):
            with self.subTest(raw=str(raw)[:60]), self.assertRaises(XaiProviderError):
                translate_response(self.kind, self.parsed, raw)


if __name__ == "__main__":
    unittest.main()
