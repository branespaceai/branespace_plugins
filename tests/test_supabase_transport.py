from __future__ import annotations

import base64
import io
import json
import unittest
import urllib.error
from unittest import mock

import crm_supabase_transport as transport_module
from crm_supabase_transport import (
    CRM_SUPABASE_API_SCHEMA,
    CRM_SUPABASE_MAX_EDGE_REQUEST_BYTES,
    CRM_SUPABASE_MAX_RESPONSE_BYTES,
    SupabaseAuthenticationRejected,
    SupabaseMutationOutcomeUnknown,
    SupabaseRpcTransport,
    SupabaseSchemaUnavailable,
    SupabaseTransportRejected,
    SupabaseTransportUnavailable,
)


class _Response:
    def __init__(
        self,
        body: bytes = b"{}",
        *,
        status: int = 200,
        content_length: int | None = None,
    ) -> None:
        self.status = status
        self.headers = {}
        if content_length is not None:
            self.headers["Content-Length"] = str(content_length)
        self._body = io.BytesIO(body)

    def read(self, size: int = -1) -> bytes:
        return self._body.read(size)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:  # noqa: ANN001
        return None


class _Opener:
    def __init__(self, outcome) -> None:  # noqa: ANN001
        self.outcome = outcome
        self.requests = []

    def open(self, request, timeout):  # noqa: ANN001
        self.requests.append((request, timeout))
        if isinstance(self.outcome, BaseException):
            raise self.outcome
        return self.outcome


def _legacy_jwt(role: str) -> str:
    def segment(value: object) -> str:
        raw = json.dumps(value, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    return f"{segment({'alg': 'none'})}.{segment({'role': role})}.signature"


class SupabaseTransportTests(unittest.TestCase):
    def test_secret_key_uses_only_apikey_and_fixed_profile(self) -> None:
        opener = _Opener(_Response(b'{"ready":true}'))
        secret = "sb_secret_" + "s" * 40
        client = SupabaseRpcTransport(
            project_url="https://example.supabase.co/",
            secret_key=secret,
            opener=opener,
        )

        self.assertEqual(client.post_rpc("authority_status", {}, mutation=False), {"ready": True})
        request, timeout = opener.requests[0]
        self.assertEqual(
            request.full_url, "https://example.supabase.co/rest/v1/rpc/authority_status"
        )
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.headers["Apikey"], secret)
        self.assertNotIn("Authorization", request.headers)
        self.assertEqual(request.headers["Content-profile"], CRM_SUPABASE_API_SCHEMA)
        self.assertEqual(request.data, b"{}")
        self.assertEqual(timeout, 30)

    def test_legacy_service_role_jwt_is_transitional_and_anon_is_rejected(self) -> None:
        service_key = _legacy_jwt("service_role")
        opener = _Opener(_Response())
        client = SupabaseRpcTransport(
            project_url="https://example.supabase.co",
            secret_key=service_key,
            opener=opener,
        )
        client.post_rpc("read_record", {"record_id": "value"}, mutation=False)
        request, _ = opener.requests[0]
        self.assertEqual(request.headers["Apikey"], service_key)
        self.assertEqual(request.headers["Authorization"], "Bearer " + service_key)

        with self.assertRaisesRegex(SupabaseTransportRejected, "service_role"):
            SupabaseRpcTransport(
                project_url="https://example.supabase.co",
                secret_key=_legacy_jwt("anon"),
            )

    def test_project_url_and_secret_reject_ambient_or_header_authority(self) -> None:
        for value in (
            "http://example.supabase.co",
            "https://user@example.supabase.co",
            "https://example.supabase.co/rest/v1",
            "https://example.supabase.co?key=value",
            "https://example.supabase.co\nX-Leak: yes",
            "https://snowman-☃.supabase.co",
            "https://bad_host.supabase.co",
        ):
            with self.subTest(value=value), self.assertRaises(SupabaseTransportRejected):
                SupabaseRpcTransport(project_url=value, secret_key="sb_secret_test")
        with self.assertRaises(SupabaseTransportRejected):
            SupabaseRpcTransport(
                project_url="https://example.supabase.co",
                secret_key="sb_secret_test\r\nX-Leak: yes",
            )
        with self.assertRaises(SupabaseTransportRejected):
            SupabaseRpcTransport(
                project_url="https://example.supabase.co",
                secret_key="sb_secret_☃",
            )
        SupabaseRpcTransport(project_url="http://127.0.0.1:54321", secret_key="sb_secret_test")

        with mock.patch.object(transport_module.urllib.request, "build_opener") as build_opener:
            build_opener.return_value = _Opener(_Response())
            SupabaseRpcTransport(
                project_url="https://example.supabase.co",
                secret_key="sb_secret_test",
            )
        proxy_handlers = [
            item
            for item in build_opener.call_args.args
            if isinstance(item, urllib.request.ProxyHandler)
        ]
        self.assertEqual(len(proxy_handlers), 1)
        self.assertEqual(proxy_handlers[0].proxies, {})

    def test_rpc_allowlist_and_request_bound_are_closed(self) -> None:
        client = SupabaseRpcTransport(
            project_url="https://example.supabase.co",
            secret_key="sb_secret_test",
            opener=_Opener(_Response()),
        )
        with self.assertRaises(SupabaseTransportRejected):
            client.post_rpc("arbitrary_sql", {}, mutation=False)
        with self.assertRaisesRegex(SupabaseTransportRejected, "byte limit"):
            client.post_rpc(
                "query_records",
                {"value": "x" * transport_module.CRM_SUPABASE_MAX_REQUEST_BYTES},
                mutation=False,
            )

    def test_edge_function_transport_has_a_separate_closed_allowlist(self) -> None:
        opener = _Opener(_Response(b'{"state":"ready"}'))
        secret = "sb_secret_" + "s" * 40
        client = SupabaseRpcTransport(
            project_url="https://example.supabase.co",
            secret_key=secret,
            opener=opener,
        )

        self.assertEqual(
            client.post_edge_function("crm-semantic-query", {"schema_version": 1}),
            {"state": "ready"},
        )
        request, timeout = opener.requests[0]
        self.assertEqual(
            request.full_url,
            "https://example.supabase.co/functions/v1/crm-semantic-query",
        )
        self.assertEqual(request.headers["Apikey"], secret)
        self.assertNotIn("Authorization", request.headers)
        self.assertNotIn("Content-profile", request.headers)
        self.assertEqual(timeout, 30)

        readiness_opener = _Opener(_Response(b'{"state":"unavailable"}'))
        readiness_client = SupabaseRpcTransport(
            project_url="https://example.supabase.co",
            secret_key=secret,
            opener=readiness_opener,
        )
        self.assertEqual(
            readiness_client.post_edge_function("crm-semantic-readiness", {}),
            {"state": "unavailable"},
        )
        self.assertEqual(
            readiness_opener.requests[0][0].full_url,
            "https://example.supabase.co/functions/v1/crm-semantic-readiness",
        )

        with self.assertRaises(SupabaseTransportRejected):
            client.post_edge_function("arbitrary-function", {})
        with self.assertRaisesRegex(SupabaseTransportRejected, "byte limit"):
            client.post_edge_function(
                "crm-semantic-query",
                {"value": "x" * CRM_SUPABASE_MAX_EDGE_REQUEST_BYTES},
            )

    def test_pre_dispatch_rejection_is_not_mutation_outcome_unknown(self) -> None:
        client = SupabaseRpcTransport(
            project_url="https://example.supabase.co",
            secret_key="sb_secret_test",
            opener=_Opener(_Response()),
        )
        with self.assertRaises(SupabaseTransportRejected) as caught:
            client.post_rpc("apply_record_command", {"bad": {1, 2}}, mutation=True)
        self.assertNotIsInstance(caught.exception, SupabaseMutationOutcomeUnknown)

    def test_post_dispatch_mutation_transport_and_response_failures_are_unknown(self) -> None:
        outcomes = (
            TimeoutError(),
            urllib.error.URLError("private diagnostic"),
            _Response(b"not-json"),
            _Response(b'{"duplicate":1,"duplicate":2}'),
            _Response(content_length=CRM_SUPABASE_MAX_RESPONSE_BYTES + 1),
        )
        for outcome in outcomes:
            with self.subTest(outcome=type(outcome).__name__):
                client = SupabaseRpcTransport(
                    project_url="https://example.supabase.co",
                    secret_key="sb_secret_do-not-leak",
                    opener=_Opener(outcome),
                )
                with self.assertRaisesRegex(
                    SupabaseMutationOutcomeUnknown,
                    "outcome is unknown",
                ) as caught:
                    client.post_rpc("apply_record_command", {}, mutation=True)
                self.assertNotIn("do-not-leak", str(caught.exception))
                self.assertNotIn("private diagnostic", str(caught.exception))

    def test_read_transport_and_response_failures_are_sanitized_unavailable(self) -> None:
        for outcome in (
            urllib.error.URLError("private diagnostic"),
            _Response(b"[]"),
            _Response(b"\xff"),
            _Response(content_length=CRM_SUPABASE_MAX_RESPONSE_BYTES + 1),
        ):
            with self.subTest(outcome=type(outcome).__name__):
                client = SupabaseRpcTransport(
                    project_url="https://example.supabase.co",
                    secret_key="sb_secret_do-not-leak",
                    opener=_Opener(outcome),
                )
                with self.assertRaises(SupabaseTransportUnavailable) as caught:
                    client.post_rpc("read_record", {}, mutation=False)
                self.assertNotIsInstance(caught.exception, SupabaseMutationOutcomeUnknown)
                self.assertNotIn("do-not-leak", str(caught.exception))
                self.assertNotIn("private diagnostic", str(caught.exception))

    def test_http_failure_classification_is_secret_free(self) -> None:
        def failure(code: int) -> urllib.error.HTTPError:
            return urllib.error.HTTPError(
                "https://example.supabase.co/private",
                code,
                "secret response",
                {},
                io.BytesIO(b"secret body"),
            )

        for code, mutation, expected_type in (
            (401, False, SupabaseAuthenticationRejected),
            (408, False, SupabaseTransportUnavailable),
            (408, True, SupabaseMutationOutcomeUnknown),
            (404, True, SupabaseSchemaUnavailable),
            (406, False, SupabaseSchemaUnavailable),
            (503, True, SupabaseMutationOutcomeUnknown),
        ):
            client = SupabaseRpcTransport(
                project_url="https://example.supabase.co",
                secret_key="sb_secret_do-not-leak",
                opener=_Opener(failure(code)),
            )
            with self.assertRaises(expected_type) as caught:
                client.post_rpc("apply_record_command", {}, mutation=mutation)
            rendered = str(caught.exception)
            self.assertNotIn("secret", rendered)
            self.assertNotIn("example.supabase.co", rendered)


if __name__ == "__main__":
    unittest.main()
