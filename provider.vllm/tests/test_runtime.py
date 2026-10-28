import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from test_protocol import MODEL, request, response

from vllm_provider import api, runtime
from vllm_provider.transport import VllmHttpTransportError


def context():
    return SimpleNamespace(
        require_default_connection=Mock(return_value=SimpleNamespace(settings={})),
        record_native_stats=Mock(),
    )


class RuntimeTests(unittest.TestCase):
    def test_inert_registration_matches_manifest_and_does_not_claim_tools(self):
        ctx = Mock()
        with patch.object(api, "request_json") as send:
            runtime.register(ctx)
        send.assert_not_called()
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
        self.assertEqual(
            ctx.declare_model_inference_authority.call_args.kwargs["data_egress_class"],
            "local_process",
        )

    def test_dispatch_uses_prepared_native_payload_and_records_native_usage(self):
        ctx = context()
        ctx.model_request_prepared = True
        prepared = {"model": MODEL, "messages": [{"role": "user", "content": "sealed input"}]}
        ctx.consume_prepared_model_request = Mock(return_value=prepared)
        raw = response()
        raw["usage"] = {"prompt_tokens": 12, "completion_tokens": 4}
        with (
            patch.object(runtime, "model_cards", return_value={MODEL: {"id": MODEL}}),
            patch.object(runtime, "request_json", return_value=raw) as send,
        ):
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), ctx)
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertIs(send.call_args.kwargs["payload"], prepared)
        self.assertEqual(send.call_args.kwargs["path"], "v1/chat/completions")
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )

    def test_failure_is_sanitized_without_retry(self):
        for failure in (VllmHttpTransportError("timeout"), RuntimeError("private response")):
            with (
                patch.object(runtime, "model_cards", return_value={MODEL: {"id": MODEL}}),
                patch.object(runtime, "request_json", side_effect=failure) as send,
            ):
                result = runtime.handle_model_infer(SimpleNamespace(payload=request()), context())
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertNotIn("private", str(result))
            send.assert_called_once()

    def test_advertised_alias_response_preserves_exact_requested_selection(self):
        cards = {
            name: {"id": name, "root": "/models/weights", "max_model_len": 4096}
            for name in (MODEL, "primary-alias")
        }
        raw = response()
        raw["model"] = "primary-alias"
        with (
            patch.object(runtime, "model_cards", return_value=cards),
            patch.object(runtime, "request_json", return_value=raw) as send,
        ):
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), context())
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertEqual(send.call_args.kwargs["payload"]["model"], MODEL)
