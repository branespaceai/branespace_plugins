"""The registered handler through Core's real invocation membrane; no network.

Core accepts a typed provider result for a prepared request only after the
handler took the exact prepared body; a failure before that point is recorded
as an uncertain outcome. These cases run through Core's membrane and its
single-use request custody, not a fake context.
"""

import json
import tempfile
import unittest
from contextlib import contextmanager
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
from branespace.kernel.domain.model_context.budgets import ContextBudgetError
from branespace.plugin_api.model_context import native_request_bytes
from fixtures import TEXT_MODEL, chat_response, connection, context, encoded, models_list, request

from deepseek_provider import api, runtime
from deepseek_provider.transport import DeepSeekHttpTransportError


class Transport:
    """Stands in for the HTTPS child: answers by exact URL and records each body."""

    def __init__(self, answers):
        self.answers, self.sent = answers, []

    def __call__(self, outgoing, *, timeout, **limits):
        self.sent.append((outgoing.full_url, outgoing.data))
        answer = self.answers[outgoing.full_url]
        if isinstance(answer, BaseException):
            raise answer
        return encoded(answer)

    def urls(self):
        return [url for url, _ in self.sent]


@contextmanager
def transport(chat=None):
    fake = Transport(
        {api.MODELS_URL: models_list(), api.CHAT_URL: chat_response() if chat is None else chat}
    )
    with (
        patch.object(api, "run_deepseek_http_transport_process", fake),
        patch.object(runtime, "run_deepseek_http_transport_process", fake),
    ):
        yield fake


def connection_changed(_connection_type):
    # What Core's dispatch validator raises when the record changed since preparation.
    raise ContextBudgetError("model connection changed during context preparation")


def foreign_settings(_connection_type):
    return connection(base_url="https://proxy.invalid")


def through_membrane(payload, *, chat=None, dispatch=lambda _type: connection()):
    with transport():
        prepared = runtime.prepare_model_request(SimpleNamespace(payload=payload), context())
    envelope = CapabilityInvocationRequestEnvelope(
        invocation_id="deepseek-membrane-invocation",
        command_name="deepseek membrane test",
        command_origin=LOCAL_HTTP_COMMAND_ORIGIN,
        caller_plugin_id="ai.example.deepseek_membrane_caller",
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
            ProviderInvocationContext,
            "require_default_connection",
            lambda _self, connection_type: dispatch(connection_type),
        ),
        transport(chat) as fake,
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
    return result, fake, json.loads(native_request_bytes(prepared.native_request))


class MembraneTests(unittest.TestCase):
    def test_prepared_success_sends_the_exact_prepared_body(self):
        result, fake, prepared = through_membrane(request(TEXT_MODEL))
        self.assertEqual(result.invocation_state, "succeeded")
        self.assertEqual(fake.urls(), [api.CHAT_URL])
        self.assertEqual(json.loads(fake.sent[0][1]), prepared)

    def test_connection_failure_at_dispatch_is_a_known_refusal_with_nothing_sent(self):
        for dispatch in (connection_changed, foreign_settings):
            with self.subTest(dispatch=dispatch):
                result, fake, _ = through_membrane(request(TEXT_MODEL), dispatch=dispatch)
                # Taken before the connection, so Core accepts the typed refusal
                # instead of recording a provably unsent request as uncertain.
                self.assertEqual(result.invocation_state, "provider_failed")
                self.assertEqual(result.provider_error_reason, "access_denied")
                self.assertEqual(fake.urls(), [])

    def test_chat_failures_after_release_keep_their_code(self):
        for code in ("authentication_failed", "rate_or_quota_limited", "provider_unavailable"):
            with self.subTest(code=code):
                failure = DeepSeekHttpTransportError(code)
                result, fake, _ = through_membrane(request(TEXT_MODEL), chat=failure)
                self.assertEqual(result.invocation_state, "provider_failed")
                self.assertEqual(result.provider_error_reason, code)
                self.assertEqual(fake.urls(), [api.CHAT_URL])


if __name__ == "__main__":
    unittest.main()
