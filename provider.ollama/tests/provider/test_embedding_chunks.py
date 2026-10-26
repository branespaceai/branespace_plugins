from __future__ import annotations

import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.models.embed_v1 import (
    ModelEmbeddingResponse,
    ModelEmbeddingVectorSpace,
)
from ollama_provider.embedding import (
    VectorPool,
    context_length,
    partition,
    preprocessing_id,
)
from ollama_provider.protocol import OllamaProviderRuntimeError
from tests.provider.support import (
    DIGEST_A,
    OLLAMA_EMBEDDING_DIMENSIONS,
    OLLAMA_EMBEDDING_MODEL_ID,
    FakeEmbeddingInvocationContext,
    FakeHTTPResponse,
    RouteOllamaHTTP,
    embedding_request,
    load_ollama_provider_module,
    show_model,
    tag_model,
    vector_space,
)


class ChunkHTTP(RouteOllamaHTTP):
    def __init__(self, limit=512, fail_at=None):
        super().__init__(
            tags_response={"models": [tag_model(OLLAMA_EMBEDDING_MODEL_ID, DIGEST_A)]},
            default_show_response=show_model(
                capabilities=["embedding"],
                dimensions=OLLAMA_EMBEDDING_DIMENSIONS,
                context_length=limit,
            ),
        )
        self.limit = limit
        self.fail_at = fail_at
        self.batches = []

    def open(self, request, *, timeout):
        import json

        if request.full_url.endswith("/embed"):
            payload = json.loads(request.data)
            self.batches.append(payload)
            if len(self.batches) == self.fail_at:
                raise TimeoutError("private input must never be exposed")
            assert payload["truncate"] is False
            assert payload["options"] == {"num_ctx": self.limit}
            vectors = []
            for text in payload["input"]:
                vector = [0.0] * OLLAMA_EMBEDDING_DIMENSIONS
                vector[1 if "TAIL" in text else 0] = 1.0
                vectors.append(vector)
            return FakeHTTPResponse({"model": OLLAMA_EMBEDDING_MODEL_ID, "embeddings": vectors})
        return super().open(request, timeout=timeout)


def context(limit):
    payload = dict(vector_space().payload)
    payload["query_preprocessing_id"] = preprocessing_id(limit)
    payload["document_preprocessing_id"] = preprocessing_id(limit)
    return FakeEmbeddingInvocationContext(
        settings={}, vector_space=ModelEmbeddingVectorSpace.from_payload(payload)
    )


class EmbeddingChunkTests(unittest.TestCase):
    def run_embedding(self, text, http, ctx=None):
        provider = load_ollama_provider_module()
        with patch("urllib.request.build_opener", return_value=http):
            return provider.handle_model_embed(
                SimpleNamespace(payload=embedding_request(*text)),
                ctx or context(http.limit),
            )

    def test_metadata_changes_budget_without_any_model_name_table(self):
        text = "hello " * 600
        small, large = ChunkHTTP(512), ChunkHTTP(8192)
        self.run_embedding((text,), small)
        self.run_embedding((text,), large)
        small_inputs = [s for batch in small.batches for s in batch["input"]]
        large_inputs = [s for batch in large.batches for s in batch["input"]]
        self.assertGreater(len(small_inputs), 1)
        self.assertEqual(large_inputs, [text])
        self.assertEqual("".join(small_inputs), text)
        self.assertNotEqual(preprocessing_id(512), preprocessing_id(8192))

    def test_unicode_boundaries_preserve_every_character_in_order(self):
        texts = ("a\u0301漢字🛰️\ufdfa \n" * 500, "second TAIL")
        chunks = partition(texts, limit=512)
        for index, text in enumerate(texts):
            parts = [chunk for chunk in chunks if chunk.input_index == index]
            self.assertEqual("".join(chunk.text for chunk in parts), text)
            self.assertTrue(all(0 < chunk.weight <= 480 for chunk in parts))
        result = ModelEmbeddingResponse.from_payload(self.run_embedding(texts, ChunkHTTP()))
        self.assertEqual(len(result.float_vectors), len(texts))

    def test_tail_contributes_and_input_order_is_preserved(self):
        text = "a" * 480 + "TAIL" * 120
        response = ModelEmbeddingResponse.from_payload(
            self.run_embedding((text, "short"), ChunkHTTP())
        )
        first, second = response.float_vectors
        self.assertAlmostEqual(first[0], 1 / math.sqrt(2), places=6)
        self.assertAlmostEqual(first[1], 1 / math.sqrt(2), places=6)
        self.assertEqual(second[0], 1.0)
        self.assertEqual(second[1], 0.0)

    def test_missing_and_malformed_context_metadata_never_guesses_a_capacity(self):
        for value in (None, True, "512", 0, 32, 2**31):
            with self.subTest(value=value), self.assertRaises(ValueError):
                context_length(
                    {"model_info": {"general.architecture": "new", "new.context_length": value}}
                )

    def test_context_drift_rejects_sealed_space_before_embedding(self):
        http = ChunkHTTP(512)
        with self.assertRaises(OllamaProviderRuntimeError):
            self.run_embedding(("private text",), http, context(8192))
        self.assertEqual(http.batches, [])

    def test_missing_capacity_is_rejected_before_disclosing_text(self):
        http = ChunkHTTP()
        info = http.default_show_response["model_info"]
        info.pop(f"{info['general.architecture']}.context_length", None)
        with self.assertRaisesRegex(OllamaProviderRuntimeError, "context metadata is unavailable"):
            self.run_embedding(("private text",), http)
        self.assertEqual(http.batches, [])

    def test_legacy_preprocessing_is_not_silently_rebound(self):
        http = ChunkHTTP()
        payload = dict(context(512).operation_binding_context.vector_space.payload)
        payload["query_preprocessing_id"] = "ollama.embedding.raw_text.v1"
        payload["document_preprocessing_id"] = "ollama.embedding.raw_text.v1"
        ctx = FakeEmbeddingInvocationContext(
            settings={}, vector_space=ModelEmbeddingVectorSpace.from_payload(payload)
        )
        with self.assertRaises(OllamaProviderRuntimeError):
            self.run_embedding(("private text",), http, ctx)
        self.assertEqual(http.batches, [])

    def test_second_batch_failure_does_not_repeat_first_or_submit_third(self):
        http = ChunkHTTP(64, fail_at=2)
        with self.assertRaisesRegex(OllamaProviderRuntimeError, "^provider timeout$"):
            self.run_embedding(("a" * 32768,), http)
        self.assertEqual(len(http.batches), 2)

    def test_revocation_between_batches_stops_before_next_native_call(self):
        http, ctx = ChunkHTTP(64), context(64)
        original = ctx.require_default_connection

        def require(connection_type):
            if len(http.batches) == 1:
                raise ValueError("authority revoked")
            return original(connection_type)

        ctx.require_default_connection = require
        with self.assertRaisesRegex(ValueError, "authority revoked"):
            self.run_embedding(("a" * 32768,), http, ctx)
        self.assertEqual(len(http.batches), 1)

    def test_one_deadline_bounds_all_batches(self):
        http = ChunkHTTP(64)
        provider = load_ollama_provider_module()
        with (
            patch("urllib.request.build_opener", return_value=http),
            patch.object(
                provider,
                "monotonic",
                side_effect=lambda: 121 if http.batches else 0,
            ),
            self.assertRaisesRegex(OllamaProviderRuntimeError, "^provider timeout$"),
        ):
            provider.handle_model_embed(
                SimpleNamespace(payload=embedding_request("a" * 32768)), context(64)
            )
        self.assertEqual(len(http.batches), 1)

    def test_undefined_pool_is_rejected_not_replaced_with_one_chunk(self):
        chunks = partition(("a" * 960,), limit=512)
        pool = VectorPool(1, 2)
        pool.add(chunks[0], (1.0, 0.0))
        pool.add(chunks[1], (-1.0, 0.0))
        with self.assertRaises(ValueError):
            pool.finish()
