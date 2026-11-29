"""Structured results are schema-instructed and independently validated."""

import json
import unittest

from fixtures import MODEL, completion

from openrouter_provider.api import OpenRouterProviderError, require_settings
from openrouter_provider.protocol import native_request, translate_response
from openrouter_provider.structured import INSTRUCTION

ALIASES = frozenset({MODEL})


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
        "input": [
            {"type": "text", "text": "Classify the note."},
            {"type": "text", "text": "Note text."},
        ],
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


def run(text, reason="stop", payload=None, **message):
    parsed, _ = native_request(payload or request(), require_settings({}))
    return translate_response(
        completion(text, reason, **message), parsed, response_model_ids=ALIASES
    )


class StructuredTests(unittest.TestCase):
    def test_schema_is_an_instruction_and_consumer_text_keeps_its_order(self):
        _, native = native_request(request(), require_settings({}))
        system, user = native["messages"]
        self.assertEqual(system, {"role": "system", "content": INSTRUCTION + canonical(schema())})
        self.assertEqual(
            user,
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Classify the note."},
                    {"type": "text", "text": "Note text."},
                ],
            },
        )
        for name in ("response_format", "structured_outputs", "tools"):
            self.assertNotIn(name, native)
        self.assertEqual(native["max_completion_tokens"], 100)
        self.assertEqual(native["provider"], {"data_collection": "deny", "zdr": True})

    def test_complete_value_is_canonical_and_one_whole_fence_is_allowed(self):
        for text in (
            ' { "decision" : "keep" } ',
            '```json\n{"decision":"keep"}\n```',
            '```\n{"decision":"keep"}\n```',
            '\n```JSON\r\n{"decision":"keep"}\n```\n',
        ):
            with self.subTest(text=text):
                result = run(text)
                self.assertEqual(result["outcome"], "complete")
                self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')
                self.assertEqual(
                    result["provider_trace"]["request_schema"], "model.infer.request.structured.v1"
                )

    def test_root_shapes_other_than_objects_are_validated_exactly(self):
        for document, text in (
            ({"type": "integer", "minimum": -3, "maximum": 3}, "2"),
            ({"type": "array", "items": {"type": "boolean"}, "maxItems": 3}, "[true]"),
            ({"type": "null"}, "null"),
            ({"anyOf": [{"type": "null"}, {"type": "string", "maxLength": 5}]}, '"hello"'),
        ):
            with self.subTest(document=document):
                result = run(text, payload=request(document))
                self.assertEqual(result["value_canonical_json"], text)

    def test_incomplete_filtered_and_refused_outputs_publish_no_value(self):
        for reason, message, outcome in (
            ("length", {}, "max_output_tokens"),
            ("content_filter", {}, "provider_stopped"),
            ("stop", {"refusal": "private reason"}, "refused"),
        ):
            with self.subTest(outcome=outcome):
                result = run('{"decision":"keep"}', reason, **message)
                self.assertEqual(result["outcome"], outcome)
                self.assertNotIn("value_canonical_json", result)
                self.assertNotIn("private", repr(result))

    def test_invalid_partial_repaired_or_oversized_json_never_succeeds(self):
        for text in (
            '{"decision":"unsupported"}',
            '{"decision":"keep","extra":true}',
            '{"decision":"keep","decision":"discard"}',
            '{"decision":NaN}',
            'prefix {"decision":"keep"}',
            '{"decision":"keep"} suffix',
            '```json\n{"decision":"keep"}\n``` trailing',
            '```python\n{"decision":"keep"}\n```',
            '```json\n{"decision":"keep"}\n```\n```json\n{"decision":"discard"}\n```',
            '{"decision":' + '"' + "x" * 300 + '"}',
            "",
        ):
            with self.subTest(text=text[:40]), self.assertRaises(OpenRouterProviderError):
                run(text)

    def test_noncanonical_schema_attachments_and_extra_fields_are_rejected(self):
        payload = request()
        payload["result_schema"]["schema_canonical_json"] = json.dumps(schema())
        cases = [payload, request() | {"instructions": "bypass"}]
        attached = request()
        attached["input"].append({"type": "artifact", "media_type": "image/png"})
        cases.append(attached)
        for case in cases:
            with self.subTest(case=list(case)), self.assertRaises(OpenRouterProviderError):
                native_request(case, require_settings({}))


if __name__ == "__main__":
    unittest.main()
