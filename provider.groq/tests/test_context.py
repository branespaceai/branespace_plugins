"""Estimate-only preparation binds the exact native request; no Groq request is made."""

import base64
import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from fixtures import MODEL, VISION_MODEL, artifact, card, connection, context, models, request

from groq_provider import api, catalog
from groq_provider import context as accounting
from groq_provider.api import GroqProviderError
from groq_provider.transport import GroqHttpTransportError


def prepare(payload=None, *, listed=None, **settings):
    payload = request() if payload is None else payload
    model = payload["model"]["requested_model_id"]
    listed = models(card(model)) if listed is None else listed
    with patch.object(
        api, "run_groq_http_transport_process", return_value=json.dumps(listed).encode()
    ) as send:
        prepared = accounting.prepare_model_request(
            SimpleNamespace(payload=payload), context(connection(**settings))
        )
    return prepared, send


class ContextTests(unittest.TestCase):
    def test_text_estimate_is_native_byte_size_with_reported_capacity(self):
        prepared, send = prepare()
        self.assertEqual(send.call_count, 1)
        self.assertEqual(send.call_args.args[0].get_method(), "GET")
        native = native_request_bytes(prepared.native_request)
        self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(prepared.measurement.input_tokens, len(native))
        self.assertEqual(prepared.measurement.method, accounting.ACCOUNTING_METHOD)
        self.assertEqual(prepared.facts.context_window_tokens, 131072)
        self.assertEqual(prepared.facts.output_token_limit, 32768)
        self.assertIsNone(prepared.facts.model_revision)
        prepared.measurement.require_request(native)
        prepared.require_core_request(request())

    def test_unreported_capacity_stays_unknown(self):
        prepared, _ = prepare(
            listed=models(card(MODEL, context_window=None, max_completion_tokens=None))
        )
        self.assertIsNone(prepared.facts.context_window_tokens)
        self.assertIsNone(prepared.facts.output_token_limit)

    def test_image_bytes_stay_in_the_request_and_only_the_reserve_is_counted(self):
        payload = request(model=VISION_MODEL)
        image = artifact()
        payload["input"].append(image)
        first, _ = prepare(payload)
        second, _ = prepare(payload, image_token_estimate=3000)
        override, _ = prepare(payload, image_token_estimates=json.dumps({VISION_MODEL: 50}))
        self.assertIn(image["data"], native_request_bytes(first.native_request).decode())
        self.assertEqual(
            second.measurement.input_tokens - first.measurement.input_tokens, 3000 - 2048
        )
        self.assertEqual(
            first.measurement.input_tokens - override.measurement.input_tokens, 2048 - 50
        )
        self.assertEqual(first.native_request, second.native_request)
        # Encoded image size is transport bytes, not image tokens.
        content = b"synthetic-image-bytes" * 2000
        large = artifact() | {
            "content_object_id": hashlib.sha256(content).hexdigest(),
            "size_bytes": len(content),
            "data": base64.b64encode(content).decode(),
        }
        bigger = request(model=VISION_MODEL)
        bigger["input"].append(large)
        heavy, _ = prepare(bigger)
        self.assertEqual(heavy.measurement.input_tokens, first.measurement.input_tokens)
        self.assertGreater(
            len(native_request_bytes(heavy.native_request)),
            len(native_request_bytes(first.native_request)) + 40000,
        )

    def test_missing_model_invalid_settings_and_transport_failures_never_downgrade(self):
        with self.assertRaises(GroqHttpTransportError) as raised:
            prepare(listed=models(card("other")))
        self.assertEqual(raised.exception.failure_code, "resource_unavailable")
        payload = request(model=VISION_MODEL)
        payload["input"].append(artifact())
        for settings in (
            {"image_token_estimate": 0},
            {"image_token_estimate": True},
            {"image_token_estimates": "[]"},
            {"image_token_estimates": '{"a":1,"a":2}'},
            {"image_token_estimates": json.dumps({VISION_MODEL: -1})},
        ):
            with self.subTest(settings=settings), self.assertRaises(GroqProviderError):
                prepare(payload, **settings)
        with self.assertRaises(GroqProviderError):
            prepare(base_url="https://proxy.invalid")
        with (
            patch.object(catalog, "request_json", side_effect=GroqHttpTransportError("timeout")),
            self.assertRaises(GroqHttpTransportError),
        ):
            accounting.prepare_model_request(SimpleNamespace(payload=request()), context())


if __name__ == "__main__":
    unittest.main()
