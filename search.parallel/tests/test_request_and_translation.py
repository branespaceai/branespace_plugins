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

import parallel_search_provider
from tests.support import (
    NON_SECRET_TEST_KEY,
    SYNTHETIC_SEARCH_ID,
    SYNTHETIC_SESSION_ID,
    ProviderOperationContext,
    parallel_response,
    search_result,
    transport_answer,
    web_search_request,
)

FOUR_BYTE_CHARACTER = chr(0x1F642)


def recording_transport(captured: list, response: dict[str, object] | None = None):
    body = json.dumps(
        response
        or parallel_response(search_result("https://example.test/result", "Result", ["Passage"]))
    ).encode("utf-8")

    def transport(request, *, timeout, max_response_bytes):
        captured.append((request, timeout, max_response_bytes))
        return transport_answer(body)

    return transport


class ParallelRequestAndTranslationTests(unittest.TestCase):
    def test_posts_only_to_search_with_pinned_options_and_api_key_header(self) -> None:
        captured = []
        context = ProviderOperationContext()
        with patch.object(
            parallel_search_provider,
            "_run_parallel_http_transport_process",
            recording_transport(captured),
        ):
            result = parallel_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query="bounded query", max_sources=2)),
                context,
            )

        WebSearchResponse.from_payload(result)
        self.assertEqual(
            context.default_connection_requests,
            [parallel_search_provider.PARALLEL_CONNECTION_TYPE_ID],
        )
        self.assertEqual(context.secret_requests, ["api_key"])
        self.assertEqual(len(captured), 1)
        request, timeout, max_response_bytes = captured[0]
        self.assertEqual(request.full_url, "https://api.parallel.ai/v1/search")
        self.assertEqual(request.full_url, parallel_search_provider.PARALLEL_SEARCH_URL)
        self.assertEqual(request.method, "POST")
        self.assertEqual(timeout, 30)
        self.assertEqual(max_response_bytes, 1024 * 1024)
        self.assertEqual(
            request.data,
            b'{"search_queries":["bounded query"],"mode":"fast","max_chars_total":8000,'
            b'"advanced_settings":{"max_results":2}}',
        )
        headers = {name.casefold(): value for name, value in request.header_items()}
        self.assertEqual(
            headers,
            {
                "accept": "application/json",
                "content-type": "application/json",
                "x-api-key": NON_SECRET_TEST_KEY,
            },
        )
        self.assertNotIn(NON_SECRET_TEST_KEY.encode("ascii"), request.data)
        self.assertNotIn(NON_SECRET_TEST_KEY, repr(request))
        self.assertNotIn(NON_SECRET_TEST_KEY, json.dumps(to_json_compatible(result)))

    def test_result_count_and_excerpt_budget_follow_each_source_limit(self) -> None:
        for max_sources in range(1, 9):
            captured = []
            with (
                self.subTest(max_sources=max_sources),
                patch.object(
                    parallel_search_provider,
                    "_run_parallel_http_transport_process",
                    recording_transport(captured),
                ),
            ):
                parallel_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request(max_sources=max_sources)),
                    ProviderOperationContext(),
                )
            body = json.loads(captured[0][0].data.decode("utf-8"))
            self.assertEqual(body["advanced_settings"], {"max_results": max_sources})
            self.assertEqual(body["max_chars_total"], 4000 * max_sources)
            self.assertEqual(body["mode"], "fast")
            self.assertEqual(
                set(body), {"search_queries", "mode", "max_chars_total", "advanced_settings"}
            )

    def test_query_is_sent_unchanged_as_the_only_keyword_query(self) -> None:
        cases = (
            "caf" + chr(0xE9) + ' "quoted"\nnext line',
            FOUR_BYTE_CHARACTER * 64,
            "  padded query  ",
            "site:example.test exact phrase",
        )
        for query in cases:
            captured = []
            with (
                self.subTest(query=query[:20]),
                patch.object(
                    parallel_search_provider,
                    "_run_parallel_http_transport_process",
                    recording_transport(captured),
                ),
            ):
                parallel_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request(query=query)),
                    ProviderOperationContext(),
                )
            body = captured[0][0].data
            decoded = json.loads(body.decode("utf-8"))
            self.assertEqual(decoded["search_queries"], [query])
            self.assertNotIn("objective", decoded)
            self.assertIn(json.dumps(query, ensure_ascii=False).encode("utf-8"), body)

    def test_translates_ordered_unique_normalized_sources_and_exact_trace(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=2))
        response = parallel_response(
            search_result("https://example.test/untitled", None, ["Untitled excerpt"]),
            search_result(
                "https://EXAMPLE.test:443/path",
                "  First source  ",
                [" First relevant excerpt ", "", "Second excerpt\nwith a line break"],
                publish_date="2026-06-10",
            ),
            search_result("https://example.test/path", "Duplicate", ["duplicate excerpt"]),
            search_result("https://example.test/empty", "Empty", []),
            search_result("ftp://invalid.test/file", "Invalid", ["ignored excerpt"]),
            search_result("http://Second.test:80", "Second source", ["Second relevant excerpt"]),
            search_result("https://example.test/third", "Third source", ["not selected"]),
        )
        response["warnings"] = [{"type": "input_validation_warning", "message": "Warning text"}]

        translated = parallel_search_provider._translate_parallel_response(
            response, request=request
        )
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
            "First source\nFirst relevant excerpt\n...\nSecond excerpt\nwith a line break"
            "\n\nSecond source\nSecond relevant excerpt",
        )
        serialized = json.dumps(to_json_compatible(translated))
        for absent in (
            "2026-06-10",
            "Untitled excerpt",
            "Warning text",
            "sku_search",
            SYNTHETIC_SEARCH_ID,
            SYNTHETIC_SESSION_ID,
        ):
            self.assertNotIn(absent, serialized)
        self.assertEqual(
            dict(translated["provider_trace"]),
            {
                "provider_id": parallel_search_provider.PARALLEL_WEB_SEARCH_PROVIDER_ID,
                "provider_plugin_id": parallel_search_provider.PARALLEL_PLUGIN_ID,
                "request_schema": "web.search.request.v1",
                "response_schema": "web.search.response.v1",
            },
        )
        self.assertEqual(set(translated), {"schema_version", "answer", "sources", "provider_trace"})

    def test_translation_bounds_title_answer_and_requested_sources(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        response = parallel_response(
            search_result("https://example.test/one", "T" * 600, [FOUR_BYTE_CHARACTER * 70_000]),
            search_result("https://example.test/two", "Two", ["not selected"]),
        )

        translated = parallel_search_provider._translate_parallel_response(
            response, request=request
        )

        self.assertEqual(len(translated["sources"]), 1)
        self.assertEqual(len(translated["sources"][0]["title"]), 512)
        self.assertLessEqual(len(translated["answer"]), 65_536)
        self.assertLessEqual(len(translated["answer"].encode("utf-8")), 262_144)
        self.assertNotIn("not selected", translated["answer"])

    def test_eight_full_budget_sources_fit_the_answer_without_cutting(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=8))
        budget = parallel_search_provider.PARALLEL_SEARCH_EXCERPT_CHARACTERS_PER_SOURCE
        response = parallel_response(
            *(
                search_result(
                    f"https://example.test/{index}",
                    "T" * 512,
                    [FOUR_BYTE_CHARACTER * (budget // 2), "y" * (budget // 2)],
                )
                for index in range(8)
            )
        )

        translated = parallel_search_provider._translate_parallel_response(
            response, request=request
        )

        self.assertEqual(len(translated["sources"]), 8)
        self.assertTrue(translated["answer"].endswith("y" * (budget // 2)))

    def test_title_cut_at_the_bound_is_stripped_again(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        # The 512th character is a space, so the cut alone would leave it trailing.
        title = "T" * 511 + " " + "tail"
        response = parallel_response(search_result("https://example.test/one", title, ["Text"]))

        translated = parallel_search_provider._translate_parallel_response(
            response, request=request
        )

        self.assertEqual(translated["sources"][0]["title"], "T" * 511)
        self.assertEqual(translated["answer"], "T" * 511 + "\nText")

    def test_a_lone_surrogate_skips_only_its_own_result(self) -> None:
        response = parallel_response(
            search_result("https://example.test/first", "First", ["First excerpt"]),
            search_result("https://example.test/title", "Broken \ud800 title", ["Skipped"]),
            search_result("https://example.test/excerpt", "Broken excerpt", ["Half \udfff"]),
            search_result("https://example.test/last", "Last", ["Last excerpt"]),
        )
        # JSON escapes decode to lone surrogates, as they would from Parallel.
        body = json.dumps(response).encode("ascii")
        self.assertIn(b"\\ud800", body)
        with patch.object(
            parallel_search_provider,
            "_run_parallel_http_transport_process",
            return_value=transport_answer(body),
        ):
            result = parallel_search_provider.handle_web_search(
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
        self.assertEqual(result["answer"], "First\nFirst excerpt\n\nLast\nLast excerpt")

    def test_fewer_usable_results_than_requested_returns_what_was_found(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=8))
        response = parallel_response(
            search_result("https://example.test/only", "Only source", ["Only excerpt"]),
            search_result("https://example.test/blank", "Blank", [" "]),
            search_result("https://example.test/null", None, ["Null title"]),
        )

        translated = parallel_search_provider._translate_parallel_response(
            response, request=request
        )

        self.assertEqual(
            list(translated["sources"]),
            [{"url": "https://example.test/only", "title": "Only source"}],
        )
        self.assertEqual(translated["answer"], "Only source\nOnly excerpt")


if __name__ == "__main__":
    unittest.main()
