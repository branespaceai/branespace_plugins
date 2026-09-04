from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WebSearchRequest,
    WebSearchResponse,
    validate_web_search_response_for_request,
)

import brave_search_provider
from tests.support import (
    NON_SECRET_TEST_KEY,
    ProviderOperationContext,
    brave_response,
    grounding_item,
    web_search_request,
)


class BraveRequestAndTranslationTests(unittest.TestCase):
    def test_posts_only_to_llm_context_with_bounded_query_count_and_secret_header(self) -> None:
        captured = []

        def transport(request, *, timeout, max_response_bytes):
            captured.append((request, timeout, max_response_bytes))
            return json.dumps(
                brave_response(
                    grounding_item("https://example.test/result", "Result", "Grounding text")
                )
            ).encode("utf-8")

        context = ProviderOperationContext()
        with patch.object(
            brave_search_provider,
            "_run_brave_http_transport_process",
            transport,
        ):
            result = brave_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query="bounded query", max_sources=2)),
                context,
            )

        WebSearchResponse.from_payload(result)
        self.assertEqual(
            context.default_connection_requests,
            [brave_search_provider.BRAVE_CONNECTION_TYPE_ID],
        )
        self.assertEqual(context.secret_requests, ["api_key"])
        self.assertEqual(len(captured), 1)
        request, timeout, max_response_bytes = captured[0]
        self.assertEqual(request.full_url, brave_search_provider.BRAVE_LLM_CONTEXT_URL)
        self.assertEqual(request.method, "POST")
        self.assertEqual(timeout, 30)
        self.assertEqual(max_response_bytes, 1024 * 1024)
        self.assertEqual(
            json.loads(request.data.decode("utf-8")),
            {
                "q": "bounded query",
                "count": 20,
                "maximum_number_of_urls": 2,
                "maximum_number_of_tokens": 8192,
            },
        )
        headers = {name.casefold(): value for name, value in request.header_items()}
        self.assertEqual(headers["api-version"], "2026-07-31")
        self.assertEqual(headers["x-subscription-token"], NON_SECRET_TEST_KEY)
        self.assertNotIn(NON_SECRET_TEST_KEY, repr(request))

    def test_translates_ordered_unique_normalized_sources_and_exact_trace(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=2))
        response = brave_response(
            grounding_item(
                "https://EXAMPLE.test:443/path",
                "  First source  ",
                " First relevant passage ",
            ),
            grounding_item(
                "https://example.test/path",
                "Duplicate",
                "duplicate passage",
            ),
            grounding_item(
                "http://Second.test:80",
                "Second source",
                "Second relevant passage",
            ),
            grounding_item("ftp://invalid.test/file", "Invalid", "ignored"),
        )

        translated = brave_search_provider._translate_brave_response(response, request=request)
        validated = WebSearchResponse.from_payload(translated)
        validate_web_search_response_for_request(request, validated)

        self.assertEqual(
            list(translated["sources"]),
            [
                {"url": "https://example.test/path", "title": "First source"},
                {"url": "http://second.test/", "title": "Second source"},
            ],
        )
        self.assertIn("First relevant passage", translated["answer"])
        self.assertIn("Second relevant passage", translated["answer"])
        self.assertNotIn("duplicate passage", translated["answer"])
        self.assertEqual(
            dict(translated["provider_trace"]),
            {
                "provider_id": brave_search_provider.BRAVE_WEB_SEARCH_PROVIDER_ID,
                "provider_plugin_id": brave_search_provider.BRAVE_PLUGIN_ID,
                "request_schema": "web.search.request.v1",
                "response_schema": "web.search.response.v1",
            },
        )

    def test_translation_bounds_title_answer_and_requested_sources(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        response = brave_response(
            grounding_item(
                "https://example.test/one",
                "T" * 600,
                "🙂" * 70_000,
            ),
            grounding_item("https://example.test/two", "Two", "not selected"),
        )

        translated = brave_search_provider._translate_brave_response(response, request=request)

        self.assertEqual(len(translated["sources"]), 1)
        self.assertEqual(len(translated["sources"][0]["title"]), 512)
        self.assertLessEqual(len(translated["answer"]), 65_536)
        self.assertLessEqual(len(translated["answer"].encode("utf-8")), 262_144)


if __name__ == "__main__":
    unittest.main()
