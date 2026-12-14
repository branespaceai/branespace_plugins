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

import branespace_linkup_http_transport as transport
import linkup_search_provider
from branespace_linkup_http_transport import LinkupHttpTransportError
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
LONGEST_ACCEPTED_KEY = "k" * linkup_search_provider.LINKUP_API_KEY_MAX_CHARACTERS


def ok_body() -> bytes:
    return json.dumps(
        linkup_response(search_result("https://example.test/a", "A", "Passage"))
    ).encode("utf-8")


class LinkupFailuresAndSecretCustodyTests(unittest.TestCase):
    def test_incompatible_requests_are_rejected_before_secret_or_network(self) -> None:
        cases = (
            web_search_request(query="   "),
            web_search_request(query="\n\t "),
            # Every character needs a six-byte JSON escape: a 196 KiB body.
            web_search_request(query="\x01" * 32_768),
            web_search_request(query="x" * 32_769),
            web_search_request(model_id="linkup-search-standard-v1"),
            web_search_request(model_id="tavily-search-basic-v1"),
            {**web_search_request(), "search": {"max_sources": 9}},
            {**web_search_request(), "extra": True},
            {"query": "missing fields"},
        )
        for payload in cases:
            context = ProviderOperationContext()
            with (
                self.subTest(payload=str(payload)[:80]),
                patch.object(linkup_search_provider, "_run_linkup_http_transport_process") as sent,
            ):
                result = linkup_search_provider.handle_web_search(
                    SimpleNamespace(payload=payload), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
            self.assertEqual(context.default_connection_requests, [])
            self.assertEqual(context.secret_requests, [])
            sent.assert_not_called()

    def test_request_without_payload_is_rejected_before_secret_or_network(self) -> None:
        context = ProviderOperationContext()
        with patch.object(linkup_search_provider, "_run_linkup_http_transport_process") as sent:
            result = linkup_search_provider.handle_web_search(object(), context)
        self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
        self.assertEqual(context.secret_requests, [])
        sent.assert_not_called()

    def test_largest_contract_query_is_sent(self) -> None:
        # 32,768 characters and 131,072 UTF-8 bytes: both contract maxima at once.
        query = FOUR_BYTE_CHARACTER * 32_768
        with patch.object(
            linkup_search_provider,
            "_run_linkup_http_transport_process",
            return_value=transport_answer(ok_body()),
        ) as sent:
            result = linkup_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query=query)),
                ProviderOperationContext(),
            )
        self.assertEqual(result["answer"], "A\nPassage")
        self.assertEqual(json.loads(sent.call_args.args[0].data)["q"], query)

    def test_body_at_the_refusal_bound_still_fits_the_transport_frame(self) -> None:
        bound = linkup_search_provider.LINKUP_SEARCH_MAX_REQUEST_BODY_BYTES

        def body(query: str) -> bytes:
            request = WebSearchRequest.from_payload(web_search_request(query=query, max_sources=8))
            return linkup_search_provider._linkup_request_body(request)

        overhead = len(body("x")) - 1
        escapes = (bound - overhead) // 6
        largest = body("\x01" * escapes)
        self.assertLessEqual(len(largest), bound)
        with self.assertRaises(linkup_search_provider._LinkupSearchFailure):
            body("\x01" * (escapes + 1))

        request = linkup_search_provider.urllib.request.Request(
            linkup_search_provider.LINKUP_SEARCH_URL,
            data=largest,
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {LONGEST_ACCEPTED_KEY}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        frame = transport._input_frame(
            request,
            timeout_seconds=linkup_search_provider.LINKUP_SEARCH_TIMEOUT_SECONDS,
            max_response_bytes=linkup_search_provider.LINKUP_SEARCH_MAX_RESPONSE_BYTES,
        )
        self.assertLessEqual(len(frame), transport._MAX_INPUT_BYTES + 8)

    def test_unusable_api_keys_fail_authentication_before_network(self) -> None:
        cases = (
            "",
            " ",
            "====",
            "linkup=key",
            "key with space",
            "key-with-newline\n",
            "\tkey-with-tab",
            " leading-space",
            "key\r\nX-Injected: 1",
            'key"quote',
            "key,comma",
            "key" + chr(0x7F),
            "k" + chr(0xE9) + "y",
            LONGEST_ACCEPTED_KEY + "k",
            None,
            42,
            b"bytes-key",
        )
        for api_key in cases:
            context = ProviderOperationContext(api_key=api_key)
            with (
                self.subTest(api_key=repr(api_key)[:40]),
                patch.object(linkup_search_provider, "_run_linkup_http_transport_process") as sent,
            ):
                result = linkup_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.AUTHENTICATION_FAILED)
            self.assertEqual(
                context.default_connection_requests,
                [linkup_search_provider.LINKUP_CONNECTION_TYPE_ID],
            )
            self.assertEqual(context.secret_requests, ["api_key"])
            sent.assert_not_called()

    def test_bearer_token_syntax_accepts_rfc_6750_characters(self) -> None:
        for api_key in (
            "0f9e8d7c-6b5a-4f3e-9d2c-1b0a9f8e7d6c",
            "a.b_c~d+e/f",
            "linkup-key==",
            LONGEST_ACCEPTED_KEY,
            NON_SECRET_TEST_KEY,
        ):
            with self.subTest(api_key=api_key[:40]):
                self.assertTrue(linkup_search_provider._is_bearer_token(api_key))

    def test_provider_and_transport_errors_return_closed_sanitized_failures(self) -> None:
        cases = [(code.value, code) for code in CapabilityProviderFailureCode]
        cases.append(("not-a-failure-code", CapabilityProviderFailureCode.PROVIDER_FAILED))
        for transport_code, expected_code in cases:
            with (
                self.subTest(transport_code=transport_code),
                patch.object(
                    linkup_search_provider,
                    "_run_linkup_http_transport_process",
                    side_effect=LinkupHttpTransportError(transport_code),
                ) as sent,
            ):
                result = linkup_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)
            self.assertEqual(repr(result), "<CapabilityProviderFailure>")
            self.assertEqual(sent.call_count, 1)

    def test_empty_or_malformed_results_fail_without_fabricating_success(self) -> None:
        unusable = (
            image_result("https://example.test/image.png", "An image"),
            search_result("https://example.test/image-typed", "Image", "Text", result_type="image"),
            search_result("https://example.test/blank", "Blank content", " \n\t "),
            search_result("https://example.test/empty", "Empty content", ""),
            search_result("https://example.test/unnamed", "   ", "Text without a name"),
            {"type": "text", "url": "https://example.test/no-content", "name": "No content"},
            {"type": "text", "url": "https://example.test/numbers", "name": "N", "content": 7},
            {"type": "text", "url": "https://example.test/null-name", "name": None, "content": "x"},
            {"type": "text", "name": "No URL", "content": "Text"},
            search_result("https://example.test/page#part", "Fragment", "Fragment text"),
            search_result("ftp://example.test/file", "FTP", "FTP text"),
            search_result("https://user:pass@example.test/", "Credentials", "Credential text"),
            search_result(" https://example.test/padded", "Padded", "Padded URL text"),
            "not an object",
        )
        cases = (
            ({"results": []}, CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            (linkup_response(*unusable), CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            ({"results": "invalid"}, CapabilityProviderFailureCode.PROVIDER_FAILED),
            (
                {"results": search_result("https://example.test/", "T", "S")},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            (
                {"answer": "A sourced answer the plugin never asked for", "sources": []},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            ({}, CapabilityProviderFailureCode.PROVIDER_FAILED),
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
                    linkup_search_provider,
                    "_run_linkup_http_transport_process",
                    return_value=transport_answer(body),
                ) as sent,
            ):
                result = linkup_search_provider.handle_web_search(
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
                    linkup_search_provider,
                    "_run_linkup_http_transport_process",
                    return_value=transport_answer(body, end_proven=end_proven),
                ),
            ):
                result = linkup_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected)

        whole = ok_body()
        with patch.object(
            linkup_search_provider,
            "_run_linkup_http_transport_process",
            return_value=transport_answer(whole, end_proven=False),
        ):
            result = linkup_search_provider.handle_web_search(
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
            linkup_search_provider, "_run_linkup_http_transport_process", fail_after_request
        ):
            result = linkup_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()),
                ProviderOperationContext(api_key=secret),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertNotIn(secret, repr(result))
        self.assertNotIn(secret, str(result))


if __name__ == "__main__":
    unittest.main()
