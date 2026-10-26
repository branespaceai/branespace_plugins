import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import gemini_provider.discovery as discovery
from gemini_provider.api import BASE_URL, GeminiProviderError


class GeminiDiscoveryTests(unittest.TestCase):
    def query(self, limit=256):
        return SimpleNamespace(
            schema_id="model.provider_account_catalog.query.v1", max_models=limit
        )

    def context(self, settings=None):
        key = SimpleNamespace(reveal=Mock(return_value="synthetic-key"))
        connection = SimpleNamespace(settings=settings or {}, require_secret=Mock(return_value=key))
        return SimpleNamespace(require_bound_connection=Mock(return_value=connection))

    def test_future_account_model_is_fetched_without_hardcoded_default(self):
        context = self.context()
        response = {
            "models": [
                {"name": "models/future-2099", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/vector-2099", "supportedGenerationMethods": ["embedContent"]},
            ]
        }
        with patch.object(discovery, "request_json", return_value=response) as get:
            result = discovery.resolve_account_catalog(self.query(), context)
        self.assertEqual([item["model_id"] for item in result["models"]], ["future-2099"])
        self.assertEqual(result["models"][0]["classification"], "account_available")
        self.assertEqual(get.call_args.kwargs["url"], BASE_URL + "/models?pageSize=1000")
        self.assertEqual(get.call_args.kwargs["timeout"], 10)
        self.assertEqual(get.call_args.kwargs["max_response_bytes"], 4 * 1024 * 1024)
        context.require_bound_connection.assert_called_once_with()
        context.require_bound_connection.return_value.require_secret.assert_called_once_with(
            "api_key"
        )
        self.assertNotIn("api_key", get.call_args.kwargs["url"])

    def test_options_are_secretless_and_never_enumerate_a_static_model_list(self):
        no_access = Mock()
        with patch.object(discovery, "request_json") as send:
            empty = discovery.resolve_model_options(
                SimpleNamespace(requested_model_id=None, max_options=256), no_access
            )
            selected = discovery.resolve_model_options(
                SimpleNamespace(requested_model_id="future-2099", max_options=1), no_access
            )
        self.assertEqual(empty["options"], ())
        self.assertEqual(selected["options"][0]["availability"], "available")
        send.assert_not_called()
        self.assertEqual(no_access.mock_calls, [])

    def test_limit_is_bounded_without_second_request_or_model_execution(self):
        response = {
            "models": [
                {"name": "models/z", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/a", "supportedGenerationMethods": ["generateContent"]},
            ],
            "nextPageToken": "opaque-next-page",
        }
        with patch.object(discovery, "request_json", return_value=response) as send:
            result = discovery.resolve_account_catalog(self.query(1), self.context())
        self.assertEqual([row["model_id"] for row in result["models"]], ["a"])
        send.assert_called_once()

    def test_malformed_catalog_is_not_successful_empty_catalog(self):
        bad = [
            {"models": None},
            {"models": [{"name": "models/../escape"}]},
            {"models": [{"name": "models/x", "supportedGenerationMethods": "generateContent"}]},
            {"models": [{"name": "models/x"}, {"name": "models/x"}]},
            {"models": [], "nextPageToken": 3},
            {"error": "private-provider-diagnostic"},
        ]
        for raw in bad:
            with (
                self.subTest(raw=raw),
                patch.object(discovery, "request_json", return_value=raw),
                self.assertRaises(GeminiProviderError),
            ):
                discovery.resolve_account_catalog(self.query(), self.context())

    def test_invalid_query_or_endpoint_never_dispatches_or_reveals_key(self):
        for query, settings in (
            (self.query(0), {}),
            (self.query(), {"base_url": "https://evil.invalid"}),
        ):
            context = self.context(settings)
            with (
                patch.object(discovery, "request_json") as send,
                self.assertRaises(GeminiProviderError),
            ):
                discovery.resolve_account_catalog(query, context)
            send.assert_not_called()
            context.require_bound_connection.return_value.require_secret.assert_not_called()

    def test_failure_is_not_cached_or_automatically_retried(self):
        with (
            patch.object(discovery, "request_json", side_effect=GeminiProviderError()) as send,
            self.assertRaises(GeminiProviderError),
        ):
            discovery.resolve_account_catalog(self.query(), self.context())
        send.assert_called_once()
