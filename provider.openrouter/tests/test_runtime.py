"""Registered handler behavior with synthetic OpenRouter responses."""

import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.model_context import native_request_bytes
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import (
    MODEL,
    MODEL_URL,
    PRIVATE,
    card,
    completion,
    connection,
    context,
    fake_transport,
    request,
    routes,
    structured_request,
    text_only_card,
    vision_request,
)

from openrouter_provider import api, runtime
from openrouter_provider.transport import OpenRouterHttpTransportError


def invoke(payload=None, ctx=None, table=None):
    ctx = ctx or context()
    with fake_transport(table or routes()) as fake:
        result = runtime.handle_model_infer(SimpleNamespace(payload=payload or request()), ctx)
    return result, fake, ctx


def prepared_context(payload, *, prepared_card=None):
    ctx = context()
    with fake_transport(routes(prepared_card)):
        prepared = runtime.prepare_model_request(SimpleNamespace(payload=payload), ctx)
    custody = NativeModelRequestCustody(prepared)
    ctx.model_request_prepared = True
    ctx.consume_prepared_model_request = Mock(side_effect=custody.consume)
    return ctx, prepared, custody


class RegistrationTests(unittest.TestCase):
    def test_inert_registration_matches_manifest_and_claims_no_static_model(self):
        ctx = Mock()
        with patch.object(api, "run_openrouter_http_transport_process") as send:
            runtime.register(ctx)
        send.assert_not_called()
        manifest = json.loads((Path(__file__).parents[1] / "plugin.json").read_text())
        self.assertEqual(manifest["entrypoints"]["python"], "openrouter_provider.runtime:register")
        self.assertEqual(manifest["version"], "0.3.1")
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
        ctx.declare_model_embedding_authority.assert_not_called()
        ctx.declare_agent_tool_authority.assert_not_called()
        (capability,) = ctx.provide_capability.call_args_list
        self.assertEqual(capability.kwargs["provider_id"], api.PROVIDER_ID)
        authority = ctx.declare_model_inference_authority.call_args.kwargs
        self.assertEqual(
            (authority["provider_class"], authority["data_egress_class"]),
            ("cloud_api", "external_provider"),
        )
        self.assertEqual(authority["connection_type_id"], manifest["connection_types"][0]["id"])
        listed = sorted(
            "openrouter_provider/" + path.name
            for path in (Path(__file__).parents[1] / "openrouter_provider").glob("*.py")
        )
        self.assertEqual(sorted(manifest["runtime_artifacts"]), listed)


class DispatchTests(unittest.TestCase):
    def test_prepared_request_is_released_first_then_sent_exactly_once(self):
        ctx, prepared, custody = prepared_context(request())
        order = []
        ctx.consume_prepared_model_request.side_effect = lambda *args, **kwargs: (
            order.append("release") or custody.consume(*args, **kwargs)
        )
        table = routes() | {MODEL_URL: lambda _: order.append("card") or {"data": card()}}
        with fake_transport(table) as fake:
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), ctx)
        custody.require_consumed()
        self.assertEqual(order, ["release", "card"])
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertEqual(fake.urls(), [MODEL_URL, api.CHAT_URL])
        self.assertEqual(
            fake.calls[1].body, json.loads(native_request_bytes(prepared.native_request))
        )
        self.assertEqual(fake.calls[1].timeout, 300)
        self.assertIsNone(ctx.consume_prepared_model_request.call_args.kwargs["model_revision"])
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )

    def test_failures_after_release_keep_their_typed_code_and_send_nothing(self):
        for answer, code in (
            (OpenRouterHttpTransportError("authentication_failed"), "authentication_failed"),
            (OpenRouterHttpTransportError("rate_or_quota_limited"), "rate_or_quota_limited"),
            ({"data": card(pricing={"prompt": "-1", "completion": "-1"})}, "request_rejected"),
        ):
            ctx, _, custody = prepared_context(request())
            with self.subTest(code=code), fake_transport(routes() | {MODEL_URL: answer}) as fake:
                result = runtime.handle_model_infer(SimpleNamespace(payload=request()), ctx)
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result.code.value, code)
                custody.require_consumed()
                self.assertNotIn(api.CHAT_URL, fake.urls())

    def test_card_that_drops_image_input_after_preparation_stops_the_image(self):
        ctx, _, custody = prepared_context(vision_request())
        with fake_transport(routes(text_only_card())) as fake:
            result = runtime.handle_model_infer(SimpleNamespace(payload=vision_request()), ctx)
        self.assertEqual(result.code.value, "request_rejected")
        custody.require_consumed()
        self.assertNotIn(api.CHAT_URL, fake.urls())

    def test_direct_invocation_applies_effort_and_card_image_evidence(self):
        payload = vision_request()
        result, fake, _ = invoke(
            payload,
            ctx=context(connection(reasoning_effort="medium")),
            table=routes(text_only_card()),
        )
        self.assertEqual(result["output"][0]["text"], "answer")
        sent = fake.calls[-1].body
        self.assertEqual(sent["reasoning"], {"effort": "medium"})
        self.assertNotIn(payload["input"][1]["data"], json.dumps(sent))
        self.assertEqual(sent["model"], MODEL)
        self.assertEqual(sent["provider"], {"data_collection": "deny", "zdr": True})
        self.assertEqual(sent["plugins"], [{"id": "context-compression", "enabled": False}])

    def test_direct_invocation_adds_each_privacy_limit_and_turns_compression_off(self):
        # Core also calls the handler without a prepared request (Memory
        # retention does), so this path must add the routing limits itself.
        for settings, limits in (
            ({}, {"data_collection": "deny", "zdr": True}),
            ({"zero_data_retention": False}, {"data_collection": "deny"}),
            ({"data_collection": "allow"}, {"zdr": True}),
            ({"data_collection": "allow", "zero_data_retention": False}, None),
        ):
            for payload, answer in (
                (request(), completion()),
                (structured_request(), completion('{"decision":"keep"}')),
            ):
                with self.subTest(settings=settings, structured="result_schema" in payload):
                    result, fake, _ = invoke(
                        payload, ctx=context(connection(**settings)), table=routes(answer=answer)
                    )
                    self.assertNotIsInstance(result, CapabilityProviderFailure)
                    self.assertEqual(fake.urls(), [MODEL_URL, api.CHAT_URL])
                    sent = fake.calls[-1].body
                    self.assertEqual(sent.get("provider"), limits)
                    self.assertEqual(
                        sent["plugins"], [{"id": "context-compression", "enabled": False}]
                    )

    def test_invalid_requests_are_rejected_before_connection_or_network(self):
        for payload in (
            request() | {"tool_definitions": []},
            request(model={}),
            request(model={"requested_model_id": "openrouter/auto"}),
            request(model={"requested_model_id": "perplexity/sonar"}),
            request(generation={"temperature": 0.2}),
        ):
            ctx = context()
            with self.subTest(payload=payload):
                result, fake, _ = invoke(payload, ctx=ctx)
                self.assertEqual(result.code.value, "request_rejected")
                ctx.require_default_connection.assert_not_called()
                self.assertEqual(fake.calls, [])

    def test_connection_denial_or_invalid_settings_dispatch_nothing(self):
        for denied in (True, False):
            ctx = context(connection(base_url="https://proxy.invalid"))
            if denied:
                ctx.require_default_connection.side_effect = RuntimeError(PRIVATE)
            result, fake, _ = invoke(ctx=ctx)
            self.assertEqual(result.code.value, "access_denied")
            self.assertNotIn(PRIVATE, repr(result))
            self.assertEqual(fake.calls, [])

    def test_typed_failures_pass_through_once_without_retry(self):
        for code in (
            "timeout",
            "rate_or_quota_limited",
            "authentication_failed",
            "provider_unavailable",
            "resource_unavailable",
        ):
            table = routes() | {api.CHAT_URL: OpenRouterHttpTransportError(code)}
            with self.subTest(code=code):
                result, fake, ctx = invoke(table=table)
                self.assertEqual(result.code.value, code)
                self.assertEqual(fake.urls().count(api.CHAT_URL), 1)
                ctx.record_native_stats.assert_not_called()

    def test_card_lookup_failures_and_private_exceptions_are_sanitized(self):
        for answer, code in (
            (OpenRouterHttpTransportError("resource_unavailable"), "resource_unavailable"),
            # Nothing has been sent yet, so the outcome is definite, not uncertain.
            (OpenRouterHttpTransportError("timeout"), "provider_unavailable"),
            (OpenRouterHttpTransportError("transport_failed"), "provider_unavailable"),
            (RuntimeError(PRIVATE), "provider_failed"),
            ({"data": card(architecture={"tokenizer": "Router"})}, "request_rejected"),
        ):
            with self.subTest(code=code):
                result, fake, _ = invoke(table=routes() | {MODEL_URL: answer})
                self.assertEqual(result.code.value, code)
                self.assertNotIn(PRIVATE, repr(result))
                self.assertNotIn(api.CHAT_URL, fake.urls())

    def test_malformed_response_is_provider_failed_and_usage_is_optional(self):
        result, _, _ = invoke(table=routes(answer=completion(model="example-author/other")))
        self.assertEqual(result.code.value, "provider_failed")
        raw = completion()
        raw["usage"] = {"prompt_tokens": -1, "completion_tokens": True}
        result, _, ctx = invoke(table=routes(answer=raw))
        self.assertEqual(result["output"][0]["text"], "answer")
        ctx.record_native_stats.assert_not_called()


if __name__ == "__main__":
    unittest.main()
