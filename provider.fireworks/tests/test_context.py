"""Estimate-only preparation binds the exact native request; no Fireworks request is made."""

import base64
import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from fixtures import (
    MODEL,
    MODEL_URL_PREFIX,
    TOOL_MODEL,
    VISION_MODEL,
    artifact,
    card,
    connection,
    context,
    request,
    tool_request,
    transport_answer,
)

from fireworks_provider import api, catalog
from fireworks_provider import context as accounting
from fireworks_provider.api import FireworksProviderError
from fireworks_provider.transport import FireworksHttpTransportError

NOTICE = {"type": "text", "text": "[Image input unavailable for this model.]"}


def prepare(payload=None, *, described=None, **settings):
    payload = request() if payload is None else payload
    model = payload["model"]["requested_model_id"]
    described = card(model) if described is None else described
    with patch.object(
        api, "run_fireworks_http_transport_process", return_value=transport_answer(described)
    ) as send:
        prepared = accounting.prepare_model_request(
            SimpleNamespace(payload=payload), context(connection(**settings))
        )
    return prepared, send


def with_image(model, *, text=True):
    # Core requires a text block; a blank one leaves nothing for a text-only model.
    payload = request(model=model) if text else request((" ",), model=model)
    image = artifact()
    payload["input"].append(image)
    return payload, image


class ContextTests(unittest.TestCase):
    def test_text_estimate_is_native_byte_size_with_reported_capacity(self):
        prepared, send = prepare()
        self.assertEqual(send.call_count, 1)
        outgoing = send.call_args.args[0]
        self.assertEqual(
            (outgoing.get_method(), outgoing.full_url), ("GET", MODEL_URL_PREFIX + MODEL)
        )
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
                prepared, _ = prepare(described=card(MODEL, contextLength=length))
                self.assertIsNone(prepared.facts.context_window_tokens)
                self.assertIsNone(prepared.facts.output_token_limit)

    def test_image_bytes_stay_in_the_request_and_only_the_reserve_is_counted(self):
        payload, image = with_image(VISION_MODEL)
        first, _ = prepare(payload)
        second, _ = prepare(payload, image_token_estimate=3000)
        override, _ = prepare(payload, image_token_estimates=json.dumps({VISION_MODEL: 50}))
        self.assertIn(image["data"], native_request_bytes(first.native_request).decode())
        self.assertEqual(
            second.measurement.input_tokens - first.measurement.input_tokens, 3000 - 10549
        )
        self.assertEqual(
            first.measurement.input_tokens - override.measurement.input_tokens, 10549 - 50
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

    def test_a_card_without_image_input_gets_the_notice_and_no_image_bytes(self):
        for flag in (False, None):
            payload, image = with_image(MODEL)
            with self.subTest(supports_image_input=flag):
                prepared, _ = prepare(payload, described=card(MODEL, supportsImageInput=flag))
                sent = native_request_bytes(prepared.native_request)
                self.assertNotIn(image["data"].encode(), sent)
                parts = prepared.native_request["messages"][0]["content"]
                self.assertEqual(parts[-1], NOTICE)
                self.assertEqual(prepared.measurement.input_tokens, len(sent))
                prepared.measurement.require_request(sent)
        # With no text left, nothing is prepared and nothing is sent.
        payload, _ = with_image(MODEL, text=False)
        with self.assertRaises(FireworksHttpTransportError) as raised:
            prepare(payload)
        self.assertEqual(raised.exception.failure_code, "request_rejected")

    def test_tool_preparation_requires_the_card_to_declare_tools(self):
        prepared, send = prepare(tool_request())
        self.assertEqual(send.call_args.args[0].full_url, MODEL_URL_PREFIX + TOOL_MODEL)
        self.assertEqual(prepared.native_request["tools"][0]["function"]["name"], "tool_0001")
        for flag in (False, None):
            with (
                self.subTest(supports_tools=flag),
                self.assertRaises(FireworksHttpTransportError) as raised,
            ):
                prepare(tool_request(), described=card(TOOL_MODEL, supportsTools=flag))
            self.assertEqual(raised.exception.failure_code, "request_rejected")

    def test_missing_model_invalid_settings_and_transport_failures_never_downgrade(self):
        with (
            patch.object(
                api,
                "run_fireworks_http_transport_process",
                side_effect=FireworksHttpTransportError("resource_unavailable"),
            ),
            self.assertRaises(FireworksHttpTransportError) as raised,
        ):
            accounting.prepare_model_request(SimpleNamespace(payload=request()), context())
        self.assertEqual(raised.exception.failure_code, "resource_unavailable")
        with self.assertRaises(FireworksHttpTransportError) as raised:
            prepare(described=card(MODEL, state="VALIDATING"))
        self.assertEqual(raised.exception.failure_code, "resource_unavailable")
        payload, _ = with_image(VISION_MODEL)
        for settings in (
            {"image_token_estimate": 0},
            {"image_token_estimate": True},
            {"image_token_estimates": "[]"},
            {"image_token_estimates": '{"a":1,"a":2}'},
            {"image_token_estimates": json.dumps({VISION_MODEL: -1})},
        ):
            with self.subTest(settings=settings), self.assertRaises(FireworksProviderError):
                prepare(payload, **settings)
        with self.assertRaises(FireworksProviderError):
            prepare(base_url="https://proxy.invalid")

    def test_an_unanswered_card_read_during_preparation_is_unavailable(self):
        # Nothing has been dispatched, so the outcome is definite, never timeout.
        for failure in ("timeout", "transport_failed"):
            with (
                self.subTest(failure=failure),
                patch.object(
                    catalog, "request_json", side_effect=FireworksHttpTransportError(failure)
                ),
                self.assertRaises(FireworksHttpTransportError) as raised,
            ):
                accounting.prepare_model_request(SimpleNamespace(payload=request()), context())
            self.assertEqual(raised.exception.failure_code, "provider_unavailable")

    def test_a_card_that_does_not_decode_is_unavailable_unless_framing_proved_its_end(self):
        # A card that only the connection's close ended may have been cut. It is
        # read before anything is sent, so that is provider_unavailable. A framed
        # card that does not decode fails closed; a whole unframed card is used.
        whole = json.dumps(card(MODEL)).encode()
        core = SimpleNamespace(payload=request())
        for answer, failure in (
            (transport_answer(whole[:-1], end_proven=False), FireworksHttpTransportError),
            (transport_answer(whole[:-1]), FireworksProviderError),
        ):
            with (
                self.subTest(end_proven=answer.end_proven),
                patch.object(api, "run_fireworks_http_transport_process", return_value=answer),
                self.assertRaises(failure) as raised,
            ):
                accounting.prepare_model_request(core, context())
            if failure is FireworksHttpTransportError:
                self.assertEqual(raised.exception.failure_code, "provider_unavailable")
        answer = transport_answer(whole, end_proven=False)
        with patch.object(api, "run_fireworks_http_transport_process", return_value=answer):
            prepared = accounting.prepare_model_request(core, context())
        framed, _ = prepare()
        self.assertEqual(
            (prepared.native_request, prepared.facts), (framed.native_request, framed.facts)
        )


if __name__ == "__main__":
    unittest.main()
