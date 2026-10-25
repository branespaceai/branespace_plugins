from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from test_anthropic_provider import MODEL, context, request, response
from test_http_transport_child import ResponseServer, loopback_child_program

import anthropic_provider as provider
from anthropic_messages import MESSAGES_URL
from branespace_anthropic_http_transport import AnthropicHttpTransportError


def structured_request(*, maximum=524288):
    payload = request()
    payload["input"].append({"type": "text", "text": "second"})
    payload["generation"] = {"max_output_tokens": 768}
    schema = {
        "type": "object",
        "properties": {
            "decision": {"type": "string", "enum": ["retain", "decline"]},
            "propositions": {"type": "array", "items": {"type": "string"}, "maxItems": 4},
        },
        "required": ["decision", "propositions"],
        "additionalProperties": False,
    }
    payload["result_schema"] = {
        "schema_language": "model.result_schema.v1",
        "schema_canonical_json": json.dumps(schema, sort_keys=True, separators=(",", ":")),
        "max_result_bytes": maximum,
    }
    return payload


def structured_response(text='{"decision":"decline","propositions":[]}'):
    return response() | {"content": [{"type": "text", "text": text}]}


class AnthropicStructuredTests(unittest.TestCase):
    def invoke(self, native, payload=None):
        with patch.object(
            provider,
            "run_anthropic_http_transport_process",
            return_value=json.dumps(native).encode(),
        ) as transport:
            result = provider.handle_model_infer(
                SimpleNamespace(payload=payload or structured_request()), context()
            )
        self.assertEqual(transport.call_count, 1)
        return result, transport.call_args.args[0]

    def test_unlisted_model_and_exact_schema_are_sent_without_input_reordering(self):
        result, wire = self.invoke(structured_response())
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"decline","propositions":[]}')
        self.assertEqual(
            result["provider_trace"]["response_schema"], "model.infer.response.structured.v1"
        )
        native = json.loads(wire.data)
        self.assertEqual(native["model"], MODEL)
        self.assertEqual(native["messages"][0]["content"], structured_request()["input"])
        self.assertIn(
            structured_request()["result_schema"]["schema_canonical_json"], native["system"]
        )
        self.assertEqual(native["max_tokens"], 768)
        self.assertNotIn("tools", native)

    def test_only_complete_whole_json_or_bounded_whole_fence_is_accepted(self):
        for text in (
            ' { "decision": "decline", "propositions": [] } ',
            '```json\n{"decision":"decline","propositions":[]}\n```',
            '```JSON\r\n{"decision":"decline","propositions":[]}\r\n```',
        ):
            with self.subTest(text=text):
                result, _ = self.invoke(structured_response(text))
                self.assertEqual(result["outcome"], "complete")

    def test_schema_mismatch_duplicate_nonfinite_and_prose_never_become_success(self):
        for text in (
            '{"decision":"wrong","propositions":[]}',
            '{"decision":"decline","propositions":[],"extra":1}',
            '{"decision":"decline","decision":"retain","propositions":[]}',
            '{"decision":"decline","propositions":[NaN]}',
            'before {"decision":"decline","propositions":[]}',
            '{"decision":"decline","propositions":[]} {}',
            '```python\n{"decision":"decline","propositions":[]}\n```',
        ):
            with self.subTest(text=text):
                result, _ = self.invoke(structured_response(text))
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result.code.value, "provider_failed")

    def test_context_overflow_is_failure_not_output_truncation_or_retry(self):
        result, _ = self.invoke(
            structured_response() | {"stop_reason": "model_context_window_exceeded"}
        )
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(result.code.value, "provider_failed")

    def test_partial_refused_stopped_results_withhold_any_json(self):
        for stop, outcome in (
            ("max_tokens", "max_output_tokens"),
            ("refusal", "refused"),
            ("stop_sequence", "provider_stopped"),
        ):
            native = structured_response() | {"stop_reason": stop}
            result, _ = self.invoke(native)
            self.assertEqual(result["outcome"], outcome)
            self.assertNotIn("value_canonical_json", result)
        result, _ = self.invoke(
            response()
            | {
                "content": [{"type": "thinking", "thinking": "private", "signature": "private"}],
                "stop_reason": "max_tokens",
            }
        )
        self.assertEqual(result["outcome"], "max_output_tokens")
        self.assertNotIn("private", repr(result))

    def test_result_byte_limit_and_unknown_or_multiple_native_results_fail(self):
        result, _ = self.invoke(structured_response(), structured_request(maximum=8))
        self.assertEqual(result.code.value, "provider_failed")
        for changes in (
            {"stop_reason": None},
            {"stop_reason": "pause_turn"},
            {"content": [{"type": "text", "text": "{}"}, {"type": "text", "text": "{}"}]},
        ):
            result, _ = self.invoke(structured_response() | changes)
            self.assertEqual(result.code.value, "provider_failed")

    def test_invalid_structured_request_never_accesses_connection_or_transport(self):
        ctx = context()
        payload = structured_request()
        payload["result_schema"]["schema_language"] = "arbitrary-schema"
        with patch.object(provider, "run_anthropic_http_transport_process") as transport:
            result = provider.handle_model_infer(SimpleNamespace(payload=payload), ctx)
        self.assertEqual(result.code.value, "request_rejected")
        ctx.require_default_connection.assert_not_called()
        transport.assert_not_called()

    def test_transport_timeout_retains_typed_failure_without_retry(self):
        with patch.object(
            provider,
            "run_anthropic_http_transport_process",
            side_effect=AnthropicHttpTransportError("timeout"),
        ) as transport:
            result = provider.handle_model_infer(
                SimpleNamespace(payload=structured_request()), context()
            )
        self.assertEqual(result.code.value, "timeout")
        self.assertEqual(transport.call_count, 1)

    def test_structured_handler_crosses_real_child_and_closed_result_validator(self):
        native = structured_response()
        with ResponseServer(body=json.dumps(native).encode()) as server:
            url = server.url("/v1/messages")
            with loopback_child_program(url), patch.object(provider, "MESSAGES_URL", url):
                result = provider.handle_model_infer(
                    SimpleNamespace(payload=structured_request()), context()
                )
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(server.requests, ["/v1/messages"])
        self.assertEqual(MESSAGES_URL, "https://api.anthropic.com/v1/messages")


if __name__ == "__main__":
    unittest.main()
