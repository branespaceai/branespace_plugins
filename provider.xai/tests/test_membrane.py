"""The registered handler through Core's real invocation membrane; never xAI.

Core accepts a typed provider result for a prepared request only after the
handler took custody of it. A failure before that point becomes an uncertain
outcome, so these cases run through Core's actual membrane and the real
transport child against a disposable loopback server, not a fake context.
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
from branespace.app.services.governance.connection_context import (
    ProviderInvocationContext,
    RuntimeConnectionResolutionError,
)
from branespace.kernel.domain.capabilities.capability_invocations import (
    CapabilityInvocationRequestEnvelope,
)
from branespace.kernel.domain.governance.commands import LOCAL_HTTP_COMMAND_ORIGIN
from fixtures import MODEL, connection, context, loopback, request, response

from xai_provider import runtime
from xai_provider.api import PLUGIN_ID, PROVIDER_ID
from xai_provider.context import prepare_model_request

METADATA = ("GET", "/v1/models/" + MODEL)
DISPATCH = ("POST", "/v1/responses")


def routes():
    return {
        METADATA: (200, {"id": MODEL, "context_length": 500000}),
        DISPATCH: (200, response(usage={"input_tokens": 9, "output_tokens": 1})),
    }


def unavailable(self, connection_type):
    raise RuntimeConnectionResolutionError("connection unavailable")


def through_membrane(*, at_dispatch=None, authority=lambda: True):
    """Prepare with the bound connection, then invoke through Core's membrane.

    `at_dispatch` replaces the connection Core resolves inside the invocation,
    as when the record is edited, removed or switched after preparation.
    """
    payload = request()
    bound = connection()
    prepared = prepare_model_request(SimpleNamespace(payload=payload), context(bound))
    envelope = CapabilityInvocationRequestEnvelope(
        invocation_id="xai-membrane-invocation",
        command_name="xai membrane test",
        command_origin=LOCAL_HTTP_COMMAND_ORIGIN,
        caller_plugin_id="ai.example.xai_membrane_caller",
        capability_name="model.infer",
        requested_provider_id=PROVIDER_ID,
        selected_provider_id=PROVIDER_ID,
        selected_provider_plugin_id=PLUGIN_ID,
        selected_capability_name="model.infer",
        selected_risk_class="high",
        payload=payload,
    )
    resolve = (lambda self, _type: bound) if at_dispatch is None else at_dispatch
    with (
        tempfile.TemporaryDirectory() as home,
        patch.object(ProviderInvocationContext, "require_default_connection", resolve),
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
        return invoke_provider_handler(
            preparation=preparation,
            request_envelope=envelope,
            handler_ref=ProviderHandlerReference(
                provider_id=PROVIDER_ID,
                provider_plugin_id=PLUGIN_ID,
                capability_name="model.infer",
                handler=runtime.handle_model_infer,
            ),
            plugin_source_roots=(),
            vault=None,
            storage_provider=object(),
            native_model_request=prepared,
            operation_authority_guard=authority,
            provider_exception_is_outcome_unknown=True,
        )


def sent(server):
    return [row[:2] for row in server.requests]


class MembraneTests(unittest.TestCase):
    def test_prepared_success_is_accepted_by_core(self):
        with loopback(routes()) as server:
            result = through_membrane()
        self.assertEqual(result.invocation_state, "succeeded")
        self.assertEqual(sent(server), [METADATA, DISPATCH])

    def test_connection_lost_after_preparation_stays_a_typed_access_denial(self):
        revoked = connection()
        secret_error = "xai-fixture-secret-resolution-detail"
        revoked.require_secret.side_effect = RuntimeError(secret_error)
        for name, at_dispatch in (
            ("removed or switched", unavailable),
            ("edited settings", lambda self, _type: connection({"base_url": "https://x.invalid"})),
            ("key unavailable", lambda self, _type: revoked),
        ):
            with self.subTest(name), loopback(routes()) as server:
                result = through_membrane(at_dispatch=at_dispatch)
            self.assertEqual(result.invocation_state, "provider_failed")
            self.assertEqual(result.provider_error_reason, "access_denied")
            self.assertNotIn(secret_error, str(result))
            self.assertEqual(sent(server), [METADATA])

    def test_dispatch_failure_after_release_keeps_its_code(self):
        for status, code in (
            (401, "authentication_failed"),
            (429, "rate_or_quota_limited"),
            (503, "provider_unavailable"),
        ):
            table = routes() | {DISPATCH: (status, {"code": "private", "error": "x"})}
            with self.subTest(code=code), loopback(table) as server:
                result = through_membrane()
            self.assertEqual(result.invocation_state, "provider_failed")
            self.assertEqual(result.provider_error_reason, code)
            self.assertEqual(sent(server), [METADATA, DISPATCH])

    def test_release_refused_by_core_is_reported_by_core_and_sends_nothing(self):
        with loopback(routes()) as server:
            result = through_membrane(authority=lambda: False)
        self.assertEqual(result.invocation_state, "admission_denied")
        self.assertEqual(sent(server), [METADATA])


if __name__ == "__main__":
    unittest.main()
