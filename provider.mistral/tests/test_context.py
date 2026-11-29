"""Estimated accounting binds the complete unchanged native request."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from fixtures import CANONICAL, artifact, card, connection, context, request, tool_request

from mistral_provider import catalog
from mistral_provider import context as accounting
from mistral_provider.api import MistralProviderError
from mistral_provider.transport import MistralHttpTransportError

NOTICE = "[Image input unavailable for this model.]"


def prepare(payload=None, *, value=None, **settings):
    ctx = context(connection(**settings))
    with patch.object(catalog, "model_cards", return_value={CANONICAL: value or card()}) as cards:
        prepared = accounting.prepare_model_request(
            SimpleNamespace(payload=payload or request()), ctx
        )
    return prepared, cards


def with_image(text=("before", "after")):
    payload = request(text)
    payload["input"].append(artifact())
    return payload


class ContextTests(unittest.TestCase):
    def test_text_estimate_counts_every_request_byte_and_reports_the_card_window(self):
        prepared, cards = prepare()
        native = native_request_bytes(prepared.native_request)
        self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(prepared.measurement.input_tokens, len(native))
        self.assertEqual(prepared.measurement.method, accounting.METHOD)
        self.assertEqual(prepared.facts.context_window_tokens, 262144)
        self.assertIsNone(prepared.facts.model_revision)
        self.assertIsNone(prepared.image_fallback_digest)
        prepared.measurement.require_request(native)
        cards.assert_called_once()

    def test_image_bytes_stay_in_the_request_and_only_the_count_uses_a_reserve(self):
        payload = with_image()
        first, _ = prepare(payload, image_token_estimate=100)
        second, _ = prepare(payload, image_token_estimate=200)
        self.assertEqual(second.measurement.input_tokens - first.measurement.input_tokens, 100)
        self.assertEqual(first.native_request, second.native_request)
        self.assertIn(artifact()["data"], native_request_bytes(first.native_request).decode())

    def test_exact_model_override_changes_reserve_without_changing_payload(self):
        payload = with_image()
        first, _ = prepare(payload, image_token_estimate=30)
        second, _ = prepare(
            payload,
            image_token_estimate=30,
            image_token_estimates='{"mistral-small-latest":90}',
        )
        self.assertEqual(second.measurement.input_tokens - first.measurement.input_tokens, 60)
        self.assertEqual(first.native_request, second.native_request)

    def test_text_model_receives_an_explicit_text_alternative(self):
        prepared, _ = prepare(with_image(), value=card(vision=False))
        wire = native_request_bytes(prepared.native_request).decode()
        self.assertNotIn(artifact()["data"], wire)
        self.assertIn(NOTICE, wire)
        self.assertIn('"text":"after"', wire)
        self.assertIsNone(prepared.image_fallback_digest)

    def test_image_only_request_to_a_text_model_is_refused_before_dispatch(self):
        with self.assertRaises(MistralHttpTransportError) as raised:
            prepare(with_image(("   ",)), value=card(vision=False))
        self.assertEqual(raised.exception.failure_code, "request_rejected")

    def test_tool_rounds_require_live_function_calling(self):
        with self.assertRaises(MistralHttpTransportError) as raised:
            prepare(tool_request(), value=card(tools=False))
        self.assertEqual(raised.exception.failure_code, "resource_unavailable")
        prepared, _ = prepare(tool_request())
        self.assertEqual(prepared.native_request["tools"][0]["function"]["name"], "tool_0001")
        self.assertEqual(
            prepared.measurement.input_tokens, len(native_request_bytes(prepared.native_request))
        )

    def test_catalog_failures_never_become_an_unmeasured_dispatch(self):
        for failure in (
            MistralHttpTransportError("timeout"),
            MistralHttpTransportError("authentication_failed"),
            MistralProviderError(),
        ):
            with (
                self.subTest(failure=failure),
                patch.object(catalog, "model_cards", side_effect=failure),
                self.assertRaises(type(failure)),
            ):
                accounting.prepare_model_request(SimpleNamespace(payload=request()), context())
        with self.assertRaises(MistralHttpTransportError) as raised:
            prepare(value=card("other-model", aliases=()))
        self.assertEqual(raised.exception.failure_code, "resource_unavailable")

    def test_invalid_image_settings_fail_closed(self):
        for settings in ({"image_token_estimates": "[]"}, {"image_token_estimate": -1}):
            with self.subTest(settings=settings), self.assertRaises(MistralProviderError):
                prepare(with_image(), **settings)


if __name__ == "__main__":
    unittest.main()
