"""Registration and one-dispatch execution; synthetic transport only."""

import json
import unittest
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
    MODEL_URL_PREFIX,
    PRIVATE,
    TOOL_MODEL,
    USER_AGENT,
    artifact,
    card,
    connection,
    context,
    instruction_request,
    request,
    response,
    tool_call,
    tool_request,
    transport_answer,
    unified_request,
)
from test_structured import request as structured_request

from fireworks_provider import api, runtime
from fireworks_provider.api import CONNECTION_TYPE, PROVIDER_ID
from fireworks_provider.transport import FireworksHttpTransportError

MANIFEST = json.loads((Path(__file__).parents[1] / "plugin.json").read_text())


def infer(payload, ctx, raw=None, *, described=None, **transport):
    """A direct call reads the model's card first; a prepared one only dispatches."""
    if not transport:
        replies = [transport_answer(response() if raw is None else raw)]
        if getattr(ctx, "model_request_prepared", False) is not True:
            model = payload["model"].get("requested_model_id")
            replies.insert(0, transport_answer(card(model) if described is None else described))
        transport = {"side_effect": replies}
    with patch.object(api, "run_fireworks_http_transport_process", **transport) as send:
        result = runtime.handle_model_infer(SimpleNamespace(payload=payload), ctx)
    return result, send


def prepared_context(payload=None, described=None):
    payload = request() if payload is None else payload
    ctx = context()
    model = payload["model"]["requested_model_id"]
    with patch.object(
        api,
        "run_fireworks_http_transport_process",
        return_value=transport_answer(card(model) if described is None else described),
    ):
        prepared = runtime.prepare_model_request(SimpleNamespace(payload=payload), ctx)
    custody = NativeModelRequestCustody(prepared)
    ctx.model_request_prepared = True
    ctx.consume_prepared_model_request = custody.consume
    return ctx, prepared, custody


def sent_requests(send):
    return [(call.args[0].get_method(), call.args[0].full_url) for call in send.call_args_list]


class RegistrationTests(unittest.TestCase):
    def test_inert_registration_matches_the_manifest_and_external_egress(self):
        ctx = Mock()
        with patch.object(api, "run_fireworks_http_transport_process") as send:
            runtime.register(ctx)
        send.assert_not_called()
        self.assertEqual(MANIFEST["entrypoints"]["python"], "fireworks_provider.runtime:register")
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
        self.assertEqual(ctx.declare_model_tool_contract_compatibility.call_count, 12)
        ctx.declare_model_embedding_authority.assert_not_called()
        connection_type = MANIFEST["connection_types"][0]
        self.assertEqual(connection_type["id"], CONNECTION_TYPE)
        self.assertEqual(set(connection_type["secret_requirements"]), {"api_key"})
        self.assertTrue(connection_type["secret_requirements"]["api_key"]["required"])
        self.assertEqual(
            set(connection_type["settings_schema"]["properties"]), set(api.SETTING_NAMES)
        )


class InferenceTests(unittest.TestCase):
    def test_direct_call_reads_the_card_then_sends_the_exact_body_once(self):
        ctx = context()
        result, send = infer(request(), ctx)
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])
        self.assertEqual(
            sent_requests(send), [("GET", MODEL_URL_PREFIX + MODEL), ("POST", CHAT_URL)]
        )
        for call in send.call_args_list:
            outgoing = call.args[0]
            self.assertEqual(outgoing.get_header("Authorization"), "Bearer " + PRIVATE)
            self.assertEqual(outgoing.get_header("User-agent"), USER_AGENT)
        outgoing = send.call_args.args[0]
        self.assertEqual(outgoing.get_header("Content-type"), "application/json")
        self.assertEqual(json.loads(outgoing.data)["model"], MODEL)
        self.assertEqual(send.call_args.kwargs["timeout"], runtime.INFERENCE_TIMEOUT_SECONDS)
        ctx.require_default_connection.assert_called_once_with(CONNECTION_TYPE)
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )
        self.assertNotIn(PRIVATE, repr(result))

    def test_prepared_dispatch_consumes_the_measured_request_exactly(self):
        ctx, prepared, custody = prepared_context()
        result, send = infer(request(), ctx)
        custody.require_consumed()
        self.assertEqual(result["stop_reason"], "complete")
        # Preparation already read the card; dispatch sends only the prepared body.
        self.assertEqual(sent_requests(send), [("POST", CHAT_URL)])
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
                ctx, _, custody = prepared_context()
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

    def test_prepared_text_only_body_carries_the_notice_not_the_image(self):
        payload = request()
        image = artifact()
        payload["input"].append(image)
        ctx, _, custody = prepared_context(payload)
        _, send = infer(payload, ctx)
        custody.require_consumed()
        wire = send.call_args.args[0].data.decode()
        self.assertNotIn(image["data"], wire)
        self.assertIn("[Image input unavailable for this model.]", wire)

    def test_direct_call_card_evidence_refuses_before_sending_content(self):
        only_image = request(text=(" ",))
        only_image["input"].append(artifact())
        for payload, described, code in (
            (only_image, None, "request_rejected"),
            (tool_request(), card(TOOL_MODEL, supportsTools=False), "request_rejected"),
            (request(), card(MODEL, state="UPLOADING"), "resource_unavailable"),
        ):
            with self.subTest(code=code, payload=str(payload)[:60]):
                result, send = infer(payload, context(), described=described)
                self.assertEqual(result.code.value, code)
                self.assertEqual([method for method, _ in sent_requests(send)], ["GET"])
        for failure, code in (
            ("timeout", "provider_unavailable"),
            ("transport_failed", "provider_unavailable"),
            ("resource_unavailable", "resource_unavailable"),
        ):
            with self.subTest(failure=failure):
                result, send = infer(
                    request(), context(), side_effect=FireworksHttpTransportError(failure)
                )
                self.assertEqual(result.code.value, code)
                send.assert_called_once()
        result, send = infer(request(), context(), side_effect=[transport_answer(card("glm-5p3"))])
        self.assertEqual(result.code.value, "provider_failed")
        send.assert_called_once()

    def test_tool_rounds_return_proposals_by_version_and_wildcards_are_rejected(self):
        raw = response(None, "tool_calls", model=TOOL_MODEL, tool_calls=[tool_call()])
        for payload, version in (
            (tool_request(), 1),
            (instruction_request(), 1),
            (unified_request(), 2),
        ):
            with self.subTest(schema_version=payload["schema_version"]):
                result, send = infer(payload, context(), raw)
                self.assertEqual(
                    (result["schema_version"], result["response_kind"]),
                    (version, "tool_proposal"),
                )
                sent = json.loads(send.call_args.args[0].data)
                self.assertIs(sent["parallel_tool_calls"], False)
                self.assertNotEqual(sent["messages"][-1]["role"], "assistant")
        ctx = context()
        rejected, send = infer(tool_request(model="accounts/fireworks/models/*"), ctx)
        self.assertEqual(rejected.code.value, "request_rejected")
        send.assert_not_called()
        ctx.require_default_connection.assert_not_called()

    def test_structured_round_sends_the_schema_and_returns_a_validated_value(self):
        ctx = context()
        result, send = infer(structured_request(), ctx, response('{"decision":"keep"}'))
        self.assertEqual(result["outcome"], "complete")
        self.assertEqual(result["value_canonical_json"], '{"decision":"keep"}')
        sent = json.loads(send.call_args.args[0].data)
        self.assertEqual(sent["response_format"]["type"], "json_schema")
        self.assertEqual(sent["messages"][-1]["role"], "user")
        ctx.record_native_stats.assert_called_once()

    def test_invalid_requests_are_rejected_before_connection_or_secret_access(self):
        for change in (
            {"tool_definitions": []},
            {"model": {}},
            {"model": {"requested_model_id": "glm-5p3"}},
            {"model": {"requested_model_id": "accounts/fireworks/routers/auto"}},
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
                    request(),
                    context(),
                    side_effect=[transport_answer(card()), FireworksHttpTransportError(code)],
                )
                self.assertEqual(result.code.value, code)
                self.assertEqual([method for method, _ in sent_requests(send)], ["GET", "POST"])

    def test_invalid_or_private_replies_collapse_to_provider_failed_once(self):
        for raw in (
            response(model="accounts/fireworks/models/substituted-model"),
            response("text", executed_tools=[{"type": "search"}]),
            {"error": {"message": PRIVATE}},
        ):
            ctx = context()
            result, send = infer(request(), ctx, raw)
            self.assertEqual(result.code.value, "provider_failed")
            self.assertNotIn(PRIVATE, repr(result))
            self.assertEqual([method for method, _ in sent_requests(send)], ["GET", "POST"])
            ctx.record_native_stats.assert_not_called()
        result, send = infer(
            request(), context(), side_effect=[transport_answer(card()), RuntimeError(PRIVATE)]
        )
        self.assertEqual(result.code.value, "provider_failed")
        self.assertEqual(send.call_count, 2)

    def test_a_reply_that_does_not_decode_is_uncertain_unless_framing_proved_its_end(self):
        # Only the connection's close ended an unframed reply, and a cut one looks
        # the same: the request may have run. A framed reply's framing marked its
        # end, so one that does not decode is the provider's; a decoded reply of
        # the wrong shape fails either way.
        whole = json.dumps(response()).encode()
        error = json.dumps({"error": {"message": PRIVATE}}).encode()
        for body, end_proven, code in (
            (whole[:-1], False, "transport_failed"),
            (b"\xff", False, "transport_failed"),
            (b"", False, "transport_failed"),
            (whole[:-1], True, "provider_failed"),
            (b"\xff", True, "provider_failed"),
            (b"", True, "provider_failed"),
            (b"[]", False, "provider_failed"),
            (error, False, "provider_failed"),
        ):
            with self.subTest(body=body[-12:], end_proven=end_proven):
                ctx = context()
                answers = [
                    transport_answer(card()),
                    transport_answer(body, end_proven=end_proven),
                ]
                result, send = infer(request(), ctx, side_effect=answers)
                self.assertEqual(result.code.value, code)
                self.assertNotIn(PRIVATE, repr(result))
                self.assertEqual([method for method, _ in sent_requests(send)], ["GET", "POST"])
                ctx.record_native_stats.assert_not_called()
        # The Get Model read is made before anything is sent, so a cut one is a definite
        # provider_unavailable. Whole unframed answers are used as they are.
        cut = json.dumps(card()).encode()[:-1]
        result, send = infer(
            request(), context(), side_effect=[transport_answer(cut, end_proven=False)]
        )
        self.assertEqual(result.code.value, "provider_unavailable")
        self.assertEqual([method for method, _ in sent_requests(send)], ["GET"])
        answers = [
            transport_answer(card(), end_proven=False),
            transport_answer(response(), end_proven=False),
        ]
        result, _ = infer(request(), context(), side_effect=answers)
        self.assertEqual(result["output"], [{"type": "text", "text": "answer"}])

    def test_usage_telemetry_cannot_fail_a_received_result(self):
        ctx = context()
        ctx.record_native_stats.side_effect = RuntimeError("telemetry down")
        result, _ = infer(request(), ctx)
        self.assertEqual(result["stop_reason"], "complete")
        for usage in (
            {"prompt_tokens": True, "completion_tokens": 1},
            {"prompt_tokens": -1},
            {"prompt_tokens": 1, "total_tokens": 1, "completion_tokens": None},
            "none",
        ):
            ctx = context()
            infer(request(), ctx, response() | {"usage": usage})
            ctx.record_native_stats.assert_not_called()


if __name__ == "__main__":
    unittest.main()
