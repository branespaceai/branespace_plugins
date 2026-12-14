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

import exa_search_provider
from tests.support import (
    NON_SECRET_TEST_KEY,
    SYNTHETIC_REQUEST_ID,
    ProviderOperationContext,
    exa_response,
    search_result,
    transport_answer,
    web_search_request,
)

FOUR_BYTE_CHARACTER = chr(0x1F642)


def recording_transport(captured: list, response: dict[str, object] | None = None):
    body = json.dumps(
        response
        or exa_response(search_result("https://example.test/result", "Result", ["Passage"]))
    ).encode("utf-8")

    def transport(request, *, timeout, max_response_bytes):
        captured.append((request, timeout, max_response_bytes))
        return transport_answer(body)

    return transport


class ExaRequestAndTranslationTests(unittest.TestCase):
    def test_posts_only_to_search_with_pinned_options_and_api_key_header(self) -> None:
        captured = []
        context = ProviderOperationContext()
        with patch.object(
            exa_search_provider,
            "_run_exa_http_transport_process",
            recording_transport(captured),
        ):
            result = exa_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query="bounded query", max_sources=2)),
                context,
            )

        WebSearchResponse.from_payload(result)
        self.assertEqual(
            context.default_connection_requests, [exa_search_provider.EXA_CONNECTION_TYPE_ID]
        )
        self.assertEqual(context.secret_requests, ["api_key"])
        self.assertEqual(len(captured), 1)
        request, timeout, max_response_bytes = captured[0]
        self.assertEqual(request.full_url, "https://api.exa.ai/search")
        self.assertEqual(request.full_url, exa_search_provider.EXA_SEARCH_URL)
        self.assertEqual(request.method, "POST")
        self.assertEqual(timeout, 30)
        self.assertEqual(max_response_bytes, 1024 * 1024)
        self.assertEqual(
            request.data,
            b'{"query":"bounded query","type":"auto","numResults":2,'
            b'"contents":{"text":false,"highlights":{"maxCharacters":4000}}}',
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

    def test_num_results_is_exactly_each_requested_source_limit(self) -> None:
        for max_sources in range(1, 9):
            captured = []
            with (
                self.subTest(max_sources=max_sources),
                patch.object(
                    exa_search_provider,
                    "_run_exa_http_transport_process",
                    recording_transport(captured),
                ),
            ):
                exa_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request(max_sources=max_sources)),
                    ProviderOperationContext(),
                )
            body = json.loads(captured[0][0].data.decode("utf-8"))
            self.assertEqual(body["numResults"], max_sources)
            self.assertEqual(body["type"], "auto")

    def test_query_is_sent_unchanged_as_utf8_json(self) -> None:
        cases = (
            "caf" + chr(0xE9) + ' "quoted"\nnext line',
            FOUR_BYTE_CHARACTER * 64,
            "  padded query  ",
            'site:example.test "exact phrase"',
        )
        for query in cases:
            captured = []
            with (
                self.subTest(query=query[:20]),
                patch.object(
                    exa_search_provider,
                    "_run_exa_http_transport_process",
                    recording_transport(captured),
                ),
            ):
                exa_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request(query=query)),
                    ProviderOperationContext(),
                )
            body = captured[0][0].data
            self.assertEqual(json.loads(body.decode("utf-8"))["query"], query)
            self.assertIn(json.dumps(query, ensure_ascii=False).encode("utf-8"), body)

    def test_translates_ordered_unique_normalized_sources_and_exact_trace(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=2))
        response = exa_response(
            search_result(
                "https://EXAMPLE.test:443/path",
                "  First source  ",
                [" First relevant passage ", "", "Second passage\nwith a line break"],
                published_date="2026-06-10T00:00:00.000Z",
                text="Full page text that is never used",
                summary="Generated summary that is never used",
            ),
            search_result("https://example.test/path", "Duplicate", ["duplicate passage"]),
            search_result("https://example.test/empty", "Empty", []),
            search_result("ftp://invalid.test/file", "Invalid", ["ignored passage"]),
            search_result("http://Second.test:80", "Second source", ["Second relevant passage"]),
            search_result("https://example.test/third", "Third source", ["not selected"]),
        )
        response["notices"] = [
            {"code": "RESTRICTIONS_RELAXED", "path": "/query", "message": "Notice text"}
        ]
        response["warnings"] = [{"code": "SYNTHETIC_WARNING", "message": "Warning text"}]

        translated = exa_search_provider._translate_exa_response(response, request=request)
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
            "First source\nFirst relevant passage\n...\nSecond passage\nwith a line break"
            "\n\nSecond source\nSecond relevant passage",
        )
        serialized = json.dumps(to_json_compatible(translated))
        for absent in (
            "2026-06-10",
            "Full page text",
            "Generated summary",
            "Notice text",
            "Warning text",
            "0.007",
            SYNTHETIC_REQUEST_ID,
        ):
            self.assertNotIn(absent, serialized)
        self.assertEqual(
            dict(translated["provider_trace"]),
            {
                "provider_id": exa_search_provider.EXA_WEB_SEARCH_PROVIDER_ID,
                "provider_plugin_id": exa_search_provider.EXA_PLUGIN_ID,
                "request_schema": "web.search.request.v1",
                "response_schema": "web.search.response.v1",
            },
        )
        self.assertEqual(set(translated), {"schema_version", "answer", "sources", "provider_trace"})

    def test_translation_bounds_title_answer_and_requested_sources(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        response = exa_response(
            search_result(
                "https://example.test/one",
                "T" * 600,
                [FOUR_BYTE_CHARACTER * 70_000],
            ),
            search_result("https://example.test/two", "Two", ["not selected"]),
        )

        translated = exa_search_provider._translate_exa_response(response, request=request)

        self.assertEqual(len(translated["sources"]), 1)
        self.assertEqual(len(translated["sources"][0]["title"]), 512)
        self.assertLessEqual(len(translated["answer"]), 65_536)
        self.assertLessEqual(len(translated["answer"].encode("utf-8")), 262_144)
        self.assertNotIn("not selected", translated["answer"])

    def test_title_cut_at_the_bound_is_stripped_again(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=1))
        # The 512th character is a space, so the cut alone would leave it trailing.
        title = "T" * 511 + " " + "tail"
        response = exa_response(search_result("https://example.test/one", title, ["Passage"]))

        translated = exa_search_provider._translate_exa_response(response, request=request)

        self.assertEqual(translated["sources"][0]["title"], "T" * 511)
        self.assertEqual(translated["answer"], "T" * 511 + "\nPassage")

    def test_a_lone_surrogate_skips_only_its_own_result(self) -> None:
        response = exa_response(
            search_result("https://example.test/first", "First", ["First passage"]),
            search_result("https://example.test/title", "Broken \ud800 title", ["Skipped"]),
            search_result("https://example.test/passage", "Broken passage", ["Half \udfff"]),
            search_result("https://example.test/last", "Last", ["Last passage"]),
        )
        # JSON escapes decode to lone surrogates, as they would from Exa.
        body = json.dumps(response).encode("ascii")
        self.assertIn(b"\\ud800", body)
        with patch.object(
            exa_search_provider,
            "_run_exa_http_transport_process",
            return_value=transport_answer(body),
        ):
            result = exa_search_provider.handle_web_search(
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

    def test_eight_full_budget_sources_fit_the_answer_without_cutting(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=8))
        budget = exa_search_provider.EXA_SEARCH_HIGHLIGHT_CHARACTERS
        response = exa_response(
            *(
                search_result(
                    f"https://example.test/{index}",
                    "T" * 512,
                    [FOUR_BYTE_CHARACTER * (budget // 2), "y" * (budget // 2)],
                )
                for index in range(8)
            )
        )

        translated = exa_search_provider._translate_exa_response(response, request=request)

        self.assertEqual(len(translated["sources"]), 8)
        self.assertTrue(translated["answer"].endswith("y" * (budget // 2)))

    def test_fewer_usable_results_than_requested_returns_what_was_found(self) -> None:
        request = WebSearchRequest.from_payload(web_search_request(max_sources=8))
        response = exa_response(
            search_result("https://example.test/only", "Only source", ["Only passage"]),
            search_result("https://example.test/blank", "Blank", [" "]),
        )

        translated = exa_search_provider._translate_exa_response(response, request=request)

        self.assertEqual(
            list(translated["sources"]),
            [{"url": "https://example.test/only", "title": "Only source"}],
        )
        self.assertEqual(translated["answer"], "Only source\nOnly passage")


if __name__ == "__main__":
    unittest.main()
