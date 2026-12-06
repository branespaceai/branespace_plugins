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

import tavily_search_provider
from tests.support import (
    NON_SECRET_TEST_KEY,
    ProviderOperationContext,
    search_result,
    tavily_response,
    transport_answer,
    web_search_request,
)

PINNED_OPTIONS = {
    "search_depth": "basic",
    "chunks_per_source": 3,
    "topic": "general",
    "auto_parameters": False,
    "include_answer": False,
    "include_raw_content": False,
    "include_images": False,
    "include_favicon": False,
}


class TavilyRequestAndTranslationTests(unittest.TestCase):
    def capture_one_search(self, payload: dict[str, object]):
        captured = []

        def transport(request, *, timeout, max_response_bytes):
            captured.append((request, timeout, max_response_bytes))
            return transport_answer(
                json.dumps(
                    tavily_response(
                        search_result("https://example.test/result", "Result", "Grounding text")
                    )
                ).encode("utf-8")
            )

        context = ProviderOperationContext()
        with patch.object(
            tavily_search_provider,
            "_run_tavily_http_transport_process",
            transport,
        ):
            result = tavily_search_provider.handle_web_search(
                SimpleNamespace(payload=payload), context
            )
        return result, context, captured

    def test_posts_only_to_tavily_search_with_pinned_options_and_bearer_key(self) -> None:
        result, context, captured = self.capture_one_search(
            web_search_request(query="bounded query", max_sources=2)
        )

        WebSearchResponse.from_payload(result)
        self.assertEqual(
            context.default_connection_requests,
            [tavily_search_provider.TAVILY_CONNECTION_TYPE_ID],
        )
        self.assertEqual(context.secret_requests, ["api_key"])
        self.assertEqual(len(captured), 1)
        request, timeout, max_response_bytes = captured[0]
        self.assertEqual(request.full_url, "https://api.tavily.com/search")
        self.assertEqual(request.full_url, tavily_search_provider.TAVILY_SEARCH_URL)
        self.assertEqual(request.method, "POST")
        self.assertEqual(timeout, 30)
        self.assertEqual(max_response_bytes, 1024 * 1024)
        self.assertEqual(
            json.loads(request.data.decode("utf-8")),
            {"query": "bounded query", "max_results": 2, **PINNED_OPTIONS},
        )
        headers = {name.casefold(): value for name, value in request.header_items()}
        self.assertEqual(
            headers,
            {
                "accept": "application/json",
                "authorization": f"Bearer {NON_SECRET_TEST_KEY}",
                "content-type": "application/json",
            },
        )
        self.assertNotIn(NON_SECRET_TEST_KEY, repr(request))
        self.assertNotIn(NON_SECRET_TEST_KEY.encode("ascii"), request.data)

    def test_requested_source_limit_becomes_tavily_max_results(self) -> None:
        for max_sources in range(1, 9):
            with self.subTest(max_sources=max_sources):
                _, _, captured = self.capture_one_search(
                    web_search_request(max_sources=max_sources)
                )
                body = json.loads(captured[0][0].data.decode("utf-8"))
                self.assertEqual(body["max_results"], max_sources)

    def test_query_is_sent_unchanged_as_utf8_json(self) -> None:
        query = "caf" + chr(0xE9) + ' "quoted"\nnext line'
        _, _, captured = self.capture_one_search(web_search_request(query=query))

        data = captured[0][0].data
        self.assertIn(("caf" + chr(0xE9)).encode("utf-8"), data)
        self.assertEqual(json.loads(data.decode("utf-8"))["query"], query)

    def test_translates_ordered_unique_normalized_sources_and_exact_trace(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=2))
        response = tavily_response(
            search_result(
                "https://EXAMPLE.test:443/path",
                "  First source  ",
                " First relevant passage [...] second chunk ",
            ),
            search_result("https://example.test/path", "Duplicate", "duplicate passage"),
            search_result("http://Second.test:80", "Second source", "Second relevant passage"),
            search_result("ftp://invalid.test/file", "Invalid", "ignored"),
            search_result("https://example.test/third", "Third", "over the source limit"),
        )

        translated = tavily_search_provider._translate_tavily_response(response, request=request)
        validated = WebSearchResponse.from_payload(translated)
        validate_web_search_response_for_request(request, validated)

        self.assertEqual(
            list(translated["sources"]),
            [
                {"url": "https://example.test/path", "title": "First source"},
                {"url": "http://second.test/", "title": "Second source"},
            ],
        )
        self.assertEqual(
            translated["answer"],
            "First source\nFirst relevant passage [...] second chunk"
            "\n\nSecond source\nSecond relevant passage",
        )
        self.assertEqual(
            dict(translated["provider_trace"]),
            {
                "provider_id": tavily_search_provider.TAVILY_WEB_SEARCH_PROVIDER_ID,
                "provider_plugin_id": tavily_search_provider.TAVILY_PLUGIN_ID,
                "request_schema": "web.search.request.v1",
                "response_schema": "web.search.response.v1",
            },
        )

    def test_generated_answer_raw_content_and_metadata_never_reach_the_contract(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        result = search_result("https://example.test/one", "One", "Passage from the page")
        result.update(
            raw_content="RAW-PAGE-BODY-MARKER",
            favicon="https://example.test/favicon-marker.ico",
            images=[{"url": "https://example.test/result-image-marker.png"}],
            published_date="PUBLISHED-DATE-MARKER",
            id="RESULT-ID-MARKER",
            score=0.99,
        )
        response = tavily_response(result)
        response.update(
            answer="TAVILY-GENERATED-ANSWER-MARKER",
            images=[{"url": "https://example.test/image-marker.png", "description": "IMG"}],
            auto_parameters={"search_depth": "advanced"},
            usage={"credits": 1},
            request_id="REQUEST-ID-MARKER",
        )

        translated = tavily_search_provider._translate_tavily_response(response, request=request)

        self.assertEqual(set(translated), {"schema_version", "answer", "sources", "provider_trace"})
        self.assertEqual(translated["answer"], "One\nPassage from the page")
        serialized = json.dumps(dict(translated), default=list)
        for marker in (
            "GENERATED-ANSWER",
            "RAW-PAGE-BODY",
            "favicon-marker",
            "image-marker",
            "PUBLISHED-DATE",
            "RESULT-ID",
            "REQUEST-ID",
            "0.99",
            "credits",
        ):
            self.assertNotIn(marker, serialized)

    def test_results_keep_tavily_rank_order_and_skip_unusable_entries(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=3))
        response = tavily_response(
            search_result("https://example.test/low-score", "Ranked first", "a", score=0.1),
            search_result("https://example.test/no-passage", "Skipped", " ", score=0.9),
            search_result("https://example.test/high-score", "Ranked second", "b", score=0.8),
        )

        translated = tavily_search_provider._translate_tavily_response(response, request=request)

        self.assertEqual(
            [source["title"] for source in translated["sources"]],
            ["Ranked first", "Ranked second"],
        )

    def test_translation_bounds_title_answer_and_requested_sources(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        response = tavily_response(
            search_result("https://example.test/one", "T" * 600, chr(0x1F642) * 70_000),
            search_result("https://example.test/two", "Two", "not selected"),
        )

        translated = tavily_search_provider._translate_tavily_response(response, request=request)

        self.assertEqual(len(translated["sources"]), 1)
        self.assertEqual(len(translated["sources"][0]["title"]), 512)
        self.assertLessEqual(len(translated["answer"]), 65_536)
        self.assertLessEqual(len(translated["answer"].encode("utf-8")), 262_144)
        self.assertNotIn("not selected", translated["answer"])

    def test_surrogate_text_is_skipped_rather_than_sent_to_the_contract(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=2))
        response = json.loads(
            '{"results": ['
            '{"url": "https://example.test/bad", "title": "Bad", "content": "\\ud800"},'
            '{"url": "https://example.test/good", "title": "Good", "content": "Text"}'
            "]}"
        )

        translated = tavily_search_provider._translate_tavily_response(response, request=request)

        self.assertEqual(
            list(translated["sources"]), [{"url": "https://example.test/good", "title": "Good"}]
        )

    def test_title_cut_at_the_bound_is_stripped_again(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        # The 512th character is a space, so the cut alone would leave it trailing.
        name = "T" * 511 + " " + "tail"
        response = tavily_response(search_result("https://example.test/one", name, "Passage"))

        translated = tavily_search_provider._translate_tavily_response(response, request=request)

        self.assertEqual(translated["sources"][0]["title"], "T" * 511)
        self.assertEqual(translated["answer"], "T" * 511 + "\nPassage")

    def test_a_lone_surrogate_skips_only_its_own_result(self) -> None:
        response = tavily_response(
            search_result("https://example.test/first", "First", "First passage"),
            search_result("https://example.test/title", "Broken \ud800 title", "Skipped"),
            search_result("https://example.test/passage", "Broken passage", "Half \udfff"),
            search_result("https://example.test/last", "Last", "Last passage"),
        )
        # JSON escapes decode to lone surrogates, as they would from the service.
        body = json.dumps(response).encode("ascii")
        self.assertIn(b"\\ud800", body)
        with patch.object(
            tavily_search_provider,
            "_run_tavily_http_transport_process",
            return_value=transport_answer(body),
        ):
            result = tavily_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(max_sources=4)),
                ProviderOperationContext(),
            )

        self.assertEqual(
            list(result["sources"]),
            [
                {"url": "https://example.test/first", "title": "First"},
                {"url": "https://example.test/last", "title": "Last"},
            ],
        )
        self.assertEqual(result["answer"], "First\nFirst passage\n\nLast\nLast passage")


if __name__ == "__main__":
    unittest.main()
