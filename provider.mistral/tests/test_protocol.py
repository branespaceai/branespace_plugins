"""Chat Completions translation; no running service or model calls."""

import json
import unittest
from copy import deepcopy

from fixtures import CANONICAL, MODEL, PRIVATE, artifact, request, response, tool_call

from mistral_provider import codec
from mistral_provider.api import PLUGIN_ID, PROVIDER_ID, MistralProviderError

ALIASES = frozenset((MODEL, CANONICAL))


def translate(raw, payload=None):
    kind, parsed, _ = codec.native_request(payload or request())
    return codec.translate_response(kind, raw, parsed, ALIASES)


class RequestTranslationTests(unittest.TestCase):
    def test_plain_request_preserves_order_and_explicit_output_budget(self):
        payload = request()
        before = deepcopy(payload)
        kind, _, native = codec.native_request(payload)
        self.assertEqual(payload, before)
        self.assertEqual(kind, "text")
        self.assertEqual(
            native,
            {
                "model": MODEL,
                "messages": [{"role": "user", "content": payload["input"]}],
                "stream": False,
                "max_tokens": 73,
            },
        )

    def test_no_invented_output_limit_sampling_or_safety_prompt(self):
        _, _, native = codec.native_request(request(max_output_tokens=None))
        self.assertEqual(set(native), {"model", "messages", "stream"})

    def test_image_is_an_inline_data_url_in_order_without_artifact_identity(self):
        payload = request()
        image = artifact()
        payload["input"].insert(1, image)
        _, _, native = codec.native_request(payload)
        content = native["messages"][0]["content"]
        self.assertEqual(content[0], {"type": "text", "text": "before"})
        self.assertEqual(
            content[1], {"type": "image_url", "image_url": "data:image/png;base64," + image["data"]}
        )
        self.assertEqual(content[2], {"type": "text", "text": "after"})
        wire = json.dumps(native)
        for hidden in (image["artifact_id"], image["display_name"], image["content_object_id"]):
            self.assertNotIn(hidden, wire)
        result = translate(response(), payload)
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )

    def test_documented_image_formats_only(self):
        for media_type in ("image/jpeg", "image/webp", "image/gif"):
            payload = request()
            payload["input"].append(artifact(media_type))
            _, _, native = codec.native_request(payload)
            self.assertTrue(
                native["messages"][0]["content"][-1]["image_url"].startswith(f"data:{media_type};")
            )
        for changed in (
            {"media_type": "application/pdf"},
            {"media_type": "image/tiff"},
            {"content_object_id": "0" * 64},
            {"encoding": "url", "data": "https://private.invalid/picture"},
        ):
            payload = request()
            payload["input"].insert(1, artifact() | changed)
            with self.subTest(changed=changed), self.assertRaises(MistralProviderError):
                codec.native_request(payload)

    def test_invalid_requests_are_sanitized(self):
        for payload in (
            None,
            [],
            request() | {"input": ["private data"]},
            request() | {"model": {}},
            request() | {"model": {"requested_model_id": "two words"}},
            request() | {"generation": {"temperature": 0.2}},
            request() | {"instructions": "private"},
        ):
            with self.subTest(payload=payload), self.assertRaises(MistralProviderError) as caught:
                codec.native_request(payload)
            self.assertNotIn("private", str(caught.exception))


class ResponseTranslationTests(unittest.TestCase):
    def test_complete_text_and_exact_provider_trace(self):
        result = translate(response())
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(result["usage"], {})
        self.assertEqual(
            result["provider_trace"],
            {
                "provider_id": PROVIDER_ID,
                "provider_plugin_id": PLUGIN_ID,
                "request_schema": "model.infer.request.v1",
                "response_schema": "model.infer.response.v1",
            },
        )

    def test_card_alias_is_accepted_but_other_models_are_not(self):
        self.assertEqual(translate(response(model=CANONICAL))["stop_reason"], "complete")
        with self.assertRaises(MistralProviderError):
            translate(response(model="mistral-large-latest"))

    def test_absent_or_null_prefix_is_an_ordinary_reply(self):
        for message in ({"prefix": None}, {}):
            raw = response()
            raw["choices"][0]["message"] = {"role": "assistant", "content": "answer"} | message
            self.assertEqual(translate(raw)["stop_reason"], "complete")

    def test_length_and_model_length_are_explicitly_incomplete(self):
        for reason in ("length", "model_length"):
            result = translate(response("partial", reason))
            self.assertEqual(result["stop_reason"], "max_output_tokens")
            self.assertEqual(result["output"][0]["text"], "partial")
        self.assertEqual(translate(response("", "length"))["output"][0]["text"], "")

    def test_reasoning_chunks_are_withheld_and_text_chunks_joined(self):
        content = [
            {"type": "thinking", "thinking": [{"type": "text", "text": PRIVATE}]},
            {"type": "text", "text": "ans"},
            {"type": "text", "text": "wer"},
        ]
        result = translate(response(content))
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertNotIn(PRIVATE, repr(result))

    def test_malformed_or_unexpected_responses_never_become_success(self):
        cases = [
            {},
            response() | {"choices": []},
            response() | {"choices": response()["choices"] * 2},
            response("", "stop"),
            response(None, "stop"),
            response("text", "error"),
            response("text", "tool_calls"),
            response("text", None),
            response("text", "content_filter"),
            response(42),
            response([{"type": "image_url", "image_url": "data:image/png;base64,AAAA"}]),
            response([{"type": "reference", "reference_ids": [1]}]),
            response("text", tool_calls=[tool_call()]),
            response("text", role="user"),
            response("text", prefix=True),
        ]
        indexed = response()
        indexed["choices"][0]["index"] = 1
        cases.append(indexed)
        for raw in cases:
            with self.subTest(raw=raw), self.assertRaises(MistralProviderError):
                translate(raw)

    def test_alias_evidence_must_be_a_frozen_set_of_valid_ids(self):
        kind, parsed, _ = codec.native_request(request())
        for aliases in (frozenset(), {MODEL}, frozenset((MODEL, " padded"))):
            with self.subTest(aliases=aliases), self.assertRaises(MistralProviderError):
                codec.translate_response(kind, response(), parsed, aliases)


if __name__ == "__main__":
    unittest.main()
