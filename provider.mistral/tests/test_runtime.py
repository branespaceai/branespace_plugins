"""Registration and the sanitized inference handler; no network is used."""

import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.model_context import native_request_bytes
from fixtures import (
    CANONICAL,
    MODEL,
    PRIVATE,
    artifact,
    card,
    context,
    request,
    response,
    tool_call,
    tool_request,
)

from mistral_provider import api, catalog, runtime
from mistral_provider.context import prepare_model_request
from mistral_provider.transport import MistralHttpTransportError

MANIFEST = json.loads((Path(__file__).parents[1] / "plugin.json").read_text())
NOTICE = "[Image input unavailable for this model.]"


def invoke(payload=None, *, ctx=None, cards=None, reply=None, failure=None):
    ctx = context() if ctx is None else ctx
    with (
        patch.object(
            catalog, "model_cards", return_value={CANONICAL: card()} if cards is None else cards
        ) as models,
        patch.object(
            runtime, "request_json", return_value=reply or response(), side_effect=failure
        ) as send,
    ):
        result = runtime.handle_model_infer(
            SimpleNamespace(payload=request() if payload is None else payload), ctx
        )
    return result, send, models, ctx


def with_image():
    payload = request()
    payload["input"].append(artifact())
    return payload


class RegistrationTests(unittest.TestCase):
    def test_inert_registration_matches_manifest_and_declares_cloud_egress(self):
        ctx = Mock()
        with patch.object(api, "run_mistral_http_transport_process") as send:
            runtime.register(ctx)
        send.assert_not_called()
        declared = {
            (ref["contract_id"], ref["contract_digest"])
            for capability in MANIFEST["capabilities"]["provides"]
            for ref in capability["contract_references"]
        }
        registered = {
            (call.kwargs["contract_id"], call.kwargs["contract_digest"])
            for call in ctx.declare_provider_contract.call_args_list
        }
        self.assertEqual(declared, registered)
        self.assertEqual(
            [
                (
                    call.kwargs["provider_id"],
                    call.kwargs["capability_name"],
                    call.kwargs["risk_class"],
                )
                for call in ctx.provide_capability.call_args_list
            ],
            [
                (api.PROVIDER_ID, "model.infer", "high"),
                (api.EMBEDDING_PROVIDER_ID, "model.embed", "high"),
            ],
        )
        connection_type = MANIFEST["connection_types"][0]
        for authority in (
            ctx.declare_model_inference_authority,
            ctx.declare_model_embedding_authority,
        ):
            self.assertEqual(authority.call_args.kwargs["provider_class"], "cloud_api")
            self.assertEqual(authority.call_args.kwargs["data_egress_class"], "external_provider")
            self.assertEqual(
                authority.call_args.kwargs["connection_type_id"], connection_type["id"]
            )
        self.assertEqual(
            ctx.declare_model_provider_account_catalog.call_args.kwargs["provider_id"],
            api.PROVIDER_ID,
        )
        self.assertEqual(MANIFEST["entrypoints"]["python"], "mistral_provider.runtime:register")
        self.assertEqual(MANIFEST["version"], "0.2.0")
        self.assertEqual(connection_type["id"], api.CONNECTION_TYPE)
        self.assertEqual(
            connection_type["secret_requirements"],
            {"api_key": {"kind": "api_key", "required": True, "display_name": "API key"}},
        )
        self.assertEqual(set(connection_type["settings_schema"]["properties"]), api.SETTINGS)


class InferenceHandlerTests(unittest.TestCase):
    def test_dispatch_sends_the_exact_request_once_and_records_usage(self):
        result, send, models, ctx = invoke()
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])
        send.assert_called_once()
        self.assertEqual(send.call_args.kwargs["url"], "https://api.mistral.ai/v1/chat/completions")
        self.assertEqual(send.call_args.kwargs["payload"]["model"], MODEL)
        self.assertEqual(send.call_args.kwargs["timeout"], 300)
        self.assertEqual(send.call_args.kwargs["max_response_bytes"], 16 * 1024 * 1024)
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )
        models.assert_called_once()
        self.assertNotIn(PRIVATE, repr(result))

    def test_prepared_payload_is_exactly_the_dispatched_payload(self):
        payload = with_image()
        ctx = context()
        with patch.object(catalog, "model_cards", return_value={CANONICAL: card()}):
            prepared = prepare_model_request(SimpleNamespace(payload=payload), ctx)
        custody = NativeModelRequestCustody(prepared)
        ctx.model_request_prepared = True
        ctx.consume_prepared_model_request = custody.consume
        result, send, _, _ = invoke(payload, ctx=ctx)
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(
            native_request_bytes(send.call_args.kwargs["payload"]),
            native_request_bytes(prepared.native_request),
        )
        custody.require_consumed()

    def test_invalid_requests_reject_before_connection_or_network(self):
        for payload in (
            [],
            request() | {"model": {}},
            tool_request(model="invalid model id"),
            request() | {"input": [artifact("application/pdf")]},
        ):
            with self.subTest(payload=payload):
                result, send, models, ctx = invoke(payload)
                self.assertEqual(result.code.value, "request_rejected")
                ctx.require_default_connection.assert_not_called()
                models.assert_not_called()
                send.assert_not_called()

    def test_connection_denial_dispatches_nothing(self):
        ctx = context()
        ctx.require_default_connection.side_effect = RuntimeError(PRIVATE)
        result, send, models, _ = invoke(ctx=ctx)
        self.assertEqual(result.code.value, "access_denied")
        self.assertNotIn(PRIVATE, repr(result))
        models.assert_not_called()
        send.assert_not_called()

    def test_prepared_request_is_taken_before_the_connection_is_resolved(self):
        # Core accepts a typed failure only for a prepared request the handler
        # took; an untaken one turns a known denial into an uncertain outcome.
        ctx = context()
        with patch.object(catalog, "model_cards", return_value={CANONICAL: card()}):
            prepared = prepare_model_request(SimpleNamespace(payload=request()), ctx)
        custody = NativeModelRequestCustody(prepared)
        ctx.model_request_prepared = True
        ctx.consume_prepared_model_request = custody.consume
        ctx.require_default_connection.side_effect = RuntimeError(PRIVATE)
        result, send, models, _ = invoke(ctx=ctx)
        self.assertEqual(result.code.value, "access_denied")
        self.assertTrue(custody.consumed)
        custody.require_consumed()
        models.assert_not_called()
        send.assert_not_called()

    def test_failure_while_taking_the_prepared_request_keeps_its_code(self):
        for failure, code in (
            (PermissionError(), "access_denied"),
            (TimeoutError(), "timeout"),
            (RuntimeError(PRIVATE), "provider_failed"),
        ):
            with self.subTest(code=code):
                ctx = context()
                ctx.model_request_prepared = True
                ctx.consume_prepared_model_request = Mock(side_effect=failure)
                result, send, models, _ = invoke(ctx=ctx)
                self.assertEqual(result.code.value, code)
                self.assertNotIn(PRIVATE, repr(result))
                ctx.require_default_connection.assert_not_called()
                models.assert_not_called()
                send.assert_not_called()

    def test_transport_failures_are_typed_sanitized_and_never_retried(self):
        for code in (
            "request_rejected",
            "authentication_failed",
            "access_denied",
            "resource_unavailable",
            "rate_or_quota_limited",
            "provider_unavailable",
            "timeout",
            "transport_failed",
            "provider_failed",
        ):
            with self.subTest(code=code):
                result, send, _, _ = invoke(failure=MistralHttpTransportError(code))
                self.assertEqual(result.code.value, code)
                self.assertEqual(send.call_count, 1)
        for failure, code in (
            (RuntimeError(PRIVATE), "provider_failed"),
            (TimeoutError(), "timeout"),
            (PermissionError(), "access_denied"),
        ):
            with self.subTest(failure=failure):
                result, send, _, _ = invoke(failure=failure)
                self.assertEqual(result.code.value, code)
                self.assertNotIn(PRIVATE, repr(result))
                self.assertEqual(send.call_count, 1)

    def test_missing_model_or_capability_never_reaches_inference(self):
        for payload, cards in (
            (request(), {}),
            (request(), {CANONICAL: card(chat=False)}),
            (tool_request(), {CANONICAL: card(tools=False)}),
        ):
            with self.subTest(cards=cards):
                result, send, _, _ = invoke(payload, cards=cards)
                self.assertEqual(result.code.value, "resource_unavailable")
                send.assert_not_called()
        ctx = context()
        with (
            patch.object(
                catalog,
                "model_cards",
                side_effect=MistralHttpTransportError("authentication_failed"),
            ),
            patch.object(runtime, "request_json") as send,
        ):
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), ctx)
        self.assertEqual(result.code.value, "authentication_failed")
        send.assert_not_called()

    def test_unanswered_model_list_before_dispatch_is_unavailable(self):
        # Nothing has been sent yet, so the outcome is definite, not uncertain.
        for failure in ("timeout", "transport_failed"):
            with (
                self.subTest(failure=failure),
                patch.object(
                    catalog, "request_json", side_effect=MistralHttpTransportError(failure)
                ),
                patch.object(runtime, "request_json") as send,
            ):
                result = runtime.handle_model_infer(SimpleNamespace(payload=request()), context())
            self.assertEqual(result.code.value, "provider_unavailable")
            send.assert_not_called()

    def test_card_alias_response_preserves_the_exact_requested_model(self):
        result, send, _, _ = invoke(reply=response(model=CANONICAL))
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertEqual(send.call_args.kwargs["payload"]["model"], MODEL)
        foreign, _, _, _ = invoke(reply=response(model="mistral-large-2512"))
        self.assertEqual(foreign.code.value, "provider_failed")

    def test_text_model_never_receives_image_bytes(self):
        result, send, _, _ = invoke(with_image(), cards={CANONICAL: card(vision=False)})
        wire = json.dumps(send.call_args.kwargs["payload"])
        self.assertNotIn(artifact()["data"], wire)
        self.assertIn(NOTICE, wire)
        self.assertEqual(result["stop_reason"], "complete")
        payload = with_image()
        ctx = context()
        with patch.object(catalog, "model_cards", return_value={CANONICAL: card()}):
            prepared = prepare_model_request(SimpleNamespace(payload=payload), ctx)
        custody = NativeModelRequestCustody(prepared)
        ctx.model_request_prepared = True
        ctx.consume_prepared_model_request = custody.consume
        refused, send, _, _ = invoke(payload, ctx=ctx, cards={CANONICAL: card(vision=False)})
        self.assertEqual(refused.code.value, "request_rejected")
        send.assert_not_called()

    def test_tool_round_returns_one_closed_proposal(self):
        reply = response("", "tool_calls", tool_calls=[tool_call()])
        result, send, _, _ = invoke(tool_request(), reply=reply)
        self.assertEqual(result["response_kind"], "tool_proposal")
        self.assertEqual(result["proposal"]["tool_alias"], "tool_0001")
        self.assertIs(send.call_args.kwargs["payload"]["parallel_tool_calls"], False)

    def test_usage_is_optional_bounded_and_cannot_fail_a_result(self):
        for usage in (
            None,
            {},
            {"prompt_tokens": -1, "completion_tokens": 1},
            {"prompt_tokens": True},
        ):
            reply = response()
            reply["usage"] = usage
            result, _, _, ctx = invoke(reply=reply)
            self.assertEqual(result["stop_reason"], "complete")
            ctx.record_native_stats.assert_not_called()
        ctx = context()
        ctx.record_native_stats.side_effect = RuntimeError(PRIVATE)
        result, _, _, _ = invoke(ctx=ctx)
        self.assertEqual(result["stop_reason"], "complete")


if __name__ == "__main__":
    unittest.main()
