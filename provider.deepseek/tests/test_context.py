"""Preparation binds listed capacity and an explicit estimate to the exact body."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from fixtures import (
    TEXT_MODEL,
    UNLISTED_MODEL,
    VISION_MODEL,
    artifact,
    context,
    encoded,
    models_list,
    request,
    tools_request,
)

from deepseek_provider import api
from deepseek_provider import context as accounting
from deepseek_provider.transport import DeepSeekHttpTransportError


def prepare(payload, listing=None, **settings):
    ctx = context(**settings)
    with patch.object(
        api,
        "run_deepseek_http_transport_process",
        return_value=encoded(models_list() if listing is None else listing),
    ) as send:
        prepared = accounting.prepare_model_request(SimpleNamespace(payload=payload), ctx)
    return prepared, send


def wire(prepared):
    return json.loads(native_request_bytes(prepared.native_request))


class PreparationTests(unittest.TestCase):
    def test_listed_capacity_is_reported_and_the_estimate_is_labelled(self):
        prepared, send = prepare(request(TEXT_MODEL))
        self.assertEqual(prepared.facts.context_window_tokens, 1048576)
        self.assertEqual(prepared.facts.output_token_limit, 393216)
        self.assertIsNone(prepared.facts.model_revision)
        self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(prepared.measurement.method, accounting.ACCOUNTING_METHOD)
        self.assertEqual(
            prepared.measurement.input_tokens, len(native_request_bytes(prepared.native_request))
        )
        prepared.measurement.require_request(native_request_bytes(prepared.native_request))
        self.assertIsNone(prepared.image_fallback_digest)
        self.assertEqual(send.call_args.args[0].full_url, api.MODELS_URL)
        send.assert_called_once()

    def test_unlisted_model_keeps_unknown_capacity_instead_of_borrowing(self):
        prepared, _ = prepare(request(UNLISTED_MODEL))
        self.assertIsNone(prepared.facts.context_window_tokens)
        self.assertIsNone(prepared.facts.output_token_limit)
        self.assertEqual(wire(prepared)["model"], UNLISTED_MODEL)

    def test_vision_model_receives_exact_image_bytes_with_documented_reserve(self):
        payload = request(VISION_MODEL)
        image = artifact()
        payload["input"].append(image)
        prepared, _ = prepare(payload)
        parts = wire(prepared)["messages"][0]["content"]
        self.assertEqual(parts[-1]["image_url"]["url"], "data:image/png;base64," + image["data"])
        text_only, _ = prepare(request(VISION_MODEL))
        self.assertEqual(
            prepared.measurement.input_tokens - text_only.measurement.input_tokens,
            1024 + len('{"type":"image_url","image_url":{"url":"<image>"}},'),
        )
        self.assertIsNone(prepared.image_fallback_digest)

    def test_text_only_model_gets_a_visible_notice_not_silently_dropped_images(self):
        payload = request(TEXT_MODEL)
        image = artifact()
        payload["input"].append(image)
        prepared, _ = prepare(payload)
        body = native_request_bytes(prepared.native_request).decode()
        self.assertNotIn(image["data"], body)
        self.assertEqual(
            wire(prepared)["messages"][0]["content"][-1],
            {"type": "text", "text": "[Image input unavailable for this model.]"},
        )
        self.assertIsNone(prepared.image_fallback_digest)

    def test_image_only_request_to_a_text_model_is_not_rewritten_into_text(self):
        payload = request(TEXT_MODEL)
        payload["input"] = [{"type": "text", "text": "   "}, artifact()]
        prepared, _ = prepare(payload)
        self.assertEqual(wire(prepared)["messages"][0]["content"][1]["type"], "image_url")

    def test_effort_follows_listed_levels_and_tools_stay_without_thinking(self):
        for effort, expected in (
            ("high", {"reasoning_effort": "high"}),
            ("none", {"thinking": {"type": "disabled"}}),
            ("medium", {}),
            ("default", {}),
        ):
            prepared, _ = prepare(request(TEXT_MODEL), reasoning_effort=effort)
            native = wire(prepared)
            self.assertEqual(
                {key: native[key] for key in ("reasoning_effort", "thinking") if key in native},
                expected,
            )
        unlisted, _ = prepare(request(UNLISTED_MODEL), reasoning_effort="high")
        self.assertNotIn("reasoning_effort", wire(unlisted))
        prepared, _ = prepare(tools_request(TEXT_MODEL), reasoning_effort="high")
        self.assertEqual(wire(prepared)["thinking"], {"type": "disabled"})
        self.assertNotIn("reasoning_effort", wire(prepared))

    def test_none_needs_evidence_for_the_exact_model(self):
        unlisted, _ = prepare(request(UNLISTED_MODEL), reasoning_effort="none")
        self.assertNotIn("thinking", wire(unlisted))
        # Listing metadata may be omitted; the documented models keep their switch.
        listing = models_list()
        for row in listing["data"]:
            del row["effort"]
        documented, _ = prepare(request(TEXT_MODEL), listing, reasoning_effort="none")
        self.assertEqual(wire(documented)["thinking"], {"type": "disabled"})
        level, _ = prepare(request(TEXT_MODEL), listing, reasoning_effort="high")
        self.assertNotIn("reasoning_effort", wire(level))

    def test_listing_failure_stops_preparation_without_a_downgrade(self):
        for failure in (DeepSeekHttpTransportError("timeout"), b'{"object":"wrong"}'):
            ctx = context()
            side = (
                {"side_effect": failure}
                if isinstance(failure, Exception)
                else {"return_value": failure}
            )
            with (
                patch.object(api, "run_deepseek_http_transport_process", **side),
                self.assertRaises((DeepSeekHttpTransportError, api.DeepSeekProviderError)),
            ):
                accounting.prepare_model_request(SimpleNamespace(payload=request()), ctx)

    def test_foreign_settings_stop_preparation_before_any_request(self):
        ctx = context(base_url="https://proxy.invalid")
        with (
            patch.object(api, "run_deepseek_http_transport_process") as send,
            self.assertRaises(api.DeepSeekProviderError),
        ):
            accounting.prepare_model_request(SimpleNamespace(payload=request()), ctx)
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
