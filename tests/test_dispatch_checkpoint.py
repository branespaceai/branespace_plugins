"""Recover nondispatched work only when every prior model effect has exact proof."""

import tempfile
import unittest
from pathlib import Path

from support import (
    HostEmbeddingUnavailable,
    ProviderDatabase,
    RecoveryContext,
    WorkerContext,
    base_generation_from_worker,
    projection_item,
    run_worker,
    worker_request,
)

from relevance_local_vector.validation import LocalVectorRelevanceError


class DispatchCheckpointTests(unittest.TestCase):
    def test_pre_dispatch_failure_aborts_without_freezing_or_calling_model(self):
        with tempfile.TemporaryDirectory() as directory:
            database = ProviderDatabase(Path(directory) / "provider.sqlite3")
            try:

                class UnavailableContext(WorkerContext):
                    def embed_documents(self, *, text_inputs, before_dispatch=None):
                        raise HostEmbeddingUnavailable("Core admission unavailable")

                context = UnavailableContext(database, document_vectors={})
                request = worker_request(
                    operation=700,
                    operation_kind="apply",
                    items=[projection_item(stable=700, version=701, text="private")],
                )
                with self.assertRaises(HostEmbeddingUnavailable):
                    run_worker(request, context)
                self.assertEqual(context.embedding_calls, [])
                self.assertEqual(
                    database.scalar(
                        "SELECT embedding_was_dispatched FROM relevance_local_vector_operations "
                        "WHERE operation_id = ?",
                        (request.payload["operation_id"],),
                    ),
                    0,
                )
                recovery = run_worker(
                    worker_request(operation=700, operation_kind="apply", phase="recover_receipt"),
                    context,
                )
                self.assertEqual(recovery["outcome"], "not_committed")
                self.assertEqual(recovery["operation_state"], "aborted")
                self.assertEqual(context.embedding_calls, [])
            finally:
                database.close()

    def test_post_dispatch_failure_keeps_uncertainty_and_never_replays(self):
        with tempfile.TemporaryDirectory() as directory:
            database = ProviderDatabase(Path(directory) / "provider.sqlite3")
            try:
                context = WorkerContext(database, document_vectors={}, fail_embedding=True)
                request = worker_request(
                    operation=701,
                    operation_kind="apply",
                    items=[projection_item(stable=702, version=703, text="private")],
                )
                with self.assertRaises(HostEmbeddingUnavailable):
                    run_worker(request, context)
                recovery = worker_request(
                    operation=701, operation_kind="apply", phase="recover_receipt"
                )
                first = run_worker(recovery, context)
                self.assertEqual(first["outcome"], "outcome_unknown")
                self.assertEqual(run_worker(recovery, context), first)
                self.assertEqual(context.embedding_calls, [("private",)])
            finally:
                database.close()


class CoalescedTargetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = ProviderDatabase(Path(self.temp.name) / "provider.sqlite3")
        self.context = WorkerContext(
            self.db, document_vectors={"one": (1.0, 0.0, 0.0), "two": (0.0, 1.0, 0.0)}
        )

    def tearDown(self):
        self.db.close()
        self.temp.cleanup()

    def test_target_can_advance_after_a_settled_batch(self):
        first = worker_request(
            operation=801,
            operation_kind="apply",
            target_corpus_revision=1,
            items=[projection_item(stable=810, version=811, text="one")],
        )
        first_receipt = run_worker(first, self.context)
        second = worker_request(
            operation=802,
            operation_kind="apply",
            target_corpus_revision=2,
            batch=101,
            items=[projection_item(stable=812, version=813, text="two")],
        )
        self.assertEqual(run_worker(second, self.context)["indexed_through_revision"], 2)
        recovered = worker_request(
            operation=801, operation_kind="apply", target_corpus_revision=1, phase="recover_receipt"
        )
        self.assertEqual(run_worker(recovered, RecoveryContext(self.db)), first_receipt)
        self.assertEqual(len(self.context.embedding_calls), 2)
        final = worker_request(operation=803, operation_kind="finalize", target_corpus_revision=2)
        self.assertEqual(run_worker(final, self.context)["readiness"], "ready")

    def test_pre_dispatch_recovery_accepts_a_coalesced_target_without_calling_model(self):
        run_worker(
            worker_request(
                operation=801, operation_kind="apply", target_corpus_revision=1, items=[]
            ),
            self.context,
        )
        recovery = worker_request(
            operation=802, operation_kind="apply", target_corpus_revision=2, phase="recover_receipt"
        )
        self.assertEqual(run_worker(recovery, RecoveryContext(self.db))["outcome"], "not_committed")
        self.assertEqual(self.context.embedding_calls, [])

    def test_coalescing_cannot_rewind_or_change_the_sealed_scope(self):
        first = worker_request(
            operation=820, operation_kind="apply", target_corpus_revision=2, items=[]
        )
        run_worker(first, self.context)
        before = self.db.connection.total_changes
        for change in (
            {"target_corpus_revision": 1},
            {"target_corpus_revision": 3, "privacy_scope_digest": "sha256:" + "9" * 64},
        ):
            with self.subTest(change=change), self.assertRaises(LocalVectorRelevanceError):
                run_worker(
                    worker_request(operation=821, operation_kind="apply", items=[], **change),
                    self.context,
                )
        self.assertEqual(self.context.embedding_calls, [])
        self.assertEqual(self.db.connection.total_changes, before)

    def test_unsettled_dispatch_blocks_a_new_target(self):
        from support import HostEmbeddingUnavailable

        self.context.fail_embedding = True
        first = worker_request(
            operation=830,
            operation_kind="apply",
            target_corpus_revision=1,
            items=[projection_item(stable=840, version=841, text="one")],
        )
        with self.assertRaises(HostEmbeddingUnavailable):
            run_worker(first, self.context)
        self.context.fail_embedding = False
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(
                    operation=831,
                    operation_kind="apply",
                    target_corpus_revision=2,
                    batch=102,
                    items=[],
                ),
                self.context,
            )
        self.assertEqual(len(self.context.embedding_calls), 1)

    def test_seeded_successor_accepts_more_messages_before_apply(self):
        first = worker_request(
            operation=850,
            operation_kind="apply",
            items=[projection_item(stable=860, version=861, text="one")],
        )
        run_worker(first, self.context)
        ready = run_worker(worker_request(operation=851, operation_kind="finalize"), self.context)
        base = base_generation_from_worker(ready)
        seed = worker_request(
            operation=852,
            operation_kind="seed",
            index_generation=2,
            target_corpus_revision=2,
            base_generation=base,
        )
        run_worker(seed, self.context)
        apply = worker_request(
            operation=853,
            operation_kind="apply",
            index_generation=2,
            target_corpus_revision=3,
            base_generation=base,
            batch=103,
            items=[projection_item(stable=862, version=863, text="two")],
        )
        self.assertEqual(run_worker(apply, self.context)["indexed_through_revision"], 3)
        self.assertEqual(len(self.context.embedding_calls), 2)


class ConfirmedPriorDispatchRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "provider.sqlite3"
        self.db = ProviderDatabase(self.path)
        self.addCleanup(lambda: self.db.close())
        self.first = worker_request(
            operation=901,
            operation_kind="apply",
            target_corpus_revision=2,
            indexed_through_revision=1,
            items=[projection_item(stable=910, version=911, text="one")],
        )
        self.context = WorkerContext(self.db, document_vectors={"one": (1.0, 0.0, 0.0)})
        self.first_receipt = run_worker(self.first, self.context)
        self.next = worker_request(
            operation=902,
            operation_kind="apply",
            target_corpus_revision=2,
            indexed_through_revision=2,
            batch=102,
            items=[projection_item(stable=912, version=913, text="two")],
        )
        self.recovery = worker_request(
            operation=902,
            operation_kind="apply",
            target_corpus_revision=2,
            indexed_through_revision=2,
            batch=102,
            phase="recover_receipt",
        )

    def test_absent_next_operation_aborts_after_exact_prior_receipt(self):
        result = run_worker(self.recovery, RecoveryContext(self.db))
        self.assertEqual(result["outcome"], "not_committed")
        self.assertEqual(result["operation_state"], "aborted")
        self.assertEqual(len(self.context.embedding_calls), 1)
        self.assertEqual(
            self.db.scalar(
                "SELECT state FROM relevance_local_vector_generations WHERE index_generation = 1"
            ),
            "abandoned",
        )
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(self.next, WorkerContext(self.db, document_vectors={}))
        self.db.close()
        self.db = ProviderDatabase(self.path)
        self.assertEqual(run_worker(self.recovery, RecoveryContext(self.db)), result)
        self.assertEqual(
            run_worker(
                worker_request(
                    operation=901,
                    operation_kind="apply",
                    target_corpus_revision=2,
                    indexed_through_revision=1,
                    phase="recover_receipt",
                ),
                RecoveryContext(self.db),
            ),
            self.first_receipt,
        )

    def test_reserved_next_operation_aborts_without_replaying_confirmed_dispatch(self):
        class DeniedBeforeDispatch(WorkerContext):
            def embed_documents(self, *, text_inputs, before_dispatch=None):
                raise HostEmbeddingUnavailable("fixture admission denied")

        denied = DeniedBeforeDispatch(self.db, document_vectors={})
        with self.assertRaises(HostEmbeddingUnavailable):
            run_worker(self.next, denied)
        self.assertEqual(denied.embedding_calls, [])
        result = run_worker(self.recovery, RecoveryContext(self.db))
        self.assertEqual(result["outcome"], "not_committed")
        self.assertEqual(result["operation_state"], "aborted")
        successor = worker_request(
            operation=903,
            operation_kind="apply",
            index_generation=2,
            target_corpus_revision=2,
            batch=103,
            items=self.first.payload["items"] + self.next.payload["items"],
        )
        context = WorkerContext(
            self.db,
            document_vectors={
                "one": (1.0, 0.0, 0.0),
                "two": (0.0, 1.0, 0.0),
            },
        )
        self.assertEqual(run_worker(successor, context)["indexed_through_revision"], 2)
        final = run_worker(
            worker_request(
                operation=904,
                operation_kind="finalize",
                index_generation=2,
                target_corpus_revision=2,
            ),
            context,
        )
        self.assertEqual(final["readiness"], "ready")

    def _assert_damaged_evidence_stays_fenced(self, mutate, *, unavailable=False):
        with tempfile.TemporaryDirectory() as directory:
            copy = ProviderDatabase(Path(directory) / "copy.sqlite3")
            try:
                self.db.connection.backup(copy.connection)
                mutate(copy.connection)
                if unavailable:
                    with self.assertRaises(LocalVectorRelevanceError):
                        run_worker(self.recovery, RecoveryContext(copy))
                else:
                    result = run_worker(self.recovery, RecoveryContext(copy))
                    self.assertEqual(result["outcome"], "outcome_unknown")
                    self.assertEqual(run_worker(self.recovery, RecoveryContext(copy)), result)
                self.assertEqual(
                    copy.scalar(
                        "SELECT state FROM relevance_local_vector_generations WHERE index_generation = 1"
                    ),
                    "building",
                )
                self.assertEqual(
                    copy.scalar(
                        "SELECT COUNT(*) FROM relevance_local_vector_operations WHERE state = 'aborted'"
                    ),
                    0,
                )
            finally:
                copy.close()

    def test_prior_receipt_corruption_never_supplies_abort_proof(self):
        import json

        from relevance_local_vector.validation import canonical_json

        prior_id = self.first.payload["operation_id"]
        corruptions = {
            "invalid_json": "invalid-json",
            "missing_fields": "{}",
            "noncanonical_json": json.dumps(self.first_receipt),
        }
        for field, value in (
            ("operation_id", self.next.payload["operation_id"]),
            ("operation_kind", "finalize"),
            ("batch_digest", "sha256:" + "e" * 64),
            ("target_generation_digest", "sha256:" + "e" * 64),
            ("canonical_corpus_revision", 3),
            ("indexed_through_revision", 2),
            ("coverage", "complete"),
            ("readiness", "ready"),
            ("ranking_descriptor", {}),
        ):
            corruptions[field] = canonical_json({**self.first_receipt, field: value})
        for label, raw in corruptions.items():
            with self.subTest(case=label):
                self._assert_damaged_evidence_stays_fenced(
                    lambda connection, raw=raw: connection.execute(
                        "UPDATE relevance_local_vector_operations SET response_payload = ? "
                        "WHERE operation_id = ?",
                        (raw, prior_id),
                    )
                )

    def test_missing_batch_or_mismatched_identity_never_supplies_abort_proof(self):
        prior_id = self.first.payload["operation_id"]
        mutations = (
            ("DELETE FROM relevance_local_vector_batches WHERE operation_id = ?", (prior_id,)),
            (
                "UPDATE relevance_local_vector_operations SET request_digest = ? WHERE operation_id = ?",
                ("sha256:" + "d" * 64, prior_id),
            ),
            (
                "UPDATE relevance_local_vector_operations SET operation_digest = ? WHERE operation_id = ?",
                ("not-a-digest", prior_id),
            ),
            (
                "UPDATE relevance_local_vector_batches SET indexed_through_revision = 2 WHERE operation_id = ?",
                (prior_id,),
            ),
            (
                "UPDATE relevance_local_vector_batches SET response_payload = '{}' WHERE operation_id = ?",
                (prior_id,),
            ),
        )
        for statement, parameters in mutations:
            with self.subTest(statement=statement):
                self._assert_damaged_evidence_stays_fenced(
                    lambda connection, statement=statement, parameters=parameters: (
                        connection.execute(statement, parameters)
                    )
                )

    def test_invalid_prior_dispatch_flag_and_missing_receipt_fail_closed(self):
        for column, value in (("embedding_was_dispatched", 2), ("response_payload", None)):
            with self.subTest(column=column):

                def damage(connection, column=column, value=value):
                    connection.execute("PRAGMA ignore_check_constraints = ON")
                    connection.execute(
                        f"UPDATE relevance_local_vector_operations SET {column} = ? "
                        "WHERE operation_id = ?",
                        (value, self.first.payload["operation_id"]),
                    )

                self._assert_damaged_evidence_stays_fenced(damage)

    def test_orphan_batch_and_lost_creation_witness_fail_closed(self):
        def orphan(connection):
            connection.execute("PRAGMA foreign_keys = OFF")
            connection.execute("DELETE FROM relevance_local_vector_operations")

        self._assert_damaged_evidence_stays_fenced(orphan, unavailable=True)

        def lost_creation(connection):
            connection.execute("DELETE FROM relevance_local_vector_batches")
            connection.execute("DELETE FROM relevance_local_vector_operations")

        self._assert_damaged_evidence_stays_fenced(lost_creation)

    def test_another_unfinished_operation_keeps_generation_quarantined(self):
        from support import identifier_uuid

        def reserve_other(connection):
            connection.execute(
                "INSERT INTO relevance_local_vector_operations "
                "(operation_id, operation_digest, request_digest, operation_kind, batch_digest, "
                "projection_key, index_generation, state) "
                "SELECT ?, operation_digest, request_digest, operation_kind, ?, projection_key, "
                "index_generation, 'reserved' FROM relevance_local_vector_operations LIMIT 1",
                (identifier_uuid(950), "sha256:" + "e" * 64),
            )

        self._assert_damaged_evidence_stays_fenced(reserve_other)

    def test_recovery_scan_overflow_stays_unknown(self):
        from relevance_local_vector.recovery import MAX_RECOVERY_PROOF_OPERATIONS

        for index in range(MAX_RECOVERY_PROOF_OPERATIONS):
            run_worker(
                worker_request(
                    operation=1000 + index,
                    operation_kind="apply",
                    batch=1000 + index,
                    target_corpus_revision=2,
                    indexed_through_revision=1,
                    items=[],
                ),
                self.context,
            )
        result = run_worker(self.recovery, RecoveryContext(self.db))
        self.assertEqual(result["outcome"], "outcome_unknown")
        self.assertEqual(len(self.context.embedding_calls), 1)

    def test_recovery_before_dispatch_excludes_the_late_worker(self):
        test = self

        class RecoverBeforeDispatch(WorkerContext):
            def embed_documents(self, *, text_inputs, before_dispatch=None):
                other = ProviderDatabase(test.path)
                try:
                    self.recovery = run_worker(test.recovery, RecoveryContext(other))
                finally:
                    other.close()
                return super().embed_documents(
                    text_inputs=text_inputs, before_dispatch=before_dispatch
                )

        late = RecoverBeforeDispatch(self.db, document_vectors={"two": (0.0, 1.0, 0.0)})
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(self.next, late)
        self.assertEqual(late.recovery["outcome"], "not_committed")
        self.assertEqual(late.embedding_calls, [])

    def test_dispatch_before_recovery_keeps_unknown_and_prevents_replay(self):
        failed = WorkerContext(self.db, document_vectors={}, fail_embedding=True)
        with self.assertRaises(HostEmbeddingUnavailable):
            run_worker(self.next, failed)
        result = run_worker(self.recovery, RecoveryContext(self.db))
        self.assertEqual(result["outcome"], "outcome_unknown")
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(self.next, failed)
        self.assertEqual(failed.embedding_calls, [("two",)])

    def test_prior_receipt_from_an_earlier_coalesced_target_remains_valid(self):
        self.db.close()
        self.path = Path(self.temp.name) / "coalesced.sqlite3"
        self.db = ProviderDatabase(self.path)
        context = WorkerContext(self.db, document_vectors={"one": (1.0, 0.0, 0.0)})
        run_worker(
            worker_request(
                operation=901,
                operation_kind="apply",
                target_corpus_revision=1,
                items=self.first.payload["items"],
            ),
            context,
        )
        result = run_worker(self.recovery, RecoveryContext(self.db))
        self.assertEqual(result["outcome"], "not_committed")
        self.assertEqual(len(context.embedding_calls), 1)

    def test_recovery_journal_index_migration_preserves_existing_receipt(self):
        from support import ROOT

        connection = self.db.connection
        connection.execute("DROP INDEX relevance_local_vector_operations_generation")
        connection.execute("DROP INDEX relevance_local_vector_batches_operation")
        tables = (
            "relevance_local_vector_generations",
            "relevance_local_vector_operations",
            "relevance_local_vector_batches",
        )
        before = {
            table: connection.execute(f"SELECT * FROM {table}").fetchall() for table in tables
        }
        migration = ROOT / "migrations" / "003_recovery_journal_indexes.sql"
        connection.executescript(migration.read_text())
        self.assertEqual(
            {table: connection.execute(f"SELECT * FROM {table}").fetchall() for table in tables},
            before,
        )
        self.db.close()
        self.db = ProviderDatabase(self.path)
        result = run_worker(self.recovery, RecoveryContext(self.db))
        self.assertEqual(result["outcome"], "not_committed")

    def test_large_unrelated_journal_does_not_consume_recovery_work_budget(self):
        from support import identifier_uuid

        connection = self.db.connection
        columns = [
            row[1]
            for row in connection.execute("PRAGMA table_info(relevance_local_vector_generations)")
        ]
        generation = dict(
            zip(
                columns,
                connection.execute("SELECT * FROM relevance_local_vector_generations").fetchone(),
                strict=True,
            )
        )
        generation.update(index_generation=99, state="abandoned")
        connection.execute(
            "INSERT INTO relevance_local_vector_generations ("
            + ",".join(columns)
            + ") VALUES ("
            + ",".join("?" for _ in columns)
            + ")",
            tuple(generation[column] for column in columns),
        )
        rows = [
            (identifier_uuid(10_000 + index), "sha256:" + f"{index:064x}")
            for index in range(20_000)
        ]
        connection.execute("BEGIN IMMEDIATE")
        connection.executemany(
            "INSERT INTO relevance_local_vector_operations "
            "(operation_id, operation_digest, request_digest, operation_kind, batch_digest, "
            "projection_key, index_generation, state, response_payload) "
            "SELECT ?, operation_digest, request_digest, operation_kind, ?, projection_key, "
            "99, 'completed', '{}' FROM relevance_local_vector_operations WHERE operation_id = ?",
            ((*row, self.first.payload["operation_id"]) for row in rows),
        )
        connection.executemany(
            "INSERT INTO relevance_local_vector_batches "
            "(operation_id, batch_digest, request_digest, projection_key, index_generation, "
            "indexed_through_revision, response_payload) SELECT ?, ?, request_digest, "
            "projection_key, 99, 0, '{}' FROM relevance_local_vector_batches WHERE operation_id = ?",
            ((*row, self.first.payload["operation_id"]) for row in rows),
        )
        connection.execute("COMMIT")
        callbacks = 0

        def bounded_work():
            nonlocal callbacks
            callbacks += 1
            return callbacks > 50

        # Limit only recovery statements; the fixture's full foreign-key audit
        # deliberately scans retained history and is outside the proof budget.
        original_transaction = self.db.with_transaction

        def bounded_transaction(work):
            def bounded(database):
                connection.set_progress_handler(bounded_work, 1000)
                try:
                    return work(database)
                finally:
                    connection.set_progress_handler(None, 0)

            return original_transaction(bounded)

        self.db.with_transaction = bounded_transaction
        try:
            result = run_worker(self.recovery, RecoveryContext(self.db))
        finally:
            self.db.with_transaction = original_transaction
        self.assertEqual(result["outcome"], "not_committed")
        self.assertLessEqual(callbacks, 50)
