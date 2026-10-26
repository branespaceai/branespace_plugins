import json
import unittest
from unittest.mock import patch

from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from test_api import endpoint
from test_http_transport_child import loopback_child_program
from test_provider import context, request, response

import gemini_provider.api as api
import gemini_provider.runtime as provider


def structured_request():
    req = request()
    req.payload["result_schema"] = {
        "schema_language": "model.result_schema.v1",
        "schema_canonical_json": json.dumps(
            {
                "type": "object",
                "properties": {"memory": {"type": "string"}},
                "required": ["memory"],
                "additionalProperties": False,
            },
            sort_keys=True,
            separators=(",", ":"),
        ),
        "max_result_bytes": 256,
    }
    return req


class GeminiStructuredTests(unittest.TestCase):
    def test_schema_instruction_and_strict_result_through_actual_child(self):
        req = structured_request()
        raw = response([{"text": '{"memory":"Synthetic remembered fact"}'}])
        real_send = api.request_json
        with endpoint(raw) as (url, calls), loopback_child_program(url):

            def local_send(**values):
                return real_send(**(values | {"url": url}))

            with patch.object(provider, "request_json", side_effect=local_send):
                result = provider.handle_model_infer(req, context())
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"memory":"Synthetic remembered fact"}')
        body = json.loads(calls[0][3])
        self.assertIn(
            req.payload["result_schema"]["schema_canonical_json"],
            body["systemInstruction"]["parts"][0]["text"],
        )
        self.assertNotIn("tools", body)
        self.assertEqual(
            result["provider_trace"]["response_schema"], "model.infer.response.structured.v1"
        )
        self.assertEqual(len(calls), 1)

    def test_incomplete_and_blocked_never_release_partial_value(self):
        for finish, outcome in (
            ("MAX_TOKENS", "max_output_tokens"),
            ("SAFETY", "provider_stopped"),
        ):
            with patch.object(
                provider,
                "request_json",
                return_value=response([{"text": '{"memory":"PRIVATE"}'}], finish),
            ):
                result = provider.handle_model_infer(structured_request(), context())
            self.assertEqual(result["outcome"], outcome)
            self.assertNotIn("value_canonical_json", result)
            self.assertNotIn("PRIVATE", str(result))

    def test_duplicate_noncanonical_schema_invalid_oversized_and_deep_values_fail(self):
        for text in (
            '{"memory":"a","memory":"b"}',
            '{"memory":3}',
            '{"unknown":"x"}',
            '{"memory":"x"} trailing',
            '{"memory":NaN}',
            "[" * 1000 + "0" + "]" * 1000,
            '{"memory":"' + "x" * 256 + '"}',
        ):
            with (
                self.subTest(text=text[:30]),
                patch.object(
                    provider, "request_json", return_value=response([{"text": text}])
                ) as send,
            ):
                result = provider.handle_model_infer(structured_request(), context())
            self.assertIsInstance(result, CapabilityProviderFailure)
            send.assert_called_once()

    def test_one_outer_json_fence_is_allowed_without_substring_repair(self):
        with patch.object(
            provider,
            "request_json",
            return_value=response([{"text": '```json\n{"memory":"fact"}\n```'}]),
        ):
            result = provider.handle_model_infer(structured_request(), context())
        self.assertEqual(result["value_canonical_json"], '{"memory":"fact"}')

    def test_invalid_schema_fails_before_secret_or_transport(self):
        req = structured_request()
        req.payload["result_schema"]["schema_canonical_json"] = '{"type":"unknown"}'
        ctx = context()
        with patch.object(provider, "request_json") as send:
            result = provider.handle_model_infer(req, ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        send.assert_not_called()
        ctx.require_default_connection.assert_not_called()
