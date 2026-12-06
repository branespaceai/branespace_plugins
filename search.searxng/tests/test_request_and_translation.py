from __future__ import annotations

import json
import unittest
import urllib.parse
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WebSearchRequest,
    WebSearchResponse,
    validate_web_search_response_for_request,
)

import searxng_search_provider
from tests.support import (
    ProviderOperationContext,
    searxng_response,
    searxng_result,
    transport_answer,
    web_search_request,
)

SMILE = chr(0x1F642)
E_ACUTE = chr(0xE9)
U_UMLAUT = chr(0xFC)


def capture_transport(response: object):
    captured = []

    def transport(request, *, timeout, max_response_bytes):
        captured.append((request, timeout, max_response_bytes))
        return transport_answer(json.dumps(response).encode("utf-8"))

    return captured, transport


class SearxngRequestAndTranslationTests(unittest.TestCase):
    def test_posts_form_to_configured_search_endpoint_without_any_secret(self) -> None:
        captured, transport = capture_transport(
            searxng_response(
                searxng_result("https://example.test/result", "Result", "Synthetic snippet")
            )
        )
        context = ProviderOperationContext()
        with patch.object(
            searxng_search_provider, "_run_searxng_http_transport_process", transport
        ):
            result = searxng_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query="bounded query", max_sources=2)),
                context,
            )

        WebSearchResponse.from_payload(result)
        self.assertEqual(
            context.default_connection_requests,
            [searxng_search_provider.SEARXNG_CONNECTION_TYPE_ID],
        )
        self.assertEqual(context.secret_requests, [])
        self.assertEqual(len(captured), 1)
        request, timeout, max_response_bytes = captured[0]
        self.assertEqual(request.full_url, "http://127.0.0.1:8888/search")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(timeout, 30)
        self.assertEqual(max_response_bytes, 1024 * 1024)
        self.assertEqual(request.data, b"q=bounded+query&format=json")
        headers = {name.casefold(): value for name, value in request.header_items()}
        self.assertEqual(
            headers,
            {
                "accept": "application/json",
                "content-type": "application/x-www-form-urlencoded",
            },
        )
        self.assertNotIn("bounded", request.full_url)

    def test_query_text_is_form_encoded_and_sent_unchanged(self) -> None:
        query = f"caf{E_ACUTE} site:example.test & more=1 {SMILE}"
        captured, transport = capture_transport(
            searxng_response(searxng_result("https://example.test/", "Title", "Snippet"))
        )
        with patch.object(
            searxng_search_provider, "_run_searxng_http_transport_process", transport
        ):
            searxng_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query=query)),
                ProviderOperationContext(),
            )

        body = captured[0][0].data
        self.assertTrue(body.isascii())
        self.assertEqual(
            urllib.parse.parse_qs(body.decode("ascii"), strict_parsing=True),
            {"q": [query], "format": ["json"]},
        )

    def test_configured_instance_address_selects_the_endpoint(self) -> None:
        cases = (
            ({}, "http://127.0.0.1:8888/search"),
            ({"base_url": "http://localhost:8080/"}, "http://127.0.0.1:8080/search"),
            (
                {"base_url": "https://search.example.org/searxng/"},
                "https://search.example.org/searxng/search",
            ),
        )
        for settings, expected in cases:
            captured, transport = capture_transport(
                searxng_response(searxng_result("https://example.test/", "Title", "Snippet"))
            )
            with (
                self.subTest(settings=settings),
                patch.object(
                    searxng_search_provider, "_run_searxng_http_transport_process", transport
                ),
            ):
                result = searxng_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()),
                    ProviderOperationContext(settings=settings),
                )
            WebSearchResponse.from_payload(result)
            self.assertEqual([item[0].full_url for item in captured], [expected])

    def test_translates_ordered_unique_normalized_sources_and_exact_trace(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=2))
        response = searxng_response(
            "not a result",
            searxng_result(None, "No address", "ignored"),
            searxng_result("https://EXAMPLE.test:443/path", "  First source  ", " First snippet "),
            searxng_result("https://example.test/path", "Duplicate", "duplicate snippet"),
            searxng_result("https://example.test/untitled", "", "untitled snippet"),
            searxng_result("https://example.test/empty", "Title only", ""),
            searxng_result("ftp://invalid.test/file", "Invalid", "ignored"),
            searxng_result("https://user@example.test/", "Credentials", "ignored"),
            searxng_result("http://Second.test:80", "Second source", "Second snippet"),
            searxng_result("https://example.test/third", "Third", "not selected"),
        )

        translated = searxng_search_provider._translate_searxng_response(response, request=request)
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
            translated["answer"], "First source\nFirst snippet\n\nSecond source\nSecond snippet"
        )
        self.assertEqual(
            dict(translated["provider_trace"]),
            {
                "provider_id": searxng_search_provider.SEARXNG_WEB_SEARCH_PROVIDER_ID,
                "provider_plugin_id": searxng_search_provider.SEARXNG_PLUGIN_ID,
                "request_schema": "web.search.request.v1",
                "response_schema": "web.search.response.v1",
            },
        )

    def test_answer_is_built_only_from_result_titles_and_snippets(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request())
        response = searxng_response(
            searxng_result("https://example.test/", "Result title", "Result snippet"),
            answers=[{"answer": "answer-field-marker", "url": "https://answer.test/"}],
            infoboxes=[{"infobox": "infobox-marker", "content": "infobox-content-marker"}],
            suggestions=["suggestion-marker"],
            corrections=["correction-marker"],
            unresponsive_engines=[["engine", "unresponsive-marker"]],
        )

        translated = searxng_search_provider._translate_searxng_response(response, request=request)

        self.assertEqual(translated["answer"], "Result title\nResult snippet")
        self.assertEqual(
            list(translated["sources"]),
            [{"url": "https://example.test/", "title": "Result title"}],
        )
        self.assertNotIn("marker", repr(translated))

    def test_translation_bounds_title_answer_and_requested_sources(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        response = searxng_response(
            searxng_result("https://example.test/one", "T" * 600, SMILE * 70_000),
            searxng_result("https://example.test/two", "Two", "not selected"),
        )

        translated = searxng_search_provider._translate_searxng_response(response, request=request)

        self.assertEqual(len(translated["sources"]), 1)
        self.assertEqual(len(translated["sources"][0]["title"]), 512)
        self.assertLessEqual(len(translated["answer"]), 65_536)
        self.assertLessEqual(len(translated["answer"].encode("utf-8")), 262_144)

    def test_non_ascii_result_addresses_are_encoded_or_skipped(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=8))
        response = searxng_response(
            searxng_result(f"https://example.test/caf{E_ACUTE}?q={E_ACUTE}", "Path", "kept"),
            searxng_result(f"https://b{U_UMLAUT}cher.test/", "Host", "skipped"),
            searxng_result("https://example.test/" + chr(0xD800), "Surrogate", "skipped"),
            searxng_result(f"https://example.test/a b/caf{E_ACUTE}", "Space", "skipped"),
            searxng_result(f"https://exa\tmple.test/caf{E_ACUTE}", "Tab", "skipped"),
            searxng_result(f" https://example.test/caf{E_ACUTE}", "Padded", "skipped"),
            searxng_result(12, "Number", "skipped"),
        )

        translated = searxng_search_provider._translate_searxng_response(response, request=request)

        self.assertEqual(
            list(translated["sources"]),
            [{"url": "https://example.test/caf%C3%A9?q=%C3%A9", "title": "Path"}],
        )

    def test_surrogate_titles_and_snippets_are_skipped(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=8))
        response = searxng_response(
            searxng_result("https://example.test/a", "Bad" + chr(0xDC00), "snippet"),
            searxng_result("https://example.test/b", "Title", "bad" + chr(0xDC00)),
            searxng_result("https://example.test/c", 7, "snippet"),
            searxng_result("https://example.test/d", "Good", "snippet"),
        )

        translated = searxng_search_provider._translate_searxng_response(response, request=request)

        self.assertEqual(
            list(translated["sources"]), [{"url": "https://example.test/d", "title": "Good"}]
        )

    def test_title_cut_at_the_bound_is_stripped_again(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        # The 512th character is a space, so the cut alone would leave it trailing.
        name = "T" * 511 + " " + "tail"
        response = searxng_response(searxng_result("https://example.test/one", name, "Snippet"))

        translated = searxng_search_provider._translate_searxng_response(response, request=request)

        self.assertEqual(translated["sources"][0]["title"], "T" * 511)
        self.assertEqual(translated["answer"], "T" * 511 + "\nSnippet")


if __name__ == "__main__":
    unittest.main()
