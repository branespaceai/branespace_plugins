import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import MODEL, catalog, invocation, llm, request, response

from lmstudio_provider import api, runtime
from lmstudio_provider import catalog as discovery
from lmstudio_provider.transport import LmStudioHttpTransportError


class RuntimeTests(unittest.TestCase):
    def test_inert_registration_matches_manifest_and_does_not_claim_tools(self):
        ctx = Mock()
        with (
            patch.object(api, "run_lmstudio_http_transport_process") as send,
            patch.object(discovery, "request_json") as listing,
        ):
            runtime.register(ctx)
        send.assert_not_called()
        listing.assert_not_called()
        manifest = json.loads((Path(__file__).parents[1] / "plugin.json").read_text())
        declared = {
            (ref["contract_id"], ref["contract_digest"])
            for capability in manifest["capabilities"]["provides"]
            for ref in capability["contract_references"]
        }
        actual = {
            (call.kwargs["contract_id"], call.kwargs["contract_digest"])
            for call in ctx.declare_provider_contract.call_args_list
        }
        self.assertEqual(declared, actual)
        ctx.declare_model_tool_contract_compatibility.assert_not_called()
        self.assertEqual(len(ctx.provide_capability.call_args_list), 2)
        for name in ("declare_model_inference_authority", "declare_model_embedding_authority"):
            kwargs = getattr(ctx, name).call_args.kwargs
            self.assertEqual(
                (kwargs["provider_class"], kwargs["data_egress_class"]),
                ("local_runtime", "local_process"),
            )
            self.assertEqual(kwargs["connection_type_id"], api.CONNECTION_TYPE)

    def test_manifest_passes_core_validation_and_lists_every_runtime_module(self):
        from branespace.kernel.domain.extensions.plugins import PluginManifest

        root = Path(__file__).parents[1]
        manifest = json.loads((root / "plugin.json").read_text())
        PluginManifest.from_mapping(manifest)
        modules = sorted(
            path.relative_to(root).as_posix() for path in (root / "lmstudio_provider").glob("*.py")
        )
        self.assertEqual(sorted(manifest["runtime_artifacts"]), modules)
        (connection_type,) = manifest["connection_types"]
        self.assertEqual(connection_type["id"], api.CONNECTION_TYPE)
        self.assertEqual(
            connection_type["settings_schema"]["properties"]["base_url"]["default"],
            api.DEFAULT_BASE_URL,
        )
        self.assertFalse(connection_type["secret_requirements"]["api_key"]["required"])

    def test_dispatch_uses_prepared_native_payload_and_records_native_usage(self):
        ctx = invocation()
        ctx.model_request_prepared = True
        prepared = {"model": MODEL, "messages": [{"role": "user", "content": "sealed input"}]}
        ctx.consume_prepared_model_request = Mock(return_value=prepared)
        with (
            patch.object(discovery, "request_json", return_value=catalog()),
            patch.object(runtime, "request_json", return_value=response()) as send,
        ):
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), ctx)
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertIs(send.call_args.kwargs["payload"], prepared)
        self.assertEqual(send.call_args.kwargs["path"], "v1/chat/completions")
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )

    def test_model_unloaded_before_dispatch_is_unavailable_and_nothing_is_sent(self):
        for rows in ({"models": [llm(instances=())]}, {"models": []}):
            with (
                self.subTest(rows=rows),
                patch.object(discovery, "request_json", return_value=rows),
                patch.object(runtime, "request_json") as send,
            ):
                result = runtime.handle_model_infer(
                    SimpleNamespace(payload=request()), invocation()
                )
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, "resource_unavailable")
            send.assert_not_called()

    def test_unreachable_server_before_dispatch_is_unavailable_and_nothing_is_sent(self):
        # LM Studio closed or silent: the model list read fails before anything is sent,
        # so the outcome is definite, not the uncertain timeout or transport_failed.
        for failure in ("transport_failed", "timeout"):
            with (
                self.subTest(failure=failure),
                patch.object(
                    discovery, "request_json", side_effect=LmStudioHttpTransportError(failure)
                ),
                patch.object(runtime, "request_json") as send,
            ):
                result = runtime.handle_model_infer(
                    SimpleNamespace(payload=request()), invocation()
                )
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, "provider_unavailable")
            send.assert_not_called()

    def test_failure_is_sanitized_without_retry(self):
        for failure, code in (
            (LmStudioHttpTransportError("timeout"), "timeout"),
            (LmStudioHttpTransportError("authentication_failed"), "authentication_failed"),
            (RuntimeError("private response"), "provider_failed"),
        ):
            with (
                self.subTest(code=code),
                patch.object(discovery, "request_json", return_value=catalog()),
                patch.object(runtime, "request_json", side_effect=failure) as send,
            ):
                result = runtime.handle_model_infer(
                    SimpleNamespace(payload=request()), invocation()
                )
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, code)
            self.assertNotIn("private", str(result))
            send.assert_called_once()

    def test_custom_identifier_is_sent_exactly_and_its_model_key_may_answer(self):
        rows = {"models": [llm("publisher/weights", instances=("my-instance",))]}
        payload = request() | {"model": {"requested_model_id": "my-instance"}}
        with (
            patch.object(discovery, "request_json", return_value=rows),
            patch.object(
                runtime, "request_json", return_value=response(model="publisher/weights")
            ) as send,
        ):
            result = runtime.handle_model_infer(SimpleNamespace(payload=payload), invocation())
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertEqual(send.call_args.kwargs["payload"]["model"], "my-instance")

    def test_usage_is_optional_and_malformed_usage_is_ignored(self):
        for usage in (None, {"prompt_tokens": -1, "completion_tokens": 2}, "private"):
            raw = response()
            if usage is None:
                del raw["usage"]
            else:
                raw["usage"] = usage
            ctx = invocation()
            runtime.record_usage(ctx, raw)
            ctx.record_native_stats.assert_not_called()
