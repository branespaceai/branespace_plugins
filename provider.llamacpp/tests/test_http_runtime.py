"""Composed provider and transport rehearsal against disposable llama-server-shaped servers."""

import json
import threading
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import Mock

from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingResponse
from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import EMBEDDING_MODEL, MODEL, artifact, card, models, props, request
from test_embedding import request as embedding_request
from test_embedding import space
from tool_fixtures import ALIAS, native_call, tool_request

from llamacpp_provider.context import prepare_model_request
from llamacpp_provider.embedding import handle_model_embed
from llamacpp_provider.runtime import handle_model_infer

TOKEN = "synthetic-token"
EMBEDDING_TOKEN = "synthetic-embedding-token"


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
        if authorization != "Bearer " + self.server.token:
            self.send_error(401)
            return
        route = (self.command, self.path)
        if route == ("GET", "/v1/models"):
            value = self.server.models
        elif route == ("GET", "/props"):
            value = self.server.props
        elif route == ("POST", "/v1/chat/completions"):
            value = {
                "id": "chatcmpl-fixture",
                "object": "chat.completion",
                "created": 1735142223,
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "fixture answer"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 57, "completion_tokens": 2, "total_tokens": 59},
                "timings": {"cache_n": 0, "prompt_n": 57, "predicted_n": 2},
            }
            if self.server.reply_with_tool:
                value["choices"][0].update(
                    message={"role": "assistant", "content": None, "tool_calls": [native_call()]},
                    finish_reason="tool_calls",
                )
        elif route == ("POST", "/v1/embeddings"):
            value = {
                "object": "list",
                "model": body["model"],
                "data": [
                    {"object": "embedding", "index": index, "embedding": [3, 0, 4]}
                    for index in range(len(body["input"]))
                ],
                "usage": {"prompt_tokens": 2, "total_tokens": 2},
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
def llama_server(served=None, *, token=TOKEN):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.observed, server.token = [], token
    server.models, server.props = served or models(), props()
    server.reply_with_tool = False
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.02), daemon=True)
    thread.start()
    try:
        yield server, f"http://localhost:{server.server_address[1]}/v1"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def context_for(url, token=TOKEN, **extra):
    settings = {"base_url": url, "authentication_required": True} | extra
    secrets = {"api_key": token, "embedding_api_key": EMBEDDING_TOKEN}
    connection = SimpleNamespace(
        settings=settings,
        require_secret=Mock(side_effect=lambda name: SimpleNamespace(reveal=lambda: secrets[name])),
    )
    return SimpleNamespace(
        require_default_connection=lambda _: connection, record_native_stats=Mock()
    ), connection


def prepared_dispatch(ctx, prepared):
    ctx.model_request_prepared = True

    def consume(payload, *, model_revision=None):
        prepared.require_core_request(payload)
        return json.loads(native_request_bytes(prepared.native_request))

    ctx.consume_prepared_model_request = Mock(side_effect=consume)


class HttpRuntimeTests(unittest.TestCase):
    def test_served_tool_model_receives_only_the_prepared_native_request(self):
        with llama_server() as (server, url):
            server.reply_with_tool = True
            ctx, _ = context_for(url)
            core = SimpleNamespace(payload=tool_request(4))
            prepared = prepare_model_request(core, ctx)
            prepared_dispatch(ctx, prepared)
            result = handle_model_infer(core, ctx)
            ctx.consume_prepared_model_request.assert_called_once()
        self.assertEqual(
            [row[:2] for row in server.observed],
            [
                ("GET", "/v1/models"),
                ("GET", "/props"),
                ("GET", "/v1/models"),
                ("GET", "/props"),
                ("POST", "/v1/chat/completions"),
            ],
        )
        sent = server.observed[-1][3]
        self.assertEqual(sent, json.loads(native_request_bytes(prepared.native_request)))
        self.assertEqual(sent["tools"][-1]["function"]["name"], ALIAS)
        self.assertEqual(
            result,
            {
                "schema_version": 2,
                "response_kind": "tool_proposal",
                "proposal": {"tool_alias": ALIAS, "arguments_json": '{"count":2}'},
            },
        )

    def test_model_replaced_after_preparation_gets_no_content(self):
        with llama_server() as (server, url):
            ctx, _ = context_for(url)
            core = SimpleNamespace(payload=request())
            prepared = prepare_model_request(core, ctx)
            prepared_dispatch(ctx, prepared)
            server.models = models(card("restarted-with-another-model"))
            result = handle_model_infer(core, ctx)
        self.assertEqual(result.code.value, "resource_unavailable")
        self.assertNotIn("POST", [row[0] for row in server.observed])

    def test_chat_and_embeddings_use_their_own_scoped_local_servers(self):
        with (
            llama_server() as (server, url),
            llama_server(models(card(EMBEDDING_MODEL)), token=EMBEDDING_TOKEN) as (
                embedder,
                embedding_url,
            ),
        ):
            configuration = json.dumps(
                {EMBEDDING_MODEL: {"revision": "fixture-local-1", "dimensions": 3}}
            )
            ctx, connection = context_for(
                url,
                embedding_base_url=embedding_url,
                embedding_authentication_required=True,
                embedding_models=configuration,
            )
            core = SimpleNamespace(payload=request())
            prepared = prepare_model_request(core, ctx)
            self.assertEqual(prepared.facts.runtime_context_tokens, 8192)
            self.assertEqual(prepared.facts.context_window_tokens, 32768)
            self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
            prepared_dispatch(ctx, prepared)
            result = handle_model_infer(core, ctx)
            self.assertEqual(result["output"][0]["text"], "fixture answer")
            ctx.consume_prepared_model_request.assert_called_once()
            ctx.record_native_stats.assert_called_once_with(
                {"ai.tokens.input": 57, "ai.tokens.output": 2}
            )
            chat = server.observed[-1]
            self.assertEqual(chat[:2], ("POST", "/v1/chat/completions"))
            self.assertEqual(chat[3], json.loads(native_request_bytes(prepared.native_request)))
            self.assertEqual(chat[3]["model"], MODEL)
            ctx.operation_binding_context = SimpleNamespace(vector_space=space(connection.settings))
            embedded = handle_model_embed(SimpleNamespace(payload=embedding_request().payload), ctx)
            vectors = ModelEmbeddingResponse.from_payload(embedded).float_vectors
            self.assertEqual(len(vectors), 2)
            self.assertAlmostEqual(vectors[0][0], 0.6)
        self.assertEqual(
            [row[:2] for row in server.observed],
            [
                ("GET", "/v1/models"),
                ("GET", "/props"),
                ("GET", "/v1/models"),
                ("GET", "/props"),
                ("POST", "/v1/chat/completions"),
            ],
        )
        self.assertEqual(
            [row[:2] for row in embedder.observed],
            [("GET", "/v1/models"), ("POST", "/v1/embeddings")],
        )
        self.assertTrue(all(row[2] == "Bearer " + TOKEN for row in server.observed))
        self.assertTrue(all(row[2] == "Bearer " + EMBEDDING_TOKEN for row in embedder.observed))
        self.assertEqual(
            embedder.observed[-1][3],
            {"model": EMBEDDING_MODEL, "input": ["first", "second"], "encoding_format": "float"},
        )

    def test_image_bytes_survive_estimation_and_real_dispatch_unchanged(self):
        with llama_server() as (server, url):
            ctx, _ = context_for(url)
            payload = request()
            image = artifact()
            payload["input"].append(image)
            core = SimpleNamespace(payload=payload)
            prepared = prepare_model_request(core, ctx)
            self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
            prepared_dispatch(ctx, prepared)
            result = handle_model_infer(core, ctx)
            self.assertEqual(result["output"][0]["text"], "fixture answer")
            actual = server.observed[-1][3]
        self.assertEqual(
            actual["messages"][0]["content"][-1]["image_url"]["url"],
            "data:image/png;base64," + image["data"],
        )

    def test_router_servers_never_reach_a_content_endpoint(self):
        routed = models(
            card() | {"status": {"value": "unloaded"}},
            card(EMBEDDING_MODEL) | {"status": {"value": "loaded"}},
        )
        with (
            llama_server(routed) as (server, url),
            llama_server(routed, token=EMBEDDING_TOKEN) as (embedder, embedding_url),
        ):
            configuration = json.dumps({EMBEDDING_MODEL: {"revision": "local-1", "dimensions": 3}})
            ctx, connection = context_for(
                url,
                embedding_base_url=embedding_url,
                embedding_authentication_required=True,
                embedding_models=configuration,
            )
            inferred = handle_model_infer(SimpleNamespace(payload=request()), ctx)
            ctx.operation_binding_context = SimpleNamespace(vector_space=space(connection.settings))
            embedded = handle_model_embed(SimpleNamespace(payload=embedding_request().payload), ctx)
        for result in (inferred, embedded):
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, "resource_unavailable")
        self.assertEqual([row[:2] for row in server.observed], [("GET", "/v1/models")])
        self.assertEqual([row[:2] for row in embedder.observed], [("GET", "/v1/models")])

    def test_rejected_key_is_an_authentication_failure_without_content(self):
        with llama_server() as (server, url):
            ctx, _ = context_for(url, token="wrong-synthetic-token")
            result = handle_model_infer(SimpleNamespace(payload=request()), ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(result.code.value, "authentication_failed")
        self.assertEqual([row[:2] for row in server.observed], [("GET", "/v1/models")])
        self.assertNotIn("wrong-synthetic-token", str(result))

    def test_stopped_server_is_provider_unavailable(self):
        with llama_server() as (_, url):
            pass
        ctx, _ = context_for(url)
        result = handle_model_infer(SimpleNamespace(payload=request()), ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(result.code.value, "provider_unavailable")


if __name__ == "__main__":
    unittest.main()
