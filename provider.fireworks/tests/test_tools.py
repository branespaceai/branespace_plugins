"""Function-tool rounds: exact claims, closed exchange replay and untrusted proposals."""

import json
import unittest
from unittest.mock import Mock

from fixtures import (
    CALL,
    INSTRUCTIONS,
    MODEL,
    OTHER_ACCOUNT_MODEL,
    REJECTED_CALL,
    TOOL_MODEL,
    UNTRUSTED,
    VISION_MODEL,
    VISION_TOOL_MODEL,
    artifact,
    card,
    exchange,
    instruction_request,
    request,
    response,
    tool_call,
    tool_request,
    unified_request,
)
from test_structured import request as structured_request

from fireworks_provider.api import PROVIDER_ID, FireworksProviderError
from fireworks_provider.catalog import TOOL_MODEL_IDS
from fireworks_provider.codec import native_request, translate_response
from fireworks_provider.protocol import select_image_input
from fireworks_provider.tools import (
    OBSERVATION_PREFIX,
    TOOL_CONTRACTS,
    chat_payload,
    register_tool_contracts,
)

SECOND_CALL = "33333333-3333-4333-8333-333333333333"


def decode(raw, payload=None):
    kind, parsed, _ = native_request(tool_request() if payload is None else payload)
    assert kind == "tools"
    return translate_response(kind, parsed, raw)


def proposal(arguments='{"count": 2}', **fields):
    return response(
        None, "tool_calls", model=TOOL_MODEL, tool_calls=[tool_call(arguments)], **fields
    )


class ToolTests(unittest.TestCase):
    def test_registration_claims_exact_contracts_for_documented_function_models(self):
        self.assertEqual(
            TOOL_MODEL_IDS,
            {
                "accounts/fireworks/models/deepseek-v4p1-flash-1017",
                "accounts/fireworks/models/glm-5p3",
                "accounts/fireworks/models/kimi-k3p1-pro",
                "accounts/fireworks/models/minimax-m3",
            },
        )
        self.assertLessEqual({TOOL_MODEL, VISION_TOOL_MODEL}, TOOL_MODEL_IDS)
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
        for model in (MODEL, VISION_MODEL, OTHER_ACCOUNT_MODEL):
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
            tool_request(model="accounts/fireworks/models/*"),
            instruction_request(model="*"),
            tool_request(model="glm-5p3"),
            tool_request(model="accounts/fireworks/routers/auto"),
            tool_request(model=MODEL) | {"compatibility_verified": True},
            tool_request(model=MODEL) | {"schema_version": 2},
            with_image,
            tampered,
            tool_request() | {"tool_exchange": "not a list"},
            instruction_request() | {"instructions": " "},
        ):
            with self.subTest(payload=payload), self.assertRaises(FireworksProviderError):
                native_request(payload)

    def test_round_offers_declared_tools_with_auto_choice_and_no_name_fields(self):
        _, _, native = native_request(tool_request())
        self.assertEqual(native["model"], TOOL_MODEL)
        self.assertEqual(native["tool_choice"], "auto")
        self.assertIs(native["parallel_tool_calls"], False)
        self.assertNotIn("strict", json.dumps(native["tools"]))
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
            [{"role": "user", "content": [{"type": "text", "text": "Find notes."}]}],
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
                "content": None,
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

    def test_v3_images_follow_the_card_and_only_the_user_turn_changes(self):
        image = artifact()
        for model, sent in ((TOOL_MODEL, False), (VISION_TOOL_MODEL, True)):
            with self.subTest(model=model):
                payload = instruction_request(exchange(), model=model)
                payload["input"].append(image)
                native = select_image_input(native_request(payload)[2], card(model))
                wire = json.dumps(native)
                self.assertIs(image["data"] in wire, sent)
                self.assertIs("[Image input unavailable for this model.]" in wire, not sent)
                self.assertEqual(
                    [message["role"] for message in native["messages"]],
                    ["system", "user", "assistant", "tool", "user"],
                )

    def test_no_request_of_any_kind_ends_with_an_assistant_message(self):
        # A last assistant message is a prefill to some servers, and others let the
        # model continue the data above as its own text. Every kind and every
        # settled exchange shape must end on the user's side.
        first, success, observation = exchange()
        second = [
            first | {"model_call_id": SECOND_CALL},
            success | {"model_call_id": SECOND_CALL},
        ]
        contextual = request(model=VISION_MODEL)
        contextual["input"].append(artifact())
        payloads = [
            ("text", request()),
            ("contextual", contextual),
            ("structured", structured_request()),
        ]
        for shape in (
            [],
            [first, success],
            [first, success, observation],
            [observation],
            [first, success, *second],
            [observation, first, success],
        ):
            for build in (tool_request, instruction_request, unified_request):
                kinds = [entry["kind"] for entry in shape]
                payloads.append((f"{build.__name__} {kinds}", build(shape)))
        for label, payload in payloads:
            with self.subTest(request=label):
                _, _, native = native_request(payload)
                self.assertIn(native["messages"][-1]["role"], ("user", "tool"))
        # Even if an unsettled proposal reached the codec, it would never be sent.
        _, parsed, native = native_request(tool_request())
        with self.assertRaises(FireworksProviderError):
            chat_payload(parsed | {"tool_exchange": [first]}, native)

    def test_one_call_becomes_one_untrusted_proposal(self):
        # Fireworks may return arguments as a JSON string or an object.
        as_object = proposal({"count": 2})
        self.assertEqual(json.loads(decode(as_object)["proposal"]["arguments_json"]), {"count": 2})
        short = proposal() | {"model": "glm-5p3"}
        self.assertEqual(decode(short)["response_kind"], "tool_proposal")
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
                response(
                    None,
                    "tool_calls",
                    model=TOOL_MODEL,
                    tool_calls=[{"id": "c", "type": "function", "function": "tool_0001"}],
                ),
                # Not in Fireworks' documented finish reasons.
                response("private text", "content_filter", model=TOOL_MODEL),
                response("private text", "eos", model=TOOL_MODEL),
                response("text", "function_call", model=TOOL_MODEL),
                response("text", None, model=TOOL_MODEL),
            ],
            "proposal_missing_output": [
                response("", "stop", model=TOOL_MODEL),
                response(None, "stop", model=TOOL_MODEL),
            ],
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
        stopped = decode(response("private text", refusal="private reason", model=TOOL_MODEL))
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
        for raw in (
            proposal() | {"model": "accounts/fireworks/models/another-model"},
            proposal() | {"model": "auto"},
            proposal(executed_tools=[{"type": "browser_search", "output": "private"}]),
            {"choices": []},
            proposal() | {"error": {"message": "private"}},
        ):
            with self.subTest(raw=raw), self.assertRaises(FireworksProviderError):
                decode(raw)


if __name__ == "__main__":
    unittest.main()
