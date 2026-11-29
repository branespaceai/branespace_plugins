from __future__ import annotations

import unittest

import searxng_search_provider


def options_query(*, requested_model_id=None, max_options=256):
    return {
        "schema_id": "agent.tool.provider_options.query.v1",
        "schema_version": 1,
        "requested_model_id": requested_model_id,
        "max_options": max_options,
    }


class SearxngProviderOptionsTests(unittest.TestCase):
    def test_exposes_one_provider_owned_service_target(self) -> None:
        result = searxng_search_provider.resolve_searxng_web_search_options(
            options_query(), object()
        )

        self.assertEqual(
            result,
            {
                "schema_id": "agent.tool.provider_options.v1",
                "schema_version": 1,
                "provider_id": searxng_search_provider.SEARXNG_WEB_SEARCH_PROVIDER_ID,
                "provider_plugin_id": searxng_search_provider.SEARXNG_PLUGIN_ID,
                "capability_name": "web.search",
                "options": [
                    {
                        "model_id": searxng_search_provider.SEARXNG_SERVICE_TARGET_ID,
                        "availability": "available",
                    }
                ],
            },
        )
        exact = searxng_search_provider.resolve_searxng_web_search_options(
            options_query(requested_model_id=searxng_search_provider.SEARXNG_SERVICE_TARGET_ID),
            object(),
        )
        self.assertEqual(result, exact)

    def test_independent_model_id_is_not_substituted_or_advertised(self) -> None:
        result = searxng_search_provider.resolve_searxng_web_search_options(
            options_query(requested_model_id="qwen3:8b"), object()
        )

        self.assertEqual(result["options"], [])

    def test_options_never_read_the_connection(self) -> None:
        class NoConnectionContext:
            def __getattr__(self, name):
                raise AssertionError(f"options must not use context.{name}")

        result = searxng_search_provider.resolve_searxng_web_search_options(
            options_query(), NoConnectionContext()
        )

        self.assertEqual(len(result["options"]), 1)

    def test_malformed_options_queries_fail_closed(self) -> None:
        cases = (
            {**options_query(), "schema_id": "wrong.v1"},
            {**options_query(), "schema_version": True},
            {**options_query(), "requested_model_id": " searxng-search-v1"},
            {**options_query(), "requested_model_id": ""},
            {**options_query(), "max_options": 0},
            {**options_query(), "max_options": 257},
            {**options_query(), "extra": True},
            [("schema_id", "agent.tool.provider_options.query.v1")],
        )
        for query in cases:
            with self.subTest(query=query), self.assertRaises(ValueError):
                searxng_search_provider.resolve_searxng_web_search_options(query, object())


if __name__ == "__main__":
    unittest.main()
