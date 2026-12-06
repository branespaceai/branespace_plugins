"""Function-tool rounds: exact claims, closed exchange replay and untrusted proposals."""

import json
import unittest
from itertools import pairwise
from unittest.mock import Mock

from fixtures import (
    CALL,
    INSTRUCTIONS,
    MODEL,
    REJECTED_CALL,
    TEXT_MODEL,
    TOOL_MODEL,
    UNTRUSTED,
    artifact,
    exchange,
    instruction_request,
    response,
    tool_call,
    tool_request,
    unified_request,
)

from nvidia_nim_provider.api import PROVIDER_ID, NvidiaNimProviderError
from nvidia_nim_provider.catalog import TOOL_MODEL_IDS
from nvidia_nim_provider.codec import native_request, translate_response
from nvidia_nim_provider.tools import (
    OBSERVATION_PREFIX,
    TOOL_CONTRACTS,
    chat_payload,
    register_tool_contracts,
)


def decode(raw, payload=None):
    kind, parsed, _ = native_request(tool_request() if payload is None else payload)
    assert kind == "tools"
    return translate_response(kind, parsed, raw)


def proposal(arguments='{"count": 2}', **fields):
    return response(
        None, "tool_calls", model=TOOL_MODEL, tool_calls=[tool_call(arguments)], **fields
    )


class ToolTests(unittest.TestCase):
    def test_registration_claims_exact_contracts_for_the_documented_model(self):
        self.assertEqual(TOOL_MODEL_IDS, {"nvidia/nemotron-3.5-super-vl-120b-a12b"})
        context = Mock()
        register_tool_contracts(context, provider_id=PROVIDER_ID)
        contracts = [
            call.kwargs["contract_id"] for call in context.declare_provider_contract.call_args_list
        ]
        self.assertEqual(
            contracts,
            [
                "model.infer.tools.v1",
                "model.infer.contextual_tools.v3",
                "model.infer.contextual_tools.v4",
            ],
        )
        claims = {
            (call.kwargs["facet"].payload["model_id"], call.kwargs["facet"].payload["contract_id"])
            for call in context.declare_model_tool_contract_compatibility.call_args_list
        }
        self.assertEqual(
            claims,
            {(model, contract) for model in TOOL_MODEL_IDS for contract, _ in TOOL_CONTRACTS},
        )
        self.assertNotIn("model.infer.contextual_tools.v1", repr(claims))

    def test_exact_models_outside_the_static_claim_keep_their_requested_id(self):
        for model in (MODEL, TEXT_MODEL, "openai/gpt-oss-120b"):
            with self.subTest(model=model):
                _, _, native = native_request(instruction_request(model=model))
                self.assertEqual(native["model"], model)
                self.assertEqual([tool["type"] for tool in native["tools"]], ["function"])

    def test_wildcards_and_undeclared_packages_reject_before_access(self):
        tampered = tool_request()
        tampered["tool_definitions"][0]["definition_digest"] = "sha256:" + "0" * 64
        with_image = tool_request()
        with_image["input"].append(artifact())
        for payload in (
            tool_request(model="openai/*"),
            instruction_request(model="gpt-oss-*"),
            tool_request(model=MODEL) | {"compatibility_verified": True},
            tool_request(model=MODEL) | {"schema_version": 2},
            with_image,
            tampered,
            tool_request() | {"tool_exchange": "not a list"},
            instruction_request() | {"instructions": " "},
        ):
            with self.subTest(payload=payload), self.assertRaises(NvidiaNimProviderError):
                native_request(payload)

    def test_round_offers_declared_tools_with_one_call_policy_and_no_name_fields(self):
        _, _, native = native_request(tool_request())
        self.assertEqual(native["model"], TOOL_MODEL)
        self.assertEqual(native["tool_choice"], "auto")
        self.assertIs(native["parallel_tool_calls"], False)
        self.assertIs(native["stream"], False)
        self.assertEqual(native["max_tokens"], 128)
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
        self.assertEqual(
            native["messages"],
            [{"role": "user", "content": "Find notes."}],
        )
        self.assertTrue(all("name" not in message for message in native["messages"]))

    def test_exchange_replays_correlated_calls_and_keeps_data_out_of_instructions(self):
        _, _, native = native_request(instruction_request(exchange()))
        system, user, assistant, result, observation = native["messages"]
        self.assertEqual(system, {"role": "system", "content": INSTRUCTIONS})
        self.assertEqual(user["role"], "user")
        self.assertEqual(
            assistant,
            {
                "role": "assistant",
                "tool_calls": [
                    {
                        "id": CALL,
                        "type": "function",
                        "function": {"name": "tool_0001", "arguments": '{"count":1}'},
                    }
                ],
            },
        )
        self.assertEqual((result["role"], result["tool_call_id"]), ("tool", CALL))
        self.assertEqual(json.loads(result["content"])["text_content"], UNTRUSTED)
        self.assertEqual(observation["role"], "user")
        self.assertTrue(observation["content"].startswith(OBSERVATION_PREFIX))
        self.assertEqual(
            json.loads(observation["content"][len(OBSERVATION_PREFIX) :])["model_call_id"],
            REJECTED_CALL,
        )
        self.assertNotIn(UNTRUSTED, system["content"])
        self.assertNotIn("name", result)

    def test_v3_images_become_cores_notice_only_for_the_text_model(self):
        payload = instruction_request(model=TEXT_MODEL)
        image = artifact()
        payload["input"].append(image)
        _, _, native = native_request(payload)
        wire = json.dumps(native)
        self.assertNotIn(image["data"], wire)
        self.assertIn("[Image input unavailable for this model.]", wire)
        vision = instruction_request()
        vision["input"].append(image)
        _, _, native = native_request(vision)
        self.assertIn("data:image/png;base64," + image["data"], json.dumps(native))

    def test_no_round_ever_ends_with_an_assistant_message(self):
        rounds = (
            [],
            exchange()[:2],
            exchange(),
            exchange()[2:],
        )
        for entries in rounds:
            for payload in (
                tool_request(entries),
                instruction_request(entries),
                unified_request(entries),
            ):
                with self.subTest(entries=len(entries), version=payload.get("schema_version")):
                    _, _, native = native_request(payload)
                    self.assertNotEqual(native["messages"][-1]["role"], "assistant")
                    for before, after in pairwise(native["messages"]):
                        if before["role"] == "assistant":
                            # Each replayed call is answered immediately.
                            self.assertEqual(after["role"], "tool")
                            self.assertEqual(after["tool_call_id"], before["tool_calls"][0]["id"])

    def test_an_unsettled_proposal_is_refused_rather_than_sent_as_a_prefill(self):
        # Core never sends one; the codec refuses it anyway instead of dispatching.
        _, parsed, _ = native_request(tool_request())
        unsettled = dict(parsed) | {"tool_exchange": exchange()[:1]}
        with self.assertRaises(NvidiaNimProviderError):
            chat_payload(unsettled, {"model": TOOL_MODEL, "messages": [], "stream": False})

    def test_one_call_becomes_one_untrusted_proposal(self):
        for content in (None, "", "\n"):
            with self.subTest(content=content):
                raw = proposal()
                raw["choices"][0]["message"]["content"] = content
                result = decode(raw)
                self.assertEqual(result["response_kind"], "tool_proposal")
                self.assertEqual(result["proposal"]["tool_alias"], "tool_0001")
                self.assertEqual(json.loads(result["proposal"]["arguments_json"]), {"count": 2})

    def test_batches_mixed_output_and_malformed_calls_are_closed_outcomes(self):
        batch = proposal()
        batch["choices"][0]["message"]["tool_calls"] *= 2
        mixed = proposal()
        mixed["choices"][0]["message"]["content"] = "Let me look."
        wrong_reason = response(None, "stop", model=TOOL_MODEL, tool_calls=[tool_call()])
        cases = {
            "proposal_batch_unsupported": [batch],
            "proposal_mixed_output": [mixed],
            "proposal_malformed": [
                wrong_reason,
                proposal("not json"),
                proposal(7),
                response(None, "tool_calls", model=TOOL_MODEL, tool_calls=[{"type": "web"}]),
                response(None, "tool_calls", model=TOOL_MODEL, tool_calls="call"),
                response(None, "eos", model=TOOL_MODEL),
            ],
            "proposal_missing_output": [response("", "stop", model=TOOL_MODEL)],
        }
        for code, values in cases.items():
            for raw in values:
                with self.subTest(code=code, raw=raw):
                    result = decode(raw)
                    self.assertEqual(result["response_kind"], "malformed_proposal")
                    self.assertEqual(result["malformed_reason"], code)

    def test_final_answers_keep_completion_state_and_withhold_reasoning(self):
        for reason, stop in (("stop", "complete"), ("length", "max_output_tokens")):
            with self.subTest(reason=reason):
                result = decode(
                    response("done", reason, model=TOOL_MODEL, reasoning_content="private chain")
                )
                self.assertEqual(result["response_kind"], "assistant")
                self.assertEqual(result["stop_reason"], stop)
                self.assertEqual(result["assistant_text"], "done")
                self.assertNotIn("private chain", repr(result))
        stopped = decode(response("private text", "content_filter", model=TOOL_MODEL))
        self.assertEqual(
            (stopped["stop_reason"], stopped["assistant_text"]), ("provider_stopped", "")
        )

    def test_v4_uses_the_unified_response_version_and_operation_aliases(self):
        payload = unified_request()
        _, _, native = native_request(payload)
        self.assertEqual(
            [tool["function"]["name"] for tool in native["tools"]], ["operation_0001", "tool_0001"]
        )
        raw = response(
            None,
            "tool_calls",
            model=TOOL_MODEL,
            tool_calls=[tool_call('{"count":3}', name="operation_0001")],
        )
        result = decode(raw, payload)
        self.assertEqual(result["schema_version"], 2)
        self.assertEqual(result["proposal"]["tool_alias"], "operation_0001")

    def test_foreign_envelopes_and_server_side_tool_effects_are_provider_failures(self):
        # A reply may omit the model; one naming another model is never accepted.
        unnamed = proposal()
        del unnamed["model"]
        self.assertEqual(decode(unnamed)["response_kind"], "tool_proposal")
        for raw in (
            proposal() | {"model": "another-model"},
            proposal() | {"model": None},
            proposal(executed_tools=[{"type": "browser_search", "output": "private"}]),
            {"choices": []},
            proposal() | {"error": {"message": "private"}},
        ):
            with self.subTest(raw=raw), self.assertRaises(NvidiaNimProviderError):
                decode(raw)


if __name__ == "__main__":
    unittest.main()
