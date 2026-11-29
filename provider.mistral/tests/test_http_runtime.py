"""Composed provider and transport rehearsal against one disposable loopback service."""

import json
import threading
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import patch

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingResponse
from branespace.plugin_api.model_context import native_request_bytes
from fixtures import (
    CANONICAL,
    MODEL,
    PRIVATE,
    card,
    catalog,
    connection,
    context,
    exchange,
    instruction_request,
    request,
    response,
    tool_call,
)
from test_embedding import request as embedding_request
from test_embedding import space, vector

from mistral_provider import catalog as discovery
from mistral_provider import embedding, runtime, transport
from mistral_provider.context import prepare_model_request

QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def respond(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        body = json.loads(raw) if raw else None
        authorization = self.headers.get("Authorization")
        self.server.observed.append((self.command, self.path, authorization, body))
        if authorization != "Bearer " + PRIVATE:
            self.send_error(401)
            return
        if (self.command, self.path) == ("GET", "/v1/models"):
            value = catalog(
                self.server.chat_card, card("mistral-embed", aliases=(), chat=False, tools=False)
            )
        elif (self.command, self.path) == ("POST", "/v1/chat/completions") and "tools" in body:
            value = response("", "tool_calls", model=CANONICAL, tool_calls=[tool_call()])
        elif (self.command, self.path) == ("POST", "/v1/chat/completions"):
            value = response("fixture answer", model=CANONICAL)
        elif (self.command, self.path) == ("POST", "/v1/embeddings"):
            value = {
                "id": "embd-synthetic",
                "object": "list",
                "model": "mistral-embed",
                "data": [
                    {"object": "embedding", "embedding": vector(3, 0, 4), "index": index}
                    for index in range(len(body["input"]))
                ],
            }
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
def service():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.observed = []
    server.chat_card = card()
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.02), daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_address[1]}/v1"
    urls = {
        name: origin + path
        for name, path in (
            ("chat", "/chat/completions"),
            ("embeddings", "/embeddings"),
            ("models", "/models"),
        )
    }
    allowed = frozenset(urls.values())
    try:
        # The loopback origin replaces api.mistral.ai only inside this test.
        with (
            patch.object(transport, "_ALLOWED_URLS", allowed),
            patch.object(
                transport, "_HTTP_TRANSPORT_CHILD_PROGRAM", transport._child_program(allowed)
            ),
            patch.object(discovery, "MODELS_URL", urls["models"]),
            patch.object(runtime, "CHAT_URL", urls["chat"]),
            patch.object(embedding, "EMBEDDINGS_URL", urls["embeddings"]),
        ):
            yield server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class HttpRuntimeTests(unittest.TestCase):
    def test_catalog_preparation_dispatch_and_embedding_cross_the_real_child(self):
        with service() as server:
            ctx = context()
            models = discovery.resolve_account_catalog(QUERY, ctx)
            core = SimpleNamespace(payload=request())
            prepared = prepare_model_request(core, ctx)
            custody = NativeModelRequestCustody(prepared)
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = custody.consume
            result = runtime.handle_model_infer(core, ctx)
            custody.require_consumed()
            ctx.operation_binding_context = SimpleNamespace(vector_space=space())
            embedded = embedding.handle_model_embed(
                SimpleNamespace(payload=embedding_request().payload), ctx
            )
        self.assertEqual([row["model_id"] for row in models["models"]], [CANONICAL])
        self.assertEqual(prepared.facts.context_window_tokens, 262144)
        self.assertEqual(result["output"], [{"type": "text", "text": "fixture answer"}])
        vectors = ModelEmbeddingResponse.from_payload(embedded).float_vectors
        self.assertEqual(len(vectors), 2)
        self.assertAlmostEqual(vectors[0][0], 0.6)
        self.assertEqual(
            [row[:2] for row in server.observed],
            [
                ("GET", "/v1/models"),
                ("GET", "/v1/models"),
                ("GET", "/v1/models"),
                ("POST", "/v1/chat/completions"),
                ("POST", "/v1/embeddings"),
            ],
        )
        self.assertTrue(all(row[2] == "Bearer " + PRIVATE for row in server.observed))
        self.assertEqual(
            server.observed[3][3], json.loads(native_request_bytes(prepared.native_request))
        )
        self.assertEqual(server.observed[3][3]["model"], MODEL)
        self.assertEqual(
            server.observed[4][3],
            {"model": "mistral-embed", "input": ["first", "second"], "encoding_format": "float"},
        )
        self.assertNotIn(PRIVATE, repr((models, result, embedded)))
        ctx.record_native_stats.assert_called_once_with(
            {"ai.tokens.input": 12, "ai.tokens.output": 4}
        )

    def test_tool_round_crosses_the_real_child_as_one_closed_proposal(self):
        with service() as server:
            result = runtime.handle_model_infer(
                SimpleNamespace(payload=instruction_request(exchange())), context()
            )
        self.assertEqual(result["response_kind"], "tool_proposal")
        self.assertEqual(json.loads(result["proposal"]["arguments_json"]), {"count": 2})
        sent = server.observed[-1][3]
        self.assertEqual(
            [message["role"] for message in sent["messages"]],
            ["system", "user", "assistant", "tool", "user"],
        )
        self.assertIs(sent["parallel_tool_calls"], False)
        self.assertEqual(sent["tools"][0]["function"]["name"], "tool_0001")

    def test_rejected_credential_is_typed_and_never_retried(self):
        rejected = connection()
        rejected.require_secret.return_value = SimpleNamespace(reveal=lambda: "synthetic-revoked")
        with service() as server:
            result = runtime.handle_model_infer(
                SimpleNamespace(payload=request()), context(rejected)
            )
        self.assertEqual(result.code.value, "authentication_failed")
        self.assertEqual([row[:2] for row in server.observed], [("GET", "/v1/models")])

    def test_dated_model_requires_current_tool_support_at_native_dispatch(self):
        for supported in (True, False):
            with self.subTest(supported=supported), service() as server:
                core = SimpleNamespace(payload=instruction_request(model=CANONICAL))
                ctx = context()
                prepared = prepare_model_request(core, ctx)
                custody = NativeModelRequestCustody(prepared)
                ctx.model_request_prepared = True
                ctx.consume_prepared_model_request = custody.consume
                server.chat_card = card(tools=supported)
                result = runtime.handle_model_infer(core, ctx)
                custody.require_consumed()
                reads = [("GET", "/v1/models")] * 2
                if supported:
                    self.assertEqual(
                        [row[:2] for row in server.observed],
                        [*reads, ("POST", "/v1/chat/completions")],
                    )
                    sent = server.observed[-1][3]
                    self.assertEqual(
                        sent, json.loads(native_request_bytes(prepared.native_request))
                    )
                    self.assertEqual(sent["model"], CANONICAL)
                    self.assertEqual(result["response_kind"], "tool_proposal")
                    self.assertEqual(result["proposal"]["tool_alias"], "tool_0001")
                else:
                    self.assertEqual([row[:2] for row in server.observed], reads)
                    self.assertEqual(result.code.value, "resource_unavailable")


if __name__ == "__main__":
    unittest.main()
