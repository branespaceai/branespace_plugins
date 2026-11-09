"""Provider receipt recovery through the current typed selected-storage boundary.

This transactional in-memory port double tests provider decisions, not database
adapters. Core's integration/relevance/storage tests own real adapter custody.
No private SQL schema, model server or live instance is used here.
"""

import copy
import json
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch

from branespace.app.services.relevance.maintenance.worker_protocol import (
    RelevanceHostProjectionWorkerRequest,
)
from branespace.kernel.domain.relevance.host_projection_jobs import (
    RelevanceHostProjectionBaseGeneration,
    RelevanceHostProjectionOperation,
    RelevanceHostProjectionRankingDescriptor,
)
from branespace.kernel.domain.substrate.objects import ObjectId
from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
    MessageVectorCandidate,
    ProjectionBaseInheritance,
    ProjectionStorageBinding,
    ProjectionStorageUnavailable,
    RecordVectorReference,
)
from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
    ProjectionOperationState as Operation,
)
from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
    ProjectionPublicationState as Publication,
)
from support import (
    HostEmbeddingUnavailable,
    base_generation_from_worker,
    embedding_response,
    identifier_uuid,
    projection_item,
    run_worker,
    vector_space,
    worker_request,
)

from relevance_local_vector.constants import QUERY_PROVIDER_ID
from relevance_local_vector.maintenance import maintain_host_projection
from relevance_local_vector.projection import _generation
from relevance_local_vector.validation import LocalVectorRelevanceError


class SelectedState:
    """Shared durable-state stand-in; contexts are replaced between attempts."""

    def __init__(self):
        self.operations = {}
        self.generations = {}
        self.vectors = {}
        self.inheritances = {}
        self.inheritance_calls = 0
        self.writer_calls = 0
        self.in_transaction = False
        self.fail_publication = False
        self.fail_receipt = False

    def vector_count(self, job_id):
        count = len(self.vectors.get(job_id, ()))
        base_id = self.inheritances.get(job_id)
        return count + (0 if base_id is None else self.vector_count(base_id))


class SelectedView:
    def __init__(self, owner, *, writable):
        self.owner, self.writable, self.active = owner, writable, True

    def _check(self, *, write=False):
        if not self.active or (write and not self.writable):
            raise ProjectionStorageUnavailable("Fixture view unavailable.")

    def operation(self):
        self._check()
        return self.owner.state.operations.get(self.owner.binding.operation.operation_id)

    def operation_page(self, *, after_operation_id=None, limit=64):
        self._check()
        return tuple(
            record
            for key, record in sorted(self.owner.state.operations.items())
            if record.job_id == self.owner.binding.job_id
            and (after_operation_id is None or key > after_operation_id)
        )[:limit]

    def generation(self):
        self._check()
        return self.owner.state.generations.get(self.owner.binding.job_id)

    def vector_count(self):
        self._check()
        return self.owner.state.vector_count(self.owner.binding.job_id)

    def save_operation(self, record, *, previous):
        self._check(write=True)
        if record.job_id != self.owner.binding.job_id or self.operation() != previous:
            raise ProjectionStorageUnavailable("Fixture operation conflict.")
        if record.state is Operation.COMPLETED and self.owner.state.fail_receipt:
            raise ProjectionStorageUnavailable("Fixture receipt publication failed.")
        self.owner.state.operations[record.operation.operation_id] = record
        return record

    def save_generation(self, record, *, previous):
        self._check(write=True)
        if record.job_id != self.owner.binding.job_id or self.generation() != previous:
            raise ProjectionStorageUnavailable("Fixture generation conflict.")
        self.owner.state.generations[record.job_id] = record
        return record

    def publish_vectors(self, vectors):
        self._check(write=True)
        if self.owner.state.fail_publication:
            raise ProjectionStorageUnavailable("Fixture vector publication failed.")
        if not 1 <= len(vectors) <= 32:
            raise AssertionError("provider exceeded publication batch")
        message = self.owner.binding.source_kind == "message"
        expected = set(
            self.owner.binding.message_sources if message else self.owner.binding.record_sources
        )
        actual = (
            MessageVectorCandidate(value.message_id, value.content_object_id, value.image_facet)
            if message
            else value.source
            for value in vectors
        )
        if any(value not in expected for value in actual):
            raise AssertionError("provider published outside captured batch")
        self.owner.state.vectors.setdefault(self.owner.binding.job_id, []).extend(vectors)

    def inherit_base(self):
        self._check(write=True)
        bound = self.owner.binding
        base = self.owner.request.payload["base_generation"]
        self.owner.state.inheritance_calls += 1
        self.owner.state.inheritances[bound.job_id] = base["job_id"]
        return ProjectionBaseInheritance(
            bound.job_id,
            bound.operation.operation_id,
            bound.operation.digest,
            RelevanceHostProjectionBaseGeneration.from_payload(base).digest,
            self.owner.state.vector_count(base["job_id"]),
        )


class SelectedStorage:
    def __init__(self, state, request, binding):
        self.state, self.request, self.binding = state, request, binding

    def with_snapshot(self, work):
        view = SelectedView(self, writable=False)
        try:
            return work(view)
        finally:
            view.active = False

    def with_transaction(self, work):
        self.state.writer_calls += 1
        if self.state.in_transaction:
            raise AssertionError("nested selected-storage transaction")
        backup = copy.deepcopy(
            (
                self.state.operations,
                self.state.generations,
                self.state.vectors,
                self.state.inheritances,
            )
        )
        self.state.in_transaction = True
        view = SelectedView(self, writable=True)
        try:
            return work(view)
        except BaseException:
            (
                self.state.operations,
                self.state.generations,
                self.state.vectors,
                self.state.inheritances,
            ) = backup
            raise
        finally:
            self.state.in_transaction = False
            view.active = False


class WorkerContext:
    def __init__(self, state, *, mode="normal", vectors=None):
        self.state, self.mode = state, mode
        self.document_vectors = vectors or {"one": (1.0, 0.0, 0.0), "two": (0.0, 1.0, 0.0)}
        self.embedding_calls = []
        self.before_model = None

    @property
    def operation_binding_context(self):
        return self._operation_binding_context

    @operation_binding_context.setter
    def operation_binding_context(self, value):
        if value.base_generation is not None:
            value.base_generation = RelevanceHostProjectionBaseGeneration.from_payload(
                value.base_generation
            )
        self._operation_binding_context = value

    @property
    def vector_space(self):
        if self.mode == "recovery":
            raise AssertionError("recovery accessed vector-space binding")
        return vector_space()

    def embed_documents(self, *, text_inputs, before_dispatch):
        if self.mode in {"recovery", "denied"}:
            raise HostEmbeddingUnavailable("Fixture pre-dispatch admission denied.")
        if self.before_model is not None:
            self.before_model()
        before_dispatch()
        if self.state.in_transaction:
            raise AssertionError("model call inside storage transaction")
        self.embedding_calls.append(text_inputs)
        if self.mode == "failed":
            raise HostEmbeddingUnavailable("Fixture post-dispatch failure.")
        if self.mode == "malformed":
            return SimpleNamespace(
                payload={"vector_space": dict(self.vector_space.payload), "vectors": []}
            )
        return embedding_response(
            tuple(self.document_vectors[text] for text in text_inputs), space=self.vector_space
        )


def execute(request, context, *, message_sources=None):
    """Capture one exact host operation, then invoke the real provider worker."""
    payload = request.payload
    kind = payload["operation_kind"]
    through = (
        payload["base_generation"]["indexed_through_revision"]
        if kind == "seed"
        else payload.get("indexed_through_revision", payload["canonical_corpus_revision"])
    )
    operation = RelevanceHostProjectionOperation(
        operation_id=payload["operation_id"],
        operation_kind=kind,
        opening_acquisition_generation=1,
        opening_checkpoint_revision=0,
        opening_target_revision=0,
        target_generation_digest=payload["target_generation_digest"],
        base_generation_digest=payload["base_generation_digest"],
        target_corpus_revision=payload["canonical_corpus_revision"],
        from_revision=0 if kind == "seed" else 1 if kind == "apply" else through,
        through_revision=through,
        batch_digest=payload.get("batch_digest"),
        opened_at="2026-10-26T00:00:00Z",
    )
    payload["operation_digest"] = operation.digest
    sealed = RelevanceHostProjectionWorkerRequest(payload)
    sources = (
        ()
        if message_sources is not None
        else tuple(
            RecordVectorReference(
                item["target"]["brane_id"],
                item["target"]["version_brane_id"],
                ObjectId.from_bytes(item["document_text"].encode()),
                item["facet"]["facet_id"],
                item["facet"]["facet_declaration_digest"],
            )
            for item in payload.get("items", ())
        )
    )
    binding = ProjectionStorageBinding(
        identifier_uuid(10000 + payload["target_generation"]["generation"]),
        operation,
        sealed.digest,
        payload["phase"],
        () if message_sources is None else message_sources,
        sources,
        "record" if message_sources is None else "message",
    )
    context.projection_storage = SelectedStorage(context.state, sealed, binding)
    return run_worker(sealed, context)


def request_for(
    operation=700, *, phase="execute", items=None, target=1, through=None, generation=1
):
    return worker_request(
        operation=operation,
        operation_kind="apply",
        items=items,
        target_corpus_revision=target,
        indexed_through_revision=target if through is None else through,
        index_generation=generation,
        phase=phase,
    )


def item_for(index=700, text="one"):
    return projection_item(stable=index, version=index + 1, text=text)


class DispatchCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.state = SelectedState()
        self.request = request_for(items=[item_for()])
        self.recovery = request_for(phase="recover_receipt")

    def recover(self):
        context = WorkerContext(self.state, mode="recovery")
        result = execute(self.recovery, context)
        self.assertEqual(context.embedding_calls, [])
        return result

    def test_pre_dispatch_failure_aborts_without_freezing_or_calling_model(self):
        context = WorkerContext(self.state, mode="denied")
        with self.assertRaises(HostEmbeddingUnavailable):
            execute(self.request, context)
        operation = self.state.operations[self.request.payload["operation_id"]]
        self.assertIs(operation.state, Operation.RESERVED)
        self.assertFalse(operation.embedding_was_dispatched)
        self.assertEqual(context.embedding_calls, [])
        self.assertEqual(self.recover()["outcome"], "not_committed")
        self.assertIs(self.state.generations[identifier_uuid(10001)].state, Publication.ABANDONED)

    def test_post_dispatch_failure_keeps_uncertainty_and_never_replays(self):
        context = WorkerContext(self.state, mode="failed")
        with self.assertRaises(HostEmbeddingUnavailable):
            execute(self.request, context)
        outcome = self.recover()
        self.assertEqual(outcome["outcome"], "outcome_unknown")
        self.assertEqual(outcome["operation_state"], "effect_unresolved")
        self.assertEqual(self.recover(), outcome)
        with self.assertRaises(LocalVectorRelevanceError):
            execute(self.request, context)
        self.assertEqual(context.embedding_calls, [("one",)])

    def test_live_proof_never_rewrites_an_existing_unknown_terminal(self):
        context = WorkerContext(self.state, mode="failed")
        with self.assertRaises(HostEmbeddingUnavailable):
            execute(self.request, context)
        outcome = self.recover()
        before = copy.deepcopy(self.state.operations)
        with patch.object(SelectedView, "no_entry_confirmed", return_value=True, create=True) as proof:
            self.assertEqual(self.recover(), outcome)
        proof.assert_not_called()
        self.assertEqual(self.state.operations, before)
        self.assertEqual(outcome["outcome"], "outcome_unknown")

    def test_vector_publication_failure_after_embedding_preserves_unknown(self):
        self.state.fail_publication = True
        context = WorkerContext(self.state)
        with self.assertRaises(ProjectionStorageUnavailable):
            execute(self.request, context)
        self.assertEqual(context.embedding_calls, [("one",)])
        self.assertEqual(self.state.vectors, {})
        self.assertIs(
            self.state.operations[self.request.payload["operation_id"]].state,
            Operation.EMBEDDING_DISPATCHED,
        )
        self.assertEqual(self.recover()["outcome"], "outcome_unknown")

    def test_receipt_failure_rolls_back_vectors_and_keeps_dispatch(self):
        self.state.fail_receipt = True
        context = WorkerContext(self.state)
        with self.assertRaises(ProjectionStorageUnavailable):
            execute(self.request, context)
        self.assertEqual(self.state.vectors, {})
        self.assertEqual(self.recover()["outcome"], "outcome_unknown")
        self.assertEqual(context.embedding_calls, [("one",)])

    def test_completed_receipt_recovers_without_binding_or_model_call(self):
        context = WorkerContext(self.state)
        completed = execute(self.request, context)
        self.assertEqual(self.recover(), completed)
        self.assertEqual(self.recover(), completed)
        self.assertEqual(context.embedding_calls, [("one",)])
        self.assertEqual(len(self.state.vectors[identifier_uuid(10001)]), 1)

    def test_core_sealed_control_text_preserves_exact_embedding_inputs(self):
        texts = ("line one\nline two", "tab\treturn\rback\bform\f", r"literal \n \t", "é 🦉")
        for text in texts:
            with self.subTest(text=text):
                state = SelectedState()
                context = WorkerContext(state, vectors={text: (1.0, 0.0, 0.0)})
                request = request_for(items=[item_for(text=text)])
                receipt = execute(request, context)
                self.assertEqual(receipt["indexed_through_revision"], 1)
                self.assertEqual(context.embedding_calls, [(text,)])
                recovered = execute(
                    request_for(phase="recover_receipt"), WorkerContext(state, mode="recovery")
                )
                self.assertEqual(recovered, receipt)

    def test_completed_apply_receipt_requires_exact_watermark_and_coverage(self):
        context = WorkerContext(self.state)
        receipt = execute(self.request, context)
        key = self.request.payload["operation_id"]
        original = self.state.operations[key]
        for change in (
            {"indexed_through_revision": 0, "coverage": "lagging"},
            {"coverage": "lagging"},
        ):
            with self.subTest(change=change):
                self.state.operations[key] = replace(
                    original, response_utf8=json.dumps({**receipt, **change}).encode()
                )
                with self.assertRaises(LocalVectorRelevanceError):
                    self.recover()
        self.assertEqual(context.embedding_calls, [("one",)])

    def test_finalize_receipt_requires_complete_target_watermark(self):
        context = WorkerContext(self.state)
        execute(self.request, context)
        final = worker_request(operation=701, operation_kind="finalize")
        receipt = execute(final, context)
        key = final.payload["operation_id"]
        self.state.operations[key] = replace(
            self.state.operations[key],
            response_utf8=json.dumps({**receipt, "indexed_through_revision": 0}).encode(),
        )
        recovery = worker_request(operation=701, operation_kind="finalize", phase="recover_receipt")
        with self.assertRaises(LocalVectorRelevanceError):
            execute(recovery, WorkerContext(self.state, mode="recovery"))

    def test_exact_completed_execute_replay_returns_receipt_without_embedding(self):
        context = WorkerContext(self.state)
        completed = execute(self.request, context)
        self.assertEqual(execute(self.request, context), completed)
        self.assertEqual(context.embedding_calls, [("one",)])

    def test_detached_no_effect_recovery_tombstones_late_execution(self):
        outcome = self.recover()
        self.assertEqual(outcome["outcome"], "not_committed")
        self.assertEqual(self.state.generations, {})
        context = WorkerContext(self.state)
        with self.assertRaises(LocalVectorRelevanceError):
            execute(self.request, context)
        self.assertEqual(context.embedding_calls, [])

    def test_recovery_before_dispatch_excludes_late_model_entry(self):
        context = WorkerContext(self.state)
        context.before_model = self.recover
        with self.assertRaises(LocalVectorRelevanceError):
            execute(self.request, context)
        self.assertEqual(context.embedding_calls, [])
        self.assertEqual(self.recover()["outcome"], "not_committed")

    def test_request_context_scope_mismatch_rejects_before_receipt_replay(self):
        context = WorkerContext(self.state)
        execute(self.request, context)
        before = copy.deepcopy((self.state.operations, self.state.generations, self.state.vectors))
        context.operation_binding_context.privacy_scope_digest = "sha256:" + "a" * 64
        with self.assertRaises(LocalVectorRelevanceError):
            maintain_host_projection(self.request, context)
        self.assertEqual(
            (self.state.operations, self.state.generations, self.state.vectors), before
        )
        self.assertEqual(context.embedding_calls, [("one",)])

    def test_changed_text_cannot_reuse_the_host_captured_request_digest(self):
        context = WorkerContext(self.state)
        execute(self.request, context)
        before = copy.deepcopy((self.state.operations, self.state.generations, self.state.vectors))
        self.request.payload["items"][0]["document_text"] = "changed\ntext"
        with self.assertRaises(LocalVectorRelevanceError):
            maintain_host_projection(self.request, context)
        self.assertEqual(
            (self.state.operations, self.state.generations, self.state.vectors), before
        )
        self.assertEqual(context.embedding_calls, [("one",)])

    def test_full_host_batch_publishes_within_typed_storage_page_limit(self):
        context = WorkerContext(self.state)
        request = request_for(items=[item_for(1000 + index * 2) for index in range(64)])
        self.assertEqual(execute(request, context)["coverage"], "complete")
        self.assertEqual(len(context.embedding_calls), 1)
        self.assertEqual(len(self.state.vectors[identifier_uuid(10001)]), 64)
        self.assertEqual(len(self.state.operations), 1)

    def test_failure_after_response_validation_cannot_replay_embedding(self):
        context = WorkerContext(self.state, mode="malformed")
        with self.assertRaises(LocalVectorRelevanceError):
            execute(self.request, context)
        self.assertEqual(self.recover()["outcome"], "outcome_unknown")
        self.assertEqual(context.embedding_calls, [("one",)])


class ConfirmedPriorDispatchRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.state = SelectedState()
        self.first = request_for(901, items=[item_for(910)], target=2, through=1)
        self.context = WorkerContext(self.state)
        self.receipt = execute(self.first, self.context)
        self.next = request_for(902, items=[item_for(912, "two")], target=2)
        self.recovery = request_for(902, phase="recover_receipt", target=2)

    def recover(self):
        return execute(self.recovery, WorkerContext(self.state, mode="recovery"))

    def test_absent_next_operation_aborts_after_exact_prior_receipt(self):
        outcome = self.recover()
        self.assertEqual(outcome["outcome"], "not_committed")
        self.assertEqual(self.recover(), outcome)
        old_recovery = request_for(901, phase="recover_receipt", target=2, through=1)
        self.assertEqual(
            execute(old_recovery, WorkerContext(self.state, mode="recovery")), self.receipt
        )
        self.assertEqual(self.context.embedding_calls, [("one",)])

    def test_reserved_next_operation_aborts_without_replaying_confirmed_dispatch(self):
        context = WorkerContext(self.state, mode="denied")
        with self.assertRaises(HostEmbeddingUnavailable):
            execute(self.next, context)
        self.assertEqual(self.recover()["outcome"], "not_committed")
        self.assertEqual(context.embedding_calls, [])

    def test_prior_receipt_from_earlier_coalesced_target_remains_valid(self):
        self.state = SelectedState()
        first = request_for(901, items=[item_for(910)], target=1)
        context = WorkerContext(self.state)
        execute(first, context)
        self.assertEqual(self.recover()["outcome"], "not_committed")
        self.assertEqual(context.embedding_calls, [("one",)])

    def test_live_no_entry_proof_still_requires_every_prior_completed_receipt(self):
        key = self.first.payload["operation_id"]
        original = self.state.operations[key]
        self.state.operations[key] = replace(
            original, state=Operation.EFFECT_UNRESOLVED,
            recovery_request_digest="sha256:" + "f" * 64, response_utf8=b"{}",
        )
        context = WorkerContext(self.state, mode="failed")
        with self.assertRaises(HostEmbeddingUnavailable):
            execute(self.next, context)
        prior = self.state.operations[key]
        with patch.object(SelectedView, "no_entry_confirmed", return_value=True, create=True) as proof:
            outcome = self.recover()
        proof.assert_called_once_with()
        self.assertEqual(outcome["outcome"], "outcome_unknown")
        self.assertEqual(self.state.operations[key], prior)
        self.assertEqual(context.embedding_calls, [("two",)])

    def test_prior_receipt_identity_corruption_cannot_supply_abort_proof(self):
        key = self.first.payload["operation_id"]
        original = self.state.operations[key]
        before = copy.deepcopy((self.state.operations, self.state.generations, self.state.vectors))
        for field, value in (
            ("operation_id", self.next.payload["operation_id"]),
            ("operation_kind", "finalize"),
            ("batch_digest", "sha256:" + "e" * 64),
            ("coverage", "complete"),
            ("readiness", "ready"),
            ("target_generation_digest", "sha256:" + "e" * 64),
            ("canonical_corpus_revision", 3),
            ("ranking_descriptor", {}),
        ):
            with self.subTest(field=field):
                self.state.operations, self.state.generations, self.state.vectors = copy.deepcopy(
                    before
                )
                self.state.operations[key] = replace(
                    original, response_utf8=json.dumps({**self.receipt, field: value}).encode()
                )
                with self.assertRaises(LocalVectorRelevanceError):
                    self.recover()
                self.assertNotIn(self.next.payload["operation_id"], self.state.operations)
        self.state.operations[key] = original

    def test_prior_receipt_wrong_watermark_cannot_supply_abort_proof(self):
        key = self.first.payload["operation_id"]
        self.state.operations[key] = replace(
            self.state.operations[key],
            response_utf8=json.dumps({**self.receipt, "indexed_through_revision": 2}).encode(),
        )
        with self.assertRaises(LocalVectorRelevanceError):
            self.recover()
        self.assertNotIn(self.next.payload["operation_id"], self.state.operations)

    def test_another_unfinished_operation_keeps_generation_quarantined(self):
        denied = WorkerContext(self.state, mode="denied")
        with self.assertRaises(HostEmbeddingUnavailable):
            execute(request_for(950, items=[item_for(952)], target=2), denied)
        self.assertEqual(self.recover()["outcome"], "outcome_unknown")
        self.assertIs(self.state.generations[identifier_uuid(10001)].state, Publication.BUILDING)

    def test_recovery_scan_overflow_stays_unknown(self):
        original = self.state.operations[self.first.payload["operation_id"]]
        for index in range(4096):
            operation = replace(original.operation, operation_id=identifier_uuid(20000 + index))
            receipt = {**self.receipt, "operation_id": operation.operation_id}
            self.state.operations[operation.operation_id] = replace(
                original, operation=operation, response_utf8=json.dumps(receipt).encode()
            )
        self.assertEqual(self.recover()["outcome"], "outcome_unknown")
        self.assertEqual(self.context.embedding_calls, [("one",)])

    def test_unrelated_job_operations_do_not_consume_recovery_budget(self):
        original = self.state.operations[self.first.payload["operation_id"]]
        for index in range(4096):
            operation = replace(original.operation, operation_id=identifier_uuid(20000 + index))
            self.state.operations[operation.operation_id] = replace(
                original, job_id=identifier_uuid(10002), operation=operation
            )
        self.assertEqual(self.recover()["outcome"], "not_committed")

    def test_settled_apply_then_finalize_retains_completed_receipts(self):
        execute(self.next, self.context)
        final = worker_request(operation=903, operation_kind="finalize", target_corpus_revision=2)
        self.assertEqual(execute(final, self.context)["readiness"], "ready")
        self.assertEqual(
            execute(self.recovery, WorkerContext(self.state, mode="recovery"))[
                "indexed_through_revision"
            ],
            2,
        )
        self.assertEqual(self.context.embedding_calls, [("one",), ("two",)])

    def test_seeded_successor_preserves_vectors_without_embedding(self):
        final = worker_request(operation=903, operation_kind="finalize", target_corpus_revision=2)
        execute(self.next, self.context)
        receipt = execute(final, self.context)
        base = base_generation_from_worker(receipt, job=10001)
        successor = worker_request(
            operation=904,
            operation_kind="seed",
            index_generation=2,
            target_corpus_revision=3,
            base_generation=base,
        )
        text = "A new message.\nA second line with a literal \\n."
        fresh = WorkerContext(self.state, vectors={text: (1.0, 0.0, 0.0)})
        before = self.state.writer_calls
        self.assertEqual(execute(successor, fresh)["coverage"], "lagging")
        self.assertEqual(self.state.writer_calls - before, 1)
        self.assertEqual(fresh.embedding_calls, [])
        self.assertEqual(self.state.vector_count(identifier_uuid(10002)), 2)
        self.assertNotIn(identifier_uuid(10002), self.state.vectors)
        self.assertEqual(self.state.inheritance_calls, 1)
        later = worker_request(
            operation=905,
            operation_kind="apply",
            index_generation=2,
            target_corpus_revision=3,
            items=[item_for(920, text)],
            base_generation=base,
        )
        self.assertEqual(execute(later, fresh)["indexed_through_revision"], 3)
        self.assertEqual(fresh.embedding_calls, [(text,)])
        self.assertEqual(self.state.vector_count(identifier_uuid(10002)), 3)
        self.assertEqual(len(self.state.vectors[identifier_uuid(10002)]), 1)
        self.assertEqual(self.state.inheritance_calls, 1)

    def test_seed_rejects_foreign_receipt_without_completion_or_model_dispatch(self):
        final = worker_request(operation=903, operation_kind="finalize", target_corpus_revision=2)
        execute(self.next, self.context)
        base = base_generation_from_worker(execute(final, self.context), job=10001)
        successor = worker_request(
            operation=904,
            operation_kind="seed",
            index_generation=2,
            target_corpus_revision=3,
            base_generation=base,
        )
        original = SelectedView.inherit_base
        for field, value in (
            ("target_job_id", identifier_uuid(99998)),
            ("operation_id", identifier_uuid(99999)),
            ("operation_digest", "sha256:" + "e" * 64),
            ("base_generation_digest", "sha256:" + "f" * 64),
            ("inherited_count", 1000001),
        ):
            with self.subTest(field=field):
                state = copy.deepcopy(self.state)
                fresh = WorkerContext(state)

                def corrupt(view, *, field=field, value=value):
                    return replace(original(view), **{field: value})

                with (
                    patch.object(SelectedView, "inherit_base", corrupt),
                    self.assertRaises(LocalVectorRelevanceError),
                ):
                    execute(successor, fresh)
                self.assertEqual(fresh.embedding_calls, [])
                self.assertEqual(state.inheritance_calls, 1)
                self.assertNotIn(identifier_uuid(10002), state.generations)
                self.assertNotIn(identifier_uuid(10002), state.inheritances)
                self.assertNotIn(identifier_uuid(904), state.operations)

    def test_query_header_consumes_logical_inheritance_flag(self):
        final = worker_request(operation=903, operation_kind="finalize", target_corpus_revision=2)
        execute(self.next, self.context)
        receipt = execute(final, self.context)
        published = RelevanceHostProjectionBaseGeneration.from_payload(
            base_generation_from_worker(receipt, job=10001)
        )
        payload = final.payload
        header = SimpleNamespace(
            promoted=published,
            ranking=RelevanceHostProjectionRankingDescriptor.from_payload(
                payload["ranking_descriptor"]
            ),
            publication=self.state.generations[identifier_uuid(10001)],
            base=None,
            provider_id=QUERY_PROVIDER_ID,
            corpus_id=payload["corpus_id"],
            source_authority_id=payload["source_authority_id"],
            target_authority_id=payload["target_authority_id"],
            source_plugin_id=payload["source_plugin_id"],
            privacy_scope_digest=payload["privacy_scope_digest"],
            tenant_scope_digest=payload["tenant_scope_digest"],
            authority_binding_digest=payload["authority_binding_digest"],
            provider_runtime_artifact_digest=payload["provider_runtime_artifact_digest"],
        )
        result = _generation(header, vector_space())
        self.assertEqual(result.base_inheritance_complete, 0)
        self.assertFalse(hasattr(result, "inherited_state_materialized"))

    def test_target_can_advance_after_a_settled_batch(self):
        self.state = SelectedState()
        context = WorkerContext(self.state)
        first = request_for(901, items=[item_for(910)], target=1)
        self.assertEqual(execute(first, context)["indexed_through_revision"], 1)
        self.assertEqual(execute(self.next, context)["indexed_through_revision"], 2)
        self.assertEqual(context.embedding_calls, [("one",), ("two",)])


if __name__ == "__main__":
    unittest.main()
