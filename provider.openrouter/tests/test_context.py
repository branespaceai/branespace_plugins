"""Context preparation is estimated, image-aware and bound to the native request."""

import json
import unittest
from types import SimpleNamespace

from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from fixtures import (
    CANONICAL,
    MODEL,
    MODEL_URL,
    card,
    connection,
    context,
    fake_transport,
    request,
    text_only_card,
    vision_request,
)

from openrouter_provider import api
from openrouter_provider.api import OpenRouterProviderError
from openrouter_provider.context import ACCOUNTING_METHOD, prepare_model_request
from openrouter_provider.transport import OpenRouterHttpTransportError


def prepare(payload=None, *, model_card=None, effort=None, **settings):
    ctx = context(connection(**settings))
    if effort is not None:
        ctx.model_reasoning_effort = effort
    answer = {"data": card() if model_card is None else model_card}
    with fake_transport({MODEL_URL: answer}) as fake:
        result = prepare_model_request(SimpleNamespace(payload=payload or request()), ctx)
    return result, fake


class PreparationTests(unittest.TestCase):
    def test_preparation_reads_one_card_and_never_runs_the_model(self):
        prepared, fake = prepare()
        self.assertEqual(fake.urls(), [MODEL_URL])
        self.assertNotIn(api.CHAT_URL, fake.urls())
        self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(prepared.measurement.method, ACCOUNTING_METHOD)
        native = prepared.native_request
        self.assertEqual(prepared.measurement.input_tokens, len(native_request_bytes(native)))
        self.assertEqual(prepared.facts.context_window_tokens, 131072)
        self.assertEqual(prepared.facts.model_revision, CANONICAL)
        self.assertIsNone(prepared.facts.output_token_limit)
        self.assertEqual(native["provider"], {"data_collection": "deny", "zdr": True})
        self.assertEqual(native["plugins"], [{"id": "context-compression", "enabled": False}])
        prepared.measurement.require_request(native_request_bytes(native))

    def test_image_reserve_is_explicit_and_bytes_stay_in_the_request(self):
        payload = vision_request()
        image = payload["input"][1]
        first, _ = prepare(payload, image_token_estimate=100)
        second, _ = prepare(payload, image_token_estimate=200)
        self.assertEqual(second.measurement.input_tokens - first.measurement.input_tokens, 100)
        self.assertIn(image["data"], native_request_bytes(first.native_request).decode())
        override, _ = prepare(
            payload,
            image_token_estimate=100,
            image_token_estimates=json.dumps({MODEL: 160}),
        )
        self.assertEqual(override.measurement.input_tokens - first.measurement.input_tokens, 60)
        self.assertEqual(override.native_request, first.native_request)

    def test_invalid_reserve_overrides_fail_closed_only_when_images_are_counted(self):
        for overrides in ("[]", '{"m": 0}', '{"m": true}', '{"": 5}', "{"):
            with self.subTest(overrides=overrides), self.assertRaises(OpenRouterProviderError):
                prepare(vision_request(), image_token_estimates=overrides)
        prepared, _ = prepare(request(), image_token_estimates="[]")
        self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)

    def test_text_only_card_selects_the_text_alternative_before_any_disclosure(self):
        payload = vision_request()
        prepared, _ = prepare(payload, model_card=text_only_card())
        wire = native_request_bytes(prepared.native_request).decode()
        self.assertNotIn(payload["input"][1]["data"], wire)
        self.assertNotIn("image_url", wire)
        self.assertIn("[Image input unavailable for this model.]", wire)
        self.assertIsNone(prepared.image_fallback_digest)

    def test_request_with_no_real_text_besides_an_image_is_refused_for_a_text_model(self):
        payload = request(input=[{"type": "text", "text": "  "}, vision_request()["input"][1]])
        with self.assertRaises(OpenRouterHttpTransportError) as raised:
            prepare(payload, model_card=text_only_card())
        self.assertEqual(raised.exception.failure_code, "request_rejected")

    def test_router_card_is_refused_and_invalid_settings_read_nothing(self):
        router = card(architecture=card()["architecture"] | {"tokenizer": "Router"})
        with self.assertRaises(OpenRouterHttpTransportError):
            prepare(model_card=router)
        with fake_transport({}) as fake, self.assertRaises(OpenRouterProviderError):
            prepare_model_request(
                SimpleNamespace(payload=request()),
                context(connection(base_url="https://x.invalid")),
            )
        self.assertEqual(fake.calls, [])

    def test_reasoning_effort_needs_the_exact_listed_level(self):
        prepared, _ = prepare(reasoning_effort="high")
        self.assertEqual(prepared.native_request["reasoning"], {"effort": "high"})
        unlisted, _ = prepare(reasoning_effort="max")
        self.assertNotIn("reasoning", unlisted.native_request)
        profile, _ = prepare(reasoning_effort="high", effort="low")
        self.assertEqual(profile.native_request["reasoning"], {"effort": "low"})
        inherited, _ = prepare()
        self.assertNotIn("reasoning", inherited.native_request)


if __name__ == "__main__":
    unittest.main()
