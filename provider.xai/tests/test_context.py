"""Preparation: reported capacity, explicit estimates and unchanged dispatch bytes."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from fixtures import MODEL, artifact, connection, context, raster, request, vision_request

from xai_provider import api
from xai_provider.context import ACCOUNTING_METHOD, prepare_model_request
from xai_provider.transport import XaiHttpTransportError


class Account:
    """Synthetic metadata replies shaped like xAI's model endpoints."""

    def __init__(self, *, context_length=500000, modalities=("text", "image")):
        self.context_length, self.modalities, self.paths = context_length, modalities, []

    def __call__(self, *, connection, path, payload=None, **_):
        self.paths.append(path)
        if payload is not None:
            raise AssertionError("preparation must not send content")
        if path.startswith("/models/"):
            value = {"id": path.rsplit("/", 1)[1], "object": "model", "owned_by": "xai"}
            if self.context_length is not None:
                value["context_length"] = self.context_length
            return value
        value = {"id": path.rsplit("/", 1)[1], "object": "model"}
        if self.modalities is not None:
            value["input_modalities"] = list(self.modalities)
        return value


def prepare(payload=None, *, account=None, **settings):
    account = Account() if account is None else account
    with patch.object(api, "request_json", side_effect=account):
        prepared = prepare_model_request(
            SimpleNamespace(payload=request() if payload is None else payload),
            context(connection(settings)),
        )
    return prepared, account


class PreparationTests(unittest.TestCase):
    def test_reported_capacity_and_an_explicitly_labelled_estimate(self):
        prepared, account = prepare()
        self.assertEqual(prepared.facts.context_window_tokens, 500000)
        self.assertIsNone(prepared.facts.model_revision)
        self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(prepared.measurement.method, ACCOUNTING_METHOD)
        body = native_request_bytes(prepared.native_request)
        self.assertGreaterEqual(prepared.measurement.input_tokens, len(body))
        prepared.measurement.require_request(body)
        self.assertEqual(account.paths, ["/models/" + MODEL])

    def test_unreported_capacity_stays_unknown_and_invalid_capacity_fails_closed(self):
        prepared, _ = prepare(account=Account(context_length=None))
        self.assertIsNone(prepared.facts.context_window_tokens)
        for value in (True, 0, "500000", 2**53):
            with self.subTest(value=value), self.assertRaises(api.XaiProviderError):
                prepare(account=Account(context_length=value))

    def test_metadata_failure_never_downgrades_to_a_guess(self):
        for failure in (XaiHttpTransportError("resource_unavailable"), api.XaiProviderError()):
            with (
                self.subTest(failure=failure),
                patch.object(api, "request_json", side_effect=failure),
                self.assertRaises(type(failure)),
            ):
                prepare_model_request(SimpleNamespace(payload=request()), context())

    def test_supported_images_are_kept_byte_for_byte_with_size_independent_reserves(self):
        small, account = prepare(vision_request(), image_token_estimate=100)
        image = vision_request()["input"][1]
        self.assertIn(image["data"], native_request_bytes(small.native_request).decode())
        self.assertEqual(account.paths, ["/models/" + MODEL, "/language-models/" + MODEL])
        larger, _ = prepare(vision_request(), image_token_estimate=300)
        self.assertEqual(larger.measurement.input_tokens - small.measurement.input_tokens, 200)
        big_image = raster("PNG", size=(64, 64))
        bigger, _ = prepare(vision_request(content=big_image), image_token_estimate=100)
        self.assertEqual(bigger.measurement.input_tokens, small.measurement.input_tokens)

    def test_text_only_account_metadata_selects_the_marked_text_alternative(self):
        prepared, _ = prepare(vision_request(), account=Account(modalities=("text",)))
        wire = native_request_bytes(prepared.native_request).decode()
        self.assertNotIn("input_image", wire)
        self.assertIn("[Image input unavailable for this model.]", wire)
        unknown, _ = prepare(vision_request(), account=Account(modalities=None))
        self.assertIn("input_image", native_request_bytes(unknown.native_request).decode())

    def test_image_only_input_is_never_replaced_by_an_empty_request(self):
        payload = request(" ")
        payload["input"].append(artifact())
        prepared, _ = prepare(payload, account=Account(modalities=("text",)))
        self.assertIn("input_image", native_request_bytes(prepared.native_request).decode())

    def test_exact_model_override_changes_only_the_reserve(self):
        first, _ = prepare(vision_request(), image_token_estimate=30)
        second, _ = prepare(
            vision_request(), image_token_estimate=30, image_token_estimates='{"' + MODEL + '":90}'
        )
        self.assertEqual(second.measurement.input_tokens - first.measurement.input_tokens, 60)
        self.assertEqual(first.native_request, second.native_request)

    def test_invalid_settings_fail_before_any_account_request(self):
        for settings in (
            {"base_url": "https://proxy.invalid/v1"},
            {"image_token_estimates": '{"model": 0}'},
            {"image_token_estimates": "[]"},
            {"image_token_estimate": True},
        ):
            with self.subTest(settings=settings), self.assertRaises(api.XaiProviderError):
                prepare(vision_request(), **settings)
        with patch.object(api, "request_json") as send, self.assertRaises(api.XaiProviderError):
            prepare_model_request(
                SimpleNamespace(payload=request()), context(connection({"base_url": "x"}))
            )
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
