"""Native translation tests; no running llama-server or external model calls."""

import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from fixtures import MODEL, artifact, request, response

from llamacpp_provider.api import PLUGIN_ID, PROVIDER_ID, LlamaCppProviderError
from llamacpp_provider.protocol import (
    has_images,
    native_request,
    register_contracts,
    translate_response,
    without_images,
)


class ProtocolTests(unittest.TestCase):
    def test_plain_request_preserves_order_and_explicit_documented_output_budget(self):
        payload = request()
        before = deepcopy(payload)
        parsed, native = native_request(payload)
        self.assertEqual(payload, before)
        self.assertEqual(
            native,
            {
                "model": MODEL,
                # Text blocks become one string joined by a blank line.
                "messages": [{"role": "user", "content": "before\n\nafter"}],
                "stream": False,
                "max_tokens": 73,
            },
        )
        result = translate_response(response(), parsed)
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(result["provider_trace"]["provider_id"], PROVIDER_ID)
        self.assertEqual(result["provider_trace"]["provider_plugin_id"], PLUGIN_ID)
        self.assertEqual(result["provider_trace"]["request_schema"], "model.infer.request.v1")

    def test_never_invents_limits_tools_reasoning_or_server_options(self):
        payload = request()
        del payload["generation"]
        _, native = native_request(payload)
        self.assertEqual(set(native), {"model", "messages", "stream"})

    def test_a_response_naming_another_model_is_never_this_request_result(self):
        parsed, native = native_request(request())
        raw = response(model="gpt-3.5-turbo")
        with self.assertRaises(LlamaCppProviderError):
            translate_response(raw, parsed)
        accepted = translate_response(
            raw, parsed, response_model_ids=frozenset({MODEL, "gpt-3.5-turbo"})
        )
        self.assertEqual(accepted["output"][0]["text"], "answer")
        self.assertEqual(native["model"], MODEL)
        for aliases in (frozenset({"gpt-3.5-turbo"}), {MODEL, "gpt-3.5-turbo"}):
            with self.subTest(aliases=aliases), self.assertRaises(LlamaCppProviderError):
                translate_response(raw, parsed, response_model_ids=aliases)

    def test_image_is_inline_ordered_and_has_no_artifact_identity_or_remote_url(self):
        payload = request()
        image = artifact()
        payload["input"].insert(1, image)
        parsed, native = native_request(payload)
        content = native["messages"][0]["content"]
        self.assertEqual(content[0], {"type": "text", "text": "before"})
        self.assertEqual(
            content[1],
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + image["data"]}},
        )
        self.assertEqual(content[2], {"type": "text", "text": "after"})
        self.assertTrue(has_images(native))
        wire = json.dumps(native)
        for hidden in (image["artifact_id"], image["display_name"], "detail", "file://"):
            self.assertNotIn(hidden, wire)
        result = translate_response(response(), parsed)
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )

    def test_image_free_copy_keeps_text_and_adds_an_explicit_notice(self):
        payload = request()
        payload["input"].insert(1, artifact())
        _, native = native_request(payload)
        reduced = without_images(native)
        self.assertFalse(has_images(reduced))
        self.assertEqual(
            reduced["messages"][0]["content"],
            "before\n\nafter\n\n[Image input unavailable for this model.]",
        )
        self.assertIsNone(without_images(native_request(request())[1]))

    def test_adjacent_text_blocks_around_images_are_joined_with_a_blank_line(self):
        payload = request()
        payload["input"] = [
            {"type": "text", "text": "one"},
            {"type": "text", "text": "two"},
            artifact(),
            {"type": "text", "text": "three"},
        ]
        _, native = native_request(payload)
        content = native["messages"][0]["content"]
        self.assertEqual([part["type"] for part in content], ["text", "image_url", "text"])
        self.assertEqual(content[0]["text"], "one\n\ntwo")
        self.assertEqual(content[2]["text"], "three")

    def test_unsupported_media_or_corrupt_inline_image_fails_without_repair(self):
        for changed in (
            {"media_type": "application/pdf"},
            {"media_type": "image/webp"},
            {"content_object_id": "0" * 64},
            {"encoding": "url", "data": "https://private.invalid/picture"},
        ):
            payload = request()
            payload["input"].insert(1, artifact() | changed)
            with self.subTest(changed=changed), self.assertRaises(LlamaCppProviderError):
                native_request(payload)

    def test_tools_are_not_silently_accepted_as_plain_inference(self):
        for name in ("tool_definitions", "tool_exchange", "tool_definition_set_digest"):
            with self.subTest(name=name), self.assertRaises(LlamaCppProviderError):
                native_request(request() | {name: []})

    def test_registration_declares_codecs_without_static_model_compatibility(self):
        context = Mock()
        register_contracts(context)
        contracts = {
            call.kwargs["contract_id"] for call in context.declare_provider_contract.call_args_list
        }
        self.assertEqual(
            contracts,
            {
                "model.infer.v1",
                "model.infer.contextual.v1",
                "model.infer.structured.v1",
                "model.infer.tools.v1",
                "model.infer.contextual_tools.v1",
                "model.infer.contextual_tools.v2",
                "model.infer.contextual_tools.v3",
                "model.infer.contextual_tools.v4",
            },
        )
        context.declare_model_tool_contract_compatibility.assert_not_called()

    def test_length_is_explicitly_incomplete_and_refusal_prose_is_withheld(self):
        parsed, _ = native_request(request())
        limited = translate_response(response("partial", "length"), parsed)
        self.assertEqual(limited["stop_reason"], "max_output_tokens")
        refusal = response("private provider refusal")
        refusal["choices"][0]["message"]["refusal"] = "private reason"
        withheld = translate_response(refusal, parsed)
        self.assertEqual(withheld["stop_reason"], "provider_stopped")
        self.assertEqual(withheld["output"][0]["text"], "")

    def test_malformed_or_wrong_model_response_never_becomes_success(self):
        parsed, _ = native_request(request())
        cases = [
            {},
            response(model="another-loaded-model"),
            response() | {"choices": []},
            response() | {"error": "private error"},
            response("", "stop"),
            response("partial", None),
            response("text", "tool_calls"),
        ]
        for message in (
            {"role": "user", "content": "answer"},
            {"role": "assistant", "content": 42},
            {"role": "assistant", "content": "answer", "tool_calls": [{"id": "call"}]},
            {"role": "assistant", "content": "answer", "audio": {"data": "private"}},
        ):
            value = response()
            value["choices"][0]["message"] = message
            cases.append(value)
        for value in cases:
            with self.subTest(value=value), self.assertRaises(LlamaCppProviderError):
                translate_response(value, parsed)

    def test_empty_tool_call_list_and_extra_reasoning_field_are_not_output(self):
        parsed, _ = native_request(request())
        raw = response()
        raw["choices"][0]["message"] |= {"tool_calls": [], "reasoning_content": "private"}
        result = translate_response(raw, parsed)
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])

    def test_invalid_request_shape_is_a_sanitized_error(self):
        for payload in (
            None,
            [],
            request() | {"input": ["private data"]},
            request() | {"model": {}},
        ):
            with self.subTest(payload=payload), self.assertRaises(LlamaCppProviderError) as caught:
                native_request(payload)
            self.assertNotIn("private", str(caught.exception))
