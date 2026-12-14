from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

import perplexity_search_provider
from branespace_perplexity_http_transport import PerplexityHttpTransportError
from tests.support import (
    NON_SECRET_TEST_KEY,
    SYNTHETIC_REQUEST_ID,
    ProviderOperationContext,
    perplexity_response,
    search_result,
    transport_answer,
    web_search_request,
)

FOUR_BYTE_CHARACTER = chr(0x1F642)


class PerplexityFailuresAndSecretCustodyTests(unittest.TestCase):
    def test_perplexity_incompatible_queries_are_rejected_before_secret_or_network(self) -> None:
        cases = (
            web_search_request(query="x" * 8193),
            # 2,049 characters, but 8,196 UTF-8 bytes: Perplexity counts bytes.
            web_search_request(query=FOUR_BYTE_CHARACTER * 2049),
            web_search_request(query="   "),
            web_search_request(query="\n\t "),
            web_search_request(model_id="sonar-pro"),
            web_search_request(model_id="perplexity-search-fast-v1"),
            {**web_search_request(), "search": {"max_sources": 9}},
            {**web_search_request(), "extra": True},
        )
        for payload in cases:
            context = ProviderOperationContext()
            with (
                self.subTest(payload=payload),
                patch.object(
                    perplexity_search_provider,
                    "_run_perplexity_http_transport_process",
                ) as transport,
            ):
                result = perplexity_search_provider.handle_web_search(
                    SimpleNamespace(payload=payload), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
            self.assertEqual(context.default_connection_requests, [])
            self.assertEqual(context.secret_requests, [])
            transport.assert_not_called()

    def test_request_without_payload_is_rejected_before_secret_or_network(self) -> None:
        context = ProviderOperationContext()
        with patch.object(
            perplexity_search_provider, "_run_perplexity_http_transport_process"
        ) as transport:
            result = perplexity_search_provider.handle_web_search(object(), context)

        self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
        self.assertEqual(context.secret_requests, [])
        transport.assert_not_called()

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
            None,
            42,
            b"bytes-key",
        )
        for api_key in cases:
            context = ProviderOperationContext(api_key=api_key)
            with (
                self.subTest(api_key=api_key),
                patch.object(
                    perplexity_search_provider,
                    "_run_perplexity_http_transport_process",
                ) as transport,
            ):
                result = perplexity_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.AUTHENTICATION_FAILED)
            self.assertEqual(
                context.default_connection_requests,
                [perplexity_search_provider.PERPLEXITY_CONNECTION_TYPE_ID],
            )
            self.assertEqual(context.secret_requests, ["api_key"])
            transport.assert_not_called()

    def test_provider_and_transport_errors_return_closed_sanitized_failures(self) -> None:
        for expected_code in CapabilityProviderFailureCode:
            with (
                self.subTest(code=expected_code),
                patch.object(
                    perplexity_search_provider,
                    "_run_perplexity_http_transport_process",
                    side_effect=PerplexityHttpTransportError(expected_code.value),
                ) as transport,
            ):
                result = perplexity_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)
            self.assertEqual(repr(result), "<CapabilityProviderFailure>")
            self.assertEqual(transport.call_count, 1)

    def test_empty_or_malformed_results_fail_without_fabricating_success(self) -> None:
        unusable = (
            search_result("https://example.test/empty", "Empty snippet", ""),
            search_result("https://example.test/blank", "Blank snippet", " \n\t "),
            search_result("https://example.test/untitled", "   ", "Text without a title"),
            {"url": "https://example.test/no-snippet", "title": "No snippet"},
            {"url": "https://example.test/number", "title": "Number", "snippet": 7},
            search_result("https://example.test/page#part", "Fragment", "Fragment text"),
            search_result("ftp://example.test/file", "FTP", "FTP text"),
            search_result("https://user:pass@example.test/", "Credentials", "Credential text"),
            search_result(" https://example.test/padded", "Padded", "Padded URL text"),
            "not an object",
        )
        cases = (
            (
                {"results": [], "id": SYNTHETIC_REQUEST_ID},
                CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE,
            ),
            (perplexity_response(*unusable), CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            (
                {"results": "invalid", "id": SYNTHETIC_REQUEST_ID},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            (
                {"results": {"title": "T", "url": "https://example.test/", "snippet": "S"}},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            ({"id": SYNTHETIC_REQUEST_ID}, CapabilityProviderFailureCode.PROVIDER_FAILED),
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
                self.subTest(body=body),
                patch.object(
                    perplexity_search_provider,
                    "_run_perplexity_http_transport_process",
                    return_value=transport_answer(body),
                ) as transport,
            ):
                result = perplexity_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)
            self.assertEqual(transport.call_count, 1)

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
                    perplexity_search_provider,
                    "_run_perplexity_http_transport_process",
                    return_value=transport_answer(body, end_proven=end_proven),
                ),
            ):
                result = perplexity_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected)

        whole = json.dumps(
            perplexity_response(search_result("https://example.test/a", "A", "Passage"))
        ).encode("utf-8")
        with patch.object(
            perplexity_search_provider,
            "_run_perplexity_http_transport_process",
            return_value=transport_answer(whole, end_proven=False),
        ):
            result = perplexity_search_provider.handle_web_search(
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
            perplexity_search_provider,
            "_run_perplexity_http_transport_process",
            fail_after_request,
        ):
            result = perplexity_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()),
                ProviderOperationContext(api_key=secret),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertNotIn(secret, repr(result))
        self.assertNotIn(secret, str(result))


if __name__ == "__main__":
    unittest.main()
