"""Native translation tests; no NVIDIA account or external model calls."""

import json
import unittest
from copy import deepcopy

from fixtures import MODEL, TEXT_MODEL, VISION_MODEL, artifact, request, response

from nvidia_nim_provider.api import PLUGIN_ID, PROVIDER_ID, NvidiaNimProviderError
from nvidia_nim_provider.codec import native_request
from nvidia_nim_provider.protocol import translate_response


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
                # Text-only content is one string: six references document no parts.
                "messages": [{"role": "user", "content": "before\n\nafter"}],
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

    def test_no_invented_limit_deprecated_field_or_unsupported_openai_options(self):
        _, _, native = native_request(request(max_output_tokens=None))
        for name in (
            "max_completion_tokens",
            "max_tokens",
            "n",
            "logprobs",
            "logit_bias",
            "top_logprobs",
            "service_tier",
            "reasoning_format",
            "reasoning_effort",
            "include_reasoning",
            "tools",
            "store",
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
        jpeg = request(model=VISION_MODEL)
        jpeg["input"].append(artifact("image/jpeg"))
        _, _, native = native_request(jpeg)
        self.assertIn("data:image/jpeg;base64,", json.dumps(native))

    def test_claimed_text_models_receive_cores_notice_instead_of_image_bytes(self):
        payload = request(model=TEXT_MODEL)
        image = artifact()
        payload["input"].insert(1, image)
        _, _, native = native_request(payload)
        wire = json.dumps(native)
        self.assertNotIn(image["data"], wire)
        self.assertIn("[Image input unavailable for this model.]", wire)
        self.assertEqual(
            native["messages"][0]["content"],
            "before\n\nafter\n\n[Image input unavailable for this model.]",
        )
        only_image = request(text=(" ",), model=TEXT_MODEL)
        only_image["input"].append(artifact())
        _, _, unchanged = native_request(only_image)
        self.assertIn("image_url", json.dumps(unchanged))

    def test_unsupported_media_or_corrupt_inline_image_fails_without_repair(self):
        for changed in (
            {"media_type": "application/pdf"},
            # NVIDIA documents no image formats; only PNG and JPEG are sent.
            {"media_type": "image/webp"},
            {"media_type": "image/gif"},
            {"content_object_id": "0" * 64},
            {"encoding": "url", "data": "https://private.invalid/picture"},
        ):
            payload = request()
            payload["input"].insert(1, artifact() | changed)
            with self.subTest(changed=changed), self.assertRaises(NvidiaNimProviderError):
                native_request(payload)

    def test_length_is_explicitly_incomplete_and_refusal_prose_is_withheld(self):
        self.assertEqual(
            translate(response("partial", "length"))["stop_reason"], "max_output_tokens"
        )
        spent = translate(response(None, "length", reasoning_content="private chain"))
        self.assertEqual(spent["output"], [{"type": "text", "text": ""}])
        self.assertNotIn("private chain", repr(spent))
        for raw in (
            response("private provider text", "content_filter"),
            response("private provider text", refusal="private reason"),
        ):
            withheld = translate(raw)
            self.assertEqual(withheld["stop_reason"], "provider_stopped")
            self.assertEqual(withheld["output"], [{"type": "text", "text": ""}])

    def test_parsed_reasoning_is_never_returned_as_output(self):
        # NVIDIA documents reasoning_content as reasoning returned beside the answer.
        result = translate(response("final", reasoning_content="private reasoning trace"))
        self.assertEqual(result["output"], [{"type": "text", "text": "final"}])
        self.assertNotIn("private reasoning trace", repr(result))

    def test_a_reply_may_omit_the_model_but_never_name_another(self):
        # NVIDIA's schema marks the reply model optional and says it may differ
        # from a requested alias: absence is accepted, any other value is not.
        unnamed = response()
        del unnamed["model"]
        self.assertEqual(translate(unnamed)["output"], [{"type": "text", "text": "answer"}])
        self.assertEqual(translate(response())["stop_reason"], "complete")
        for model in ("another-served-model", None, "", MODEL.upper(), MODEL + " "):
            with self.subTest(model=model), self.assertRaises(NvidiaNimProviderError):
                translate(response(model=model))

    def test_malformed_foreign_or_effectful_responses_never_become_success(self):
        cases = [
            {},
            # NVIDIA may name a primary model instead of a requested alias.
            response(model="another-served-model"),
            response() | {"choices": []},
            response() | {"choices": [response()["choices"][0]] * 2},
            response() | {"error": {"message": "private error"}},
            response("", "stop"),
            response("partial", None),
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
            with self.subTest(value=value), self.assertRaises(NvidiaNimProviderError):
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
            with self.subTest(payload=payload), self.assertRaises(NvidiaNimProviderError) as caught:
                native_request(payload)
            self.assertNotIn("private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
