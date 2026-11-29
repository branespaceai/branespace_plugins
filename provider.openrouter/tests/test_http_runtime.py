"""Catalogue, preparation and dispatch through the real HTTP child, loopback only."""

import json
import threading
import unittest
from contextlib import ExitStack, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.model_context import native_request_bytes
from fixtures import (
    ATTRIBUTION_HEADERS,
    CANONICAL,
    KEY,
    LOOPBACK_GUARD,
    MODEL,
    card,
    completion,
    context,
    loopback_pins,
    vision_request,
)
from tool_fixtures import ALIAS, native_call, tool_request

from openrouter_provider import runtime, transport
from openrouter_provider.catalog import resolve_account_catalog


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def respond(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        body = json.loads(raw) if raw else None
        headers = {name.lower(): value for name, value in self.headers.items()}
        self.server.observed.append((self.command, self.path, headers, body))
        if headers.get("authorization") != "Bearer " + KEY:
            self.send_error(401)
            return
        if self.command == "GET" and self.path == "/api/v1/models/user?limit=256":
            value = {"data": [card(), card(id="openrouter/auto")], "total_count": 2}
        elif self.command == "GET" and self.path == "/api/v1/model/" + MODEL:
            value = {"data": self.server.selected_card}
        elif self.command == "POST" and self.path == "/api/v1/chat/completions":
            value = self.server.answer
        else:
            self.send_error(404)
            return
        encoded = json.dumps(value).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, format, *args):
        pass


@contextmanager
def openrouter_like_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.observed = []
    server.selected_card = card()
    server.answer = completion("fixture answer", model=CANONICAL)
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.02), daemon=True)
    thread.start()
    try:
        with ExitStack() as stack:
            stack.enter_context(loopback_pins(f"http://127.0.0.1:{server.server_address[1]}"))
            # A faulty fixture must never become an external request.
            stack.enter_context(
                patch.object(
                    transport,
                    "_HTTP_TRANSPORT_CHILD_PROGRAM",
                    LOOPBACK_GUARD + transport._HTTP_TRANSPORT_CHILD_PROGRAM,
                )
            )
            yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class HttpRuntimeTests(unittest.TestCase):
    def test_checked_model_tool_request_uses_current_card_and_required_parameters(self):
        with openrouter_like_server() as server:
            server.selected_card = card(supported_parameters=["max_completion_tokens", "tools"])
            server.answer = completion(
                None, "tool_calls", model=CANONICAL, tool_calls=[native_call()]
            )
            ctx = context()
            core = SimpleNamespace(payload=tool_request(4))
            prepared = runtime.prepare_model_request(core, ctx)
            custody = NativeModelRequestCustody(prepared)
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = custody.consume
            result = runtime.handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual([row[0] for row in server.observed], ["GET", "GET", "POST"])
        sent = server.observed[-1][3]
        self.assertEqual(sent, json.loads(native_request_bytes(prepared.native_request)))
        self.assertEqual(
            sent["provider"], {"data_collection": "deny", "zdr": True, "require_parameters": True}
        )
        self.assertEqual(sent["tools"][-1]["function"]["name"], ALIAS)
        self.assertEqual(sent["plugins"], [{"id": "context-compression", "enabled": False}])
        self.assertEqual(
            result,
            {
                "schema_version": 2,
                "response_kind": "tool_proposal",
                "proposal": {"tool_alias": ALIAS, "arguments_json": '{"count":2}'},
            },
        )

    def test_card_losing_tools_after_preparation_refuses_without_chat(self):
        with openrouter_like_server() as server:
            server.selected_card = card(supported_parameters=["tools"])
            ctx = context()
            core = SimpleNamespace(payload=tool_request())
            custody = NativeModelRequestCustody(runtime.prepare_model_request(core, ctx))
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = custody.consume
            server.selected_card = card(supported_parameters=[])
            result = runtime.handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(result.code.value, "request_rejected")
        self.assertEqual([row[0] for row in server.observed], ["GET", "GET"])

    def test_catalogue_preparation_and_dispatch_cross_the_real_child(self):
        with openrouter_like_server() as server:
            ctx = context()
            models = resolve_account_catalog(
                SimpleNamespace(
                    schema_id="model.provider_account_catalog.query.v1", max_models=256
                ),
                ctx,
            )
            core = SimpleNamespace(payload=vision_request())
            prepared = runtime.prepare_model_request(core, ctx)
            custody = NativeModelRequestCustody(prepared)
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = Mock(side_effect=custody.consume)
            result = runtime.handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual([row["model_id"] for row in models["models"]], [MODEL])
        self.assertEqual(result["output"], [{"type": "text", "text": "fixture answer"}])
        self.assertEqual(
            [row[:2] for row in server.observed],
            [
                ("GET", "/api/v1/models/user?limit=256"),
                ("GET", "/api/v1/model/" + MODEL),
                ("GET", "/api/v1/model/" + MODEL),
                ("POST", "/api/v1/chat/completions"),
            ],
        )
        for _, _, headers, _ in server.observed:
            self.assertEqual(headers["authorization"], "Bearer " + KEY)
            for name in ATTRIBUTION_HEADERS:
                self.assertNotIn(name, headers)
        sent = server.observed[-1][3]
        self.assertEqual(sent, json.loads(native_request_bytes(prepared.native_request)))
        self.assertEqual(sent["model"], MODEL)
        self.assertEqual(sent["provider"], {"data_collection": "deny", "zdr": True})
        self.assertEqual(sent["plugins"], [{"id": "context-compression", "enabled": False}])
        image = core.payload["input"][1]
        self.assertEqual(
            sent["messages"][0]["content"][1]["image_url"]["url"],
            "data:image/png;base64," + image["data"],
        )
        self.assertNotIn(KEY, repr((models, result)))
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )

    def test_revoked_key_fails_typed_after_one_request_without_retry(self):
        with openrouter_like_server() as server:
            ctx = context()
            ctx.require_default_connection.return_value.require_secret.return_value.reveal = (
                lambda: "synthetic-revoked-key"
            )
            result = runtime.handle_model_infer(SimpleNamespace(payload=vision_request()), ctx)
        self.assertEqual(result.code.value, "authentication_failed")
        self.assertEqual(len(server.observed), 1)
        self.assertNotIn("synthetic-revoked-key", repr(result))


if __name__ == "__main__":
    unittest.main()
