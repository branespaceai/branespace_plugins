"""Structured results are schema-validated even when the service says stop."""

import json
import unittest

from fixtures import CANONICAL, MODEL, response

from mistral_provider import codec
from mistral_provider.api import MistralProviderError
from mistral_provider.structured import INSTRUCTION

ALIASES = frozenset((MODEL, CANONICAL))


def schema():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {"decision": {"type": "string", "enum": ["keep", "discard"]}},
        "required": ["decision"],
    }


def canonical(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"))


def request(result_schema=None, maximum=256):
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": "Classify the note."}],
        "model": {"requested_model_id": MODEL},
        "generation": {"max_output_tokens": 100},
        "result_schema": {
            "schema_language": "model.result_schema.v1",
            "schema_canonical_json": canonical(
                schema() if result_schema is None else result_schema
            ),
            "max_result_bytes": maximum,
        },
    }


def translate(text, reason="stop", payload=None):
    kind, parsed, _ = codec.native_request(payload or request())
    return codec.translate_response(kind, response(text, reason), parsed, ALIASES)


class StructuredTests(unittest.TestCase):
    def test_schema_is_a_system_instruction_and_json_mode_only_for_object_roots(self):
        kind, _, native = codec.native_request(request())
        self.assertEqual(kind, "structured")
        self.assertEqual(
            native["messages"],
            [
                {"role": "system", "content": INSTRUCTION + canonical(schema())},
                {"role": "user", "content": [{"type": "text", "text": "Classify the note."}]},
            ],
        )
        self.assertEqual(native["response_format"], {"type": "json_object"})
        self.assertEqual(native["max_tokens"], 100)
        self.assertIs(native["stream"], False)
        for document in (
            {"type": "integer", "minimum": -3, "maximum": 3},
            {"type": "array", "items": {"type": "boolean"}, "maxItems": 3},
            {"type": "null"},
            {"anyOf": [{"type": "null"}, {"type": "string", "maxLength": 5}]},
        ):
            with self.subTest(document=document):
                _, _, native = codec.native_request(request(document))
                self.assertNotIn("response_format", native)
                self.assertEqual(
                    native["messages"][0]["content"], INSTRUCTION + canonical(document)
                )

    def test_complete_result_is_canonicalized_and_independently_validated(self):
        result = translate(' { "decision" : "keep" } ')
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.structured.v1"
        )
        for document, text in (
            ({"type": "integer", "minimum": -3, "maximum": 3}, "2"),
            ({"type": "array", "items": {"type": "boolean"}, "maxItems": 3}, "[true]"),
            ({"type": "null"}, "null"),
        ):
            with self.subTest(document=document):
                self.assertEqual(
                    translate(text, payload=request(document))["value_canonical_json"], text
                )

    def test_one_whole_output_json_fence_may_be_removed(self):
        for text in (
            '```json\n{"decision":"keep"}\n```',
            '```JSON\r\n{"decision":"keep"}\r\n```',
            '```\n{"decision":"keep"}\n```\n',
        ):
            with self.subTest(text=text):
                self.assertEqual(translate(text)["value_canonical_json"], '{"decision":"keep"}')

    def test_truncation_never_publishes_a_value(self):
        for reason in ("length", "model_length"):
            with self.subTest(reason=reason):
                result = translate('{"decision":"keep"}', reason)
                self.assertEqual(result["outcome"], "max_output_tokens")
                self.assertNotIn("value_canonical_json", result)

    def test_invalid_prose_repair_schema_violation_and_oversize_never_succeed(self):
        for text, reason in (
            ('{"decision":"unsupported"}', "stop"),
            ('{"decision":"keep","extra":true}', "stop"),
            ('{"decision":"keep","decision":"discard"}', "stop"),
            ('{"decision":NaN}', "stop"),
            ('prefix {"decision":"keep"}', "stop"),
            ('```python\n{"decision":"keep"}\n```', "stop"),
            ('```json\n{"decision":"keep"}\n```\n```json\n{"decision":"keep"}\n```', "stop"),
            ('{"decision":"' + "x" * 300 + '"}', "stop"),
            ("", "stop"),
            ('{"decision":"keep"}', "error"),
            ('{"decision":"keep"}', "tool_calls"),
        ):
            with self.subTest(text=text, reason=reason), self.assertRaises(MistralProviderError):
                translate(text, reason)

    def test_noncanonical_schema_and_unknown_fields_are_rejected(self):
        payload = request()
        payload["result_schema"]["schema_canonical_json"] = json.dumps(schema())
        for value in (payload, request() | {"instructions": "bypass"}):
            with self.assertRaises(MistralProviderError):
                codec.native_request(value)


if __name__ == "__main__":
    unittest.main()
