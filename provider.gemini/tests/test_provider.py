import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

import gemini_provider.runtime as provider


def request(model="future-text-2099"):
    return SimpleNamespace(
        payload={
            "schema_version": 1,
            "input": [{"type": "text", "text": "First"}, {"type": "text", "text": "Second"}],
            "model": {"requested_model_id": model},
            "generation": {"max_output_tokens": 64},
        }
    )


def context(settings=None):
    secret = Mock()
    secret.reveal.return_value = "synthetic-test-key"
    connection = SimpleNamespace(settings=settings or {}, require_secret=Mock(return_value=secret))
    return SimpleNamespace(
        require_default_connection=Mock(return_value=connection), record_native_stats=Mock()
    )


def response(parts=None, finish="STOP"):
    return {
        "candidates": [
            {
                "content": {"role": "model", "parts": parts or [{"text": "Answer"}]},
                "finishReason": finish,
            }
        ],
        "modelVersion": "future-text-resolved",
    }


class GeminiProviderTests(unittest.TestCase):
    def test_only_published_thinking_levels_reach_generate_content(self):
        from gemini_provider.context import thinking_levels
        with patch("gemini_provider.context.thinking_levels", return_value={"future-text-2099":["low","high"]}):
            for saved, expected in ((None, "LOW"), ("high", "HIGH"), ("none", None), ("default", None)):
                ctx = context({"reasoning_effort":"low"})
                ctx.model_reasoning_effort = saved
                with patch.object(provider, "request_json", return_value=response()) as send:
                    provider.handle_model_infer(request(), ctx)
                generation = send.call_args.kwargs["payload"]["generationConfig"]
                self.assertEqual(generation.get("thinkingConfig"), {"thinkingLevel":expected} if expected else None)
        self.assertTrue(thinking_levels())

    def test_exact_text_contract_request_and_complete_response(self):
        ctx = context()
        with patch.object(provider, "request_json", return_value=response()) as send:
            result = provider.handle_model_infer(request(), ctx)
        self.assertEqual(result["output"], ({"type": "text", "text": "Answer"},))
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(result["provider_trace"]["provider_id"], provider.PROVIDER_ID)
        args = send.call_args.kwargs
        self.assertEqual(
            args["url"], provider.BASE_URL + "/models/future-text-2099:generateContent"
        )
        self.assertEqual(
            args["payload"],
            {
                "contents": [{"role": "user", "parts": [{"text": "First"}, {"text": "Second"}]}],
                "generationConfig": {
                    "candidateCount": 1,
                    "responseModalities": ["TEXT"],
                    "maxOutputTokens": 64,
                },
            },
        )
        ctx.require_default_connection.assert_called_once_with(provider.CONNECTION_TYPE)
        ctx.require_default_connection.return_value.require_secret.assert_called_once_with(
            "api_key"
        )

    def test_invalid_request_and_endpoint_never_release_secret_or_dispatch(self):
        for model, settings in (("../escape", {}), ("valid", {"base_url": "https://evil.invalid"})):
            ctx = context(settings)
            with self.subTest(model=model), patch.object(provider, "request_json") as send:
                result = provider.handle_model_infer(request(model), ctx)
            self.assertIsInstance(result, CapabilityProviderFailure)
            send.assert_not_called()
            ctx.require_default_connection.return_value.require_secret.assert_not_called()

    def test_never_exposes_thought_text_or_signature(self):
        raw = response(
            [
                {"text": "PRIVATE_THOUGHT", "thought": True, "thoughtSignature": "PRIVATE"},
                {"text": "Visible", "thoughtSignature": "PRIVATE"},
            ]
        )
        with patch.object(provider, "request_json", return_value=raw):
            result = provider.handle_model_infer(request(), context())
        self.assertEqual(result["output"][0]["text"], "Visible")
        self.assertNotIn("PRIVATE", str(result))

    def test_malformed_multicandidate_mixed_tool_unknown_finish_never_succeeds(self):
        cases = [
            response([{"functionCall": {"name": "unsafe"}, "text": "Visible"}]),
            response(finish="NEW_UNKNOWN"),
            {"candidates": [response()["candidates"][0]] * 2},
            response([{"text": "\ud800"}]),
            response([{"thought": "yes", "text": "private"}]),
            response([{"text": "thinking only", "thought": True}]),
            {"error": "PRIVATE"},
        ]
        for raw in cases:
            with (
                self.subTest(raw=repr(raw)),
                patch.object(provider, "request_json", return_value=raw),
            ):
                result = provider.handle_model_infer(request(), context())
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertNotIn("PRIVATE", str(result))

    def test_partial_and_blocked_results_keep_noncomplete_reason(self):
        for finish, expected in (
            ("MAX_TOKENS", "max_output_tokens"),
            ("SAFETY", "provider_stopped"),
        ):
            with (
                self.subTest(finish=finish),
                patch.object(provider, "request_json", return_value=response(finish=finish)),
            ):
                result = provider.handle_model_infer(request(), context())
            self.assertEqual(result["stop_reason"], expected)
        with patch.object(
            provider, "request_json", return_value={"promptFeedback": {"blockReason": "SAFETY"}}
        ):
            result = provider.handle_model_infer(request(), context())
        self.assertEqual(result["stop_reason"], "provider_stopped")
        self.assertEqual(result["output"][0]["text"], "")

    def test_invalid_contract_tools_never_reads_connection(self):
        req = request()
        req.payload["tool_definitions"] = []
        ctx = context()
        result = provider.handle_model_infer(req, ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        ctx.require_default_connection.assert_not_called()

    def test_registration_contains_exact_declared_contracts(self):
        calls = {}

        class Registrar:
            def __getattr__(self, name):
                def capture(**values):
                    calls.setdefault(name, []).append(values)

                return capture

        provider.register(Registrar())
        self.assertEqual(len(calls["provide_capability"]), 3)
        self.assertEqual(
            [row["contract_id"] for row in calls["declare_provider_contract"]],
            [
                "image.generate.v2",
                "model.embed.v1",
                "model.infer.v1",
                "model.infer.structured.v1",
                "model.infer.contextual.v1",
            ],
        )
        self.assertNotIn("declare_model_tool_contract_compatibility", calls)
        self.assertEqual(
            calls["declare_model_inference_authority"][0]["connection_type_id"],
            provider.CONNECTION_TYPE,
        )
        manifest = json.loads((Path(__file__).parents[1] / "plugin.json").read_text())
        self.assertEqual(manifest["version"], "0.1.5")


class GeminiContextPreparationTests(unittest.TestCase):
    def test_oversized_counter_body_preserves_facts_without_disclosing_context(self):
        import gemini_provider.context

        value = request()
        value.payload["input"] = [{"type": "text", "text": "long context " * 1000}]
        with (
            patch("gemini_provider.transport._HTTP_TRANSPORT_MAX_INPUT_BYTES", 90000),
            patch.object(
                gemini_provider.context, "request_json", return_value={"inputTokenLimit": 1048576}
            ) as count,
        ):
            prepared = gemini_provider.context.prepare_model_request(value, context())
        self.assertEqual(count.call_count, 1)
        self.assertNotIn(":countTokens", count.call_args.kwargs["url"])
        self.assertIsNone(prepared.measurement.input_tokens)
        self.assertEqual(prepared.measurement.kind, "unsupported")
        self.assertEqual(prepared.facts.input_token_limit, 1048576)

    def test_count_uses_complete_generate_content_request(self):
        from branespace.app.services.governance.connection_context.native_model import (
            NativeModelRequestCustody,
        )

        import gemini_provider.context

        ctx = context()
        with patch.object(
            gemini_provider.context,
            "request_json",
            side_effect=[
                {"inputTokenLimit": 1048576, "outputTokenLimit": 65536},
                {"totalTokens": 31},
            ],
        ) as count:
            prepared = gemini_provider.context.prepare_model_request(request(), ctx)
        counted = count.call_args.kwargs["payload"]["generateContentRequest"]
        self.assertEqual(counted["contents"], prepared.native_request["contents"])
        self.assertEqual(counted["model"], "models/future-text-2099")
        self.assertEqual(prepared.measurement.input_tokens, 31)
        self.assertEqual(prepared.facts.input_token_limit, 1048576)
        custody = NativeModelRequestCustody(prepared)
        ctx.model_request_prepared = True
        ctx.consume_prepared_model_request = custody.consume
        with patch.object(provider, "request_json", return_value=response()) as send:
            provider.handle_model_infer(request(), ctx)
        self.assertEqual(send.call_args.kwargs["payload"], dict(prepared.native_request))
        custody.require_consumed()
