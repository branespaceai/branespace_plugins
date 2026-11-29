"""The registered handler through Core's real invocation membrane; no network.

Core accepts a typed result for a prepared request only after the handler took
it. A failure before that point becomes an uncertain outcome, so these cases run
through Core's actual membrane rather than a fake context.
"""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from branespace.app.services.extensions.runtime import ProviderHandlerReference
from branespace.app.services.governance.capabilities.invocations.queries import (
    invoke_provider_handler,
)
from branespace.app.services.governance.connection_context import ProviderInvocationContext
from branespace.kernel.domain.capabilities.capability_invocations import (
    CapabilityInvocationRequestEnvelope,
)
from branespace.kernel.domain.governance.commands import LOCAL_HTTP_COMMAND_ORIGIN
from branespace.plugin_api.model_context import native_request_bytes
from fixtures import CANONICAL, artifact, card, connection, context, request, response

from mistral_provider import api, catalog, runtime
from mistral_provider.transport import MistralHttpTransportError


def through_membrane(payload, *, cards=None, reply=None, failure=None, resolve=None):
    bound = connection()
    with patch.object(catalog, "model_cards", return_value={CANONICAL: card()}):
        prepared = runtime.prepare_model_request(SimpleNamespace(payload=payload), context(bound))
    envelope = CapabilityInvocationRequestEnvelope(
        invocation_id="mistral-membrane-invocation",
        command_name="mistral membrane test",
        command_origin=LOCAL_HTTP_COMMAND_ORIGIN,
        caller_plugin_id="ai.example.mistral_membrane_caller",
        capability_name="model.infer",
        requested_provider_id=api.PROVIDER_ID,
        selected_provider_id=api.PROVIDER_ID,
        selected_provider_plugin_id=api.PLUGIN_ID,
        selected_capability_name="model.infer",
        selected_risk_class="high",
        payload=payload,
    )

    def default(self, connection_type):
        if connection_type != api.CONNECTION_TYPE:
            raise AssertionError("unexpected connection type")
        return bound

    cards = {CANONICAL: card()} if cards is None else cards
    card_reply = (
        {"side_effect": cards} if isinstance(cards, BaseException) else {"return_value": cards}
    )
    with (
        tempfile.TemporaryDirectory() as home,
        patch.object(ProviderInvocationContext, "require_default_connection", resolve or default),
        patch.object(catalog, "model_cards", **card_reply),
        patch.object(
            runtime, "request_json", return_value=reply or response(), side_effect=failure
        ) as send,
    ):
        preparation = SimpleNamespace(
            app_home=Path(home),
            command_name=envelope.command_name,
            command_origin=envelope.command_origin,
            command_allowed=True,
            command_reason="test command allowed",
            caller_plugin_id=envelope.caller_plugin_id,
            capability_name="model.infer",
            requested_provider_id=envelope.requested_provider_id,
            preparation_state="ready",
            request_envelope=envelope,
        )
        result = invoke_provider_handler(
            preparation=preparation,
            request_envelope=envelope,
            handler_ref=ProviderHandlerReference(
                provider_id=api.PROVIDER_ID,
                provider_plugin_id=api.PLUGIN_ID,
                capability_name="model.infer",
                handler=runtime.handle_model_infer,
            ),
            plugin_source_roots=(),
            vault=None,
            storage_provider=object(),
            native_model_request=prepared,
            operation_authority_guard=lambda: True,
            provider_exception_is_outcome_unknown=True,
        )
    return result, send, prepared


class MembraneTests(unittest.TestCase):
    def test_prepared_success_is_accepted_by_core(self):
        result, send, prepared = through_membrane(request())
        self.assertEqual(result.invocation_state, "succeeded")
        send.assert_called_once()
        self.assertEqual(
            native_request_bytes(send.call_args.kwargs["payload"]),
            native_request_bytes(prepared.native_request),
        )

    def test_connection_failure_after_release_stays_a_known_access_denial(self):
        for failure in (
            ValueError("model connection changed during context preparation"),
            PermissionError("connection unavailable"),
            LookupError("no default connection"),
        ):

            def refuse(self, connection_type, failure=failure):
                raise failure

            with self.subTest(failure=type(failure).__name__):
                result, send, _ = through_membrane(request(), resolve=refuse)
                self.assertEqual(result.invocation_state, "provider_failed")
                self.assertEqual(result.provider_error_reason, "access_denied")
                send.assert_not_called()

    def test_card_failures_stay_typed_known_failures_with_nothing_sent(self):
        for cards, code in (
            ({}, "resource_unavailable"),
            ({CANONICAL: card(chat=False)}, "resource_unavailable"),
            (MistralHttpTransportError("authentication_failed"), "authentication_failed"),
            (MistralHttpTransportError("rate_or_quota_limited"), "rate_or_quota_limited"),
            (MistralHttpTransportError("timeout"), "timeout"),
        ):
            with self.subTest(code=code, cards=cards):
                result, send, _ = through_membrane(request(), cards=cards)
                self.assertEqual(result.invocation_state, "provider_failed")
                self.assertEqual(result.provider_error_reason, code)
                send.assert_not_called()

    def test_vision_lost_after_preparation_is_a_known_refusal(self):
        payload = request()
        payload["input"].append(artifact())
        result, send, _ = through_membrane(payload, cards={CANONICAL: card(vision=False)})
        self.assertEqual(result.invocation_state, "provider_failed")
        self.assertEqual(result.provider_error_reason, "request_rejected")
        send.assert_not_called()

    def test_chat_failure_after_release_keeps_its_code(self):
        failure = MistralHttpTransportError("provider_unavailable")
        result, send, _ = through_membrane(request(), failure=failure)
        self.assertEqual(result.invocation_state, "provider_failed")
        self.assertEqual(result.provider_error_reason, "provider_unavailable")
        self.assertEqual(send.call_count, 1)


if __name__ == "__main__":
    unittest.main()
