"""Chat Completions translation; no OpenRouter account or network."""

import json
import unittest
from copy import deepcopy
from unittest.mock import Mock

from fixtures import CANONICAL, MODEL, PRIVATE, artifact, completion, request, vision_request

from openrouter_provider.api import (
    PLUGIN_ID,
    PROVIDER_ID,
    OpenRouterProviderError,
    require_settings,
)
from openrouter_provider.protocol import (
    native_request,
    parse_request,
    register_contracts,
    translate_response,
    without_images,
)
from openrouter_provider.transport import OpenRouterHttpTransportError

DEFAULTS = require_settings({})
ALIASES = frozenset({MODEL, CANONICAL})


def translate(raw, payload=None):
    parsed, _ = parse_request(payload or request())
    return translate_response(raw, parsed, response_model_ids=ALIASES)


class RequestTranslationTests(unittest.TestCase):
    def test_plain_request_is_exact_with_privacy_limits_and_no_compression(self):
        payload = request()
        before = deepcopy(payload)
        parsed, native = native_request(payload, DEFAULTS)
        self.assertEqual(payload, before)
        self.assertEqual(
            native,
            {
                "model": MODEL,
                "messages": [{"role": "user", "content": payload["input"]}],
                "stream": False,
                "plugins": [{"id": "context-compression", "enabled": False}],
                "max_completion_tokens": 73,
                "provider": {"data_collection": "deny", "zdr": True},
            },
        )
        self.assertEqual(parsed.payload["model"]["requested_model_id"], MODEL)

    def test_nothing_identifying_or_effectful_is_added(self):
        _, native = native_request(request(), DEFAULTS)
        for name in (
            "user",
            "session_id",
            "metadata",
            "trace",
            "models",
            "route",
            "transforms",
            "tools",
            "tool_choice",
            "response_format",
            "reasoning",
            "modalities",
            "stop",
            "temperature",
        ):
            self.assertNotIn(name, native)
        self.assertEqual([plugin["id"] for plugin in native["plugins"]], ["context-compression"])

    def test_output_limit_is_never_invented_and_relaxed_privacy_sends_no_provider_object(self):
        payload = request()
        del payload["generation"]
        relaxed = require_settings({"data_collection": "allow", "zero_data_retention": False})
        _, native = native_request(payload, relaxed)
        self.assertNotIn("max_completion_tokens", native)
        self.assertNotIn("max_tokens", native)
        self.assertNotIn("provider", native)

    def test_image_is_inline_ordered_and_carries_no_artifact_identity(self):
        payload = vision_request()
        image = payload["input"][1]
        parsed, native = native_request(payload, DEFAULTS)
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
        result = translate_response(completion(), parsed, response_model_ids=ALIASES)
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )

    def test_image_free_alternative_keeps_text_and_says_an_image_was_omitted(self):
        _, native = native_request(vision_request(), DEFAULTS)
        reduced = without_images(native)
        self.assertNotIn("image_url", json.dumps(reduced))
        texts = [part["text"] for part in reduced["messages"][0]["content"]]
        self.assertEqual(texts, ["before", "after", "[Image input unavailable for this model.]"])
        self.assertEqual(reduced["provider"], native["provider"])

    def test_unsupported_media_corrupt_images_tools_and_routers_fail_before_dispatch(self):
        cases = []
        for changed in (
            {"media_type": "application/pdf"},
            {"content_object_id": "0" * 64},
            {"encoding": "url", "data": "https://private.invalid/picture"},
        ):
            payload = request()
            payload["input"].insert(1, artifact() | changed)
            cases.append(payload)
        cases += [request() | {name: []} for name in ("tool_definitions", "tool_exchange")]
        cases += [
            request(model={"requested_model_id": model})
            for model in ("openrouter/auto", "@preset/x", "openai/gpt-4o:online")
        ]
        cases += [None, [], request(input=["private data"]), request(model={})]
        for payload in cases:
            with (
                self.subTest(payload=payload),
                self.assertRaises(OpenRouterProviderError) as caught,
            ):
                parse_request(payload)
            self.assertNotIn("private", str(caught.exception))

    def test_registration_declares_codecs_without_static_model_compatibility(self):
        context = Mock()
        register_contracts(context)
        self.assertEqual(
            {
                call.kwargs["contract_id"]
                for call in context.declare_provider_contract.call_args_list
            },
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


class ResponseTranslationTests(unittest.TestCase):
    def test_complete_text_and_trace(self):
        result = translate(completion())
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(result["usage"], {})
        self.assertEqual(result["provider_trace"]["provider_id"], PROVIDER_ID)
        self.assertEqual(result["provider_trace"]["provider_plugin_id"], PLUGIN_ID)
        self.assertEqual(result["provider_trace"]["request_schema"], "model.infer.request.v1")

    def test_card_aliases_may_name_the_response_but_never_another_model(self):
        self.assertEqual(translate(completion(model=CANONICAL))["stop_reason"], "complete")
        for model in ("example-author/another-model", "", None):
            with self.subTest(model=model), self.assertRaises(OpenRouterProviderError):
                translate(completion(model=model))
        parsed, _ = parse_request(request())
        for aliases in ({MODEL}, frozenset({CANONICAL})):
            with self.subTest(aliases=aliases), self.assertRaises(OpenRouterProviderError):
                translate_response(completion(), parsed, response_model_ids=aliases)

    def test_length_filter_and_refusal_are_explicit_and_withhold_prose(self):
        limited = translate(completion("partial", "length"))
        self.assertEqual(limited["stop_reason"], "max_output_tokens")
        self.assertEqual(limited["output"][0]["text"], "partial")
        empty = translate(completion(None, "length"))
        self.assertEqual(
            (empty["stop_reason"], empty["output"][0]["text"]), ("max_output_tokens", "")
        )
        filtered = translate(completion(PRIVATE, "content_filter"))
        self.assertEqual(
            (filtered["stop_reason"], filtered["output"][0]["text"]), ("provider_stopped", "")
        )
        refused = translate(completion(PRIVATE, refusal="private reason"))
        self.assertEqual(
            (refused["stop_reason"], refused["output"][0]["text"]), ("provider_stopped", "")
        )

    def test_reasoning_stays_inside_the_adapter_and_text_parts_join(self):
        raw = completion(
            "final",
            reasoning=PRIVATE,
            reasoning_details=[{"type": "reasoning.text", "text": PRIVATE}],
        )
        self.assertNotIn(PRIVATE, repr(translate(raw)))
        parts = completion([{"type": "text", "text": "fin"}, {"type": "text", "text": "al"}])
        self.assertEqual(translate(parts)["output"][0]["text"], "final")

    def test_errors_reported_inside_a_200_response_keep_only_their_numeric_class(self):
        top = {"error": {"code": 429, "message": PRIVATE}}
        choice = completion(None, "error")
        choice["choices"][0]["error"] = {"code": 502, "message": PRIVATE}
        for raw, expected in ((top, "rate_or_quota_limited"), (choice, "provider_unavailable")):
            with (
                self.subTest(expected=expected),
                self.assertRaises(OpenRouterHttpTransportError) as raised,
            ):
                translate(raw)
            self.assertEqual(raised.exception.failure_code, expected)
            self.assertNotIn(PRIVATE, str(raised.exception))

    def test_malformed_or_unsupported_responses_never_become_success(self):
        cases = [
            {},
            [],
            completion() | {"choices": []},
            completion() | {"choices": completion()["choices"] * 2},
            completion("", "stop"),
            completion(None, "stop"),
            completion("partial", None),
            completion("partial", "error"),
            completion("text", "tool_calls"),
            completion(42),
            completion([{"type": "image_url", "image_url": {"url": "data:,"}}]),
            completion("text", tool_calls=[{"id": "call", "type": "function"}]),
            completion("text", images=[{"image_url": {"url": "data:,"}}]),
            completion("text", audio={"data": PRIVATE}),
            completion("text", annotations=[{"type": "url_citation"}]),
            completion("text", refusal=7),
        ]
        wrong_role = completion()
        wrong_role["choices"][0]["message"]["role"] = "user"
        wrong_index = completion()
        wrong_index["choices"][0]["index"] = 1
        cases += [wrong_role, wrong_index]
        for raw in cases:
            with self.subTest(raw=repr(raw)[:60]), self.assertRaises(OpenRouterProviderError):
                translate(raw)


if __name__ == "__main__":
    unittest.main()
