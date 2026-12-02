from __future__ import annotations

import base64
import hashlib
import json
import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.models.infer_v1 import MODEL_INFER_REQUEST_SCHEMA_ID
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

import anthropic_provider as provider
from anthropic_discovery import catalog_payload, resolve_options
from anthropic_messages import (
    CATALOG_URL,
    CONNECTION_TYPE_ID,
    MESSAGES_URL,
    PROVIDER_ID,
    AnthropicProviderError,
    decode_json,
    request_payload,
    response_payload,
)
from branespace_anthropic_http_transport import AnthropicHttpTransportError

MODEL = "a-new-model-with-no-plugin-update"
PRIVATE = "not-a-real-private-api-key"


def request():
    return {
        "schema_version": 1,
        "input": [{"type": "text", "text": "hello"}],
        "model": {"requested_model_id": MODEL},
    }


def response():
    return {
        "type": "message",
        "role": "assistant",
        "model": MODEL,
        "content": [{"type": "text", "text": "hello back"}],
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 3, "output_tokens": 4},
    }


def context():
    connection = SimpleNamespace(
        settings={},
        connection_id="connection-1",
        require_secret=Mock(return_value=SimpleNamespace(reveal=lambda: PRIVATE)),
    )
    return SimpleNamespace(
        require_default_connection=Mock(return_value=connection),
        require_bound_connection=Mock(return_value=connection),
        record_native_stats=Mock(),
    )


def catalog():
    return {
        "data": [
            {
                "type": "model",
                "id": MODEL,
                "display_name": "New model",
                "created_at": "2026-09-29T12:00:00Z",
                "capabilities": {},
            }
        ],
        "has_more": False,
        "first_id": MODEL,
        "last_id": MODEL,
    }


class AnthropicInferenceTests(unittest.TestCase):
    def test_effort_uses_positive_model_metadata_and_preserves_other_output_options(self):
        from anthropic_context import apply_effort
        metadata = {"capabilities":{"effort":{"supported":True,"high":{"supported":True},
                                              "low":{"supported":False}}}}
        for level, expected in (("high","high"),("low",None),("max",None),(None,None)):
            native = {"output_config":{"format":"fixture"}}
            apply_effort(native, metadata, level)
            self.assertEqual(native["output_config"].get("effort"), expected)
            self.assertEqual(native["output_config"]["format"], "fixture")
        native = {}
        apply_effort(native, {"capabilities":{"effort":{"supported":False,"high":{"supported":True}}}}, "high")
        self.assertEqual(native, {})

    def test_new_model_roundtrip_exact_headers_and_final_text(self):
        ctx = context()
        with patch.object(
            provider,
            "run_anthropic_http_transport_process",
            return_value=json.dumps(response()).encode(),
        ) as transport:
            result = provider.handle_model_infer(SimpleNamespace(payload=request()), ctx)
        self.assertEqual(result["output"], [{"type": "text", "text": "hello back"}])
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(result["usage"], {})
        self.assertEqual(result["provider_trace"]["provider_id"], PROVIDER_ID)
        native_request = transport.call_args.args[0]
        self.assertEqual(native_request.full_url, MESSAGES_URL)
        self.assertEqual(native_request.get_header("X-api-key"), PRIVATE)
        self.assertEqual(native_request.get_header("Anthropic-version"), "2023-06-01")
        native = json.loads(native_request.data)
        self.assertEqual(native["model"], MODEL)
        self.assertEqual(native["max_tokens"], 4096)
        self.assertEqual(native["messages"], [{"role": "user", "content": request()["input"]}])
        self.assertIs(native["stream"], False)
        self.assertNotIn("thinking", native)
        ctx.require_default_connection.assert_called_once_with(CONNECTION_TYPE_ID)
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 3, "ai.tokens.output": 4}
        )
        self.assertNotIn(PRIVATE, repr(result))

    def test_contextual_order_and_complete_bytes_are_preserved(self):
        payload = request()
        data = b"synthetic-image"
        artifact = {
            "type": "artifact",
            "artifact_id": str(uuid.uuid4()),
            "artifact_version_id": str(uuid.uuid4()),
            "content_object_id": hashlib.sha256(data).hexdigest(),
            "display_name": "fixture.png",
            "media_type": "image/png",
            "size_bytes": len(data),
            "encoding": "base64",
            "data": base64.b64encode(data).decode(),
        }
        payload["input"] += [artifact, {"type": "text", "text": "after"}]
        payload["generation"] = {"max_output_tokens": 77}
        native, schema = request_payload(payload)
        self.assertEqual(schema, "model.infer.request.contextual.v1")
        self.assertEqual(native["max_tokens"], 77)
        content = native["messages"][0]["content"]
        self.assertEqual([block["type"] for block in content], ["text", "image", "text"])
        self.assertEqual(content[1]["source"]["data"], artifact["data"])
        artifact["media_type"] = "application/pdf"
        with patch.object(provider, "run_anthropic_http_transport_process") as transport:
            result = provider.handle_model_infer(SimpleNamespace(payload=payload), context())
        self.assertEqual(result.code.value, "request_rejected")
        transport.assert_not_called()

    def test_invalid_closed_requests_and_missing_selection_do_not_access_secrets(self):
        for change in (
            {"tool_definitions": []},
            {"model": {}},
            {"generation": {"temperature": 0.2}},
            {"input": None},
        ):
            with self.subTest(change=change):
                payload = request() | change
                ctx = context()
                with patch.object(provider, "run_anthropic_http_transport_process") as transport:
                    result = provider.handle_model_infer(SimpleNamespace(payload=payload), ctx)
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result.code.value, "request_rejected")
                ctx.require_default_connection.assert_not_called()
                transport.assert_not_called()

    def test_connection_denial_and_foreign_endpoint_dispatch_nothing(self):
        for foreign in (False, True):
            ctx = context()
            if foreign:
                ctx.require_default_connection.return_value.settings = {
                    "base_url": "https://other.invalid"
                }
            else:
                ctx.require_default_connection.side_effect = RuntimeError(PRIVATE)
            with patch.object(provider, "run_anthropic_http_transport_process") as transport:
                result = provider.handle_model_infer(SimpleNamespace(payload=request()), ctx)
            self.assertEqual(result.code.value, "access_denied")
            self.assertNotIn(PRIVATE, repr(result))
            transport.assert_not_called()

    def test_transport_failure_is_typed_sanitized_and_never_retried(self):
        for code in (
            "timeout",
            "rate_or_quota_limited",
            "transport_failed",
            "authentication_failed",
            "provider_unavailable",
        ):
            with (
                self.subTest(code=code),
                patch.object(
                    provider,
                    "run_anthropic_http_transport_process",
                    side_effect=AnthropicHttpTransportError(code),
                ) as transport,
            ):
                result = provider.handle_model_infer(SimpleNamespace(payload=request()), context())
                self.assertEqual(result.code.value, code)
                self.assertEqual(transport.call_count, 1)

    def test_thinking_is_not_output_and_stop_states_are_preserved(self):
        for reason, expected in (
            ("end_turn", "complete"),
            ("max_tokens", "max_output_tokens"),
            ("refusal", "provider_stopped"),
        ):
            data = response()
            data["content"][:0] = [
                {"type": "thinking", "thinking": PRIVATE, "signature": PRIVATE},
                {"type": "redacted_thinking", "data": PRIVATE},
            ]
            data["stop_reason"] = reason
            result = response_payload(data, request_schema=MODEL_INFER_REQUEST_SCHEMA_ID)
            self.assertEqual(result["stop_reason"], expected)
            self.assertNotIn(PRIVATE, repr(result))

    def test_truncated_thinking_without_final_text_preserves_completion_state(self):
        data = response() | {
            "stop_reason": "max_tokens",
            "content": [{"type": "thinking", "thinking": PRIVATE, "signature": PRIVATE}],
        }
        result = response_payload(data, request_schema=MODEL_INFER_REQUEST_SCHEMA_ID)
        self.assertEqual(result["stop_reason"], "max_output_tokens")
        self.assertEqual(result["output"], [{"type": "text", "text": ""}])
        self.assertNotIn(PRIVATE, repr(result))

    def test_tool_and_server_blocks_or_missing_final_text_are_rejected(self):
        for content, stop in (
            ([{"type": "tool_use", "id": "id", "name": "f", "input": {}}], "tool_use"),
            ([{"type": "thinking", "thinking": "reason", "signature": "sig"}], "end_turn"),
            ([{"type": "server_tool_use"}], "pause_turn"),
            ([{"type": "text", "text": "unfinished"}], None),
        ):
            data = response() | {"content": content, "stop_reason": stop}
            with patch.object(
                provider,
                "run_anthropic_http_transport_process",
                return_value=json.dumps(data).encode(),
            ) as transport:
                result = provider.handle_model_infer(SimpleNamespace(payload=request()), context())
            self.assertEqual(result.code.value, "provider_failed")
            self.assertEqual(transport.call_count, 1)

    def test_duplicate_nonfinite_and_malformed_json_are_rejected(self):
        for data in (b'{"type":"message","type":"error"}', b'{"value":NaN}', b"[]", b"\xff"):
            with self.subTest(data=data), self.assertRaises(AnthropicProviderError):
                decode_json(data)


class AnthropicDiscoveryTests(unittest.TestCase):
    def test_onboarding_urls_all_fetch_the_fixed_catalog(self):
        query = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=7)
        for endpoint in (None, "https://api.anthropic.com", "https://api.anthropic.com/v1", MESSAGES_URL):
            spellings = (None,) if endpoint is None else (endpoint, endpoint + "/")
            for value in spellings:
                ctx = context()
                if value is not None:
                    ctx.require_bound_connection.return_value.settings = {"base_url": value}
                with self.subTest(value=value), patch.object(
                    provider, "run_anthropic_http_transport_process", return_value=json.dumps(catalog()).encode()
                ) as transport:
                    result = provider.resolve_catalog(query, ctx)
                    self.assertEqual(result["models"][0]["model_id"], MODEL)
                    self.assertEqual(transport.call_count, 1)
                    self.assertEqual(transport.call_args.args[0].full_url, CATALOG_URL)
                    self.assertEqual(transport.call_args.args[0].get_method(), "GET")

    def test_unrecognized_urls_stop_before_reading_the_key(self):
        query = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=7)
        for value in ("https://other.invalid", MESSAGES_URL + "/unrecognized", MESSAGES_URL + "?q=1",
                      "http://api.anthropic.com", "https://api.anthropic.com:444", [], ""):
            ctx = context()
            ctx.require_bound_connection.return_value.settings = {"base_url": value}
            with self.subTest(value=value), patch.object(provider, "run_anthropic_http_transport_process") as transport:
                with self.assertRaises(AnthropicProviderError):
                    provider.resolve_catalog(query, ctx)
                ctx.require_bound_connection.return_value.require_secret.assert_not_called()
                transport.assert_not_called()

    def test_secretless_options_have_no_default_or_model_name_list(self):
        ctx = Mock()
        for model in (None, MODEL, "arbitrary-future-model-500"):
            result = resolve_options(SimpleNamespace(requested_model_id=model, max_options=3), ctx)
            self.assertEqual(len(result["options"]), 0 if model is None else 1)
            if model is not None:
                self.assertEqual(result["options"][0]["model_id"], model)
        self.assertEqual(ctx.mock_calls, [])

    def test_scoped_live_catalog_is_bounded_and_not_a_compatibility_claim(self):
        ctx = context()
        query = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=7)
        with patch.object(
            provider,
            "run_anthropic_http_transport_process",
            return_value=json.dumps(catalog()).encode(),
        ) as transport:
            first = provider.resolve_catalog(query, ctx)
            provider.resolve_catalog(query, ctx)
        self.assertEqual(ctx.require_bound_connection.call_count, 2)
        self.assertEqual(transport.call_count, 2)
        self.assertEqual(transport.call_args.args[0].full_url, CATALOG_URL)
        self.assertEqual(transport.call_args.args[0].get_method(), "GET")
        self.assertEqual(
            transport.call_args.kwargs, {"timeout": 10.0, "max_response_bytes": 4 * 1024 * 1024}
        )
        self.assertEqual(first["models"][0]["model_id"], MODEL)
        self.assertEqual(first["models"][0]["classification"], "account_available")
        self.assertIsInstance(first["models"][0]["created_at"], int)
        self.assertNotIn(PRIVATE, repr(first))

    def test_malformed_duplicate_and_oversized_catalogs_are_rejected(self):
        cases = []
        duplicate = catalog()
        duplicate["data"] *= 2
        cases.append(duplicate)
        invalid_date = catalog()
        invalid_date["data"][0]["created_at"] = "invalid"
        cases.append(invalid_date)
        oversized = catalog()
        oversized["data"] *= 257
        cases.append(oversized)
        cases += [catalog() | {"has_more": "false"}, catalog() | {"data": {}}]
        for data in cases:
            with self.assertRaises(AnthropicProviderError):
                catalog_payload(data, maximum=256)

    def test_discovery_failure_is_sanitized_and_never_retried(self):
        query = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=7)
        with (
            patch.object(
                provider, "run_anthropic_http_transport_process", side_effect=RuntimeError(PRIVATE)
            ) as transport,
            self.assertRaises(AnthropicProviderError) as raised,
        ):
            provider.resolve_catalog(query, context())
        self.assertNotIn(PRIVATE, str(raised.exception))
        self.assertEqual(transport.call_count, 1)

    def test_registration_matches_manifest_without_unimplemented_claims(self):
        from pathlib import Path

        ctx = Mock()
        provider.register(ctx)
        manifest = json.loads((Path(__file__).parents[1] / "plugin.json").read_text())
        self.assertEqual(manifest["entrypoints"]["python"], "anthropic_provider:register")
        self.assertEqual(manifest["version"], "0.1.4")
        refs = manifest["capabilities"]["provides"][0]["contract_references"]
        self.assertEqual(
            {call.kwargs["contract_id"] for call in ctx.declare_provider_contract.call_args_list},
            {ref["contract_id"] for ref in refs},
        )
        self.assertEqual(len(refs), 3)
        ctx.declare_model_tool_contract_compatibility.assert_not_called()
        self.assertEqual(ctx.provide_capability.call_args.kwargs["provider_id"], PROVIDER_ID)


if __name__ == "__main__":
    unittest.main()


class AnthropicContextPreparationTests(unittest.TestCase):
    def test_oversized_counter_body_preserves_facts_without_disclosing_context(self):
        from anthropic_context import prepare_model_request

        payload = request()
        payload["input"] = [{"type": "text", "text": "long context " * 1000}]
        with (
            patch("branespace_anthropic_http_transport._HTTP_TRANSPORT_MAX_INPUT_BYTES", 90000),
            patch.object(
                provider,
                "run_anthropic_http_transport_process",
                return_value=b'{"id":"resolved-model","max_input_tokens":200000}',
            ) as transport,
        ):
            prepared = prepare_model_request(SimpleNamespace(payload=payload), context())
        self.assertEqual(transport.call_count, 1)
        self.assertIn("/v1/models/", transport.call_args.args[0].full_url)
        self.assertIsNone(prepared.measurement.input_tokens)
        self.assertEqual(prepared.measurement.kind, "unsupported")
        self.assertEqual(prepared.facts.context_window_tokens, 200000)

    def test_counted_native_input_and_dispatched_input_are_identical(self):
        from branespace.app.services.governance.connection_context.native_model import (
            NativeModelRequestCustody,
        )

        from anthropic_context import prepare_model_request

        payload = request()
        ctx = context()
        with patch.object(
            provider,
            "run_anthropic_http_transport_process",
            side_effect=[
                json.dumps({"max_input_tokens": 200000, "max_tokens": 64000}).encode(),
                json.dumps({"input_tokens": 37}).encode(),
            ],
        ) as transport:
            prepared = prepare_model_request(SimpleNamespace(payload=payload), ctx)
        counted = json.loads(transport.call_args.args[0].data)
        self.assertEqual(counted["messages"], prepared.native_request["messages"])
        self.assertNotIn("max_tokens", counted)
        self.assertEqual(prepared.measurement.input_tokens, 37)
        self.assertEqual(prepared.measurement.kind, "estimated")
        self.assertEqual(prepared.facts.context_window_tokens, 200000)
        custody = NativeModelRequestCustody(prepared)
        ctx.model_request_prepared = True
        ctx.consume_prepared_model_request = custody.consume
        with patch.object(
            provider,
            "run_anthropic_http_transport_process",
            return_value=json.dumps(response()).encode(),
        ) as send:
            provider.handle_model_infer(SimpleNamespace(payload=payload), ctx)
        self.assertEqual(json.loads(send.call_args.args[0].data), dict(prepared.native_request))
        custody.require_consumed()

    def test_false_token_count_is_not_zero(self):
        from branespace.plugin_api.model_context import ContextBudgetError

        from anthropic_context import prepare_model_request

        with (
            patch.object(
                provider,
                "run_anthropic_http_transport_process",
                side_effect=[
                    b"{}",
                    b'{"input_tokens":false}',
                ],
            ),
            self.assertRaises(ContextBudgetError),
        ):
            prepare_model_request(SimpleNamespace(payload=request()), context())

    def test_reported_window_reserves_output_before_input_admission(self):
        from branespace.plugin_api.model_context import (
            ContextBudgetPolicy,
            ModelContextTarget,
            resolve_context_budget,
        )

        from anthropic_context import prepare_model_request

        with patch.object(
            provider,
            "run_anthropic_http_transport_process",
            side_effect=[
                b'{"max_input_tokens":200000,"max_tokens":64000}',
                b'{"input_tokens":150000}',
            ],
        ):
            prepared = prepare_model_request(SimpleNamespace(payload=request()), context())
        policy = ContextBudgetPolicy(
            "fixture",
            32000,
            64000,
            15,
            70,
            preparation_source_bytes=1048576,
            output_reserve_percent=50,
        )
        budget = resolve_context_budget(
            ModelContextTarget("provider", "connection", "model", "release"),
            prepared.facts,
            policy,
            output_tokens=64000,
        )
        self.assertEqual(budget.input_token_limit, 136000)
        self.assertFalse(prepared.measurement.fits(budget))
