import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from support import (
    AUTHORITY_BINDING_DIGEST,
    PRIVACY_SCOPE_DIGEST,
    PROVIDER_RUNTIME_ARTIFACT_DIGEST,
    TENANT_SCOPE_DIGEST,
    ProviderDatabase,
    QueryContext,
    WorkerContext,
    base_generation_from_worker,
    digest,
    projection_item,
    query_request,
    ranking_from_worker,
    run_query,
    run_worker,
    worker_request,
)

from relevance_local_vector import compaction
from relevance_local_vector.query import _DOCUMENT_CACHE
from relevance_local_vector.ranking import parse_base_generation
from relevance_local_vector.store import journal, load_generation
from relevance_local_vector.validation import (
    LocalVectorRelevanceError,
    canonical_digest,
    canonical_json,
)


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

    def lineage_fixture(self, *, earlier_receipts=0):
        final, _ = self.build(1)
        self.database.connection.execute(
            "UPDATE relevance_local_vector_operations SET operation_id='final-receipt' "
            "WHERE operation_kind='finalize'"
        )
        for index in range(earlier_receipts):
            payload = dict(final, indexed_through_revision=index + 100)
            self.database.connection.execute(
                "INSERT INTO relevance_local_vector_operations "
                "SELECT ?,operation_digest,request_digest,operation_kind,batch_digest,"
                "projection_key,index_generation,embedding_was_dispatched,state,? "
                "FROM relevance_local_vector_operations WHERE operation_id='final-receipt'",
                (f"earlier-{index:05}", canonical_json(payload)),
            )
        key = self.database.scalar("SELECT projection_key FROM relevance_local_vector_generations")
        generation = self.database.with_transaction(
            lambda database: load_generation(database, projection_key=key, index_generation=1)
        )
        payload = base_generation_from_worker(final)
        names = (
            "projection_key",
            "provider_id",
            "corpus_id",
            "source_authority_id",
            "target_authority_id",
            "source_plugin_id",
            "privacy_scope_digest",
            "tenant_scope_digest",
            "authority_binding_digest",
            "provider_runtime_artifact_digest",
            "maintenance_route_digest",
            "projection_space_digest",
        )
        return {
            **{name: getattr(generation, name) for name in names},
            "base_generation": parse_base_generation(
                payload, expected_digest=canonical_digest(payload)
            ),
        }

    def test_ready_lineage_first_receipt_uses_one_bounded_snapshot(self):
        arguments = self.lineage_fixture()
        with patch.object(
            self.database, "with_transaction", wraps=self.database.with_transaction
        ) as transactions:
            lineage = journal.load_ready_generation_chain(self.database, **arguments)
        self.assertEqual([generation.index_generation for generation in lineage], [1])
        self.assertEqual(transactions.call_count, 1)

    def test_ready_lineage_full_first_receipt_page_fits_combined_host_bounds(self):
        arguments = self.lineage_fixture(earlier_receipts=127)
        with patch.object(
            self.database, "with_transaction", wraps=self.database.with_transaction
        ) as transactions:
            self.assertEqual(
                len(journal.load_ready_generation_chain(self.database, **arguments)), 1
            )
        self.assertEqual(transactions.call_count, 1)

    def test_ready_lineage_later_receipt_keeps_paging_and_final_revalidation(self):
        arguments = self.lineage_fixture(earlier_receipts=128)
        with patch.object(
            self.database, "with_transaction", wraps=self.database.with_transaction
        ) as transactions:
            self.assertEqual(
                len(journal.load_ready_generation_chain(self.database, **arguments)), 1
            )
        self.assertEqual(transactions.call_count, 3)

    def test_ready_lineage_oversized_snapshot_keeps_host_byte_ceiling_without_retry(self):
        arguments = self.lineage_fixture(earlier_receipts=127)
        self.database.connection.execute(
            "UPDATE relevance_local_vector_operations SET response_payload=? "
            "WHERE operation_kind='finalize'",
            (canonical_json({"oversized": "x" * 8192}),),
        )
        with (
            patch.object(
                self.database, "with_transaction", wraps=self.database.with_transaction
            ) as transactions,
            self.assertRaisesRegex(AssertionError, "transaction result-byte bound exceeded"),
        ):
            journal.load_ready_generation_chain(self.database, **arguments)
        self.assertEqual(transactions.call_count, 1)

    def test_ready_lineage_paged_receipt_generation_drift_is_rejected(self):
        arguments = self.lineage_fixture(earlier_receipts=128)
        original = self.database.with_transaction
        calls = 0

        def mutate_after_second_snapshot(work):
            nonlocal calls
            result = original(work)
            calls += 1
            if calls == 2:
                self.database.connection.execute(
                    "UPDATE relevance_local_vector_generations SET indexed_through_revision=0"
                )
            return result

        with (
            patch.object(
                self.database, "with_transaction", side_effect=mutate_after_second_snapshot
            ),
            self.assertRaises(LocalVectorRelevanceError),
        ):
            journal.load_ready_generation_chain(self.database, **arguments)
        self.assertEqual(calls, 2)

    def test_ready_lineage_missing_or_malformed_receipt_never_proves_base(self):
        arguments = self.lineage_fixture()
        for payload in ('{"unrelated":true}', "{malformed"):
            with self.subTest(payload=payload):
                self.database.connection.execute(
                    "UPDATE relevance_local_vector_operations SET response_payload=? "
                    "WHERE operation_kind='finalize'",
                    (payload,),
                )
                with self.assertRaises(LocalVectorRelevanceError):
                    journal.load_ready_generation_chain(self.database, **arguments)

    def test_ready_lineage_first_page_counts_towards_scan_ceiling(self):
        arguments = self.lineage_fixture(earlier_receipts=128)
        with (
            patch.object(journal, "MAX_RECEIPT_SCAN_ROWS", 128),
            patch.object(
                self.database, "with_transaction", wraps=self.database.with_transaction
            ) as transactions,
            self.assertRaises(LocalVectorRelevanceError),
        ):
            journal.load_ready_generation_chain(self.database, **arguments)
        self.assertEqual(transactions.call_count, 1)

    def test_ready_lineage_scope_drift_fails_before_reading_receipts(self):
        arguments = self.lineage_fixture()
        arguments["privacy_scope_digest"] = digest("9")
        with (
            patch.object(
                journal, "load_finalize_receipt_page", side_effect=AssertionError("receipt read")
            ),
            self.assertRaises(LocalVectorRelevanceError),
        ):
            journal.load_ready_generation_chain(self.database, **arguments)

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
                8,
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

    def cross_route(self, base, *, generation=3, revision=2):
        handoff = {
            "base_generation_digest": canonical_digest(base),
            "authority_binding_digest": AUTHORITY_BINDING_DIGEST,
            "privacy_scope_digest": PRIVACY_SCOPE_DIGEST,
            "tenant_scope_digest": TENANT_SCOPE_DIGEST,
            "provider_runtime_artifact_digest": PROVIDER_RUNTIME_ARTIFACT_DIGEST,
        }
        common = {
            "index_generation": generation,
            "target_corpus_revision": revision,
            "base_generation": base,
            "maintenance_route": digest("6"),
            "privacy_scope_digest": digest("2"),
            "tenant_scope_digest": digest("3"),
            "authority_binding_digest": digest("4"),
            "provider_runtime_artifact_digest": digest("5"),
        }
        return common, handoff

    def current_query(self, final, common):
        return query_request(
            ranking=ranking_from_worker(final),
            corpus_revision=common["target_corpus_revision"],
            **{
                key: common[key]
                for key in (
                    "privacy_scope_digest",
                    "tenant_scope_digest",
                    "authority_binding_digest",
                    "provider_runtime_artifact_digest",
                )
            },
        )

    def test_cross_route_seed_copies_exact_vectors_and_tombstones_to_current_partition(self):
        retained = projection_item(stable=10, version=11, text="retained")
        removed = projection_item(stable=20, version=21, text="removed")
        replaced = projection_item(stable=30, version=31, text="before")
        replacement = projection_item(stable=30, version=32, text="after")
        first, _ = self.build(1, items=(retained, removed, replaced))
        old_final, _ = self.build(
            2,
            items=(replacement,),
            tombstones=({"target": removed["target"], "facet": removed["facet"]},),
            base=base_generation_from_worker(first),
        )
        old_rows = self.database.connection.execute(
            "SELECT * FROM relevance_local_vector_documents ORDER BY index_generation,target_brane_id"
        ).fetchall()
        raw = self.database.connection.execute(
            "SELECT vector_data,claim_payload,source_corpus_revision FROM relevance_local_vector_documents "
            "WHERE target_version_brane_id=?",
            (retained["target"]["version_brane_id"],),
        ).fetchone()
        common, handoff = self.cross_route(base_generation_from_worker(old_final))
        # New authority cannot query an old partition directly.
        query_context = QueryContext(self.database, query_vector=(1.0, 0.0, 0.0))
        denied = run_query(self.current_query(old_final, common), query_context)
        self.assertEqual(denied["state"], "unavailable")
        self.assertEqual(query_context.embedding_calls, 0)
        context = WorkerContext(self.database, document_vectors={})
        seed = worker_request(
            operation=30, operation_kind="seed", base_generation_handoff=handoff, **common
        )
        receipt = run_worker(seed, context)
        recovered = run_worker(
            worker_request(
                operation=30,
                operation_kind="seed",
                phase="recover_receipt",
                base_generation_handoff=handoff,
                **common,
            ),
            context,
        )
        self.assertEqual(receipt, recovered)
        final = run_worker(
            worker_request(operation=31, operation_kind="finalize", **common), context
        )
        self.assertEqual(context.embedding_calls, [])
        current = self.database.connection.execute(
            "SELECT vector_data,claim_payload,source_corpus_revision FROM relevance_local_vector_documents "
            "WHERE index_generation=3 AND target_version_brane_id=?",
            (retained["target"]["version_brane_id"],),
        ).fetchone()
        self.assertEqual(tuple(current), tuple(raw))
        self.assertEqual(
            self.database.scalar(
                "SELECT tombstoned_at_revision FROM relevance_local_vector_tombstones WHERE index_generation=3"
            ),
            2,
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT inherited_state_materialized FROM relevance_local_vector_generations WHERE index_generation=3"
            ),
            1,
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(DISTINCT projection_key) FROM relevance_local_vector_generations"
            ),
            2,
        )
        self.assertEqual(
            self.database.connection.execute(
                "SELECT * FROM relevance_local_vector_documents WHERE index_generation<3 "
                "ORDER BY index_generation,target_brane_id"
            ).fetchall(),
            old_rows,
        )
        self.database.close()
        self.database = ProviderDatabase(self.path)
        result = run_query(
            self.current_query(final, common),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )
        self.assertEqual(result["state"], "ready")
        self.assertCountEqual(
            [claim["target"] for claim in result["claims"]],
            [retained["target"], replacement["target"]],
        )
        # A same-route successor inherits only the materialized current generation.
        common.update(index_generation=4, base_generation=base_generation_from_worker(final))
        context = WorkerContext(self.database, document_vectors={})
        run_worker(worker_request(operation=40, operation_kind="seed", **common), context)
        newest = run_worker(
            worker_request(operation=41, operation_kind="finalize", **common), context
        )
        result = run_query(
            self.current_query(newest, common),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )
        self.assertEqual(result["state"], "ready")
        self.assertEqual(context.embedding_calls, [])

    def test_cross_route_seed_rejects_unattested_or_wrong_old_coordinates(self):
        item = projection_item(stable=10, version=11, text="retained")
        final, _ = self.build(1, items=(item,))
        common, handoff = self.cross_route(
            base_generation_from_worker(final), generation=2, revision=1
        )
        cases = [None, handoff | {"extra": digest("a")}]
        cases.extend(handoff | {field: digest("a")} for field in handoff)
        for supplied in cases:
            with self.subTest(handoff=supplied), self.assertRaises(LocalVectorRelevanceError):
                run_worker(
                    worker_request(
                        operation=20,
                        operation_kind="seed",
                        base_generation_handoff=supplied,
                        **common,
                    ),
                    WorkerContext(self.database, document_vectors={}),
                )
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM relevance_local_vector_generations"), 1
        )
        from relevance_local_vector import maintenance

        context = WorkerContext(self.database, document_vectors={})
        request = worker_request(
            operation=20, operation_kind="seed", base_generation_handoff=handoff, **common
        )
        with patch.object(maintenance, "maintain_host_projection", return_value=None):
            run_worker(request, context)
        context.operation_binding_context.base_generation_handoff = None
        with self.assertRaises(LocalVectorRelevanceError):
            maintenance.maintain_host_projection(request, context)
        self.assertEqual(context.embedding_calls, [])

    def test_cross_route_seed_keeps_source_vector_and_recipe_fences(self):
        item = projection_item(stable=10, version=11, text="retained")
        final, _ = self.build(1, items=(item,))
        common, handoff = self.cross_route(
            base_generation_from_worker(final), generation=2, revision=1
        )
        for change in (
            {"source_authority_id": "tests.other.source/corpus"},
            {"corpus_id": "other.corpus"},
            {"dimensions": 4},
            {"hnsw": True},
        ):
            with self.subTest(change=change), self.assertRaises(LocalVectorRelevanceError):
                run_worker(
                    worker_request(
                        operation=20,
                        operation_kind="seed",
                        base_generation_handoff=handoff,
                        **(common | change),
                    ),
                    WorkerContext(self.database, document_vectors={}),
                )
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM relevance_local_vector_generations"), 1
        )
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(
                    operation=21,
                    operation_kind="finalize",
                    base_generation_handoff=handoff,
                    **common,
                ),
                WorkerContext(self.database, document_vectors={}),
            )

    def test_interrupted_cross_partition_copy_remains_unqueryable_and_model_free(self):
        items = tuple(
            projection_item(stable=100 + i, version=200 + i, text=str(i)) for i in range(20)
        )
        final, _ = self.build(1, items=items)
        common, handoff = self.cross_route(
            base_generation_from_worker(final), generation=2, revision=1
        )
        context = WorkerContext(self.database, document_vectors={})
        original = compaction._copy_page
        calls = 0

        def interrupted(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("interrupted cross-route copy")
            return original(*args, **kwargs)

        with (
            patch.object(compaction, "_copy_page", side_effect=interrupted),
            self.assertRaises(LocalVectorRelevanceError),
        ):
            run_worker(
                worker_request(
                    operation=20,
                    operation_kind="seed",
                    base_generation_handoff=handoff,
                    **common,
                ),
                context,
            )
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_documents WHERE index_generation=2"
            ),
            8,
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT inherited_state_materialized FROM relevance_local_vector_generations WHERE index_generation=2"
            ),
            0,
        )
        self.database.close()
        self.database = ProviderDatabase(self.path)
        context = WorkerContext(self.database, document_vectors={})
        recovery = run_worker(
            worker_request(
                operation=20,
                operation_kind="seed",
                phase="recover_receipt",
                base_generation_handoff=handoff,
                **common,
            ),
            context,
        )
        self.assertEqual(recovery["outcome"], "not_committed")
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_generations WHERE index_generation=2"
            ),
            "abandoned",
        )
        common["index_generation"] = 3
        run_worker(
            worker_request(
                operation=30, operation_kind="seed", base_generation_handoff=handoff, **common
            ),
            context,
        )
        ready = run_worker(
            worker_request(operation=31, operation_kind="finalize", **common), context
        )
        self.assertEqual(ready["readiness"], "ready")
        self.assertEqual(context.embedding_calls, [])

    def test_cross_partition_copy_commit_failure_keeps_flag_and_receipt_atomic(self):
        from relevance_local_vector import maintenance

        items = tuple(
            projection_item(stable=100 + i, version=200 + i, text=str(i)) for i in range(12)
        )
        final, _ = self.build(1, items=items)
        common, handoff = self.cross_route(
            base_generation_from_worker(final), generation=2, revision=1
        )
        context = WorkerContext(self.database, document_vectors={})
        with (
            patch.object(
                maintenance, "complete_operation", side_effect=RuntimeError("commit failed")
            ),
            self.assertRaises(LocalVectorRelevanceError),
        ):
            run_worker(
                worker_request(
                    operation=20, operation_kind="seed", base_generation_handoff=handoff, **common
                ),
                context,
            )
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_documents WHERE index_generation=2"
            ),
            12,
        )
        row = self.database.connection.execute(
            "SELECT state,inherited_state_materialized FROM relevance_local_vector_generations "
            "WHERE index_generation=2"
        ).fetchone()
        self.assertEqual(tuple(row), ("building", 0))
        recovery = run_worker(
            worker_request(
                operation=20,
                operation_kind="seed",
                phase="recover_receipt",
                base_generation_handoff=handoff,
                **common,
            ),
            context,
        )
        self.assertEqual(recovery["outcome"], "not_committed")
        self.assertEqual(context.embedding_calls, [])
