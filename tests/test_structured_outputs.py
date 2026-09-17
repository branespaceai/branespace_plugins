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

    def test_complete_handler_uses_native_constraints_preserves_input_and_no_text_activity(self):
        payload = request_payload()
        result, context, transport = self.invoke(request=payload)
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"decline","propositions":[]}')
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.structured.v1"
        )
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(
            transport.calls[0]["body"],
            {
                "model": "gpt-5.6-terra",
                "input": "First block\n\nSecond block",
                "store": False,
                "max_output_tokens": 64,
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": "result",
                        "strict": True,
                        "schema": schema(),
                    }
                },
            },
        )
        self.assertEqual(context.activity, [])
        self.assertEqual(len(context.default_connection_requests), 1)
        self.assertEqual(payload, request_payload())

    def test_schema_union_wrapper_and_const_mapping_preserve_exact_consumer_value(self):
        original = {"anyOf": [{"type": "string", "const": "ready"}, {"type": "null"}]}
        payload = request_payload(original)
        wire = responses_payload(parse_request(payload))
        self.assertEqual(
            wire["text"]["format"]["schema"],
            {
                "type": "object",
                "properties": {
                    "result": {"anyOf": [{"type": "string", "enum": ["ready"]}, {"type": "null"}]}
                },
                "required": ["result"],
                "additionalProperties": False,
            },
        )
        for text, expected in [(' {"result":"ready"} ', '"ready"'), ('{"result":null}', "null")]:
            with self.subTest(text=text):
                result, _, _ = self.invoke(native_response(text), request=payload)
                self.assertEqual(result["value_canonical_json"], expected)
        self.assertEqual(payload, request_payload(original))

    def test_unsupported_model_optional_schema_and_mixed_contract_reject_before_access(self):
        optional = schema()
        optional["required"] = ["decision"]
        mixed = request_payload()
        mixed["tool_definitions"] = []
        excessive = {
            "type": "object",
            "properties": {
                f"p{i}": {"type": "integer", "enum": list(range(64))} for i in range(16)
            },
            "required": [f"p{i}" for i in range(16)],
            "additionalProperties": False,
        }
        for payload in (
            request_payload(model_id="gpt-5.6-terra-future"),
            request_payload(model_id="ft:gpt-5.6-terra"),
            request_payload(optional),
            request_payload(excessive),
            mixed,
        ):
            with self.subTest(payload=payload):
                result, context, transport = self.invoke(request=payload)
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
                self.assertEqual(context.default_connection_requests, [])
                self.assertEqual(transport.calls, [])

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

    def test_malformed_missing_terminal_wrong_model_and_ambiguous_native_outputs_reject(self):
        examples = []
        for key, value in (
            ("status", None),
            ("status", "queued"),
            ("model", "gpt-5.6-sol"),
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
            '```json\n{"decision":"decline","propositions":[]}\n```',
        )
        for text in texts:
            with self.subTest(text=text):
                self.assert_failed(self.invoke(native_response(text))[0])
        self.assert_failed(self.invoke(request=request_payload(max_bytes=8))[0])
        for text in ("-0", "1.0", "1e0", "9223372036854775808", "NaN"):
            with self.subTest(text=text):
                self.assert_failed(
                    self.invoke(
                        native_response('{"result":' + text + "}"),
                        request=request_payload({"type": "integer"}),
                    )[0]
                )

    def test_wire_wrapper_rejects_extra_duplicate_missing_and_deep_fields(self):
        payload = request_payload({"type": "null"})
        for text in (
            '{"result":null,"extra":null}',
            '{"result":null,"result":null}',
            "{}",
            '{"result":' + "[" * 10 + "null" + "]" * 10 + "}",
        ):
            with self.subTest(text=text):
                self.assert_failed(self.invoke(native_response(text), request=payload)[0])

    def test_reasoning_items_are_not_disclosed_and_exact_aliases_are_finite(self):
        response = native_response()
        response["output"].insert(0, {"type": "reasoning", "summary": [{"text": "PRIVATE"}]})
        result, context, _ = self.invoke(response)
        self.assertEqual(result["outcome"], "complete")
        self.assertNotIn("PRIVATE", repr(result))
        self.assertEqual(context.activity, [])
        for selected, returned in (("gpt-5.5", "gpt-5.5-2026-04-23"), ("gpt-5.6", "gpt-5.6-sol")):
            response["model"] = returned
            result, _, _ = self.invoke(response, request=request_payload(model_id=selected))
            self.assertEqual(result["outcome"], "complete")
        response["model"] = "gpt-5.5-2099-01-01"
        self.assert_failed(self.invoke(response, request=request_payload(model_id="gpt-5.5"))[0])

    def test_original_maximum_depth_survives_only_the_private_wire_wrapper(self):
        result_schema = {"type": "string"}
        value = "end"
        for _ in range(7):
            result_schema = {"type": "array", "items": result_schema, "maxItems": 1}
            value = [value]
        payload = request_payload(result_schema)
        result, _, _ = self.invoke(native_response(json.dumps({"result": value})), request=payload)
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
                self.assertTrue(sent["text"]["format"]["strict"])
                self.assertEqual(sent["text"]["format"]["schema"], schema())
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
