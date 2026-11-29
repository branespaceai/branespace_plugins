import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from fixtures import MODEL, TEXT_MODEL, artifact, catalog, invocation, llm, request

from lmstudio_provider import catalog as discovery
from lmstudio_provider import context as accounting
from lmstudio_provider.api import LmStudioProviderError
from lmstudio_provider.transport import LmStudioHttpTransportError


class ContextTests(unittest.TestCase):
    def prepare(self, payload=None, *, rows=None, **settings):
        with patch.object(discovery, "request_json", return_value=rows or catalog()) as send:
            result = accounting.prepare_model_request(
                SimpleNamespace(payload=payload or request()), invocation(**settings)
            )
        self.assertEqual([call.kwargs["path"] for call in send.call_args_list], ["api/v1/models"])
        return result

    def test_plain_text_is_an_explicit_estimate_bound_to_the_loaded_allocation(self):
        result = self.prepare()
        self.assertEqual(result.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(result.measurement.method, "lmstudio.native-json.image-reserve.v1")
        body = native_request_bytes(result.native_request)
        self.assertEqual(result.measurement.input_tokens, len(body))
        self.assertEqual(result.facts.runtime_context_tokens, 8192)
        self.assertEqual(result.facts.context_window_tokens, 32768)
        self.assertTrue(result.facts.requires_runtime_allocation)
        self.assertIsNone(result.facts.model_revision)
        result.measurement.require_request(body)

    def test_unknown_maximum_stays_unknown_and_allocation_still_binds(self):
        result = self.prepare(rows={"models": [llm(maximum=None, context_length=4096)]})
        self.assertIsNone(result.facts.context_window_tokens)
        self.assertEqual(result.facts.runtime_context_tokens, 4096)

    def test_image_bytes_stay_in_the_request_and_only_the_reserve_changes(self):
        payload = request()
        image = artifact()
        payload["input"].append(image)
        first = self.prepare(payload, image_token_estimate=100)
        second = self.prepare(payload, image_token_estimate=200)
        self.assertEqual(second.measurement.input_tokens - first.measurement.input_tokens, 100)
        self.assertIn(image["data"], native_request_bytes(first.native_request).decode())
        self.assertIsNotNone(first.image_fallback_digest)

    def test_exact_model_override_changes_reserve_without_changing_payload(self):
        payload = request()
        payload["input"].append(artifact())
        first = self.prepare(payload, image_token_estimate=30)
        second = self.prepare(
            payload, image_token_estimate=30, image_token_estimates='{"' + MODEL + '":90}'
        )
        self.assertEqual(second.measurement.input_tokens - first.measurement.input_tokens, 60)
        self.assertEqual(first.native_request, second.native_request)

    def test_model_without_reported_vision_is_prepared_with_text_and_a_notice(self):
        payload = request() | {"model": {"requested_model_id": TEXT_MODEL}}
        image = artifact()
        payload["input"].append(image)
        result = self.prepare(payload)
        wire = native_request_bytes(result.native_request).decode()
        self.assertNotIn(image["data"], wire)
        self.assertIn("Image input unavailable for this model.", wire)
        self.assertIsNone(result.image_fallback_digest)

    def test_unloaded_model_fails_before_any_estimate_or_content_request(self):
        rows = {"models": [llm(instances=())]}
        with (
            patch.object(discovery, "request_json", return_value=rows) as send,
            self.assertRaises(LmStudioHttpTransportError) as caught,
        ):
            accounting.prepare_model_request(SimpleNamespace(payload=request()), invocation())
        self.assertEqual(caught.exception.failure_code, "resource_unavailable")
        send.assert_called_once()

    def test_invalid_reserve_settings_fail_closed(self):
        for settings in (
            {"image_token_estimate": 0},
            {"image_token_estimate": True},
            {"image_token_estimates": "[]"},
            {"image_token_estimates": '{"' + MODEL + '":0}'},
            {"image_token_estimates": "{"},
        ):
            payload = request()
            payload["input"].append(artifact())
            with self.subTest(settings=settings), self.assertRaises(LmStudioProviderError):
                self.prepare(payload, **settings)
