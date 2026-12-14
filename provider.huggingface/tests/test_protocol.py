"""Native translation tests; no Hugging Face account or external model calls."""

import json
import unittest
from copy import deepcopy

from fixtures import MODEL, TOOL_MODEL, artifact, entry, request, response, row

from huggingface_provider.api import PLUGIN_ID, PROVIDER_ID, HuggingFaceProviderError
from huggingface_provider.codec import native_request, routed_request
from huggingface_provider.protocol import translate_response
from huggingface_provider.transport import HuggingFaceHttpTransportError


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

    def test_routing_suffixes_reach_the_router_unchanged(self):
        for model in (TOOL_MODEL + ":fastest", TOOL_MODEL + ":cheapest", TOOL_MODEL + ":together"):
            with self.subTest(model=model):
                self.assertEqual(native_request(request(model=model))[2]["model"], model)

    def test_no_invented_limit_or_optional_router_behaviour(self):
        _, _, native = native_request(request(max_output_tokens=None))
        self.assertEqual(set(native), {"model", "messages", "stream"})
        for name in (
            "max_completion_tokens",
            "max_tokens",
            "reasoning",
            "reasoning_effort",
            "provider",
            "models",
            "route",
            "plugins",
            "transforms",
            "tool_prompt",
            "logprobs",
            "seed",
            "n",
            "tools",
        ):
            self.assertNotIn(name, native)
        self.assertTrue(all("name" not in message for message in native["messages"]))

    def test_image_is_inline_ordered_and_has_no_artifact_identity(self):
        payload = request()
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
        result = translate_response(response(), parsed)
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )
        jpeg = request()
        jpeg["input"].append(artifact("image/jpeg"))
        self.assertIn("data:image/jpeg;base64,", json.dumps(native_request(jpeg)[2]))

    def test_the_lists_input_modalities_decide_whether_image_bytes_are_sent(self):
        payload = request()
        image = artifact()
        payload["input"].insert(1, image)
        kind, _, native = native_request(payload)
        sees = row(MODEL)
        blind = row(MODEL, modalities=("text",))
        self.assertIs(routed_request(kind, native, sees, sees["providers"]), native)
        reduced = routed_request(kind, native, blind, blind["providers"])
        wire = json.dumps(reduced)
        self.assertNotIn(image["data"], wire)
        self.assertIn("[Image input unavailable for this model.]", wire)
        texts = [part["text"] for part in reduced["messages"][0]["content"]]
        self.assertEqual(texts[:2], ["before", "after"])
        # The text request itself is unchanged by the route.
        text_only = native_request(request())[2]
        self.assertIs(routed_request("text", text_only, blind, [entry()]), text_only)
        only_image = request(text=(" ",))
        only_image["input"].append(artifact())
        kind, _, native = native_request(only_image)
        with self.assertRaises(HuggingFaceHttpTransportError) as raised:
            routed_request(kind, native, blind, blind["providers"])
        self.assertEqual(raised.exception.failure_code, "request_rejected")

    def test_unsupported_media_or_corrupt_inline_image_fails_without_repair(self):
        for changed in (
            {"media_type": "application/pdf"},
            # The router documents no inline formats; only PNG and JPEG are sent.
            {"media_type": "image/webp"},
            {"media_type": "image/gif"},
            {"content_object_id": "0" * 64},
            {"encoding": "url", "data": "https://private.invalid/picture"},
        ):
            payload = request()
            payload["input"].insert(1, artifact() | changed)
            with self.subTest(changed=changed), self.assertRaises(HuggingFaceProviderError):
                native_request(payload)

    def test_finish_reasons_and_withheld_refusal_or_filtered_prose(self):
        self.assertEqual(translate(response("done", "stop"))["stop_reason"], "complete")
        self.assertEqual(
            translate(response("partial", "length"))["stop_reason"], "max_output_tokens"
        )
        spent = translate(response(None, "length", reasoning="private chain"))
        self.assertEqual(spent["output"], [{"type": "text", "text": ""}])
        self.assertNotIn("private chain", repr(spent))
        for raw in (
            response("private provider text", refusal="private reason"),
            response("private provider text", "content_filter"),
            response(None, "content_filter"),
        ):
            with self.subTest(raw=raw["choices"][0]):
                withheld = translate(raw)
                self.assertEqual(withheld["stop_reason"], "provider_stopped")
                self.assertEqual(withheld["output"], [{"type": "text", "text": ""}])
                self.assertNotIn("private", repr(withheld))

    def test_parsed_reasoning_is_never_returned_as_output(self):
        for field, value in (
            ("reasoning", "private reasoning trace"),
            ("reasoning_content", "private reasoning trace"),
            ("reasoning_details", [{"type": "reasoning.text", "text": "private reasoning trace"}]),
        ):
            with self.subTest(field=field):
                result = translate(response("final", **{field: value}))
                self.assertEqual(result["output"], [{"type": "text", "text": "final"}])
                self.assertNotIn("private reasoning trace", repr(result))

    def test_the_reply_model_name_is_not_compared_but_must_be_text(self):
        for name in (MODEL, MODEL + ":fastest", "another-name-for/the-routed-model"):
            with self.subTest(name=name):
                self.assertEqual(translate(response(model=name))["stop_reason"], "complete")
        unnamed = response()
        del unnamed["model"]
        self.assertEqual(translate(unnamed)["stop_reason"], "complete")
        for name in (None, 7, ["model"]):
            with self.subTest(name=name), self.assertRaises(HuggingFaceProviderError):
                translate(response(model=name))

    def test_malformed_or_effectful_responses_never_become_success(self):
        cases = [
            {},
            response() | {"choices": []},
            response() | {"choices": [response()["choices"][0]] * 2},
            response() | {"error": {"message": "private error"}},
            response("", "stop"),
            response("partial", None),
            response("partial", "eos"),
            response("partial", "error"),
            response("text", "tool_calls"),
            response("text", "function_call"),
            response("text", executed_tools=[{"type": "search", "output": "private"}]),
            response("text", annotations=[{"type": "url_citation", "url": "https://x.invalid"}]),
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
            with self.subTest(value=value), self.assertRaises(HuggingFaceProviderError):
                translate(value)
        # Empty optional lists are not effects.
        self.assertEqual(
            translate(response("text", annotations=[], tool_calls=[]))["stop_reason"],
            "complete",
        )

    def test_invalid_request_shape_is_a_sanitized_error(self):
        for payload in (
            None,
            [],
            request() | {"input": ["private data"]},
            request() | {"model": {}},
            request(model="model with spaces"),
            request(model="no-namespace"),
            request(model=MODEL + ":Upper"),
            request(model=MODEL + ":fastest:together"),
            request() | {"generation": {"temperature": 0.2}},
            request() | {"instructions": "bypass"},
        ):
            with (
                self.subTest(payload=payload),
                self.assertRaises(HuggingFaceProviderError) as caught,
            ):
                native_request(payload)
            self.assertNotIn("private", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
