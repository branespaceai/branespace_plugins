import json
import threading
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import Mock, patch

from test_http_transport_child import loopback_child_program
from test_provider import context, request, response

import gemini_provider.api as api
import gemini_provider.discovery as discovery
import gemini_provider.runtime as provider
import gemini_provider.transport as transport


@contextmanager
def endpoint(payload, status=200):
    calls = []

    class Handler(BaseHTTPRequestHandler):
        def handle_request(self):
            size = int(self.headers.get("Content-Length", "0"))
            calls.append((self.command, self.path, dict(self.headers), self.rfile.read(size)))
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_POST = handle_request
        do_GET = handle_request

        def log_message(self, *_):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/fixture", calls
    finally:
        server.shutdown()
        server.server_close()
        worker.join(1)


class GeminiWireTests(unittest.TestCase):
    def test_text_provider_round_trip_through_actual_child(self):
        real_send = api.request_json
        with endpoint(response()) as (url, calls), loopback_child_program(url):

            def local_send(**values):
                self.assertEqual(
                    values["url"], api.BASE_URL + "/models/future-text-2099:generateContent"
                )
                return real_send(**(values | {"url": url}))

            with patch.object(provider, "request_json", side_effect=local_send):
                result = provider.handle_model_infer(request(), context())
        self.assertEqual(result["stop_reason"], "complete")
        self.assertEqual(len(calls), 1)
        method, path, headers, body = calls[0]
        self.assertEqual((method, path), ("POST", "/fixture"))
        self.assertEqual(headers["X-Goog-Api-Key"], "synthetic-test-key")
        self.assertNotIn("store", json.loads(body))
        self.assertNotIn("synthetic-test-key", body.decode())

    def test_live_catalog_round_trip_through_actual_child(self):
        raw = {
            "models": [
                {
                    "name": "models/new-exact-model",
                    "supportedGenerationMethods": ["generateContent"],
                }
            ]
        }
        real_send = api.request_json
        with endpoint(raw) as (url, calls), loopback_child_program(url):

            def local_send(**values):
                self.assertEqual(values["url"], api.BASE_URL + "/models?pageSize=1000")
                return real_send(**(values | {"url": url}))

            connection = context().require_default_connection.return_value
            with patch.object(discovery, "request_json", side_effect=local_send):
                result = discovery.resolve_account_catalog(
                    SimpleNamespace(
                        schema_id="model.provider_account_catalog.query.v1", max_models=256
                    ),
                    SimpleNamespace(require_bound_connection=lambda: connection),
                )
        self.assertEqual(result["models"][0]["model_id"], "new-exact-model")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "GET")
        self.assertEqual(calls[0][3], b"")

    def test_invalid_url_forms_never_spawn_and_valid_model_urls_are_exact(self):
        valid = api.BASE_URL + "/models/exact.future-2099:generateContent"
        transport._require_gemini_url(valid)
        for url in (
            valid + "?key=secret",
            valid + "#fragment",
            valid.replace("https:", "http:"),
            valid.replace("googleapis.com", "googleapis.com.evil.invalid"),
            api.BASE_URL + "/models/../other:generateContent",
            valid.replace("exact.", "%65xact."),
        ):
            with self.subTest(url=url), patch.object(transport.subprocess, "Popen") as spawn:
                with self.assertRaises(transport.GeminiHttpTransportError):
                    api.request_json(
                        url=url, api_key="synthetic", payload={}, timeout=1, max_response_bytes=1024
                    )
                spawn.assert_not_called()

    def test_bad_json_duplicate_keys_and_error_payload_never_translate(self):
        for raw in (
            b'{"candidates":[],"candidates":[]}',
            b'{"value":NaN}',
            b'{"error":"PRIVATE"}',
            b"not-json",
        ):
            with (
                patch.object(api, "run_gemini_http_transport_process", return_value=raw),
                self.assertRaises(api.GeminiProviderError) as caught,
            ):
                api.request_json(
                    url=api.BASE_URL + "/models?pageSize=1000",
                    api_key="synthetic",
                    timeout=1,
                    max_response_bytes=1024,
                )
            self.assertNotIn("PRIVATE", str(caught.exception))

    def test_http_failures_preserve_typed_reason_without_retry(self):
        for status, expected in (
            (400, "request_rejected"),
            (401, "authentication_failed"),
            (403, "access_denied"),
            (429, "rate_or_quota_limited"),
            (503, "provider_unavailable"),
        ):
            with (
                self.subTest(status=status),
                endpoint({"error": "PRIVATE"}, status) as (url, calls),
                loopback_child_program(url),
                self.assertRaises(transport.GeminiHttpTransportError) as caught,
            ):
                api.request_json(
                    url=url, api_key="synthetic", payload={}, timeout=1, max_response_bytes=1024
                )
            self.assertEqual(caught.exception.failure_code, expected)
            self.assertNotIn("PRIVATE", str(caught.exception))
            self.assertEqual(len(calls), 1)

    def test_token_counts_do_not_invent_absent_values_or_disclose_reasoning(self):
        for usage, expected in (
            ({}, None),
            (
                {"promptTokenCount": 3, "candidatesTokenCount": 5, "thoughtsTokenCount": 2},
                {"ai.tokens.input": 3, "ai.tokens.output": 7},
            ),
            ({"promptTokenCount": True, "candidatesTokenCount": 1}, None),
        ):
            ctx = SimpleNamespace(record_native_stats=Mock())
            provider.report_usage(ctx, {"usageMetadata": usage})
            if expected is None:
                ctx.record_native_stats.assert_not_called()
            else:
                ctx.record_native_stats.assert_called_once_with(expected)
