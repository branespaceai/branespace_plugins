"""Closed function-tool packages and Mistral tool calls; synthetic responses only."""

import json
import re
import unittest
import uuid
from unittest.mock import Mock

from branespace.plugin_api.contracts.model_infer_tools_v1 import ModelInferenceToolsResponse
from branespace.plugin_api.contracts.models.infer_contextual_tools_v4 import (
    ModelInferenceUnifiedToolsResponse,
)
from fixtures import (
    CALL,
    CANONICAL,
    INSTRUCTIONS,
    MODEL,
    PRIVATE,
    UNTRUSTED,
    exchange,
    instruction_request,
    response,
    tool_call,
    tool_request,
    unified_exchange,
    unified_request,
)

from mistral_provider import codec, tools
from mistral_provider.api import MistralProviderError

ALIASES = frozenset((MODEL, CANONICAL))
ID_PATTERN = re.compile(r"[A-Za-z0-9]{9}")


def decode(raw, payload=None):
    kind, parsed, _ = codec.native_request(payload or tool_request())
    return codec.translate_response(kind, raw, parsed, ALIASES)


class ToolRequestTests(unittest.TestCase):
    def test_registration_claims_exact_contracts_for_documented_models_only(self):
        context = Mock()
        tools.register_tool_contracts(context, provider_id="provider")
        contracts = [
            call.kwargs["contract_id"] for call in context.declare_provider_contract.call_args_list
        ]
        self.assertEqual(
            contracts,
            [
                "model.infer.tools.v1",
                "model.infer.contextual_tools.v1",
                "model.infer.contextual_tools.v3",
                "model.infer.contextual_tools.v4",
            ],
        )
        facets = [
            call.kwargs["facet"]
            for call in context.declare_model_tool_contract_compatibility.call_args_list
        ]
        self.assertEqual(len(facets), 4 * len(tools.TOOL_MODEL_IDS))
        self.assertEqual({facet.payload["model_id"] for facet in facets}, set(tools.TOOL_MODEL_IDS))
        self.assertTrue(all(model.endswith("-latest") for model in tools.TOOL_MODEL_IDS))

    def test_exact_models_outside_the_static_claim_keep_their_requested_id(self):
        for model in (CANONICAL, "magistral-medium-latest"):
            with self.subTest(model=model):
                _, _, native = codec.native_request(tool_request(model=model))
                self.assertEqual(native["model"], model)

    def test_undeclared_versions_and_tampered_packages_reject_before_access(self):
        tampered = tool_request()
        tampered["tool_definitions"][0]["definition_digest"] = "sha256:" + "0" * 64
        unsettled = tool_request(exchange()[:1])
        for payload in (
            tool_request(model="mistral-*"),
            tool_request(model=CANONICAL) | {"schema_version": 2},
            tool_request(model=CANONICAL) | {"compatibility_verified": True},
            tampered,
            unsettled,
            instruction_request() | {"instructions": "   "},
            tool_request() | {"tool_choice": "any"},
        ):
            with self.subTest(payload=payload), self.assertRaises(MistralProviderError):
                codec.native_request(payload)

    def test_round_offers_declared_tools_with_one_call_policy(self):
        kind, _, native = codec.native_request(tool_request())
        self.assertEqual(kind, "tools")
        self.assertEqual(
            native["tools"],
            [
                {
                    "type": "function",
                    "function": {
                        "name": "tool_0001",
                        "description": "Read notes\n\nRead local notes.",
                        "parameters": json.loads(
                            tool_request()["tool_definitions"][0]["arguments_schema_canonical_json"]
                        ),
                    },
                }
            ],
        )
        self.assertEqual(native["tool_choice"], "auto")
        self.assertIs(native["parallel_tool_calls"], False)
        self.assertEqual(
            native["messages"],
            [{"role": "user", "content": [{"type": "text", "text": "Find notes."}]}],
        )
        self.assertEqual(native["max_tokens"], 128)

    def test_exchange_replays_correlated_calls_and_keeps_data_out_of_instructions(self):
        _, _, native = codec.native_request(instruction_request(exchange()))
        roles = [message["role"] for message in native["messages"]]
        self.assertEqual(roles, ["system", "user", "assistant", "tool", "user"])
        system, _, proposal, result, observation = native["messages"]
        self.assertEqual(system, {"role": "system", "content": INSTRUCTIONS})
        call = proposal["tool_calls"][0]
        self.assertEqual(proposal["content"], "")
        self.assertTrue(ID_PATTERN.fullmatch(call["id"]))
        self.assertEqual(call["id"], tools.tool_call_id(CALL))
        self.assertEqual(call["function"], {"name": "tool_0001", "arguments": '{"count":1}'})
        self.assertEqual((result["tool_call_id"], result["name"]), (call["id"], "tool_0001"))
        self.assertEqual(json.loads(result["content"]), exchange()[1])
        self.assertTrue(observation["content"].startswith(tools.OBSERVATION_PREFIX))
        self.assertEqual(
            json.loads(observation["content"][len(tools.OBSERVATION_PREFIX) :]), exchange()[2]
        )
        self.assertNotIn(UNTRUSTED, system["content"])

    def test_tool_call_ids_are_deterministic_alphanumeric_and_distinct(self):
        calls = [str(uuid.UUID(int=index, version=4)) for index in range(2000)]
        ids = [tools.tool_call_id(call) for call in calls]
        self.assertTrue(all(ID_PATTERN.fullmatch(value) for value in ids))
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(ids, [tools.tool_call_id(call) for call in calls])


class ToolResponseTests(unittest.TestCase):
    def test_one_call_becomes_one_untrusted_proposal(self):
        for arguments in ('{"count": 2}', ' {"count":2} ', {"count": 2}):
            with self.subTest(arguments=arguments):
                result = decode(response("", "tool_calls", tool_calls=[tool_call(arguments)]))
                parsed = ModelInferenceToolsResponse.from_payload(result).result
                self.assertEqual(parsed.tool_alias, "tool_0001")
                self.assertEqual(json.loads(parsed.arguments_json), {"count": 2})

    def test_batches_mixed_output_and_malformed_calls_are_closed_outcomes(self):
        for raw, reason in (
            (
                response("", "tool_calls", tool_calls=[tool_call(), tool_call()]),
                "proposal_batch_unsupported",
            ),
            (
                response("Also text", "tool_calls", tool_calls=[tool_call()]),
                "proposal_mixed_output",
            ),
            (response("", "stop"), "proposal_missing_output"),
            (response("", "stop", tool_calls=[tool_call()]), "proposal_malformed"),
            (response("", "tool_calls"), "proposal_malformed"),
            (response("", "tool_calls", tool_calls=[tool_call(7)]), "proposal_malformed"),
            (response("", "tool_calls", tool_calls=[tool_call("not json")]), "proposal_malformed"),
            (response("", "tool_calls", tool_calls=[tool_call(name=None)]), "proposal_malformed"),
            (response("", "tool_calls", tool_calls={"id": "x"}), "proposal_malformed"),
        ):
            with self.subTest(raw=raw):
                result = ModelInferenceToolsResponse.from_payload(decode(raw)).payload
                self.assertEqual(result["response_kind"], "malformed_proposal")
                self.assertEqual(result["malformed_reason"], reason)

    def test_final_answers_keep_completion_state_and_withhold_reasoning(self):
        content = [
            {"type": "thinking", "thinking": [{"type": "text", "text": PRIVATE}]},
            {"type": "text", "text": "Done."},
        ]
        result = ModelInferenceToolsResponse.from_payload(decode(response(content))).payload
        self.assertEqual(
            (result["response_kind"], result["assistant_text"], result["stop_reason"]),
            ("assistant", "Done.", "complete"),
        )
        self.assertNotIn(PRIVATE, repr(result))
        for reason in ("length", "model_length"):
            limited = decode(response("Partial", reason))
            self.assertEqual(limited["stop_reason"], "max_output_tokens")

    def test_v4_uses_the_unified_response_version_and_operation_aliases(self):
        payload = unified_request(unified_exchange())
        _, _, native = codec.native_request(payload)
        self.assertEqual(
            [m["role"] for m in native["messages"]], ["system", "user", "assistant", "tool"]
        )
        self.assertEqual(
            native["messages"][2]["tool_calls"][0]["function"]["name"], "operation_0001"
        )
        self.assertEqual(
            {tool["function"]["name"] for tool in native["tools"]}, {"operation_0001", "tool_0001"}
        )
        raw = response("", "tool_calls", tool_calls=[tool_call(name="operation_0001")])
        result = ModelInferenceUnifiedToolsResponse.from_payload(decode(raw, payload)).payload
        self.assertEqual(result["schema_version"], 2)
        self.assertEqual(result["proposal"]["tool_alias"], "operation_0001")

    def test_generation_errors_and_foreign_responses_are_provider_failures(self):
        for raw in (
            response("", "error"),
            response("", "tool_calls", model="mistral-large-latest", tool_calls=[tool_call()]),
            response([{"type": "document_url", "document_url": "https://private.invalid"}], "stop"),
            {"choices": []},
        ):
            with self.subTest(raw=raw), self.assertRaises(MistralProviderError):
                decode(raw)


if __name__ == "__main__":
    unittest.main()
