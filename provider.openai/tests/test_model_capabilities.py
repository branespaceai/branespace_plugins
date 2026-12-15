"""Native evidence, account visibility, and inference contracts stay separate."""

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import test_function_tools as function_fixtures
from branespace.plugin_api.contracts.model_infer_tools_v1 import ModelInferenceToolsResponse
from branespace.plugin_api.contracts.tools.image_generate_v2 import IMAGE_GENERATE_CAPABILITY_NAME
from branespace.plugin_api.contracts.tools.web_search_v1 import WEB_SEARCH_CAPABILITY_NAME
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from native_tools.fixtures import (
    image_provider_response,
    image_request,
    web_provider_response,
    web_request,
)
from openai_contract_fixtures import (
    ProviderOperationContext,
    RecordingTransport,
    contextual_request,
    model_request,
    stream_event,
)
from test_function_tools import native_call, native_response, tool_fields

import openai_provider


class OpenAIModelCapabilitiesTests(unittest.TestCase):
    invoke = function_fixtures.OpenAIFunctionToolTests.invoke

    def test_future_opaque_model_is_unverified_and_dispatched_exactly(self) -> None:
        for resolver, handler, request, terminal, capability in (
            (
                openai_provider.resolve_openai_image_generation_options,
                openai_provider.handle_image_generate,
                image_request,
                image_provider_response,
                IMAGE_GENERATE_CAPABILITY_NAME,
            ),
            (
                openai_provider.resolve_openai_web_search_options,
                openai_provider.handle_web_search,
                web_request,
                web_provider_response,
                WEB_SEARCH_CAPABILITY_NAME,
            ),
        ):
            with self.subTest(capability=capability):
                options = resolver(
                    {
                        "schema_id": "agent.tool.provider_options.query.v2",
                        "schema_version": 2,
                        "requested_model_id": "future-provider-model-omega",
                        "max_options": 1,
                    },
                    None,
                )
                self.assertEqual(
                    options["options"],
                    [
                        {"model_id": "future-provider-model-omega", "availability": "unverified"},
                    ],
                )
                transport = RecordingTransport(
                    chunks=(
                        stream_event(
                            {
                                "type": "response.completed",
                                "response": terminal(),
                            }
                        ),
                    )
                )
                with patch.object(openai_provider, "_run_openai_http_transport_process", transport):
                    result = handler(
                        SimpleNamespace(payload=request(model_id="future-provider-model-omega")),
                        ProviderOperationContext(),
                    )
                self.assertNotIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(len(transport.calls), 1)
                self.assertEqual(transport.calls[0]["body"]["model"], "future-provider-model-omega")

    def test_unlisted_model_needs_preparation_and_an_exact_response_identity(self):
        from openai_provider.context import native_request
        from openai_provider.model_evidence import connected_response_ids

        model = "future-family:preview"
        query = SimpleNamespace(requested_model_id=model, max_options=1)
        option = openai_provider.resolve_openai_inference_options(query, None)["options"][0]
        self.assertEqual(option["availability"], "available")
        self.assertFalse(connected_response_ids(model, contextual=True))
        for seed in (function_fixtures.request_payload(), function_fixtures.unified_request()):
            payload = seed | {"model": {"requested_model_id": model}}
            native = native_request(payload)
            self.assertEqual(native["model"], model)
            for returned in (model, model + "-latest", None):
                with self.subTest(version=payload["schema_version"], returned=returned):
                    ctx = ProviderOperationContext()
                    ctx.model_request_prepared = True
                    ctx.consume_prepared_model_request = Mock(return_value=native)
                    response = native_response([native_call()]) | {"model": returned}
                    result, calls, _ = self.invoke(payload, response, context=ctx)
                    ctx.consume_prepared_model_request.assert_called_once_with(
                        payload, model_revision=None
                    )
                    self.assertEqual([call["body"] for call in calls], [native])
                    self.assertEqual(
                        result["response_kind"],
                        "tool_proposal" if returned == model else "malformed_proposal",
                    )

    def test_gpt6_sol_dispatches_each_declared_function_contract(self):
        for payload in (
            model_request("Find notes.", model_id="gpt-6-sol") | tool_fields(),
            contextual_request(image=b"image fixture", document=b"notes", model_id="gpt-6-sol")
            | tool_fields(),
            model_request("Find notes.", model_id="gpt-6-sol")
            | tool_fields()
            | {"schema_version": 2},
        ):
            with self.subTest(
                version=payload["schema_version"], input_kind=type(payload["input"]).__name__
            ):
                result, calls, _ = self.invoke(
                    payload,
                    native_response([native_call()]) | {"model": "gpt-6-sol"},
                )
                self.assertEqual(
                    ModelInferenceToolsResponse.from_payload(result).result.tool_alias, "tool_0001"
                )
                self.assertEqual(len(calls), 1)
                self.assertEqual(calls[0]["body"]["model"], "gpt-6-sol")


class OpenAINativeToolEvidenceTests(unittest.TestCase):
    def test_http_success_without_hosted_tool_result_is_rejected(self):
        from branespace.plugin_api.runtime.provider_failure_v1 import (
            CapabilityProviderFailure,
            CapabilityProviderFailureCode,
        )

        plain_response = {
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "role": "assistant",
                    "status": "completed",
                    "content": [{"type": "output_text", "text": "I performed the tool."}],
                }
            ],
        }
        for handler, request in (
            (openai_provider.handle_image_generate, image_request),
            (openai_provider.handle_web_search, web_request),
        ):
            transport = RecordingTransport(
                chunks=(stream_event({"type": "response.completed", "response": plain_response}),)
            )
            with (
                self.subTest(handler=handler.__name__),
                patch.object(openai_provider, "_run_openai_http_transport_process", transport),
            ):
                result = handler(
                    SimpleNamespace(payload=request(model_id="future-provider-model-omega")),
                    ProviderOperationContext(),
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
            self.assertEqual(len(transport.calls), 1)


class OpenAIAccountCatalogCacheTests(unittest.TestCase):
    def setUp(self):
        from openai_provider import discovery

        self.discovery = discovery
        discovery._CATALOG_CACHE.clear()
        discovery._CATALOG_IN_FLIGHT.clear()
        self.addCleanup(discovery._CATALOG_CACHE.clear)
        self.addCleanup(discovery._CATALOG_IN_FLIGHT.clear)
        self.query = SimpleNamespace(
            schema_id="model.provider_account_catalog.query.v1", max_models=3
        )
        self.response = {
            "object": "list",
            "data": [
                {"object": "model", "id": "future-provider-model-omega"},
                {"object": "model", "id": "future-provider-model-beta"},
            ],
        }

    def test_roles_share_catalog_but_every_read_requires_current_authority(self):
        context = ProviderOperationContext()
        with patch.object(openai_provider, "_get_openai_json", return_value=self.response) as get:
            small = openai_provider.resolve_openai_account_catalog(
                SimpleNamespace(schema_id=self.query.schema_id, max_models=1), context
            )
            large = openai_provider.resolve_openai_account_catalog(self.query, context)
            small["models"][0]["model_id"] = "modified-by-caller"
            repeated = openai_provider.resolve_openai_account_catalog(self.query, context)
        self.assertEqual(get.call_count, 1)
        self.assertEqual(context.bound_connection_requests, 3)
        self.assertEqual(len(small["models"]), 1)
        self.assertEqual(len(large["models"]), 2)
        self.assertEqual(large, repeated)
        with (
            patch.object(context, "require_bound_connection", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            openai_provider.resolve_openai_account_catalog(self.query, context)
        with (
            patch.object(context.connection, "require_secret", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            openai_provider.resolve_openai_account_catalog(self.query, context)

    def test_concurrent_catalog_requests_single_flight(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier, Event

        joined = Barrier(8)
        started, release = Event(), Event()
        contexts = [ProviderOperationContext() for _ in range(8)]

        def fetch(**kwargs):
            started.set()
            if not release.wait(2):
                raise AssertionError("test did not release the catalog fetch")
            return self.response

        def invoke(context):
            joined.wait(timeout=2)
            return openai_provider.resolve_openai_account_catalog(self.query, context)

        with (
            patch.object(openai_provider, "_get_openai_json", side_effect=fetch) as get,
            ThreadPoolExecutor(max_workers=8) as executor,
        ):
            futures = [executor.submit(invoke, context) for context in contexts]
            try:
                self.assertTrue(started.wait(2))
            finally:
                release.set()
            results = [future.result(timeout=3) for future in futures]
        self.assertEqual(get.call_count, 1)
        self.assertTrue(all(result == results[0] for result in results))
        self.assertTrue(all(context.bound_connection_requests == 1 for context in contexts))
        self.assertEqual(self.discovery._CATALOG_IN_FLIGHT, {})

    def test_cache_scope_tracks_connection_organization_credential_and_endpoint(self):
        contexts = [
            ProviderOperationContext(),
            ProviderOperationContext(credential_value="rotated-non-secret-test-value"),
            ProviderOperationContext(settings={"organization_id": "org_other"}),
            ProviderOperationContext(),
        ]
        contexts[-1].connection.connection_id = "other-connection"
        with patch.object(openai_provider, "_get_openai_json", return_value=self.response) as get:
            for context in contexts:
                openai_provider.resolve_openai_account_catalog(self.query, context)
            with patch.object(
                self.discovery, "OPENAI_MODELS_URL", "https://example.invalid/models"
            ):
                openai_provider.resolve_openai_account_catalog(self.query, contexts[0])
        self.assertEqual(get.call_count, 5)
        self.assertNotIn("rotated-non-secret-test-value", repr(self.discovery._CATALOG_CACHE))

    def test_cache_expiry_failure_and_capacity_preserve_bounded_fetches(self):
        context = ProviderOperationContext()
        with (
            patch.object(openai_provider, "_get_openai_json", return_value=self.response) as get,
            patch.object(self.discovery.time, "monotonic", return_value=1) as clock,
        ):
            openai_provider.resolve_openai_account_catalog(self.query, context)
            clock.return_value = 60
            openai_provider.resolve_openai_account_catalog(self.query, context)
            self.assertEqual(get.call_count, 1)
            clock.return_value = 61
            openai_provider.resolve_openai_account_catalog(self.query, context)
            self.assertEqual(get.call_count, 2)
            for number in range(10):
                context.connection.connection_id = f"other-{number}"
                openai_provider.resolve_openai_account_catalog(self.query, context)
            self.assertEqual(len(self.discovery._CATALOG_CACHE), 8)
            self.assertLessEqual(len(self.discovery._CATALOG_IN_FLIGHT), 8)
        context.connection.connection_id = "failure-scope"
        with patch.object(
            openai_provider,
            "_get_openai_json",
            side_effect=[openai_provider.OpenAIProviderRuntimeError("failed"), self.response],
        ) as get:
            with self.assertRaises(openai_provider.OpenAIProviderRuntimeError):
                openai_provider.resolve_openai_account_catalog(self.query, context)
            self.assertEqual(self.discovery._CATALOG_IN_FLIGHT, {})
            openai_provider.resolve_openai_account_catalog(self.query, context)
        self.assertEqual(get.call_count, 2)

    def test_distinct_inflight_scopes_are_bounded_without_extra_transport(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event, Lock

        admitted, release, lock = Event(), Event(), Lock()
        count = 0

        def fetch(**kwargs):
            nonlocal count
            with lock:
                count += 1
                if count == 8:
                    admitted.set()
            if not release.wait(2):
                raise AssertionError("test did not release bounded catalog fetches")
            return self.response

        contexts = [ProviderOperationContext() for _ in range(9)]
        for number, context in enumerate(contexts):
            context.connection.connection_id = f"parallel-{number}"
        with (
            patch.object(openai_provider, "_get_openai_json", side_effect=fetch) as get,
            ThreadPoolExecutor(max_workers=8) as executor,
        ):
            futures = [
                executor.submit(openai_provider.resolve_openai_account_catalog, self.query, context)
                for context in contexts[:8]
            ]
            try:
                self.assertTrue(admitted.wait(2))
                with self.assertRaisesRegex(openai_provider.OpenAIProviderRuntimeError, "busy"):
                    openai_provider.resolve_openai_account_catalog(self.query, contexts[-1])
            finally:
                release.set()
            for future in futures:
                future.result(timeout=3)
        self.assertEqual(get.call_count, 8)
        self.assertEqual(self.discovery._CATALOG_IN_FLIGHT, {})
