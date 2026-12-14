from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.kernel.domain.substrate.json_values import to_json_compatible
from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WebSearchRequest,
    WebSearchResponse,
    validate_web_search_response_for_request,
)

import linkup_search_provider
from tests.support import (
    NON_SECRET_TEST_KEY,
    ProviderOperationContext,
    image_result,
    linkup_response,
    search_result,
    transport_answer,
    web_search_request,
)

FOUR_BYTE_CHARACTER = chr(0x1F642)


def recording_transport(captured: list, response: dict[str, object] | None = None):
    body = json.dumps(
        response or linkup_response(search_result("https://example.test/result", "Result", "Text"))
    ).encode("utf-8")

    def transport(request, *, timeout, max_response_bytes):
        captured.append((request, timeout, max_response_bytes))
        return transport_answer(body)

    return transport


class LinkupRequestAndTranslationTests(unittest.TestCase):
    def test_posts_only_to_search_with_pinned_options_and_bearer_key(self) -> None:
        captured = []
        context = ProviderOperationContext()
        with patch.object(
            linkup_search_provider,
            "_run_linkup_http_transport_process",
            recording_transport(captured),
        ):
            result = linkup_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query="bounded query", max_sources=2)),
                context,
            )

        WebSearchResponse.from_payload(result)
        self.assertEqual(
            context.default_connection_requests,
            [linkup_search_provider.LINKUP_CONNECTION_TYPE_ID],
        )
        self.assertEqual(context.secret_requests, ["api_key"])
        self.assertEqual(len(captured), 1)
        request, timeout, max_response_bytes = captured[0]
        self.assertEqual(request.full_url, "https://api.linkup.so/v1/search")
        self.assertEqual(request.full_url, linkup_search_provider.LINKUP_SEARCH_URL)
        self.assertEqual(request.method, "POST")
        self.assertEqual(timeout, 30)
        self.assertEqual(max_response_bytes, 1024 * 1024)
        self.assertEqual(
            request.data,
            b'{"q":"bounded query","depth":"fast","outputType":"searchResults",'
            b'"maxResults":2,"includeImages":false}',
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
        self.assertNotIn(NON_SECRET_TEST_KEY.encode("ascii"), request.data)
        self.assertNotIn(NON_SECRET_TEST_KEY, repr(request))
        self.assertNotIn(NON_SECRET_TEST_KEY, json.dumps(to_json_compatible(result)))

    def test_max_results_is_exactly_each_requested_source_limit(self) -> None:
        for max_sources in range(1, 9):
            captured = []
            with (
                self.subTest(max_sources=max_sources),
                patch.object(
                    linkup_search_provider,
                    "_run_linkup_http_transport_process",
                    recording_transport(captured),
                ),
            ):
                linkup_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request(max_sources=max_sources)),
                    ProviderOperationContext(),
                )
            body = json.loads(captured[0][0].data.decode("utf-8"))
            self.assertEqual(body["maxResults"], max_sources)
            self.assertEqual(body["depth"], "fast")
            self.assertEqual(body["outputType"], "searchResults")
            self.assertIs(body["includeImages"], False)

    def test_query_is_sent_unchanged_as_utf8_json(self) -> None:
        cases = (
            "caf" + chr(0xE9) + ' "quoted"\nnext line',
            FOUR_BYTE_CHARACTER * 64,
            "  padded query  ",
            "First find the site, then scrape https://example.test/",
        )
        for query in cases:
            captured = []
            with (
                self.subTest(query=query[:20]),
                patch.object(
                    linkup_search_provider,
                    "_run_linkup_http_transport_process",
                    recording_transport(captured),
                ),
            ):
                linkup_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request(query=query)),
                    ProviderOperationContext(),
                )
            body = captured[0][0].data
            self.assertEqual(json.loads(body.decode("utf-8"))["q"], query)
            self.assertIn(json.dumps(query, ensure_ascii=False).encode("utf-8"), body)

    def test_translates_ordered_unique_normalized_text_sources_and_exact_trace(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=2))
        response = linkup_response(
            image_result("https://example.test/picture.png", "Picture never used"),
            search_result(
                "https://EXAMPLE.test:443/path",
                "  First source  ",
                " First relevant snippet\nwith a line break ",
                favicon="https://example.test/favicon.ico",
                published_at="2026-06-10",
            ),
            search_result("https://example.test/path", "Duplicate", "duplicate snippet"),
            search_result("https://example.test/empty", "Empty", ""),
            search_result("ftp://invalid.test/file", "Invalid", "ignored snippet"),
            search_result("http://Second.test:80", "Second source", "Second relevant snippet"),
            search_result("https://example.test/third", "Third source", "not selected"),
        )

        translated = linkup_search_provider._translate_linkup_response(response, request=request)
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
            "First source\nFirst relevant snippet\nwith a line break"
            "\n\nSecond source\nSecond relevant snippet",
        )
        serialized = json.dumps(to_json_compatible(translated))
        for absent in ("2026-06-10", "favicon", "picture", "Picture never used"):
            self.assertNotIn(absent, serialized)
        self.assertEqual(
            dict(translated["provider_trace"]),
            {
                "provider_id": linkup_search_provider.LINKUP_WEB_SEARCH_PROVIDER_ID,
                "provider_plugin_id": linkup_search_provider.LINKUP_PLUGIN_ID,
                "request_schema": "web.search.request.v1",
                "response_schema": "web.search.response.v1",
            },
        )
        self.assertEqual(set(translated), {"schema_version", "answer", "sources", "provider_trace"})

    def test_only_image_results_are_excluded_by_type(self) -> None:
        # The OpenAPI types text results "text"; a Linkup guide shows "html".
        request = WebSearchRequest.from_payload(web_search_request(max_sources=8))
        untyped = search_result("https://example.test/untyped", "Untyped", "Untyped snippet")
        del untyped["type"]
        response = linkup_response(
            search_result("https://example.test/html", "Html", "Html snippet", result_type="html"),
            untyped,
            search_result("https://example.test/image", "Image", "Image text", result_type="image"),
            search_result("https://example.test/text", "Text", "Text snippet"),
        )

        translated = linkup_search_provider._translate_linkup_response(response, request=request)

        self.assertEqual(
            [source["title"] for source in translated["sources"]], ["Html", "Untyped", "Text"]
        )
        self.assertNotIn("Image text", translated["answer"])

    def test_translation_bounds_title_answer_and_requested_sources(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        response = linkup_response(
            search_result("https://example.test/one", "T" * 600, FOUR_BYTE_CHARACTER * 70_000),
            search_result("https://example.test/two", "Two", "not selected"),
        )

        translated = linkup_search_provider._translate_linkup_response(response, request=request)

        self.assertEqual(len(translated["sources"]), 1)
        self.assertEqual(len(translated["sources"][0]["title"]), 512)
        self.assertLessEqual(len(translated["answer"]), 65_536)
        self.assertLessEqual(len(translated["answer"].encode("utf-8")), 262_144)
        self.assertNotIn("not selected", translated["answer"])

    def test_a_long_first_snippet_keeps_every_source_but_cuts_later_text(self) -> None:
        # Linkup documents no fixed snippet size; the answer bound, not the
        # source list, absorbs an oversized snippet.
        request = WebSearchRequest.from_payload(web_search_request(max_sources=3))
        response = linkup_response(
            search_result("https://example.test/long", "Long", "x" * 70_000),
            search_result("https://example.test/later", "Later", "later snippet"),
            search_result("https://example.test/last", "Last", "last snippet"),
        )

        translated = linkup_search_provider._translate_linkup_response(response, request=request)

        self.assertEqual(
            [source["title"] for source in translated["sources"]], ["Long", "Later", "Last"]
        )
        self.assertEqual(len(translated["answer"]), 65_536)
        self.assertNotIn("later snippet", translated["answer"])

    def test_title_cut_at_the_bound_is_stripped_again(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        # The 512th character is a space, so the cut alone would leave it trailing.
        name = "T" * 511 + " " + "tail"
        response = linkup_response(search_result("https://example.test/one", name, "Snippet"))

        translated = linkup_search_provider._translate_linkup_response(response, request=request)

        self.assertEqual(translated["sources"][0]["title"], "T" * 511)
        self.assertEqual(translated["answer"], "T" * 511 + "\nSnippet")

    def test_a_lone_surrogate_skips_only_its_own_result(self) -> None:
        response = linkup_response(
            search_result("https://example.test/first", "First", "First snippet"),
            search_result("https://example.test/name", "Broken \ud800 name", "Skipped"),
            search_result("https://example.test/content", "Broken content", "Half \udfff"),
            search_result("https://example.test/last", "Last", "Last snippet"),
        )
        # JSON escapes decode to lone surrogates, as they would from Linkup.
        body = json.dumps(response).encode("ascii")
        self.assertIn(b"\\ud800", body)
        with patch.object(
            linkup_search_provider,
            "_run_linkup_http_transport_process",
            return_value=transport_answer(body),
        ):
            result = linkup_search_provider.handle_web_search(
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
        self.assertEqual(result["answer"], "First\nFirst snippet\n\nLast\nLast snippet")

    def test_fewer_usable_results_than_requested_returns_what_was_found(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=8))
        response = linkup_response(
            search_result("https://example.test/only", "Only source", "Only snippet"),
            search_result("https://example.test/blank", "Blank", " "),
            image_result("https://example.test/image.png", "Image"),
        )

        translated = linkup_search_provider._translate_linkup_response(response, request=request)

        self.assertEqual(
            list(translated["sources"]),
            [{"url": "https://example.test/only", "title": "Only source"}],
        )
        self.assertEqual(translated["answer"], "Only source\nOnly snippet")


if __name__ == "__main__":
    unittest.main()
