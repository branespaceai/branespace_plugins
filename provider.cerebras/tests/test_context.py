"""Estimate-only preparation binds the exact native request; no Cerebras request is made."""

import base64
import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from fixtures import (
    MODEL,
    VISION_MODEL,
    artifact,
    card,
    connection,
    context,
    models,
    reply,
    request,
)

from cerebras_provider import api, catalog
from cerebras_provider import context as accounting
from cerebras_provider.api import CerebrasProviderError
from cerebras_provider.transport import CerebrasHttpTransportError


def prepare(payload=None, *, listed=None, **settings):
    payload = request() if payload is None else payload
    model = payload["model"]["requested_model_id"]
    listed = models(card(model)) if listed is None else listed
    with patch.object(
        api, "run_cerebras_http_transport_process", return_value=reply(listed)
    ) as send:
        prepared = accounting.prepare_model_request(
            SimpleNamespace(payload=payload), context(connection(**settings))
        )
    return prepared, send


class ContextTests(unittest.TestCase):
    def test_text_estimate_is_native_byte_size_and_capacity_stays_unreported(self):
        prepared, send = prepare()
        self.assertEqual(send.call_count, 1)
        self.assertEqual(send.call_args.args[0].get_method(), "GET")
        native = native_request_bytes(prepared.native_request)
        self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(prepared.measurement.input_tokens, len(native))
        self.assertEqual(prepared.measurement.method, accounting.ACCOUNTING_METHOD)
        # The authenticated list reports no window: Core's fallback or override applies.
        self.assertEqual(prepared.facts.revision, "unreported")
        self.assertIsNone(prepared.facts.context_window_tokens)
        self.assertIsNone(prepared.facts.output_token_limit)
        self.assertIsNone(prepared.facts.model_revision)
        prepared.measurement.require_request(native)
        prepared.require_core_request(request())

    def test_undocumented_list_fields_never_become_capacity(self):
        listed = models(card(MODEL, context_window=131072, limits={"max_context_length": 131072}))
        prepared, _ = prepare(listed=listed)
        self.assertEqual(prepared.facts.revision, "unreported")
        self.assertIsNone(prepared.facts.context_window_tokens)

    def test_image_bytes_stay_in_the_request_and_only_the_reserve_is_counted(self):
        payload = request(model=VISION_MODEL)
        image = artifact()
        payload["input"].append(image)
        first, _ = prepare(payload)
        second, _ = prepare(payload, image_token_estimate=3000)
        override, _ = prepare(payload, image_token_estimates=json.dumps({VISION_MODEL: 50}))
        self.assertIn(image["data"], native_request_bytes(first.native_request).decode())
        self.assertEqual(
            second.measurement.input_tokens - first.measurement.input_tokens, 3000 - 2304
        )
        self.assertEqual(
            first.measurement.input_tokens - override.measurement.input_tokens, 2304 - 50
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
        with self.assertRaises(CerebrasHttpTransportError) as raised:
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
            with self.subTest(settings=settings), self.assertRaises(CerebrasProviderError):
                prepare(payload, **settings)
        with self.assertRaises(CerebrasProviderError):
            prepare(base_url="https://proxy.invalid")
        for failure in ("timeout", "transport_failed"):
            with (
                self.subTest(failure=failure),
                patch.object(
                    catalog, "request_json", side_effect=CerebrasHttpTransportError(failure)
                ),
                self.assertRaises(CerebrasHttpTransportError) as raised,
            ):
                accounting.prepare_model_request(SimpleNamespace(payload=request()), context())
            # Nothing was sent: a definite pre-dispatch failure, never uncertain.
            self.assertEqual(raised.exception.failure_code, "provider_unavailable")

    def test_webp_and_gif_are_refused_before_any_read(self):
        for media_type in ("image/webp", "image/gif"):
            payload = request(model=VISION_MODEL)
            payload["input"].append(artifact(media_type))
            with (
                self.subTest(media_type=media_type),
                patch.object(api, "run_cerebras_http_transport_process") as send,
                self.assertRaises(CerebrasProviderError),
            ):
                accounting.prepare_model_request(SimpleNamespace(payload=payload), context())
            send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
