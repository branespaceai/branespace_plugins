"""Responses translation with synthetic xAI-shaped bodies; no network."""

import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from fixtures import (
    MODEL,
    UNLISTED,
    artifact,
    dumps,
    function_call,
    message,
    reasoning,
    request,
    response,
    vision_request,
)

from xai_provider.api import PLUGIN_ID, PROVIDER_ID, XaiProviderError
from xai_provider.protocol import native_request, record_usage, translate_response, without_images


class RequestTests(unittest.TestCase):
    def test_plain_request_is_stateless_ordered_and_keeps_the_exact_model(self):
        payload = request(model=UNLISTED)
        payload["input"].append({"type": "text", "text": "second"})
        before = deepcopy(payload)
        kind, _, native = native_request(payload)
        self.assertEqual(payload, before)
        self.assertEqual(kind, "plain")
        self.assertEqual(
            native,
            {
                "model": UNLISTED,
                "input": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "input_text", "text": "hello grok"},
                            {"type": "input_text", "text": "second"},
                        ],
                    }
                ],
                "store": False,
                "stream": False,
                "max_output_tokens": 64,
            },
        )

    def test_no_output_limit_is_invented_and_no_server_side_tool_is_added(self):
        _, _, native = native_request(request(max_output_tokens=None))
        self.assertNotIn("max_output_tokens", native)
        for field in ("tools", "previous_response_id", "include", "instructions", "reasoning"):
            self.assertNotIn(field, native)

    def test_image_is_inline_ordered_and_carries_no_artifact_identity(self):
        payload = vision_request()
        image = payload["input"][1]
        kind, parsed, native = native_request(payload)
        content = native["input"][0]["content"]
        self.assertEqual(content[0], {"type": "input_text", "text": "before"})
        self.assertEqual(
            content[1],
            {"type": "input_image", "image_url": "data:image/png;base64," + image["data"]},
        )
        self.assertEqual(content[2], {"type": "input_text", "text": "after"})
        wire = json.dumps(native)
        for hidden in (image["artifact_id"], image["display_name"], "file://", "detail"):
            self.assertNotIn(hidden, wire)
        result = translate_response(kind, parsed, response())
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )

    def test_unsupported_media_corrupt_images_and_unsafe_model_ids_fail_before_dispatch(self):
        for changed in (
            {"media_type": "image/gif"},
            {"media_type": "application/pdf"},
            {"media_type": "text/plain"},
        ):
            payload = request()
            payload["input"].append(artifact(media_type=changed["media_type"]))
            with self.subTest(changed=changed), self.assertRaises(XaiProviderError):
                native_request(payload)
        corrupt = request()
        corrupt["input"].append(artifact() | {"content_object_id": "0" * 64})
        for payload in (
            corrupt,
            None,
            [],
            request() | {"input": ["private data"]},
            request() | {"model": {}},
            request(model="grok/4.7"),
            request(model="grok 4.7"),
            request(model="../responses"),
            request(model="x" * 129),
        ):
            with self.subTest(payload=str(payload)[:60]), self.assertRaises(XaiProviderError) as c:
                native_request(payload)
            self.assertNotIn("private", str(c.exception))

    def test_text_alternative_marks_missing_images_and_never_drops_real_text_silently(self):
        _, _, native = native_request(vision_request())
        reduced = without_images(native)
        parts = reduced["input"][0]["content"]
        self.assertEqual([part["type"] for part in parts], ["input_text"] * 3)
        self.assertEqual(parts[-1]["text"], "[Image input unavailable for this model.]")
        only_image = request(" ")
        only_image["input"].append(artifact())
        self.assertIsNone(without_images(native_request(only_image)[2]))
        self.assertIsNone(without_images(native_request(request())[2]))


class ResponseTests(unittest.TestCase):
    def setUp(self):
        self.kind, self.parsed, _ = native_request(request())

    def translate(self, raw):
        return translate_response(self.kind, self.parsed, raw)

    def test_completed_message_is_exact_text_with_closed_trace(self):
        result = self.translate(response(reasoning(), message("answer")))
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(result["usage"], {})
        self.assertEqual(result["provider_trace"]["provider_id"], PROVIDER_ID)
        self.assertEqual(result["provider_trace"]["provider_plugin_id"], PLUGIN_ID)
        self.assertEqual(result["provider_trace"]["request_schema"], "model.infer.request.v1")
        self.assertNotIn("private", dumps(result))

    def test_observed_response_alias_never_changes_the_requested_model(self):
        result = self.translate(response(model="grok-4.7-latest"))
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertEqual(self.parsed.payload["model"]["requested_model_id"], MODEL)

    def test_incomplete_results_are_explicit_and_refusal_prose_is_withheld(self):
        limited = self.translate(
            response(
                message("partial", "incomplete"), status="incomplete", reason="max_output_tokens"
            )
        )
        self.assertEqual(limited["stop_reason"], "max_output_tokens")
        self.assertEqual(limited["output"][0]["text"], "partial")
        filtered = self.translate(response(status="incomplete", reason="content_filter"))
        self.assertEqual(filtered["stop_reason"], "provider_stopped")
        refusal = message("")
        refusal["content"] = [{"type": "refusal", "refusal": "private refusal reason"}]
        withheld = self.translate(response(refusal))
        self.assertEqual(withheld["stop_reason"], "provider_stopped")
        self.assertEqual(withheld["output"][0]["text"], "")
        self.assertNotIn("private", dumps(withheld))

    def test_malformed_failed_or_tool_shaped_responses_never_become_success(self):
        cases = [
            {},
            [],
            response() | {"error": {"code": "private", "message": "private"}},
            response() | {"object": "chat.completion"},
            response(status="failed"),
            response(status="in_progress"),
            response(status="incomplete", reason="private_reason"),
            response(status="incomplete"),
            response() | {"output": None},
            response() | {"model": None},
            response(message("")),
            response(function_call()),
            response({"type": "web_search_call", "id": "ws_private"}),
            response(message() | {"role": "user"}),
            response(message() | {"content": [{"type": "output_audio", "data": "private"}]}),
            response(reasoning() | {"private_extra": True}),
        ]
        for raw in cases:
            with self.subTest(raw=str(raw)[:80]), self.assertRaises(XaiProviderError) as caught:
                self.translate(raw)
            self.assertNotIn("private", str(caught.exception))

    def test_only_valid_native_usage_is_recorded_and_telemetry_cannot_fail_a_result(self):
        context = Mock()
        record_usage(context, response(usage={"input_tokens": 12, "output_tokens": 4}))
        context.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )
        for usage in (
            {"prompt_tokens": 12, "completion_tokens": 4},
            {"input_tokens": True, "output_tokens": 4},
            {"input_tokens": -1, "output_tokens": 4},
            "private",
        ):
            context = Mock()
            record_usage(context, response(usage=usage))
            context.record_native_stats.assert_not_called()
        context = Mock()
        context.record_native_stats.side_effect = RuntimeError("private")
        record_usage(context, response(usage={"input_tokens": 1, "output_tokens": 1}))


if __name__ == "__main__":
    unittest.main()
