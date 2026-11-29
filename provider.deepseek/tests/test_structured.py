"""Structured results remain schema-validated even when DeepSeek reports stop."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fixtures import PRIVATE, REASONING, VISION_MODEL, chat_response, context, dumps, encoded

from deepseek_provider import runtime, structured
from deepseek_provider.api import DeepSeekProviderError


def schema():
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {"decision": {"type": "string", "enum": ["keep", "discard"]}},
        "required": ["decision"],
    }


def request(document=None, maximum=256, **changes):
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": "Classify."}, {"type": "text", "text": "The note."}],
        "model": {"requested_model_id": VISION_MODEL},
        "generation": {"max_output_tokens": 100},
        "result_schema": {
            "schema_language": "model.result_schema.v1",
            "schema_canonical_json": json.dumps(
                schema() if document is None else document, sort_keys=True, separators=(",", ":")
            ),
            "max_result_bytes": maximum,
        },
    } | changes


def translate(raw, payload=None):
    return structured.translate_response(
        raw, request=structured.parse_request(payload or request())
    )


class StructuredRequestTests(unittest.TestCase):
    def test_schema_is_a_separate_instruction_and_object_roots_use_json_mode(self):
        parsed = structured.parse_request(request())
        native = structured.native_request(parsed)
        system, user = native["messages"]
        self.assertEqual(system["role"], "system")
        self.assertIn("json", system["content"])
        self.assertTrue(
            system["content"].endswith(parsed.payload["result_schema"]["schema_canonical_json"])
        )
        self.assertEqual(
            user,
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Classify."},
                    {"type": "text", "text": "The note."},
                ],
            },
        )
        self.assertEqual(native["response_format"], {"type": "json_object"})
        self.assertEqual(native["max_tokens"], 100)
        self.assertIs(native["stream"], False)

    def test_non_object_roots_rely_on_instruction_only(self):
        for document in (
            {"type": "integer", "minimum": -3, "maximum": 3},
            {"type": "array", "items": {"type": "boolean"}, "maxItems": 3},
            {"anyOf": [{"type": "null"}, {"type": "string", "maxLength": 5}]},
        ):
            native = structured.native_request(structured.parse_request(request(document)))
            self.assertNotIn("response_format", native)

    def test_invalid_structured_request_is_rejected_before_connection_access(self):
        payload = request()
        payload["result_schema"]["schema_canonical_json"] = json.dumps(schema())
        for invalid in (payload, request(instructions="bypass")):
            ctx = context()
            with patch.object(runtime, "run_deepseek_http_transport_process") as send:
                result = runtime.handle_model_infer(SimpleNamespace(payload=invalid), ctx)
            self.assertEqual(result.code.value, "request_rejected")
            ctx.require_default_connection.assert_not_called()
            send.assert_not_called()


class StructuredResultTests(unittest.TestCase):
    def test_complete_whole_json_or_one_fence_is_canonical(self):
        for text in (' { "decision" : "keep" } ', '```json\n{"decision":"keep"}\n```'):
            result = translate(chat_response(text))
            self.assertEqual(result["outcome"], "complete")
            self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')
            self.assertEqual(
                result["provider_trace"]["request_schema"], "model.infer.request.structured.v1"
            )
            self.assertNotIn(REASONING, dumps(result))

    def test_blank_prose_partial_and_mismatched_json_never_succeed(self):
        for text in (
            "   ",
            '{"decision":"unsupported"}',
            '{"decision":"keep","extra":true}',
            '{"decision":"keep","decision":"discard"}',
            '{"decision":NaN}',
            'prefix {"decision":"keep"}',
            '{"decision":"keep"',
            '{"decision":"' + "x" * 300 + '"}',
        ):
            with self.subTest(text=text), self.assertRaises(DeepSeekProviderError):
                translate(chat_response(text))

    def test_incomplete_stopped_and_refused_results_withhold_any_value(self):
        for raw, outcome in (
            (chat_response('{"decision":"keep"}', "length"), "max_output_tokens"),
            (chat_response('{"decision":"keep"}', "content_filter"), "provider_stopped"),
            (chat_response("", refusal="private refusal"), "refused"),
        ):
            result = translate(raw)
            self.assertEqual(result["outcome"], outcome)
            self.assertNotIn("value_canonical_json", result)
            self.assertNotIn("private", dumps(result))

    def test_handler_crosses_transport_once_and_validates_with_core(self):
        with patch.object(
            runtime,
            "run_deepseek_http_transport_process",
            return_value=encoded(chat_response('{"decision":"discard"}')),
        ) as send:
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), context())
        self.assertEqual(result["value_canonical_json"], '{"decision":"discard"}')
        sent = json.loads(send.call_args.args[0].data)
        self.assertEqual(sent["response_format"], {"type": "json_object"})
        self.assertNotIn(PRIVATE, repr(result))
        send.assert_called_once()


if __name__ == "__main__":
    unittest.main()
