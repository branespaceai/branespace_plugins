"""Composed rehearsal: preparation, custody and dispatch through the real child.

A loopback peer stands in for Groq's documented shapes; nothing contacts Groq.
"""

import json
import threading
import unittest
from contextlib import contextmanager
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
    VISION_MODEL,
    artifact,
    card,
    connection,
    loopback_groq,
    models,
    request,
    response,
    tool_call,
    tool_request,
)

from groq_provider.catalog import resolve_account_catalog
from groq_provider.runtime import handle_model_infer, prepare_model_request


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
        if self.headers.get("Authorization") != "Bearer " + PRIVATE:
            self.reply(
                401, {"error": {"message": "Invalid API Key", "type": "invalid_request_error"}}
            )
        elif (self.command, self.path) == ("GET", "/openai/v1/models"):
            self.reply(
                200, models(card(VISION_MODEL), card(TOOL_MODEL, max_completion_tokens=32768))
            )
        elif (self.command, self.path) == ("POST", "/openai/v1/chat/completions"):
            answer = self.server.answers.pop(0)
            self.reply(*(answer if type(answer) is tuple else (200, answer)))
        else:
            self.reply(
                404, {"error": {"message": "Unknown request URL", "type": "invalid_request_error"}}
            )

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
def groq_peer(*answers):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.observed, server.answers = [], list(answers)
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.02), daemon=True)
    thread.start()
    root = f"http://127.0.0.1:{server.server_address[1]}/openai/v1"
    try:
        with loopback_groq(root + "/chat/completions", root + "/models"):
            yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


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
        with groq_peer(response("fixture answer", model=VISION_MODEL)) as server:
            core, ctx, prepared, custody = invocation(payload)
            self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
            self.assertEqual(prepared.facts.context_window_tokens, 131072)
            result = handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(result["output"], [{"type": "text", "text": "fixture answer"}])
        self.assertEqual(
            [row[:2] for row in server.observed],
            [("GET", "/openai/v1/models"), ("POST", "/openai/v1/chat/completions")],
        )
        self.assertTrue(all(row[2] == "Bearer " + PRIVATE for row in server.observed))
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
        answer = response(None, "tool_calls", model=TOOL_MODEL, tool_calls=[tool_call()])
        with groq_peer(answer) as server:
            core, ctx, prepared, custody = invocation(tool_request())
            self.assertEqual(prepared.facts.output_token_limit, 32768)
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
        self.assertEqual(
            [row["model_id"] for row in listed["models"]], sorted([VISION_MODEL, TOOL_MODEL])
        )
        self.assertEqual(len(server.observed), 3)

    def test_groq_refusing_an_invalid_tool_call_is_repairable_and_sent_once(self):
        failed = "<function=tool_0001>{private failed generation"
        refusal = {
            "message": "Failed to call a function. See 'failed_generation' for details.",
            "type": "invalid_request_error",
            "code": "tool_use_failed",
            "failed_generation": failed,
        }
        with groq_peer((400, {"error": refusal})) as server:
            core, ctx, _, custody = invocation(tool_request())
            result = handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(
            (result["response_kind"], result["malformed_reason"]),
            ("malformed_proposal", "proposal_malformed"),
        )
        self.assertEqual(
            [row[:2] for row in server.observed],
            [("GET", "/openai/v1/models"), ("POST", "/openai/v1/chat/completions")],
        )
        self.assertNotIn("private failed generation", repr(result))
        ctx.record_native_stats.assert_not_called()

    def test_nonstatic_model_dispatches_only_the_selected_function(self):
        reply = response(None, "tool_calls", model=VISION_MODEL, tool_calls=[tool_call()])
        with groq_peer(reply) as server:
            core, ctx, prepared, custody = invocation(tool_request(model=VISION_MODEL))
            result = handle_model_infer(core, ctx)
            custody.require_consumed()
        self.assertEqual(
            [row[:2] for row in server.observed],
            [("GET", "/openai/v1/models"), ("POST", "/openai/v1/chat/completions")],
        )
        sent = server.observed[-1][3]
        self.assertEqual(sent, json.loads(native_request_bytes(prepared.native_request)))
        self.assertEqual(sent["model"], VISION_MODEL)
        self.assertEqual(
            [(tool["type"], tool["function"]["name"]) for tool in sent["tools"]],
            [("function", "tool_0001")],
        )
        self.assertEqual(result["response_kind"], "tool_proposal")
        self.assertEqual(json.loads(result["proposal"]["arguments_json"]), {"count": 2})

    def test_rejected_key_is_a_closed_failure_without_a_second_request(self):
        with groq_peer() as server:
            conn = connection()
            conn.require_secret.return_value = SimpleNamespace(reveal=lambda: "wrong-synthetic-key")
            ctx = SimpleNamespace(
                require_default_connection=lambda _: conn, record_native_stats=Mock()
            )
            result = handle_model_infer(SimpleNamespace(payload=request()), ctx)
        self.assertEqual(result.code.value, "authentication_failed")
        self.assertEqual(len(server.observed), 1)
        self.assertNotIn("Invalid API Key", repr(result))


if __name__ == "__main__":
    unittest.main()
