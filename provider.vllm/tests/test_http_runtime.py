"""Composed provider/transport rehearsal with two disposable local deployments."""

import json
import threading
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import Mock

from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingResponse
from branespace.plugin_api.model_context import TokenCountKind, native_request_bytes
from test_embedding import MODEL as EMBEDDING_MODEL
from test_embedding import request as embedding_request
from test_embedding import space
from test_protocol import MODEL, artifact, request

from vllm_provider.context import prepare_model_request
from vllm_provider.embedding import handle_model_embed
from vllm_provider.runtime import handle_model_infer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.respond()

    def do_POST(self):
        self.respond()

    def respond(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        body = json.loads(raw) if raw else None
        authorization = self.headers.get("Authorization")
        self.server.observed.append((self.path, authorization, body))
        if authorization != "Bearer " + self.server.role + "-synthetic-key":
            self.send_error(401)
            return
        model = EMBEDDING_MODEL if self.server.role == "embedding" else MODEL
        if self.path == "/v1/models":
            value = {
                "data": [
                    {"id": name, "root": "/models/" + self.server.role, "max_model_len": 65536}
                    for name in ("canonical-" + self.server.role, model)
                ]
            }
        elif self.path == "/tokenize" and self.server.role == "inference":
            value = {"count": 57, "max_model_len": 65536, "tokens": [1] * 57}
        elif self.path == "/v1/chat/completions" and self.server.role == "inference":
            value = {
                "model": "canonical-inference",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "fixture answer"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 57, "completion_tokens": 2},
            }
        elif self.path == "/v1/embeddings" and self.server.role == "embedding":
            value = {
                "model": "canonical-embedding",
                "data": [
                    {"index": index, "embedding": [3, 0, 4]} for index in range(len(body["input"]))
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
def deployment(role):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.role, server.observed = role, []
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.02), daemon=True)
    thread.start()
    try:
        yield server, f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


class HttpRuntimeTests(unittest.TestCase):
    def test_preparation_dispatch_and_embedding_use_separate_scoped_endpoints(self):
        with (
            deployment("inference") as (inference, url),
            deployment("embedding") as (pooling, embedding_url),
        ):
            settings = {
                "base_url": url,
                "authentication_required": True,
                "embedding_base_url": embedding_url,
                "embedding_authentication_required": True,
                "embedding_models": json.dumps(
                    {EMBEDDING_MODEL: {"revision": "fixture-deployment-1", "dimensions": 3}}
                ),
            }

            def secret(name):
                key = {
                    "api_key": "inference-synthetic-key",
                    "embedding_api_key": "embedding-synthetic-key",
                }[name]
                return SimpleNamespace(reveal=lambda: key)

            connection = SimpleNamespace(settings=settings, require_secret=Mock(side_effect=secret))
            ctx = SimpleNamespace(
                require_default_connection=lambda _: connection, record_native_stats=Mock()
            )
            core = SimpleNamespace(payload=request())
            prepared = prepare_model_request(core, ctx)
            self.assertEqual(prepared.facts.context_window_tokens, 65536)
            self.assertEqual(prepared.measurement.kind, TokenCountKind.MEASURED)
            ctx.model_request_prepared = True

            def consume(payload, *, model_revision=None):
                prepared.require_core_request(payload)
                return json.loads(native_request_bytes(prepared.native_request))

            ctx.consume_prepared_model_request = Mock(side_effect=consume)
            result = handle_model_infer(core, ctx)
            self.assertEqual(result["output"][0]["text"], "fixture answer")
            ctx.consume_prepared_model_request.assert_called_once()
            self.assertEqual(
                inference.observed[-1][2], json.loads(native_request_bytes(prepared.native_request))
            )
            self.assertEqual(inference.observed[-1][2]["model"], MODEL)
            ctx.operation_binding_context = SimpleNamespace(vector_space=space(settings))
            embedded = handle_model_embed(SimpleNamespace(payload=embedding_request().payload), ctx)
            vectors = ModelEmbeddingResponse.from_payload(embedded).float_vectors
            self.assertEqual(len(vectors), 2)
            self.assertAlmostEqual(vectors[0][0], 0.6)
            self.assertEqual(pooling.observed[-1][0], "/v1/embeddings")
            self.assertNotIn("truncate_prompt_tokens", pooling.observed[-1][2])
            self.assertTrue(
                all(row[1] == "Bearer inference-synthetic-key" for row in inference.observed)
            )
            self.assertTrue(
                all(row[1] == "Bearer embedding-synthetic-key" for row in pooling.observed)
            )
            self.assertEqual(
                connection.require_secret.call_args_list[-1].args, ("embedding_api_key",)
            )

    def test_image_bytes_survive_counting_and_real_dispatch_unchanged(self):
        with deployment("inference") as (server, url):
            connection = SimpleNamespace(
                settings={"base_url": url, "authentication_required": True},
                require_secret=lambda _: SimpleNamespace(reveal=lambda: "inference-synthetic-key"),
            )
            ctx = SimpleNamespace(
                require_default_connection=lambda _: connection, record_native_stats=Mock()
            )
            payload = request()
            image = artifact()
            payload["input"].append(image)
            core = SimpleNamespace(payload=payload)
            prepared = prepare_model_request(core, ctx)
            self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = lambda *_args, **_kwargs: json.loads(
                native_request_bytes(prepared.native_request)
            )
            result = handle_model_infer(core, ctx)
            self.assertEqual(result["output"][0]["text"], "fixture answer")
            counting = next(row[2] for row in server.observed if row[0] == "/tokenize")
            actual = server.observed[-1][2]
            self.assertEqual(counting["messages"], actual["messages"])
            self.assertEqual(
                actual["messages"][0]["content"][-1]["image_url"]["url"],
                "data:image/png;base64," + image["data"],
            )
