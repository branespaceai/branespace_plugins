"""Structured results stay schema-validated even when the router says stop."""

import json
import unittest

from fixtures import MODEL, TOOL_MODEL, entry, response, row

from huggingface_provider.api import HuggingFaceProviderError
from huggingface_provider.codec import native_request, routed_request, translate_response
from huggingface_provider.structured import INSTRUCTION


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
    def test_object_schema_is_an_instruction_and_a_json_schema_format_in_exact_order(self):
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
        # Non-strict: strict mode is not supported by every provider.
        self.assertNotIn("strict", native["response_format"]["json_schema"])
        self.assertEqual(native["max_tokens"], 100)
        self.assertNotIn("max_completion_tokens", native)
        self.assertIs(native["stream"], False)
        result = translate_response(kind, parsed, response(' { "decision" : "keep" } '))
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.structured.v1"
        )

    def test_the_route_removes_the_format_unless_every_provider_reports_it(self):
        _, _, native = native_request(request())
        listed = row(MODEL, entry("a"), entry("b", supports_structured_output=None))
        for entries, kept in (
            ([entry("a")], True),
            (listed["providers"], False),
            ([entry("c", supports_structured_output=False)], False),
        ):
            with self.subTest(kept=kept):
                routed = routed_request("structured", native, listed, entries)
                self.assertIs("response_format" in routed, kept)
                self.assertEqual(routed["messages"], native["messages"])
        self.assertIn("response_format", native)

    def test_non_object_roots_use_the_instruction_without_a_response_format(self):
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
                result = translate_response(kind, parsed, response(text))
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
            with self.subTest(text=text), self.assertRaises(HuggingFaceProviderError):
                decode(text)

    def test_parseable_truncation_filtering_and_refusals_never_publish_a_value(self):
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
            with self.subTest(text=text), self.assertRaises(HuggingFaceProviderError):
                decode(text)
        for extra in (
            {"tool_calls": [{"id": "call", "type": "function"}]},
            {"executed_tools": [{"type": "search"}]},
            {"annotations": [{"type": "url_citation"}]},
        ):
            with self.subTest(extra=extra), self.assertRaises(HuggingFaceProviderError):
                decode('{"decision":"keep"}', **extra)
        kind, parsed, _ = native_request(request())
        for raw in (
            response('{"decision":"keep"}', model=7),
            response('{"decision":"keep"}', "eos"),
            response('{"decision":"keep"}', None),
        ):
            with self.subTest(raw=raw), self.assertRaises(HuggingFaceProviderError):
                translate_response(kind, parsed, raw)
        # A routed reply may name its model differently; the name is not compared.
        routed = response('{"decision":"keep"}', model="provider-name/" + TOOL_MODEL.lower())
        self.assertEqual(translate_response(kind, parsed, routed)["outcome"], "complete")

    def test_noncanonical_schema_and_unsupported_extensions_are_rejected(self):
        payload = request()
        payload["result_schema"]["schema_canonical_json"] = json.dumps(schema())
        with self.assertRaises(HuggingFaceProviderError):
            native_request(payload)
        with self.assertRaises(HuggingFaceProviderError):
            native_request(request() | {"instructions": "bypass"})
        unsuffixed = request()
        unsuffixed["model"] = {"requested_model_id": MODEL + ":Provider"}
        with self.assertRaises(HuggingFaceProviderError):
            native_request(unsuffixed)


if __name__ == "__main__":
    unittest.main()
