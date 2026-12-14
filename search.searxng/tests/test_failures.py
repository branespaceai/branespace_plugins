from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

import searxng_search_provider
from branespace_searxng_http_transport import SearxngHttpTransportError
from tests.support import (
    ProviderOperationContext,
    searxng_response,
    searxng_result,
    transport_answer,
    web_search_request,
)

TRANSPORT = "_run_searxng_http_transport_process"


class SearxngFailureTests(unittest.TestCase):
    def assert_failure(self, result, code: CapabilityProviderFailureCode) -> None:
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, code)
        self.assertEqual(repr(result), "<CapabilityProviderFailure>")

    def test_unsendable_queries_are_rejected_before_connection_or_network(self) -> None:
        cases = (
            web_search_request(query="x" * 2049),
            web_search_request(query="   "),
            web_search_request(query="\n\t"),
            web_search_request(model_id="brave-llm-context-v1"),
            {"schema_version": 1, "query": "missing model and search"},
        )
        for payload in cases:
            context = ProviderOperationContext()
            with (
                self.subTest(payload=payload),
                patch.object(searxng_search_provider, TRANSPORT) as transport,
            ):
                result = searxng_search_provider.handle_web_search(
                    SimpleNamespace(payload=payload), context
                )
            self.assert_failure(result, CapabilityProviderFailureCode.REQUEST_REJECTED)
            self.assertEqual(context.default_connection_requests, [])
            transport.assert_not_called()

    def test_longest_admitted_query_is_sent(self) -> None:
        body = json.dumps(
            searxng_response(searxng_result("https://example.test/", "Title", "Snippet"))
        ).encode("utf-8")
        with patch.object(
            searxng_search_provider, TRANSPORT, return_value=transport_answer(body)
        ) as transport:
            result = searxng_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query="x" * 2048)),
                ProviderOperationContext(),
            )

        self.assertNotIsInstance(result, CapabilityProviderFailure)
        transport.assert_called_once()

    def test_invalid_instance_address_fails_before_network_without_secret(self) -> None:
        cases = (
            {"base_url": "http://192.168.1.10:8888"},
            {"base_url": "https://search.example.org/?q=1"},
            {"base_url": None},
            "not a mapping",
        )
        for settings in cases:
            context = ProviderOperationContext(settings=settings)
            with (
                self.subTest(settings=settings),
                patch.object(searxng_search_provider, TRANSPORT) as transport,
            ):
                result = searxng_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), context
                )
            self.assert_failure(result, CapabilityProviderFailureCode.PROVIDER_FAILED)
            self.assertEqual(
                context.default_connection_requests,
                [searxng_search_provider.SEARXNG_CONNECTION_TYPE_ID],
            )
            self.assertEqual(context.secret_requests, [])
            transport.assert_not_called()

    def test_transport_errors_return_closed_codes_once_without_retry(self) -> None:
        cases = (
            # SearXNG answers 403 when json is not in search.formats.
            ("access_denied", CapabilityProviderFailureCode.ACCESS_DENIED),
            ("rate_or_quota_limited", CapabilityProviderFailureCode.RATE_OR_QUOTA_LIMITED),
            ("request_rejected", CapabilityProviderFailureCode.REQUEST_REJECTED),
            ("resource_unavailable", CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            ("authentication_failed", CapabilityProviderFailureCode.AUTHENTICATION_FAILED),
            ("provider_unavailable", CapabilityProviderFailureCode.PROVIDER_UNAVAILABLE),
            ("timeout", CapabilityProviderFailureCode.TIMEOUT),
            ("transport_failed", CapabilityProviderFailureCode.TRANSPORT_FAILED),
            ("provider_failed", CapabilityProviderFailureCode.PROVIDER_FAILED),
        )
        for failure_code, expected_code in cases:
            with (
                self.subTest(failure_code=failure_code),
                patch.object(
                    searxng_search_provider,
                    TRANSPORT,
                    side_effect=SearxngHttpTransportError(failure_code),
                ) as transport,
            ):
                result = searxng_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assert_failure(result, expected_code)
            transport.assert_called_once()

    def test_empty_or_malformed_output_fails_without_fabricating_success(self) -> None:
        cases = (
            (json.dumps(searxng_response()), CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            (
                json.dumps(
                    searxng_response(
                        searxng_result("https://example.test/", "Title only", ""),
                        searxng_result("ftp://example.test/", "Invalid", "snippet"),
                    )
                ),
                CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE,
            ),
            (json.dumps({"results": "invalid"}), CapabilityProviderFailureCode.PROVIDER_FAILED),
            (json.dumps({"error": "No query"}), CapabilityProviderFailureCode.PROVIDER_FAILED),
            (json.dumps([]), CapabilityProviderFailureCode.PROVIDER_FAILED),
            (
                "<!doctype html><title>SearXNG</title>",
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            ('{"results": [', CapabilityProviderFailureCode.PROVIDER_FAILED),
            ("[" * 100_000, CapabilityProviderFailureCode.PROVIDER_FAILED),
        )
        for body, expected_code in cases:
            with (
                self.subTest(body=body[:40]),
                patch.object(
                    searxng_search_provider,
                    TRANSPORT,
                    return_value=transport_answer(body.encode("utf-8")),
                ),
            ):
                result = searxng_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assert_failure(result, expected_code)

        with patch.object(
            searxng_search_provider, TRANSPORT, return_value=transport_answer(b"\xff\xfe")
        ):
            result = searxng_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
            )
        self.assert_failure(result, CapabilityProviderFailureCode.PROVIDER_FAILED)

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
                    searxng_search_provider,
                    "_run_searxng_http_transport_process",
                    return_value=transport_answer(body, end_proven=end_proven),
                ),
            ):
                result = searxng_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected)

        whole = json.dumps(
            searxng_response(searxng_result("https://example.test/a", "A", "Passage"))
        ).encode("utf-8")
        with patch.object(
            searxng_search_provider,
            "_run_searxng_http_transport_process",
            return_value=transport_answer(whole, end_proven=False),
        ):
            result = searxng_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
            )
        # A whole document that only the close ended is still used.
        self.assertEqual(
            [source["url"] for source in result["sources"]], ["https://example.test/a"]
        )

    def test_query_never_crosses_the_failure_boundary(self) -> None:
        query = "private-marker query text"

        def fail_after_request(request, *, timeout, max_response_bytes):
            del timeout, max_response_bytes
            raise RuntimeError(f"transport accidentally carried {request.data!r} {query}")

        with patch.object(searxng_search_provider, TRANSPORT, fail_after_request):
            result = searxng_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query=query)),
                ProviderOperationContext(),
            )

        self.assert_failure(result, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertNotIn("private-marker", repr(result))
        self.assertNotIn("private-marker", str(result))

    def test_connection_lookup_failure_is_sanitized(self) -> None:
        class MissingConnection:
            def require_default_connection(self, connection_type_id):
                raise LookupError(f"no default connection for {connection_type_id}")

        with patch.object(searxng_search_provider, TRANSPORT) as transport:
            result = searxng_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()), MissingConnection()
            )

        self.assert_failure(result, CapabilityProviderFailureCode.PROVIDER_FAILED)
        transport.assert_not_called()


if __name__ == "__main__":
    unittest.main()
