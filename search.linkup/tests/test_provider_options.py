from __future__ import annotations

import unittest

import linkup_search_provider


def options_query(*, requested_model_id=None, max_options=256):
    return {
        "schema_id": "agent.tool.provider_options.query.v1",
        "schema_version": 1,
        "requested_model_id": requested_model_id,
        "max_options": max_options,
    }


class LinkupProviderOptionsTests(unittest.TestCase):
    def test_exposes_one_provider_owned_service_target(self) -> None:
        result = linkup_search_provider.resolve_linkup_web_search_options(options_query(), object())

        self.assertEqual(
            result,
            {
                "schema_id": "agent.tool.provider_options.v1",
                "schema_version": 1,
                "provider_id": linkup_search_provider.LINKUP_WEB_SEARCH_PROVIDER_ID,
                "provider_plugin_id": linkup_search_provider.LINKUP_PLUGIN_ID,
                "capability_name": "web.search",
                "options": [
                    {
                        "model_id": "linkup-search-fast-v1",
                        "availability": "available",
                    }
                ],
            },
        )
        exact = linkup_search_provider.resolve_linkup_web_search_options(
            options_query(requested_model_id=linkup_search_provider.LINKUP_SERVICE_TARGET_ID),
            object(),
        )
        self.assertEqual(result, exact)

    def test_independent_model_id_is_not_substituted_or_advertised(self) -> None:
        for model_id in ("qwen3:8b", "tavily-search-basic-v1", "linkup-search-standard-v1"):
            with self.subTest(model_id=model_id):
                result = linkup_search_provider.resolve_linkup_web_search_options(
                    options_query(requested_model_id=model_id), object()
                )
                self.assertEqual(result["options"], [])

    def test_malformed_options_queries_fail_closed(self) -> None:
        cases = (
            {**options_query(), "schema_id": "wrong.v1"},
            {**options_query(), "schema_version": True},
            {**options_query(), "requested_model_id": " linkup-search-fast-v1"},
            {**options_query(), "requested_model_id": ""},
            {**options_query(), "requested_model_id": "x" * 256},
            {**options_query(), "max_options": 0},
            {**options_query(), "max_options": 257},
            {**options_query(), "extra": True},
            ["not", "a", "mapping"],
        )
        for query in cases:
            with self.subTest(query=query), self.assertRaises(ValueError):
                linkup_search_provider.resolve_linkup_web_search_options(query, object())


if __name__ == "__main__":
    unittest.main()
