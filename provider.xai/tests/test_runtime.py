"""Registration, manifest consistency and handler failure mapping; no network."""

import json
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import (
    MODEL,
    connection,
    context,
    message,
    request,
    response,
    tool_request,
    vision_request,
)

from xai_provider import api, runtime, transport
from xai_provider.api import CONNECTION_TYPE, IMAGE_PROVIDER_ID, PLUGIN_ID, PROVIDER_ID

ROOT = Path(__file__).parents[1]


def manifest():
    return json.loads((ROOT / "plugin.json").read_text())


class RegistrationTests(unittest.TestCase):
    def test_inert_registration_matches_the_manifest_exactly(self):
        ctx = Mock()
        with patch.object(transport, "run_xai_http_transport_process") as send:
            runtime.register(ctx)
        send.assert_not_called()
        provided = {
            call.kwargs["provider_id"]: call.kwargs["capability_name"]
            for call in ctx.provide_capability.call_args_list
        }
        self.assertEqual(
            provided, {PROVIDER_ID: "model.infer", IMAGE_PROVIDER_ID: "image.generate"}
        )
        declared = {
            (entry["name"], ref["steward_plugin_id"], ref["contract_id"], ref["contract_digest"])
            for entry in manifest()["capabilities"]["provides"]
            for ref in entry["contract_references"]
        }
        actual = {
            (
                provided[call.kwargs["provider_id"]],
                call.kwargs["steward_plugin_id"],
                call.kwargs["contract_id"],
                call.kwargs["contract_digest"],
            )
            for call in ctx.declare_provider_contract.call_args_list
        }
        self.assertEqual(declared, actual)
        authority = ctx.declare_model_inference_authority.call_args.kwargs
        self.assertEqual(
            (authority["provider_class"], authority["data_egress_class"]),
            ("cloud_api", "external_provider"),
        )
        self.assertEqual(authority["connection_type_id"], CONNECTION_TYPE)
        image = ctx.declare_agent_tool_authority.call_args.kwargs
        self.assertEqual(
            (image["provider_id"], image["data_egress_class"], image["connection_type_id"]),
            (IMAGE_PROVIDER_ID, "external_provider", CONNECTION_TYPE),
        )
        linked = ctx.declare_agent_tool_provider_options.call_args.kwargs
        self.assertEqual(linked["catalog_provider_id"], PROVIDER_ID)
        ctx.declare_model_provider_account_catalog.assert_called_once()

    def test_manifest_catalog_and_connection_declarations_are_coherent(self):
        value = manifest()
        self.assertEqual(
            (value["id"], value["version"], value["name"]), (PLUGIN_ID, "0.2.0", "xAI (Grok)")
        )
        (connection_type,) = value["connection_types"]
        self.assertEqual(connection_type["id"], CONNECTION_TYPE)
        self.assertEqual(
            connection_type["secret_requirements"],
            {"api_key": {"kind": "api_key", "required": True, "display_name": "API key"}},
        )
        self.assertEqual(set(connection_type["settings_schema"]["properties"]), api.SETTING_NAMES)
        self.assertFalse(connection_type["settings_schema"]["additionalProperties"])
        catalog = json.loads((ROOT / "catalog.json").read_text())
        self.assertEqual(catalog["plugin_id"], PLUGIN_ID)
        for disclosure in ("Not yet run against", "tool results", "not made or endorsed by xAI"):
            self.assertIn(disclosure, catalog["description"])
        artifacts = set(value["runtime_artifacts"])
        package = {
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "xai_provider").iterdir()
            if path.suffix in (".py", ".json")
        }
        self.assertEqual(artifacts, package)

    def test_source_tree_is_ascii_lf_bounded_and_carries_no_live_secret(self):
        generated = {"__pycache__", ".ruff_cache", ".pytest_cache"}
        paths = [
            path
            for path in ROOT.rglob("*")
            if not generated.intersection(path.relative_to(ROOT).parts)
        ]
        for directory in [ROOT, *[path for path in paths if path.is_dir()]]:
            with self.subTest(directory=directory.name):
                entries = [item for item in directory.iterdir() if item.name not in generated]
                self.assertLessEqual(len(entries), 15)
        for path in (path for path in paths if path.is_file()):
            raw = path.read_bytes()
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertNotIn(b"\r", raw)
                self.assertTrue(all(byte in (9, 10) or 32 <= byte <= 126 for byte in raw))
                self.assertLessEqual(raw.count(b"\n"), 1000)
                # Guard against a pasted key-like value; fixtures use an obviously synthetic one.
                self.assertIsNone(re.search(rb"xai-[A-Za-z0-9]{20,}", raw))


class HandlerTests(unittest.TestCase):
    def test_prepared_payload_is_dispatched_once_and_usage_is_recorded(self):
        ctx = context()
        ctx.model_request_prepared = True
        prepared = {"model": MODEL, "input": "sealed prepared input", "store": False}
        ctx.consume_prepared_model_request = Mock(return_value=prepared)
        raw = response(usage={"input_tokens": 12, "output_tokens": 4})
        with patch.object(runtime, "request_json", return_value=raw) as send:
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), ctx)
        self.assertEqual(result["output"][0]["text"], "answer")
        send.assert_called_once()
        self.assertIs(send.call_args.kwargs["payload"], prepared)
        self.assertEqual(send.call_args.kwargs["path"], "/responses")
        self.assertEqual(send.call_args.kwargs["timeout"], api.INFERENCE_TIMEOUT_SECONDS)
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )

    def test_unprepared_images_follow_only_explicit_account_modalities(self):
        for metadata, expected in (
            ({"id": MODEL, "input_modalities": ["text"]}, False),
            ({"id": MODEL, "input_modalities": ["text", "image"]}, True),
            (api.XaiProviderError(), True),
        ):
            with (
                self.subTest(metadata=metadata),
                patch.object(api, "request_json", side_effect=[metadata]),
                patch.object(runtime, "request_json", return_value=response()) as send,
            ):
                result = runtime.handle_model_infer(
                    SimpleNamespace(payload=vision_request()), context()
                )
            self.assertEqual(result["output"][0]["text"], "answer")
            self.assertEqual(
                "input_image" in json.dumps(send.call_args.kwargs["payload"]), expected
            )

    def test_failures_are_typed_sanitized_and_never_retried(self):
        for failure, code in (
            (transport.XaiHttpTransportError("rate_or_quota_limited"), "rate_or_quota_limited"),
            (transport.XaiHttpTransportError("timeout"), "timeout"),
            (TimeoutError("private"), "timeout"),
            (RuntimeError("private response"), "provider_failed"),
            (api.XaiProviderError(), "provider_failed"),
        ):
            with (
                self.subTest(code=code),
                patch.object(runtime, "request_json", side_effect=failure) as send,
            ):
                result = runtime.handle_model_infer(SimpleNamespace(payload=request()), context())
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, code)
            self.assertNotIn("private", str(result))
            send.assert_called_once()
        with patch.object(runtime, "request_json", return_value=response(message(""))):
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), context())
        self.assertEqual(result.code.value, "provider_failed")

    def test_invalid_requests_and_unusable_connections_send_nothing(self):
        ctx = context()
        with patch.object(transport, "run_xai_http_transport_process") as send:
            for payload in (
                request(model="bad/model"),
                tool_request(model="grok-imagine-image-2026-03-02"),
                request() | {"input": []},
            ):
                with self.subTest(payload=str(payload)[:60]):
                    result = runtime.handle_model_infer(SimpleNamespace(payload=payload), ctx)
                    self.assertEqual(result.code.value, "request_rejected")
            ctx.require_default_connection.assert_not_called()
            missing = SimpleNamespace(
                require_default_connection=Mock(side_effect=RuntimeError("private"))
            )
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), missing)
            self.assertEqual(result.code.value, "access_denied")
            revoked = connection()
            revoked.require_secret.side_effect = RuntimeError("private")
            result = runtime.handle_model_infer(
                SimpleNamespace(payload=request()), context(revoked)
            )
            self.assertEqual(result.code.value, "access_denied")
            for settings in ({"base_url": "https://proxy.invalid"}, {"organization": "x"}):
                result = runtime.handle_model_infer(
                    SimpleNamespace(payload=request()), context(connection(settings))
                )
                self.assertEqual(result.code.value, "access_denied")
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
