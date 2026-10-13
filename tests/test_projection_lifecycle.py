from __future__ import annotations

import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from branespace.plugin_api.contracts.relevance.query_v1 import RelevanceQueryResponse
from support import (
    PRIVACY_SCOPE_DIGEST,
    QUERY_PROVIDER_ID,
    HostEmbeddingUnavailable,
    ProviderDatabase,
    QueryContext,
    RecoveryContext,
    WorkerContext,
    base_generation_from_worker,
    digest,
    dump_database,
    projection_item,
    query_request,
    ranking_from_worker,
    run_query,
    run_worker,
    tombstone_for,
    worker_request,
)

from relevance_local_vector.maintenance import _parse_request, maintain_host_projection
from relevance_local_vector.query import _require_route
from relevance_local_vector.store import ensure_building_generation
from relevance_local_vector.validation import (
    LocalVectorRelevanceError,
    canonical_digest,
    canonical_json,
)


class ProjectionLifecycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary.name) / "provider.sqlite3"
        self.database = ProviderDatabase(self.database_path)

    def tearDown(self) -> None:
        self.database.close()
        self.temporary.cleanup()

    def _build_generation(
        self,
        *,
        items: list[dict[str, object]],
        vectors: dict[str, tuple[float, float, float]],
        target_revision: int = 1,
    ) -> dict[str, object]:
        context = WorkerContext(self.database, document_vectors=vectors)
        run_worker(
            worker_request(
                operation=1,
                operation_kind="apply",
                target_corpus_revision=target_revision,
                indexed_through_revision=target_revision,
                items=items,
            ),
            context,
        )
        return run_worker(
            worker_request(
                operation=2,
                operation_kind="finalize",
                target_corpus_revision=target_revision,
            ),
            context,
        )

    def test_dense_lexical_payloads_fit_host_transaction_and_page_byte_limits(self):
        text = " ".join(f"term{index}" for index in range(2000))
        items = [projection_item(stable=8000 + i, version=9000 + i, text=text) for i in range(20)]
        finalized = self._build_generation(items=items, vectors={text: (1.0, 0.0, 0.0)})
        response = run_query(
            query_request(ranking=ranking_from_worker(finalized)),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )
        self.assertEqual(response["state"], "ready")
        self.assertTrue(response["claims"])
        self.assertEqual(dump_database(self.database)["documents"], 20)

    def test_source_custody_and_target_brane_authorities_cannot_be_conflated(self) -> None:
        swapped = worker_request(operation=75, operation_kind="apply")
        swapped.payload["source_authority_id"], swapped.payload["target_authority_id"] = (
            swapped.payload["target_authority_id"],
            swapped.payload["source_authority_id"],
        )
        context = WorkerContext(self.database, document_vectors={})

        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(swapped, context)

        request = worker_request(operation=76, operation_kind="apply")
        run_worker(request, context)
        self.assertNotEqual(
            request.payload["source_authority_id"],
            request.payload["target_authority_id"],
        )
        context.operation_binding_context.source_authority_id = request.payload[
            "target_authority_id"
        ]
        with self.assertRaises(LocalVectorRelevanceError):
            maintain_host_projection(request, context)

    def test_exact_cosine_ranking_is_deterministic_and_contract_valid(self) -> None:
        first = projection_item(stable=10, version=11, text="first")
        second = projection_item(stable=12, version=13, text="second")
        third = projection_item(stable=14, version=15, text="third")
        finalized = self._build_generation(
            items=[third, second, first],
            vectors={
                "first": (1.0, 0.0, 0.0),
                "second": (0.8, 0.6, 0.0),
                "third": (0.0, 1.0, 0.0),
            },
        )
        request = query_request(ranking=ranking_from_worker(finalized), maximum=3)
        context = QueryContext(self.database, query_vector=(1.0, 0.0, 0.0))

        first_response = run_query(request, context)
        second_response = run_query(request, context)

        self.assertEqual(first_response, second_response)
        parsed = RelevanceQueryResponse.from_payload(first_response)
        self.assertEqual(parsed.payload["state"], "ready")
        self.assertEqual(parsed.payload["coverage"], "complete")
        self.assertEqual(
            [claim["target"]["brane_id"] for claim in parsed.claims],
            [
                first["target"]["brane_id"],
                second["target"]["brane_id"],
                third["target"]["brane_id"],
            ],
        )
        self.assertEqual(
            [claim["score"]["value"] for claim in parsed.claims],
            ["0.3", "0.240000004", "0"],
        )
        self.assertEqual(context.embedding_calls, 2)

    def test_sparse_wide_target_set_is_paged_by_generation_not_by_target_class(self) -> None:
        included = projection_item(stable=16, version=17, text="included")
        excluded = projection_item(
            stable=18,
            version=19,
            text="excluded",
            facet_declaration_digest=digest("3"),
        )
        finalized = self._build_generation(
            items=[included, excluded],
            vectors={
                "included": (0.0, 1.0, 0.0),
                "excluded": (1.0, 0.0, 0.0),
            },
        )
        target_classes = [
            {
                "source_plugin_id": included["facet"]["source_plugin_id"],
                "brane_type_id": included["target"]["brane_type_id"],
                "version_brane_type_id": included["target"]["version_brane_type_id"],
                "facet_id": included["facet"]["facet_id"],
                "facet_declaration_digest": included["facet"]["facet_declaration_digest"],
            }
        ]
        target_classes.extend(
            {
                "source_plugin_id": included["facet"]["source_plugin_id"],
                "brane_type_id": included["target"]["brane_type_id"],
                "version_brane_type_id": included["target"]["version_brane_type_id"],
                "facet_id": included["facet"]["facet_id"],
                "facet_declaration_digest": f"sha256:{index:064x}",
            }
            for index in range(1, 64)
        )
        request = query_request(
            ranking=ranking_from_worker(finalized),
            target_classes=target_classes,
        )
        context = QueryContext(self.database, query_vector=(1.0, 0.0, 0.0))
        original_transaction = self.database.with_transaction
        transaction_count = 0

        def count_transaction(work):
            nonlocal transaction_count
            transaction_count += 1
            return original_transaction(work)

        self.database.with_transaction = count_transaction
        try:
            response = run_query(request, context)
        finally:
            self.database.with_transaction = original_transaction

        self.assertEqual(response["state"], "ready")
        self.assertEqual(
            [claim["target"] for claim in response["claims"]],
            [included["target"]],
        )
        self.assertEqual(transaction_count, 3)

    def test_restart_rebuilds_from_durable_sqlite_projection(self) -> None:
        item = projection_item(stable=20, version=21, text="durable")
        finalized = self._build_generation(
            items=[item],
            vectors={"durable": (0.0, 1.0, 0.0)},
        )
        ranking = ranking_from_worker(finalized)
        self.database.close()
        self.database = ProviderDatabase(self.database_path)

        response = run_query(
            query_request(ranking=ranking),
            QueryContext(self.database, query_vector=(0.0, 1.0, 0.0)),
        )

        self.assertEqual(response["state"], "ready")
        self.assertEqual(response["claims"][0]["target"], item["target"])
        self.assertEqual(dump_database(self.database)["documents"], 1)

    def test_embedding_outcome_unknown_freezes_without_payload_redispatch(self) -> None:
        item = projection_item(stable=30, version=31, text="retry")
        request = worker_request(
            operation=3,
            operation_kind="apply",
            items=[item],
        )
        crashing = WorkerContext(
            self.database,
            document_vectors={"retry": (1.0, 0.0, 0.0)},
            fail_embedding=True,
        )

        with self.assertRaises(HostEmbeddingUnavailable):
            run_worker(request, crashing)

        recovery_request = worker_request(
            operation=3,
            operation_kind="apply",
            phase="recover_receipt",
        )
        unresolved = run_worker(recovery_request, crashing)

        self.assertEqual(dump_database(self.database)["documents"], 0)
        self.assertEqual(unresolved["outcome"], "outcome_unknown")
        self.assertEqual(unresolved["operation_state"], "effect_unresolved")
        self.assertEqual(unresolved["operation_digest"], request.payload["operation_digest"])
        self.assertEqual(
            unresolved["recovery_request_digest"],
            canonical_digest(recovery_request.payload),
        )
        self.assertEqual(crashing.embedding_calls, [("retry",)])
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_operations WHERE operation_id = ?",
                (request.payload["operation_id"],),
            ),
            "effect_unresolved",
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_generations "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            "building",
        )
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        recovered = RecoveryContext(self.database)

        replay = run_worker(recovery_request, recovered)

        self.assertEqual(replay, unresolved)
        execution_context = WorkerContext(self.database, document_vectors={})
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(request, execution_context)
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(operation=30, operation_kind="finalize"),
                execution_context,
            )
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(
                    operation=300,
                    operation_kind="apply",
                    index_generation=2,
                    items=[projection_item(stable=30, version=32, text="successor")],
                ),
                execution_context,
            )
        self.assertEqual(execution_context.embedding_calls, [])

    def test_recovery_rejects_operation_digest_mismatch_without_aborting(self) -> None:
        request = worker_request(
            operation=38,
            operation_kind="apply",
            items=[projection_item(stable=38, version=39, text="digest-bound")],
        )
        context = WorkerContext(
            self.database,
            document_vectors={"digest-bound": (1.0, 0.0, 0.0)},
            fail_embedding=True,
        )
        with self.assertRaises(HostEmbeddingUnavailable):
            run_worker(request, context)

        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(
                    operation=38,
                    operation_kind="apply",
                    phase="recover_receipt",
                    operation_digest=digest("f"),
                ),
                context,
            )

        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_operations WHERE operation_id = ?",
                (request.payload["operation_id"],),
            ),
            "embedding_dispatched",
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_generations "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            "building",
        )
        unresolved = run_worker(
            worker_request(
                operation=38,
                operation_kind="apply",
                phase="recover_receipt",
            ),
            context,
        )
        self.assertEqual(unresolved["operation_state"], "effect_unresolved")
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(request, context)
        self.assertEqual(context.embedding_calls, [("digest-bound",)])

    def test_newer_generation_retires_model_effect_free_build_after_restart(self) -> None:
        stale_request = worker_request(
            operation=31,
            operation_kind="apply",
            index_generation=1,
        )
        crashing = WorkerContext(self.database, document_vectors={})
        original_transaction = self.database.with_transaction
        calls = 0

        def fail_before_model_free_completion(work):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("simulated process loss before completion")
            return original_transaction(work)

        self.database.with_transaction = fail_before_model_free_completion
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(stale_request, crashing)
        self.database.with_transaction = original_transaction

        recovery_request = worker_request(
            operation=31,
            operation_kind="apply",
            index_generation=1,
            phase="recover_receipt",
        )
        aborted = run_worker(recovery_request, crashing)
        self.assertEqual(aborted["outcome"], "not_committed")
        self.assertEqual(aborted["operation_state"], "aborted")
        self.assertEqual(crashing.embedding_calls, [])

        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        current_item = projection_item(stable=32, version=34, text="current build")
        current_context = WorkerContext(
            self.database,
            document_vectors={"current build": (0.0, 1.0, 0.0)},
        )
        run_worker(
            worker_request(
                operation=32,
                operation_kind="apply",
                index_generation=2,
                items=[current_item],
            ),
            current_context,
        )
        finalized = run_worker(
            worker_request(
                operation=35,
                operation_kind="finalize",
                index_generation=2,
            ),
            current_context,
        )

        states = self.database.connection.execute(
            "SELECT index_generation, state FROM relevance_local_vector_generations "
            "ORDER BY index_generation"
        ).fetchall()
        self.assertEqual(states, [(1, "abandoned"), (2, "ready")])
        self.assertEqual(finalized["readiness"], "ready")
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(stale_request, crashing)
        recovery_context = WorkerContext(self.database, document_vectors={})
        self.assertEqual(run_worker(recovery_request, recovery_context), aborted)
        self.assertEqual(recovery_context.embedding_calls, [])

    def test_completed_apply_receipt_recovers_after_restart_without_source_payload(self) -> None:
        item = projection_item(stable=34, version=35, text="committed")
        execute = worker_request(
            operation=33,
            operation_kind="apply",
            items=[item],
            batch=133,
        )
        first_context = WorkerContext(
            self.database,
            document_vectors={"committed": (1.0, 0.0, 0.0)},
        )
        committed = run_worker(execute, first_context)
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        recovered_context = RecoveryContext(self.database)
        recovery = worker_request(
            operation=33,
            operation_kind="apply",
            batch=133,
            phase="recover_receipt",
        )

        recovered = run_worker(recovery, recovered_context)

        self.assertEqual(recovered, committed)
        self.assertEqual(dump_database(self.database)["documents"], 1)
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_operations WHERE operation_id = ?",
                (execute.payload["operation_id"],),
            ),
            "completed",
        )

    def test_partial_internal_chunk_recovery_freezes_without_reembedding(self) -> None:
        items = [
            projection_item(
                stable=3_000 + index,
                version=4_000 + index,
                text=f"chunk-replay-{index:02d}",
            )
            for index in range(20)
        ]
        vectors = {item["document_text"]: (1.0, 0.0, 0.0) for item in items}
        request = worker_request(
            operation=34,
            operation_kind="apply",
            batch=134,
            items=items,
        )
        context = WorkerContext(self.database, document_vectors=vectors)
        original_transaction = self.database.with_transaction
        calls = 0

        def fail_before_second_chunk(work):
            nonlocal calls
            calls += 1
            if calls == 4:
                raise RuntimeError("simulated process loss between internal chunks")
            return original_transaction(work)

        self.database.with_transaction = fail_before_second_chunk
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(request, context)
        self.database.with_transaction = original_transaction

        self.assertEqual(dump_database(self.database)["documents"], 8)
        self.assertEqual(
            self.database.scalar(
                "SELECT indexed_through_revision FROM relevance_local_vector_generations "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            0,
        )
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        recovered = RecoveryContext(self.database)
        recovery_request = worker_request(
            operation=34,
            operation_kind="apply",
            batch=134,
            phase="recover_receipt",
        )

        unresolved = run_worker(recovery_request, recovered)
        replay = run_worker(recovery_request, recovered)

        self.assertEqual(unresolved["outcome"], "outcome_unknown")
        self.assertEqual(unresolved["operation_state"], "effect_unresolved")
        self.assertEqual(replay, unresolved)
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_operations WHERE operation_id = ?",
                (request.payload["operation_id"],),
            ),
            "effect_unresolved",
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_generations "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            "building",
        )
        late_execute = WorkerContext(self.database, document_vectors={})
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(request, late_execute)
        self.assertEqual(late_execute.embedding_calls, [])

        successor = WorkerContext(self.database, document_vectors={})
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(
                    operation=36,
                    operation_kind="apply",
                    index_generation=2,
                    batch=136,
                    items=items,
                ),
                successor,
            )
        self.assertEqual(successor.embedding_calls, [])

    def test_pre_reservation_failure_recovers_not_committed_after_restart(self) -> None:
        item = projection_item(stable=3_100, version=4_100, text="never dispatched")
        request = worker_request(
            operation=340,
            operation_kind="apply",
            batch=340,
            items=[item],
        )
        context = WorkerContext(
            self.database,
            document_vectors={"never dispatched": (1.0, 0.0, 0.0)},
        )
        original_transaction = self.database.with_transaction

        def fail_before_reservation(_work):
            raise RuntimeError("simulated provider failure before reservation commit")

        self.database.with_transaction = fail_before_reservation
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(request, context)
        self.database.with_transaction = original_transaction

        self.assertEqual(dump_database(self.database)["generations"], 0)
        self.assertEqual(dump_database(self.database)["operations"], 0)
        self.assertEqual(context.embedding_calls, [])
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        recovered = WorkerContext(self.database, document_vectors={})
        recovery_request = worker_request(
            operation=340,
            operation_kind="apply",
            batch=340,
            phase="recover_receipt",
        )

        aborted = run_worker(recovery_request, recovered)
        replay = run_worker(recovery_request, recovered)

        self.assertEqual(aborted["outcome"], "not_committed")
        self.assertEqual(aborted["operation_state"], "aborted")
        self.assertEqual(replay, aborted)
        self.assertEqual(dump_database(self.database)["generations"], 0)
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_detached_recovery_outcomes "
                "WHERE operation_id = ?",
                (request.payload["operation_id"],),
            ),
            1,
        )
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(request, recovered)

        stale_target = WorkerContext(
            self.database,
            document_vectors={"never dispatched": (0.0, 0.0, 1.0)},
        )
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(
                    operation=343,
                    operation_kind="apply",
                    batch=343,
                    items=[item],
                ),
                stale_target,
            )
        self.assertEqual(stale_target.embedding_calls, [])

        successor = WorkerContext(
            self.database,
            document_vectors={"never dispatched": (0.0, 1.0, 0.0)},
        )
        run_worker(
            worker_request(
                operation=341,
                operation_kind="apply",
                index_generation=2,
                batch=341,
                items=[item],
            ),
            successor,
        )
        finalized = run_worker(
            worker_request(
                operation=342,
                operation_kind="finalize",
                index_generation=2,
            ),
            successor,
        )
        self.assertEqual(finalized["readiness"], "ready")
        self.assertEqual(successor.embedding_calls, [("never dispatched",)])

    def test_missing_operation_after_model_free_history_aborts_generation(self) -> None:
        context = WorkerContext(self.database, document_vectors={})
        completed = run_worker(
            worker_request(operation=350, operation_kind="apply", batch=350),
            context,
        )
        missing = worker_request(operation=351, operation_kind="finalize")
        original_transaction = self.database.with_transaction

        def fail_before_reservation(_work):
            raise RuntimeError("simulated finalize reservation rollback")

        self.database.with_transaction = fail_before_reservation
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(missing, context)
        self.database.with_transaction = original_transaction
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_operations WHERE operation_id = ?",
                (missing.payload["operation_id"],),
            ),
            0,
        )
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        recovered = WorkerContext(self.database, document_vectors={})
        recovery_request = worker_request(
            operation=351,
            operation_kind="finalize",
            phase="recover_receipt",
        )

        aborted = run_worker(recovery_request, recovered)

        self.assertEqual(aborted["outcome"], "not_committed")
        self.assertEqual(aborted["operation_state"], "aborted")
        self.assertEqual(recovered.embedding_calls, [])
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_generations "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            "abandoned",
        )
        completed_recovery = run_worker(
            worker_request(
                operation=350,
                operation_kind="apply",
                batch=350,
                phase="recover_receipt",
            ),
            recovered,
        )
        self.assertEqual(completed_recovery, completed)

    def test_missing_newer_generation_recovery_retires_model_free_prior_build(
        self,
    ) -> None:
        prior = worker_request(operation=380, operation_kind="apply", batch=380)
        context = WorkerContext(self.database, document_vectors={})
        original_transaction = self.database.with_transaction
        calls = 0

        def fail_prior_completion(work):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("simulated prior model-free build crash")
            return original_transaction(work)

        self.database.with_transaction = fail_prior_completion
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(prior, context)
        self.database.with_transaction = original_transaction
        self.database.close()
        self.database = ProviderDatabase(self.database_path)

        item = projection_item(stable=3_400, version=4_400, text="newer missing")
        newer = worker_request(
            operation=381,
            operation_kind="apply",
            index_generation=2,
            batch=381,
            items=[item],
        )
        newer_context = WorkerContext(
            self.database,
            document_vectors={"newer missing": (1.0, 0.0, 0.0)},
        )
        original_transaction = self.database.with_transaction

        def fail_newer_reservation(_work):
            raise RuntimeError("simulated newer reservation rollback")

        self.database.with_transaction = fail_newer_reservation
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(newer, newer_context)
        self.database.with_transaction = original_transaction
        recovery_request = worker_request(
            operation=381,
            operation_kind="apply",
            index_generation=2,
            batch=381,
            phase="recover_receipt",
        )

        aborted = run_worker(recovery_request, newer_context)

        self.assertEqual(aborted["outcome"], "not_committed")
        self.assertEqual(aborted["operation_state"], "aborted")
        self.assertEqual(newer_context.embedding_calls, [])
        states = self.database.connection.execute(
            "SELECT index_generation, state FROM relevance_local_vector_generations "
            "ORDER BY index_generation"
        ).fetchall()
        self.assertEqual(states, [(1, "building")])

        prior_aborted = run_worker(
            worker_request(
                operation=380,
                operation_kind="apply",
                batch=380,
                phase="recover_receipt",
            ),
            newer_context,
        )
        self.assertEqual(prior_aborted["outcome"], "not_committed")
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_generations "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            "abandoned",
        )

        successor = WorkerContext(
            self.database,
            document_vectors={"newer missing": (0.0, 1.0, 0.0)},
        )
        run_worker(
            worker_request(
                operation=382,
                operation_kind="apply",
                index_generation=3,
                batch=382,
                items=[item],
            ),
            successor,
        )
        finalized = run_worker(
            worker_request(
                operation=383,
                operation_kind="finalize",
                index_generation=3,
            ),
            successor,
        )
        self.assertEqual(finalized["readiness"], "ready")
        self.assertEqual(successor.embedding_calls, [("newer missing",)])

    def test_prior_completed_embedding_proves_later_missing_operation_safe_to_abort(self) -> None:
        item = projection_item(stable=3_200, version=4_200, text="known completion")
        context = WorkerContext(
            self.database,
            document_vectors={"known completion": (1.0, 0.0, 0.0)},
        )
        completed_request = worker_request(
            operation=360,
            operation_kind="apply",
            batch=360,
            items=[item],
        )
        completed = run_worker(completed_request, context)
        missing = worker_request(operation=361, operation_kind="finalize")
        original_transaction = self.database.with_transaction

        def fail_before_reservation(_work):
            raise RuntimeError("simulated later reservation rollback")

        self.database.with_transaction = fail_before_reservation
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(missing, context)
        self.database.with_transaction = original_transaction
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        recovered = WorkerContext(self.database, document_vectors={})
        recovery_request = worker_request(
            operation=361,
            operation_kind="finalize",
            phase="recover_receipt",
        )

        aborted = run_worker(recovery_request, recovered)
        replay = run_worker(recovery_request, recovered)
        completed_recovery = run_worker(
            worker_request(
                operation=360,
                operation_kind="apply",
                batch=360,
                phase="recover_receipt",
            ),
            recovered,
        )
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(completed_request, recovered)

        self.assertEqual(aborted["outcome"], "not_committed")
        self.assertEqual(aborted["operation_state"], "aborted")
        self.assertEqual(replay, aborted)
        self.assertEqual(completed_recovery, completed)
        self.assertEqual(recovered.embedding_calls, [])
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_generations "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            "abandoned",
        )
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(missing, recovered)
        self.assertEqual(recovered.embedding_calls, [])

    def test_known_completed_embedding_allows_newer_authorized_generation(self) -> None:
        first = projection_item(stable=3_500, version=4_500, text="known first")
        first_request = worker_request(
            operation=390,
            operation_kind="apply",
            batch=390,
            items=[first],
        )
        first_context = WorkerContext(
            self.database,
            document_vectors={"known first": (1.0, 0.0, 0.0)},
        )
        first_receipt = run_worker(first_request, first_context)
        self.database.close()
        self.database = ProviderDatabase(self.database_path)

        second = projection_item(stable=3_500, version=4_501, text="authorized rebuild")
        second_context = WorkerContext(
            self.database,
            document_vectors={"authorized rebuild": (0.0, 1.0, 0.0)},
        )
        run_worker(
            worker_request(
                operation=391,
                operation_kind="apply",
                index_generation=2,
                batch=391,
                items=[second],
            ),
            second_context,
        )
        finalized = run_worker(
            worker_request(
                operation=392,
                operation_kind="finalize",
                index_generation=2,
            ),
            second_context,
        )
        first_recovery_context = WorkerContext(self.database, document_vectors={})
        recovered_first = run_worker(
            worker_request(
                operation=390,
                operation_kind="apply",
                batch=390,
                phase="recover_receipt",
            ),
            first_recovery_context,
        )

        self.assertEqual(recovered_first, first_receipt)
        self.assertEqual(first_recovery_context.embedding_calls, [])
        self.assertEqual(second_context.embedding_calls, [("authorized rebuild",)])
        self.assertEqual(finalized["readiness"], "ready")
        states = self.database.connection.execute(
            "SELECT index_generation, state FROM relevance_local_vector_generations "
            "ORDER BY index_generation"
        ).fetchall()
        self.assertEqual(states, [(1, "abandoned"), (2, "ready")])

    def test_prior_completed_embedding_plus_reserved_operation_allows_proven_abort(
        self,
    ) -> None:
        first = projection_item(stable=3_600, version=4_600, text="completed before reserve")
        context = WorkerContext(
            self.database,
            document_vectors={"completed before reserve": (1.0, 0.0, 0.0)},
        )
        run_worker(
            worker_request(
                operation=400,
                operation_kind="apply",
                batch=400,
                items=[first],
            ),
            context,
        )
        reserved_request = worker_request(
            operation=401,
            operation_kind="apply",
            batch=401,
        )
        original_transaction = self.database.with_transaction
        calls = 0

        def fail_reserved_completion(work):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("simulated loss after later reservation")
            return original_transaction(work)

        self.database.with_transaction = fail_reserved_completion
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(reserved_request, context)
        self.database.with_transaction = original_transaction
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_operations WHERE operation_id = ?",
                (reserved_request.payload["operation_id"],),
            ),
            "reserved",
        )
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        newer = WorkerContext(
            self.database,
            document_vectors={"completed before reserve": (0.0, 1.0, 0.0)},
        )

        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(
                    operation=402,
                    operation_kind="apply",
                    index_generation=2,
                    batch=402,
                    items=[first],
                ),
                newer,
            )
        self.assertEqual(newer.embedding_calls, [])

        recovery_request = worker_request(
            operation=401,
            operation_kind="apply",
            batch=401,
            phase="recover_receipt",
        )
        aborted = run_worker(recovery_request, newer)
        self.assertEqual(aborted["outcome"], "not_committed")
        self.assertEqual(aborted["operation_state"], "aborted")
        self.assertEqual(newer.embedding_calls, [])
        run_worker(
            worker_request(
                operation=403,
                operation_kind="apply",
                index_generation=2,
                batch=403,
                items=[first],
            ),
            newer,
        )
        self.assertEqual(newer.embedding_calls, [("completed before reserve",)])

    def test_recovery_wins_while_embedding_is_in_flight_and_rejects_late_writer(
        self,
    ) -> None:
        item = projection_item(stable=3_300, version=4_300, text="in flight")
        request = worker_request(
            operation=370,
            operation_kind="apply",
            batch=370,
            items=[item],
        )
        entered_embedding = threading.Event()
        release_embedding = threading.Event()
        worker_state: dict[str, object] = {}

        class BlockingWorkerContext(WorkerContext):
            def embed_documents(self, *, text_inputs, before_dispatch=None):
                before_dispatch()
                entered_embedding.set()
                if not release_embedding.wait(timeout=5):
                    raise AssertionError("test did not release blocked embedding")
                return super().embed_documents(text_inputs=text_inputs)

        def execute_in_parallel() -> None:
            database = ProviderDatabase(self.database_path)
            context = BlockingWorkerContext(
                database,
                document_vectors={"in flight": (1.0, 0.0, 0.0)},
            )
            worker_state["context"] = context
            try:
                worker_state["response"] = run_worker(request, context)
            except BaseException as error:
                worker_state["error"] = error
            finally:
                database.close()

        worker = threading.Thread(target=execute_in_parallel, daemon=True)
        worker.start()
        self.assertTrue(entered_embedding.wait(timeout=5))
        recovery_context = WorkerContext(self.database, document_vectors={})
        recovery_request = worker_request(
            operation=370,
            operation_kind="apply",
            batch=370,
            phase="recover_receipt",
        )
        try:
            unresolved = run_worker(recovery_request, recovery_context)
        finally:
            release_embedding.set()
            worker.join(timeout=5)

        self.assertFalse(worker.is_alive())
        self.assertEqual(unresolved["outcome"], "outcome_unknown")
        self.assertEqual(unresolved["operation_state"], "effect_unresolved")
        self.assertIsInstance(worker_state.get("error"), LocalVectorRelevanceError)
        self.assertNotIn("response", worker_state)
        blocking_context = worker_state["context"]
        self.assertEqual(blocking_context.embedding_calls, [("in flight",)])
        self.assertEqual(recovery_context.embedding_calls, [])
        self.assertEqual(dump_database(self.database)["documents"], 0)
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_operations WHERE operation_id = ?",
                (request.payload["operation_id"],),
            ),
            "effect_unresolved",
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_generations "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            "building",
        )
        self.assertEqual(run_worker(recovery_request, recovery_context), unresolved)
        self.assertEqual(recovery_context.embedding_calls, [])

    def test_max_document_batch_at_max_dimensions_respects_parameter_budget(self) -> None:
        dimensions = 8_192
        vector = (1.0,) + ((0.0,) * (dimensions - 1))
        items = [
            projection_item(
                stable=5_000 + index,
                version=6_000 + index,
                text=f"wide-{index:02d}",
            )
            for index in range(64)
        ]
        vectors = {item["document_text"]: vector for item in items}
        context = WorkerContext(
            self.database,
            document_vectors=vectors,
            dimensions=dimensions,
        )

        receipt = run_worker(
            worker_request(
                operation=35,
                operation_kind="apply",
                batch=135,
                items=items,
                dimensions=dimensions,
            ),
            context,
        )

        self.assertEqual(receipt["readiness"], "indexing")
        self.assertEqual(dump_database(self.database)["documents"], len(items))
        self.assertEqual(len(context.embedding_calls), 1)

    def test_max_tombstone_batch_respects_parameter_and_result_budgets(self) -> None:
        tombstones = [
            tombstone_for(
                projection_item(
                    stable=7_000 + index,
                    version=8_000 + index,
                    text=f"deleted-{index:03d}",
                )
            )
            for index in range(256)
        ]
        context = WorkerContext(self.database, document_vectors={})

        receipt = run_worker(
            worker_request(
                operation=36,
                operation_kind="apply",
                batch=136,
                tombstones=tombstones,
            ),
            context,
        )

        self.assertEqual(receipt["readiness"], "indexing")
        self.assertEqual(context.embedding_calls, [])
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM relevance_local_vector_tombstones"),
            len(tombstones),
        )

    def test_tombstone_wins_over_late_stale_upsert(self) -> None:
        item = projection_item(stable=40, version=41, text="deleted")
        context = WorkerContext(
            self.database,
            document_vectors={"deleted": (1.0, 0.0, 0.0)},
        )
        run_worker(
            worker_request(
                operation=4,
                operation_kind="apply",
                target_corpus_revision=2,
                indexed_through_revision=1,
                batch=104,
                items=[item],
            ),
            context,
        )
        tombstone_request = worker_request(
            operation=5,
            operation_kind="apply",
            target_corpus_revision=2,
            indexed_through_revision=2,
            batch=105,
            tombstones=[tombstone_for(item)],
        )
        first_receipt = run_worker(tombstone_request, context)
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        context = WorkerContext(
            self.database,
            document_vectors={"deleted": (1.0, 0.0, 0.0)},
        )
        replay_receipt = run_worker(tombstone_request, context)
        self.assertEqual(replay_receipt, first_receipt)
        run_worker(
            worker_request(
                operation=6,
                operation_kind="apply",
                target_corpus_revision=2,
                indexed_through_revision=1,
                batch=106,
                items=[item],
            ),
            context,
        )
        finalized = run_worker(
            worker_request(
                operation=7,
                operation_kind="finalize",
                target_corpus_revision=2,
            ),
            context,
        )

        response = run_query(
            query_request(ranking=ranking_from_worker(finalized), corpus_revision=2),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )

        self.assertEqual(response["claims"], [])
        self.assertEqual(dump_database(self.database)["documents"], 0)

    def test_replacement_supersedes_prior_version_across_restart_and_replay(self) -> None:
        original = projection_item(stable=44, version=45, text="original")
        replacement = projection_item(
            stable=44,
            version=46,
            text="replacement",
            evidence="4",
        )
        first_context = WorkerContext(
            self.database,
            document_vectors={
                "original": (1.0, 0.0, 0.0),
                "replacement": (0.0, 1.0, 0.0),
            },
        )
        run_worker(
            worker_request(
                operation=30,
                operation_kind="apply",
                target_corpus_revision=2,
                indexed_through_revision=1,
                batch=130,
                items=[original],
            ),
            first_context,
        )
        replacement_request = worker_request(
            operation=31,
            operation_kind="apply",
            target_corpus_revision=2,
            indexed_through_revision=2,
            batch=131,
            items=[replacement],
        )
        first_receipt = run_worker(replacement_request, first_context)
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        recovered = WorkerContext(self.database, document_vectors={})

        replay_receipt = run_worker(replacement_request, recovered)
        finalized = run_worker(
            worker_request(
                operation=32,
                operation_kind="finalize",
                target_corpus_revision=2,
            ),
            recovered,
        )
        response = run_query(
            query_request(
                ranking=ranking_from_worker(finalized),
                corpus_revision=2,
            ),
            QueryContext(self.database, query_vector=(0.0, 1.0, 0.0)),
        )

        self.assertEqual(replay_receipt, first_receipt)
        self.assertEqual(recovered.embedding_calls, [])
        self.assertEqual(dump_database(self.database)["documents"], 1)
        self.assertEqual(len(response["claims"]), 1)
        self.assertEqual(
            response["claims"][0]["target"]["version_brane_id"],
            replacement["target"]["version_brane_id"],
        )

    def test_lagging_generation_is_explicitly_stale(self) -> None:
        item = projection_item(stable=50, version=51, text="lagging")
        finalized = self._build_generation(
            items=[item],
            vectors={"lagging": (1.0, 0.0, 0.0)},
        )

        response = run_query(
            query_request(
                ranking=ranking_from_worker(finalized),
                corpus_revision=2,
            ),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )

        self.assertEqual(response["state"], "degraded")
        self.assertEqual(response["coverage"], "lagging")
        self.assertEqual(response["freshness"], "stale")
        self.assertEqual(response["indexed_through_revision"], 1)
        self.assertEqual(len(response["claims"]), 1)

    def test_large_generation_without_accelerator_reports_unavailable(self) -> None:
        first = projection_item(stable=60, version=61, text="large-a")
        second = projection_item(stable=62, version=63, text="large-b")
        context = WorkerContext(
            self.database,
            document_vectors={
                "large-a": (1.0, 0.0, 0.0),
                "large-b": (0.0, 1.0, 0.0),
            },
        )
        run_worker(
            worker_request(
                operation=8,
                operation_kind="apply",
                batch=108,
                items=[first, second],
                hnsw=True,
            ),
            context,
        )
        with patch(
            "relevance_local_vector.maintenance.accelerator_available",
            return_value=False,
        ):
            finalized = run_worker(
                worker_request(operation=9, operation_kind="finalize", hnsw=True),
                context,
            )
        self.assertEqual(finalized["readiness"], "unavailable")
        self.assertEqual(finalized["coverage"], "partial")
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_generations "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            "building",
        )

        with patch("relevance_local_vector.accelerator._USearchIndex", None):
            response = run_query(
                query_request(ranking=ranking_from_worker(finalized)),
                QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
            )

        self.assertEqual(response["state"], "unavailable")
        self.assertEqual(response["coverage"], "partial")
        self.assertEqual(response["claims"], [])

    def test_exact_profile_above_sealed_bound_stays_non_ready(self) -> None:
        first = projection_item(stable=64, version=65, text="exact-a")
        second = projection_item(stable=66, version=67, text="exact-b")
        context = WorkerContext(
            self.database,
            document_vectors={
                "exact-a": (1.0, 0.0, 0.0),
                "exact-b": (0.0, 1.0, 0.0),
            },
        )
        run_worker(
            worker_request(
                operation=40,
                operation_kind="apply",
                batch=140,
                items=[first, second],
            ),
            context,
        )
        with patch("relevance_local_vector.maintenance.EXACT_SCAN_LIMIT", 1):
            receipt = run_worker(
                worker_request(operation=41, operation_kind="finalize"),
                context,
            )

        self.assertEqual(receipt["readiness"], "unavailable")
        self.assertEqual(
            self.database.scalar(
                "SELECT state FROM relevance_local_vector_generations "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            "building",
        )

    def test_hnsw_query_cache_hit_revalidates_current_documents(self) -> None:
        from relevance_local_vector.accelerator import clear_cache_for_tests
        from relevance_local_vector.query import _load_current_documents

        item = projection_item(stable=68, version=69, text="cached")
        context = WorkerContext(
            self.database,
            document_vectors={"cached": (1.0, 0.0, 0.0)},
        )
        run_worker(
            worker_request(
                operation=42,
                operation_kind="apply",
                batch=142,
                items=[item],
                hnsw=True,
            ),
            context,
        )
        with patch(
            "relevance_local_vector.maintenance.accelerator_available",
            return_value=True,
        ):
            finalized = run_worker(
                worker_request(operation=43, operation_kind="finalize", hnsw=True),
                context,
            )
        request = query_request(ranking=ranking_from_worker(finalized))
        clear_cache_for_tests()
        with patch(
            "relevance_local_vector.query._load_current_documents",
            wraps=_load_current_documents,
        ) as loader:
            first = run_query(
                request,
                QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
            )
            second = run_query(
                request,
                QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
            )

        self.assertEqual(first, second)
        self.assertEqual(loader.call_count, 2)
        self.assertEqual(first["claims"][0]["target"], item["target"])

    def test_new_ready_generation_does_not_disable_core_routed_prior_generation(self) -> None:
        first = projection_item(stable=70, version=71, text="first generation")
        first_finalized = self._build_generation(
            items=[first],
            vectors={"first generation": (1.0, 0.0, 0.0)},
        )
        second = projection_item(stable=70, version=72, text="second generation")
        context = WorkerContext(
            self.database,
            document_vectors={"second generation": (0.0, 1.0, 0.0)},
        )
        base = base_generation_from_worker(first_finalized)
        seed_request = worker_request(
            operation=10,
            operation_kind="seed",
            index_generation=2,
            target_corpus_revision=2,
            base_generation=base,
        )
        seed_receipt = run_worker(seed_request, context)
        old_while_building = run_query(
            query_request(ranking=ranking_from_worker(first_finalized)),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        context = WorkerContext(
            self.database,
            document_vectors={"second generation": (0.0, 1.0, 0.0)},
        )
        recovered_seed = run_worker(
            worker_request(
                operation=10,
                operation_kind="seed",
                index_generation=2,
                target_corpus_revision=2,
                base_generation=base,
                phase="recover_receipt",
            ),
            context,
        )
        replayed_seed = run_worker(seed_request, context)
        run_worker(
            worker_request(
                operation=11,
                operation_kind="apply",
                index_generation=2,
                target_corpus_revision=2,
                indexed_through_revision=2,
                batch=110,
                items=[second],
                base_generation=base,
            ),
            context,
        )
        second_finalized = run_worker(
            worker_request(
                operation=12,
                operation_kind="finalize",
                index_generation=2,
                target_corpus_revision=2,
                base_generation=base,
            ),
            context,
        )

        old_response = run_query(
            query_request(ranking=ranking_from_worker(first_finalized)),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )
        new_response = run_query(
            query_request(
                ranking=ranking_from_worker(second_finalized),
                corpus_revision=2,
            ),
            QueryContext(self.database, query_vector=(0.0, 1.0, 0.0)),
        )

        self.assertEqual(seed_receipt, recovered_seed)
        self.assertEqual(seed_receipt, replayed_seed)
        self.assertEqual(seed_receipt["indexed_through_revision"], 1)
        self.assertEqual(seed_receipt["coverage"], "lagging")
        self.assertEqual(context.embedding_calls, [("second generation",)])
        self.assertEqual(old_while_building["state"], "ready")
        self.assertEqual(old_response["state"], "ready")
        self.assertEqual(old_response["claims"][0]["target"], first["target"])
        self.assertEqual(new_response["state"], "ready")
        self.assertEqual(new_response["claims"][0]["target"], second["target"])
        self.assertEqual(len(new_response["claims"]), 1)
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_documents "
                "WHERE corpus_id = ? AND index_generation = 2",
                ("crm.simple.records.v1",),
            ),
            1,
        )

    def test_seed_logically_inherits_stable_tombstone_watermarks(self) -> None:
        item = projection_item(stable=80, version=81, text="must stay deleted")
        context = WorkerContext(
            self.database,
            document_vectors={"must stay deleted": (1.0, 0.0, 0.0)},
        )
        run_worker(
            worker_request(
                operation=60,
                operation_kind="apply",
                target_corpus_revision=2,
                indexed_through_revision=1,
                batch=160,
                items=[item],
            ),
            context,
        )
        run_worker(
            worker_request(
                operation=61,
                operation_kind="apply",
                target_corpus_revision=2,
                indexed_through_revision=2,
                batch=161,
                tombstones=[tombstone_for(item)],
            ),
            context,
        )
        finalized = run_worker(
            worker_request(
                operation=62,
                operation_kind="finalize",
                target_corpus_revision=2,
            ),
            context,
        )
        base = base_generation_from_worker(finalized, job=701)
        run_worker(
            worker_request(
                operation=63,
                operation_kind="seed",
                index_generation=2,
                target_corpus_revision=3,
                base_generation=base,
            ),
            context,
        )
        run_worker(
            worker_request(
                operation=64,
                operation_kind="apply",
                index_generation=2,
                target_corpus_revision=3,
                indexed_through_revision=1,
                batch=164,
                items=[item],
                base_generation=base,
            ),
            context,
        )
        run_worker(
            worker_request(
                operation=65,
                operation_kind="apply",
                index_generation=2,
                target_corpus_revision=3,
                indexed_through_revision=3,
                batch=165,
                base_generation=base,
            ),
            context,
        )
        successor = run_worker(
            worker_request(
                operation=66,
                operation_kind="finalize",
                index_generation=2,
                target_corpus_revision=3,
                base_generation=base,
            ),
            context,
        )
        self.database.close()
        self.database = ProviderDatabase(self.database_path)

        response = run_query(
            query_request(
                ranking=ranking_from_worker(successor),
                corpus_revision=3,
            ),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )

        self.assertEqual(response["claims"], [])
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_tombstones "
                "WHERE corpus_id = ? AND index_generation = 2",
                ("crm.simple.records.v1",),
            ),
            0,
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_documents "
                "WHERE corpus_id = ? AND index_generation = 2",
                ("crm.simple.records.v1",),
            ),
            0,
        )

    def test_successor_tombstone_masks_inherited_document_after_restart(self) -> None:
        item = projection_item(stable=90, version=91, text="inherited live record")
        first_finalized = self._build_generation(
            items=[item],
            vectors={"inherited live record": (1.0, 0.0, 0.0)},
        )
        base = base_generation_from_worker(first_finalized, job=702)
        context = WorkerContext(self.database, document_vectors={})
        run_worker(
            worker_request(
                operation=67,
                operation_kind="seed",
                index_generation=2,
                target_corpus_revision=2,
                base_generation=base,
            ),
            context,
        )
        run_worker(
            worker_request(
                operation=68,
                operation_kind="apply",
                index_generation=2,
                target_corpus_revision=2,
                indexed_through_revision=2,
                batch=168,
                tombstones=[tombstone_for(item)],
                base_generation=base,
            ),
            context,
        )
        successor = run_worker(
            worker_request(
                operation=69,
                operation_kind="finalize",
                index_generation=2,
                target_corpus_revision=2,
                base_generation=base,
            ),
            context,
        )
        self.database.close()
        self.database = ProviderDatabase(self.database_path)

        response = run_query(
            query_request(
                ranking=ranking_from_worker(successor),
                corpus_revision=2,
            ),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )

        self.assertEqual(response["claims"], [])
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_documents "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            1,
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_tombstones "
                "WHERE corpus_id = ? AND index_generation = 2",
                ("crm.simple.records.v1",),
            ),
            1,
        )

    def test_same_corpus_sources_are_isolated_through_hnsw_cache_and_restart(self) -> None:
        shared_corpus = "kernel.domain_records"
        sources = (
            ("ai.branespace.crm.simple", "ai.branespace.crm.simple/local", 5_100),
            ("ai.branespace.erp.simple", "ai.branespace.erp.simple/local", 5_200),
        )
        finalized: list[dict[str, object]] = []
        items: list[dict[str, object]] = []
        for offset, (source_plugin_id, authority_id, stable) in enumerate(sources):
            text = f"source {offset}"
            item = projection_item(
                stable=stable,
                version=stable + 1,
                text=text,
                authority_id=authority_id,
                source_plugin_id=source_plugin_id,
            )
            context = WorkerContext(
                self.database,
                document_vectors={text: (1.0, float(offset), 0.0)},
            )
            run_worker(
                worker_request(
                    operation=510 + offset * 10,
                    operation_kind="apply",
                    batch=510 + offset * 10,
                    items=[item],
                    hnsw=True,
                    source_plugin_id=source_plugin_id,
                    target_authority_id=authority_id,
                    corpus_id=shared_corpus,
                ),
                context,
            )
            finalized.append(
                run_worker(
                    worker_request(
                        operation=511 + offset * 10,
                        operation_kind="finalize",
                        hnsw=True,
                        source_plugin_id=source_plugin_id,
                        target_authority_id=authority_id,
                        corpus_id=shared_corpus,
                    ),
                    context,
                )
            )
            items.append(item)

        rows = self.database.connection.execute(
            "SELECT source_plugin_id, projection_key, index_generation, state "
            "FROM relevance_local_vector_generations WHERE corpus_id = ? "
            "ORDER BY source_plugin_id",
            (shared_corpus,),
        ).fetchall()
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0][1], rows[1][1])
        self.assertEqual([(row[2], row[3]) for row in rows], [(1, "ready"), (1, "ready")])

        cache_keys: list[str] = []

        def candidates(**kwargs):
            cache_keys.append(kwargs["cache_key"])
            return kwargs["load_documents"]()

        with patch("relevance_local_vector.query.hnsw_candidates", side_effect=candidates):
            for (source_plugin_id, authority_id, _), receipt, item in zip(
                sources, finalized, items, strict=True
            ):
                response = run_query(
                    query_request(
                        ranking=ranking_from_worker(receipt),
                        source_plugin_id=source_plugin_id,
                        authority_id=authority_id,
                        corpus_id=shared_corpus,
                    ),
                    QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
                )
                self.assertEqual(response["state"], "ready")
                self.assertEqual(response["claims"][0]["target"], item["target"])
        self.assertEqual(len(cache_keys), 2)
        self.assertNotEqual(cache_keys[0], cache_keys[1])

        first_keys = tuple(cache_keys)
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        cache_keys.clear()
        with patch("relevance_local_vector.query.hnsw_candidates", side_effect=candidates):
            for source, receipt in zip(sources, finalized, strict=True):
                source_plugin_id, authority_id, _ = source
                response = run_query(
                    query_request(
                        ranking=ranking_from_worker(receipt),
                        source_plugin_id=source_plugin_id,
                        authority_id=authority_id,
                        corpus_id=shared_corpus,
                    ),
                    QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
                )
                self.assertEqual(response["state"], "ready")
        self.assertEqual(tuple(cache_keys), first_keys)

    def test_query_rejects_wrong_projection_scope_and_route_integrity_before_embedding(
        self,
    ) -> None:
        item = projection_item(stable=5_300, version=5_301, text="route fenced")
        finalized = self._build_generation(
            items=[item],
            vectors={"route fenced": (1.0, 0.0, 0.0)},
        )
        ranking = ranking_from_worker(finalized)
        variants = (
            {"privacy_scope_digest": digest("5")},
            {"tenant_scope_digest": digest("6")},
            {"authority_binding_digest": digest("7")},
            {"provider_runtime_artifact_digest": digest("8")},
        )
        for variant in variants:
            with self.subTest(variant=tuple(variant)):
                context = QueryContext(self.database, query_vector=(1.0, 0.0, 0.0))
                response = run_query(query_request(ranking=ranking, **variant), context)
                self.assertEqual(response["state"], "unavailable")
                self.assertEqual(response["claims"], [])
                self.assertEqual(context.embedding_calls, 0)

    def test_query_rejects_unadvertised_plugin_local_authority(self) -> None:
        ranking = ranking_from_worker(self._build_generation(items=[], vectors={}))
        route = dict(query_request(ranking=ranking).payload["route"])
        route["authority_kind"] = "plugin_local_provider"
        with self.assertRaises(LocalVectorRelevanceError):
            _require_route(route, "authority_query")

    def test_new_projection_key_accepts_globally_monotonic_generation_above_one(
        self,
    ) -> None:
        first = self._build_generation(items=[], vectors={})
        changed_privacy = digest("5")
        context = WorkerContext(self.database, document_vectors={})
        run_worker(
            worker_request(
                operation=540,
                operation_kind="apply",
                index_generation=7,
                batch=540,
                privacy_scope_digest=changed_privacy,
                maintenance_route=digest("6"),
            ),
            context,
        )
        second = run_worker(
            worker_request(
                operation=541,
                operation_kind="finalize",
                index_generation=7,
                privacy_scope_digest=changed_privacy,
                maintenance_route=digest("6"),
            ),
            context,
        )
        rows = self.database.connection.execute(
            "SELECT index_generation, privacy_scope_digest, state "
            "FROM relevance_local_vector_generations ORDER BY index_generation"
        ).fetchall()
        self.assertEqual(
            rows,
            [
                (1, PRIVACY_SCOPE_DIGEST, "ready"),
                (7, changed_privacy, "ready"),
            ],
        )
        self.assertEqual(first["readiness"], "ready")
        response = run_query(
            query_request(
                ranking=ranking_from_worker(second),
                privacy_scope_digest=changed_privacy,
            ),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )
        self.assertEqual(response["state"], "ready")

    def test_unresolved_effect_quarantines_successor_across_projection_key_drift(
        self,
    ) -> None:
        item = projection_item(stable=5_500, version=5_501, text="uncertain")
        uncertain = worker_request(
            operation=550,
            operation_kind="apply",
            batch=550,
            items=[item],
        )
        failed = WorkerContext(
            self.database,
            document_vectors={"uncertain": (1.0, 0.0, 0.0)},
            fail_embedding=True,
        )
        with self.assertRaises(HostEmbeddingUnavailable):
            run_worker(uncertain, failed)
        outcome = run_worker(
            worker_request(
                operation=550,
                operation_kind="apply",
                batch=550,
                phase="recover_receipt",
            ),
            RecoveryContext(self.database),
        )
        self.assertEqual(outcome["outcome"], "outcome_unknown")

        successor = WorkerContext(
            self.database,
            document_vectors={"uncertain": (0.0, 1.0, 0.0)},
        )
        with self.assertRaises(LocalVectorRelevanceError):
            run_worker(
                worker_request(
                    operation=551,
                    operation_kind="apply",
                    index_generation=2,
                    batch=551,
                    items=[item],
                    privacy_scope_digest=digest("5"),
                    tenant_scope_digest=digest("6"),
                    authority_binding_digest=digest("7"),
                    provider_runtime_artifact_digest=digest("8"),
                    maintenance_route=digest("9"),
                ),
                successor,
            )
        self.assertEqual(successor.embedding_calls, [])

    def test_generation_replay_allows_progress_but_rejects_privacy_tamper(self) -> None:
        request = worker_request(
            operation=560,
            operation_kind="apply",
            target_corpus_revision=3,
            indexed_through_revision=1,
            batch=560,
        )
        context = WorkerContext(self.database, document_vectors={})
        run_worker(request, context)
        parsed = _parse_request(request)
        vector_payload = canonical_json(dict(context.vector_space.payload))

        def ensure(database, *, privacy_scope_digest: str):
            return ensure_building_generation(
                database,
                projection_key=parsed.projection_key,
                provider_id=QUERY_PROVIDER_ID,
                corpus_id=parsed.corpus_id,
                index_generation=parsed.target_generation.generation,
                source_authority_id=parsed.source_authority_id,
                target_authority_id=parsed.target_authority_id,
                source_plugin_id=parsed.source_plugin_id,
                privacy_scope_digest=privacy_scope_digest,
                tenant_scope_digest=parsed.tenant_scope_digest,
                authority_binding_digest=parsed.authority_binding_digest,
                provider_runtime_artifact_digest=(parsed.provider_runtime_artifact_digest),
                target_corpus_revision=parsed.canonical_corpus_revision,
                target_generation=parsed.target_generation,
                ranking=parsed.ranking,
                vector_space_payload=vector_payload,
                operation_id=parsed.operation_id,
            )

        replayed = self.database.with_transaction(
            lambda database: ensure(
                database,
                privacy_scope_digest=parsed.privacy_scope_digest,
            )
        )
        self.assertEqual(replayed.indexed_through_revision, 1)
        with self.assertRaises(LocalVectorRelevanceError):
            self.database.with_transaction(
                lambda database: ensure(
                    database,
                    privacy_scope_digest=digest("5"),
                )
            )

    def test_hnsw_cold_rebuild_pages_more_than_host_row_limit(self) -> None:
        from relevance_local_vector.accelerator import clear_cache_for_tests

        item_count = 300
        items = [
            projection_item(
                stable=1_000 + index,
                version=2_000 + index,
                text=f"bulk-{index:03d}",
            )
            for index in range(item_count)
        ]
        vectors = {
            item["document_text"]: (
                (1.0, 0.0, 0.0)
                if index % 3 == 0
                else (0.0, 1.0, 0.0)
                if index % 3 == 1
                else (0.0, 0.0, 1.0)
            )
            for index, item in enumerate(items)
        }
        context = WorkerContext(self.database, document_vectors=vectors)
        batches = [items[offset : offset + 64] for offset in range(0, item_count, 64)]
        target_revision = len(batches)
        for index, batch_items in enumerate(batches, start=1):
            run_worker(
                worker_request(
                    operation=200 + index,
                    operation_kind="apply",
                    target_corpus_revision=target_revision,
                    indexed_through_revision=index,
                    batch=300 + index,
                    items=batch_items,
                    hnsw=True,
                ),
                context,
            )
        with patch(
            "relevance_local_vector.maintenance.accelerator_available",
            return_value=True,
        ):
            finalized = run_worker(
                worker_request(
                    operation=210,
                    operation_kind="finalize",
                    target_corpus_revision=target_revision,
                    hnsw=True,
                ),
                context,
            )
        self.assertEqual(finalized["readiness"], "ready")
        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        clear_cache_for_tests()

        response = run_query(
            query_request(
                ranking=ranking_from_worker(finalized),
                corpus_revision=target_revision,
                maximum=8,
            ),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )

        self.assertEqual(response["state"], "ready")
        self.assertEqual(len(response["claims"]), 8)
        self.assertEqual(dump_database(self.database)["documents"], item_count)

    def test_cow_successor_pages_base_larger_than_host_row_limit_after_restart(self) -> None:
        item_count = 257
        base_items = [
            projection_item(
                stable=10_000 + index,
                version=11_000 + index,
                text=f"cow-base-{index:03d}",
            )
            for index in range(item_count)
        ]
        base_vectors = {item["document_text"]: (0.0, 1.0, 0.0) for item in base_items}
        context = WorkerContext(self.database, document_vectors=base_vectors)
        batches = [base_items[offset : offset + 64] for offset in range(0, item_count, 64)]
        base_revision = len(batches)
        for revision, batch_items in enumerate(batches, start=1):
            run_worker(
                worker_request(
                    operation=400 + revision,
                    operation_kind="apply",
                    target_corpus_revision=base_revision,
                    indexed_through_revision=revision,
                    batch=500 + revision,
                    items=batch_items,
                ),
                context,
            )
        base_finalized = run_worker(
            worker_request(
                operation=410,
                operation_kind="finalize",
                target_corpus_revision=base_revision,
            ),
            context,
        )
        base = base_generation_from_worker(base_finalized, job=710)
        successor_revision = base_revision + 1
        replacement = projection_item(
            stable=10_000,
            version=12_000,
            text="cow-successor-match",
        )
        successor_context = WorkerContext(
            self.database,
            document_vectors={"cow-successor-match": (1.0, 0.0, 0.0)},
        )
        run_worker(
            worker_request(
                operation=411,
                operation_kind="seed",
                index_generation=2,
                target_corpus_revision=successor_revision,
                base_generation=base,
            ),
            successor_context,
        )
        run_worker(
            worker_request(
                operation=412,
                operation_kind="apply",
                index_generation=2,
                target_corpus_revision=successor_revision,
                indexed_through_revision=successor_revision,
                batch=512,
                items=[replacement],
                tombstones=[tombstone_for(base_items[1])],
                base_generation=base,
            ),
            successor_context,
        )
        successor_finalized = run_worker(
            worker_request(
                operation=413,
                operation_kind="finalize",
                index_generation=2,
                target_corpus_revision=successor_revision,
                base_generation=base,
            ),
            successor_context,
        )

        self.database.close()
        self.database = ProviderDatabase(self.database_path)
        response = run_query(
            query_request(
                ranking=ranking_from_worker(successor_finalized),
                corpus_revision=successor_revision,
            ),
            QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
        )

        self.assertEqual(response["state"], "ready")
        self.assertEqual(response["claims"][0]["target"], replacement["target"])
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_documents "
                "WHERE corpus_id = ? AND index_generation = 1",
                ("crm.simple.records.v1",),
            ),
            item_count,
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_documents "
                "WHERE corpus_id = ? AND index_generation = 2",
                ("crm.simple.records.v1",),
            ),
            1,
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM relevance_local_vector_tombstones "
                "WHERE corpus_id = ? AND index_generation = 2",
                ("crm.simple.records.v1",),
            ),
            1,
        )


if __name__ == "__main__":
    unittest.main()
