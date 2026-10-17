"""Plugin rebuild strategy over host-scoped, typed selected-store callbacks."""

import struct
import unittest
from dataclasses import replace
from types import SimpleNamespace

from corpus_fixture import _VectorSpace
from rebuild_fixture import RebuildFixture, facade

from memory_runtime import revectorization, runtime
from memory_runtime.strategy import LocalVectorMemoryError


class LocalVectorMemoryRevectorizationTests(unittest.TestCase):
    def run_rebuild(self, fixture, payload=None):
        return runtime.handle_revectorize(
            SimpleNamespace(
                payload={"schema_version": 1} if payload is None else payload
            ),
            fixture.context,
        )

    def test_two_bounded_batches_confirm_generation_and_promote_once(self):
        fixture = RebuildFixture()
        self.assertEqual(
            self.run_rebuild(fixture), {"schema_version": 1, "outcome": "activated"}
        )
        self.assertEqual(fixture.record.state, "promoted")
        self.assertEqual(fixture.active, fixture.target)
        self.assertEqual(
            [
                len(call.kwargs["text_inputs"])
                for call in fixture.context.embed_documents.call_args_list
            ],
            [8, 2],
        )
        fixture.context.prepare_generation.assert_called_once_with()
        fixture.context.prepare_index.assert_called_once_with()
        fixture.context.promote.assert_called_once()
        self.assertEqual(fixture.transaction_count, len(fixture.confirmations))
        self.assertEqual(fixture.record.cursor, (10, "memory-10"))
        for call in fixture.view.commit_page.call_args_list:
            for encoded in call.kwargs["vectors"]:
                self.assertEqual(struct.unpack("<4f", encoded), (1.0, 0.0, 0.0, 0.0))

    def test_empty_corpus_becomes_ready_without_embedding(self):
        fixture = RebuildFixture(count=0)
        self.run_rebuild(fixture)
        fixture.context.embed_documents.assert_not_called()
        fixture.view.commit_page.assert_not_called()
        self.assertEqual(fixture.record.state, "promoted")

    def test_resume_uses_persisted_checkpoint_without_reembedding_prior_page(self):
        fixture = RebuildFixture()
        fixture.record = replace(
            fixture.record, checkpoint_sequence=8, last_memory_id="memory-8"
        )
        self.run_rebuild(fixture)
        fixture.context.embed_documents.assert_called_once_with(
            text_inputs=("Synthetic fact 9", "Synthetic fact 10")
        )
        fixture.view.commit_page.assert_called_once()

    def test_promoted_acknowledgement_reconciliation_has_no_model_call(self):
        fixture = RebuildFixture()
        fixture.record = replace(fixture.record, state="promoted")
        fixture.active = fixture.target
        fixture.context.phase = "promotion_reconciliation"
        fixture.context.active_generation.role = "target_active"
        self.run_rebuild(fixture)
        fixture.context.confirm_promoted.assert_called_once()
        fixture.view.confirm_promoted.assert_called_once()
        fixture.context.embed_documents.assert_not_called()
        fixture.context.promote.assert_not_called()

    def test_reserved_cutover_resumes_with_no_batch_or_model_work(self):
        fixture = RebuildFixture()
        fixture.record = replace(fixture.record, state="ready")
        fixture.context.phase = "cutover_reconciliation"
        fixture.context.checkpoint.return_value = "cutover_reserved"
        self.run_rebuild(fixture)
        fixture.view.begin.assert_not_called()
        fixture.view.read_page.assert_not_called()
        fixture.context.embed_documents.assert_not_called()
        fixture.context.promote.assert_called_once()

    def test_checkpoint_change_requires_host_reacquisition_without_self_settlement(
        self,
    ):
        for checkpoint in ("cancel_requested", "cutover_reserved"):
            with self.subTest(checkpoint=checkpoint):
                fixture = RebuildFixture()
                fixture.context.checkpoint.side_effect = ["active", checkpoint]
                with self.assertRaises(revectorization._RevectorizationResumeRequired):
                    self.run_rebuild(fixture)
                fixture.context.embed_documents.assert_called_once()
                fixture.view.commit_page.assert_not_called()
                fixture.context.complete_abandonment.assert_not_called()
                fixture.context.promote.assert_not_called()

    def test_cancel_reconciliation_abandons_under_host_callback_and_never_activates(
        self,
    ):
        fixture = RebuildFixture()
        fixture.context.phase = "cancel_reconciliation"
        with self.assertRaises(LocalVectorMemoryError):
            self.run_rebuild(fixture)
        fixture.context.complete_abandonment.assert_called_once()
        fixture.view.abandon.assert_called_once()
        fixture.context.embed_documents.assert_not_called()
        fixture.context.promote.assert_not_called()
        self.assertEqual(fixture.active, fixture.source)

    def test_invalid_target_vectors_reject_before_commit_without_retry(self):
        invalid = (
            (0.0, 0.0, 0.0, 0.0),
            (float("nan"), 0.0, 0.0, 0.0),
            (float("inf"), 0.0, 0.0, 0.0),
            (1e100, 0.0, 0.0, 0.0),
            (1, 0.0, 0.0, 0.0),
            (1.0,),
            (2.0, 0.0, 0.0, 0.0),
        )
        for vector in invalid:
            with self.subTest(vector=vector):
                fixture = RebuildFixture(count=1, normalization="unit_l2")
                fixture.context.embed_documents.side_effect = None
                fixture.context.embed_documents.return_value = SimpleNamespace(
                    vector_space=fixture.context.target_vector_space,
                    float_vectors=(vector,),
                )
                with self.assertRaises(LocalVectorMemoryError):
                    self.run_rebuild(fixture)
                fixture.context.embed_documents.assert_called_once()
                fixture.view.commit_page.assert_not_called()
                fixture.context.promote.assert_not_called()

    def test_model_batch_count_and_exact_vector_space_are_required(self):
        for mismatched_space in (False, True):
            with self.subTest(mismatched_space=mismatched_space):
                fixture = RebuildFixture(count=1)
                fixture.context.embed_documents.side_effect = None
                fixture.context.embed_documents.return_value = SimpleNamespace(
                    vector_space=(
                        facade(_VectorSpace(revision_id="wrong.weights", dimensions=4))
                        if mismatched_space
                        else fixture.context.target_vector_space
                    ),
                    float_vectors=((1.0, 0.0, 0.0, 0.0),) if mismatched_space else (),
                )
                with self.assertRaises(LocalVectorMemoryError):
                    self.run_rebuild(fixture)
                fixture.view.commit_page.assert_not_called()
                fixture.context.promote.assert_not_called()

    def test_selected_rebuild_state_must_match_job_target_and_settings(self):
        fixture = RebuildFixture()
        variants = (
            replace(fixture.record, job_id="other.job"),
            replace(fixture.record, state="abandoned"),
            replace(
                fixture.record, target=replace(fixture.target, generation_pin="wrong")
            ),
            replace(
                fixture.record,
                target=replace(fixture.target, desired_settings_revision="wrong"),
            ),
            replace(
                fixture.record,
                target=replace(fixture.target, vector_space=_VectorSpace()),
            ),
        )
        for record in variants:
            with self.subTest(record=record):
                fixture.record = record
                with self.assertRaises(LocalVectorMemoryError):
                    self.run_rebuild(fixture)
        fixture.context.embed_documents.assert_not_called()
        fixture.context.promote.assert_not_called()

    def test_generation_change_during_embedding_prevents_checkpoint_commit(self):
        fixture = RebuildFixture(count=1)

        def embed(**kwargs):
            result = fixture.embed(**kwargs)
            fixture.active = replace(
                fixture.source, vector_space=_VectorSpace(revision_id="drift")
            )
            return result

        fixture.context.embed_documents.side_effect = embed
        with self.assertRaises(LocalVectorMemoryError):
            self.run_rebuild(fixture)
        fixture.view.commit_page.assert_not_called()
        fixture.context.promote.assert_not_called()

    def test_phase_role_and_exact_request_are_checked_before_storage(self):
        for payload in (
            {},
            {"schema_version": True},
            {"schema_version": 1, "other": 1},
        ):
            fixture = RebuildFixture()
            with self.assertRaises(LocalVectorMemoryError):
                self.run_rebuild(fixture, payload)
            self.assertEqual(fixture.transaction_count, 0)
        fixture = RebuildFixture()
        fixture.context.active_generation.role = "target_active"
        with self.assertRaises(LocalVectorMemoryError):
            self.run_rebuild(fixture)
        self.assertEqual(fixture.transaction_count, 0)

    def test_ready_rechecks_after_concurrent_retention_adds_a_page(self):
        fixture = RebuildFixture(count=1)
        fixture.record = replace(
            fixture.record, checkpoint_sequence=1, last_memory_id="memory-1"
        )
        original_ready = fixture.ready

        def ready(**kwargs):
            if fixture.record.checkpoint_sequence == 1:
                fixture.candidates += (
                    replace(
                        fixture.candidates[0], mutation_sequence=2, memory_id="memory-2"
                    ),
                )
                fixture.record = replace(fixture.record, source_high_water=2)
                return fixture.record
            return original_ready(**kwargs)

        fixture.view.ready.side_effect = ready
        self.run_rebuild(fixture)
        fixture.context.embed_documents.assert_called_once_with(
            text_inputs=("Synthetic fact 1",)
        )
        self.assertEqual(fixture.view.ready.call_count, 2)

    def test_preparation_failure_prevents_model_call_or_promotion(self):
        fixture = RebuildFixture()
        fixture.context.prepare_generation.side_effect = RuntimeError(
            "synthetic unknown preparation"
        )
        with self.assertRaises(RuntimeError):
            self.run_rebuild(fixture)
        fixture.context.embed_documents.assert_not_called()
        fixture.view.commit_page.assert_not_called()
        fixture.context.promote.assert_not_called()

    def test_index_failure_preserves_ready_shadow_without_promotion(self):
        fixture = RebuildFixture()
        fixture.context.prepare_index.side_effect = RuntimeError(
            "synthetic unknown index"
        )
        with self.assertRaises(RuntimeError):
            self.run_rebuild(fixture)
        self.assertEqual(fixture.record.state, "ready")
        self.assertEqual(fixture.context.embed_documents.call_count, 2)
        fixture.context.promote.assert_not_called()

    def test_ready_shadow_resume_builds_index_without_reembedding(self):
        fixture = RebuildFixture()
        fixture.record = replace(fixture.record, state="ready")
        self.run_rebuild(fixture)
        fixture.context.embed_documents.assert_not_called()
        fixture.context.prepare_generation.assert_not_called()
        fixture.context.prepare_index.assert_called_once_with()
        fixture.context.promote.assert_called_once()
