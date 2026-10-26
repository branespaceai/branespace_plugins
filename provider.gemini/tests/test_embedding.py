import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.models.embed_v1 import (
    ModelEmbeddingResponse,
    ModelEmbeddingVectorSpace,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

import gemini_provider.embedding as embedding


def request(model="gemini-embedding-2", purpose="retrieval_document"):
    return SimpleNamespace(
        payload={
            "schema_version": 1,
            "input": [{"type": "text", "text": "first"}, {"type": "text", "text": "second"}],
            "purpose": purpose,
            "model": {"requested_model_id": model},
        }
    )


def context(model="gemini-embedding-2"):
    space = ModelEmbeddingVectorSpace.from_payload(
        {
            "schema_id": "model.embed.vector_space.v1",
            "provider_id": embedding.PROVIDER_ID,
            "provider_plugin_id": embedding.PLUGIN_ID,
            "provider_artifact_digest": "sha256:" + "a" * 64,
            "model_id": model,
            "encoding": "base64-f32le",
            "distance_metric": "cosine",
            **embedding.target(model),
        }
    )
    connection = SimpleNamespace(
        settings={},
        require_secret=Mock(return_value=SimpleNamespace(reveal=lambda: "synthetic-secret")),
    )
    return SimpleNamespace(
        operation_binding_context=SimpleNamespace(vector_space=space),
        require_default_connection=Mock(return_value=connection),
    )


class EmbeddingTests(unittest.TestCase):
    def test_embedding_two_never_aggregates_separate_inputs_or_silently_truncates(self):
        first = [0.0] * embedding.DIMENSIONS
        first[0] = 2.0
        second = [0.0] * embedding.DIMENSIONS
        second[1] = 3.0
        with patch.object(
            embedding,
            "request_json",
            side_effect=[{"embedding": {"values": first}}, {"embedding": {"values": second}}],
        ) as send:
            result = embedding.handle(request(), context())
        parsed = ModelEmbeddingResponse.from_payload(result)
        self.assertEqual(parsed.float_vectors[0][0], 1)
        self.assertEqual(parsed.float_vectors[1][1], 1)
        self.assertEqual(send.call_count, 2)
        self.assertEqual(
            [call.kwargs["payload"]["content"]["parts"] for call in send.call_args_list],
            [[{"text": "title: none | text: first"}], [{"text": "title: none | text: second"}]],
        )
        self.assertTrue(
            all(
                call.kwargs["payload"]["embedContentConfig"]["autoTruncate"] is False
                for call in send.call_args_list
            )
        )

    def test_retrieval_preprocessing_is_exact_and_distinct(self):
        query = embedding.native_input("gemini-embedding-2", "text", "retrieval_query")
        self.assertEqual(query["content"]["parts"][0]["text"], "task: search result | query: text")
        legacy = embedding.native_input("gemini-embedding-001", "text", "retrieval_query")
        self.assertEqual(legacy["content"]["parts"][0]["text"], "text")
        self.assertEqual(legacy["embedContentConfig"]["taskType"], "RETRIEVAL_QUERY")
        self.assertNotEqual(
            embedding.target("gemini-embedding-001"), embedding.target("gemini-embedding-2")
        )

    def test_partial_failure_returns_no_partial_vectors_and_does_not_retry(self):
        vector = [1.0] * embedding.DIMENSIONS
        with patch.object(
            embedding,
            "request_json",
            side_effect=[
                {"embedding": {"values": vector}},
                embedding.GeminiHttpTransportError("timeout"),
            ],
        ) as send:
            result = embedding.handle(request(), context())
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(send.call_count, 2)

    def test_invalid_space_is_rejected_before_credential_or_network_access(self):
        ctx = context("gemini-embedding-001")
        with patch.object(embedding, "request_json") as send:
            result = embedding.handle(request(), ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        ctx.require_default_connection.assert_not_called()
        send.assert_not_called()

    def test_nonfinite_zero_or_wrong_dimension_vectors_never_succeed(self):
        for values in ([1.0], [0.0] * embedding.DIMENSIONS, [float("nan")] * embedding.DIMENSIONS):
            with (
                self.subTest(values=values[:1]),
                patch.object(
                    embedding, "request_json", return_value={"embedding": {"values": values}}
                ) as send,
            ):
                result = embedding.handle(request(), context())
            self.assertIsInstance(result, CapabilityProviderFailure)
            send.assert_called_once()

    def test_explicit_options_are_secretless(self):
        ctx = Mock()
        with patch.object(embedding, "request_json") as send:
            result = embedding.options(
                SimpleNamespace(requested_model_id=None, max_options=10), ctx
            )
        self.assertEqual(len(result["options"]), 2)
        send.assert_not_called()
        self.assertEqual(ctx.mock_calls, [])
