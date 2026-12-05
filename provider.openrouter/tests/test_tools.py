"""Contract versions, role mapping and fail-closed native tool replies."""

import json
import unittest

from fixtures import MODEL, artifact, completion
from tool_fixtures import (
    ALIAS,
    INSTRUCTIONS,
    NOTE,
    SCHEMA,
    native_call,
    settled_exchange,
    tool_request,
)

from openrouter_provider.api import OpenRouterProviderError
from openrouter_provider.protocol import parse_request, translate_response
from openrouter_provider.tools import CONTINUE_AFTER_EXCHANGE


class ToolCodecTests(unittest.TestCase):
    def test_every_registered_request_version_preserves_schema_and_input(self):
        for version, image in ((1, False), (1, True), (2, False), (2, True), (3, False), (4, True)):
            with self.subTest(version=version, image=image):
                payload = tool_request(version)
                if image:
                    payload["input"].append(artifact())
                parsed, body = parse_request(payload)
                self.assertEqual(body["model"], payload["model"]["requested_model_id"])
                self.assertEqual(body["stream"], False)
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
                raw = completion(None, "tool_calls")
                raw["choices"][0]["message"].update(
                    tool_calls=[native_call(name)], reasoning="private-reasoning"
                )
                result = translate_response(raw, parsed, response_model_ids=frozenset({MODEL}))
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
        _, body = parse_request(tool_request(3, entries))
        messages = body["messages"]
        self.assertEqual(messages[0], {"role": "system", "content": INSTRUCTIONS})
        self.assertEqual(
            [message["role"] for message in messages], ["system", "user", "assistant", "user"]
        )
        self.assertEqual(json.loads(messages[-2]["content"].split("\n", 1)[1]), entries)
        self.assertIn(NOTE, messages[-2]["content"])
        self.assertNotIn("tool_calls", messages[-2])
        self.assertEqual(messages[-1], {"role": "user", "content": CONTINUE_AFTER_EXCHANGE})
        self.assertNotIn(NOTE, messages[-1]["content"])
        with self.assertRaises(OpenRouterProviderError):
            parse_request(tool_request(3, entries[:1]))
        invalid = tool_request(4)
        invalid["result_schema"] = {}
        with self.assertRaises(OpenRouterProviderError):
            parse_request(invalid)

    def test_every_tool_round_ends_with_a_user_message(self):
        # OpenRouter treats a last assistant message as a prefill, which Claude 4.6 and
        # later reject with HTTP 400.
        for version in (1, 2, 3, 4):
            with self.subTest(version=version):
                _, body = parse_request(tool_request(version, settled_exchange()))
                self.assertEqual(body["messages"][-1]["role"], "user")
                self.assertEqual(body["messages"][-2]["role"], "assistant")

    def test_incomplete_mixed_multiple_and_invalid_proposals_have_no_callable_result(self):
        parsed, _ = parse_request(tool_request(4))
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
                raw = completion(None, finish)
                raw["choices"][0]["message"].update(message)
                self.assertEqual(
                    translate_response(raw, parsed, response_model_ids=frozenset({MODEL})),
                    {
                        "schema_version": 2,
                        "response_kind": "malformed_proposal",
                        "malformed_reason": code,
                    },
                )
        raw = completion("finished", "stop")
        self.assertEqual(
            translate_response(raw, parsed, response_model_ids=frozenset({MODEL})),
            {
                "schema_version": 2,
                "response_kind": "assistant",
                "assistant_text": "finished",
                "stop_reason": "complete",
            },
        )
