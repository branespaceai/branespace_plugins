from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

import tavily_search_provider
from branespace_tavily_http_transport import TavilyHttpTransportError
from tests.support import (
    NON_SECRET_TEST_KEY,
    ProviderOperationContext,
    search_result,
    tavily_response,
    transport_answer,
    web_search_request,
)


def encoded(payload: object) -> bytes:
    return json.dumps(payload).encode("utf-8")


class TavilyFailuresAndSecretCustodyTests(unittest.TestCase):
    def test_tavily_incompatible_requests_are_rejected_before_secret_or_network(self) -> None:
        cases = (
            SimpleNamespace(payload=web_search_request(query="x" * 1500)),
            SimpleNamespace(payload=web_search_request(query="x" * 40_000)),
            SimpleNamespace(payload=web_search_request(query="   ")),
            SimpleNamespace(payload=web_search_request(model_id="gpt-5.6")),
            SimpleNamespace(payload=web_search_request(model_id="brave-llm-context-v1")),
            SimpleNamespace(payload=web_search_request(model_id="tavily-search-advanced-v1")),
            SimpleNamespace(payload=web_search_request(max_sources=9)),
            SimpleNamespace(payload={"query": "missing fields"}),
            SimpleNamespace(),
        )
        for request in cases:
            context = ProviderOperationContext()
            with (
                self.subTest(request=request),
                patch.object(
                    tavily_search_provider,
                    "_run_tavily_http_transport_process",
                ) as transport,
            ):
                result = tavily_search_provider.handle_web_search(request, context)
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
            self.assertEqual(context.default_connection_requests, [])
            self.assertEqual(context.secret_requests, [])
            transport.assert_not_called()

    def test_query_just_under_tavily_guidance_is_sent(self) -> None:
        body = encoded(tavily_response(search_result("https://example.test/a", "A", "Passage")))
        with patch.object(
            tavily_search_provider,
            "_run_tavily_http_transport_process",
            return_value=transport_answer(body),
        ) as transport:
            result = tavily_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query="x" * 1499)),
                ProviderOperationContext(),
            )
        self.assertEqual(result["answer"], "A\nPassage")
        transport.assert_called_once()

    def test_unusable_api_keys_fail_authentication_before_network(self) -> None:
        cases = (
            "",
            None,
            123,
            b"tvly-bytes",
            "tvly-key\n",
            " tvly-key",
            "tvly key",
            "tvly-k" + chr(0xE9) + "y",
            "tvly-key\r\nX-Injected: 1",
            "====",
            "tvly=key",
        )
        for api_key in cases:
            context = ProviderOperationContext(api_key=api_key)
            with (
                self.subTest(api_key=api_key),
                patch.object(
                    tavily_search_provider,
                    "_run_tavily_http_transport_process",
                ) as transport,
            ):
                result = tavily_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.AUTHENTICATION_FAILED)
            self.assertEqual(
                context.default_connection_requests,
                [tavily_search_provider.TAVILY_CONNECTION_TYPE_ID],
            )
            self.assertEqual(context.secret_requests, ["api_key"])
            transport.assert_not_called()

    def test_bearer_token_syntax_accepts_rfc_6750_characters(self) -> None:
        for api_key in ("tvly-dev-AbC123", "a.b_c~d+e/f", "tvly-key==", NON_SECRET_TEST_KEY):
            with self.subTest(api_key=api_key):
                self.assertTrue(tavily_search_provider._is_bearer_token(api_key))

    def test_provider_and_transport_errors_return_closed_sanitized_failures(self) -> None:
        cases = (
            ("timeout", CapabilityProviderFailureCode.TIMEOUT),
            ("transport_failed", CapabilityProviderFailureCode.TRANSPORT_FAILED),
            ("rate_or_quota_limited", CapabilityProviderFailureCode.RATE_OR_QUOTA_LIMITED),
            ("authentication_failed", CapabilityProviderFailureCode.AUTHENTICATION_FAILED),
            ("access_denied", CapabilityProviderFailureCode.ACCESS_DENIED),
            ("request_rejected", CapabilityProviderFailureCode.REQUEST_REJECTED),
            ("resource_unavailable", CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            ("provider_unavailable", CapabilityProviderFailureCode.PROVIDER_UNAVAILABLE),
            ("provider_failed", CapabilityProviderFailureCode.PROVIDER_FAILED),
            ("not-a-failure-code", CapabilityProviderFailureCode.PROVIDER_FAILED),
        )
        for transport_code, expected_code in cases:
            with (
                self.subTest(transport_code=transport_code),
                patch.object(
                    tavily_search_provider,
                    "_run_tavily_http_transport_process",
                    side_effect=TavilyHttpTransportError(transport_code),
                ) as transport,
            ):
                result = tavily_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)
            self.assertEqual(repr(result), "<CapabilityProviderFailure>")
            transport.assert_called_once()

    def test_empty_or_malformed_results_fail_without_fabricating_success(self) -> None:
        generated_answer_only = tavily_response()
        generated_answer_only["answer"] = "Tavily generated answer without usable sources"
        unusable_results = tavily_response(
            search_result("ftp://example.test/file", "Wrong scheme", "ignored"),
            search_result("https://example.test/fragment#part", "Fragment", "ignored"),
            search_result("https://user:pass@example.test/", "Credentials", "ignored"),
            search_result("https://example.test/no-title", "   ", "ignored"),
            search_result("https://example.test/no-content", "No content", "   "),
            {"url": "https://example.test/missing", "title": "Missing content"},
            "not a result object",
        )
        cases = (
            (encoded({"results": []}), CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            (encoded(tavily_response()), CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            (encoded(generated_answer_only), CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            (encoded(unusable_results), CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            (encoded({"results": "invalid"}), CapabilityProviderFailureCode.PROVIDER_FAILED),
            (
                encoded({"answer": "no results field"}),
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            (encoded([]), CapabilityProviderFailureCode.PROVIDER_FAILED),
            (b"not json", CapabilityProviderFailureCode.PROVIDER_FAILED),
            (bytes([0xFF, 0xFE]), CapabilityProviderFailureCode.PROVIDER_FAILED),
        )
        for body, expected_code in cases:
            with (
                self.subTest(body=body),
                patch.object(
                    tavily_search_provider,
                    "_run_tavily_http_transport_process",
                    return_value=transport_answer(body),
                ),
            ):
                result = tavily_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)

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
                    tavily_search_provider,
                    "_run_tavily_http_transport_process",
                    return_value=transport_answer(body, end_proven=end_proven),
                ),
            ):
                result = tavily_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected)

        whole = encoded(tavily_response(search_result("https://example.test/a", "A", "Passage")))
        with patch.object(
            tavily_search_provider,
            "_run_tavily_http_transport_process",
            return_value=transport_answer(whole, end_proven=False),
        ):
            result = tavily_search_provider.handle_web_search(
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
            tavily_search_provider,
            "_run_tavily_http_transport_process",
            fail_after_request,
        ):
            result = tavily_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()),
                ProviderOperationContext(api_key=secret),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertNotIn(secret, repr(result))
        self.assertNotIn(secret, str(result))


if __name__ == "__main__":
    unittest.main()
