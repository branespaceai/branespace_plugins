"""Structured results stay schema-validated even when NVIDIA says stop."""

import json
import unittest

from fixtures import MODEL, TEXT_MODEL, TOOL_MODEL, response

from nvidia_nim_provider.api import NvidiaNimProviderError
from nvidia_nim_provider.codec import native_request, translate_response
from nvidia_nim_provider.structured import INSTRUCTION


def schema():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {"decision": {"type": "string", "enum": ["keep", "discard"]}},
        "required": ["decision"],
    }


def request(result_schema=None, maximum=256, model=TOOL_MODEL):
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": "Classify the note."}, {"type": "text", "text": "x"}],
        "model": {"requested_model_id": model},
        "generation": {"max_output_tokens": 100},
        "result_schema": {
            "schema_language": "model.result_schema.v1",
            "schema_canonical_json": json.dumps(
                schema() if result_schema is None else result_schema,
                sort_keys=True,
                separators=(",", ":"),
            ),
            "max_result_bytes": maximum,
        },
    }


def decode(text, reason="stop", payload=None, **message):
    kind, parsed, _ = native_request(request() if payload is None else payload)
    return translate_response(kind, parsed, response(text, reason, model=TOOL_MODEL, **message))


class StructuredTests(unittest.TestCase):
    def test_object_schema_is_an_instruction_with_json_object_mode_and_exact_order(self):
        payload = request()
        kind, parsed, native = native_request(payload)
        self.assertEqual(kind, "structured")
        canonical = payload["result_schema"]["schema_canonical_json"]
        self.assertEqual(
            native["messages"],
            [
                {"role": "system", "content": INSTRUCTION + canonical},
                {"role": "user", "content": "Classify the note.\n\nx"},
            ],
        )
        self.assertEqual(native["response_format"], {"type": "json_object"})
        self.assertEqual(native["max_tokens"], 100)
        self.assertNotIn("max_completion_tokens", native)
        self.assertIs(native["stream"], False)
        result = translate_response(
            kind, parsed, response(' { "decision" : "keep" } ', model=TOOL_MODEL)
        )
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.structured.v1"
        )

    def test_json_mode_is_sent_only_to_the_documented_models(self):
        for model in (TOOL_MODEL, TEXT_MODEL):
            _, _, native = native_request(request(model=model))
            self.assertEqual(native["response_format"], {"type": "json_object"})
        # Documented json_schema mode is never sent: its keyword support is unknown.
        for model in (MODEL, TOOL_MODEL, TEXT_MODEL):
            _, _, native = native_request(request(model=model))
            self.assertNotIn("json_schema", json.dumps(native.get("response_format", {})))
        kind, parsed, native = native_request(request(model=MODEL))
        self.assertNotIn("response_format", native)
        self.assertEqual(native["messages"][0]["role"], "system")
        result = translate_response(kind, parsed, response('{"decision":"keep"}', model=MODEL))
        self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')

    def test_non_object_roots_use_the_instruction_without_json_object_mode(self):
        examples = (
            ({"type": "integer", "minimum": -3, "maximum": 3}, "2"),
            ({"type": "array", "items": {"type": "boolean"}, "maxItems": 3}, "[true]"),
            ({"type": "null"}, "null"),
            ({"anyOf": [{"type": "null"}, {"type": "string", "maxLength": 5}]}, '"hello"'),
        )
        for document, text in examples:
            with self.subTest(document=document):
                payload = request(document)
                kind, parsed, native = native_request(payload)
                self.assertNotIn("response_format", native)
                result = translate_response(kind, parsed, response(text, model=TOOL_MODEL))
                self.assertEqual(result["value_canonical_json"], text)

    def test_one_whole_json_fence_is_removed_but_prose_is_never_searched(self):
        self.assertEqual(
            decode('```json\n{"decision":"keep"}\n```')["value_canonical_json"],
            '{"decision":"keep"}',
        )
        for text in (
            'prefix {"decision":"keep"}',
            '```python\n{"decision":"keep"}\n```',
            '```json\n{"decision":"keep"}',
            '<think>private</think>{"decision":"keep"}',
        ):
            with self.subTest(text=text), self.assertRaises(NvidiaNimProviderError):
                decode(text)

    def test_parseable_truncation_stops_and_refusals_never_publish_a_value(self):
        for reason, outcome, extra in (
            ("length", "max_output_tokens", {}),
            ("content_filter", "provider_stopped", {}),
            ("stop", "refused", {"refusal": "private reason"}),
        ):
            with self.subTest(outcome=outcome):
                result = decode('{"decision":"keep"}', reason, **extra)
                self.assertEqual(result["outcome"], outcome)
                self.assertNotIn("value_canonical_json", result)
                self.assertNotIn("private", repr(result))

    def test_invalid_json_schema_violation_oversize_and_foreign_replies_fail(self):
        for text in (
            '{"decision":"unsupported"}',
            '{"decision":"keep","extra":true}',
            '{"decision":"keep","decision":"discard"}',
            '{"decision":NaN}',
            '{"decision":' + '"' + "x" * 300 + '"}',
        ):
            with self.subTest(text=text), self.assertRaises(NvidiaNimProviderError):
                decode(text)
        for extra in (
            {"tool_calls": [{"id": "call", "type": "function"}]},
            {"executed_tools": [{"type": "search"}]},
        ):
            with self.subTest(extra=extra), self.assertRaises(NvidiaNimProviderError):
                decode('{"decision":"keep"}', **extra)
        kind, parsed, _ = native_request(request())
        with self.assertRaises(NvidiaNimProviderError):
            translate_response(kind, parsed, response('{"decision":"keep"}', model="other"))

    def test_noncanonical_schema_and_unsupported_extensions_are_rejected(self):
        payload = request()
        payload["result_schema"]["schema_canonical_json"] = json.dumps(schema())
        with self.assertRaises(NvidiaNimProviderError):
            native_request(payload)
        with self.assertRaises(NvidiaNimProviderError):
            native_request(request() | {"instructions": "bypass"})


if __name__ == "__main__":
    unittest.main()
