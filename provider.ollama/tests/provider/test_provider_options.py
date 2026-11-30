from __future__ import annotations

import unittest
import urllib.error
import urllib.request
from threading import Event, Lock, Thread
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.models.embed_v1 import (
    MODEL_EMBED_CAPABILITY_NAME,
)
from branespace.plugin_api.contracts.models.infer_v1 import MODEL_INFER_CAPABILITY_NAME
from tests.provider.support import (
    DIGEST_A,
    DIGEST_B,
    OLLAMA_DEFAULT_BASE_URL,
    OLLAMA_EMBEDDING_DIMENSIONS,
    OLLAMA_EMBEDDING_MODEL_ID,
    OLLAMA_EMBEDDING_PROVIDER_ID,
    OLLAMA_INFERENCE_MODEL_ID,
    OLLAMA_INFERENCE_PROVIDER_ID,
    FailOnOpenOllamaHTTP,
    FakeOptionsContext,
    ModelProviderOptionsQuery,
    RouteOllamaHTTP,
    SequencedTagsOllamaHTTP,
    assert_options_envelope,
    load_ollama_provider_module,
    required_provider_callable,
    resolved_target,
    show_model,
    tag_model,
)


class OllamaProviderOptionsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.provider = load_ollama_provider_module()

    def test_image_support_comes_from_the_exact_installed_model(self) -> None:
        models = {"gemma4:latest": ["completion", "vision"], "gemma4:text-build": ["completion"]}
        http = RouteOllamaHTTP(
            tags_response={
                "models": [
                    tag_model(model, digest)
                    for model, digest in zip(models, (DIGEST_A, DIGEST_B), strict=True)
                ]
            },
            show_responses={model: show_model(capabilities=caps) for model, caps in models.items()},
        )
        with patch("urllib.request.build_opener", return_value=http):
            catalog = self.provider.resolve_ollama_inference_options(
                ModelProviderOptionsQuery(None, 2, include_input_support=True),
                FakeOptionsContext(settings={"base_url": OLLAMA_DEFAULT_BASE_URL}),
            )
        self.assertEqual(
            {item["model_id"]: item["supports_image_input"] for item in catalog["options"]},
            {"gemma4:latest": True, "gemma4:text-build": False},
        )

    def test_catalog_uses_connection_settings_and_filters_capability_honestly(self) -> None:
        custom_base_url = "http://127.0.0.1:32115/api"
        models = [
            tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A),
            tag_model(OLLAMA_INFERENCE_MODEL_ID, DIGEST_B),
        ]
        http = RouteOllamaHTTP(
            tags_response={"models": models},
            show_responses={
                OLLAMA_EMBEDDING_MODEL_ID: show_model(
                    capabilities=["embedding"],
                    dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
                ),
                OLLAMA_INFERENCE_MODEL_ID: show_model(capabilities=["completion"]),
            },
        )
        embedding_context = FakeOptionsContext(
            settings={"base_url": custom_base_url, "temperature": 1.9, "top_p": 0.1}
        )
        inference_context = FakeOptionsContext(settings={"base_url": custom_base_url})
        query = ModelProviderOptionsQuery(requested_model_id=None, max_options=16)

        with patch("urllib.request.build_opener", return_value=http):
            embedding = required_provider_callable(
                self.provider,
                "resolve_ollama_embedding_options",
            )(query, embedding_context)
            inference = required_provider_callable(
                self.provider,
                "resolve_ollama_inference_options",
            )(query, inference_context)

        assert_options_envelope(
            self,
            envelope=embedding,
            provider_id=OLLAMA_EMBEDDING_PROVIDER_ID,
            capability_name=MODEL_EMBED_CAPABILITY_NAME,
        )
        self.assertEqual(
            embedding["options"],
            (
                {
                    "model_id": OLLAMA_EMBEDDING_MODEL_ID,
                    "availability": "available",
                    "resolved_target": resolved_target(
                        digest=DIGEST_A,
                        dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
                    ),
                },
            ),
        )
        assert_options_envelope(
            self,
            envelope=inference,
            provider_id=OLLAMA_INFERENCE_PROVIDER_ID,
            capability_name=MODEL_INFER_CAPABILITY_NAME,
        )
        self.assertEqual(
            inference["options"],
            (
                {
                    "model_id": OLLAMA_INFERENCE_MODEL_ID,
                    "availability": "available",
                    "resolved_target": {
                        "schema_id": "model.context_facts.v1",
                        "context_window_tokens": 8192,
                        "runtime_context_tokens": None,
                        "input_token_limit": None,
                        "output_token_limit": None,
                        "requires_runtime_allocation": True,
                        "model_revision": "b" * 64,
                    },
                },
            ),
        )
        self.assertEqual(embedding_context.require_calls, 1)
        self.assertEqual(inference_context.require_calls, 1)
        self.assertTrue(http.calls)
        for call in http.calls:
            self.assertTrue(call["url"].startswith(custom_base_url + "/"))
        show_calls = [call for call in http.calls if call["url"].endswith("/show")]
        self.assertTrue(show_calls)
        self.assertTrue(
            all(set(call["body"]) == {"model"} for call in show_calls),
        )

    def test_catalog_options_are_sorted_before_the_result_bound_is_applied(self) -> None:
        model_ids = ("zeta-embedding:latest", "alpha-embedding:latest")
        http = RouteOllamaHTTP(
            tags_response={
                "models": [
                    tag_model(model_ids[0], DIGEST_B),
                    tag_model(model_ids[1], DIGEST_A),
                ]
            },
            show_responses={
                model_id: show_model(
                    capabilities=["embedding"],
                    dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
                )
                for model_id in model_ids
            },
        )

        with patch("urllib.request.build_opener", return_value=http):
            envelope = required_provider_callable(
                self.provider,
                "resolve_ollama_embedding_options",
            )(
                ModelProviderOptionsQuery(requested_model_id=None, max_options=1),
                FakeOptionsContext(settings={}),
            )

        self.assertEqual(
            [option["model_id"] for option in envelope["options"]],
            ["alpha-embedding:latest"],
        )

    def test_exact_missing_or_wrong_capability_is_one_unavailable_option(self) -> None:
        exact_query = ModelProviderOptionsQuery(
            requested_model_id=OLLAMA_EMBEDDING_MODEL_ID,
            max_options=1,
        )
        cases = {
            "missing": RouteOllamaHTTP(tags_response={"models": []}),
            "wrong_capability": RouteOllamaHTTP(
                tags_response={"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A)]},
                show_responses={OLLAMA_EMBEDDING_MODEL_ID: show_model(capabilities=["completion"])},
            ),
        }

        for name, route_http in cases.items():
            with (
                self.subTest(name=name),
                patch(
                    "urllib.request.build_opener",
                    return_value=route_http,
                ),
            ):
                envelope = required_provider_callable(
                    self.provider,
                    "resolve_ollama_embedding_options",
                )(exact_query, FakeOptionsContext(settings={}))
            self.assertEqual(
                envelope["options"],
                (
                    {
                        "model_id": OLLAMA_EMBEDDING_MODEL_ID,
                        "availability": "unavailable",
                        "resolved_target": None,
                    },
                ),
            )

    def test_malformed_model_details_fail_closed_instead_of_advertising_availability(
        self,
    ) -> None:
        cases = {
            "capabilities_not_array": {
                "capabilities": "embedding",
                "model_info": {},
            },
            "missing_dimensions": show_model(capabilities=["embedding"]),
        }

        for name, show_response in cases.items():
            http = RouteOllamaHTTP(
                tags_response={"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A)]},
                show_responses={OLLAMA_EMBEDDING_MODEL_ID: show_response},
            )
            with (
                self.subTest(name=name),
                patch(
                    "urllib.request.build_opener",
                    return_value=http,
                ),
                self.assertRaises(self.provider.OllamaProviderRuntimeError) as raised,
            ):
                required_provider_callable(
                    self.provider,
                    "resolve_ollama_embedding_options",
                )(
                    ModelProviderOptionsQuery(
                        requested_model_id=OLLAMA_EMBEDDING_MODEL_ID,
                        max_options=1,
                    ),
                    FakeOptionsContext(settings={}),
                )
            self.assertEqual(str(raised.exception), "provider model details were invalid")

    def test_remote_model_or_host_metadata_is_rejected_under_local_process_identity(
        self,
    ) -> None:
        sentinel = "https://remote.private.example/models/qwen"
        for field_name in ("remote_model", "remote_host"):
            show_response = show_model(
                capabilities=["embedding"],
                dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
            )
            show_response[field_name] = sentinel
            http = RouteOllamaHTTP(
                tags_response={"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A)]},
                show_responses={OLLAMA_EMBEDDING_MODEL_ID: show_response},
            )
            with (
                self.subTest(field_name=field_name),
                patch(
                    "urllib.request.build_opener",
                    return_value=http,
                ),
                self.assertRaises(self.provider.OllamaProviderRuntimeError) as raised,
            ):
                required_provider_callable(
                    self.provider,
                    "resolve_ollama_embedding_options",
                )(
                    ModelProviderOptionsQuery(
                        requested_model_id=OLLAMA_EMBEDDING_MODEL_ID,
                        max_options=1,
                    ),
                    FakeOptionsContext(settings={}),
                )
            self.assertEqual(str(raised.exception), "provider model details were invalid")
            self.assertNotIn(sentinel, str(raised.exception))

    def test_remote_catalog_entry_fails_closed_under_local_process_identity(self) -> None:
        sentinel = "https://remote.private.example/models/qwen"
        for field_name in ("remote_model", "remote_host"):
            entry = tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A)
            entry[field_name] = sentinel
            http = RouteOllamaHTTP(tags_response={"models": [entry]})
            with (
                self.subTest(field_name=field_name),
                patch("urllib.request.build_opener", return_value=http),
                self.assertRaises(self.provider.OllamaProviderRuntimeError) as raised,
            ):
                required_provider_callable(
                    self.provider,
                    "resolve_ollama_embedding_options",
                )(
                    ModelProviderOptionsQuery(requested_model_id=None, max_options=1),
                    FakeOptionsContext(settings={}),
                )
            self.assertEqual(
                str(raised.exception),
                "provider model options response was invalid",
            )
            self.assertNotIn(sentinel, str(raised.exception))

    def test_exact_local_model_ignores_unrelated_remote_catalog_entry(self) -> None:
        remote_entry = tag_model("remote-only:latest", DIGEST_B)
        remote_entry["remote_host"] = "https://ollama.example.invalid"
        http = RouteOllamaHTTP(
            tags_response={
                "models": [
                    remote_entry,
                    tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A),
                ]
            },
            show_responses={
                OLLAMA_EMBEDDING_MODEL_ID: show_model(
                    capabilities=["embedding"],
                    dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
                )
            },
        )

        with patch("urllib.request.build_opener", return_value=http):
            envelope = required_provider_callable(
                self.provider,
                "resolve_ollama_embedding_options",
            )(
                ModelProviderOptionsQuery(
                    requested_model_id=OLLAMA_EMBEDDING_MODEL_ID,
                    max_options=1,
                ),
                FakeOptionsContext(settings={}),
            )

        self.assertEqual(
            envelope["options"][0]["resolved_target"],
            resolved_target(
                digest=DIGEST_A,
                dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
            ),
        )

    def test_explicit_cloud_model_ids_are_never_advertised_as_local(self) -> None:
        cloud_model_ids = (
            "gpt-oss:120b-cloud",
            "glm-5:cloud",
            "qwen:CLOUD",
            "registry.example:11434/team/model:tag-cloud",
        )
        query_modes = {
            "list": lambda _model_id: ModelProviderOptionsQuery(
                requested_model_id=None,
                max_options=1,
            ),
            "exact": lambda model_id: ModelProviderOptionsQuery(
                requested_model_id=model_id,
                max_options=1,
            ),
        }

        for model_id in cloud_model_ids:
            for mode, query_factory in query_modes.items():
                http = RouteOllamaHTTP(
                    tags_response={"models": [tag_model(model_id, DIGEST_A)]},
                    show_responses={
                        model_id: show_model(
                            capabilities=["embedding"],
                            dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
                        )
                    },
                )
                with (
                    self.subTest(model_id=model_id, mode=mode),
                    patch("urllib.request.build_opener", return_value=http),
                ):
                    envelope = required_provider_callable(
                        self.provider,
                        "resolve_ollama_embedding_options",
                    )(
                        query_factory(model_id),
                        FakeOptionsContext(settings={}),
                    )

                if mode == "list":
                    self.assertEqual(envelope["options"], ())
                else:
                    self.assertEqual(
                        envelope["options"],
                        (
                            {
                                "model_id": model_id,
                                "availability": "unavailable",
                                "resolved_target": None,
                            },
                        ),
                    )
                self.assertEqual([call["method"] for call in http.calls], ["GET"])

    def test_target_resolution_rechecks_tags_after_show_and_rejects_digest_drift(
        self,
    ) -> None:
        http = SequencedTagsOllamaHTTP(
            tag_responses=(
                {"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A)]},
                {"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_B)]},
            ),
            show_responses={
                OLLAMA_EMBEDDING_MODEL_ID: show_model(
                    capabilities=["embedding"],
                    dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
                )
            },
        )

        with patch("urllib.request.build_opener", return_value=http):
            envelope = required_provider_callable(
                self.provider,
                "resolve_ollama_embedding_options",
            )(
                ModelProviderOptionsQuery(
                    requested_model_id=OLLAMA_EMBEDDING_MODEL_ID,
                    max_options=1,
                ),
                FakeOptionsContext(settings={}),
            )

        self.assertEqual(
            envelope["options"],
            (
                {
                    "model_id": OLLAMA_EMBEDDING_MODEL_ID,
                    "availability": "unavailable",
                    "resolved_target": None,
                },
            ),
        )
        self.assertEqual(
            [(call["method"], call["url"]) for call in http.calls],
            [
                ("GET", f"{OLLAMA_DEFAULT_BASE_URL}/tags"),
                ("POST", f"{OLLAMA_DEFAULT_BASE_URL}/show"),
                ("GET", f"{OLLAMA_DEFAULT_BASE_URL}/tags"),
            ],
        )

    def test_catalog_inspection_and_result_are_bounded(self) -> None:
        models = [tag_model(f"completion-{index}:latest", f"{index:064x}") for index in range(300)]
        http = RouteOllamaHTTP(
            tags_response={"models": models},
            default_show_response=show_model(capabilities=["completion"]),
            maximum_show_calls=256,
        )

        with (
            patch("urllib.request.build_opener", return_value=http),
            self.assertRaises(self.provider.OllamaProviderRuntimeError) as raised,
        ):
            required_provider_callable(
                self.provider,
                "resolve_ollama_embedding_options",
            )(
                ModelProviderOptionsQuery(requested_model_id=None, max_options=1),
                FakeOptionsContext(settings={}),
            )

        self.assertEqual(
            str(raised.exception),
            "provider model options response was invalid",
        )
        show_calls = [call for call in http.calls if call["url"].endswith("/show")]
        self.assertEqual(show_calls, [])

    def test_catalog_transport_failure_aborts_without_retrying_other_models(self) -> None:
        http = RouteOllamaHTTP(
            tags_response={
                "models": [
                    tag_model("alpha:latest", DIGEST_A),
                    tag_model("beta:latest", DIGEST_B),
                ]
            },
            show_responses={},
        )

        with (
            patch("urllib.request.build_opener", return_value=http),
            self.assertRaises(self.provider.OllamaProviderRuntimeError) as raised,
        ):
            required_provider_callable(
                self.provider,
                "resolve_ollama_embedding_options",
            )(
                ModelProviderOptionsQuery(requested_model_id=None, max_options=1),
                FakeOptionsContext(settings={}),
            )

        self.assertEqual(str(raised.exception), "provider HTTP failure")
        self.assertEqual(
            [call["method"] for call in http.calls],
            ["GET", "POST"],
        )

    def test_catalog_discovery_has_one_overall_deadline(self) -> None:
        models = [tag_model(f"completion-{index}:latest", f"{index:064x}") for index in range(256)]
        http = RouteOllamaHTTP(
            tags_response={"models": models},
            default_show_response=show_model(capabilities=["completion"]),
            maximum_show_calls=1,
        )

        with (
            patch("urllib.request.build_opener", return_value=http),
            patch.object(
                self.provider,
                "monotonic",
                side_effect=(0.0, 0.0, 0.0, 0.0, 0.0, 31.0),
            ),
            self.assertRaises(self.provider.OllamaProviderRuntimeError) as raised,
        ):
            required_provider_callable(
                self.provider,
                "resolve_ollama_embedding_options",
            )(
                ModelProviderOptionsQuery(requested_model_id=None, max_options=1),
                FakeOptionsContext(settings={}),
            )

        self.assertEqual(str(raised.exception), "provider timeout")
        self.assertEqual([call["method"] for call in http.calls], ["GET", "POST"])

    def test_catalog_deadline_is_checked_after_terminal_show_response(self) -> None:
        queries = {
            "list_no_match": ModelProviderOptionsQuery(
                requested_model_id=None,
                max_options=1,
            ),
            "exact_wrong_capability": ModelProviderOptionsQuery(
                requested_model_id=OLLAMA_EMBEDDING_MODEL_ID,
                max_options=1,
            ),
        }

        for name, query in queries.items():
            http = RouteOllamaHTTP(
                tags_response={"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A)]},
                show_responses={OLLAMA_EMBEDDING_MODEL_ID: show_model(capabilities=["completion"])},
            )
            with (
                self.subTest(name=name),
                patch("urllib.request.build_opener", return_value=http),
                patch.object(
                    self.provider,
                    "monotonic",
                    side_effect=(0.0, 0.0, 0.0, 0.0, 31.0),
                ),
                self.assertRaises(self.provider.OllamaProviderRuntimeError) as raised,
            ):
                required_provider_callable(
                    self.provider,
                    "resolve_ollama_embedding_options",
                )(
                    query,
                    FakeOptionsContext(settings={}),
                )

            self.assertEqual(str(raised.exception), "provider timeout")
            self.assertEqual([call["method"] for call in http.calls], ["GET", "POST"])

    def test_catalog_get_and_show_post_bypass_proxies_and_reject_redirects(self) -> None:
        http = RouteOllamaHTTP(
            tags_response={"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A)]},
            show_responses={
                OLLAMA_EMBEDDING_MODEL_ID: show_model(
                    capabilities=["embedding"],
                    dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
                )
            },
        )
        handler_batches: list[tuple[object, ...]] = []

        def build_opener(*handlers):
            handler_batches.append(handlers)
            return http

        with patch("urllib.request.build_opener", side_effect=build_opener):
            envelope = required_provider_callable(
                self.provider,
                "resolve_ollama_embedding_options",
            )(
                ModelProviderOptionsQuery(requested_model_id=None, max_options=1),
                FakeOptionsContext(settings={}),
            )

        self.assertEqual(len(envelope["options"]), 1)
        self.assertEqual(
            [(call["method"], call["url"]) for call in http.calls],
            [
                ("GET", f"{OLLAMA_DEFAULT_BASE_URL}/tags"),
                ("POST", f"{OLLAMA_DEFAULT_BASE_URL}/show"),
                ("GET", f"{OLLAMA_DEFAULT_BASE_URL}/tags"),
            ],
        )
        self.assertEqual(len(handler_batches), 3)
        for handlers in handler_batches:
            proxy_handlers = [
                handler for handler in handlers if isinstance(handler, urllib.request.ProxyHandler)
            ]
            self.assertEqual(len(proxy_handlers), 1)
            self.assertEqual(proxy_handlers[0].proxies, {})
            self.assertTrue(
                any(
                    isinstance(handler, self.provider._RejectOllamaRedirects)
                    for handler in handlers
                )
            )

    def test_invalid_nonloopback_settings_fail_before_catalog_http(self) -> None:
        context = FakeOptionsContext(settings={"base_url": "http://192.168.1.20:11434/api"})
        http = FailOnOpenOllamaHTTP()

        with (
            patch("urllib.request.build_opener", return_value=http),
            self.assertRaises(self.provider.OllamaProviderRuntimeError) as raised,
        ):
            required_provider_callable(
                self.provider,
                "resolve_ollama_embedding_options",
            )(
                ModelProviderOptionsQuery(requested_model_id=None, max_options=1),
                context,
            )

        self.assertEqual(str(raised.exception), "invalid local Ollama base URL")
        self.assertEqual(context.require_calls, 1)
        self.assertEqual(http.calls, 0)


if __name__ == "__main__":
    unittest.main()


class OllamaDiscoveryCacheTests(unittest.TestCase):
    def setUp(self):
        self.provider = load_ollama_provider_module()
        self.query = ModelProviderOptionsQuery(OLLAMA_EMBEDDING_MODEL_ID, 1)
        self.context = FakeOptionsContext(settings={})
        self.http = RouteOllamaHTTP(
            tags_response={"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A)]},
            show_responses={
                OLLAMA_EMBEDDING_MODEL_ID: show_model(
                    capabilities=["embedding"],
                    dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
                )
            },
        )

    def resolve(self, *, context=None):
        return self.provider.resolve_ollama_embedding_options(
            self.query,
            self.context if context is None else context,
        )

    def test_warm_exact_discovery_uses_one_live_tag_and_current_connection(self):
        with patch("urllib.request.build_opener", return_value=self.http):
            first = self.resolve()
            second = self.resolve()
        self.assertEqual(first, second)
        self.assertEqual(self.context.require_calls, 2)
        self.assertEqual(
            [call["method"] for call in self.http.calls], ["GET", "POST", "GET", "GET"]
        )

    def test_catalog_publishes_misses_together_without_extra_cold_tags(self):
        models = ["unfamiliar-a:local", "new-family-b:local"]
        http = RouteOllamaHTTP(
            tags_response={"models": [tag_model(name, DIGEST_A) for name in models]},
            show_responses={name: show_model(capabilities=["completion"]) for name in models},
        )
        with patch("urllib.request.build_opener", return_value=http):
            for _ in range(2):
                result = self.provider.resolve_ollama_inference_options(
                    ModelProviderOptionsQuery(None, 16),
                    self.context,
                )
                self.assertEqual(
                    [option["model_id"] for option in result["options"]], sorted(models)
                )
        self.assertEqual(
            [call["method"] for call in http.calls],
            ["GET", "GET", "POST", "POST", "GET", "GET", "GET", "GET"],
        )

    def test_endpoint_settings_and_model_digest_partition_cached_facts(self):
        with patch("urllib.request.build_opener", return_value=self.http):
            self.resolve()
            self.resolve(context=FakeOptionsContext(settings={"temperature": 0.5}))
            self.resolve(
                context=FakeOptionsContext(settings={"base_url": "http://127.0.0.1:23115/api"})
            )
            self.http.tags_response = {"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_B)]}
            self.resolve()
        self.assertEqual(sum(call["method"] == "POST" for call in self.http.calls), 4)

    def test_changed_digest_does_not_publish_speculative_show_under_old_digest(self):
        http = SequencedTagsOllamaHTTP(
            tag_responses=[
                {"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, digest)]}
                for digest in (DIGEST_A, DIGEST_B, DIGEST_A, DIGEST_A)
            ],
            show_responses=self.http.show_responses,
        )
        with patch("urllib.request.build_opener", return_value=http):
            self.assertEqual(self.resolve()["options"][0]["availability"], "unavailable")
            self.assertEqual(self.resolve()["options"][0]["availability"], "available")
        self.assertEqual(sum(call["method"] == "POST" for call in http.calls), 2)

    def test_cached_details_never_skip_runtime_show_or_disclose_to_remote_model(self):
        with patch("urllib.request.build_opener", return_value=self.http):
            self.resolve()
            self.http.show_responses[OLLAMA_EMBEDDING_MODEL_ID]["remote_host"] = (
                "https://remote.example"
            )
            with self.assertRaisesRegex(
                self.provider.OllamaProviderRuntimeError, "details were invalid"
            ):
                self.provider._require_current_ollama_local_model(
                    base_url=OLLAMA_DEFAULT_BASE_URL,
                    model_id=OLLAMA_EMBEDDING_MODEL_ID,
                    required_capability="embedding",
                )
        self.assertEqual(sum(call["method"] == "POST" for call in self.http.calls), 2)

    def test_malformed_details_are_not_retained_and_later_valid_observation_can_recover(self):
        self.http.show_responses[OLLAMA_EMBEDDING_MODEL_ID] = {"capabilities": "invalid"}
        with patch("urllib.request.build_opener", return_value=self.http):
            for _ in range(2):
                with self.assertRaises(self.provider.OllamaProviderRuntimeError):
                    self.resolve()
            self.http.show_responses[OLLAMA_EMBEDDING_MODEL_ID] = show_model(
                capabilities=["embedding"],
                dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
            )
            self.resolve()
        self.assertEqual(sum(call["method"] == "POST" for call in self.http.calls), 3)
        self.assertEqual(self.provider._model_details_cache._inflight, {})

    def test_cache_retains_only_bounded_metadata_and_returns_detached_values(self):
        self.http.show_responses[OLLAMA_EMBEDDING_MODEL_ID]["template"] = (
            "private template sentinel"
        )
        with patch("urllib.request.build_opener", return_value=self.http):
            first = self.resolve()
            first["options"][0]["resolved_target"]["dimensions"] = 5
            second = self.resolve()
        self.assertEqual(
            second["options"][0]["resolved_target"]["dimensions"], OLLAMA_EMBEDDING_DIMENSIONS
        )
        self.assertNotIn(
            "private template sentinel", repr(self.provider._model_details_cache._entries)
        )

    def test_cache_expires_and_evicts_with_a_fixed_capacity(self):
        cache = self.provider._model_details_cache
        clock = self.enterContext(patch.object(self.provider, "_metadata_clock", return_value=0.0))
        fetch = Mock(return_value={"capabilities": ["completion"]})

        def resolve(index):
            key = ("endpoint", b"settings", str(index), DIGEST_A)
            with cache.batch() as pending:
                result = cache.resolve(key, deadline=float("inf"), pending=pending, fetch=fetch)
                cache.confirm(pending, {str(index): DIGEST_A})
                return result

        for index in range(257):
            resolve(index)
        self.assertEqual(len(cache._entries), 256)
        resolve(0)
        self.assertEqual(fetch.call_count, 258)
        resolve(0)
        self.assertEqual(fetch.call_count, 258)
        clock.return_value = 61.0
        resolve(0)
        self.assertEqual(fetch.call_count, 259)

    def test_concurrent_same_model_miss_coalesces_show_but_each_checks_tags(self):
        entered, release = Event(), Event()
        waiter_entered = Event()
        waiter_lock, waiting_count = Lock(), [0]
        calls = []
        errors = []
        original = self.provider._post_ollama_json
        future_result = self.provider.Future.result

        def wait_on_owner(future, *args, **kwargs):
            with waiter_lock:
                waiting_count[0] += 1
                if waiting_count[0] == 3:
                    waiter_entered.set()
            return future_result(future, *args, **kwargs)

        def delayed_show(**kwargs):
            entered.set()
            self.assertTrue(release.wait(2))
            return original(**kwargs)

        def resolve():
            try:
                calls.append(self.resolve())
            except BaseException as error:
                errors.append(error)

        with (
            patch("urllib.request.build_opener", return_value=self.http),
            patch.object(self.provider, "_post_ollama_json", side_effect=delayed_show) as show,
            patch.object(self.provider.Future, "result", wait_on_owner),
        ):
            leader = Thread(target=resolve)
            leader.start()
            self.assertTrue(entered.wait(1))
            followers = [Thread(target=resolve) for _ in range(3)]
            for follower in followers:
                follower.start()
            self.assertTrue(waiter_entered.wait(1))
            release.set()
            for thread in (leader, *followers):
                thread.join(2)
                self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(len(calls), 4)
        self.assertEqual(show.call_count, 1)
        self.assertEqual(sum(call["method"] == "GET" for call in self.http.calls), 8)

    def test_exact_waiter_rechecks_tags_after_owner_completes(self):
        cache = self.provider._model_details_cache
        entered = Event()
        results, errors = [], []
        original = self.provider.Future.result

        def waiting(future, *args, **kwargs):
            entered.set()
            return original(future, *args, **kwargs)

        def waiter():
            try:
                results.append(self.resolve())
            except BaseException as error:
                errors.append(error)

        with (
            patch("urllib.request.build_opener", return_value=self.http),
            patch.object(self.provider.Future, "result", waiting),
            cache.batch() as pending,
        ):
            self.provider._cached_ollama_model_details(
                base_url=OLLAMA_DEFAULT_BASE_URL,
                settings={},
                model_id=OLLAMA_EMBEDDING_MODEL_ID,
                digest=DIGEST_A,
                deadline=float("inf"),
                pending=pending,
            )
            thread = Thread(target=waiter)
            thread.start()
            try:
                self.assertTrue(entered.wait(1))
                self.http.tags_response = {
                    "models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_B)]
                }
            finally:
                cache.confirm(pending, {OLLAMA_EMBEDDING_MODEL_ID: DIGEST_A})
                thread.join(2)
            self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(results[0]["options"][0]["availability"], "unavailable")
        self.assertEqual(sum(call["method"] == "GET" for call in self.http.calls), 2)

    def test_expired_exact_cache_retains_cold_closing_tag_check(self):
        with (
            patch("urllib.request.build_opener", return_value=self.http),
            patch.object(self.provider, "_metadata_clock", return_value=0.0) as clock,
        ):
            self.resolve()
            clock.return_value = 60.0
            self.resolve()
        self.assertEqual(
            [call["method"] for call in self.http.calls],
            ["GET", "POST", "GET", "GET", "POST", "GET"],
        )

    def test_warm_exact_cache_cannot_invent_missing_capability(self):
        self.http.show_responses[OLLAMA_EMBEDDING_MODEL_ID] = show_model(
            capabilities=["completion"]
        )
        with patch("urllib.request.build_opener", return_value=self.http):
            self.resolve()
            self.assertEqual(self.resolve()["options"][0]["availability"], "unavailable")
        self.assertEqual(len(self.http.calls), 4)

    def test_waiter_deadline_does_not_cancel_or_poison_owner(self):
        cache = self.provider._model_details_cache
        key = ("endpoint", b"settings", "model", DIGEST_A)
        errors = []
        with cache.batch() as pending:
            cache.resolve(
                key,
                deadline=float("inf"),
                pending=pending,
                fetch=lambda: {"capabilities": ["completion"]},
            )

            def waiter():
                try:
                    with cache.batch() as other:
                        cache.resolve(
                            key,
                            deadline=self.provider.monotonic() + 0.001,
                            pending=other,
                            fetch=lambda: self.fail("unexpected fetch"),
                        )
                except self.provider.OllamaProviderRuntimeError as error:
                    errors.append(str(error))

            thread = Thread(target=waiter)
            thread.start()
            thread.join(1)
            self.assertFalse(thread.is_alive())
            self.assertEqual(errors, ["provider timeout"])
            cache.confirm(pending, {"model": DIGEST_A})
        self.assertIn(key, cache._entries)
        self.assertEqual(cache._inflight, {})

    def test_abandoned_owner_releases_waiters_without_caching_failure(self):
        cache = self.provider._model_details_cache
        key = ("endpoint", b"settings", "model", DIGEST_A)
        entered, finished = Event(), Event()
        errors = []
        original = self.provider.Future.result

        def waiting(future, *args, **kwargs):
            entered.set()
            return original(future, *args, **kwargs)

        def waiter():
            try:
                with cache.batch() as pending:
                    cache.resolve(
                        key,
                        deadline=self.provider.monotonic() + 1,
                        pending=pending,
                        fetch=lambda: self.fail("unexpected replay"),
                    )
            except self.provider.OllamaProviderRuntimeError as error:
                errors.append(str(error))
            finally:
                finished.set()

        with patch.object(self.provider.Future, "result", waiting):
            with cache.batch() as pending:
                cache.resolve(
                    key,
                    deadline=float("inf"),
                    pending=pending,
                    fetch=lambda: {"capabilities": ["completion"]},
                )
                thread = Thread(target=waiter)
                thread.start()
                self.assertTrue(entered.wait(1))
                # No confirm: caller exits after a failed final tags check.
            self.assertTrue(finished.wait(1))
            thread.join(1)
        self.assertEqual(errors, ["provider metadata unavailable"])
        self.assertEqual(cache._entries, {})
        self.assertEqual(cache._inflight, {})

    def test_inflight_capacity_rejects_before_another_metadata_fetch(self):
        cache = self.provider._model_details_cache
        fetch = Mock(return_value={"capabilities": ["completion"]})
        with cache.batch() as pending:
            for index in range(256):
                cache.resolve(
                    ("endpoint", b"settings", str(index), DIGEST_A),
                    deadline=float("inf"),
                    pending=pending,
                    fetch=fetch,
                )
            with self.assertRaisesRegex(self.provider.OllamaProviderRuntimeError, "capacity"):
                cache.resolve(
                    ("endpoint", b"settings", "other", DIGEST_A),
                    deadline=float("inf"),
                    pending=pending,
                    fetch=fetch,
                )
            self.assertEqual(fetch.call_count, 256)
        self.assertEqual(cache._inflight, {})
