"""Image documents and text queries share the provider-declared aligned space."""

import base64
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import support
from branespace.kernel.domain.substrate.json_values import to_json_compatible
from branespace.plugin_api.contracts.models.embed_multimodal_v1 import (
    ModelMultimodalEmbeddingResponse,
    ModelMultimodalEmbeddingVectorSpace,
)
from support import (
    ProviderDatabase,
    QueryContext,
    WorkerContext,
    digest,
    projection_item,
    query_request,
    ranking_from_worker,
    run_query,
    run_worker,
    worker_request,
)
from test_conversation_query import AUTHORITY, CORPUS, SOURCE, Context, message, request

from relevance_local_vector.query import _DOCUMENT_CACHE
from relevance_local_vector.validation import LocalVectorRelevanceError


def space(dimensions=3):
    return ModelMultimodalEmbeddingVectorSpace.from_resolved_target(
        provider_id="tests.embedding.provider",
        provider_plugin_id="tests.embedding.plugin",
        provider_artifact_digest=digest("a"),
        model_id="tests.embedding.model",
        resolved_target={
            "revision_kind": "immutable",
            "revision_id": "tests.aligned.weights.v1",
            "dimensions": dimensions,
            "normalization": "unit_l2",
            "aligned_modalities": ["text", "raster_image"],
            "retrieval_pairings": ["text:text", "text:raster_image"],
            "text_query_preprocessing_id": "tests.text.query.v1",
            "text_document_preprocessing_id": "tests.text.document.v1",
            "raster_query_preprocessing_id": "tests.raster.query.v1",
            "raster_document_preprocessing_id": "tests.raster.document.v1",
        },
    )


def raster():
    content = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a7xkAAAAASUVORK5CYII="
    )
    return {
        "type": "raster_image",
        "media_type": "image/png",
        "encoding": "base64_chunks",
        "data_base64_chunks": [base64.b64encode(content).decode()],
        "size_bytes": len(content),
        "sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
        "width_pixels": 1,
        "height_pixels": 1,
    }


def response(vectors, vector_space):
    # Both public contracts use the same float32 encoding; validate against the
    # multimodal contract independently rather than changing the text facade.
    import struct

    return ModelMultimodalEmbeddingResponse.from_payload(
        {
            "schema_version": 1,
            "vector_space": to_json_compatible(vector_space.payload),
            "vectors": [
                {"data": base64.b64encode(struct.pack("<fff", *v)).decode()} for v in vectors
            ],
        }
    )


class MultimodalWorker(WorkerContext):
    def embed_documents(self, **_):
        raise AssertionError("multimodal documents must use the typed material path")

    def embed_materials(self, *, inputs, before_dispatch):
        self.assert_outside_transaction()
        before_dispatch()
        self.embedding_calls.append(tuple(item["type"] for item in inputs))
        vectors = tuple(
            (1.0, 0.0, 0.0)
            if item["type"] == "raster_image"
            else self.document_vectors[item["text"]]
            for item in inputs
        )
        return response(vectors, self.vector_space)

    def assert_outside_transaction(self):
        if self.provider_database.in_transaction:
            raise AssertionError("image embedding held a provider transaction")


class MultimodalIndexTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.db = ProviderDatabase(Path(self.temporary.name) / "index.sqlite3")
        self.addCleanup(self.db.close)
        self.patch = patch.object(support, "vector_space", space)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        _DOCUMENT_CACHE.clear()

    def test_images_are_searchable_from_text_without_storing_image_bytes(self):
        item = projection_item(stable=2, version=20, text="unused")
        del item["document_text"]
        item["document_material"] = raster()
        context = MultimodalWorker(self.db, document_vectors={})
        run_worker(worker_request(operation=1, operation_kind="apply", items=[item]), context)
        final = run_worker(worker_request(operation=2, operation_kind="finalize"), context)
        self.assertEqual(context.embedding_calls, [("raster_image",)])
        query = QueryContext(self.db, query_vector=(1.0, 0.0, 0.0))
        query.embed_query = lambda: response(((1.0, 0.0, 0.0),), query.vector_space)
        result = run_query(query_request(ranking=ranking_from_worker(final)), query)
        self.assertEqual(result["state"], "ready")
        self.assertEqual(result["claims"][0]["target"], item["target"])
        database_text = "\n".join(self.db.connection.iterdump())
        self.assertNotIn(item["document_material"]["data_base64_chunks"][0], database_text)

    def test_conversation_uses_query_preprocessing_and_emits_one_result_per_message(self):
        anchor = message(100, "image search")
        caption = message(200, "unrelated caption")
        picture = message(200, "unused")
        picture["facet"]["facet_id"] = "message.generated_image_1"
        del picture["document_text"]
        picture["document_material"] = raster()
        context = MultimodalWorker(
            self.db,
            document_vectors={
                "image search": (0.0, 1.0, 0.0),
                "unrelated caption": (0.0, 0.0, 1.0),
            },
        )
        common = dict(
            source_authority_id=AUTHORITY,
            target_authority_id=AUTHORITY,
            source_plugin_id=SOURCE,
            corpus_id=CORPUS,
            target_corpus_revision=3,
        )
        run_worker(
            worker_request(
                operation=1,
                operation_kind="apply",
                items=[anchor, caption, picture],
                indexed_through_revision=3,
                **common,
            ),
            context,
        )
        final = run_worker(
            worker_request(operation=2, operation_kind="finalize", **common), context
        )
        query = Context(self.db, [anchor])
        calls = []

        def embed_focus_page(**_):
            calls.append("query preprocessing")
            return {
                "items": [{"reference": anchor["target"]}],
                "next_cursor": None,
                "embedding_response": response(((1.0, 0.0, 0.0),), query.vector_space),
            }

        query.embed_focus_page = embed_focus_page
        original = request(final, [anchor])
        payload = to_json_compatible(original.payload)
        payload["target_classes"].append(
            {**payload["target_classes"][0], "facet_id": picture["facet"]["facet_id"]}
        )
        from branespace.plugin_api.contracts.relevance.query_v1 import (
            RelevanceQueryRequest,
            relevance_query_request_digest,
        )

        payload["operation_seal"]["request_digest"] = relevance_query_request_digest(
            {k: v for k, v in payload.items() if k != "operation_seal"}
        )
        result = run_query(RelevanceQueryRequest.from_payload(payload), query)
        self.assertEqual(result["state"], "ready", result)
        self.assertEqual(calls, ["query preprocessing"])
        self.assertEqual(len(result["claims"]), 1)
        self.assertEqual(result["claims"][0]["facet"]["facet_id"], picture["facet"]["facet_id"])

    def test_unaligned_space_and_corrupt_material_are_rejected_before_embedding(self):
        from relevance_local_vector.vectors import parse_vector_space

        payload = to_json_compatible(space().payload)
        payload["retrieval_pairings"] = ["text:text"]
        with self.assertRaises(LocalVectorRelevanceError):
            parse_vector_space(payload)
        item = projection_item(stable=2, version=20, text="unused")
        del item["document_text"]
        item["document_material"] = {**raster(), "size_bytes": 1}
        context = MultimodalWorker(self.db, document_vectors={})
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(worker_request(operation=1, operation_kind="apply", items=[item]), context)
        self.assertEqual(context.embedding_calls, [])
