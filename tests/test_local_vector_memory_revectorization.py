from __future__ import annotations

import unittest
from types import SimpleNamespace
from uuid import uuid4

from test_local_vector_memory_strategy import (
    _BINDING_DIGEST,
    _SCOPE_ID,
    _GenerationAccess,
    _ObserveContext,
    _ProviderDatabase,
    _retention_payload,
    _VectorSpace,
)

from memory_runtime.management import forget_item
from memory_runtime.revectorization import revectorize
from memory_runtime.strategy import (
    LocalVectorMemoryError,
    observe,
    resolve_active_generation,
)

_TARGET_DIGEST = "sha256:" + ("7" * 64)
_TARGET_ARTIFACT_DIGEST = "sha256:" + ("8" * 64)
_TARGET_SETTINGS_REVISION = "tests.settings.revision.2"


class _HostTransient(RuntimeError):
    pass


class _SpaceFacade:
    def __init__(self, vector_space: _VectorSpace) -> None:
        self.payload = dict(vector_space.payload)
        self.digest = vector_space.digest
        self.provider_id = self.payload["provider_id"]
        self.model_id = self.payload["model_id"]
        self.schema_id = self.payload["schema_id"]


class _SourceSpaceFacade:
    def __init__(self, vector_space: _VectorSpace) -> None:
        self.provider_id = vector_space.payload["provider_id"]
        self.model_id = vector_space.payload["model_id"]
        self.schema_id = vector_space.payload["schema_id"]
        self.digest = vector_space.digest


class _RevectorizationEmbeddingResponse:
    def __init__(
        self,
        vectors: tuple[tuple[float, ...], ...],
        *,
        vector_space: _VectorSpace,
    ) -> None:
        self.vector_space = _SpaceFacade(vector_space)
        self.float_vectors = vectors


class _ActiveGeneration:
    def __init__(
        self,
        database: _ProviderDatabase,
        *,
        role: str,
        expected_pin: dict[str, object],
    ) -> None:
        self._database = database
        self.role = role
        self._expected_pin = expected_pin
        self.confirmations = 0
        self._last_confirmed_transaction: int | None = None

    def confirm_current(self, **values: object) -> None:
        if not self._database.in_transaction:
            raise AssertionError("active-generation proof escaped private transaction")
        transaction_count = self._database.transaction_count
        if self._last_confirmed_transaction == transaction_count:
            raise AssertionError("active generation confirmed twice in one transaction")
        expected = {
            "generation_pin": self._expected_pin["generation_pin"],
            "embedding_provider_id": self._expected_pin["embedding_provider_id"],
            "embedding_model_id": self._expected_pin["embedding_model_id"],
            "vector_space_schema_id": self._expected_pin["vector_space_schema_id"],
            "vector_space_digest": self._expected_pin["vector_space_digest"],
        }
        if values != expected:
            raise AssertionError((values, expected))
        self._last_confirmed_transaction = transaction_count
        self.confirmations += 1


class _RevectorizationContext:
    def __init__(
        self,
        *,
        database: _ProviderDatabase,
        job_id: str,
        phase: str,
        active_role: str,
        active_pin: dict[str, object],
        source_space: _VectorSpace,
        target_space: _VectorSpace,
        document_vectors: dict[str, tuple[float, ...]],
        checkpoints: tuple[str, ...] = ("active",),
        on_embed=None,
        fail_embedding_call: int | None = None,
        fail_promotion: bool = False,
        fail_after_promotion: bool = False,
    ) -> None:
        self.provider_database = database
        self.job_id = job_id
        self.phase = phase
        self.memory_scope_id = _SCOPE_ID
        self.operation_binding_digest = _BINDING_DIGEST
        self.desired_embedding_settings_revision = _TARGET_SETTINGS_REVISION
        self.source_vector_space = _SourceSpaceFacade(source_space)
        self.target_vector_space = _SpaceFacade(target_space)
        self.active_generation = _ActiveGeneration(
            database,
            role=active_role,
            expected_pin=active_pin,
        )
        self._target_space = target_space
        self._document_vectors = document_vectors
        self._checkpoints = list(checkpoints)
        self._on_embed = on_embed
        self._fail_embedding_call = fail_embedding_call
        self._fail_promotion = fail_promotion
        self._fail_after_promotion = fail_after_promotion
        self.embedding_calls: list[tuple[str, ...]] = []
        self.promote_calls = 0
        self.confirm_promoted_calls = 0
        self.abandonment_calls = 0
        self.promotion_proven = False
        self.abandonment_proven = False

    def checkpoint(self) -> str:
        if self.provider_database.in_transaction:
            raise AssertionError("host checkpoint ran inside private transaction")
        if len(self._checkpoints) > 1:
            return self._checkpoints.pop(0)
        return self._checkpoints[0]

    def embed_documents(self, *, text_inputs: tuple[str, ...]):
        if self.provider_database.in_transaction:
            raise AssertionError("embedding ran inside private transaction")
        self.embedding_calls.append(text_inputs)
        if self._on_embed is not None:
            callback, self._on_embed = self._on_embed, None
            callback()
        if self._fail_embedding_call == len(self.embedding_calls):
            raise _HostTransient("target provider temporarily unavailable")
        return _RevectorizationEmbeddingResponse(
            tuple(self._document_vectors[text] for text in text_inputs),
            vector_space=self._target_space,
        )

    def promote(self, work):
        self.promote_calls += 1
        if self._fail_promotion:
            raise _HostTransient("host promotion proof temporarily unavailable")
        result = self.provider_database.with_transaction(work)
        if self._fail_after_promotion:
            raise _HostTransient("private promotion outcome became unknown to host")
        self.promotion_proven = True
        return result

    def confirm_promoted(self, work):
        self.confirm_promoted_calls += 1
        result = self.provider_database.with_transaction(work)
        self.promotion_proven = True
        return result

    def complete_abandonment(self, work):
        if self.phase != "cancel_reconciliation":
            raise AssertionError("abandonment escaped cancel reconciliation")
        self.abandonment_calls += 1
        self.provider_database.with_transaction(work)
        self.abandonment_proven = True
        return object()


class LocalVectorMemoryRevectorizationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database = _ProviderDatabase()
        self.source_space = _VectorSpace()
        self.target_space = _VectorSpace(
            digest=_TARGET_DIGEST,
            artifact_digest=_TARGET_ARTIFACT_DIGEST,
            revision_id="tests.embedding.weights.2",
        )

    def tearDown(self) -> None:
        self.database.close()

    def _request(self):
        return SimpleNamespace(payload={"schema_version": 1})

    def _pin(self) -> dict[str, object]:
        return self.database.with_transaction(
            lambda database: resolve_active_generation(
                SimpleNamespace(memory_scope_id=_SCOPE_ID),
                SimpleNamespace(provider_database=database),
            )
        )

    def _retain(
        self,
        propositions: tuple[str, ...],
        *,
        empty: bool,
    ) -> None:
        generation = (
            _GenerationAccess(self.database, state="empty")
            if empty
            else _GenerationAccess(
                self.database,
                state="active",
                pin_result=self._pin(),
            )
        )
        context = _ObserveContext(
            self.database,
            generation,
            observation_id=str(uuid4()),
            inference_output=_retention_payload(*propositions),
            document_vectors={
                proposition: (1.0, float(index + 1), 0.5)
                for index, proposition in enumerate(propositions)
            },
            vector_space=self.source_space,
        )
        self.assertEqual(
            observe(SimpleNamespace(text_inputs=("remember",)), context),
            {"schema_version": 1, "disposition": "retained"},
        )

    def _seed_ten(self) -> tuple[str, ...]:
        propositions = tuple(f"Durable proposition {index}." for index in range(10))
        self._retain(propositions[:8], empty=True)
        self._retain(propositions[8:], empty=False)
        return propositions

    def _target_vectors(
        self, propositions: tuple[str, ...]
    ) -> dict[str, tuple[float, ...]]:
        return {
            proposition: (0.25, 1.0, float(index + 1))
            for index, proposition in enumerate(propositions)
        }

    def _context(
        self,
        *,
        job_id: str,
        propositions: tuple[str, ...],
        phase: str = "build",
        role: str = "source_active",
        pin: dict[str, object] | None = None,
        **kwargs,
    ) -> _RevectorizationContext:
        return _RevectorizationContext(
            database=self.database,
            job_id=job_id,
            phase=phase,
            active_role=role,
            active_pin=self._pin() if pin is None else pin,
            source_space=self.source_space,
            target_space=self.target_space,
            document_vectors=self._target_vectors(propositions),
            **kwargs,
        )

    def test_happy_path_pages_eight_then_two_and_promotes_atomically(self) -> None:
        propositions = self._seed_ten()
        source_pin = self._pin()["generation_pin"]
        context = self._context(job_id=str(uuid4()), propositions=propositions)

        result = revectorize(self._request(), context)

        self.assertEqual(result, {"schema_version": 1, "outcome": "activated"})
        self.assertEqual(tuple(map(len, context.embedding_calls)), (8, 2))
        self.assertTrue(context.promotion_proven)
        self.assertEqual(context.abandonment_calls, 0)
        action = self.database.connection.execute(
            """
            SELECT action_id, core_job_id, state, source_high_water,
                   checkpoint_mutation_sequence, promotion_high_water
            FROM memory_revectorizations
            """
        ).fetchone()
        self.assertEqual(action[0], context.job_id)
        self.assertEqual(action[1], context.job_id)
        self.assertEqual(action[2:], ("promoted", 2, 2, 2))
        generations = self.database.connection.execute(
            "SELECT generation_pin, state FROM memory_generations ORDER BY state"
        ).fetchall()
        self.assertIn((source_pin, "superseded"), generations)
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM memory_vectors WHERE generation_pin <> ?",
                (source_pin,),
            ),
            10,
        )
        self.assertGreater(context.active_generation.confirmations, 5)

    def test_revectorization_excludes_logically_forgotten_items_from_coverage(
        self,
    ) -> None:
        propositions = self._seed_ten()
        forgotten_text = propositions[-1]
        forgotten_memory_id = self.database.connection.execute(
            """
            SELECT memory_id
            FROM memory_revisions
            WHERE memory_scope_id = ? AND proposition_text = ?
            """,
            (_SCOPE_ID, forgotten_text),
        ).fetchone()[0]
        self.assertEqual(
            forget_item(
                SimpleNamespace(
                    payload={
                        "schema_version": 1,
                        "action_id": str(uuid4()),
                        "memory_id": forgotten_memory_id,
                        "memory_scope_id": _SCOPE_ID,
                        "expected_revision": 1,
                    }
                ),
                SimpleNamespace(provider_database=self.database),
            ),
            {"schema_version": 1, "outcome": "forgotten"},
        )
        context = self._context(job_id=str(uuid4()), propositions=propositions)

        self.assertEqual(
            revectorize(self._request(), context),
            {"schema_version": 1, "outcome": "activated"},
        )

        embedded = tuple(text for call in context.embedding_calls for text in call)
        self.assertEqual(len(embedded), 9)
        self.assertNotIn(forgotten_text, embedded)
        target_pin = self._pin()["generation_pin"]
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM memory_vectors WHERE generation_pin = ?",
                (target_pin,),
            ),
            9,
        )

    def test_empty_scope_promotes_without_embedding(self) -> None:
        self._retain(("Temporary generation seed.",), empty=True)

        def remove_current_memories(database) -> None:
            database.execute("DELETE FROM memory_vectors")
            database.execute("DELETE FROM memory_revisions")
            database.execute("DELETE FROM memories")
            database.execute("DELETE FROM memory_mutations")

        self.database.with_transaction(remove_current_memories)
        context = self._context(job_id=str(uuid4()), propositions=())

        self.assertEqual(
            revectorize(self._request(), context),
            {"schema_version": 1, "outcome": "activated"},
        )
        self.assertEqual(context.embedding_calls, [])
        self.assertEqual(
            self.database.connection.execute(
                """
                SELECT state, source_high_water, checkpoint_mutation_sequence,
                       last_memory_id, promotion_high_water
                FROM memory_revectorizations
                """
            ).fetchone(),
            ("promoted", 0, 0, None, 0),
        )

    def test_restart_skips_committed_page_and_never_resolves_source_provider(
        self,
    ) -> None:
        propositions = self._seed_ten()
        job_id = str(uuid4())
        first = self._context(
            job_id=job_id,
            propositions=propositions,
            fail_embedding_call=2,
        )

        with self.assertRaisesRegex(_HostTransient, "temporarily unavailable"):
            revectorize(self._request(), first)

        self.assertEqual(tuple(map(len, first.embedding_calls)), (8, 2))
        self.assertEqual(first.abandonment_calls, 0)
        self.assertEqual(
            self.database.connection.execute(
                """
                SELECT state, checkpoint_mutation_sequence, last_memory_id
                FROM memory_revectorizations WHERE action_id = ?
                """,
                (job_id,),
            ).fetchone()[0],
            "building",
        )
        self.assertEqual(
            self.database.scalar(
                """
                SELECT COUNT(*) FROM memory_vectors
                WHERE generation_pin = (
                    SELECT target_generation_pin FROM memory_revectorizations
                    WHERE action_id = ?
                )
                """,
                (job_id,),
            ),
            8,
        )

        resumed = self._context(job_id=job_id, propositions=propositions)
        self.assertEqual(
            revectorize(self._request(), resumed)["outcome"],
            "activated",
        )
        self.assertEqual(tuple(map(len, resumed.embedding_calls)), (2,))

    def test_concurrent_observe_is_caught_up_before_promotion(self) -> None:
        propositions = self._seed_ten()
        late = "Late concurrent proposition."

        def retain_late() -> None:
            self._retain((late,), empty=False)

        context = self._context(
            job_id=str(uuid4()),
            propositions=(*propositions, late),
            on_embed=retain_late,
        )

        self.assertEqual(
            revectorize(self._request(), context)["outcome"],
            "activated",
        )
        self.assertEqual(tuple(map(len, context.embedding_calls)), (8, 3))
        target_pin = self._pin()["generation_pin"]
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM memory_vectors WHERE generation_pin = ?",
                (target_pin,),
            ),
            11,
        )

    def test_unknown_host_proof_after_private_promotion_recovers_without_embedding(
        self,
    ) -> None:
        propositions = self._seed_ten()
        job_id = str(uuid4())
        initial = self._context(
            job_id=job_id,
            propositions=propositions,
            fail_after_promotion=True,
        )
        with self.assertRaisesRegex(_HostTransient, "outcome became unknown"):
            revectorize(self._request(), initial)
        self.assertFalse(initial.promotion_proven)
        self.assertEqual(
            self.database.connection.execute(
                "SELECT state FROM memory_revectorizations"
            ).fetchone(),
            ("promoted",),
        )
        target_pin = self._pin()
        recovering = self._context(
            job_id=job_id,
            propositions=propositions,
            phase="promotion_reconciliation",
            role="target_active",
            pin=target_pin,
        )

        self.assertEqual(
            revectorize(self._request(), recovering),
            {"schema_version": 1, "outcome": "activated"},
        )
        self.assertEqual(recovering.embedding_calls, [])
        self.assertEqual(recovering.confirm_promoted_calls, 1)
        self.assertTrue(recovering.promotion_proven)

    def test_cutover_reserved_source_active_retries_ready_promotion_without_embedding(
        self,
    ) -> None:
        propositions = self._seed_ten()
        job_id = str(uuid4())
        stalled = self._context(
            job_id=job_id,
            propositions=propositions,
            fail_promotion=True,
        )
        with self.assertRaises(_HostTransient):
            revectorize(self._request(), stalled)
        self.assertEqual(
            self.database.connection.execute(
                "SELECT state FROM memory_revectorizations"
            ).fetchone(),
            ("ready",),
        )

        resumed = self._context(
            job_id=job_id,
            propositions=propositions,
            phase="cutover_reconciliation",
            checkpoints=("cutover_reserved",),
        )
        self.assertEqual(
            revectorize(self._request(), resumed),
            {"schema_version": 1, "outcome": "activated"},
        )
        self.assertEqual(resumed.embedding_calls, [])
        self.assertEqual(resumed.promote_calls, 1)
        self.assertTrue(resumed.promotion_proven)

    def test_cancel_race_target_active_maps_to_promotion_reconciliation(self) -> None:
        propositions = self._seed_ten()
        job_id = str(uuid4())
        unknown = self._context(
            job_id=job_id,
            propositions=propositions,
            fail_after_promotion=True,
        )
        with self.assertRaises(_HostTransient):
            revectorize(self._request(), unknown)
        target_pin = self._pin()
        reconciling = self._context(
            job_id=job_id,
            propositions=propositions,
            phase="promotion_reconciliation",
            role="target_active",
            pin=target_pin,
            checkpoints=("cutover_reserved",),
        )

        self.assertEqual(
            revectorize(self._request(), reconciling),
            {"schema_version": 1, "outcome": "activated"},
        )
        self.assertEqual(reconciling.embedding_calls, [])
        self.assertEqual(reconciling.abandonment_calls, 0)
        self.assertEqual(reconciling.confirm_promoted_calls, 1)
        self.assertTrue(reconciling.promotion_proven)

    def test_cancel_requires_reacquisition_then_propagates_abandonment_proof(
        self,
    ) -> None:
        propositions = self._seed_ten()
        job_id = str(uuid4())
        building = self._context(
            job_id=job_id,
            propositions=propositions,
            checkpoints=("cancel_requested",),
        )

        with self.assertRaisesRegex(RuntimeError, "cancellation reconciliation"):
            revectorize(self._request(), building)
        self.assertFalse(building.abandonment_proven)
        self.assertEqual(building.abandonment_calls, 0)
        context = self._context(
            job_id=job_id,
            propositions=propositions,
            phase="cancel_reconciliation",
            checkpoints=("cancel_requested",),
        )
        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            revectorize(self._request(), context)

        self.assertTrue(context.abandonment_proven)
        self.assertEqual(context.abandonment_calls, 1)
        self.assertEqual(context.embedding_calls, [])
        self.assertEqual(
            self.database.connection.execute(
                "SELECT state FROM memory_revectorizations"
            ).fetchone(),
            ("abandoned",),
        )
        self.assertEqual(
            self.database.connection.execute(
                """
                SELECT state FROM memory_generations
                WHERE created_action_id IS NOT NULL
                """
            ).fetchone(),
            ("abandoned",),
        )
        self.assertEqual(self._pin()["state"], "active")

        repeated = self._context(
            job_id=job_id,
            propositions=propositions,
            phase="cancel_reconciliation",
            checkpoints=("cancel_requested",),
        )
        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            revectorize(self._request(), repeated)
        self.assertTrue(repeated.abandonment_proven)
        self.assertEqual(repeated.abandonment_calls, 1)
        self.assertEqual(repeated.embedding_calls, [])

    def test_invalid_target_output_waits_for_explicit_cancel_reconciliation(
        self,
    ) -> None:
        propositions = self._seed_ten()
        job_id = str(uuid4())
        context = self._context(job_id=job_id, propositions=propositions)
        context._document_vectors[propositions[0]] = (1.0, 2.0)

        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            revectorize(self._request(), context)

        self.assertFalse(context.abandonment_proven)
        self.assertEqual(context.abandonment_calls, 0)
        self.assertEqual(
            self.database.connection.execute(
                "SELECT state FROM memory_revectorizations"
            ).fetchone(),
            ("building",),
        )
        cancelling = self._context(
            job_id=job_id,
            propositions=propositions,
            phase="cancel_reconciliation",
            checkpoints=("cancel_requested",),
        )
        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            revectorize(self._request(), cancelling)
        self.assertTrue(cancelling.abandonment_proven)
        self.assertEqual(
            self.database.connection.execute(
                "SELECT state FROM memory_revectorizations"
            ).fetchone(),
            ("abandoned",),
        )

    def test_cancel_normalizes_legacy_failed_build_and_unblocks_next_job(self) -> None:
        propositions = self._seed_ten()
        failed_job_id = str(uuid4())
        failing = self._context(
            job_id=failed_job_id,
            propositions=propositions,
            fail_embedding_call=1,
        )
        with self.assertRaises(_HostTransient):
            revectorize(self._request(), failing)

        def mark_legacy_failed(database) -> None:
            changed = database.execute(
                """
                UPDATE memory_revectorizations
                SET state = 'failed'
                WHERE action_id = ? AND state = 'building'
                """.strip(),
                (failed_job_id,),
            )
            if changed != 1:
                raise AssertionError("legacy failure fixture was not established")

        self.database.with_transaction(mark_legacy_failed)
        cancelling = self._context(
            job_id=failed_job_id,
            propositions=propositions,
            phase="cancel_reconciliation",
            checkpoints=("cancel_requested",),
        )
        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            revectorize(self._request(), cancelling)

        self.assertTrue(cancelling.abandonment_proven)
        self.assertEqual(
            self.database.connection.execute(
                """
                SELECT action.state, generation.state
                FROM memory_revectorizations AS action
                JOIN memory_generations AS generation
                  ON generation.generation_pin = action.target_generation_pin
                WHERE action.action_id = ?
                """,
                (failed_job_id,),
            ).fetchone(),
            ("abandoned", "abandoned"),
        )

        succeeding = self._context(job_id=str(uuid4()), propositions=propositions)
        self.assertEqual(
            revectorize(self._request(), succeeding),
            {"schema_version": 1, "outcome": "activated"},
        )

    def test_ready_fence_blocks_observe_until_cancellation_abandons(self) -> None:
        propositions = self._seed_ten()
        job_id = str(uuid4())
        stalled = self._context(
            job_id=job_id,
            propositions=propositions,
            fail_promotion=True,
        )
        with self.assertRaises(_HostTransient):
            revectorize(self._request(), stalled)
        self.assertEqual(
            self.database.connection.execute(
                "SELECT state FROM memory_revectorizations"
            ).fetchone(),
            ("ready",),
        )
        mutation_count = self.database.scalar("SELECT COUNT(*) FROM memory_mutations")
        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            self._retain(("Blocked during cutover.",), empty=False)
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_mutations"),
            mutation_count,
        )
        self.assertEqual(
            self.database.connection.execute(
                """
                SELECT status, disposition FROM memory_observations
                ORDER BY rowid DESC LIMIT 1
                """
            ).fetchone(),
            ("reserved", None),
        )

        cancelling = self._context(
            job_id=job_id,
            propositions=propositions,
            phase="cancel_reconciliation",
            checkpoints=("cancel_requested",),
        )
        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            revectorize(self._request(), cancelling)
        self._retain(("Accepted after abandonment.",), empty=False)

    def test_request_payload_is_exact_and_handler_never_returns_already_active(
        self,
    ) -> None:
        propositions = self._seed_ten()
        context = self._context(job_id=str(uuid4()), propositions=propositions)
        malformed = (
            {},
            {"schema_version": True},
            {"schema_version": 2},
            {"schema_version": 1, "extra": None},
        )
        for payload in malformed:
            with (
                self.subTest(payload=payload),
                self.assertRaisesRegex(
                    LocalVectorMemoryError,
                    "^local vector Memory operation failed$",
                ),
            ):
                revectorize(SimpleNamespace(payload=payload), context)
        self.assertEqual(context.embedding_calls, [])


if __name__ == "__main__":
    unittest.main()
