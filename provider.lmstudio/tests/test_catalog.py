"""Loaded-instance discovery from synthetic `GET /api/v1/models` responses."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fixtures import (
    EMBEDDING_MODEL,
    MODEL,
    TEXT_MODEL,
    catalog_bytes,
    connection,
    embedder,
    llm,
)

from lmstudio_provider import api
from lmstudio_provider import catalog as discovery
from lmstudio_provider.transport import LmStudioHttpTransportError


def instances(*rows):
    with patch.object(
        api, "run_lmstudio_http_transport_process", return_value=catalog_bytes(*rows)
    ):
        return discovery.model_instances(connection())


def options(*rows, requested=None, include=False, **settings):
    query = SimpleNamespace(
        requested_model_id=requested, max_options=256, include_input_support=include
    )
    context = SimpleNamespace(require_bound_connection_settings=lambda: settings)
    with patch.object(
        api, "run_lmstudio_http_transport_process", return_value=catalog_bytes(*rows)
    ):
        return discovery.resolve_model_options(query, context)


class CatalogTests(unittest.TestCase):
    def test_only_loaded_instances_are_offered_with_documented_facts(self):
        found = instances(
            llm(),
            llm("publisher/downloaded-only", instances=()),
            embedder(),
            llm(
                "publisher/two-copies", instances=("publisher/two-copies", "publisher/two-copies:2")
            ),
        )
        self.assertEqual(
            set(found),
            {MODEL, EMBEDDING_MODEL, "publisher/two-copies", "publisher/two-copies:2"},
        )
        self.assertEqual(
            found[MODEL],
            {
                "key": MODEL,
                "type": "llm",
                "vision": True,
                "trained_for_tools": True,
                "context_length": 8192,
                "max_context_length": 32768,
            },
        )
        self.assertEqual(found["publisher/two-copies:2"]["key"], "publisher/two-copies")
        self.assertEqual(found[EMBEDDING_MODEL]["type"], "embedding")

    def test_only_an_explicit_true_flag_supports_tool_requests(self):
        for capabilities in ({}, {"trained_for_tool_use": "true"}, {"trained_for_tool_use": False}):
            with self.subTest(capabilities=capabilities):
                row = llm() | {"capabilities": capabilities}
                found = instances(row)
                self.assertFalse(found[MODEL]["trained_for_tools"])
                self.assertEqual(discovery.require_instance(found, MODEL, "llm"), found[MODEL])
                with self.assertRaises(discovery.LmStudioHttpTransportError):
                    discovery.require_instance(found, MODEL, "llm", tools=True)

    def test_context_facts_report_the_loaded_allocation_without_a_revision(self):
        facts = discovery.context_facts(instances(llm())[MODEL])
        self.assertEqual(facts["context_window_tokens"], 32768)
        self.assertEqual(facts["runtime_context_tokens"], 8192)
        self.assertTrue(facts["requires_runtime_allocation"])
        self.assertIsNone(facts["model_revision"])

    def test_missing_capabilities_mean_no_vision_and_decision_models_are_not_served(self):
        row = llm(TEXT_MODEL)
        del row["capabilities"]
        decision = {
            "type": "decision",
            "publisher": "publisher",
            "key": "publisher/decider",
            "loaded_instances": [{"id": "publisher/decider"}],
            "max_context_length": None,
            "format": "gguf",
        }
        future = llm("publisher/future-kind") | {"type": "speech"}
        found = instances(row, decision, future)
        self.assertEqual(set(found), {TEXT_MODEL})
        self.assertFalse(found[TEXT_MODEL]["vision"])

    def test_identifier_naming_another_model_is_withheld_as_ambiguous(self):
        found = instances(
            llm("publisher/a", instances=("publisher/b",)),
            llm("publisher/b", instances=()),
            llm("publisher/c", instances=("custom-name",)),
        )
        self.assertEqual(set(found), {"custom-name"})
        self.assertEqual(
            discovery.response_model_ids(found["custom-name"], "custom-name"),
            frozenset({"custom-name", "publisher/c"}),
        )

    def test_malformed_or_duplicate_rows_fail_closed(self):
        broken_capability = llm()
        broken_capability["capabilities"]["vision"] = "yes"
        for raw in (
            {"data": []},
            {"models": [llm(), llm()]},
            {"models": [llm("a", instances=("same",)), llm("b", instances=("same",))]},
            {"models": [llm(context_length=0)]},
            {"models": [llm(context_length=True)]},
            {"models": [llm(maximum="32768")]},
            {"models": [llm() | {"loaded_instances": {}}]},
            {"models": [llm() | {"loaded_instances": [{"id": MODEL}]}]},
            {"models": [llm() | {"key": " padded"}]},
            {"models": [broken_capability]},
        ):
            with (
                self.subTest(raw=raw),
                patch.object(
                    api,
                    "run_lmstudio_http_transport_process",
                    return_value=json.dumps(raw).encode(),
                ),
                self.assertRaises(api.LmStudioProviderError),
            ):
                discovery.model_instances(connection())

    def test_unloaded_or_wrong_kind_model_is_resource_unavailable(self):
        found = instances()
        self.assertEqual(discovery.require_instance(found, MODEL, "llm")["key"], MODEL)
        for model, kind in ((MODEL, "embedding"), (EMBEDDING_MODEL, "llm"), ("absent", "llm")):
            with self.subTest(model=model), self.assertRaises(LmStudioHttpTransportError) as caught:
                discovery.require_instance(found, model, kind)
            self.assertEqual(caught.exception.failure_code, "resource_unavailable")

    def test_secretless_options_list_loaded_language_models_and_optional_image_support(self):
        result = options()
        self.assertEqual(
            [row["model_id"] for row in result["options"]], sorted((MODEL, TEXT_MODEL))
        )
        self.assertTrue(all("supports_image_input" not in row for row in result["options"]))
        detailed = options(include=True)
        self.assertEqual(
            {row["model_id"]: row["supports_image_input"] for row in detailed["options"]},
            {MODEL: True, TEXT_MODEL: False},
        )
        self.assertEqual(detailed["options"][0]["resolved_target"]["runtime_context_tokens"], 8192)

    def test_requested_model_that_is_not_loaded_is_unavailable_not_loaded(self):
        for requested in ("publisher/downloaded-only", EMBEDDING_MODEL):
            with self.subTest(requested=requested):
                result = options(
                    llm(),
                    llm("publisher/downloaded-only", instances=()),
                    embedder(),
                    requested=requested,
                    include=True,
                )
                self.assertEqual(
                    result["options"],
                    (
                        {
                            "model_id": requested,
                            "availability": "unavailable",
                            "resolved_target": None,
                        },
                    ),
                )

    def test_keyed_secretless_options_do_not_enumerate_or_access_secrets(self):
        context = SimpleNamespace(
            require_bound_connection_settings=lambda: {"authentication_required": True}
        )
        with patch.object(discovery, "request_json") as send:
            result = discovery.resolve_model_options(
                SimpleNamespace(requested_model_id=None, max_options=256), context
            )
            explicit = discovery.resolve_model_options(
                SimpleNamespace(requested_model_id=MODEL, max_options=256), context
            )
        self.assertEqual(result["options"], ())
        # Accepted unchecked; the pre-dispatch list read is what refuses it.
        self.assertEqual(explicit["options"][0]["availability"], "available")
        self.assertEqual(explicit["options"][0]["resolved_target"], None)
        send.assert_not_called()

    def test_account_catalog_uses_scoped_token_and_lists_only_loaded_language_models(self):
        conn = connection(authentication_required=True)
        conn.require_secret.return_value.reveal.return_value = "synthetic-token"
        with patch.object(
            api, "run_lmstudio_http_transport_process", return_value=catalog_bytes()
        ) as send:
            result = discovery.resolve_account_catalog(
                SimpleNamespace(
                    schema_id="model.provider_account_catalog.query.v1", max_models=256
                ),
                SimpleNamespace(require_bound_connection=Mock(return_value=conn)),
            )
        self.assertEqual([row["model_id"] for row in result["models"]], sorted((MODEL, TEXT_MODEL)))
        self.assertTrue(
            all(row["classification"] == "account_available" for row in result["models"])
        )
        sent = send.call_args.args[0]
        self.assertEqual(sent.get_header("Authorization"), "Bearer synthetic-token")
        self.assertEqual(
            (sent.get_method(), sent.full_url), ("GET", "http://127.0.0.1:1234/api/v1/models")
        )
        conn.require_secret.assert_called_once_with("api_key")

    def test_invalid_queries_are_rejected_before_any_request(self):
        with patch.object(discovery, "request_json") as send:
            for limit in (0, 257, True, None):
                with self.subTest(limit=limit), self.assertRaises(api.LmStudioProviderError):
                    discovery.resolve_model_options(
                        SimpleNamespace(requested_model_id=None, max_options=limit),
                        SimpleNamespace(require_bound_connection_settings=lambda: {}),
                    )
            with self.assertRaises(api.LmStudioProviderError):
                discovery.resolve_account_catalog(
                    SimpleNamespace(schema_id="other", max_models=10), SimpleNamespace()
                )
        send.assert_not_called()
