"""Composed provider/transport rehearsal against a disposable LM Studio-shaped server."""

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
from fixtures import EMBEDDING_MODEL, MODEL, artifact, catalog, embedder, llm, request
from test_embedding import request as embedding_request
from test_embedding import space
from tool_fixtures import ALIAS, native_call, tool_request

from lmstudio_provider.context import prepare_model_request
from lmstudio_provider.embedding import handle_model_embed
from lmstudio_provider.runtime import handle_model_infer

TOKEN = "synthetic-token"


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
        if authorization != "Bearer " + TOKEN:
            self.send_error(401)
            return
        route = (self.command, self.path)
        if route == ("GET", "/api/v1/models"):
            value = self.server.models
        elif route == ("POST", "/v1/chat/completions"):
            value = {
                "id": "chatcmpl-fixture",
                "object": "chat.completion",
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "fixture answer"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 57, "completion_tokens": 2, "total_tokens": 59},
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
def lmstudio(models=None):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.observed, server.models = [], models or catalog()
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
    connection = SimpleNamespace(
        settings=settings,
        require_secret=Mock(return_value=SimpleNamespace(reveal=lambda: token)),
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
    def test_loaded_tool_model_receives_only_the_prepared_native_request(self):
        with lmstudio() as (server, url):
            server.reply_with_tool = True
            ctx, _ = context_for(url)
            core = SimpleNamespace(payload=tool_request(4))
            prepared = prepare_model_request(core, ctx)
            prepared_dispatch(ctx, prepared)
            result = handle_model_infer(core, ctx)
            ctx.consume_prepared_model_request.assert_called_once()
        self.assertEqual([row[0] for row in server.observed], ["GET", "GET", "POST"])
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

    def test_model_losing_tool_support_after_preparation_gets_no_content(self):
        with lmstudio() as (server, url):
            ctx, _ = context_for(url)
            core = SimpleNamespace(payload=tool_request())
            prepared = prepare_model_request(core, ctx)
            prepared_dispatch(ctx, prepared)
            server.models["models"][0]["capabilities"]["trained_for_tool_use"] = False
            result = handle_model_infer(core, ctx)
        self.assertEqual(result.code.value, "resource_unavailable")
        self.assertEqual([row[0] for row in server.observed], ["GET", "GET"])

    def test_preparation_dispatch_and_embedding_use_one_scoped_local_server(self):
        with lmstudio() as (server, url):
            configuration = json.dumps(
                {EMBEDDING_MODEL: {"revision": "fixture-local-1", "dimensions": 3}}
            )
            ctx, connection = context_for(url, embedding_models=configuration)
            core = SimpleNamespace(payload=request())
            prepared = prepare_model_request(core, ctx)
            self.assertEqual(prepared.facts.runtime_context_tokens, 8192)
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
        routes = [row[:2] for row in server.observed]
        self.assertEqual(
            routes,
            [
                ("GET", "/api/v1/models"),
                ("GET", "/api/v1/models"),
                ("POST", "/v1/chat/completions"),
                ("GET", "/api/v1/models"),
                ("POST", "/v1/embeddings"),
            ],
        )
        self.assertTrue(all(row[2] == "Bearer " + TOKEN for row in server.observed))
        self.assertTrue(all("ttl" not in (row[3] or {}) for row in server.observed))
        self.assertTrue(
            all(call.args == ("api_key",) for call in connection.require_secret.call_args_list)
        )

    def test_image_bytes_survive_estimation_and_real_dispatch_unchanged(self):
        with lmstudio() as (server, url):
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

    def test_unloaded_models_never_reach_a_content_endpoint(self):
        models = {"models": [llm(instances=()), embedder(instances=())]}
        with lmstudio(models) as (server, url):
            configuration = json.dumps({EMBEDDING_MODEL: {"revision": "local-1", "dimensions": 3}})
            ctx, connection = context_for(url, embedding_models=configuration)
            inferred = handle_model_infer(SimpleNamespace(payload=request()), ctx)
            ctx.operation_binding_context = SimpleNamespace(vector_space=space(connection.settings))
            embedded = handle_model_embed(SimpleNamespace(payload=embedding_request().payload), ctx)
        for result in (inferred, embedded):
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(result.code.value, "resource_unavailable")
        self.assertEqual({row[:2] for row in server.observed}, {("GET", "/api/v1/models")})

    def test_rejected_token_is_an_authentication_failure_without_content(self):
        with lmstudio() as (server, url):
            ctx, _ = context_for(url, token="wrong-synthetic-token")
            result = handle_model_infer(SimpleNamespace(payload=request()), ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(result.code.value, "authentication_failed")
        self.assertEqual([row[:2] for row in server.observed], [("GET", "/api/v1/models")])
        self.assertNotIn("wrong-synthetic-token", str(result))
