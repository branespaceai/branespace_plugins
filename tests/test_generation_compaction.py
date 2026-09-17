import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from support import (
    ProviderDatabase,
    QueryContext,
    WorkerContext,
    base_generation_from_worker,
    projection_item,
    query_request,
    ranking_from_worker,
    run_query,
    run_worker,
    worker_request,
)

from relevance_local_vector import compaction
from relevance_local_vector.query import _DOCUMENT_CACHE
from relevance_local_vector.validation import LocalVectorRelevanceError


class GenerationCompactionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "projection.sqlite3"
        self.database = ProviderDatabase(self.path)
        self.addCleanup(lambda: self.database.close())
        _DOCUMENT_CACHE.clear()

    def build(self, number, *, items=(), tombstones=(), base=None):
        context = WorkerContext(
            self.database,
            document_vectors={item["document_text"]: (1.0, 0.0, 0.0) for item in items},
        )
        common = dict(index_generation=number, target_corpus_revision=number, base_generation=base)
        if base is not None:
            run_worker(
                worker_request(operation=number * 10, operation_kind="seed", **common), context
            )
        run_worker(
            worker_request(
                operation=number * 10 + 1,
                operation_kind="apply",
                batch=number,
                indexed_through_revision=number,
                items=list(items),
                tombstones=list(tombstones),
                **common,
            ),
            context,
        )
        final = run_worker(
            worker_request(operation=number * 10 + 2, operation_kind="finalize", **common), context
        )
        return final, context

    def query_targets(self, final, number):
        result = run_query(
            query_request(ranking=ranking_from_worker(final), corpus_revision=number),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )
        self.assertEqual(result["state"], "ready", result)
        return [claim["target"] for claim in result["claims"]]

    def test_seventy_successors_keep_vectors_and_watermarks_without_reembedding(self):
        retained = projection_item(stable=10, version=11, text="retained")
        original = projection_item(stable=20, version=21, text="before")
        restored = projection_item(stable=20, version=22, text="restored")
        permanent = projection_item(stable=30, version=31, text="deleted")
        final, _ = self.build(1, items=(retained, original, permanent))
        first_final = final
        raw = self.database.connection.execute(
            "SELECT vector_data FROM relevance_local_vector_documents WHERE target_brane_id=?",
            (retained["target"]["brane_id"],),
        ).fetchone()[0]
        for number in range(2, 71):
            items = (restored,) if number == 40 else ()
            deleted = (original, permanent) if number == 2 else ()
            final, context = self.build(
                number,
                items=items,
                tombstones=tuple(
                    {"target": item["target"], "facet": item["facet"]} for item in deleted
                ),
                base=base_generation_from_worker(final),
            )
            self.assertEqual(len(context.embedding_calls), int(bool(items)))
        self.database.close()
        self.database = ProviderDatabase(self.path)
        self.assertCountEqual(
            self.query_targets(final, 70), [retained["target"], restored["target"]]
        )
        self.assertCountEqual(
            self.query_targets(first_final, 1),
            [retained["target"], original["target"], permanent["target"]],
        )
        materialized = self.database.connection.execute(
            "SELECT index_generation,base_generation_payload FROM relevance_local_vector_generations "
            "WHERE inherited_state_materialized=1 ORDER BY index_generation"
        ).fetchall()
        self.assertEqual([row[0] for row in materialized], [33, 65])
        self.assertTrue(all(row[1] is not None for row in materialized))
        for number, _ in materialized:
            copied = self.database.connection.execute(
                "SELECT vector_data,source_corpus_revision FROM relevance_local_vector_documents "
                "WHERE index_generation=? AND target_brane_id=?",
                (number, retained["target"]["brane_id"]),
            ).fetchone()
            self.assertEqual(tuple(copied), (raw, 1))
            self.assertEqual(
                self.database.scalar(
                    "SELECT tombstoned_at_revision FROM relevance_local_vector_tombstones "
                    "WHERE index_generation=? AND target_brane_id=?",
                    (number, permanent["target"]["brane_id"]),
                ),
                2,
            )

    def test_partial_seed_is_model_free_and_committed_seed_recovers_exactly(self):
        items = tuple(
            projection_item(stable=100 + i, version=200 + i, text=str(i)) for i in range(40)
        )
        final, _ = self.build(1, items=items)
        base = base_generation_from_worker(final)
        common = dict(
            operation=20,
            operation_kind="seed",
            index_generation=2,
            target_corpus_revision=2,
            base_generation=base,
        )
        context = WorkerContext(self.database, document_vectors={})
        original_copy = compaction._copy_page
        calls = 0

        def interrupted_copy(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("injected interruption")
            return original_copy(*args, **kwargs)

        with patch("relevance_local_vector.maintenance.MAX_GENERATION_CHAIN_DEPTH", 2):
            with (
                patch.object(compaction, "_copy_page", side_effect=interrupted_copy),
                self.assertRaises(LocalVectorRelevanceError),
            ):
                run_worker(worker_request(**common), context)
            self.assertEqual(
                self.database.scalar(
                    "SELECT COUNT(*) FROM relevance_local_vector_documents WHERE index_generation=2"
                ),
                16,
            )
            self.database.close()
            self.database = ProviderDatabase(self.path)
            context = WorkerContext(self.database, document_vectors={})
            recovery = run_worker(worker_request(phase="recover_receipt", **common), context)
            self.assertEqual(recovery["outcome"], "not_committed")
            self.assertEqual(
                self.database.scalar(
                    "SELECT inherited_state_materialized FROM relevance_local_vector_generations "
                    "WHERE index_generation=2"
                ),
                0,
            )
            with self.assertRaises(LocalVectorRelevanceError):
                run_worker(worker_request(**common), context)
            common.update(operation=30, index_generation=3, target_corpus_revision=3)
            receipt = run_worker(worker_request(**common), context)
            recovered = run_worker(worker_request(phase="recover_receipt", **common), context)
            self.assertEqual(receipt, recovered)
            self.assertEqual(
                self.database.scalar(
                    "SELECT inherited_state_materialized FROM relevance_local_vector_generations "
                    "WHERE index_generation=3"
                ),
                1,
            )
        self.assertEqual(context.embedding_calls, [])
        self.assertTrue(self.query_targets(final, 1))
