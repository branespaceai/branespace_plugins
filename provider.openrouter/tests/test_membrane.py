"""The registered handler through Core's real invocation membrane; no network.

Core accepts a typed provider result for a prepared request only after the
handler took custody of it. A failure before that point becomes an uncertain
outcome, so these cases run through the actual membrane, not a fake context.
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
from fixtures import (
    MODEL_URL,
    card,
    connection,
    context,
    fake_transport,
    request,
    routes,
    text_only_card,
    vision_request,
)

from openrouter_provider import api, runtime
from openrouter_provider.transport import OpenRouterHttpTransportError


def through_membrane(payload, table):
    bound = connection()
    with fake_transport(routes()):
        prepared = runtime.prepare_model_request(SimpleNamespace(payload=payload), context(bound))
    envelope = CapabilityInvocationRequestEnvelope(
        invocation_id="openrouter-membrane-invocation",
        command_name="openrouter membrane test",
        command_origin=LOCAL_HTTP_COMMAND_ORIGIN,
        caller_plugin_id="ai.example.openrouter_membrane_caller",
        capability_name="model.infer",
        requested_provider_id=api.PROVIDER_ID,
        selected_provider_id=api.PROVIDER_ID,
        selected_provider_plugin_id=api.PLUGIN_ID,
        selected_capability_name="model.infer",
        selected_risk_class="high",
        payload=payload,
    )
    with (
        tempfile.TemporaryDirectory() as home,
        patch.object(
            ProviderInvocationContext, "require_default_connection", lambda self, _type: bound
        ),
        fake_transport(table) as fake,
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
    return result, fake


class MembraneTests(unittest.TestCase):
    def test_prepared_success_is_accepted_by_core(self):
        result, fake = through_membrane(request(), routes())
        self.assertEqual(result.invocation_state, "succeeded")
        self.assertEqual(fake.urls(), [MODEL_URL, api.CHAT_URL])

    def test_card_failures_stay_typed_known_failures_with_nothing_sent(self):
        router = {"data": card(architecture=card()["architecture"] | {"tokenizer": "Router"})}
        for answer, code in (
            (OpenRouterHttpTransportError("authentication_failed"), "authentication_failed"),
            (OpenRouterHttpTransportError("rate_or_quota_limited"), "rate_or_quota_limited"),
            # A card read that gets no answer sent nothing: a definite failure.
            (OpenRouterHttpTransportError("timeout"), "provider_unavailable"),
            (router, "request_rejected"),
        ):
            with self.subTest(code=code):
                result, fake = through_membrane(request(), routes() | {MODEL_URL: answer})
                self.assertEqual(result.invocation_state, "provider_failed")
                self.assertEqual(result.provider_error_reason, code)
                self.assertNotIn(api.CHAT_URL, fake.urls())

    def test_image_dropped_by_the_card_after_preparation_is_a_known_refusal(self):
        result, fake = through_membrane(vision_request(), routes(text_only_card()))
        self.assertEqual(result.invocation_state, "provider_failed")
        self.assertEqual(result.provider_error_reason, "request_rejected")
        self.assertNotIn(api.CHAT_URL, fake.urls())

    def test_chat_failure_after_release_keeps_its_code(self):
        table = routes() | {api.CHAT_URL: OpenRouterHttpTransportError("provider_unavailable")}
        result, fake = through_membrane(request(), table)
        self.assertEqual(result.invocation_state, "provider_failed")
        self.assertEqual(result.provider_error_reason, "provider_unavailable")
        self.assertEqual(fake.urls().count(api.CHAT_URL), 1)


if __name__ == "__main__":
    unittest.main()
