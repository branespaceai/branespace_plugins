"""Preparation reads the served model's facts and binds an explicit estimate."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from fixtures import MODEL, artifact, card, invocation, models, reads, request, server, text_server

from llamacpp_provider import api
from llamacpp_provider import catalog as discovery
from llamacpp_provider import context as accounting
from llamacpp_provider.api import LlamaCppProviderError
from llamacpp_provider.transport import LlamaCppHttpTransportError


class ContextTests(unittest.TestCase):
    def prepare(self, payload=None, *, state=None, **settings):
        with (
            patch.object(discovery, "request_json", side_effect=reads(state or server())) as send,
            patch.object(api, "run_llamacpp_http_transport_process") as content,
        ):
            result = accounting.prepare_model_request(
                SimpleNamespace(payload=payload or request()), invocation(**settings)
            )
        # Preparation reads metadata only: no content route, no token counter.
        self.assertEqual(
            [call.kwargs["path"] for call in send.call_args_list], ["v1/models", "props"]
        )
        content.assert_not_called()
        return result

    def test_plain_text_is_an_explicit_estimate_bound_to_the_served_allocation(self):
        result = self.prepare()
        self.assertEqual(result.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(result.measurement.method, "llamacpp.native-json.image-reserve.v1")
        body = native_request_bytes(result.native_request)
        self.assertEqual(result.measurement.input_tokens, len(body))
        self.assertEqual(result.facts.runtime_context_tokens, 8192)
        self.assertEqual(result.facts.context_window_tokens, 32768)
        self.assertTrue(result.facts.requires_runtime_allocation)
        self.assertIsNone(result.facts.model_revision)
        result.measurement.require_request(body)

    def test_unknown_training_context_stays_unknown_and_allocation_still_binds(self):
        loading = card() | {"meta": None}
        result = self.prepare(state=server(**{"v1/models": models(loading)}))
        self.assertIsNone(result.facts.context_window_tokens)
        self.assertEqual(result.facts.runtime_context_tokens, 8192)

    def test_image_bytes_stay_in_the_request_and_only_the_reserve_changes(self):
        payload = request()
        image = artifact()
        payload["input"].append(image)
        first = self.prepare(payload, image_token_estimate=100)
        second = self.prepare(payload, image_token_estimate=200)
        self.assertEqual(second.measurement.input_tokens - first.measurement.input_tokens, 100)
        self.assertIn(image["data"], native_request_bytes(first.native_request).decode())
        self.assertIsNotNone(first.image_fallback_digest)
        self.assertEqual(accounting.DEFAULT_IMAGE_TOKEN_ESTIMATE, 4096)

    def test_exact_model_override_changes_reserve_without_changing_payload(self):
        payload = request()
        payload["input"].append(artifact())
        first = self.prepare(payload, image_token_estimate=30)
        second = self.prepare(
            payload, image_token_estimate=30, image_token_estimates='{"' + MODEL + '":90}'
        )
        self.assertEqual(second.measurement.input_tokens - first.measurement.input_tokens, 60)
        self.assertEqual(first.native_request, second.native_request)

    def test_model_without_image_input_is_prepared_with_text_and_a_notice(self):
        payload = request()
        image = artifact()
        payload["input"].append(image)
        result = self.prepare(payload, state=text_server())
        wire = native_request_bytes(result.native_request).decode()
        self.assertNotIn(image["data"], wire)
        self.assertIn("Image input unavailable for this model.", wire)
        self.assertEqual(
            result.native_request["messages"][0]["content"],
            "before\n\nafter\n\n[Image input unavailable for this model.]",
        )
        self.assertIsNone(result.image_fallback_digest)

    def test_unserved_model_fails_before_any_estimate_or_content_request(self):
        for state in (
            server(**{"v1/models": models(card("other-model"))}),
            server(**{"v1/models": models(card() | {"status": {"value": "loaded"}})}),
        ):
            with (
                self.subTest(state=state),
                patch.object(discovery, "request_json", side_effect=reads(state)),
                patch.object(api, "run_llamacpp_http_transport_process") as content,
                self.assertRaises(LlamaCppHttpTransportError) as caught,
            ):
                accounting.prepare_model_request(SimpleNamespace(payload=request()), invocation())
            self.assertEqual(caught.exception.failure_code, "resource_unavailable")
            content.assert_not_called()

    def test_closed_server_during_preparation_is_provider_unavailable(self):
        with (
            patch.object(
                api,
                "run_llamacpp_http_transport_process",
                side_effect=LlamaCppHttpTransportError("transport_failed"),
            ),
            self.assertRaises(LlamaCppHttpTransportError) as caught,
        ):
            accounting.prepare_model_request(SimpleNamespace(payload=request()), invocation())
        self.assertEqual(caught.exception.failure_code, "provider_unavailable")

    def test_invalid_reserve_settings_fail_closed(self):
        for settings in (
            {"image_token_estimate": 0},
            {"image_token_estimate": True},
            {"image_token_estimates": "[]"},
            {"image_token_estimates": '{"' + MODEL + '":0}'},
            {"image_token_estimates": '{"a":1,"a":2}'},
            {"image_token_estimates": "{"},
        ):
            payload = request()
            payload["input"].append(artifact())
            with self.subTest(settings=settings), self.assertRaises(LlamaCppProviderError):
                self.prepare(payload, **settings)


if __name__ == "__main__":
    unittest.main()
