from __future__ import annotations

import base64
import json
import math
import sqlite3
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from memory_runtime.strategy import (
    ACTIVE_GENERATION_PIN_SCHEMA_ID,
    LocalVectorMemoryError,
    observe,
    recall,
    resolve_active_generation,
)

_ROOT = Path(__file__).resolve().parents[1]
_MIGRATIONS = (
    _ROOT / "migrations" / "001_memory.sql",
    _ROOT / "migrations" / "002_revectorization_invariants.sql",
    _ROOT / "migrations" / "003_memory_manager.sql",
)

_SCOPE_ID = "tests.memory.scope"
_CAUSAL_ID = "tests.memory.causal"
_OTHER_CAUSAL_ID = "tests.memory.other_causal"
_BINDING_DIGEST = "sha256:" + ("1" * 64)
_VECTOR_SPACE_DIGEST = "sha256:" + ("2" * 64)
_ARTIFACT_DIGEST = "sha256:" + ("3" * 64)
_DESIRED_REVISION = "tests.settings.revision.1"


class _DatabaseFacade:
    def __init__(self, owner: _ProviderDatabase) -> None:
        self._owner = owner

    def _record(self) -> None:
        self._owner.current_statement_count += 1

    def fetch_one(
        self,
        sql: str,
        parameters: tuple[object, ...] = (),
    ) -> tuple[object, ...] | None:
        self._record()
        rows = self._owner.connection.execute(sql, parameters).fetchmany(2)
        if len(rows) > 1:
            raise AssertionError("fetch_one returned more than one row")
        return None if not rows else tuple(rows[0])

    def fetch_all(
        self,
        sql: str,
        parameters: tuple[object, ...] = (),
    ) -> tuple[tuple[object, ...], ...]:
        self._record()
        return tuple(
            tuple(row)
            for row in self._owner.connection.execute(sql, parameters).fetchall()
        )

    def execute(self, sql: str, parameters: tuple[object, ...] = ()) -> int:
        self._record()
        return self._owner.connection.execute(sql, parameters).rowcount


class _ProviderDatabase:
    def __init__(self) -> None:
        self.connection = sqlite3.connect(":memory:", isolation_level=None)
        self.connection.execute("PRAGMA foreign_keys = ON")
        for migration in _MIGRATIONS:
            self.connection.executescript(migration.read_text(encoding="utf-8"))
        self.in_transaction = False
        self.current_statement_count = 0
        self.max_statement_count = 0
        self.transaction_count = 0

    def close(self) -> None:
        self.connection.close()

    def with_transaction(self, work):
        if self.in_transaction:
            raise AssertionError("nested database transaction")
        self.in_transaction = True
        self.current_statement_count = 0
        self.transaction_count += 1
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            result = work(_DatabaseFacade(self))
            violations = self.connection.execute("PRAGMA foreign_key_check").fetchall()
            if violations:
                raise AssertionError(f"foreign-key violations: {violations!r}")
            self.connection.execute("COMMIT")
            return result
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise
        finally:
            self.max_statement_count = max(
                self.max_statement_count,
                self.current_statement_count,
            )
            self.in_transaction = False

    def scalar(self, sql: str, parameters: tuple[object, ...] = ()) -> object:
        row = self.connection.execute(sql, parameters).fetchone()
        if row is None or len(row) != 1:
            raise AssertionError("expected one scalar row")
        return row[0]


class _VectorSpace:
    def __init__(
        self,
        *,
        digest: str = _VECTOR_SPACE_DIGEST,
        artifact_digest: str = _ARTIFACT_DIGEST,
        revision_id: str = "tests.embedding.weights.1",
        normalization: str = "none",
    ) -> None:
        self.digest = digest
        self.payload = {
            "schema_id": "model.embed.vector_space.v1",
            "provider_id": "tests.embedding.provider",
            "provider_plugin_id": "tests.embedding.plugin",
            "provider_artifact_digest": artifact_digest,
            "model_id": "tests.embedding.model",
            "revision_kind": "immutable",
            "revision_id": revision_id,
            "dimensions": 3,
            "query_preprocessing_id": "tests.embedding.query.1",
            "document_preprocessing_id": "tests.embedding.document.1",
            "encoding": "base64-f32le",
            "normalization": normalization,
            "distance_metric": "cosine",
        }


class _EmbeddingResponse:
    def __init__(
        self,
        vectors: tuple[tuple[float, ...], ...],
        *,
        vector_space: _VectorSpace,
    ) -> None:
        self.vector_space = vector_space
        self.payload = {
            "schema_version": 1,
            "vectors": tuple(
                {"data": base64.b64encode(struct.pack("<3f", *vector)).decode("ascii")}
                for vector in vectors
            ),
            "vector_space": dict(vector_space.payload),
        }


class _GenerationAccess:
    def __init__(
        self,
        database: _ProviderDatabase,
        *,
        state: str,
        pin_result: dict[str, object] | None = None,
    ) -> None:
        self._database = database
        self.state = state
        self.desired_embedding_settings_revision = (
            _DESIRED_REVISION if state == "empty" else None
        )
        self._pin_result = pin_result
        self.confirm_current_calls = 0
        self.confirm_established_calls = 0
        self.established: dict[str, object] | None = None

    def confirm_current(self, **values: object) -> None:
        if not self._database.in_transaction:
            raise AssertionError("generation confirmation escaped the transaction")
        self.confirm_current_calls += 1
        if self.state == "empty":
            expected = {
                "generation_pin": None,
                "embedding_provider_id": None,
                "embedding_model_id": None,
                "vector_space_schema_id": None,
                "vector_space_digest": None,
            }
        else:
            assert self._pin_result is not None
            expected = {
                "generation_pin": self._pin_result["generation_pin"],
                "embedding_provider_id": self._pin_result["embedding_provider_id"],
                "embedding_model_id": self._pin_result["embedding_model_id"],
                "vector_space_schema_id": self._pin_result["vector_space_schema_id"],
                "vector_space_digest": self._pin_result["vector_space_digest"],
            }
        if values != expected:
            raise AssertionError((values, expected))

    def confirm_established(self, **values: object) -> None:
        if not self._database.in_transaction or self.state != "empty":
            raise AssertionError("generation establishment is out of context")
        if values["desired_embedding_settings_revision"] != _DESIRED_REVISION:
            raise AssertionError("wrong settings revision")
        self.confirm_established_calls += 1
        self.established = values


class _ObserveContext:
    def __init__(
        self,
        database: _ProviderDatabase,
        generation: _GenerationAccess,
        *,
        observation_id: str,
        inference_output: str,
        document_vectors: dict[str, tuple[float, ...]],
        vector_space: _VectorSpace,
        binding_digest: str = _BINDING_DIGEST,
        causal_exclusion_id: str = _CAUSAL_ID,
    ) -> None:
        self.provider_database = database
        self.embedding_generation = generation
        self.memory_scope_id = _SCOPE_ID
        self.observation_id = observation_id
        self.operation_binding_digest = binding_digest
        self.causal_exclusion_id = causal_exclusion_id
        self._inference_output = inference_output
        self._document_vectors = document_vectors
        self._vector_space = vector_space
        self.inference_calls: list[tuple[tuple[str, ...], int | None]] = []
        self.embedding_calls: list[tuple[str, ...]] = []

    def infer_retention(
        self,
        *,
        text_inputs: tuple[str, ...],
        max_output_tokens: int | None = None,
    ) -> object:
        if self.provider_database.in_transaction:
            raise AssertionError("inference ran inside a database transaction")
        self.inference_calls.append((text_inputs, max_output_tokens))
        return SimpleNamespace(text_outputs=(self._inference_output,))

    def embed_documents(self, *, text_inputs: tuple[str, ...]) -> _EmbeddingResponse:
        if self.provider_database.in_transaction:
            raise AssertionError("embedding ran inside a database transaction")
        self.embedding_calls.append(text_inputs)
        vectors = tuple(self._document_vectors[text] for text in text_inputs)
        return _EmbeddingResponse(vectors, vector_space=self._vector_space)


class _RecallContext:
    def __init__(
        self,
        database: _ProviderDatabase,
        generation: _GenerationAccess,
        *,
        query_vectors: tuple[tuple[float, ...], ...],
        vector_space: _VectorSpace,
        causal_exclusion_id: str = _OTHER_CAUSAL_ID,
        on_embed=None,
    ) -> None:
        self.provider_database = database
        self.embedding_generation = generation
        self.memory_scope_id = _SCOPE_ID
        self.causal_exclusion_id = causal_exclusion_id
        self._query_vectors = query_vectors
        self._vector_space = vector_space
        self._on_embed = on_embed
        self.embedding_calls = 0

    def embed_query(self) -> _EmbeddingResponse:
        if self.provider_database.in_transaction:
            raise AssertionError("query embedding ran inside a database transaction")
        self.embedding_calls += 1
        if self._on_embed is not None:
            self._on_embed()
        return _EmbeddingResponse(self._query_vectors, vector_space=self._vector_space)


def _retention_payload(*propositions: str) -> str:
    return json.dumps(
        {
            "decision": "retain" if propositions else "decline",
            "propositions": list(propositions),
        },
        separators=(",", ":"),
    )


class LocalVectorMemoryStrategyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database = _ProviderDatabase()
        self.vector_space = _VectorSpace()

    def tearDown(self) -> None:
        self.database.close()

    def _request(self, *text_inputs: str) -> object:
        return SimpleNamespace(text_inputs=tuple(text_inputs))

    def _pin_result(self) -> dict[str, object]:
        result = self.database.with_transaction(
            lambda database: resolve_active_generation(
                SimpleNamespace(memory_scope_id=_SCOPE_ID),
                SimpleNamespace(provider_database=database),
            )
        )
        self.assertEqual(result["schema_id"], ACTIVE_GENERATION_PIN_SCHEMA_ID)
        return result

    def _active_generation(self) -> _GenerationAccess:
        pin = self._pin_result()
        self.assertEqual(pin["state"], "active")
        return _GenerationAccess(self.database, state="active", pin_result=pin)

    def _retain(
        self,
        *,
        observation_id: str,
        propositions: tuple[str, ...],
        vectors: tuple[tuple[float, ...], ...],
        input_text: str = "Remember these durable facts.",
    ) -> _ObserveContext:
        context = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=observation_id,
            inference_output=_retention_payload(*propositions),
            document_vectors=dict(zip(propositions, vectors, strict=True)),
            vector_space=self.vector_space,
        )
        self.assertEqual(
            observe(self._request(input_text), context)["disposition"], "retained"
        )
        return context

    def _retain_active(
        self,
        *,
        observation_id: str,
        propositions: tuple[str, ...],
        vectors: tuple[tuple[float, ...], ...],
    ) -> _ObserveContext:
        context = _ObserveContext(
            self.database,
            self._active_generation(),
            observation_id=observation_id,
            inference_output=_retention_payload(*propositions),
            document_vectors=dict(zip(propositions, vectors, strict=True)),
            vector_space=self.vector_space,
        )
        self.assertEqual(
            observe(self._request("additional durable facts"), context)["disposition"],
            "retained",
        )
        return context

    def test_empty_retain_establishes_full_generation_and_cosine_recall(self) -> None:
        propositions = (
            "The access badge is blue.",
            "Ivan lives in Warsaw.",
        )
        context = self._retain(
            observation_id=str(uuid4()),
            propositions=propositions,
            vectors=((0.0, 1.0, 0.0), (1.0, 0.0, 0.0)),
        )

        self.assertEqual(len(context.inference_calls), 1)
        self.assertEqual(context.embedding_calls, [propositions])
        self.assertEqual(context.embedding_generation.confirm_established_calls, 1)
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_generations"), 1
        )
        self.assertEqual(self.database.scalar("SELECT COUNT(*) FROM memories"), 2)
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_revisions"), 2
        )
        self.assertEqual(self.database.scalar("SELECT COUNT(*) FROM memory_vectors"), 2)
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_mutations"), 1
        )
        self.assertEqual(self.database.max_statement_count, 13)

        generation_row = self.database.connection.execute(
            """
            SELECT embedding_provider_plugin_id,
                   embedding_provider_artifact_digest,
                   embedding_revision_kind,
                   embedding_revision_id,
                   query_preprocessing_id,
                   document_preprocessing_id
            FROM memory_generations
            """
        ).fetchone()
        self.assertEqual(
            generation_row,
            (
                self.vector_space.payload["provider_plugin_id"],
                _ARTIFACT_DIGEST,
                "immutable",
                self.vector_space.payload["revision_id"],
                self.vector_space.payload["query_preprocessing_id"],
                self.vector_space.payload["document_preprocessing_id"],
            ),
        )

        recall_context = _RecallContext(
            self.database,
            self._active_generation(),
            query_vectors=((1.0, 0.0, 0.0),),
            vector_space=self.vector_space,
        )
        result = recall(self._request("blue Warsaw"), recall_context)

        self.assertEqual(
            result, {"schema_version": 1, "items": [{"text": propositions[1]}]}
        )
        self.assertEqual(recall_context.embedding_calls, 1)
        self.assertGreaterEqual(
            recall_context.embedding_generation.confirm_current_calls, 3
        )

        self_excluding_context = _RecallContext(
            self.database,
            self._active_generation(),
            query_vectors=((1.0, 0.0, 0.0),),
            vector_space=self.vector_space,
            causal_exclusion_id=_CAUSAL_ID,
        )
        self.assertEqual(
            recall(self._request("Warsaw"), self_excluding_context),
            {"schema_version": 1, "items": []},
        )

    def test_deferred_revectorization_schema_cycle_supports_atomic_promotion(
        self,
    ) -> None:
        self._retain(
            observation_id=str(uuid4()),
            propositions=("The source generation has one current revision.",),
            vectors=((1.0, 0.0, 0.0),),
        )
        source_pin = self._pin_result()["generation_pin"]
        target_pin = str(uuid4())
        action_id = str(uuid4())
        core_job_id = action_id
        target_settings_revision = "tests.settings.revision.2"
        high_water = self.database.scalar(
            "SELECT MAX(mutation_sequence) FROM memory_mutations WHERE memory_scope_id = ?",
            (_SCOPE_ID,),
        )
        self.assertIs(type(high_water), int)
        assert isinstance(high_water, int)
        last_memory_id = self.database.scalar(
            """
            SELECT memory_id FROM memory_revisions
            WHERE memory_scope_id = ? AND mutation_sequence = ?
            ORDER BY memory_id DESC LIMIT 1
            """.strip(),
            (_SCOPE_ID, high_water),
        )
        self.assertIs(type(last_memory_id), str)

        def create_build(database: _DatabaseFacade) -> None:
            database.execute(
                """
                INSERT INTO memory_generations (
                    generation_pin,
                    memory_scope_id,
                    state,
                    embedding_provider_id,
                    embedding_provider_plugin_id,
                    embedding_provider_artifact_digest,
                    embedding_model_id,
                    embedding_revision_kind,
                    embedding_revision_id,
                    vector_space_schema_id,
                    vector_space_digest,
                    dimensions,
                    query_preprocessing_id,
                    document_preprocessing_id,
                    encoding,
                    normalization,
                    distance_metric,
                    desired_settings_revision,
                    created_observation_id,
                    created_action_id
                )
                SELECT ?,
                       memory_scope_id,
                       'building',
                       embedding_provider_id,
                       embedding_provider_plugin_id,
                       embedding_provider_artifact_digest,
                       embedding_model_id,
                       embedding_revision_kind,
                       embedding_revision_id,
                       vector_space_schema_id,
                       vector_space_digest,
                       dimensions,
                       query_preprocessing_id,
                       document_preprocessing_id,
                       encoding,
                       normalization,
                       distance_metric,
                       ?,
                       NULL,
                       ?
                FROM memory_generations
                WHERE memory_scope_id = ? AND generation_pin = ? AND state = 'active'
                """.strip(),
                (
                    target_pin,
                    target_settings_revision,
                    action_id,
                    _SCOPE_ID,
                    source_pin,
                ),
            )
            database.execute(
                """
                INSERT INTO memory_revectorizations (
                    action_id,
                    core_job_id,
                    memory_scope_id,
                    source_generation_pin,
                    target_generation_pin,
                    desired_settings_revision,
                    state,
                    source_high_water,
                    checkpoint_mutation_sequence,
                    last_memory_id,
                    promotion_high_water
                ) VALUES (?, ?, ?, ?, ?, ?, 'building', ?, 0, NULL, NULL)
                """.strip(),
                (
                    action_id,
                    core_job_id,
                    _SCOPE_ID,
                    source_pin,
                    target_pin,
                    target_settings_revision,
                    high_water,
                ),
            )

        self.database.with_transaction(create_build)
        self.assertEqual(
            self.database.connection.execute(
                """
                SELECT state, created_action_id
                FROM memory_generations
                WHERE generation_pin = ?
                """.strip(),
                (target_pin,),
            ).fetchone(),
            ("building", action_id),
        )

        def promote(database: _DatabaseFacade) -> None:
            database.execute(
                """
                UPDATE memory_generations
                SET state = 'superseded'
                WHERE memory_scope_id = ? AND generation_pin = ? AND state = 'active'
                """.strip(),
                (_SCOPE_ID, source_pin),
            )
            database.execute(
                """
                UPDATE memory_generations
                SET state = 'active'
                WHERE memory_scope_id = ? AND generation_pin = ? AND state = 'building'
                """.strip(),
                (_SCOPE_ID, target_pin),
            )
            database.execute(
                """
                UPDATE memory_revectorizations
                SET state = 'promoted',
                    checkpoint_mutation_sequence = ?,
                    last_memory_id = ?,
                    promotion_high_water = ?
                WHERE action_id = ? AND state = 'building'
                """.strip(),
                (high_water, last_memory_id, high_water, action_id),
            )

        self.database.with_transaction(promote)
        self.assertEqual(
            self.database.connection.execute(
                """
                SELECT generation_pin, state
                FROM memory_generations
                WHERE memory_scope_id = ?
                ORDER BY generation_pin
                """.strip(),
                (_SCOPE_ID,),
            ).fetchall(),
            sorted(((source_pin, "superseded"), (target_pin, "active"))),
        )
        self.assertEqual(
            self.database.connection.execute(
                """
                SELECT state, source_high_water, checkpoint_mutation_sequence,
                       promotion_high_water
                FROM memory_revectorizations
                WHERE action_id = ?
                """.strip(),
                (action_id,),
            ).fetchone(),
            ("promoted", high_water, high_water, high_water),
        )
        self.assertEqual(
            self.database.connection.execute("PRAGMA foreign_key_check").fetchall(),
            [],
        )

    def test_decline_stores_only_content_free_terminal_evidence(self) -> None:
        sentinel = "  do not retain SECRET-MEMORY-SENTINEL  "
        context = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=str(uuid4()),
            inference_output=_retention_payload(),
            document_vectors={},
            vector_space=self.vector_space,
        )

        result = observe(self._request(sentinel), context)

        self.assertEqual(result, {"schema_version": 1, "disposition": "declined"})
        self.assertEqual(len(context.inference_calls), 1)
        self.assertEqual(context.embedding_calls, [])
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_generations"), 0
        )
        self.assertEqual(self.database.scalar("SELECT COUNT(*) FROM memories"), 0)
        observation = self.database.connection.execute(
            "SELECT status, disposition, generation_pin, proposition_count FROM memory_observations"
        ).fetchone()
        self.assertEqual(observation, ("completed", "declined", None, 0))
        self.assertNotIn(sentinel, "\n".join(self.database.connection.iterdump()))

    def test_exact_whole_output_json_fence_is_accepted(self) -> None:
        proposition = "The user's smoke-test codename is Cobalt Finch 7429."
        context = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=str(uuid4()),
            inference_output=f"```json\n{_retention_payload(proposition)}\n```",
            document_vectors={proposition: (1.0, 0.0, 0.0)},
            vector_space=self.vector_space,
        )

        result = observe(self._request("remember my codename"), context)

        self.assertEqual(result, {"schema_version": 1, "disposition": "retained"})
        self.assertEqual(context.embedding_calls, [(proposition,)])
        self.assertEqual(self.database.scalar("SELECT COUNT(*) FROM memories"), 1)

    def test_retained_replay_reembeds_without_mutating_accepted_vectors(self) -> None:
        proposition = "Ivan prefers precise architectural boundaries."
        observation_id = str(uuid4())
        self._retain(
            observation_id=observation_id,
            propositions=(proposition,),
            vectors=((1.0, 0.0, 0.0),),
        )
        stored_before = self.database.scalar("SELECT vector_data FROM memory_vectors")
        replay = _ObserveContext(
            self.database,
            self._active_generation(),
            observation_id=observation_id,
            inference_output="not used",
            document_vectors={proposition: (0.5, 0.5, 0.0)},
            vector_space=self.vector_space,
        )

        result = observe(self._request("the original input is not re-compared"), replay)

        self.assertEqual(result["disposition"], "retained")
        self.assertEqual(replay.inference_calls, [])
        self.assertEqual(replay.embedding_calls, [(proposition,)])
        self.assertEqual(
            self.database.scalar("SELECT vector_data FROM memory_vectors"),
            stored_before,
        )
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_mutations"), 1
        )

    def test_reserved_observation_resumes_after_malformed_inference(self) -> None:
        observation_id = str(uuid4())
        first = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=observation_id,
            inference_output='{"decision":"decline","propositions":[],"extra":true}',
            document_vectors={},
            vector_space=self.vector_space,
        )
        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            observe(self._request("private input"), first)
        self.assertEqual(
            self.database.connection.execute(
                "SELECT status, disposition FROM memory_observations WHERE observation_id = ?",
                (observation_id,),
            ).fetchone(),
            ("reserved", None),
        )

        retry = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=observation_id,
            inference_output=_retention_payload(),
            document_vectors={},
            vector_space=self.vector_space,
        )
        self.assertEqual(
            observe(self._request("private input"), retry)["disposition"], "declined"
        )
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_observations"), 1
        )

    def test_completed_decline_replay_has_no_child_model_effect(self) -> None:
        observation_id = str(uuid4())
        first = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=observation_id,
            inference_output=_retention_payload(),
            document_vectors={},
            vector_space=self.vector_space,
        )
        self.assertEqual(
            observe(self._request("transient input"), first)["disposition"], "declined"
        )
        replay = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=observation_id,
            inference_output="must not be used",
            document_vectors={},
            vector_space=self.vector_space,
        )

        self.assertEqual(
            observe(self._request("uncompared replay input"), replay)["disposition"],
            "declined",
        )
        self.assertEqual(replay.inference_calls, [])
        self.assertEqual(replay.embedding_calls, [])

    def test_replay_binding_mismatch_fails_before_child_model_effect(self) -> None:
        observation_id = str(uuid4())
        first = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=observation_id,
            inference_output=_retention_payload(),
            document_vectors={},
            vector_space=self.vector_space,
        )
        observe(self._request("input"), first)
        mismatch = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=observation_id,
            inference_output="must not be used",
            document_vectors={},
            vector_space=self.vector_space,
            binding_digest="sha256:" + ("9" * 64),
        )

        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            observe(self._request("input"), mismatch)
        self.assertEqual(mismatch.inference_calls, [])
        self.assertEqual(mismatch.embedding_calls, [])

    def test_malformed_retention_outputs_fail_closed_with_only_reservations(
        self,
    ) -> None:
        malformed = (
            "not-json",
            f"before\n```json\n{_retention_payload()}\n```",
            f"```json\n{_retention_payload()}\n```\nafter",
            f"```json\n{_retention_payload()}\n```\n```json\n{_retention_payload()}\n```",
            f"```JSON\n{_retention_payload()}\n```",
            '{"decision":"decline","decision":"decline","propositions":[]}',
            '{"decision":"decline","propositions":[],"number":NaN}',
            '{"decision":"decline"}',
            '{"decision":"maybe","propositions":[]}',
            _retention_payload("not allowed on decline").replace("retain", "decline"),
            '{"decision":"retain","propositions":[]}',
            _retention_payload("duplicate", "duplicate"),
            _retention_payload(" padded "),
            _retention_payload(*(f"fact {index}" for index in range(9))),
            _retention_payload("x" * 8_193),
            _retention_payload("valid", "\ud800"),
        )
        for index, output in enumerate(malformed):
            with self.subTest(index=index):
                context = _ObserveContext(
                    self.database,
                    _GenerationAccess(self.database, state="empty"),
                    observation_id=str(uuid4()),
                    inference_output=output,
                    document_vectors={},
                    vector_space=self.vector_space,
                )
                with self.assertRaisesRegex(
                    LocalVectorMemoryError,
                    "^local vector Memory operation failed$",
                ):
                    observe(self._request(f"private input {index}"), context)
                self.assertEqual(context.embedding_calls, [])
        self.assertEqual(
            self.database.connection.execute(
                "SELECT DISTINCT status, disposition FROM memory_observations"
            ).fetchall(),
            [("reserved", None)],
        )
        self.assertEqual(self.database.scalar("SELECT COUNT(*) FROM memories"), 0)

    def test_full_64_block_boundary_preserves_whitespace_for_inference(self) -> None:
        inputs = ("  padded text  ", "   ", *(f"block-{index}" for index in range(62)))
        context = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=str(uuid4()),
            inference_output=_retention_payload(),
            document_vectors={},
            vector_space=self.vector_space,
        )

        self.assertEqual(
            observe(self._request(*inputs), context)["disposition"], "declined"
        )
        inference_inputs, max_tokens = context.inference_calls[0]
        self.assertEqual(len(inference_inputs), 65)
        self.assertEqual(inference_inputs[1:], inputs)
        self.assertEqual(max_tokens, 768)

    def test_vector_space_drift_on_replay_fails_without_private_mutation(self) -> None:
        proposition = "The corpus has one stable proposition."
        observation_id = str(uuid4())
        self._retain(
            observation_id=observation_id,
            propositions=(proposition,),
            vectors=((1.0, 0.0, 0.0),),
        )
        stored_before = self.database.scalar("SELECT vector_data FROM memory_vectors")
        drifted_space = _VectorSpace(
            digest="sha256:" + ("4" * 64),
            revision_id="tests.embedding.weights.2",
        )
        replay = _ObserveContext(
            self.database,
            self._active_generation(),
            observation_id=observation_id,
            inference_output="not used",
            document_vectors={proposition: (1.0, 0.0, 0.0)},
            vector_space=drifted_space,
        )

        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            observe(self._request("same operation"), replay)
        self.assertEqual(
            self.database.scalar("SELECT vector_data FROM memory_vectors"),
            stored_before,
        )
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_mutations"), 1
        )

    def test_unit_normalization_claim_rejects_non_unit_vectors(self) -> None:
        unit_space = _VectorSpace(normalization="unit_l2")
        context = _ObserveContext(
            self.database,
            _GenerationAccess(self.database, state="empty"),
            observation_id=str(uuid4()),
            inference_output=_retention_payload("One proposition."),
            document_vectors={"One proposition.": (2.0, 0.0, 0.0)},
            vector_space=unit_space,
        )

        with self.assertRaisesRegex(
            LocalVectorMemoryError,
            "^local vector Memory operation failed$",
        ):
            observe(self._request("remember"), context)
        self.assertEqual(self.database.scalar("SELECT COUNT(*) FROM memories"), 0)
        self.assertTrue(math.isfinite(2.0))

    def test_eight_item_page_respects_snapshot_high_water_during_concurrent_observe(
        self,
    ) -> None:
        initial = (
            "Initial semantic match.",
            *(f"Orthogonal fact {index}." for index in range(7)),
        )
        initial_vectors = ((1.0, 0.0, 0.0), *((0.0, 1.0, 0.0) for _ in range(7)))
        self._retain(
            observation_id=str(uuid4()),
            propositions=initial,
            vectors=initial_vectors,
        )
        self.assertEqual(self.database.max_statement_count, 31)
        founding_pin = self._pin_result()["generation_pin"]
        late = "Late semantic match."

        def commit_late_observation() -> None:
            context = self._retain_active(
                observation_id=str(uuid4()),
                propositions=(late,),
                vectors=((1.0, 0.0, 0.0),),
            )
            self.assertEqual(context.embedding_generation.confirm_established_calls, 0)

        recall_context = _RecallContext(
            self.database,
            self._active_generation(),
            query_vectors=((1.0, 0.0, 0.0),),
            vector_space=self.vector_space,
            on_embed=commit_late_observation,
        )

        snapshot_result = recall(self._request("semantic query"), recall_context)

        self.assertEqual(
            snapshot_result,
            {"schema_version": 1, "items": [{"text": initial[0]}]},
        )
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_generations"), 1
        )
        self.assertEqual(self._pin_result()["generation_pin"], founding_pin)
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_mutations"), 2
        )
        self.assertGreaterEqual(
            recall_context.embedding_generation.confirm_current_calls, 4
        )

        later_context = _RecallContext(
            self.database,
            self._active_generation(),
            query_vectors=((1.0, 0.0, 0.0),),
            vector_space=self.vector_space,
        )
        later_items = recall(self._request("semantic query"), later_context)["items"]
        self.assertEqual({item["text"] for item in later_items}, {initial[0], late})


if __name__ == "__main__":
    unittest.main()
