"""Estimate-only preparation binds the exact native request; no Together request is made."""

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
    request,
    transport_answer,
)

from together_provider import api, catalog
from together_provider import context as accounting
from together_provider.api import TogetherProviderError
from together_provider.transport import TogetherHttpTransportError


def prepare(payload=None, *, listed=None, **settings):
    payload = request() if payload is None else payload
    model = payload["model"]["requested_model_id"]
    listed = models(card(model)) if listed is None else listed
    with patch.object(
        api, "run_together_http_transport_process", return_value=transport_answer(listed)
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
        self.assertEqual(prepared.facts.context_window_tokens, 262144)
        self.assertIsNone(prepared.facts.output_token_limit)
        self.assertIsNone(prepared.facts.model_revision)
        prepared.measurement.require_request(native)
        prepared.require_core_request(request())

    def test_unreported_capacity_stays_unknown(self):
        for length in (None, 0):
            with self.subTest(length=length):
                prepared, _ = prepare(listed=models(card(MODEL, context_length=length)))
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
            second.measurement.input_tokens - first.measurement.input_tokens, 3000 - 6404
        )
        self.assertEqual(
            first.measurement.input_tokens - override.measurement.input_tokens, 6404 - 50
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
        with self.assertRaises(TogetherHttpTransportError) as raised:
            prepare(listed=models(card("other/model")))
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
            with self.subTest(settings=settings), self.assertRaises(TogetherProviderError):
                prepare(payload, **settings)
        with self.assertRaises(TogetherProviderError):
            prepare(base_url="https://proxy.invalid")

    def test_only_the_selected_models_own_row_is_evidence(self):
        broken = card("broken-lab/broken", context_length=-1, type=7)
        prepared, _ = prepare(listed=models(broken, "not a row", card(MODEL)))
        self.assertEqual(prepared.facts.context_window_tokens, 262144)
        for listed in (models(card(MODEL), card(MODEL)), models(card(MODEL, context_length=1.5))):
            with self.subTest(listed=str(listed)[:60]), self.assertRaises(TogetherProviderError):
                prepare(listed=listed)

    def test_an_unanswered_model_list_during_preparation_is_unavailable(self):
        # Nothing has been dispatched, so the outcome is definite, never timeout.
        for failure in ("timeout", "transport_failed"):
            with (
                self.subTest(failure=failure),
                patch.object(
                    catalog, "request_json", side_effect=TogetherHttpTransportError(failure)
                ),
                self.assertRaises(TogetherHttpTransportError) as raised,
            ):
                accounting.prepare_model_request(SimpleNamespace(payload=request()), context())
            self.assertEqual(raised.exception.failure_code, "provider_unavailable")

    def test_a_list_that_does_not_decode_is_unavailable_unless_framing_proved_its_end(self):
        # A list that only the connection's close ended may have been cut; it is
        # read before anything is sent, so that is provider_unavailable. A framed
        # list that does not decode fails closed; a whole unframed one is used.
        whole = json.dumps(models(card(MODEL))).encode()
        core = SimpleNamespace(payload=request())
        for answer, failure in (
            (transport_answer(whole[:-1], end_proven=False), TogetherHttpTransportError),
            (transport_answer(whole[:-1]), TogetherProviderError),
        ):
            with (
                self.subTest(end_proven=answer.end_proven),
                patch.object(api, "run_together_http_transport_process", return_value=answer),
                self.assertRaises(failure) as raised,
            ):
                accounting.prepare_model_request(core, context())
            if failure is TogetherHttpTransportError:
                self.assertEqual(raised.exception.failure_code, "provider_unavailable")
        answer = transport_answer(whole, end_proven=False)
        with patch.object(api, "run_together_http_transport_process", return_value=answer):
            prepared = accounting.prepare_model_request(core, context())
        self.assertEqual(prepared.facts.context_window_tokens, 262144)


if __name__ == "__main__":
    unittest.main()
