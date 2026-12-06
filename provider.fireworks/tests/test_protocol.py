"""Native translation tests; no Fireworks account or external model calls."""

import json
import unittest
from copy import deepcopy

from fixtures import (
    MODEL,
    OTHER_ACCOUNT_MODEL,
    TOOL_MODEL,
    VISION_MODEL,
    artifact,
    card,
    request,
    response,
)

from fireworks_provider.api import PLUGIN_ID, PROVIDER_ID, FireworksProviderError
from fireworks_provider.codec import native_request
from fireworks_provider.protocol import response_model_ids, select_image_input, translate_response
from fireworks_provider.transport import FireworksHttpTransportError

NOTICE = "[Image input unavailable for this model.]"


def translate(raw, payload=None):
    kind, parsed, _ = native_request(request() if payload is None else payload)
    assert kind == "text"
    return translate_response(raw, parsed)


class ProtocolTests(unittest.TestCase):
    def test_plain_request_preserves_order_unknown_model_and_explicit_output_budget(self):
        payload = request()
        before = deepcopy(payload)
        kind, parsed, native = native_request(payload)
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
        result = translate_response(response(), parsed)
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(result["usage"], {})
        self.assertEqual(result["provider_trace"]["provider_id"], PROVIDER_ID)
        self.assertEqual(result["provider_trace"]["provider_plugin_id"], PLUGIN_ID)
        self.assertEqual(result["provider_trace"]["request_schema"], "model.infer.request.v1")

    def test_no_invented_limit_or_optional_fireworks_behaviour(self):
        _, _, native = native_request(request(max_output_tokens=None))
        self.assertEqual(set(native), {"model", "messages", "stream"})
        for name in (
            "max_completion_tokens",
            "context_length_exceeded_behavior",
            "service_tier",
            "inference_geo",
            "reasoning_effort",
            "thinking",
            "safe_tokenization",
            "prompt_cache_key",
            "user",
            "echo",
            "logprobs",
            "n",
            "tools",
            "response_format",
        ):
            self.assertNotIn(name, native)
        self.assertTrue(all("name" not in message for message in native["messages"]))

    def test_image_parts_are_inline_ordered_and_carry_no_artifact_identity(self):
        payload = request(model=VISION_MODEL)
        image = artifact()
        payload["input"].insert(1, image)
        _, parsed, native = native_request(payload)
        content = native["messages"][0]["content"]
        self.assertEqual(content[0], {"type": "text", "text": "before"})
        self.assertEqual(
            content[1],
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + image["data"]}},
        )
        self.assertEqual(content[2], {"type": "text", "text": "after"})
        wire = json.dumps(native)
        for hidden in (image["artifact_id"], image["display_name"], "detail", "mm_file://"):
            self.assertNotIn(hidden, wire)
        self.assertIs(select_image_input(native, card(VISION_MODEL)), native)
        result = translate_response(response(model=VISION_MODEL), parsed)
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )
        gif = request(model=VISION_MODEL)
        gif["input"].append(artifact("image/gif"))
        self.assertIn("data:image/gif;base64,", json.dumps(native_request(gif)[2]))

    def test_only_the_card_decides_image_input(self):
        payload = request(model=TOOL_MODEL)
        image = artifact()
        payload["input"].insert(1, image)
        _, _, native = native_request(payload)
        # The codec is card-agnostic; the card is applied before dispatch.
        self.assertIn(image["data"], json.dumps(native))
        for described in (card(TOOL_MODEL), card(TOOL_MODEL, supportsImageInput=None)):
            reduced = select_image_input(native, described)
            wire = json.dumps(reduced)
            self.assertNotIn(image["data"], wire)
            self.assertIn(NOTICE, wire)
            texts = [part["text"] for part in reduced["messages"][0]["content"]]
            self.assertEqual(texts, ["before", "after", NOTICE])
        self.assertIs(select_image_input(native, card(TOOL_MODEL, supportsImageInput=True)), native)
        only_image = request(text=(" ",), model=TOOL_MODEL)
        only_image["input"].append(artifact())
        _, _, alone = native_request(only_image)
        with self.assertRaises(FireworksHttpTransportError) as raised:
            select_image_input(alone, card(TOOL_MODEL))
        self.assertEqual(raised.exception.failure_code, "request_rejected")
        text_only = native_request(request(model=TOOL_MODEL))[2]
        self.assertIs(select_image_input(text_only, card(TOOL_MODEL)), text_only)

    def test_unsupported_media_or_corrupt_inline_image_fails_without_repair(self):
        for changed in (
            {"media_type": "application/pdf"},
            # The vision guide lists PNG, JPEG, GIF, BMP, TIFF and PPM; not WebP.
            {"media_type": "image/webp"},
            {"content_object_id": "0" * 64},
            {"encoding": "url", "data": "https://private.invalid/picture"},
        ):
            payload = request()
            payload["input"].insert(1, artifact() | changed)
            with self.subTest(changed=changed), self.assertRaises(FireworksProviderError):
                native_request(payload)

    def test_reply_must_name_the_requested_model(self):
        self.assertEqual(response_model_ids(TOOL_MODEL), frozenset((TOOL_MODEL, "glm-5p3")))
        self.assertEqual(response_model_ids(OTHER_ACCOUNT_MODEL), frozenset((OTHER_ACCOUNT_MODEL,)))
        for served in (MODEL, "synthetic-future-model"):
            with self.subTest(served=served):
                self.assertEqual(translate(response(model=served))["stop_reason"], "complete")
        foreign = request(model=OTHER_ACCOUNT_MODEL)
        self.assertEqual(
            translate(response(model=OTHER_ACCOUNT_MODEL), foreign)["stop_reason"], "complete"
        )
        for served in (
            "private-tune",
            "accounts/fireworks/models/private-tune",
            "accounts/fireworks/models/glm-5p3",
            "glm-5p3",
            "auto",
            "claude-opus-5-5",
            None,
        ):
            with self.subTest(served=served), self.assertRaises(FireworksProviderError):
                translate(response(model=served), foreign)
        for served in (
            "accounts/fireworks/routers/synthetic-future-model",
            "SYNTHETIC-FUTURE-MODEL",
        ):
            with self.subTest(served=served), self.assertRaises(FireworksProviderError):
                translate(response(model=served))

    def test_documented_finish_reasons_and_withheld_refusal_prose(self):
        self.assertEqual(translate(response("done", "stop"))["stop_reason"], "complete")
        self.assertEqual(
            translate(response("partial", "length"))["stop_reason"], "max_output_tokens"
        )
        spent = translate(response(None, "length", reasoning_content="private chain"))
        self.assertEqual(spent["output"], [{"type": "text", "text": ""}])
        self.assertNotIn("private chain", repr(spent))
        withheld = translate(response("private provider text", refusal="private reason"))
        self.assertEqual(withheld["stop_reason"], "provider_stopped")
        self.assertEqual(withheld["output"], [{"type": "text", "text": ""}])

    def test_parsed_reasoning_is_never_returned_as_output(self):
        result = translate(response("final", reasoning_content="private reasoning trace"))
        self.assertEqual(result["output"], [{"type": "text", "text": "final"}])
        self.assertNotIn("private reasoning trace", repr(result))

    def test_malformed_foreign_or_effectful_responses_never_become_success(self):
        cases = [
            {},
            response(model="accounts/fireworks/models/another-served-model"),
            response() | {"choices": []},
            response() | {"choices": [response()["choices"][0]] * 2},
            response() | {"error": {"message": "private error"}},
            response("", "stop"),
            response("partial", None),
            # Not in Fireworks' documented finish reasons.
            response("private provider text", "content_filter"),
            response("private provider text", "eos"),
            response("text", "tool_calls"),
            response("text", "function_call"),
            response("text", executed_tools=[{"type": "search", "output": "private"}]),
            response("text", tool_calls=[{"id": "call", "type": "function"}]),
            response("text", function_call={"name": "private"}),
            response("text", audio={"data": "private"}),
            response(42),
            response("text", refusal=7),
        ]
        wrong_role = response()
        wrong_role["choices"][0]["message"]["role"] = "user"
        wrong_index = response()
        wrong_index["choices"][0]["index"] = 1
        cases += [wrong_role, wrong_index]
        for value in cases:
            with self.subTest(value=value), self.assertRaises(FireworksProviderError):
                translate(value)

    def test_invalid_request_shape_is_a_sanitized_error(self):
        for payload in (
            None,
            [],
            request() | {"input": ["private data"]},
            request() | {"model": {}},
            request(model="model with spaces"),
            request(model="glm-5p3"),
            request(model="accounts/fireworks/routers/auto"),
            request(model="accounts/fireworks/deployments/private-deployment"),
            request() | {"generation": {"temperature": 0.2}},
            request() | {"instructions": "bypass"},
        ):
            with self.subTest(payload=payload), self.assertRaises(FireworksProviderError) as caught:
                native_request(payload)
            self.assertNotIn("private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
