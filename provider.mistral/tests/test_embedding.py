"""Exact documented vector identity; synthetic embedding responses only."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.models.embed_v1 import (
    ModelEmbeddingRequest,
    ModelEmbeddingResponse,
    ModelEmbeddingVectorSpace,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import PRIVATE, context

from mistral_provider import embedding
from mistral_provider.api import EMBEDDING_PROVIDER_ID, PLUGIN_ID, MistralProviderError
from mistral_provider.transport import MistralHttpTransportError

MODEL = "mistral-embed"
DIMENSIONS = 1024


def request(texts=("first", "second")):
    return ModelEmbeddingRequest.from_payload(
        {
            "schema_version": 1,
            "input": [{"type": "text", "text": text} for text in texts],
            "purpose": "retrieval_document",
            "model": {"requested_model_id": MODEL},
        }
    )


def space(**changes):
    target = embedding.resolved_target(MODEL) | changes
    return ModelEmbeddingVectorSpace.from_resolved_target(
        provider_id=EMBEDDING_PROVIDER_ID,
        provider_plugin_id=PLUGIN_ID,
        provider_artifact_digest="sha256:" + "1" * 64,
        model_id=MODEL,
        resolved_target=target,
    )


def vector(*head):
    return list(head) + [0.0] * (DIMENSIONS - len(head))


def raw(*vectors, model=MODEL):
    return {
        "id": "embd-synthetic",
        "object": "list",
        "model": model,
        "usage": {"prompt_tokens": 4, "completion_tokens": 0, "total_tokens": 4},
        "data": [
            {"object": "embedding", "embedding": value, "index": index}
            for index, value in enumerate(vectors)
        ],
    }


def bound(value=None):
    ctx = context()
    ctx.operation_binding_context = SimpleNamespace(vector_space=value or space())
    return ctx


class EmbeddingOptionsTests(unittest.TestCase):
    def test_documented_model_only_with_exact_identity(self):
        options = embedding.resolve_embedding_options(
            SimpleNamespace(requested_model_id=None, max_options=256), None
        )["options"]
        self.assertEqual([option["model_id"] for option in options], [MODEL])
        self.assertEqual(
            options[0]["resolved_target"],
            {
                "revision_kind": "provider_managed",
                "revision_id": "mistral.global.mistral-embed",
                "dimensions": 1024,
                "query_preprocessing_id": embedding.PREPROCESSING,
                "document_preprocessing_id": embedding.PREPROCESSING,
                "normalization": "unit_l2",
            },
        )
        other = embedding.resolve_embedding_options(
            SimpleNamespace(requested_model_id="codestral-embed", max_options=1), None
        )["options"][0]
        self.assertEqual((other["availability"], other["resolved_target"]), ("unavailable", None))

    def test_binding_must_match_provider_model_and_target(self):
        ctx = bound()
        self.assertIs(
            embedding.bound_vector_space(ctx, MODEL), ctx.operation_binding_context.vector_space
        )
        for changed in (
            space(dimensions=1536),
            space(revision_id="mistral.eu.mistral-embed"),
            space(normalization="none"),
            None,
        ):
            with self.subTest(changed=changed), self.assertRaises(MistralProviderError):
                embedding.bound_vector_space(
                    SimpleNamespace(
                        operation_binding_context=SimpleNamespace(vector_space=changed)
                    ),
                    MODEL,
                )


class EmbeddingTranslationTests(unittest.TestCase):
    def test_vectors_are_index_ordered_normalized_and_validated(self):
        reply = raw(vector(0, 5), vector(3, 0, 4))
        reply["data"].reverse()
        result = embedding.translate_response(reply, request(), space())
        vectors = ModelEmbeddingResponse.from_payload(result).float_vectors
        self.assertEqual(len(vectors), 2)
        self.assertEqual(vectors[0][:2], (0, 1))
        self.assertAlmostEqual(vectors[1][0], 0.6)
        self.assertAlmostEqual(vectors[1][2], 0.8)
        self.assertEqual(len(vectors[1]), DIMENSIONS)

    def test_malformed_or_wrong_model_embeddings_never_succeed(self):
        duplicate = raw(vector(1), vector(1))
        duplicate["data"][1]["index"] = 0
        cases = [
            raw(vector(1), vector(1), model="mistral-embed-2312"),
            raw(vector(1)),
            raw(vector(1), vector(0)),
            raw(vector(1), vector(1)[:-1]),
            raw(vector(1), vector(float("nan"))),
            raw(vector(1), vector("1")),
            raw(vector(1), vector(True)),
            duplicate,
            raw(vector(1), vector(1)) | {"data": {}},
        ]
        wrong_object = raw(vector(1), vector(1))
        wrong_object["data"][0]["object"] = "chat.completion"
        cases.append(wrong_object)
        for reply in cases:
            with self.assertRaises((MistralProviderError, ValueError)):
                embedding.translate_response(reply, request(), space())


class EmbeddingHandlerTests(unittest.TestCase):
    def test_request_is_exact_untruncated_and_unchunked(self):
        texts = ("first", "x" * 32768)
        ctx = bound()
        with patch.object(
            embedding, "request_json", return_value=raw(vector(1), vector(0, 1))
        ) as send:
            result = embedding.handle_model_embed(
                SimpleNamespace(payload=request(texts).payload), ctx
            )
        self.assertEqual(len(ModelEmbeddingResponse.from_payload(result).float_vectors), 2)
        self.assertEqual(send.call_count, 1)
        self.assertEqual(send.call_args.kwargs["url"], "https://api.mistral.ai/v1/embeddings")
        self.assertEqual(
            send.call_args.kwargs["payload"],
            {"model": MODEL, "input": list(texts), "encoding_format": "float"},
        )

    def test_binding_mismatch_rejects_before_credentials_or_network(self):
        ctx = bound(space(dimensions=1536))
        with patch.object(embedding, "request_json") as send:
            result = embedding.handle_model_embed(SimpleNamespace(payload=request().payload), ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        send.assert_not_called()
        ctx.require_default_connection.assert_not_called()

    def test_failures_are_typed_sanitized_and_never_retried(self):
        for failure, code in (
            (MistralHttpTransportError("rate_or_quota_limited"), "rate_or_quota_limited"),
            (MistralHttpTransportError("request_rejected"), "request_rejected"),
            (RuntimeError(PRIVATE), "provider_failed"),
        ):
            with (
                self.subTest(code=code),
                patch.object(embedding, "request_json", side_effect=failure) as send,
            ):
                result = embedding.handle_model_embed(
                    SimpleNamespace(payload=request().payload), bound()
                )
            self.assertEqual(result.code.value, code)
            self.assertNotIn(PRIVATE, repr(result))
            self.assertEqual(send.call_count, 1)
        invalid = embedding.handle_model_embed(SimpleNamespace(payload={"input": []}), bound())
        self.assertEqual(invalid.code.value, "request_rejected")
        denied = bound()
        denied.require_default_connection.side_effect = RuntimeError(PRIVATE)
        with patch.object(embedding, "request_json") as send:
            result = embedding.handle_model_embed(
                SimpleNamespace(payload=request().payload), denied
            )
        self.assertEqual(result.code.value, "access_denied")
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
