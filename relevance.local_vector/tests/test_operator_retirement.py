"""Explicit retirement preserves uncertainty and allows only a new generation."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from support import (
    HostEmbeddingUnavailable,
    ProviderDatabase,
    WorkerContext,
    projection_item,
    run_worker,
    worker_request,
)

from relevance_local_vector.validation import LocalVectorRelevanceError, canonical_digest


class OperatorRetirementTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.database = ProviderDatabase(Path(directory.name) / "provider.sqlite3")
        self.addCleanup(self.database.close)
        self.context = WorkerContext(
            self.database, document_vectors={"private": (1.0, 0.0, 0.0)}, fail_embedding=True
        )
        self.request = worker_request(
            operation=901,
            operation_kind="apply",
            items=[projection_item(stable=800, version=801, text="private")],
        )
        with self.assertRaises(HostEmbeddingUnavailable):
            run_worker(self.request, self.context)
        self.recovery = worker_request(
            operation=901, operation_kind="apply", phase="recover_receipt"
        )
        self.unknown = run_worker(self.recovery, self.context)
        self.assertEqual(self.unknown["outcome"], "outcome_unknown")
        self.retirement = worker_request(
            operation=901, operation_kind="apply", phase="abandon_generation"
        )

    def test_retirement_is_idempotent_and_preserves_uncertain_attempt(self):
        calls = list(self.context.embedding_calls)
        before = self.database.connection.execute(
            "SELECT * FROM relevance_local_vector_operations"
        ).fetchall()
        receipt = run_worker(self.retirement, self.context)
        self.assertEqual(receipt["outcome"], "abandoned")
        self.assertEqual(receipt["previous_effect_outcome"], "outcome_unknown")
        self.assertEqual(receipt["request_digest"], canonical_digest(self.retirement.payload))
        # A lost response can be recovered even when SQLite itself is read-only.
        self.database.read_only = True
        self.database.connection.execute("PRAGMA query_only=ON")
        self.assertEqual(run_worker(self.retirement, self.context), receipt)
        self.database.connection.execute("PRAGMA query_only=OFF")
        self.database.read_only = False
        self.assertEqual(
            before,
            self.database.connection.execute(
                "SELECT * FROM relevance_local_vector_operations"
            ).fetchall(),
        )
        self.assertEqual(run_worker(self.recovery, self.context), self.unknown)
        self.assertEqual(self.context.embedding_calls, calls)
        self.assertEqual(
            self.database.scalar("SELECT state FROM relevance_local_vector_generations"),
            "abandoned",
        )
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(self.request, self.context)
        self.assertEqual(self.context.embedding_calls, calls)
        self.context.fail_embedding = False
        successor = worker_request(
            operation=902,
            operation_kind="apply",
            index_generation=2,
            items=[projection_item(stable=800, version=801, text="private")],
        )
        result = run_worker(successor, self.context)
        self.assertEqual(result["readiness"], "indexing")
        self.assertEqual(len(self.context.embedding_calls), len(calls) + 1)

    def test_lookup_cannot_retire_a_generation_without_existing_receipt(self):
        self.database.read_only = True
        self.database.connection.execute("PRAGMA query_only=ON")
        with self.assertRaises(sqlite3.OperationalError):
            run_worker(self.retirement, self.context)
        self.database.connection.execute("PRAGMA query_only=OFF")
        self.database.read_only = False
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM relevance_local_vector_retirements"), 0
        )
        self.assertEqual(
            self.database.scalar("SELECT state FROM relevance_local_vector_generations"), "building"
        )

    def test_other_operation_cannot_replace_retirement_receipt(self):
        run_worker(self.retirement, self.context)
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(operation=903, operation_kind="apply", phase="abandon_generation"),
                self.context,
            )
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM relevance_local_vector_retirements"), 1
        )

    def test_absent_generation_is_retired_without_recreating_it(self):
        detached = worker_request(
            operation=904, operation_kind="apply", phase="abandon_generation", index_generation=3
        )
        run_worker(detached, self.context)
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(operation=904, operation_kind="apply", index_generation=3),
                self.context,
            )
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM relevance_local_vector_generations"), 1
        )


if __name__ == "__main__":
    unittest.main()
