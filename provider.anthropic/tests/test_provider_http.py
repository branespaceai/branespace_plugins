"""Exercise the registered handler through the real private HTTP child."""

from __future__ import annotations

import json
import threading
import unittest
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import patch

from test_anthropic_provider import MODEL, PRIVATE, catalog, context, request, response

import anthropic_provider as provider
import branespace_anthropic_http_transport as transport
from anthropic_messages import CATALOG_URL, MESSAGES_URL


class AnthropicWireTests(unittest.TestCase):
    def test_catalog_and_inference_cross_real_child_with_exact_credentials_and_payload(self):
        received = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                received.append((self.command, self.path, dict(self.headers), None))
                self.send_json(catalog())

            def do_POST(self):
                body = self.rfile.read(int(self.headers["Content-Length"]))
                received.append((self.command, self.path, dict(self.headers), json.loads(body)))
                self.send_json(response())

            def send_json(self, payload):
                body = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            origin = f"http://127.0.0.1:{server.server_port}"
            messages_url = origin + "/v1/messages"
            catalog_url = origin + "/v1/models?limit=256"
            child = transport._HTTP_TRANSPORT_CHILD_PROGRAM
            self.assertEqual(child.count(f'"{MESSAGES_URL}"'), 1)
            self.assertEqual(child.count(CATALOG_URL), 1)
            child = child.replace(MESSAGES_URL, messages_url).replace(CATALOG_URL, catalog_url)
            with ExitStack() as stack:
                # Loopback authority exists only inside this disposable test.
                stack.enter_context(patch.object(provider, "MESSAGES_URL", messages_url))
                stack.enter_context(patch.object(provider, "CATALOG_URL", catalog_url))
                stack.enter_context(
                    patch.object(transport, "_ALLOWED_URLS", {messages_url, catalog_url})
                )
                stack.enter_context(patch.object(transport, "_HTTP_TRANSPORT_CHILD_PROGRAM", child))
                ctx = context()
                models = provider.resolve_catalog(
                    SimpleNamespace(
                        schema_id="model.provider_account_catalog.query.v1", max_models=256
                    ),
                    ctx,
                )
                output = provider.handle_model_infer(SimpleNamespace(payload=request()), ctx)
            self.assertEqual(models["models"][0]["model_id"], MODEL)
            self.assertEqual(output["output"], [{"type": "text", "text": "hello back"}])
            self.assertEqual(
                [row[:2] for row in received],
                [("GET", "/v1/models?limit=256"), ("POST", "/v1/messages")],
            )
            for _, _, headers, _ in received:
                lowered = {key.lower(): value for key, value in headers.items()}
                self.assertEqual(lowered["x-api-key"], PRIVATE)
                self.assertEqual(lowered["anthropic-version"], "2023-06-01")
                self.assertNotIn("authorization", lowered)
            self.assertEqual(received[1][3]["model"], MODEL)
            self.assertEqual(
                received[1][3]["messages"], [{"role": "user", "content": request()["input"]}]
            )
            self.assertNotIn(PRIVATE, repr((models, output)))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=1)


if __name__ == "__main__":
    unittest.main()
