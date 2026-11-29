"""Native translation tests; no running LM Studio or external model calls."""

import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from fixtures import MODEL, artifact, request, response

from lmstudio_provider.api import PLUGIN_ID, PROVIDER_ID, LmStudioProviderError
from lmstudio_provider.protocol import (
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
                "messages": [{"role": "user", "content": payload["input"]}],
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

    def test_never_invents_limits_ttl_tools_or_a_load_request(self):
        payload = request()
        del payload["generation"]
        _, native = native_request(payload)
        for name in ("max_tokens", "max_completion_tokens", "ttl", "tools", "tool_choice"):
            self.assertNotIn(name, native)

    def test_observed_response_alias_never_replaces_the_requested_model(self):
        parsed, native = native_request(request())
        raw = response(model="publisher/model-key")
        with self.assertRaises(LmStudioProviderError):
            translate_response(raw, parsed)
        accepted = translate_response(
            raw, parsed, response_model_ids=frozenset({MODEL, "publisher/model-key"})
        )
        self.assertEqual(accepted["output"][0]["text"], "answer")
        self.assertEqual(native["model"], MODEL)
        for aliases in (frozenset({"publisher/model-key"}), {MODEL, "publisher/model-key"}):
            with self.subTest(aliases=aliases), self.assertRaises(LmStudioProviderError):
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
        texts = [part["text"] for part in reduced["messages"][0]["content"]]
        self.assertEqual(texts[:2], ["before", "after"])
        self.assertIn("Image input unavailable", texts[2])
        self.assertIsNone(without_images(native_request(request())[1]))

    def test_unsupported_media_or_corrupt_inline_image_fails_without_repair(self):
        for changed in (
            {"media_type": "application/pdf"},
            {"content_object_id": "0" * 64},
            {"encoding": "url", "data": "https://private.invalid/picture"},
        ):
            payload = request()
            payload["input"].insert(1, artifact() | changed)
            with self.subTest(changed=changed), self.assertRaises(LmStudioProviderError):
                native_request(payload)

    def test_tools_are_not_silently_accepted_as_plain_inference(self):
        for name in ("tool_definitions", "tool_exchange", "tool_definition_set_digest"):
            with self.subTest(name=name), self.assertRaises(LmStudioProviderError):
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
            with self.subTest(value=value), self.assertRaises(LmStudioProviderError):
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
            with self.subTest(payload=payload), self.assertRaises(LmStudioProviderError) as caught:
                native_request(payload)
            self.assertNotIn("private", str(caught.exception))
