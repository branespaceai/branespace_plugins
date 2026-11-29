"""Registration, package metadata and the handler's sanitized outcomes."""

import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog_metadata
from branespace.kernel.domain.extensions.plugins import PluginManifest
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import (
    PRIVATE,
    REASONING,
    TEXT_MODEL,
    UNLISTED_MODEL,
    VISION_MODEL,
    artifact,
    chat_response,
    context,
    encoded,
    models_list,
    request,
)

from deepseek_provider import api, runtime
from deepseek_provider.transport import DeepSeekHttpTransportError

ROOT = Path(__file__).parents[1]


def invoke(payload, ctx=None, **transport):
    # Inference and model-list reads hold separate references to the transport.
    ctx, send = ctx or context(), Mock(**transport)
    with (
        patch.object(runtime, "run_deepseek_http_transport_process", send),
        patch.object(api, "run_deepseek_http_transport_process", send),
    ):
        return runtime.handle_model_infer(SimpleNamespace(payload=payload), ctx), send, ctx


class PackageTests(unittest.TestCase):
    def test_inert_registration_matches_the_manifest(self):
        ctx = Mock()
        with patch.object(api, "run_deepseek_http_transport_process") as send:
            runtime.register(ctx)
        send.assert_not_called()
        manifest = json.loads((ROOT / "plugin.json").read_text())
        PluginManifest.from_source_mapping(manifest)
        self.assertEqual(manifest["version"], "0.1.1")
        self.assertEqual(manifest["entrypoints"]["python"], "deepseek_provider.runtime:register")
        declared = {
            (ref["contract_id"], ref["contract_digest"])
            for ref in manifest["capabilities"]["provides"][0]["contract_references"]
        }
        actual = {
            (c.kwargs["contract_id"], c.kwargs["contract_digest"])
            for c in ctx.declare_provider_contract.call_args_list
        }
        self.assertEqual(declared, actual)
        authority = ctx.declare_model_inference_authority.call_args.kwargs
        self.assertEqual(
            (authority["provider_class"], authority["data_egress_class"]),
            ("cloud_api", "external_provider"),
        )
        self.assertEqual(authority["connection_type_id"], manifest["connection_types"][0]["id"])
        self.assertEqual(ctx.provide_capability.call_count, 1)
        ctx.declare_model_provider_options.assert_called_once()
        ctx.declare_model_provider_account_catalog.assert_called_once()

    def test_runtime_artifacts_and_catalog_are_complete_ascii_and_readable(self):
        manifest = json.loads((ROOT / "plugin.json").read_text())
        package = sorted(
            path.relative_to(ROOT).as_posix() for path in (ROOT / "deepseek_provider").glob("*.py")
        )
        self.assertEqual(sorted(manifest["runtime_artifacts"]), package)
        metadata = read_plugin_catalog_metadata(ROOT / "plugin.json", manifest["id"])
        if metadata:  # Empty only where the platform lacks the reader's safe-open flags.
            self.assertIn("DeepSeek", metadata["description"])
        for path in ROOT.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                data = path.read_bytes()
                self.assertNotIn(b"\r", data, path.name)
                self.assertTrue(all(byte in (9, 10) or 32 <= byte <= 126 for byte in data), path)
                self.assertLessEqual(data.count(b"\n"), 1000, path.name)


class HandlerTests(unittest.TestCase):
    def test_text_round_trip_sends_the_exact_body_and_records_usage(self):
        result, send, ctx = invoke(request(TEXT_MODEL), return_value=encoded(chat_response()))
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])
        outgoing = send.call_args.args[0]
        self.assertEqual((outgoing.get_method(), outgoing.full_url), ("POST", api.CHAT_URL))
        self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + PRIVATE)
        self.assertEqual(
            json.loads(outgoing.data),
            {
                "model": TEXT_MODEL,
                "messages": [{"role": "user", "content": request()["input"]}],
                "stream": False,
            },
        )
        self.assertEqual(send.call_args.kwargs, {"timeout": api.INFERENCE_TIMEOUT_SECONDS})
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )
        self.assertNotIn(PRIVATE, repr(result))
        self.assertNotIn(REASONING, repr(result))

    def test_prepared_body_is_consumed_and_sent_unchanged(self):
        ctx = context()
        ctx.model_request_prepared = True
        prepared = {
            "model": TEXT_MODEL,
            "messages": [{"role": "user", "content": "sealed"}],
            "stream": False,
        }
        ctx.consume_prepared_model_request = Mock(return_value=prepared)
        result, send, _ = invoke(request(TEXT_MODEL), ctx, return_value=encoded(chat_response()))
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(json.loads(send.call_args.args[0].data), prepared)
        ctx.consume_prepared_model_request.assert_called_once()

    def test_direct_effort_and_images_use_the_listing_before_one_inference(self):
        payload = request(TEXT_MODEL)
        payload["input"].append(artifact())
        responses = [encoded(models_list()), encoded(chat_response())]
        ctx = context(reasoning_effort="max")
        result, send, _ = invoke(payload, ctx, side_effect=responses)
        self.assertEqual(result["output"][0]["text"], "answer")
        listing, inference = (row.args[0] for row in send.call_args_list)
        self.assertEqual(listing.full_url, api.MODELS_URL)
        sent = json.loads(inference.data)
        self.assertEqual(sent["reasoning_effort"], "max")
        self.assertNotIn("image_url", inference.data.decode())

    def test_direct_none_after_a_failed_listing_needs_a_documented_model(self):
        for model, thinking in ((TEXT_MODEL, {"type": "disabled"}), (UNLISTED_MODEL, None)):
            with self.subTest(model=model):
                responses = [DeepSeekHttpTransportError("timeout"), encoded(chat_response())]
                ctx = context(reasoning_effort="none")
                result, send, _ = invoke(request(model), ctx, side_effect=responses)
                self.assertEqual(result["stop_reason"], "complete")
                listing, inference = (row.args[0] for row in send.call_args_list)
                self.assertEqual(listing.full_url, api.MODELS_URL)
                sent = json.loads(inference.data)
                self.assertEqual(sent.get("thinking"), thinking)
                self.assertNotIn("reasoning_effort", sent)

    def test_invalid_requests_are_rejected_before_connection_or_vault_access(self):
        for payload in (
            request(VISION_MODEL) | {"tool_definitions": []},
            request(VISION_MODEL) | {"model": {}},
            request(VISION_MODEL) | {"generation": {"temperature": 0.2}},
            request(VISION_MODEL) | {"input": None},
            None,
        ):
            with self.subTest(payload=payload):
                result, send, ctx = invoke(payload)
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result.code.value, "request_rejected")
                ctx.require_default_connection.assert_not_called()
                send.assert_not_called()

    def test_connection_denial_and_foreign_settings_dispatch_nothing(self):
        for foreign in (False, True):
            ctx = context(base_url="https://proxy.invalid") if foreign else context()
            if not foreign:
                ctx.require_default_connection.side_effect = RuntimeError(PRIVATE)
            result, send, _ = invoke(request(), ctx)
            self.assertEqual(result.code.value, "access_denied")
            self.assertNotIn(PRIVATE, repr(result))
            send.assert_not_called()

    def test_transport_failures_are_typed_and_never_retried(self):
        for code in (
            "timeout",
            "rate_or_quota_limited",
            "transport_failed",
            "authentication_failed",
            "provider_unavailable",
            "request_rejected",
        ):
            with self.subTest(code=code):
                result, send, ctx = invoke(request(), side_effect=DeepSeekHttpTransportError(code))
                self.assertEqual(result.code.value, code)
                send.assert_called_once()
                ctx.record_native_stats.assert_not_called()

    def test_resource_interruptions_and_malformed_bodies_are_sanitized(self):
        for raw, code in (
            (
                encoded(chat_response("partial", "insufficient_system_resource")),
                "provider_unavailable",
            ),
            (b'{"error":{"message":"' + PRIVATE.encode() + b'"}}', "provider_failed"),
            (encoded(chat_response("", "stop")), "provider_failed"),
            (b"not json", "provider_failed"),
        ):
            result, send, _ = invoke(request(), return_value=raw)
            self.assertEqual(result.code.value, code)
            self.assertNotIn(PRIVATE, repr(result))
            send.assert_called_once()

    def test_revoked_credential_at_dispatch_is_access_denied_without_sending(self):
        ctx = context()
        ctx.require_default_connection.return_value.require_secret.side_effect = PermissionError(
            PRIVATE
        )
        result, send, _ = invoke(request(), ctx)
        self.assertEqual(result.code.value, "access_denied")
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
