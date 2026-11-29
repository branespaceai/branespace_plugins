"""Text and image translation; synthetic responses shaped like the API reference."""

import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from fixtures import REASONING, TEXT_MODEL, artifact, chat_response, dumps, request

from deepseek_provider import protocol
from deepseek_provider.api import PLUGIN_ID, PROVIDER_ID, DeepSeekProviderError
from deepseek_provider.api import DeepSeekProviderUnavailable as Unavailable

PLAIN = "model.infer.request.v1"


def translate(raw, schema=PLAIN):
    return protocol.translate_response(raw, request_schema=schema)


class RequestTests(unittest.TestCase):
    def test_text_blocks_stay_ordered_and_no_limit_or_thinking_is_invented(self):
        payload = request(TEXT_MODEL)
        before = deepcopy(payload)
        schema, native = protocol.native_request(payload)
        self.assertEqual(payload, before)
        self.assertEqual(schema, PLAIN)
        self.assertEqual(
            native,
            {
                "model": TEXT_MODEL,
                "messages": [{"role": "user", "content": payload["input"]}],
                "stream": False,
            },
        )
        _, limited = protocol.native_request(request(generation={"max_output_tokens": 73}))
        self.assertEqual(limited["max_tokens"], 73)

    def test_images_are_inline_data_urls_without_artifact_identity(self):
        payload = request()
        image = artifact()
        payload["input"].insert(1, image)
        schema, native = protocol.native_request(payload)
        self.assertEqual(schema, "model.infer.request.contextual.v1")
        content = native["messages"][0]["content"]
        self.assertEqual([part["type"] for part in content], ["text", "image_url", "text"])
        self.assertEqual(content[1]["image_url"], {"url": "data:image/png;base64," + image["data"]})
        wire = json.dumps(native)
        for hidden in (image["artifact_id"], image["display_name"], "detail", "file_id"):
            self.assertNotIn(hidden, wire)

    def test_unsupported_media_or_corrupt_artifacts_are_rejected_before_dispatch(self):
        for changed in (
            {"media_type": "application/pdf"},
            {"content_object_id": "0" * 64},
            {"encoding": "url", "data": "https://private.invalid/picture"},
        ):
            payload = request()
            payload["input"].insert(1, artifact() | changed)
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                protocol.native_request(payload)

    def test_closed_request_rejects_unknown_fields_and_missing_selection(self):
        for payload in (
            request() | {"instructions": "bypass"},
            request() | {"model": {}},
            request() | {"generation": {"temperature": 0.2}},
            request(" padded"),
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                protocol.native_request(payload)


class ResponseTests(unittest.TestCase):
    def test_final_answer_is_returned_and_reasoning_is_discarded(self):
        result = translate(chat_response())
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(result["usage"], {})
        self.assertEqual(result["provider_trace"]["provider_id"], PROVIDER_ID)
        self.assertEqual(result["provider_trace"]["provider_plugin_id"], PLUGIN_ID)
        self.assertEqual(result["provider_trace"]["request_schema"], PLAIN)
        self.assertNotIn(REASONING, dumps(result))

    def test_stop_states_are_closed_and_withheld_text_never_leaks(self):
        limited = translate(chat_response("partial", "length"))
        self.assertEqual(
            (limited["stop_reason"], limited["output"][0]["text"]), ("max_output_tokens", "partial")
        )
        thought_only = translate(chat_response(None, "length"))
        self.assertEqual(thought_only["output"], [{"type": "text", "text": ""}])
        for raw in (
            chat_response("private filtered text", "content_filter"),
            chat_response("private text", refusal="private refusal"),
        ):
            withheld = translate(raw)
            self.assertEqual(withheld["stop_reason"], "provider_stopped")
            self.assertEqual(withheld["output"][0]["text"], "")
            self.assertNotIn("private", dumps(withheld))

    def test_insufficient_system_resource_is_a_typed_provider_unavailability(self):
        with self.assertRaises(Unavailable):
            translate(chat_response("cut off", "insufficient_system_resource"))

    def test_response_model_name_is_shape_checked_metadata_only(self):
        # Retired aliases are served by another model; the name proves nothing.
        result = translate(chat_response(model="DeepSeek-V4.1-Flash-1017"))
        self.assertEqual(result["output"][0]["text"], "answer")
        _, native = protocol.native_request(request("deepseek-v4-flash"))
        self.assertEqual(native["model"], "deepseek-v4-flash")

    def test_malformed_or_unexpected_responses_never_become_success(self):
        cases = [
            {},
            chat_response() | {"object": "chat.completion.chunk"},
            chat_response() | {"model": "has space"},
            chat_response() | {"choices": []},
            chat_response("", "stop"),
            chat_response(None, "stop"),
            chat_response("text", "aborted"),
            chat_response("text", None),
            chat_response("text", "tool_calls"),
            chat_response("text", tool_calls=[{"id": "call", "type": "function"}]),
            chat_response("text", server_tool_calls=[{"type": "deepseek_web_search"}]),
            chat_response("text", reasoning_content=["not", "text"]),
            chat_response(42),
        ]
        two = chat_response()
        two["choices"].append(deepcopy(two["choices"][0]))
        cases.append(two)
        user = chat_response()
        user["choices"][0]["message"]["role"] = "user"
        cases.append(user)
        for raw in cases:
            with self.subTest(raw=raw), self.assertRaises(DeepSeekProviderError):
                translate(raw)

    def test_registration_declares_three_inference_contracts(self):
        context = Mock()
        protocol.register_contracts(context)
        self.assertEqual(
            {
                call.kwargs["contract_id"]
                for call in context.declare_provider_contract.call_args_list
            },
            {"model.infer.v1", "model.infer.contextual.v1", "model.infer.structured.v1"},
        )
        self.assertEqual(
            {
                call.kwargs["provider_id"]
                for call in context.declare_provider_contract.call_args_list
            },
            {PROVIDER_ID},
        )


if __name__ == "__main__":
    unittest.main()
