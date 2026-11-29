"""Schema-instructed results stay strictly validated even when xAI says completed."""

import json
import unittest

from fixtures import MODEL, UNLISTED, dumps, message, response

from xai_provider.api import XaiProviderError
from xai_provider.protocol import RESULT_INSTRUCTION, native_request, translate_response


def schema():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {"decision": {"type": "string", "enum": ["keep", "discard"]}},
        "required": ["decision"],
    }


def request(document=None, maximum=256, model=MODEL):
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": "Classify the note."}],
        "model": {"requested_model_id": model},
        "generation": {"max_output_tokens": 100},
        "result_schema": {
            "schema_language": "model.result_schema.v1",
            "schema_canonical_json": json.dumps(
                schema() if document is None else document, sort_keys=True, separators=(",", ":")
            ),
            "max_result_bytes": maximum,
        },
    }


class StructuredTests(unittest.TestCase):
    def test_exact_schema_travels_as_instruction_for_any_model(self):
        payload = request(model=UNLISTED)
        kind, parsed, native = native_request(payload)
        self.assertEqual(kind, "structured")
        self.assertEqual(
            native["instructions"],
            RESULT_INSTRUCTION + payload["result_schema"]["schema_canonical_json"],
        )
        self.assertEqual(
            native["input"],
            [{"role": "user", "content": [{"type": "input_text", "text": "Classify the note."}]}],
        )
        self.assertEqual(native["max_output_tokens"], 100)
        self.assertIs(native["store"], False)
        self.assertNotIn("text", native)
        result = translate_response(kind, parsed, response(message(' { "decision" : "keep" } ')))
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.structured.v1"
        )

    def test_bounded_whole_output_fence_is_the_only_framing_removed(self):
        kind, parsed, _ = native_request(request())
        for text in ('```json\n{"decision":"discard"}\n```', '```\n{"decision":"discard"}\n```'):
            with self.subTest(text=text):
                result = translate_response(kind, parsed, response(message(text)))
                self.assertEqual(result["value_canonical_json"], '{"decision":"discard"}')

    def test_incomplete_filtered_and_refused_results_never_publish_a_value(self):
        kind, parsed, _ = native_request(request())
        limited = translate_response(
            kind,
            parsed,
            response(
                message('{"decision":"keep"}', "incomplete"),
                status="incomplete",
                reason="max_output_tokens",
            ),
        )
        self.assertEqual(limited["outcome"], "max_output_tokens")
        filtered = translate_response(
            kind, parsed, response(status="incomplete", reason="content_filter")
        )
        self.assertEqual(filtered["outcome"], "provider_stopped")
        refusal = message("")
        refusal["content"] = [{"type": "refusal", "refusal": "private"}]
        refused = translate_response(kind, parsed, response(refusal))
        self.assertEqual(refused["outcome"], "refused")
        for result in (limited, filtered, refused):
            self.assertNotIn("value_canonical_json", result)
            self.assertNotIn("private", dumps(result))

    def test_invalid_json_schema_violation_prose_and_oversize_never_succeed(self):
        kind, parsed, _ = native_request(request())
        for text in (
            '{"decision":"unsupported"}',
            '{"decision":"keep","extra":true}',
            '{"decision":"keep","decision":"discard"}',
            '{"decision":NaN}',
            'prefix {"decision":"keep"}',
            '```python\n{"decision":"keep"}\n```',
            '{"decision":"' + "x" * 300 + '"}',
        ):
            with self.subTest(text=text[:40]), self.assertRaises(XaiProviderError):
                translate_response(kind, parsed, response(message(text)))

    def test_noncanonical_schema_and_unsupported_fields_are_rejected(self):
        payload = request()
        payload["result_schema"]["schema_canonical_json"] = json.dumps(schema())
        for invalid in (payload, request() | {"instructions": "bypass"}):
            with self.assertRaises(XaiProviderError):
                native_request(invalid)


if __name__ == "__main__":
    unittest.main()
