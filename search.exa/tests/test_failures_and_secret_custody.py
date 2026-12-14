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

import branespace_exa_http_transport as transport
import exa_search_provider
from branespace_exa_http_transport import ExaHttpTransportError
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
LONGEST_ACCEPTED_KEY = "k" * exa_search_provider.EXA_API_KEY_MAX_CHARACTERS


def ok_body() -> bytes:
    return json.dumps(
        exa_response(search_result("https://example.test/a", "A", ["Passage"]))
    ).encode("utf-8")


class ExaFailuresAndSecretCustodyTests(unittest.TestCase):
    def test_incompatible_requests_are_rejected_before_secret_or_network(self) -> None:
        cases = (
            web_search_request(query="   "),
            web_search_request(query="\n\t "),
            # Every character needs a six-byte JSON escape: a 196 KiB body.
            web_search_request(query="\x01" * 32_768),
            web_search_request(query="x" * 32_769),
            web_search_request(model_id="exa-search-lite-v1"),
            web_search_request(model_id="tavily-search-basic-v1"),
            {**web_search_request(), "search": {"max_sources": 9}},
            {**web_search_request(), "extra": True},
            {"query": "missing fields"},
        )
        for payload in cases:
            context = ProviderOperationContext()
            with (
                self.subTest(payload=str(payload)[:80]),
                patch.object(exa_search_provider, "_run_exa_http_transport_process") as sent,
            ):
                result = exa_search_provider.handle_web_search(
                    SimpleNamespace(payload=payload), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
            self.assertEqual(context.default_connection_requests, [])
            self.assertEqual(context.secret_requests, [])
            sent.assert_not_called()

    def test_request_without_payload_is_rejected_before_secret_or_network(self) -> None:
        context = ProviderOperationContext()
        with patch.object(exa_search_provider, "_run_exa_http_transport_process") as sent:
            result = exa_search_provider.handle_web_search(object(), context)
        self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
        self.assertEqual(context.secret_requests, [])
        sent.assert_not_called()

    def test_largest_contract_query_is_sent(self) -> None:
        # 32,768 characters and 131,072 UTF-8 bytes: both contract maxima at once.
        query = FOUR_BYTE_CHARACTER * 32_768
        with patch.object(
            exa_search_provider,
            "_run_exa_http_transport_process",
            return_value=transport_answer(ok_body()),
        ) as sent:
            result = exa_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request(query=query)),
                ProviderOperationContext(),
            )
        self.assertEqual(result["answer"], "A\nPassage")
        self.assertEqual(json.loads(sent.call_args.args[0].data)["query"], query)

    def test_body_at_the_refusal_bound_still_fits_the_transport_frame(self) -> None:
        bound = exa_search_provider.EXA_SEARCH_MAX_REQUEST_BODY_BYTES

        def body(query: str) -> bytes:
            request = WebSearchRequest.from_payload(web_search_request(query=query, max_sources=8))
            return exa_search_provider._exa_request_body(request)

        overhead = len(body("x")) - 1
        escapes = (bound - overhead) // 6
        largest = body("\x01" * escapes)
        self.assertLessEqual(len(largest), bound)
        with self.assertRaises(exa_search_provider._ExaSearchFailure):
            body("\x01" * (escapes + 1))

        request = exa_search_provider.urllib.request.Request(
            exa_search_provider.EXA_SEARCH_URL,
            data=largest,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "x-api-key": LONGEST_ACCEPTED_KEY,
            },
            method="POST",
        )
        frame = transport._input_frame(
            request,
            timeout_seconds=exa_search_provider.EXA_SEARCH_TIMEOUT_SECONDS,
            max_response_bytes=exa_search_provider.EXA_SEARCH_MAX_RESPONSE_BYTES,
        )
        self.assertLessEqual(len(frame), transport._MAX_INPUT_BYTES + 8)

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
                patch.object(exa_search_provider, "_run_exa_http_transport_process") as sent,
            ):
                result = exa_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.AUTHENTICATION_FAILED)
            self.assertEqual(
                context.default_connection_requests,
                [exa_search_provider.EXA_CONNECTION_TYPE_ID],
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
                self.assertTrue(exa_search_provider._is_header_credential(api_key))

    def test_provider_and_transport_errors_return_closed_sanitized_failures(self) -> None:
        cases = [(code.value, code) for code in CapabilityProviderFailureCode]
        cases.append(("not-a-failure-code", CapabilityProviderFailureCode.PROVIDER_FAILED))
        for transport_code, expected_code in cases:
            with (
                self.subTest(transport_code=transport_code),
                patch.object(
                    exa_search_provider,
                    "_run_exa_http_transport_process",
                    side_effect=ExaHttpTransportError(transport_code),
                ) as sent,
            ):
                result = exa_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)
            self.assertEqual(repr(result), "<CapabilityProviderFailure>")
            self.assertEqual(sent.call_count, 1)

    def test_empty_or_malformed_results_fail_without_fabricating_success(self) -> None:
        unusable = (
            search_result("https://example.test/none", "No highlights", []),
            search_result("https://example.test/blank", "Blank highlights", ["", " \n\t "]),
            search_result("https://example.test/untitled", "   ", ["Text without a title"]),
            search_result(
                "https://example.test/text-only",
                "Full text only",
                [],
                text="Full page text the plugin never uses",
                summary="A generated summary the plugin never uses",
            ),
            {"url": "https://example.test/missing", "title": "Missing highlights"},
            {"url": "https://example.test/string", "title": "String", "highlights": "text"},
            {"url": "https://example.test/numbers", "title": "Numbers", "highlights": [7]},
            {"url": "https://example.test/null-title", "title": None, "highlights": ["x"]},
            search_result("https://example.test/page#part", "Fragment", ["Fragment text"]),
            search_result("ftp://example.test/file", "FTP", ["FTP text"]),
            search_result("https://user:pass@example.test/", "Credentials", ["Credential text"]),
            search_result(" https://example.test/padded", "Padded", ["Padded URL text"]),
            "not an object",
        )
        cases = (
            (
                {"requestId": SYNTHETIC_REQUEST_ID, "results": []},
                CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE,
            ),
            (exa_response(*unusable), CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            (
                {"requestId": SYNTHETIC_REQUEST_ID, "results": "invalid"},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            (
                {"results": {"title": "T", "url": "https://example.test/", "highlights": ["S"]}},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
            ({"requestId": SYNTHETIC_REQUEST_ID}, CapabilityProviderFailureCode.PROVIDER_FAILED),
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
                    exa_search_provider,
                    "_run_exa_http_transport_process",
                    return_value=transport_answer(body),
                ) as sent,
            ):
                result = exa_search_provider.handle_web_search(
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
                    exa_search_provider,
                    "_run_exa_http_transport_process",
                    return_value=transport_answer(body, end_proven=end_proven),
                ),
            ):
                result = exa_search_provider.handle_web_search(
                    SimpleNamespace(payload=web_search_request()), ProviderOperationContext()
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected)

        whole = ok_body()
        with patch.object(
            exa_search_provider,
            "_run_exa_http_transport_process",
            return_value=transport_answer(whole, end_proven=False),
        ):
            result = exa_search_provider.handle_web_search(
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
            exa_search_provider, "_run_exa_http_transport_process", fail_after_request
        ):
            result = exa_search_provider.handle_web_search(
                SimpleNamespace(payload=web_search_request()),
                ProviderOperationContext(api_key=secret),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertNotIn(secret, repr(result))
        self.assertNotIn(secret, str(result))


if __name__ == "__main__":
    unittest.main()
