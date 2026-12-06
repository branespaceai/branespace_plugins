from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.tools.web_search_v1 import WebSearchRequest
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

import branespace_parallel_http_transport as transport
import parallel_search_provider
from branespace_parallel_http_transport import ParallelHttpTransportError
from tests.support import (
    NON_SECRET_TEST_KEY,
    SYNTHETIC_SEARCH_ID,
    ProviderOperationContext,
    parallel_response,
    search_result,
    transport_answer,
    web_search_request,
)

FOUR_BYTE_CHARACTER = chr(0x1F642)
LONGEST_ACCEPTED_KEY = "k" * parallel_search_provider.PARALLEL_API_KEY_MAX_CHARACTERS
LONGEST_QUERY = parallel_search_provider.PARALLEL_SEARCH_QUERY_MAX_CHARACTERS


def ok_body() -> bytes:
    return json.dumps(
        parallel_response(search_result("https://example.test/a", "A", ["Passage"]))
    ).encode("utf-8")


class ParallelFailuresAndSecretCustodyTests(unittest.TestCase):
    def test_incompatible_requests_are_rejected_before_secret_or_network(self) -> None:
        cases = (
            web_search_request(query="   "),
            web_search_request(query="\n\t "),
            web_search_request(query="x" * (LONGEST_QUERY + 1)),
            web_search_request(query=FOUR_BYTE_CHARACTER * (LONGEST_QUERY + 1)),
            web_search_request(query="x" * 32_768),
            web_search_request(query="x" * 32_769),
            web_search_request(model_id="parallel-search-turbo-v1"),
            web_search_request(model_id="tavily-search-basic-v1"),
            {**web_search_request(), "search": {"max_sources": 9}},
            {**web_search_request(), "extra": True},
            {"query": "missing fields"},
        )
        for payload in cases:
            context = ProviderOperationContext()
            with (
                self.subTest(payload=str(payload)[:80]),
                patch.object(
                    parallel_search_provider, "_run_parallel_http_transport_process"
                ) as sent,
            ):
                result = parallel_search_provider.handle_web_search(
                    SimpleNamespace(payload=payload), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
            self.assertEqual(context.default_connection_requests, [])
            self.assertEqual(context.secret_requests, [])
            sent.assert_not_called()

    def test_request_without_payload_is_rejected_before_secret_or_network(self) -> None:
        context = ProviderOperationContext()
        with patch.object(parallel_search_provider, "_run_parallel_http_transport_process") as sent:
            result = parallel_search_provider.handle_web_search(object(), context)
        self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
        self.assertEqual(context.secret_requests, [])
        sent.assert_not_called()

    def test_longest_documented_queries_are_sent(self) -> None:
        for query in (
            "x" * LONGEST_QUERY,
            FOUR_BYTE_CHARACTER * LONGEST_QUERY,
            "\x01" * LONGEST_QUERY,
        ):
            with (
                self.subTest(query=query[:4]),
                patch.object(
                    parallel_search_provider,
                    "_run_parallel_http_transport_process",
                    return_value=transport_answer(ok_body()),
                ) as sent,
            ):
                result = parallel_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request(query=query)),
                    ProviderOperationContext(),
                )
            self.assertEqual(result["answer"], "A\nPassage")
            body = json.loads(sent.call_args.args[0].data)
            self.assertEqual(body["search_queries"], [query])

    def test_largest_accepted_body_and_key_fit_the_transport_frame(self) -> None:
        request = WebSearchRequest.from_payload(
            web_search_request(query="\x01" * LONGEST_QUERY, max_sources=8)
        )
        body = parallel_search_provider._parallel_request_body(request)
        http_request = parallel_search_provider.urllib.request.Request(
            parallel_search_provider.PARALLEL_SEARCH_URL,
            data=body,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "x-api-key": LONGEST_ACCEPTED_KEY,
            },
            method="POST",
        )
        frame = transport._input_frame(
            http_request,
            timeout_seconds=parallel_search_provider.PARALLEL_SEARCH_TIMEOUT_SECONDS,
            max_response_bytes=parallel_search_provider.PARALLEL_SEARCH_MAX_RESPONSE_BYTES,
        )
        self.assertLessEqual(len(frame), transport._MAX_INPUT_BYTES + 8)
        # Far below the frame, so no separate body bound is needed.
        self.assertLess(len(frame), transport._MAX_INPUT_BYTES // 8)

    def test_unusable_api_keys_fail_authentication_before_network(self) -> None:
        cases = (
            "",
            " ",
            "key with space",
            "key-with-newline\n",
            "\tkey-with-tab",
            "key\r\nX-Injected: 1",
            "key" + chr(0x7F),
            "key" + chr(0xE9),
            LONGEST_ACCEPTED_KEY + "k",
            None,
            42,
            b"bytes-key",
        )
        for api_key in cases:
            context = ProviderOperationContext(api_key=api_key)
            with (
                self.subTest(api_key=repr(api_key)[:40]),
                patch.object(
                    parallel_search_provider, "_run_parallel_http_transport_process"
                ) as sent,
            ):
                result = parallel_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.AUTHENTICATION_FAILED)
            self.assertEqual(
                context.default_connection_requests,
                [parallel_search_provider.PARALLEL_CONNECTION_TYPE_ID],
            )
            self.assertEqual(context.secret_requests, ["api_key"])
            sent.assert_not_called()

    def test_header_credential_accepts_visible_ascii_keys(self) -> None:
        for api_key in (
            "0f9e8d7c-6b5a-4f3e-9d2c-1b0a9f8e7d6c",
            "a!b#c$d%e&f'g*h+i-j.k^l_m`n|o~p=",
            LONGEST_ACCEPTED_KEY,
            NON_SECRET_TEST_KEY,
        ):
            with self.subTest(api_key=api_key[:40]):
                self.assertTrue(parallel_search_provider._is_header_credential(api_key))

    def test_provider_and_transport_errors_return_closed_sanitized_failures(self) -> None:
        cases = [(code.value, code) for code in CapabilityProviderFailureCode]
        cases.append(("not-a-failure-code", CapabilityProviderFailureCode.PROVIDER_FAILED))
        for transport_code, expected_code in cases:
            with (
                self.subTest(transport_code=transport_code),
                patch.object(
                    parallel_search_provider,
                    "_run_parallel_http_transport_process",
                    side_effect=ParallelHttpTransportError(transport_code),
                ) as sent,
            ):
                result = parallel_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)
            self.assertEqual(repr(result), "<CapabilityProviderFailure>")
            self.assertEqual(sent.call_count, 1)

    def test_empty_or_malformed_results_fail_without_fabricating_success(self) -> None:
        unusable = (
            search_result("https://example.test/none", "No excerpts", []),
            search_result("https://example.test/blank", "Blank excerpts", ["", " \n\t "]),
            search_result("https://example.test/untitled", "   ", ["Text without a title"]),
            search_result("https://example.test/null-title", None, ["Text with a null title"]),
            {"url": "https://example.test/missing", "title": "Missing excerpts"},
            {"url": "https://example.test/string", "title": "String", "excerpts": "text"},
            {"url": "https://example.test/numbers", "title": "Numbers", "excerpts": [7]},
            {"title": "No URL", "excerpts": ["No URL text"]},
            search_result("https://example.test/page#part", "Fragment", ["Fragment text"]),
            search_result("ftp://example.test/file", "FTP", ["FTP text"]),
            search_result("https://user:pass@example.test/", "Credentials", ["Credential text"]),
            search_result(" https://example.test/padded", "Padded", ["Padded URL text"]),
            "not an object",
        )
        cases = (
            (
                {"search_id": SYNTHETIC_SEARCH_ID, "results": []},
                CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE,
            ),
            (parallel_response(*unusable), CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            (
                {"search_id": SYNTHETIC_SEARCH_ID, "results": "invalid"},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            (
                {"results": {"title": "T", "url": "https://example.test/", "excerpts": ["S"]}},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            (
                {"type": "error", "error": {"ref_id": "r", "message": "m"}},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            ({"search_id": SYNTHETIC_SEARCH_ID}, CapabilityProviderFailureCode.PROVIDER_FAILED),
            ([], CapabilityProviderFailureCode.PROVIDER_FAILED),
        )
        raw_cases = (
            (b"<html>not json</html>", CapabilityProviderFailureCode.PROVIDER_FAILED),
            (b"\xff\xfe", CapabilityProviderFailureCode.PROVIDER_FAILED),
            (b"", CapabilityProviderFailureCode.PROVIDER_FAILED),
        )
        encoded_cases = tuple(
            (json.dumps(payload).encode("utf-8"), code) for payload, code in cases
        )
        for body, expected_code in encoded_cases + raw_cases:
            with (
                self.subTest(body=body[:80]),
                patch.object(
                    parallel_search_provider,
                    "_run_parallel_http_transport_process",
                    return_value=transport_answer(body),
                ) as sent,
            ):
                result = parallel_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)
            self.assertEqual(sent.call_count, 1)

    def test_an_undecodable_body_is_uncertain_only_when_the_close_ended_it(self) -> None:
        # Without length or chunked framing only the connection's close ended the
        # body, and a cut body looks whole, so one that does not decode is an
        # unknown outcome. A decoded document of the wrong shape is no cut.
        uncertain = CapabilityProviderFailureCode.TRANSPORT_FAILED
        definite = CapabilityProviderFailureCode.PROVIDER_FAILED
        cases = (
            (b'{"results":', False, uncertain),
            (b"\xff\xfe", False, uncertain),
            (b"", False, uncertain),
            (b"[" * 100_000, False, uncertain),
            (b"1" * 5_000, False, uncertain),
            (b'{"results":', True, definite),
            (b"\xff\xfe", True, definite),
            (b"[" * 100_000, True, definite),
            (b"[]", False, definite),
            (b'"results"', False, definite),
        )
        for body, end_proven, expected in cases:
            with (
                self.subTest(body=body[:20], end_proven=end_proven),
                patch.object(
                    parallel_search_provider,
                    "_run_parallel_http_transport_process",
                    return_value=transport_answer(body, end_proven=end_proven),
                ),
            ):
                result = parallel_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected)

        whole = ok_body()
        with patch.object(
            parallel_search_provider,
            "_run_parallel_http_transport_process",
            return_value=transport_answer(whole, end_proven=False),
        ):
            result = parallel_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
            )
        # A whole document that only the close ended is still used.
        self.assertEqual(
            [source["url"] for source in result["sources"]], ["https://example.test/a"]
        )

    def test_secret_never_crosses_failure_or_exception_boundary(self) -> None:
        secret = NON_SECRET_TEST_KEY + "-unique-marker"

        def fail_after_request(request, *, timeout, max_response_bytes):
            del request, timeout, max_response_bytes
            raise RuntimeError(f"provider transport accidentally carried {secret}")

        with patch.object(
            parallel_search_provider, "_run_parallel_http_transport_process", fail_after_request
        ):
            result = parallel_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()),
                ProviderOperationContext(api_key=secret),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertNotIn(secret, repr(result))
        self.assertNotIn(secret, str(result))


if __name__ == "__main__":
    unittest.main()
