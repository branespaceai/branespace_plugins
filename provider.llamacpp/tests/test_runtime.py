"""Registration, the dispatch order and failures before and after disclosure."""

import io
import json
import unittest
import urllib.parse
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingResponse
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import (
    EMBEDDING_MODEL,
    MODEL,
    PRIVATE,
    card,
    encoded,
    invocation,
    models,
    props,
    reads,
    request,
    response,
    server,
)
from test_embedding import request as embedding_request
from test_embedding import space

from llamacpp_provider import api, runtime
from llamacpp_provider import catalog as discovery
from llamacpp_provider.transport import LlamaCppHttpTransportError

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


class RuntimeTests(unittest.TestCase):
    def test_inert_registration_matches_manifest_and_does_not_claim_tools(self):
        ctx = Mock()
        with (
            patch.object(api, "run_llamacpp_http_transport_process") as send,
            patch.object(discovery, "request_json") as listing,
        ):
            runtime.register(ctx)
        send.assert_not_called()
        listing.assert_not_called()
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
        ctx.declare_model_tool_contract_compatibility.assert_not_called()
        self.assertEqual(len(ctx.provide_capability.call_args_list), 2)
        for name in ("declare_model_inference_authority", "declare_model_embedding_authority"):
            kwargs = getattr(ctx, name).call_args.kwargs
            self.assertEqual(
                (kwargs["provider_class"], kwargs["data_egress_class"]),
                ("local_runtime", "local_process"),
            )
            self.assertEqual(kwargs["connection_type_id"], api.CONNECTION_TYPE)

    def test_manifest_defaults_match_the_code(self):
        manifest = json.loads((Path(__file__).parents[1] / "plugin.json").read_text())
        (connection_type,) = manifest["connection_types"]
        self.assertEqual(connection_type["id"], api.CONNECTION_TYPE)
        properties = connection_type["settings_schema"]["properties"]
        self.assertEqual(properties["base_url"]["default"], api.DEFAULT_BASE_URL)
        self.assertEqual(
            properties["embedding_base_url"]["default"], api.DEFAULT_EMBEDDING_BASE_URL
        )
        secrets = connection_type["secret_requirements"]
        self.assertEqual(set(secrets), {"api_key", "embedding_api_key"})
        self.assertFalse(any(item["required"] for item in secrets.values()))

    def test_dispatch_releases_the_prepared_request_before_the_connection(self):
        order = []
        ctx = invocation()
        ctx.model_request_prepared = True
        prepared = {"model": MODEL, "messages": [{"role": "user", "content": "sealed input"}]}
        ctx.consume_prepared_model_request = Mock(
            side_effect=lambda *_, **__: order.append("released") or prepared
        )
        original = ctx.require_default_connection.return_value

        def require(_):
            order.append("connection")
            return original

        ctx.require_default_connection = Mock(side_effect=require)
        with (
            patch.object(discovery, "request_json", side_effect=reads(server())),
            patch.object(runtime, "request_json", return_value=response()) as send,
        ):
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), ctx)
        self.assertEqual(order[:2], ["released", "connection"])
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertIs(send.call_args.kwargs["payload"], prepared)
        self.assertEqual(send.call_args.kwargs["path"], "v1/chat/completions")
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )

    def test_connection_denial_foreign_settings_and_unusable_keys_send_nothing(self):
        # A connection Core cannot resolve, settings that name no usable loopback
        # server, or a key that is missing, revoked or malformed while
        # authentication is required is a definite access_denied, after Core's
        # prepared request was released and before any read or send.
        def keyed(**secret):
            ctx = invocation(authentication_required=True)
            ctx.require_default_connection.return_value.require_secret = Mock(**secret)
            return ctx

        denied = invocation()
        denied.require_default_connection.side_effect = RuntimeError(PRIVATE)
        cases = {
            "connection": denied,
            "foreign server": invocation(base_url="http://192.168.1.20:9931"),
            "invalid switch": invocation(authentication_required="yes"),
            "missing key": keyed(side_effect=RuntimeError(PRIVATE)),
            "malformed key": keyed(
                return_value=SimpleNamespace(reveal=lambda: "has space " + PRIVATE)
            ),
        }
        for name, ctx in cases.items():
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = Mock(
                return_value={"model": MODEL, "messages": [{"role": "user", "content": "x"}]}
            )
            with (
                self.subTest(case=name),
                patch.object(api, "run_llamacpp_http_transport_process") as child,
            ):
                result = runtime.handle_model_infer(SimpleNamespace(payload=request()), ctx)
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, "access_denied")
            self.assertNotIn(PRIVATE, repr(result))
            ctx.consume_prepared_model_request.assert_called_once()
            child.assert_not_called()
        refused = invocation()
        refused.model_request_prepared = True
        refused.consume_prepared_model_request = Mock(side_effect=ValueError(PRIVATE))
        with patch.object(api, "run_llamacpp_http_transport_process") as child:
            result = runtime.handle_model_infer(SimpleNamespace(payload=request()), refused)
        self.assertEqual(result.code.value, "access_denied")
        refused.require_default_connection.assert_not_called()
        child.assert_not_called()

    def test_the_key_never_reaches_logs_or_standard_streams(self):
        settings = {
            "authentication_required": True,
            "embedding_authentication_required": True,
            "embedding_models": json.dumps(
                {EMBEDDING_MODEL: {"revision": "local-1", "dimensions": 3}}
            ),
        }
        secrets = {"api_key": PRIVATE, "embedding_api_key": PRIVATE + "-embedding"}
        connection = SimpleNamespace(
            settings=settings,
            require_secret=lambda name: SimpleNamespace(reveal=lambda: secrets[name]),
        )
        ctx = SimpleNamespace(
            require_default_connection=lambda _: connection,
            require_bound_connection=lambda: connection,
            record_native_stats=Mock(),
            operation_binding_context=SimpleNamespace(vector_space=space(settings)),
        )
        seen = []

        def answer(outgoing, **_):
            seen.append(outgoing.get_header("Authorization"))
            url = urllib.parse.urlsplit(outgoing.full_url)
            if url.path == "/v1/models":
                return encoded(models(card(MODEL if url.port == 9931 else EMBEDDING_MODEL)))
            if url.path == "/props":
                return encoded(props())
            body = json.loads(outgoing.data)
            if url.path == "/v1/embeddings":
                rows = [{"index": index, "embedding": [3, 0, 4]} for index in range(2)]
                return encoded({"model": body["model"], "data": rows})
            return encoded(response())

        streams = io.StringIO()
        with (
            self.assertNoLogs(level="DEBUG"),
            redirect_stdout(streams),
            redirect_stderr(streams),
            patch.object(api, "run_llamacpp_http_transport_process", side_effect=answer),
        ):
            runtime.prepare_model_request(SimpleNamespace(payload=request()), ctx)
            inferred = runtime.handle_model_infer(SimpleNamespace(payload=request()), ctx)
            embedded = runtime.handle_model_embed(
                SimpleNamespace(payload=embedding_request().payload), ctx
            )
            listed = runtime.resolve_account_catalog(QUERY, ctx)
            with patch.object(
                runtime, "request_json", side_effect=LlamaCppHttpTransportError("timeout")
            ):
                timed_out = runtime.handle_model_infer(SimpleNamespace(payload=request()), ctx)
        # Every path ran and used each server's own key.
        self.assertEqual(inferred["output"][0]["text"], "answer")
        self.assertEqual(len(ModelEmbeddingResponse.from_payload(embedded).float_vectors), 2)
        self.assertEqual([row["model_id"] for row in listed["models"]], [MODEL])
        self.assertEqual(timed_out.code.value, "timeout")
        self.assertIn("Bearer " + PRIVATE + "-embedding", seen)
        self.assertIn("Bearer " + PRIVATE, seen)
        self.assertNotIn(PRIVATE, streams.getvalue())
        self.assertNotIn(PRIVATE, repr((inferred, embedded, listed, timed_out)))

    def test_unserved_model_before_dispatch_is_unavailable_and_nothing_is_sent(self):
        for state in (
            server(**{"v1/models": models(card("other-model"))}),
            server(**{"v1/models": {"object": "list", "data": []}}),
            server(**{"v1/models": models(card() | {"status": {"value": "unloaded"}})}),
            server(**{"v1/models": models(card(outputs=("decisions",)))}),
        ):
            with (
                self.subTest(state=state),
                patch.object(discovery, "request_json", side_effect=reads(state)),
                patch.object(runtime, "request_json") as send,
            ):
                result = runtime.handle_model_infer(
                    SimpleNamespace(payload=request()), invocation()
                )
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, "resource_unavailable")
            send.assert_not_called()

    def test_unreachable_server_before_dispatch_is_unavailable_and_nothing_is_sent(self):
        # llama-server stopped or silent: a metadata read fails before anything is
        # sent, so the outcome is definite, not the uncertain timeout or transport_failed.
        for failure in ("transport_failed", "timeout"):
            with (
                self.subTest(failure=failure),
                patch.object(
                    discovery, "request_json", side_effect=LlamaCppHttpTransportError(failure)
                ),
                patch.object(runtime, "request_json") as send,
            ):
                result = runtime.handle_model_infer(
                    SimpleNamespace(payload=request()), invocation()
                )
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, "provider_unavailable")
            send.assert_not_called()

    def test_failure_after_dispatch_is_sanitized_and_never_retried(self):
        for failure, code in (
            (LlamaCppHttpTransportError("timeout"), "timeout"),
            (LlamaCppHttpTransportError("transport_failed"), "transport_failed"),
            (LlamaCppHttpTransportError("authentication_failed"), "authentication_failed"),
            (RuntimeError("private response"), "provider_failed"),
        ):
            with (
                self.subTest(code=code),
                patch.object(discovery, "request_json", side_effect=reads(server())),
                patch.object(runtime, "request_json", side_effect=failure) as send,
            ):
                result = runtime.handle_model_infer(
                    SimpleNamespace(payload=request()), invocation()
                )
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, code)
            self.assertNotIn("private", str(result))
            send.assert_called_once()

    def test_untranslatable_request_is_rejected_before_any_read(self):
        with (
            patch.object(discovery, "request_json") as listed,
            patch.object(runtime, "request_json") as send,
        ):
            result = runtime.handle_model_infer(
                SimpleNamespace(payload=request() | {"input": ["private"]}), invocation()
            )
        self.assertEqual(result.code.value, "request_rejected")
        with (
            patch.object(runtime, "native_request", side_effect=LookupError("private")),
            patch.object(discovery, "request_json") as listed,
        ):
            failed = runtime.handle_model_infer(SimpleNamespace(payload=request()), invocation())
        self.assertEqual(failed.code.value, "provider_failed")
        self.assertNotIn("private", str(failed))
        listed.assert_not_called()
        send.assert_not_called()

    def test_usage_is_optional_and_malformed_usage_is_ignored(self):
        for usage in (None, {"prompt_tokens": -1, "completion_tokens": 2}, "private"):
            raw = response()
            if usage is None:
                del raw["usage"]
            else:
                raw["usage"] = usage
            ctx = invocation()
            runtime.record_usage(ctx, raw)
            ctx.record_native_stats.assert_not_called()


if __name__ == "__main__":
    unittest.main()
