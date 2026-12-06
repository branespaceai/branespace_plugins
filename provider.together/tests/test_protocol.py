"""Native translation tests; no Together account or external model calls."""

import json
import unittest
from copy import deepcopy

from fixtures import MODEL, TOOL_MODEL, VISION_MODEL, VISION_TOOL_MODEL, artifact, request, response

from together_provider.api import PLUGIN_ID, PROVIDER_ID, TogetherProviderError
from together_provider.codec import native_request
from together_provider.protocol import translate_response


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

    def test_no_invented_limit_or_optional_together_behaviour(self):
        _, _, native = native_request(request(max_output_tokens=None))
        self.assertEqual(set(native), {"model", "messages", "stream"})
        for name in (
            "max_completion_tokens",
            "max_tokens",
            "context_length_exceeded_behavior",
            "reasoning",
            "reasoning_effort",
            "safety_model",
            "compliance",
            "chat_template_kwargs",
            "echo",
            "logprobs",
            "n",
            "tools",
        ):
            self.assertNotIn(name, native)
        self.assertTrue(all("name" not in message for message in native["messages"]))

    def test_vision_image_is_inline_ordered_and_has_no_artifact_identity(self):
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
        for hidden in (image["artifact_id"], image["display_name"], "detail", "file://"):
            self.assertNotIn(hidden, wire)
        result = translate_response(response(model=VISION_MODEL), parsed)
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )

    def test_claimed_text_models_receive_cores_notice_instead_of_image_bytes(self):
        payload = request(model=TOOL_MODEL)
        image = artifact()
        payload["input"].insert(1, image)
        _, _, native = native_request(payload)
        wire = json.dumps(native)
        self.assertNotIn(image["data"], wire)
        self.assertIn("[Image input unavailable for this model.]", wire)
        texts = [part["text"] for part in native["messages"][0]["content"]]
        self.assertEqual(texts[:2], ["before", "after"])
        # With no text left, nothing is built, so nothing can be sent.
        only_image = request(text=(" ",), model=TOOL_MODEL)
        only_image["input"].append(artifact())
        with self.assertRaises(TogetherProviderError):
            native_request(only_image)
        # Qwen/Qwen3.5-9B is a claimed tool model and a documented vision model.
        vision_tool = request(model=VISION_TOOL_MODEL)
        vision_tool["input"].append(image)
        _, _, sent = native_request(vision_tool)
        self.assertIn(image["data"], json.dumps(sent))

    def test_unsupported_media_or_corrupt_inline_image_fails_without_repair(self):
        for changed in (
            {"media_type": "application/pdf"},
            # Together's vision guide shows only JPEG and PNG.
            {"media_type": "image/webp"},
            {"media_type": "image/gif"},
            {"content_object_id": "0" * 64},
            {"encoding": "url", "data": "https://private.invalid/picture"},
        ):
            payload = request()
            payload["input"].insert(1, artifact() | changed)
            with self.subTest(changed=changed), self.assertRaises(TogetherProviderError):
                native_request(payload)

    def test_documented_finish_reasons_and_withheld_refusal_prose(self):
        for reason in ("stop", "eos"):
            with self.subTest(reason=reason):
                self.assertEqual(translate(response("done", reason))["stop_reason"], "complete")
        self.assertEqual(
            translate(response("partial", "length"))["stop_reason"], "max_output_tokens"
        )
        spent = translate(response(None, "length", reasoning="private chain"))
        self.assertEqual(spent["output"], [{"type": "text", "text": ""}])
        self.assertNotIn("private chain", repr(spent))
        withheld = translate(response("private provider text", refusal="private reason"))
        self.assertEqual(withheld["stop_reason"], "provider_stopped")
        self.assertEqual(withheld["output"], [{"type": "text", "text": ""}])

    def test_parsed_reasoning_is_never_returned_as_output(self):
        for field in ("reasoning", "reasoning_content"):
            with self.subTest(field=field):
                result = translate(response("final", **{field: "private reasoning trace"}))
                self.assertEqual(result["output"], [{"type": "text", "text": "final"}])
                self.assertNotIn("private reasoning trace", repr(result))

    def test_malformed_foreign_or_effectful_responses_never_become_success(self):
        cases = [
            {},
            response(model="another-served-model"),
            response() | {"choices": []},
            response() | {"choices": [response()["choices"][0]] * 2},
            response() | {"error": {"message": "private error"}},
            response("", "stop"),
            response("partial", None),
            # Not in Together's documented FinishReason enum.
            response("private provider text", "content_filter"),
            response("text", "tool_calls"),
            response("text", "function_call"),
            response("text", executed_tools=[{"type": "search", "output": "private"}]),
            response("text", tool_calls=[{"id": "call", "type": "function"}]),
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
            with self.subTest(value=value), self.assertRaises(TogetherProviderError):
                translate(value)

    def test_invalid_request_shape_is_a_sanitized_error(self):
        for payload in (
            None,
            [],
            request() | {"input": ["private data"]},
            request() | {"model": {}},
            request(model="model with spaces"),
            request() | {"generation": {"temperature": 0.2}},
            request() | {"instructions": "bypass"},
        ):
            with self.subTest(payload=payload), self.assertRaises(TogetherProviderError) as caught:
                native_request(payload)
            self.assertNotIn("private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
