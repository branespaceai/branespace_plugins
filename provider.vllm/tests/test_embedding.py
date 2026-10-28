import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.models.embed_v1 import (
    ModelEmbeddingRequest,
    ModelEmbeddingVectorSpace,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

from vllm_provider import embedding
from vllm_provider.api import EMBEDDING_PROVIDER_ID, PLUGIN_ID, VllmProviderError

MODEL = "custom/embedding"


def settings(revision="deployment-1", dimensions=3, port=8000):
    return {
        "embedding_base_url": f"http://127.0.0.1:{port}",
        "embedding_models": json.dumps({MODEL: {"revision": revision, "dimensions": dimensions}}),
    }


def request():
    return ModelEmbeddingRequest.from_payload(
        {
            "schema_version": 1,
            "input": [{"type": "text", "text": "first"}, {"type": "text", "text": "second"}],
            "purpose": "retrieval_query",
            "model": {"requested_model_id": MODEL},
        }
    )


def space(config):
    return ModelEmbeddingVectorSpace.from_resolved_target(
        provider_id=EMBEDDING_PROVIDER_ID,
        provider_plugin_id=PLUGIN_ID,
        provider_artifact_digest="sha256:" + "1" * 64,
        model_id=MODEL,
        resolved_target=embedding.resolved_target(config, MODEL),
    )


class EmbeddingTests(unittest.TestCase):
    def test_no_config_means_no_guessed_embedding_targets(self):
        ctx = SimpleNamespace(require_bound_connection_settings=lambda: {})
        options = embedding.resolve_embedding_options(
            SimpleNamespace(requested_model_id=None, max_options=256), ctx
        )
        self.assertEqual(options["options"], ())

    def test_revision_dimensions_and_endpoint_are_part_of_exact_space(self):
        original = space(settings())
        for config in (
            settings(revision="deployment-2"),
            settings(dimensions=4),
            settings(port=8001),
        ):
            with self.subTest(config=config):
                self.assertNotEqual(original.digest, space(config).digest)
                with self.assertRaises(VllmProviderError):
                    embedding.bound_vector_space(
                        SimpleNamespace(
                            operation_binding_context=SimpleNamespace(vector_space=original)
                        ),
                        config,
                        MODEL,
                    )

    def test_vectors_are_index_ordered_normalized_and_validated(self):
        raw = {
            "model": MODEL,
            "data": [{"index": 1, "embedding": [0, 5, 0]}, {"index": 0, "embedding": [3, 0, 4]}],
        }
        result = embedding.translate_response(raw, request(), space(settings()))
        from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingResponse

        vectors = ModelEmbeddingResponse.from_payload(result).float_vectors
        self.assertAlmostEqual(vectors[0][0], 0.6)
        self.assertAlmostEqual(vectors[0][2], 0.8)
        self.assertEqual(vectors[1], (0, 1, 0))

    def test_malformed_or_wrong_model_embeddings_never_succeed(self):
        for raw in (
            {"model": "other", "data": []},
            {
                "model": MODEL,
                "data": [
                    {"index": 0, "embedding": [0, 0, 0]},
                    {"index": 1, "embedding": [1, 0, 0]},
                ],
            },
            {
                "model": MODEL,
                "data": [
                    {"index": 0, "embedding": [1, 0, 0]},
                    {"index": 0, "embedding": [1, 0, 0]},
                ],
            },
        ):
            with self.assertRaises(VllmProviderError):
                embedding.translate_response(raw, request(), space(settings()))

    def test_binding_rejects_changed_settings_before_model_or_embedding_network(self):
        original = settings()
        ctx = SimpleNamespace(
            require_default_connection=Mock(
                return_value=SimpleNamespace(settings=settings(revision="changed"))
            ),
            operation_binding_context=SimpleNamespace(vector_space=space(original)),
        )
        with (
            patch.object(embedding, "model_cards") as models,
            patch.object(embedding, "request_json") as send,
        ):
            result = embedding.handle_model_embed(SimpleNamespace(payload=request().payload), ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        models.assert_not_called()
        send.assert_not_called()
