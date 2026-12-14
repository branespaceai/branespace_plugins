"""Estimate-only preparation binds the exact native request and never contacts NVIDIA."""

import base64
import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.model_context import (
    BudgetSource,
    ContextBudgetError,
    ContextBudgetPolicy,
    ModelContextTarget,
    TokenCountKind,
    native_request_bytes,
    resolve_context_budget,
)
from fixtures import TEXT_MODEL, VISION_MODEL, artifact, connection, context, request

from nvidia_nim_provider import api
from nvidia_nim_provider import context as accounting
from nvidia_nim_provider.api import NvidiaNimProviderError


def prepare(payload=None, **settings):
    payload = request() if payload is None else payload
    conn = connection(**settings)
    with patch.object(api, "run_nvidia_nim_http_transport_process") as send:
        prepared = accounting.prepare_model_request(SimpleNamespace(payload=payload), context(conn))
    # Preparation is local: no model-list read, no credential use.
    send.assert_not_called()
    conn.require_secret.assert_not_called()
    return prepared


class ContextTests(unittest.TestCase):
    def test_text_estimate_is_native_byte_size_and_capacity_stays_unreported(self):
        prepared = prepare()
        native = native_request_bytes(prepared.native_request)
        self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(prepared.measurement.input_tokens, len(native))
        self.assertEqual(prepared.measurement.method, accounting.ACCOUNTING_METHOD)
        # NVIDIA reports no window: Core's fallback or the per-model override applies.
        self.assertEqual(prepared.facts.revision, "unreported")
        self.assertIsNone(prepared.facts.context_window_tokens)
        self.assertIsNone(prepared.facts.output_token_limit)
        self.assertIsNone(prepared.facts.model_revision)
        prepared.measurement.require_request(native)
        prepared.require_core_request(request())

    def test_documented_output_caps_bound_cores_output_budget_and_nothing_else(self):
        # The super-vl and bolt references cap max_tokens; Core must never budget more.
        policy = ContextBudgetPolicy(
            "synthetic-policy",
            fallback_context_tokens=1_000_000,
            output_reserve_tokens=500_000,
            estimation_margin_percent=0,
            compact_to_percent=50,
            preparation_source_bytes=1,
            output_reserve_percent=50,
        )
        for model, cap in ((VISION_MODEL, 131072), (TEXT_MODEL, 65536)):
            with self.subTest(model=model):
                facts = prepare(request(model=model)).facts
                self.assertEqual(facts.output_token_limit, cap)
                for name in (
                    "context_window_tokens",
                    "runtime_context_tokens",
                    "input_token_limit",
                    "model_revision",
                ):
                    self.assertIsNone(getattr(facts, name))
                self.assertFalse(facts.requires_runtime_allocation)
                target = ModelContextTarget(api.PROVIDER_ID, None, model, "synthetic")
                budget = resolve_context_budget(target, facts, policy)
                # The window still comes from Core's fallback; only output is capped.
                self.assertEqual(budget.source, BudgetSource.MODULE_FALLBACK)
                self.assertEqual(budget.output_tokens, cap)
                exact = resolve_context_budget(target, facts, policy, output_tokens=cap)
                self.assertEqual(exact.output_tokens, cap)
                with self.assertRaises(ContextBudgetError):
                    resolve_context_budget(target, facts, policy, output_tokens=cap + 1)

    def test_preparation_binds_the_default_connection(self):
        conn = connection()
        ctx = context(conn)
        with patch.object(api, "run_nvidia_nim_http_transport_process") as send:
            accounting.prepare_model_request(SimpleNamespace(payload=request()), ctx)
        send.assert_not_called()
        ctx.require_default_connection.assert_called_once_with(api.CONNECTION_TYPE)

    def test_image_bytes_stay_in_the_request_and_only_the_reserve_is_counted(self):
        payload = request(model=VISION_MODEL)
        image = artifact()
        payload["input"].append(image)
        first = prepare(payload)
        second = prepare(payload, image_token_estimate=3000)
        override = prepare(payload, image_token_estimates=json.dumps({VISION_MODEL: 50}))
        default = accounting.DEFAULT_IMAGE_TOKEN_ESTIMATE
        self.assertEqual(default, 4096)
        self.assertIn(image["data"], native_request_bytes(first.native_request).decode())
        self.assertEqual(
            second.measurement.input_tokens - first.measurement.input_tokens, 3000 - default
        )
        self.assertEqual(
            first.measurement.input_tokens - override.measurement.input_tokens, default - 50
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
        heavy = prepare(bigger)
        self.assertEqual(heavy.measurement.input_tokens, first.measurement.input_tokens)
        self.assertGreater(
            len(native_request_bytes(heavy.native_request)),
            len(native_request_bytes(first.native_request)) + 40000,
        )

    def test_invalid_settings_never_downgrade(self):
        payload = request(model=VISION_MODEL)
        payload["input"].append(artifact())
        for settings in (
            {"image_token_estimate": 0},
            {"image_token_estimate": True},
            {"image_token_estimates": "[]"},
            {"image_token_estimates": '{"a":1,"a":2}'},
            {"image_token_estimates": json.dumps({VISION_MODEL: -1})},
        ):
            with self.subTest(settings=settings), self.assertRaises(NvidiaNimProviderError):
                prepare(payload, **settings)
        with self.assertRaises(NvidiaNimProviderError):
            prepare(base_url="https://proxy.invalid")

    def test_webp_and_gif_are_refused_before_any_read(self):
        for media_type in ("image/webp", "image/gif"):
            payload = request(model=VISION_MODEL)
            payload["input"].append(artifact(media_type))
            with self.subTest(media_type=media_type), self.assertRaises(NvidiaNimProviderError):
                prepare(payload)


if __name__ == "__main__":
    unittest.main()
