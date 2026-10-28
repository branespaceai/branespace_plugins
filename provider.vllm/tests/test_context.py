import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from test_protocol import MODEL, artifact, request

from vllm_provider import context as accounting
from vllm_provider.api import VllmProviderError
from vllm_provider.transport import VllmHttpTransportError


def invocation(**settings):
    return SimpleNamespace(
        require_default_connection=Mock(return_value=SimpleNamespace(settings=settings))
    )


class ContextTests(unittest.TestCase):
    def prepare(self, payload=None, *, card=None, count=None, **settings):
        with (
            patch.object(accounting, "require_model", return_value=card or {"id": MODEL}),
            patch.object(accounting, "request_json", return_value=count or {"count": 123}),
        ):
            return accounting.prepare_model_request(
                SimpleNamespace(payload=payload or request()), invocation(**settings)
            )

    def test_plain_chat_uses_native_counter_and_preserves_unknown_capacity(self):
        result = self.prepare()
        self.assertEqual(result.measurement.input_tokens, 123)
        self.assertEqual(result.measurement.kind, TokenCountKind.MEASURED)
        self.assertIsNone(result.facts.context_window_tokens)
        self.assertIsNone(result.facts.model_revision)
        self.assertNotIn("truncate_prompt_tokens", result.native_request)
        result.measurement.require_request(native_request_bytes(result.native_request))

    def test_server_allocation_bounds_counting_and_does_not_inherit_lora_parent(self):
        result = self.prepare(
            card={"id": MODEL, "max_model_len": 32768}, count={"count": 17, "max_model_len": 8192}
        )
        self.assertEqual(result.facts.context_window_tokens, 8192)
        unknown = self.prepare(card={"id": MODEL, "parent": "other"}, count={"count": 17})
        self.assertIsNone(unknown.facts.context_window_tokens)

    def test_image_payload_is_unchanged_and_accounting_explicitly_estimated(self):
        payload = request()
        image = artifact()
        payload["input"].append(image)
        first = self.prepare(payload, image_token_estimate=100)
        second = self.prepare(payload, image_token_estimate=200)
        self.assertEqual(first.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(second.measurement.input_tokens - first.measurement.input_tokens, 100)
        self.assertIn(image["data"], native_request_bytes(first.native_request).decode())

    def test_native_count_failure_or_invalid_reply_never_downgrades(self):
        for failure in (VllmHttpTransportError("timeout"), VllmProviderError()):
            with (
                patch.object(accounting, "require_model", return_value={"id": MODEL}),
                patch.object(accounting, "request_json", side_effect=failure),
                self.assertRaises(type(failure)),
            ):
                accounting.prepare_model_request(SimpleNamespace(payload=request()), invocation())
        for count in ({"count": True}, {"count": -1}, {"count": 1, "max_model_len": "8192"}):
            with self.assertRaises(VllmProviderError):
                self.prepare(count=count)

    def test_estimate_mode_does_not_call_counter_or_claim_native_precision(self):
        with (
            patch.object(
                accounting, "require_model", return_value={"id": MODEL, "max_model_len": 4096}
            ),
            patch.object(accounting, "request_json") as count,
        ):
            result = accounting.prepare_model_request(
                SimpleNamespace(payload=request()), invocation(native_token_counting=False)
            )
        count.assert_not_called()
        self.assertEqual(result.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(result.facts.context_window_tokens, 4096)

    def test_exact_model_override_changes_reserve_without_changing_payload(self):
        payload = request()
        payload["input"].append(artifact())
        first = self.prepare(payload, native_token_counting=False, image_token_estimate=30)
        second = self.prepare(
            payload,
            native_token_counting=False,
            image_token_estimate=30,
            image_token_estimates='{"' + MODEL + '":90}',
        )
        self.assertEqual(second.measurement.input_tokens - first.measurement.input_tokens, 60)
        self.assertEqual(first.native_request, second.native_request)
