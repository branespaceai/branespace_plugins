"""Contract versions, role mapping and fail-closed native tool replies."""

import json
import unittest

from fixtures import artifact, response
from tool_fixtures import (
    ALIAS,
    INSTRUCTIONS,
    NOTE,
    SCHEMA,
    native_call,
    settled_exchange,
    tool_request,
)

from llamacpp_provider.api import LlamaCppProviderError
from llamacpp_provider.protocol import native_request, translate_response
from llamacpp_provider.tools import CONTINUE_AFTER_EXCHANGE


class ToolCodecTests(unittest.TestCase):
    def test_a_tool_request_requires_a_concrete_instance_id(self):
        for model in ("*", "model-*"):
            with self.subTest(model=model), self.assertRaises(LlamaCppProviderError):
                native_request(tool_request() | {"model": {"requested_model_id": model}})

    def test_an_error_in_a_choice_cannot_become_a_tool_proposal(self):
        parsed, _ = native_request(tool_request())
        raw = response(None, "tool_calls")
        raw["choices"][0]["message"].update(tool_calls=[native_call()])
        raw["choices"][0]["error"] = {"message": "private diagnostic"}
        with self.assertRaises(LlamaCppProviderError) as error:
            translate_response(raw, parsed)
        self.assertNotIn("private diagnostic", str(error.exception))

    def test_every_registered_request_version_preserves_schema_and_input(self):
        for version, image in ((1, False), (1, True), (2, False), (2, True), (3, False), (4, True)):
            with self.subTest(version=version, image=image):
                payload = tool_request(version)
                if image:
                    payload["input"].append(artifact())
                parsed, body = native_request(payload)
                self.assertEqual(body["model"], payload["model"]["requested_model_id"])
                self.assertEqual(body["stream"], False)
                self.assertIs(body["parallel_tool_calls"], False)
                self.assertNotIn("tool_choice", body)
                self.assertEqual(
                    body["tools"][-1],
                    {
                        "type": "function",
                        "function": {
                            "name": ALIAS,
                            "description": "Count\n\nCount synthetic entries.",
                            "parameters": SCHEMA,
                        },
                    },
                )
                messages = body["messages"]
                if version >= 3:
                    self.assertEqual(messages[0], {"role": "system", "content": INSTRUCTIONS})
                else:
                    self.assertEqual(len(messages), 1)
                self.assertEqual(messages[-1]["role"], "user")
                if image:
                    self.assertTrue(
                        messages[-1]["content"][-1]["image_url"]["url"].startswith(
                            "data:image/png;base64,"
                        )
                    )
                    self.assertNotIn("private-local-name", str(body))
                name = "operation_0001" if version == 4 else ALIAS
                raw = response(None, "tool_calls")
                raw["choices"][0]["message"].update(
                    tool_calls=[native_call(name)], reasoning="private-reasoning"
                )
                result = translate_response(raw, parsed)
                self.assertEqual(
                    result,
                    {
                        "schema_version": 2 if version == 4 else 1,
                        "response_kind": "tool_proposal",
                        "proposal": {"tool_alias": name, "arguments_json": '{"count":2}'},
                    },
                )
                self.assertNotIn("private-reasoning", repr(result))

    def test_settled_exchange_keeps_untrusted_data_out_of_engine_instructions(self):
        entries = settled_exchange()
        _, body = native_request(tool_request(3, entries))
        messages = body["messages"]
        self.assertEqual(messages[0], {"role": "system", "content": INSTRUCTIONS})
        self.assertEqual(
            [message["role"] for message in messages],
            ["system", "user", "assistant", "tool", "assistant", "user"],
        )
        # A rejected proposal's observation would leave an assistant message last.
        self.assertEqual(messages[-1], {"role": "user", "content": CONTINUE_AFTER_EXCHANGE})
        call = messages[2]["tool_calls"][0]
        self.assertEqual(call["function"], {"name": ALIAS, "arguments": '{"count":1}'})
        self.assertRegex(call["id"], r"^[A-Za-z0-9]{9}$")
        self.assertEqual(messages[3]["tool_call_id"], call["id"])
        self.assertEqual(json.loads(messages[3]["content"])["text_content"], NOTE)
        self.assertEqual(json.loads(messages[4]["content"].split("\n", 1)[1]), entries[2])
        _, body = native_request(tool_request(3, entries[:2]))
        self.assertEqual(body["messages"][-1]["role"], "tool")
        with self.assertRaises(LlamaCppProviderError):
            native_request(tool_request(3, entries[:1]))
        invalid = tool_request(4)
        invalid["result_schema"] = {}
        with self.assertRaises(LlamaCppProviderError):
            native_request(invalid)

    def test_no_tool_round_ends_with_an_assistant_message(self):
        entries = settled_exchange()
        rejected = entries[2]
        for version in (1, 2, 3, 4):
            for exchange in ((), entries[:2], entries, [rejected], [rejected, *entries[:2]]):
                with self.subTest(version=version, exchange=len(exchange)):
                    _, body = native_request(tool_request(version, exchange))
                    last = body["messages"][-1]
                    self.assertNotEqual(last["role"], "assistant")
                    if exchange and exchange[-1] is rejected:
                        self.assertEqual(last, {"role": "user", "content": CONTINUE_AFTER_EXCHANGE})

    def test_incomplete_mixed_multiple_and_invalid_proposals_have_no_callable_result(self):
        parsed, _ = native_request(tool_request(4))
        good = native_call()
        for message, finish, code in (
            ({"tool_calls": [good, good]}, "tool_calls", "proposal_batch_unsupported"),
            (
                {"tool_calls": [good], "content": "private mixed output"},
                "tool_calls",
                "proposal_mixed_output",
            ),
            (
                {"tool_calls": [good], "refusal": "private refusal"},
                "tool_calls",
                "proposal_mixed_output",
            ),
            ({"tool_calls": [good]}, "length", "proposal_malformed"),
            (
                {"tool_calls": [native_call(arguments='{"a":1,"a":2}')]},
                "tool_calls",
                "proposal_malformed",
            ),
            (
                {"tool_calls": [native_call(arguments='{"count":')]},
                "tool_calls",
                "proposal_malformed",
            ),
            ({"tool_calls": [good | {"id": ""}]}, "tool_calls", "proposal_malformed"),
            (
                {"tool_calls": [{"type": "function", "id": "test"}]},
                "tool_calls",
                "proposal_malformed",
            ),
            ({"tool_calls": []}, "tool_calls", "proposal_malformed"),
            ({}, "stop", "proposal_missing_output"),
        ):
            with self.subTest(finish=finish, code=code):
                raw = response(None, finish)
                raw["choices"][0]["message"].update(message)
                self.assertEqual(
                    translate_response(raw, parsed),
                    {
                        "schema_version": 2,
                        "response_kind": "malformed_proposal",
                        "malformed_reason": code,
                    },
                )
        raw = response("finished", "stop")
        self.assertEqual(
            translate_response(raw, parsed),
            {
                "schema_version": 2,
                "response_kind": "assistant",
                "assistant_text": "finished",
                "stop_reason": "complete",
            },
        )
