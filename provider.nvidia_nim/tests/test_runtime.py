"""Registration and one-dispatch execution; synthetic transport only."""

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import (
    CHAT_URL,
    MODEL,
    PRIVATE,
    TEXT_MODEL,
    TOOL_MODEL,
    connection,
    context,
    instruction_request,
    request,
    response,
    tool_call,
    tool_request,
    unified_request,
)
from test_structured import request as structured_request

from nvidia_nim_provider import api, runtime
from nvidia_nim_provider.api import CONNECTION_TYPE, PROVIDER_ID
from nvidia_nim_provider.catalog import OUTPUT_TOKEN_LIMITS
from nvidia_nim_provider.transport import NvidiaNimHttpTransportError

MANIFEST = json.loads((Path(__file__).parents[1] / "plugin.json").read_text())


def prepare(payload, ctx):
    # Preparation is local: it never reaches the transport.
    with patch.object(api, "run_nvidia_nim_http_transport_process") as send:
        prepared = runtime.prepare_model_request(SimpleNamespace(payload=payload), ctx)
    send.assert_not_called()
    return prepared


def infer(payload, ctx, raw=None, **transport):
    options = transport or {"return_value": json.dumps(response() if raw is None else raw).encode()}
    with patch.object(api, "run_nvidia_nim_http_transport_process", **options) as send:
        result = runtime.handle_model_infer(SimpleNamespace(payload=payload), ctx)
    return result, send


class RegistrationTests(unittest.TestCase):
    def test_inert_registration_matches_the_manifest_and_external_egress(self):
        ctx = Mock()
        with patch.object(api, "run_nvidia_nim_http_transport_process") as send:
            runtime.register(ctx)
        send.assert_not_called()
        self.assertEqual(MANIFEST["entrypoints"]["python"], "nvidia_nim_provider.runtime:register")
        self.assertEqual(MANIFEST["version"], "0.1.0")
        declared = {
            (ref["contract_id"], ref["contract_digest"])
            for capability in MANIFEST["capabilities"]["provides"]
            for ref in capability["contract_references"]
        }
        actual = {
            (call.kwargs["contract_id"], call.kwargs["contract_digest"])
            for call in ctx.declare_provider_contract.call_args_list
        }
        self.assertEqual(declared, actual)
        self.assertEqual(len(actual), 6)
        self.assertEqual(ctx.provide_capability.call_count, 1)
        self.assertEqual(ctx.provide_capability.call_args.kwargs["provider_id"], PROVIDER_ID)
        self.assertEqual(ctx.provide_capability.call_args.kwargs["risk_class"], "high")
        authority = ctx.declare_model_inference_authority.call_args.kwargs
        self.assertEqual(
            (
                authority["provider_class"],
                authority["data_egress_class"],
                authority["connection_type_id"],
            ),
            ("cloud_api", "external_provider", CONNECTION_TYPE),
        )
        # One documented model, three tool contracts.
        self.assertEqual(ctx.declare_model_tool_contract_compatibility.call_count, 3)
        ctx.declare_model_embedding_authority.assert_not_called()
        connection_type = MANIFEST["connection_types"][0]
        self.assertEqual(connection_type["id"], CONNECTION_TYPE)
        self.assertEqual(set(connection_type["secret_requirements"]), {"api_key"})
        self.assertTrue(connection_type["secret_requirements"]["api_key"]["required"])
        self.assertEqual(
            set(connection_type["settings_schema"]["properties"]), set(api.SETTING_NAMES)
        )


class InferenceTests(unittest.TestCase):
    def test_roundtrip_sends_exact_body_and_bearer_key_once_and_records_usage(self):
        ctx = context()
        result, send = infer(request(), ctx)
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])
        send.assert_called_once()
        outgoing = send.call_args.args[0]
        self.assertEqual((outgoing.full_url, outgoing.get_method()), (CHAT_URL, "POST"))
        self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + PRIVATE)
        self.assertEqual(outgoing.get_header("Content-type"), "application/json")
        self.assertEqual(json.loads(outgoing.data)["model"], MODEL)
        self.assertEqual(send.call_args.kwargs["timeout"], runtime.INFERENCE_TIMEOUT_SECONDS)
        ctx.require_default_connection.assert_called_once_with(CONNECTION_TYPE)
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )
        self.assertNotIn(PRIVATE, repr(result))

    def test_prepared_dispatch_consumes_the_measured_request_exactly(self):
        ctx = context()
        prepared = prepare(request(), ctx)
        custody = NativeModelRequestCustody(prepared)
        ctx.model_request_prepared = True
        ctx.consume_prepared_model_request = custody.consume
        result, send = infer(request(), ctx)
        custody.require_consumed()
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(json.loads(send.call_args.args[0].data), dict(prepared.native_request))
        ctx.consume_prepared_model_request = Mock(side_effect=ValueError("already consumed"))
        failed, again = infer(request(), ctx)
        self.assertEqual(failed.code.value, "access_denied")
        again.assert_not_called()

    def test_prepared_request_is_consumed_before_any_connection_refusal(self):
        # Core records an unconsumed prepared request as outcome_unknown. A refusal
        # before dispatch must stay a definite access_denied with nothing sent.
        for refusal in ("connection", "settings", "secret"):
            with self.subTest(refusal=refusal):
                ctx = context()
                prepared = prepare(request(), ctx)
                custody = NativeModelRequestCustody(prepared)
                ctx.model_request_prepared = True
                ctx.consume_prepared_model_request = custody.consume
                if refusal == "connection":
                    ctx.require_default_connection.side_effect = RuntimeError(PRIVATE)
                elif refusal == "settings":
                    ctx.require_default_connection.return_value = connection(
                        base_url="https://proxy.invalid/v1"
                    )
                else:
                    ctx.require_default_connection.return_value.require_secret.side_effect = (
                        RuntimeError(PRIVATE)
                    )
                result, send = infer(request(), ctx)
                self.assertEqual(result.code.value, "access_denied")
                self.assertNotIn(PRIVATE, repr(result))
                send.assert_not_called()
                custody.require_consumed()

    def test_a_rejected_round_stays_a_closed_failure_for_every_request_kind(self):
        # NVIDIA documents no failed-generation shape, so no HTTP 400 is ever
        # reinterpreted as the model's own malformed proposal.
        rejected = {"side_effect": NvidiaNimHttpTransportError("request_rejected")}
        for payload in (
            tool_request(),
            instruction_request(),
            unified_request(),
            request(),
            structured_request(),
        ):
            with self.subTest(schema_version=payload["schema_version"]):
                ctx = context()
                result, send = infer(payload, ctx, **rejected)
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result.code.value, "request_rejected")
                send.assert_called_once()
                ctx.record_native_stats.assert_not_called()

    def test_tool_round_returns_a_proposal_and_a_wildcard_is_rejected(self):
        raw = response(None, "tool_calls", model=TOOL_MODEL, tool_calls=[tool_call()])
        result, send = infer(tool_request(), context(), raw)
        self.assertEqual(result["response_kind"], "tool_proposal")
        self.assertIs(json.loads(send.call_args.args[0].data)["parallel_tool_calls"], False)
        ctx = context()
        rejected, send = infer(tool_request(model="gpt-oss-*"), ctx)
        self.assertEqual(rejected.code.value, "request_rejected")
        send.assert_not_called()
        ctx.require_default_connection.assert_not_called()

    def test_invalid_requests_are_rejected_before_connection_or_secret_access(self):
        for change in (
            {"tool_definitions": []},
            {"model": {}},
            {"generation": {"temperature": 0.2}},
            {"input": None},
        ):
            with self.subTest(change=change):
                ctx = context()
                result, send = infer(request() | change, ctx)
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result.code.value, "request_rejected")
                ctx.require_default_connection.assert_not_called()
                send.assert_not_called()

    def test_more_output_than_a_documented_cap_is_refused_before_anything_is_sent(self):
        # Core's prepared requests stay within the cap; Core's memory retention, for
        # one, passes its own max_output_tokens through without preparation.
        builders = {
            "text": lambda model, tokens: request(model=model, max_output_tokens=tokens),
            "structured": lambda model, tokens: (
                structured_request(model=model) | {"generation": {"max_output_tokens": tokens}}
            ),
            "tools": lambda model, tokens: (
                tool_request(model=model) | {"generation": {"max_output_tokens": tokens}}
            ),
        }
        self.assertEqual(len(OUTPUT_TOKEN_LIMITS), 2)
        for model, cap in sorted(OUTPUT_TOKEN_LIMITS.items()):
            for kind, build in builders.items():
                with self.subTest(model=model, kind=kind):
                    result, send = infer(build(model, cap + 1), context())
                    self.assertIsInstance(result, CapabilityProviderFailure)
                    self.assertEqual(result.code.value, "request_rejected")
                    send.assert_not_called()
                    # Exactly the cap is sent unchanged.
                    _, send = infer(build(model, cap), context(), response(model=model))
                    send.assert_called_once()
                    self.assertEqual(json.loads(send.call_args.args[0].data)["max_tokens"], cap)
        # A model without a documented cap is sent as asked.
        _, send = infer(request(max_output_tokens=10**7), context())
        self.assertEqual(json.loads(send.call_args.args[0].data)["max_tokens"], 10**7)
        # A prepared request is consumed before the refusal, so the failure is definite.
        payload = request(model=TEXT_MODEL, max_output_tokens=OUTPUT_TOKEN_LIMITS[TEXT_MODEL] + 1)
        ctx = context()
        custody = NativeModelRequestCustody(prepare(payload, ctx))
        ctx.model_request_prepared = True
        ctx.consume_prepared_model_request = custody.consume
        result, send = infer(payload, ctx)
        self.assertEqual(result.code.value, "request_rejected")
        send.assert_not_called()
        custody.require_consumed()

    def test_connection_denial_foreign_settings_and_revoked_keys_dispatch_nothing(self):
        denied = context()
        denied.require_default_connection.side_effect = RuntimeError(PRIVATE)
        foreign = context(connection(base_url="https://proxy.invalid/v1"))
        revoked_connection = connection()
        revoked_connection.require_secret.side_effect = RuntimeError(PRIVATE)
        for ctx in (denied, foreign, context(revoked_connection)):
            result, send = infer(request(), ctx)
            self.assertEqual(result.code.value, "access_denied")
            self.assertNotIn(PRIVATE, repr(result))
            send.assert_not_called()

    def test_transport_failures_keep_their_closed_code_and_are_never_retried(self):
        for code in (
            "rate_or_quota_limited",
            "provider_unavailable",
            "authentication_failed",
            "access_denied",
            "resource_unavailable",
            "request_rejected",
            "timeout",
            "transport_failed",
        ):
            with self.subTest(code=code):
                result, send = infer(
                    request(), context(), side_effect=NvidiaNimHttpTransportError(code)
                )
                self.assertEqual(result.code.value, code)
                send.assert_called_once()

    def test_invalid_or_private_replies_collapse_to_provider_failed_once(self):
        for raw in (
            response(model="substituted-model"),
            response("text", executed_tools=[{"type": "search"}]),
            {"error": {"message": PRIVATE}},
        ):
            ctx = context()
            result, send = infer(request(), ctx, raw)
            self.assertEqual(result.code.value, "provider_failed")
            self.assertNotIn(PRIVATE, repr(result))
            send.assert_called_once()
            ctx.record_native_stats.assert_not_called()
        result, send = infer(request(), context(), side_effect=RuntimeError(PRIVATE))
        self.assertEqual(result.code.value, "provider_failed")
        send.assert_called_once()

    def test_the_key_never_reaches_logs_or_standard_streams(self):
        streams = io.StringIO()
        with (
            self.assertNoLogs(level="DEBUG"),
            redirect_stdout(streams),
            redirect_stderr(streams),
        ):
            infer(request(), context())
            infer(tool_request(), context())
            infer(request(), context(), side_effect=NvidiaNimHttpTransportError("timeout"))
            infer(request(), context(), {"error": {"message": PRIVATE}})
            prepare(request(), context())
        self.assertNotIn(PRIVATE, streams.getvalue())

    def test_usage_telemetry_cannot_fail_a_received_result(self):
        ctx = context()
        ctx.record_native_stats.side_effect = RuntimeError("telemetry down")
        result, _ = infer(request(), ctx)
        self.assertEqual(result["stop_reason"], "complete")
        for usage in (
            {"prompt_tokens": True, "completion_tokens": 1},
            {"prompt_tokens": -1},
            "none",
        ):
            ctx = context()
            infer(request(), ctx, response() | {"usage": usage})
            ctx.record_native_stats.assert_not_called()


if __name__ == "__main__":
    unittest.main()
