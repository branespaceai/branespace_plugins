"""Native translation tests; no running vLLM or external model calls."""

import base64
import hashlib
import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from vllm_provider.api import PLUGIN_ID, PROVIDER_ID, VllmProviderError
from vllm_provider.protocol import native_request, register_contracts, translate_response

MODEL = "organization/unlisted-vision-model:custom"


def request():
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": "before"}, {"type": "text", "text": "after"}],
        "model": {"requested_model_id": MODEL},
        "generation": {"max_output_tokens": 73},
    }


def response(text="answer", reason="stop"):
    return {
        "model": MODEL,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": text},
                "finish_reason": reason,
            }
        ],
    }


def artifact():
    # Fixed valid one-pixel PNG. Contract validation proves the content hash;
    # the model provider receives the exact admitted bytes without local reads.
    content = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aGt8AAAAASUVORK5CYII="
    )
    return {
        "type": "artifact",
        "artifact_id": "11111111-1111-4111-8111-111111111111",
        "artifact_version_id": "22222222-2222-4222-8222-222222222222",
        "content_object_id": hashlib.sha256(content).hexdigest(),
        "display_name": "private-local-name.png",
        "media_type": "image/png",
        "size_bytes": len(content),
        "encoding": "base64",
        "data": base64.b64encode(content).decode(),
    }


class ProtocolTests(unittest.TestCase):
    def test_plain_request_preserves_unknown_model_order_and_explicit_output_budget(self):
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
                "max_completion_tokens": 73,
            },
        )
        result = translate_response(response(), parsed)
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertEqual(result["provider_trace"]["provider_id"], PROVIDER_ID)
        self.assertEqual(result["provider_trace"]["provider_plugin_id"], PLUGIN_ID)
        self.assertEqual(result["provider_trace"]["request_schema"], "model.infer.request.v1")

    def test_does_not_invent_output_limit_or_request_native_truncation(self):
        payload = request()
        del payload["generation"]
        _, native = native_request(payload)
        self.assertNotIn("max_completion_tokens", native)
        self.assertNotIn("truncate_prompt_tokens", native)

    def test_observed_response_alias_never_replaces_the_requested_model(self):
        parsed, native = native_request(request())
        raw = response() | {"model": "first-advertised-alias"}
        with self.assertRaises(VllmProviderError):
            translate_response(raw, parsed)
        accepted = translate_response(
            raw, parsed, response_model_ids=frozenset({MODEL, "first-advertised-alias"})
        )
        self.assertEqual(accepted["output"][0]["text"], "answer")
        self.assertEqual(native["model"], MODEL)
        self.assertEqual(parsed.payload["model"]["requested_model_id"], MODEL)
        for aliases in (frozenset({"first-advertised-alias"}), {MODEL, "first-advertised-alias"}):
            with self.subTest(aliases=aliases), self.assertRaises(VllmProviderError):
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
            {
                "type": "image_url",
                "image_url": {"url": "data:image/png;base64," + image["data"]},
            },
        )
        self.assertEqual(content[2], {"type": "text", "text": "after"})
        wire = json.dumps(native)
        for hidden in (image["artifact_id"], image["display_name"], "detail", "file://"):
            self.assertNotIn(hidden, wire)
        result = translate_response(response(), parsed)
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )

    def test_unsupported_media_or_corrupt_inline_image_fails_without_repair(self):
        for changed in (
            {"media_type": "application/pdf"},
            {"content_object_id": "0" * 64},
            {"encoding": "url", "data": "https://private.invalid/picture"},
        ):
            payload = request()
            payload["input"].insert(1, artifact() | changed)
            with self.subTest(changed=changed), self.assertRaises(VllmProviderError):
                native_request(payload)

    def test_tools_are_not_silently_accepted_as_plain_inference(self):
        for name in ("tool_definitions", "tool_exchange", "tool_definition_set_digest"):
            with self.subTest(name=name), self.assertRaises(VllmProviderError):
                native_request(request() | {name: []})

    def test_registration_has_no_model_name_or_tool_compatibility_claim(self):
        context = Mock()
        register_contracts(context)
        contracts = {
            call.kwargs["contract_id"] for call in context.declare_provider_contract.call_args_list
        }
        self.assertEqual(
            contracts, {"model.infer.v1", "model.infer.contextual.v1", "model.infer.structured.v1"}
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
            response() | {"model": "another-served-model"},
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
            with self.subTest(value=value), self.assertRaises(VllmProviderError):
                translate_response(value, parsed)

    def test_invalid_request_shape_is_a_sanitized_error(self):
        for payload in (
            None,
            [],
            request() | {"input": ["private data"]},
            request() | {"model": {}},
        ):
            with self.subTest(payload=payload), self.assertRaises(VllmProviderError) as caught:
                native_request(payload)
            self.assertNotIn("private", str(caught.exception))
