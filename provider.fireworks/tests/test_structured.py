"""Structured results stay schema-validated even when Fireworks says stop."""

import json
import unittest

from fixtures import MODEL, response

from fireworks_provider.api import FireworksProviderError
from fireworks_provider.codec import native_request, translate_response
from fireworks_provider.structured import INSTRUCTION


def schema():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {"decision": {"type": "string", "enum": ["keep", "discard"]}},
        "required": ["decision"],
    }


def request(result_schema=None, maximum=256):
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": "Classify the note."}, {"type": "text", "text": "x"}],
        "model": {"requested_model_id": MODEL},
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
    return translate_response(kind, parsed, response(text, reason, **message))


class StructuredTests(unittest.TestCase):
    def test_schema_is_an_instruction_and_a_json_schema_format_in_exact_order(self):
        payload = request()
        kind, parsed, native = native_request(payload)
        self.assertEqual(kind, "structured")
        canonical = payload["result_schema"]["schema_canonical_json"]
        self.assertEqual(
            native["messages"],
            [
                {"role": "system", "content": INSTRUCTION + canonical},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Classify the note."},
                        {"type": "text", "text": "x"},
                    ],
                },
            ],
        )
        self.assertEqual(
            native["response_format"],
            {
                "type": "json_schema",
                "json_schema": {"name": "branespace_result", "schema": json.loads(canonical)},
            },
        )
        self.assertEqual(set(native["response_format"]["json_schema"]), {"name", "schema"})
        self.assertEqual(native["max_tokens"], 100)
        self.assertNotIn("max_completion_tokens", native)
        self.assertIs(native["stream"], False)
        result = translate_response(kind, parsed, response(' { "decision" : "keep" } '))
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.structured.v1"
        )

    def test_every_root_type_is_enforced_with_the_same_json_schema_format(self):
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
                self.assertEqual(
                    native["response_format"],
                    {
                        "type": "json_schema",
                        "json_schema": {"name": "branespace_result", "schema": document},
                    },
                )
                result = translate_response(kind, parsed, response(text))
                self.assertEqual(result["value_canonical_json"], text)

    def test_reasoning_content_is_withheld_and_never_parsed(self):
        result = decode('{"decision":"keep"}', reasoning_content="private reasoning trace")
        self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')
        self.assertNotIn("private reasoning trace", repr(result))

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
            with self.subTest(text=text), self.assertRaises(FireworksProviderError):
                decode(text)

    def test_parseable_truncation_and_refusals_never_publish_a_value(self):
        self.assertEqual(decode('{"decision":"keep"}')["outcome"], "complete")
        for reason, outcome, extra in (
            ("length", "max_output_tokens", {}),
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
            with self.subTest(text=text), self.assertRaises(FireworksProviderError):
                decode(text)
        for extra in (
            {"tool_calls": [{"id": "call", "type": "function"}]},
            {"executed_tools": [{"type": "search"}]},
        ):
            with self.subTest(extra=extra), self.assertRaises(FireworksProviderError):
                decode('{"decision":"keep"}', **extra)
        kind, parsed, _ = native_request(request())
        for raw in (
            response('{"decision":"keep"}', model="accounts/fireworks/models/other"),
            response('{"decision":"keep"}', model="other"),
            response('{"decision":"keep"}', "content_filter"),
            response('{"decision":"keep"}', "eos"),
            response('{"decision":"keep"}', None),
        ):
            with self.subTest(raw=raw), self.assertRaises(FireworksProviderError):
                translate_response(kind, parsed, raw)

    def test_noncanonical_schema_and_unsupported_extensions_are_rejected(self):
        payload = request()
        payload["result_schema"]["schema_canonical_json"] = json.dumps(schema())
        with self.assertRaises(FireworksProviderError):
            native_request(payload)
        with self.assertRaises(FireworksProviderError):
            native_request(request() | {"instructions": "bypass"})


if __name__ == "__main__":
    unittest.main()
