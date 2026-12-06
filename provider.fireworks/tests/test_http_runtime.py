"""Composed rehearsal: preparation, custody and dispatch through the real child.

A loopback peer stands in for Fireworks' documented shapes; nothing contacts Fireworks.
"""

import io
import json
import logging
import threading
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import Mock

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from fixtures import (
    PRIVATE,
    TOOL_MODEL,
    USER_AGENT,
    VISION_MODEL,
    artifact,
    card,
    connection,
    loopback_fireworks,
    models,
    request,
    response,
    tool_call,
    tool_request,
)

from fireworks_provider.catalog import resolve_account_catalog
from fireworks_provider.runtime import handle_model_infer, prepare_model_request
from fireworks_provider.transport import FireworksHttpTransportError

CHAT_PATH = "/inference/v1/chat/completions"
CATALOG_PATH = "/v1/accounts/fireworks/models?filter=supports_serverless%3Dtrue&pageSize=200"
# Captured 2026-12-05: Fireworks' reply to a request without an API key.
UNAUTHORIZED = {
    "error": {
        "message": "You must provide an API key. See "
        "https://docs.fireworks.ai/api-reference/introduction#authentication "
        "for more information.",
        "param": None,
        "code": "UNAUTHORIZED",
        "type": "error",
    },
    "request_id": "00000000-0000-4000-8000-000000000000",
}
CARDS = {
    VISION_MODEL: card(VISION_MODEL),
    TOOL_MODEL: card(TOOL_MODEL, contextLength=1048575),
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def respond(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        body = json.loads(raw) if raw else None
        self.server.observed.append(
            (self.command, self.path, self.headers.get("Authorization"), body)
        )
        self.server.agents.append(self.headers.get("User-Agent"))
        model = self.path.removeprefix("/v1/")
        if self.headers.get("Authorization") != "Bearer " + PRIVATE:
            self.reply(401, UNAUTHORIZED)
        elif (self.command, self.path) == ("GET", CATALOG_PATH):
            self.reply(200, models(*CARDS.values(), nextPageToken="next-page"))
        elif self.command == "GET" and model in CARDS:
            self.reply(200, CARDS[model])
        elif (self.command, self.path) == ("POST", CHAT_PATH):
            answer = self.server.answers.pop(0)
            self.reply(*(answer if type(answer) is tuple else (200, answer)))
        else:
            self.reply(404, {"error": {"message": "Model not found", "code": "NOT_FOUND"}})

    def reply(self, status, value):
        encoded = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def log_message(self, format, *args):
        del format, args


@contextmanager
def fireworks_peer(*answers):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.observed, server.answers, server.agents = [], list(answers), []
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.02), daemon=True)
    thread.start()
    try:
        with loopback_fireworks(f"http://127.0.0.1:{server.server_address[1]}"):
            yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class RecordedLogs(logging.Handler):
    def __init__(self):
        super().__init__(logging.NOTSET)
        self.lines = []

    def emit(self, record):
        self.lines.append(self.format(record))


@contextmanager
def everything_written():
    """Every logger open at DEBUG into one handler, plus both standard streams."""
    root, handler = logging.getLogger(), RecordedLogs()
    level, streams = root.level, (io.StringIO(), io.StringIO())
    root.addHandler(handler)
    root.setLevel(logging.DEBUG)
    try:
        with redirect_stdout(streams[0]), redirect_stderr(streams[1]):
            yield lambda: "\n".join([*handler.lines, *(stream.getvalue() for stream in streams)])
    finally:
        root.removeHandler(handler)
        root.setLevel(level)


def invocation(payload):
    conn = connection()
    ctx = SimpleNamespace(
        require_default_connection=lambda _: conn,
        require_bound_connection=lambda: conn,
        record_native_stats=Mock(),
    )
    core = SimpleNamespace(payload=payload)
    prepared = prepare_model_request(core, ctx)
    custody = NativeModelRequestCustody(prepared)
    ctx.model_request_prepared = True
    ctx.consume_prepared_model_request = custody.consume
    return core, ctx, prepared, custody


class HttpRuntimeTests(unittest.TestCase):
    def test_vision_request_is_measured_dispatched_once_and_bytes_survive(self):
        payload = request(model=VISION_MODEL)
        image = artifact()
        payload["input"].append(image)
        with fireworks_peer(response("fixture answer", model=VISION_MODEL)) as server:
            core, ctx, prepared, custody = invocation(payload)
            self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
            self.assertEqual(prepared.facts.context_window_tokens, 262144)
            result = handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(result["output"], [{"type": "text", "text": "fixture answer"}])
        self.assertEqual(
            [row[:2] for row in server.observed],
            [("GET", "/v1/" + VISION_MODEL), ("POST", CHAT_PATH)],
        )
        self.assertTrue(all(row[2] == "Bearer " + PRIVATE for row in server.observed))
        # The fixed product agent reaches the peer; Python's default never does.
        self.assertEqual(server.agents, [USER_AGENT, USER_AGENT])
        sent = server.observed[-1][3]
        self.assertEqual(sent, json.loads(native_request_bytes(prepared.native_request)))
        self.assertEqual(
            sent["messages"][0]["content"][-1]["image_url"]["url"],
            "data:image/png;base64," + image["data"],
        )
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )

    def test_tool_round_trip_and_catalog_use_the_same_scoped_connection(self):
        # Fireworks' Nexus docs show a short model name in the reply's model field.
        answer = response(None, "tool_calls", model="glm-5p3", tool_calls=[tool_call()])
        with fireworks_peer(answer) as server:
            core, ctx, prepared, custody = invocation(tool_request())
            self.assertEqual(prepared.facts.context_window_tokens, 1048575)
            self.assertIsNone(prepared.facts.output_token_limit)
            result = handle_model_infer(core, ctx)
            custody.require_consumed()
            listed = resolve_account_catalog(
                SimpleNamespace(
                    schema_id="model.provider_account_catalog.query.v1", max_models=256
                ),
                ctx,
            )
        self.assertEqual(result["response_kind"], "tool_proposal")
        sent = server.observed[1][3]
        self.assertEqual(sent["tools"][0]["function"]["name"], "tool_0001")
        self.assertIs(sent["parallel_tool_calls"], False)
        self.assertEqual(sent["messages"][-1]["role"], "user")
        self.assertEqual(
            [row["model_id"] for row in listed["models"]], sorted([VISION_MODEL, TOOL_MODEL])
        )
        self.assertEqual(
            [row[:2] for row in server.observed],
            [("GET", "/v1/" + TOOL_MODEL), ("POST", CHAT_PATH), ("GET", CATALOG_PATH)],
        )

    def test_a_refused_request_is_a_closed_failure_sent_once(self):
        refusal = {"error": {"message": "private refusal detail", "code": "INVALID_ARGUMENT"}}
        with fireworks_peer((400, refusal)) as server:
            core, ctx, _, custody = invocation(request(model=TOOL_MODEL))
            result = handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(result.code.value, "request_rejected")
        self.assertEqual(
            [row[:2] for row in server.observed],
            [("GET", "/v1/" + TOOL_MODEL), ("POST", CHAT_PATH)],
        )
        self.assertNotIn("private refusal detail", repr(result))
        ctx.record_native_stats.assert_not_called()

    def test_an_unknown_model_is_refused_at_the_card_read(self):
        model = "accounts/fireworks/models/not-on-this-peer"
        with fireworks_peer() as server, self.assertRaises(FireworksHttpTransportError) as raised:
            invocation(request(model=model))
        self.assertEqual(raised.exception.failure_code, "resource_unavailable")
        self.assertEqual([row[:2] for row in server.observed], [("GET", "/v1/" + model)])

    def test_rejected_key_is_a_closed_failure_without_a_second_request(self):
        with fireworks_peer() as server:
            conn = connection()
            conn.require_secret.return_value = SimpleNamespace(reveal=lambda: "wrong-synthetic-key")
            ctx = SimpleNamespace(
                require_default_connection=lambda _: conn, record_native_stats=Mock()
            )
            result = handle_model_infer(SimpleNamespace(payload=request(model=TOOL_MODEL)), ctx)
        self.assertEqual(result.code.value, "authentication_failed")
        # The direct call's card read is refused, so no content is ever sent.
        self.assertEqual([row[:2] for row in server.observed], [("GET", "/v1/" + TOOL_MODEL)])
        self.assertNotIn("You must provide", repr(result))

    def test_the_secret_never_reaches_a_log_or_a_standard_stream(self):
        # Prepared, refused and direct calls and the catalog run with every logger
        # open at DEBUG and both standard streams captured.
        answers = (
            response("fixture answer", model=TOOL_MODEL),
            (401, UNAUTHORIZED),
            response("fixture answer", model=TOOL_MODEL),
        )
        with everything_written() as written, fireworks_peer(*answers) as server:
            core, ctx, _, custody = invocation(request(model=TOOL_MODEL))
            self.assertEqual(handle_model_infer(core, ctx)["output"][0]["text"], "fixture answer")
            custody.require_consumed()
            core, ctx, _, custody = invocation(request(model=TOOL_MODEL))
            self.assertEqual(handle_model_infer(core, ctx).code.value, "authentication_failed")
            custody.require_consumed()
            conn = connection()
            ctx = SimpleNamespace(
                require_default_connection=lambda _: conn,
                require_bound_connection=lambda: conn,
                record_native_stats=Mock(),
            )
            result = handle_model_infer(SimpleNamespace(payload=request(model=TOOL_MODEL)), ctx)
            resolve_account_catalog(
                SimpleNamespace(
                    schema_id="model.provider_account_catalog.query.v1", max_models=256
                ),
                ctx,
            )
        self.assertEqual(result["output"], [{"type": "text", "text": "fixture answer"}])
        self.assertEqual(len(server.observed), 7)
        self.assertNotIn(PRIVATE, written())


if __name__ == "__main__":
    unittest.main()
