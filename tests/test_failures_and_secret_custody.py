from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

import brave_search_provider
from branespace_brave_http_transport import BraveHttpTransportError
from tests.support import (
    NON_SECRET_TEST_KEY,
    ProviderOperationContext,
    brave_response,
    web_search_request,
)


class BraveFailuresAndSecretCustodyTests(unittest.TestCase):
    def test_brave_incompatible_queries_are_rejected_before_secret_or_network(self) -> None:
        cases = (
            web_search_request(query="x" * 401),
            web_search_request(query=" ".join(f"word{index}" for index in range(51))),
            web_search_request(query="   "),
            web_search_request(model_id="gpt-5.6"),
        )
        for payload in cases:
            context = ProviderOperationContext()
            with (
                self.subTest(payload=payload),
                patch.object(
                    brave_search_provider,
                    "_run_brave_http_transport_process",
                ) as transport,
            ):
                result = brave_search_provider.handle_web_search(
                    SimpleNamespace(payload=payload), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
            self.assertEqual(context.default_connection_requests, [])
            self.assertEqual(context.secret_requests, [])
            transport.assert_not_called()

    def test_provider_and_transport_errors_return_closed_sanitized_failures(self) -> None:
        cases = (
            (
                BraveHttpTransportError("timeout"),
                CapabilityProviderFailureCode.TIMEOUT,
            ),
            (
                BraveHttpTransportError("transport_failed"),
                CapabilityProviderFailureCode.TRANSPORT_FAILED,
            ),
            (
                BraveHttpTransportError("rate_or_quota_limited"),
                CapabilityProviderFailureCode.RATE_OR_QUOTA_LIMITED,
            ),
        )
        for error, expected_code in cases:
            with (
                self.subTest(error=error),
                patch.object(
                    brave_search_provider,
                    "_run_brave_http_transport_process",
                    side_effect=error,
                ),
            ):
                result = brave_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)
            self.assertEqual(repr(result), "<CapabilityProviderFailure>")

    def test_empty_or_malformed_grounding_fails_without_fabricating_success(self) -> None:
        cases = (
            (
                {"grounding": {"generic": []}, "sources": {}},
                CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE,
            ),
            (
                {"grounding": "invalid", "sources": {}},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            (brave_response(), CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
        )
        for payload, expected_code in cases:
            with (
                self.subTest(payload=payload),
                patch.object(
                    brave_search_provider,
                    "_run_brave_http_transport_process",
                    return_value=json.dumps(payload).encode("utf-8"),
                ),
            ):
                result = brave_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)

    def test_secret_never_crosses_failure_or_exception_boundary(self) -> None:
        secret = NON_SECRET_TEST_KEY + "-unique-marker"

        def fail_after_request(request, *, timeout, max_response_bytes):
            del request, timeout, max_response_bytes
            raise RuntimeError(f"provider transport accidentally carried {secret}")

        with patch.object(
            brave_search_provider,
            "_run_brave_http_transport_process",
            fail_after_request,
        ):
            result = brave_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()),
                ProviderOperationContext(api_key=secret),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertNotIn(secret, repr(result))
        self.assertNotIn(secret, str(result))


if __name__ == "__main__":
    unittest.main()
