import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from support import (
    ProviderDatabase,
    QueryContext,
    WorkerContext,
    projection_item,
    query_request,
    ranking_from_worker,
    run_query,
    run_worker,
    worker_request,
)

from relevance_local_vector import accelerator
from relevance_local_vector.accelerator import (
    clear_cache_for_tests,
    document_snapshot_digest,
    hnsw_candidates,
)
from relevance_local_vector.projection import Document


class AcceleratorGenerationTests(unittest.TestCase):
    def test_new_generation_updates_a_copy_and_preserves_old_snapshot(self):
        clear_cache_for_tests()
        first = Document(("first",), {}, (1.0, 0.0, 0.0))
        other = Document(("other",), {}, (0.0, 1.0, 0.0))
        replacement = Document(("new",), {}, (1.0, 0.0, 0.0))
        changed = Document(("other",), {}, (0.0, 0.0, 1.0))

        def query(key, documents):
            return hnsw_candidates(
                cache_key=key,
                family_key="same-source-space",
                load_documents=lambda: documents,
                query_vector=(1.0, 0.0, 0.0),
                candidate_count=2,
            )

        self.assertEqual(query("old", (first, other))[0], first)
        current = query("new", (changed, replacement))
        self.assertEqual(current[0], replacement)
        self.assertEqual(set(item.key for item in current), {changed.key, replacement.key})
        self.assertEqual(query("old", (first, other))[0], first)


class AcceleratorHomeIsolationTests(unittest.TestCase):
    def setUp(self):
        clear_cache_for_tests()
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)

    def build(self, name, stable, vector):
        database = ProviderDatabase(Path(self.temporary.name) / f"{name}.sqlite3")
        self.addCleanup(database.close)
        item = projection_item(stable=stable, version=stable + 1, text="material")
        context = WorkerContext(database, document_vectors={"material": vector})
        run_worker(
            worker_request(operation=10, operation_kind="apply", items=[item], hnsw=True),
            context,
        )
        receipt = run_worker(
            worker_request(operation=11, operation_kind="finalize", hnsw=True), context
        )
        request = query_request(ranking=ranking_from_worker(receipt))
        return database, item, request

    def query(self, database, request):
        return run_query(request, QueryContext(database, query_vector=(1.0, 0.0, 0.0)))

    def test_two_real_homes_with_equal_generation_coordinates_keep_their_own_documents(self):
        first, first_item, first_request = self.build("first", 100, (1.0, 0.0, 0.0))
        second, second_item, second_request = self.build("second", 200, (1.0, 0.0, 0.0))
        self.assertEqual(first_request.payload["route"], second_request.payload["route"])
        before = self.query(first, first_request)
        after = self.query(second, second_request)
        self.assertEqual([claim["target"] for claim in before["claims"]], [first_item["target"]])
        self.assertEqual([claim["target"] for claim in after["claims"]], [second_item["target"]])

    def test_equal_keys_with_different_vectors_do_not_reuse_stale_scores(self):
        first, _, first_request = self.build("first", 100, (1.0, 0.0, 0.0))
        second, _, second_request = self.build("second", 100, (0.0, 1.0, 0.0))
        before = self.query(first, first_request)
        after = self.query(second, second_request)
        clear_cache_for_tests()
        uncached = self.query(second, second_request)
        self.assertEqual(after, uncached)
        self.assertNotEqual(before["claims"][0]["score"], after["claims"][0]["score"])

    def test_identical_snapshots_share_the_ann_graph_across_database_facades(self):
        first, _, first_request = self.build("first", 100, (1.0, 0.0, 0.0))
        second, _, second_request = self.build("second", 100, (1.0, 0.0, 0.0))
        with patch.object(accelerator, "_USearchIndex", wraps=accelerator._USearchIndex) as index:
            self.query(first, first_request)
            self.query(second, second_request)
        self.assertEqual(index.call_count, 1)

    def test_fingerprint_covers_key_vector_claim_and_lexical_payload(self):
        original = Document(("record",), {"evidence": "first"}, (1.0, 0.0), {"term": 1})
        expected = document_snapshot_digest((original,))
        variants = (
            Document(("other",), original.claim_payload, original.vector, original.lexical),
            Document(original.key, original.claim_payload, (0.0, 1.0), original.lexical),
            Document(original.key, {"evidence": "second"}, original.vector, original.lexical),
            Document(original.key, original.claim_payload, original.vector, {"term": 2}),
        )
        for variant in variants:
            with self.subTest(variant=variant):
                self.assertNotEqual(document_snapshot_digest((variant,)), expected)


if __name__ == "__main__":
    unittest.main()
