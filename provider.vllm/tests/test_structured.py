"""Structured outputs remain schema-validated even when the server says stop."""

import json
import unittest

from vllm_provider.api import VllmProviderError
from vllm_provider.protocol import native_request, translate_response

MODEL = "organization/arbitrary-model"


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
        "input": [{"type": "text", "text": "Classify the note."}],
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


def response(text=' { "decision" : "keep" } ', reason="stop"):
    return {
        "model": MODEL,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": reason,
            }
        ],
    }


class StructuredTests(unittest.TestCase):
    def test_native_schema_is_exact_and_result_independently_validated(self):
        parsed, native = native_request(request())
        self.assertEqual(
            native["response_format"],
            {
                "type": "json_schema",
                "json_schema": {"name": "branespace_result", "schema": schema()},
            },
        )
        self.assertNotIn("guided_json", native)
        self.assertEqual(native["max_completion_tokens"], 100)
        result = translate_response(response(), parsed)
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.structured.v1"
        )

    def test_root_shapes_keep_exact_schema_without_openai_strict_rewriting(self):
        examples = (
            ({"type": "integer", "minimum": -3, "maximum": 3}, "2"),
            ({"type": "array", "items": {"type": "boolean"}, "maxItems": 3}, "[true]"),
            ({"type": "null"}, "null"),
            ({"anyOf": [{"type": "null"}, {"type": "string", "maxLength": 5}]}, '"hello"'),
        )
        for document, text in examples:
            with self.subTest(document=document):
                parsed, native = native_request(request(document))
                self.assertEqual(native["response_format"]["json_schema"]["schema"], document)
                result = translate_response(response(text), parsed)
                self.assertEqual(result["value_canonical_json"], text)

    def test_parseable_truncation_and_provider_stops_never_publish_a_value(self):
        parsed, _ = native_request(request())
        for reason, outcome in (
            ("length", "max_output_tokens"),
            ("content_filter", "provider_stopped"),
        ):
            with self.subTest(reason=reason):
                result = translate_response(response('{"decision":"keep"}', reason), parsed)
                self.assertEqual(result["outcome"], outcome)
                self.assertNotIn("value_canonical_json", result)

    def test_invalid_json_schema_violation_and_oversize_never_publish_success(self):
        parsed, _ = native_request(request())
        for text in (
            '{"decision":"unsupported"}',
            '{"decision":"keep","extra":true}',
            '{"decision":"keep","decision":"discard"}',
            '{"decision":NaN}',
            'prefix {"decision":"keep"}',
            '```json\n{"decision":"keep"}\n```',
            '{"decision":' + '"' + "x" * 300 + '"}',
        ):
            with self.subTest(text=text), self.assertRaises(VllmProviderError):
                translate_response(response(text), parsed)

    def test_noncanonical_schema_and_unsupported_extensions_are_rejected(self):
        payload = request()
        payload["result_schema"]["schema_canonical_json"] = json.dumps(schema())
        with self.assertRaises(VllmProviderError):
            native_request(payload)
        with self.assertRaises(VllmProviderError):
            native_request(request() | {"instructions": "bypass"})
