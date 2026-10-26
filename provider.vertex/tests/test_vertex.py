import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

import vertex_provider.api as api
import vertex_provider.discovery as discovery
import vertex_provider.runtime as provider
import vertex_provider.transport as transport

MODEL = "gemini-model"
SETTINGS = {"project_id": "example-project", "location": "global"}
URL = "https://aiplatform.googleapis.com/v1/projects/example-project/locations/global/publishers/google/models/gemini-model:generateContent"
RESPONSE = {
    "candidates": [
        {"content": {"role": "model", "parts": [{"text": "Answer"}]}, "finishReason": "STOP"}
    ]
}


def request():
    return SimpleNamespace(
        payload={
            "schema_version": 1,
            "input": [{"type": "text", "text": "First"}, {"type": "text", "text": "Second"}],
            "model": {"requested_model_id": MODEL},
            "generation": {"max_output_tokens": 77},
        }
    )


def context():
    connection = SimpleNamespace(
        settings=SETTINGS.copy(),
        require_secret=Mock(
            return_value=SimpleNamespace(reveal=Mock(return_value="private-test-credential"))
        ),
    )
    return SimpleNamespace(
        require_default_connection=Mock(return_value=connection), record_native_stats=Mock()
    )


class ProviderTests(unittest.TestCase):
    def test_inert_registration_matches_exact_manifest(self):
        ctx = Mock()
        with patch.object(api, "request_json") as send:
            provider.register(ctx)
        send.assert_not_called()
        self.assertEqual(ctx.provide_capability.call_args.kwargs["provider_id"], api.PROVIDER_ID)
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

    def test_exact_native_dispatch_and_closed_response(self):
        ctx = context()
        with patch.object(provider, "request_json", return_value=RESPONSE) as send:
            result = provider.handle_model_infer(request(), ctx)
        self.assertEqual(result["output"][0]["text"], "Answer")
        self.assertEqual(result["provider_trace"]["provider_plugin_id"], api.PLUGIN_ID)
        sent = send.call_args.kwargs
        self.assertEqual(
            api.endpoint(ctx.require_default_connection.return_value, sent["path"]), URL
        )
        self.assertIn("First", json.dumps(sent["payload"]))
        self.assertIn("Second", json.dumps(sent["payload"]))
        self.assertNotIn("private-test-credential", json.dumps(sent["payload"]))
        send.assert_called_once()

    def test_malformed_response_is_not_success_and_never_retried(self):
        for raw in ({}, {"error": "private-diagnostic"}, {"choices": []}):
            with (
                self.subTest(raw=raw),
                patch.object(provider, "request_json", return_value=raw) as send,
            ):
                result = provider.handle_model_infer(request(), context())
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertNotIn("private", str(result))
            send.assert_called_once()

    def test_timeout_is_typed_without_retry_or_raw_details(self):
        with patch.object(
            provider, "request_json", side_effect=transport.VertexHttpTransportError("timeout")
        ) as send:
            result = provider.handle_model_infer(request(), context())
        self.assertIsInstance(result, CapabilityProviderFailure)
        send.assert_called_once()

    def test_bad_model_is_rejected_before_connection_or_transport(self):
        req = request()
        req.payload["model"]["requested_model_id"] = "../?credential=private"
        ctx = context()
        with patch.object(provider, "request_json") as send:
            result = provider.handle_model_infer(req, ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        ctx.require_default_connection.assert_not_called()
        send.assert_not_called()

    def test_parent_and_child_enforce_same_closed_destination(self):
        namespace = {"__name__": "transport_test"}
        source = transport._HTTP_TRANSPORT_CHILD_PROGRAM.replace("raise SystemExit(main())", "")
        exec(compile(source, "transport_child", "exec"), namespace)
        for url in (URL,):
            transport._require_vertex_url(url)
            namespace["require_url"](url)
        for url in (
            "http://127.0.0.1:8080/private",
            "https://evil.invalid/",
            URL + "?secret=x",
            URL.replace("https://", "https://user:pass@"),
        ):
            with self.subTest(url=url), self.assertRaises(transport.VertexHttpTransportError):
                transport._require_vertex_url(url)
            with self.assertRaises(ValueError):
                namespace["require_url"](url)

    def test_context_never_invents_capacity_and_binds_whole_request(self):
        with patch.object(provider, "request_json", return_value={"totalTokens": 23}):
            prepared = provider.prepare_model_request(request(), context())
        self.assertIsNone(prepared.facts.context_window_tokens)
        self.assertIsNone(prepared.facts.input_token_limit)
        prepared.require_core_request(request().payload)
        changed = request()
        changed.payload["input"].append({"type": "text", "text": "more"})
        with self.assertRaises(ValueError):
            prepared.require_core_request(changed.payload)

    def test_core_measurement_session_receives_the_exact_connection_binding(self):
        from branespace.app.services.extensions.runtime import ProviderHandlerReference
        from branespace.app.services.models.context import measurement
        from branespace.kernel.domain.capabilities.capability_invocations import (
            CapabilityInvocationRequestEnvelope,
        )
        from branespace.kernel.domain.models.model_inference_authority import (
            ModelInferenceAuthorityScope,
        )
        from branespace.kernel.domain.substrate.connections import (
            ConnectionRecord,
            ConnectionStatus,
        )

        record = ConnectionRecord(
            connection_id="conn_" + "a" * 32,
            display_name="Synthetic account",
            connection_type_id=api.CONNECTION_TYPE,
            declaring_plugin_id=api.PLUGIN_ID,
            connection_type_digest="sha256:" + "a" * 64,
            status=ConnectionStatus.ACTIVE,
            settings=SETTINGS,
            secret_refs={},
            created_at="2026-10-25T00:00:00Z",
            updated_at="2026-10-25T00:00:00Z",
        )
        binding = context().require_default_connection.return_value

        def scoped_context(**kwargs):
            def resolve(connection_type):
                self.assertEqual(connection_type, api.CONNECTION_TYPE)
                kwargs["connection_record_validator"](record)
                return binding

            return SimpleNamespace(
                require_default_connection=resolve, _invalidate_operation_scope=Mock()
            )

        envelope = CapabilityInvocationRequestEnvelope(
            invocation_id="fixture",
            command_name="model.infer",
            command_origin="local.cli",
            caller_plugin_id="fixture.consumer",
            capability_name="model.infer",
            requested_provider_id=api.PROVIDER_ID,
            selected_provider_id=api.PROVIDER_ID,
            selected_provider_plugin_id=api.PLUGIN_ID,
            selected_capability_name="model.infer",
            selected_risk_class="high",
            payload=request().payload,
        )
        scope = ModelInferenceAuthorityScope.from_parts(
            provider_id=api.PROVIDER_ID,
            provider_plugin_id=api.PLUGIN_ID,
            provider_class="cloud_api",
            model_id=MODEL,
            data_egress_class="external_provider",
            connection_type_id=api.CONNECTION_TYPE,
        )
        handler = ProviderHandlerReference(
            api.PROVIDER_ID,
            api.PLUGIN_ID,
            "model.infer",
            provider.handle_model_infer,
            accepts_context=True,
            model_request_preparer=provider.prepare_model_request,
        )
        session = measurement.ModelMeasurementSession(
            home=Path("."),
            roots=(),
            storage_provider=None,
            handler=handler,
            envelope=envelope,
            authority_scope=scope,
            require_current=Mock(),
            release_revision="fixture-release",
            vault=object(),
        )
        with (
            patch.object(measurement, "ProviderInvocationContext", side_effect=scoped_context),
            patch.object(provider, "request_json", return_value={"totalTokens": 23}),
        ):
            prepared = session.prepare(envelope.payload)
        session.require_dispatch(prepared)
        self.assertEqual(session.target.connection_id, record.connection_id)
        self.assertIsNone(prepared.facts.context_window_tokens)

    def test_structured_inference_enforces_exact_schema_without_retry(self):
        req = request()
        req.payload["result_schema"] = {
            "schema_language": "model.result_schema.v1",
            "schema_canonical_json": (
                '{"additionalProperties":false,"properties":{"memory":{"type":"string"}},'
                '"required":["memory"],"type":"object"}'
            ),
            "max_result_bytes": 256,
        }
        cases = (
            ('{"memory":"fact"}', True),
            ('{"memory":2}', False),
            ('{"memory":"a","memory":"b"}', False),
        )
        for text, accepted in cases:
            response = json.loads(json.dumps(RESPONSE).replace('"Answer"', json.dumps(text)))
            with (
                self.subTest(text=text),
                patch.object(provider, "request_json", return_value=response) as send,
            ):
                result = provider.handle_model_infer(req, context())
            if accepted:
                self.assertEqual(result["outcome"], "complete")
                self.assertEqual(result["value_canonical_json"], text)
                self.assertIn(
                    req.payload["result_schema"]["schema_canonical_json"],
                    json.dumps(send.call_args.kwargs["payload"]).replace('\\"', '"'),
                )
            else:
                self.assertIsInstance(result, CapabilityProviderFailure)
            send.assert_called_once()

    def test_options_do_not_access_secrets_or_network(self):
        ctx = Mock()
        with patch.object(api, "request_json") as send:
            result = discovery.resolve_model_options(
                SimpleNamespace(requested_model_id=MODEL, max_options=1), ctx
            )
        self.assertEqual(result["options"][0]["model_id"], MODEL)
        self.assertEqual(ctx.mock_calls, [])
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
