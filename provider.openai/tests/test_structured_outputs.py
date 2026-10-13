from __future__ import annotations

import json
import unittest
import urllib.request
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from openai_contract_fixtures import ProviderOperationContext, RecordingTransport, model_request
from test_http_transport_child import (
    ResponseServer,
    capture_transport_processes,
    loopback_child_program,
)

import openai_provider
from openai_structured_outputs import parse_request, responses_payload


def schema():
    return {
        "type": "object",
        "properties": {
            "decision": {"type": "string", "enum": ["decline", "retain"]},
            "propositions": {
                "type": "array",
                "maxItems": 4,
                "items": {"type": "string", "minLength": 1, "maxLength": 64},
            },
        },
        "required": ["decision", "propositions"],
        "additionalProperties": False,
    }


def request_payload(result_schema=None, *, model_id="gpt-5.6-terra", max_bytes=524288):
    payload = model_request("First block", model_id=model_id)
    payload["input"].append({"type": "text", "text": "Second block"})
    payload["result_schema"] = {
        "schema_language": "model.result_schema.v1",
        "schema_canonical_json": json.dumps(
            schema() if result_schema is None else result_schema,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        "max_result_bytes": max_bytes,
    }
    return payload


def native_response(text=' { "propositions": [], "decision": "decline" } '):
    return {
        "model": "gpt-5.6-terra",
        "status": "completed",
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": text, "annotations": []}],
            }
        ],
    }


class StructuredOutputsTests(unittest.TestCase):
    def test_unlisted_model_uses_schema_instruction_and_accepts_whole_json_fence(self):
        model = "future-family:unlisted-model"
        response = native_response('```json\n{"decision":"decline","propositions":[]}\n```')
        response["model"] = model
        payload = request_payload(model_id=model)
        result, _, transport = self.invoke(response, request=payload)
        self.assertNotIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(len(transport.calls), 1)
        body = transport.calls[0]["body"]
        self.assertEqual(body["model"], model)
        self.assertEqual(body["input"], "First block\n\nSecond block")
        self.assertIn(payload["result_schema"]["schema_canonical_json"], body["instructions"])
        self.assertNotIn("text", body)

    def test_model_names_are_opaque_and_selected_model_and_budget_are_preserved(self):
        for model in ("gpt-6-sol", "ft:private-family:tenant:opaque", "unknown-family-2099"):
            with self.subTest(model=model):
                response = native_response()
                response["model"] = model
                payload = request_payload(model_id=model)
                payload["generation"] = {"max_output_tokens": 768}
                result, _, transport = self.invoke(response, request=payload)
                self.assertNotIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result["outcome"], "complete")
                self.assertEqual(len(transport.calls), 1)
                self.assertEqual(transport.calls[0]["body"]["model"], model)
                self.assertEqual(transport.calls[0]["body"]["max_output_tokens"], 768)
                self.assertIn(
                    payload["result_schema"]["schema_canonical_json"],
                    transport.calls[0]["body"]["instructions"],
                )

    def invoke(self, response=None, *, request=None, raw=None):
        context = ProviderOperationContext(activity_available=True)
        transport = RecordingTransport(
            json.dumps(response or native_response()).encode() if raw is None else raw
        )
        payload = request_payload() if request is None else request
        with patch.object(openai_provider, "_run_openai_http_transport_process", transport):
            result = openai_provider.handle_model_infer(SimpleNamespace(payload=payload), context)
        return result, context, transport

    def assert_failed(self, result):
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)

    def test_complete_handler_preserves_schema_input_and_no_text_activity(self):
        payload = request_payload()
        result, context, transport = self.invoke(request=payload)
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"decline","propositions":[]}')
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.structured.v1"
        )
        self.assertEqual(len(transport.calls), 1)
        body = transport.calls[0]["body"]
        self.assertEqual(
            set(body), {"model", "input", "store", "max_output_tokens", "instructions"}
        )
        self.assertEqual(body["model"], "gpt-5.6-terra")
        self.assertEqual(body["input"], "First block\n\nSecond block")
        self.assertEqual(body["max_output_tokens"], 64)
        self.assertIs(body["store"], False)
        self.assertEqual(
            body["instructions"].split("\n", 1)[1],
            payload["result_schema"]["schema_canonical_json"],
        )
        self.assertEqual(context.activity, [])
        self.assertEqual(len(context.default_connection_requests), 1)
        self.assertEqual(payload, request_payload())

    def test_full_schema_grammar_is_instructed_and_validated_without_native_subset(self):
        cases = (
            ({"anyOf": [{"type": "string", "const": "ready"}, {"type": "null"}]}, '"ready"'),
            ({"type": "integer", "minimum": -2, "maximum": 2}, "2"),
            ({"type": "boolean", "const": True}, "true"),
            ({"type": "null"}, "null"),
            ({"type": "array", "items": {"type": "integer"}, "maxItems": 2}, "[1,2]"),
            (
                {
                    "type": "object",
                    "properties": {"optional": {"type": "null"}},
                    "required": [],
                    "additionalProperties": False,
                },
                "{}",
            ),
            (
                {
                    "type": "object",
                    "properties": {
                        f"p{i}": {"type": "integer", "enum": list(range(64))} for i in range(16)
                    },
                    "required": [],
                    "additionalProperties": False,
                },
                "{}",
            ),
        )
        for original, text in cases:
            with self.subTest(schema=original):
                payload = request_payload(original)
                wire = responses_payload(parse_request(payload))
                self.assertEqual(json.loads(wire["instructions"].split("\n", 1)[1]), original)
                result, _, transport = self.invoke(native_response(text), request=payload)
                self.assertEqual(result["value_canonical_json"], text)
                self.assertEqual(len(transport.calls), 1)
                self.assertEqual(payload, request_payload(original))

    def test_invalid_schema_and_mixed_contract_reject_before_access(self):
        mixed = request_payload()
        mixed["tool_definitions"] = []
        for payload in (
            request_payload({"type": "object", "$ref": "https://private.example"}),
            request_payload(model_id=""),
            mixed,
        ):
            with self.subTest(payload=payload):
                result, context, transport = self.invoke(request=payload)
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
                self.assertEqual(context.default_connection_requests, [])
                self.assertEqual(transport.calls, [])

    def test_whole_json_framing_preserves_one_value(self):
        value = '{"decision":"decline","propositions":[]}'
        for text in (
            value,
            " \r\n" + value + "\t ",
            "```json\n" + value + "\n```",
            "```\n" + value + "\n```",
            "```JSON\r\n" + value + "\r\n```\r\n",
        ):
            with self.subTest(framing=text[:10]):
                result, _, transport = self.invoke(native_response(text))
                self.assertEqual(len(transport.calls), 1)
                self.assertEqual(result["value_canonical_json"], value)

    def test_prose_multiple_values_and_broken_fences_are_never_repaired(self):
        value = '{"decision":"decline","propositions":[]}'
        for text in (
            "Here is the result:\n" + value,
            value + "\nExplanation",
            value + value,
            "```json\n" + value + "\n```\n```json\n" + value + "\n```",
            "```yaml\n" + value + "\n```",
            "```json\n" + value,
            "```json\n" + value + "```",
            "```json\n" + value + "\n``` commentary",
            "```json\n" + value[:-1] + "\n```",
            '```json\n{"decision":"decline","decision":"retain","propositions":[]}\n```',
        ):
            with self.subTest(framing=text[:20]):
                result, _, transport = self.invoke(native_response(text))
                self.assert_failed(result)
                self.assertEqual(len(transport.calls), 1)

    def test_framing_cannot_expand_value_budget_and_backticks_inside_json_are_data(self):
        payload = request_payload({"type": "string"}, max_bytes=4)
        result, _, _ = self.invoke(native_response('```json\n"é"\n```'), request=payload)
        self.assertEqual(result["value_canonical_json"], '"é"')
        for text in ('```json\n"éé"\n```', " " * 40 + '"é"'):
            self.assert_failed(self.invoke(native_response(text), request=payload)[0])
        payload = request_payload({"type": "string"})
        result, _, _ = self.invoke(
            native_response('```json\n"literal ``` text"\n```'), request=payload
        )
        self.assertEqual(result["value_canonical_json"], '"literal ``` text"')

    def test_incomplete_and_refusal_withhold_private_text_without_retry(self):
        for reason, outcome in (
            ("max_output_tokens", "max_output_tokens"),
            ("content_filter", "provider_stopped"),
        ):
            response = native_response("PRIVATE PARTIAL")
            response.update(status="incomplete", incomplete_details={"reason": reason})
            result, context, transport = self.invoke(response)
            self.assertEqual(result["outcome"], outcome)
            self.assertNotIn("value_canonical_json", result)
            self.assertNotIn("PRIVATE", repr(result))
            self.assertEqual(context.activity, [])
            self.assertEqual(len(transport.calls), 1)
        response = native_response()
        response["output"][0]["content"] = [{"type": "refusal", "refusal": "PRIVATE REFUSAL"}]
        result, context, transport = self.invoke(response)
        self.assertEqual(result["outcome"], "refused")
        self.assertNotIn("value_canonical_json", result)
        self.assertNotIn("PRIVATE", repr(result))
        self.assertEqual(context.activity, [])
        self.assertEqual(len(transport.calls), 1)

    def test_malformed_missing_terminal_and_ambiguous_native_outputs_reject(self):
        examples = []
        for key, value in (
            ("status", None),
            ("status", "queued"),
            ("model", None),
            ("model", ""),
            ("model", " padded "),
            ("error", {"message": "PRIVATE"}),
            ("incomplete_details", {}),
        ):
            response = native_response()
            response[key] = value
            examples.append(response)
        response = native_response()
        response["output"] *= 2
        examples.append(response)
        response = native_response()
        response["output"][0]["content"].append({"type": "refusal", "refusal": "PRIVATE"})
        examples.append(response)
        response = native_response()
        response["output"].append({"type": "function_call"})
        examples.append(response)
        response = native_response()
        del response["output"][0]["status"]
        examples.append(response)
        for response in examples:
            with self.subTest(response=response):
                result, _, transport = self.invoke(response)
                self.assert_failed(result)
                self.assertNotIn("PRIVATE", repr(result))
                self.assertEqual(len(transport.calls), 1)
        raw = json.dumps(native_response()).replace(
            '"completed"', '"completed", "status":"completed"', 1
        )
        self.assert_failed(self.invoke(raw=raw.encode())[0])

    def test_instance_schema_integrity_numeric_unicode_and_size_fail_closed(self):
        texts = (
            '{"decision":"decline","decision":"retain","propositions":[]}',
            '{"decision":"other","propositions":[]}',
            '{"decision":"decline","propositions":[""]}',
            '{"decision":"decline","propositions":[],"extra":true}',
            '{"decision":"decline","propositions":["\\ud800"]}',
        )
        for text in texts:
            with self.subTest(text=text):
                self.assert_failed(self.invoke(native_response(text))[0])
        self.assert_failed(self.invoke(request=request_payload(max_bytes=8))[0])
        for text in ("-0", "1.0", "1e0", "9223372036854775808", "NaN"):
            with self.subTest(text=text):
                self.assert_failed(
                    self.invoke(
                        native_response(text),
                        request=request_payload({"type": "integer"}),
                    )[0]
                )

    def test_scalar_schema_rejects_wrapped_missing_and_deep_values(self):
        payload = request_payload({"type": "null"})
        for text in (
            '{"result":null,"extra":null}',
            '{"result":null,"result":null}',
            "{}",
            '{"result":' + "[" * 10 + "null" + "]" * 10 + "}",
        ):
            with self.subTest(text=text):
                self.assert_failed(self.invoke(native_response(text), request=payload)[0])

    def test_reasoning_is_not_disclosed_and_service_aliases_do_not_rewrite_selection(self):
        response = native_response()
        response["output"].insert(0, {"type": "reasoning", "summary": [{"text": "PRIVATE"}]})
        result, context, _ = self.invoke(response)
        self.assertEqual(result["outcome"], "complete")
        self.assertNotIn("PRIVATE", repr(result))
        self.assertEqual(context.activity, [])
        selected = "future-model-alias"
        response["model"] = "service-resolved-snapshot-2099-01-01"
        result, _, transport = self.invoke(response, request=request_payload(model_id=selected))
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(transport.calls[0]["body"]["model"], selected)

    def test_original_maximum_depth_survives_without_a_provider_wrapper(self):
        result_schema = {"type": "string"}
        value = "end"
        for _ in range(7):
            result_schema = {"type": "array", "items": result_schema, "maxItems": 1}
            value = [value]
        payload = request_payload(result_schema)
        result, _, _ = self.invoke(native_response(json.dumps(value)), request=payload)
        self.assertEqual(json.loads(result["value_canonical_json"]), value)

    def test_structured_transport_failures_preserve_exact_outcome_and_never_retry(self):
        for code in ("timeout", "authentication_failed", "transport_failed"):
            with (
                self.subTest(code=code),
                patch.object(
                    openai_provider,
                    "_run_openai_http_transport_process",
                    side_effect=openai_provider.OpenAIHttpTransportError(code),
                ) as transport,
            ):
                result = openai_provider.handle_model_infer(
                    SimpleNamespace(payload=request_payload()), ProviderOperationContext()
                )
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result.code.value, code)
                self.assertEqual(transport.call_count, 1)

    def test_real_child_transport_returns_only_validated_structured_result(self):
        context = ProviderOperationContext(activity_available=True)
        with (
            ResponseServer(body=json.dumps(native_response()).encode()) as server,
            capture_transport_processes() as processes,
        ):
            url = server.url()
            real_transport = openai_provider._run_openai_http_transport_process

            def loopback_transport(request, *, timeout):
                self.assertEqual(request.full_url, "https://api.openai.com/v1/responses")
                sent = json.loads(request.data.decode())
                self.assertNotIn("text", sent)
                self.assertEqual(json.loads(sent["instructions"].split("\n", 1)[1]), schema())
                rewritten = urllib.request.Request(
                    url,
                    data=request.data,
                    headers=dict(request.header_items()),
                    method=request.method,
                )
                return real_transport(rewritten, timeout=timeout)

            with (
                loopback_child_program(url),
                patch.object(
                    openai_provider, "_run_openai_http_transport_process", loopback_transport
                ),
            ):
                result = openai_provider.handle_model_infer(
                    SimpleNamespace(payload=request_payload()), context
                )
            self.assertEqual(result["outcome"], "complete")
            self.assertEqual(server.requests, ["/v1/responses"])
        self.assertEqual(len(processes), 1)
        self.assertTrue(all(process.poll() is not None for process in processes))
        self.assertEqual(context.activity, [])

    def test_complete_truncated_json_never_falls_back_or_becomes_decline(self):
        response = native_response('{"decision":')
        result, _, transport = self.invoke(response)
        self.assert_failed(result)
        self.assertEqual(len(transport.calls), 1)


if __name__ == "__main__":
    unittest.main()
