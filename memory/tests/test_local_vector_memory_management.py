from __future__ import annotations

import base64
import json
import struct
import unittest
from types import SimpleNamespace
from uuid import uuid4

from test_local_vector_memory_strategy import (
    _BINDING_DIGEST,
    _DESIRED_REVISION,
    _GenerationAccess,
    _ObserveContext,
    _ProviderDatabase,
    _RecallContext,
    _retention_payload,
    _VectorSpace,
)

from memory_runtime.management import (
    MAX_CONTRACT_INTEGER,
    MAX_QUERY_RESPONSE_BYTES,
    MAX_QUERY_SCAN_CANDIDATES,
    LocalVectorMemoryManagementError,
    forget_item,
    query_items,
)
from memory_runtime.strategy import observe, recall, resolve_active_generation

_SCOPE_ID = "tests.memory.manager.scope"
_OTHER_SCOPE_ID = "tests.memory.manager.other_scope"


class LocalVectorMemoryManagementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.database = _ProviderDatabase()
        self.vector_space = _VectorSpace()

    def tearDown(self) -> None:
        self.database.close()

    def _pin(self, memory_scope_id: str) -> dict[str, object]:
        return self.database.with_transaction(
            lambda database: resolve_active_generation(
                SimpleNamespace(memory_scope_id=memory_scope_id),
                SimpleNamespace(provider_database=database),
            )
        )

    def _retain(
        self,
        propositions: tuple[str, ...],
        *,
        memory_scope_id: str = _SCOPE_ID,
        observation_id: str | None = None,
        vectors: tuple[tuple[float, ...], ...] | None = None,
    ) -> tuple[str, _ObserveContext]:
        exact_observation_id = observation_id or str(uuid4())
        pin = self._pin(memory_scope_id)
        generation = (
            _GenerationAccess(self.database, state="empty")
            if pin["state"] == "empty"
            else _GenerationAccess(self.database, state="active", pin_result=pin)
        )
        exact_vectors = vectors or tuple(
            (1.0, float(index + 1), 0.5) for index in range(len(propositions))
        )
        context = _ObserveContext(
            self.database,
            generation,
            observation_id=exact_observation_id,
            inference_output=_retention_payload(*propositions),
            document_vectors=dict(zip(propositions, exact_vectors, strict=True)),
            vector_space=self.vector_space,
            causal_exclusion_id=f"{memory_scope_id}.causal",
        )
        context.memory_scope_id = memory_scope_id
        self.assertEqual(
            observe(SimpleNamespace(text_inputs=("remember",)), context),
            {"schema_version": 1, "disposition": "retained"},
        )
        return exact_observation_id, context

    def _query(self, **payload: object) -> dict[str, object]:
        return query_items(
            SimpleNamespace(payload={"schema_version": 1, "limit": 50, **payload}),
            SimpleNamespace(provider_database=self.database),
        )

    def _forget(
        self,
        *,
        memory_scope_id: str,
        memory_id: str,
        expected_revision: int = 1,
        action_id: str | None = None,
    ) -> dict[str, object]:
        return forget_item(
            SimpleNamespace(
                payload={
                    "schema_version": 1,
                    "action_id": action_id or str(uuid4()),
                    "memory_id": memory_id,
                    "memory_scope_id": memory_scope_id,
                    "expected_revision": expected_revision,
                }
            ),
            SimpleNamespace(provider_database=self.database),
        )

    def _current_rows(self) -> list[tuple[object, ...]]:
        return self.database.connection.execute(
            """
            SELECT revision.memory_id, revision.memory_scope_id,
                   revision.revision, revision.mutation_sequence,
                   revision.proposition_text
            FROM memories AS memory
            JOIN memory_revisions AS revision
              ON revision.memory_scope_id = memory.memory_scope_id
             AND revision.memory_id = memory.memory_id
             AND revision.revision = memory.current_revision
            LEFT JOIN memory_item_tombstones AS tombstone
              ON tombstone.memory_scope_id = revision.memory_scope_id
             AND tombstone.memory_id = revision.memory_id
            WHERE tombstone.memory_id IS NULL
            ORDER BY revision.mutation_sequence DESC, revision.memory_id DESC
            """
        ).fetchall()

    def _seed_live_revectorization(self, memory_scope_id: str) -> str:
        source_row = self.database.connection.execute(
            """
            SELECT generation_pin
            FROM memory_generations
            WHERE memory_scope_id = ? AND state = 'active'
            """,
            (memory_scope_id,),
        ).fetchone()
        self.assertIsNotNone(source_row)
        source_pin = source_row[0]
        action_id = str(uuid4())
        target_pin = f"{action_id}.target"
        connection = self.database.connection
        connection.execute("BEGIN IMMEDIATE")
        try:
            connection.execute(
                """
                INSERT INTO memory_generations (
                    generation_pin, memory_scope_id, state,
                    embedding_provider_id, embedding_provider_plugin_id,
                    embedding_provider_artifact_digest, embedding_model_id,
                    embedding_revision_kind, embedding_revision_id,
                    vector_space_schema_id, vector_space_digest, dimensions,
                    query_preprocessing_id, document_preprocessing_id,
                    encoding, normalization, distance_metric,
                    desired_settings_revision, created_observation_id,
                    created_action_id
                )
                SELECT ?, memory_scope_id, 'building',
                       embedding_provider_id, embedding_provider_plugin_id,
                       embedding_provider_artifact_digest, embedding_model_id,
                       embedding_revision_kind, embedding_revision_id,
                       vector_space_schema_id, vector_space_digest, dimensions,
                       query_preprocessing_id, document_preprocessing_id,
                       encoding, normalization, distance_metric,
                       ?, NULL, ?
                FROM memory_generations
                WHERE memory_scope_id = ? AND generation_pin = ?
                """,
                (
                    target_pin,
                    f"{_DESIRED_REVISION}.target.{action_id}",
                    action_id,
                    memory_scope_id,
                    source_pin,
                ),
            )
            connection.execute(
                """
                INSERT INTO memory_revectorizations (
                    action_id, core_job_id, memory_scope_id,
                    source_generation_pin, target_generation_pin,
                    desired_settings_revision, state, source_high_water,
                    checkpoint_mutation_sequence, last_memory_id,
                    promotion_high_water
                ) VALUES (?, ?, ?, ?, ?, ?, 'building', 0, 0, NULL, NULL)
                """,
                (
                    action_id,
                    action_id,
                    memory_scope_id,
                    source_pin,
                    target_pin,
                    f"{_DESIRED_REVISION}.target.{action_id}",
                ),
            )
            connection.execute("COMMIT")
        except BaseException:
            connection.execute("ROLLBACK")
            raise
        return action_id

    def _bulk_seed_current_revisions(
        self,
        count: int,
        *,
        text_factory=None,
    ) -> None:
        pin = self._pin(_SCOPE_ID)
        self.assertEqual(pin["state"], "active")
        generation_pin = pin["generation_pin"]
        connection = self.database.connection
        connection.execute("BEGIN IMMEDIATE")
        try:
            for batch_start in range(0, count, 8):
                batch_count = min(8, count - batch_start)
                observation_id = f"tests.bulk.observation.{batch_start}"
                connection.execute(
                    """
                    INSERT INTO memory_observations (
                        observation_id, memory_scope_id,
                        operation_binding_digest, causal_exclusion_id,
                        status, disposition, generation_pin, proposition_count
                    ) VALUES (?, ?, ?, ?, 'completed', 'retained', ?, ?)
                    """,
                    (
                        observation_id,
                        _SCOPE_ID,
                        _BINDING_DIGEST,
                        f"tests.bulk.causal.{batch_start}",
                        generation_pin,
                        batch_count,
                    ),
                )
                cursor = connection.execute(
                    """
                    INSERT INTO memory_mutations (
                        memory_scope_id, observation_id, mutation_kind,
                        generation_pin
                    ) VALUES (?, ?, 'observation_retained', ?)
                    """,
                    (_SCOPE_ID, observation_id, generation_pin),
                )
                mutation_sequence = cursor.lastrowid
                for ordinal in range(batch_count):
                    item_number = batch_start + ordinal
                    memory_id = f"tests.bulk.memory.{item_number:05d}"
                    connection.execute(
                        """
                        INSERT INTO memories (
                            memory_id, memory_scope_id, current_revision
                        ) VALUES (?, ?, 1)
                        """,
                        (memory_id, _SCOPE_ID),
                    )
                    connection.execute(
                        """
                        INSERT INTO memory_revisions (
                            memory_scope_id, memory_id, revision,
                            created_observation_id, proposition_ordinal,
                            causal_exclusion_id, proposition_text,
                            mutation_sequence
                        ) VALUES (?, ?, 1, ?, ?, ?, ?, ?)
                        """,
                        (
                            _SCOPE_ID,
                            memory_id,
                            observation_id,
                            ordinal,
                            f"tests.bulk.causal.{batch_start}",
                            (
                                text_factory(item_number)
                                if text_factory is not None
                                else f"Bulk proposition {item_number}."
                            ),
                            mutation_sequence,
                        ),
                    )
            connection.execute("COMMIT")
        except BaseException:
            connection.execute("ROLLBACK")
            raise

    def _advance_current_revision(
        self,
        *,
        memory_id: str,
        proposition_text: str,
    ) -> None:
        pin = self._pin(_SCOPE_ID)
        self.assertEqual(pin["state"], "active")
        generation_pin = pin["generation_pin"]
        observation_id = str(uuid4())
        causal_exclusion_id = f"{observation_id}.causal"
        connection = self.database.connection
        connection.execute("BEGIN IMMEDIATE")
        try:
            connection.execute(
                """
                INSERT INTO memory_observations (
                    observation_id, memory_scope_id,
                    operation_binding_digest, causal_exclusion_id,
                    status, disposition, generation_pin, proposition_count
                ) VALUES (?, ?, ?, ?, 'completed', 'retained', ?, 1)
                """,
                (
                    observation_id,
                    _SCOPE_ID,
                    _BINDING_DIGEST,
                    causal_exclusion_id,
                    generation_pin,
                ),
            )
            mutation_sequence = connection.execute(
                """
                INSERT INTO memory_mutations (
                    memory_scope_id, observation_id, mutation_kind,
                    generation_pin
                ) VALUES (?, ?, 'observation_retained', ?)
                """,
                (_SCOPE_ID, observation_id, generation_pin),
            ).lastrowid
            connection.execute(
                """
                INSERT INTO memory_revisions (
                    memory_scope_id, memory_id, revision,
                    created_observation_id, proposition_ordinal,
                    causal_exclusion_id, proposition_text,
                    mutation_sequence
                ) VALUES (?, ?, 2, ?, 0, ?, ?, ?)
                """,
                (
                    _SCOPE_ID,
                    memory_id,
                    observation_id,
                    causal_exclusion_id,
                    proposition_text,
                    mutation_sequence,
                ),
            )
            connection.execute(
                """
                INSERT INTO memory_vectors (
                    memory_scope_id, generation_pin, memory_id,
                    memory_revision, vector_space_digest, dimensions,
                    vector_data
                )
                SELECT ?, generation_pin, ?, 2, vector_space_digest,
                       dimensions, ?
                FROM memory_generations
                WHERE memory_scope_id = ? AND generation_pin = ?
                """,
                (
                    _SCOPE_ID,
                    memory_id,
                    struct.pack("<3f", 0.0, 0.0, 1.0),
                    _SCOPE_ID,
                    generation_pin,
                ),
            )
            connection.execute(
                """
                UPDATE memories
                SET current_revision = 2
                WHERE memory_scope_id = ? AND memory_id = ?
                  AND current_revision = 1
                """,
                (_SCOPE_ID, memory_id),
            )
            connection.execute("COMMIT")
        except BaseException:
            connection.execute("ROLLBACK")
            raise

    def test_query_is_newest_first_keyset_paginated_and_searchable(self) -> None:
        self._retain(("Alpha one.", "Special alpha.", "Alpha three."))
        self._retain(("Beta one.", "Beta two.", "Special beta."))
        self._retain(("Other scope item.",), memory_scope_id=_OTHER_SCOPE_ID)
        expected = self._current_rows()

        seen: list[dict[str, object]] = []
        cursor: object | None = None
        while True:
            payload: dict[str, object] = {"limit": 2}
            if cursor is not None:
                payload["cursor"] = cursor
            page = self._query(**payload)
            seen.extend(page["items"])
            cursor = page.get("next_cursor")
            if cursor is None:
                break

        self.assertEqual(
            [
                (
                    item["memory_id"],
                    item["memory_scope_id"],
                    item["revision"],
                    item["retained_sequence"],
                    item["text"],
                )
                for item in seen
            ],
            expected,
        )
        search = self._query(limit=2, search="special")
        self.assertEqual(
            {item["text"] for item in search["items"]},
            {"Special alpha.", "Special beta."},
        )
        self.assertNotIn("next_cursor", search)

    def test_query_enforces_contract_integer_bounds_and_rejects_malformed_input(
        self,
    ) -> None:
        def query_rows(
            rows: tuple[tuple[object, ...], ...],
            **payload: object,
        ) -> dict[str, object]:
            database = SimpleNamespace(fetch_all=lambda _sql, _parameters: rows)
            provider_database = SimpleNamespace(
                with_transaction=lambda operation: operation(database)
            )
            return query_items(
                SimpleNamespace(payload={"schema_version": 1, "limit": 1, **payload}),
                SimpleNamespace(provider_database=provider_database),
            )

        def cursor(sequence: int) -> str:
            document = json.dumps(
                {
                    "schema_version": 1,
                    "retained_sequence": sequence,
                    "memory_id": "tests.cursor.memory",
                },
                separators=(",", ":"),
                sort_keys=True,
            ).encode("ascii")
            return base64.urlsafe_b64encode(document).rstrip(b"=").decode("ascii")

        maximum_row = (
            "tests.maximum.memory",
            _SCOPE_ID,
            MAX_CONTRACT_INTEGER,
            MAX_CONTRACT_INTEGER,
            "Maximum contract integer proposition.",
        )
        maximum_page = query_rows((maximum_row,))
        self.assertEqual(
            (
                maximum_page["items"][0]["revision"],
                maximum_page["items"][0]["retained_sequence"],
            ),
            (MAX_CONTRACT_INTEGER, MAX_CONTRACT_INTEGER),
        )
        self.assertEqual(
            query_rows((), cursor=cursor(MAX_CONTRACT_INTEGER)),
            {"schema_version": 1, "items": []},
        )

        for label, row in (
            (
                "revision",
                (
                    "tests.too-large-revision.memory",
                    _SCOPE_ID,
                    MAX_CONTRACT_INTEGER + 1,
                    MAX_CONTRACT_INTEGER,
                    "Too-large revision proposition.",
                ),
            ),
            (
                "retained_sequence",
                (
                    "tests.too-large-sequence.memory",
                    _SCOPE_ID,
                    MAX_CONTRACT_INTEGER,
                    MAX_CONTRACT_INTEGER + 1,
                    "Too-large retained sequence proposition.",
                ),
            ),
        ):
            with (
                self.subTest(field=label),
                self.assertRaises(LocalVectorMemoryManagementError),
            ):
                query_rows((row,))
        with self.assertRaises(LocalVectorMemoryManagementError):
            query_rows((), cursor=cursor(MAX_CONTRACT_INTEGER + 1))

        for payload in (
            {"limit": 0},
            {"limit": 51},
            {"limit": 1, "search": ""},
            {"limit": 1, "cursor": "not-base64!"},
            {"limit": 1, "unknown": True},
        ):
            with (
                self.subTest(payload=payload),
                self.assertRaises(LocalVectorMemoryManagementError),
            ):
                query_items(
                    SimpleNamespace(payload={"schema_version": 1, **payload}),
                    SimpleNamespace(provider_database=self.database),
                )

    def test_no_match_search_scans_at_most_one_bounded_window(self) -> None:
        self._retain(("Initial proposition.",))
        self._bulk_seed_current_revisions(MAX_QUERY_SCAN_CANDIDATES + 2)

        first = self._query(limit=1, search="definitely absent sentinel")

        self.assertEqual(first["items"], [])
        self.assertIn("next_cursor", first)
        second = self._query(
            limit=1,
            search="definitely absent sentinel",
            cursor=first["next_cursor"],
        )
        self.assertEqual(second, {"schema_version": 1, "items": []})

    def test_query_byte_budget_pages_whole_maximum_unicode_items(self) -> None:
        self._retain(("Temporary generation seed.",))
        seed_memory_id = self._current_rows()[0][0]
        self.assertEqual(
            self._forget(memory_scope_id=_SCOPE_ID, memory_id=seed_memory_id)[
                "outcome"
            ],
            "forgotten",
        )
        self._bulk_seed_current_revisions(
            50,
            text_factory=lambda index: ("😀" * 8_190) + f"{index:02d}",
        )

        seen: list[dict[str, object]] = []
        cursor: object | None = None
        page_count = 0
        while True:
            payload: dict[str, object] = {"limit": 50}
            if cursor is not None:
                payload["cursor"] = cursor
            page = self._query(**payload)
            page_count += 1
            serialized = json.dumps(
                page,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
            self.assertLessEqual(len(serialized), MAX_QUERY_RESPONSE_BYTES)
            self.assertTrue(page["items"])
            seen.extend(page["items"])
            cursor = page.get("next_cursor")
            if cursor is None:
                break

        self.assertGreater(page_count, 1)
        self.assertEqual(len(seen), 50)
        self.assertEqual(len({item["memory_id"] for item in seen}), 50)
        self.assertTrue(all(len(item["text"]) == 8_192 for item in seen))

    def test_forget_is_idempotent_and_replay_cannot_resurrect_memory(self) -> None:
        observation_id, _context = self._retain(
            ("Forget this proposition.", "Keep this proposition."),
            vectors=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
        )
        target = self.database.connection.execute(
            """
            SELECT memory_id
            FROM memory_revisions
            WHERE created_observation_id = ? AND proposition_ordinal = 0
            """,
            (observation_id,),
        ).fetchone()[0]
        action_id = str(uuid4())

        self.assertEqual(
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id=target,
                action_id=action_id,
            )["outcome"],
            "forgotten",
        )
        self.assertEqual(
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id=target,
                action_id=action_id,
            )["outcome"],
            "forgotten",
        )
        self.assertEqual(
            self._forget(memory_scope_id=_SCOPE_ID, memory_id=target)["outcome"],
            "already_forgotten",
        )
        self.assertNotIn(target, {item["memory_id"] for item in self._query()["items"]})

        recall_context = _RecallContext(
            self.database,
            _GenerationAccess(
                self.database,
                state="active",
                pin_result=self._pin(_SCOPE_ID),
            ),
            query_vectors=((1.0, 0.0, 0.0),),
            vector_space=self.vector_space,
        )
        recall_context.memory_scope_id = _SCOPE_ID
        self.assertEqual(
            recall(SimpleNamespace(text_inputs=("forgotten",)), recall_context),
            {"schema_version": 1, "items": []},
        )

        replay_context = _ObserveContext(
            self.database,
            _GenerationAccess(
                self.database,
                state="active",
                pin_result=self._pin(_SCOPE_ID),
            ),
            observation_id=observation_id,
            inference_output=_retention_payload(
                "Forget this proposition.", "Keep this proposition."
            ),
            document_vectors={
                "Forget this proposition.": (1.0, 0.0, 0.0),
                "Keep this proposition.": (0.0, 1.0, 0.0),
            },
            vector_space=self.vector_space,
            causal_exclusion_id=f"{_SCOPE_ID}.causal",
        )
        replay_context.memory_scope_id = _SCOPE_ID
        self.assertEqual(
            observe(SimpleNamespace(text_inputs=("remember",)), replay_context),
            {"schema_version": 1, "disposition": "retained"},
        )
        self.assertNotIn(target, {item["memory_id"] for item in self._query()["items"]})
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM memory_revisions WHERE memory_id = ?", (target,)
            ),
            1,
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM memory_vectors WHERE memory_id = ?", (target,)
            ),
            1,
        )

    def test_forget_records_stable_conflicts_and_rejects_action_aliasing(self) -> None:
        self._retain(("Current proposition.",))
        memory_id = self._current_rows()[0][0]
        action_id = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"
        self.assertEqual(
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id=memory_id,
                expected_revision=2,
                action_id=action_id,
            )["outcome"],
            "revision_conflict",
        )
        self.assertEqual(
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id=memory_id,
                expected_revision=2,
                action_id=action_id,
            )["outcome"],
            "revision_conflict",
        )
        with self.assertRaises(LocalVectorMemoryManagementError):
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id=memory_id,
                expected_revision=1,
                action_id=action_id,
            )
        action_count = self.database.scalar(
            "SELECT COUNT(*) FROM memory_item_forget_actions"
        )
        for invalid_action_id in (
            "not-a-uuid",
            action_id.upper(),
            action_id.replace("-", ""),
            f"{{{action_id}}}",
            f"{action_id} ",
        ):
            with (
                self.subTest(action_id=invalid_action_id),
                self.assertRaises(LocalVectorMemoryManagementError),
            ):
                self._forget(
                    memory_scope_id=_SCOPE_ID,
                    memory_id=memory_id,
                    action_id=invalid_action_id,
                )
        self.assertEqual(
            self.database.scalar("SELECT COUNT(*) FROM memory_item_forget_actions"),
            action_count,
        )
        self.assertEqual(
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id="tests.missing.memory",
            )["outcome"],
            "not_found",
        )
        maximum_action_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb"
        self.assertEqual(
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id="tests.maximum-revision.missing",
                expected_revision=MAX_CONTRACT_INTEGER,
                action_id=maximum_action_id,
            )["outcome"],
            "not_found",
        )
        self.assertEqual(
            self.database.scalar(
                """
                SELECT expected_revision
                FROM memory_item_forget_actions
                WHERE action_id = ?
                """,
                (maximum_action_id,),
            ),
            MAX_CONTRACT_INTEGER,
        )
        too_large_action_id = "cccccccc-cccc-4ccc-8ccc-cccccccccccc"
        with self.assertRaises(LocalVectorMemoryManagementError):
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id="tests.too-large-revision.missing",
                expected_revision=MAX_CONTRACT_INTEGER + 1,
                action_id=too_large_action_id,
            )
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM memory_item_forget_actions WHERE action_id = ?",
                (too_large_action_id,),
            ),
            0,
        )

    def test_forgotten_item_stays_hidden_after_a_later_revision(self) -> None:
        self._retain(("Original proposition.",))
        memory_id = self._current_rows()[0][0]
        self.assertEqual(
            self._forget(memory_scope_id=_SCOPE_ID, memory_id=memory_id)["outcome"],
            "forgotten",
        )

        self._advance_current_revision(
            memory_id=memory_id,
            proposition_text="Revised proposition.",
        )

        page = self._query()
        self.assertEqual(page, {"schema_version": 1, "items": []})
        self.assertEqual(
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id=memory_id,
                expected_revision=1,
            )["outcome"],
            "revision_conflict",
        )
        self.assertEqual(
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id=memory_id,
                expected_revision=2,
            )["outcome"],
            "already_forgotten",
        )
        self.assertEqual(
            self.database.scalar(
                """
                SELECT forgotten_revision
                FROM memory_item_tombstones
                WHERE memory_scope_id = ? AND memory_id = ?
                """,
                (_SCOPE_ID, memory_id),
            ),
            1,
        )

    def test_live_revectorization_blocks_only_its_exact_scope_and_is_retryable(
        self,
    ) -> None:
        self._retain(("Target proposition.",), memory_scope_id=_SCOPE_ID)
        self._retain(("Other proposition.",), memory_scope_id=_OTHER_SCOPE_ID)
        target_memory_id = next(
            row[0] for row in self._current_rows() if row[1] == _SCOPE_ID
        )
        other_memory_id = next(
            row[0] for row in self._current_rows() if row[1] == _OTHER_SCOPE_ID
        )
        self._seed_live_revectorization(_OTHER_SCOPE_ID)

        self.assertEqual(
            self._forget(
                memory_scope_id=_SCOPE_ID,
                memory_id=target_memory_id,
            )["outcome"],
            "forgotten",
        )
        blocked_action = str(uuid4())
        self.assertEqual(
            self._forget(
                memory_scope_id=_OTHER_SCOPE_ID,
                memory_id=other_memory_id,
                action_id=blocked_action,
            )["outcome"],
            "revectorization_in_progress",
        )
        self.assertEqual(
            self.database.scalar(
                "SELECT COUNT(*) FROM memory_item_forget_actions WHERE action_id = ?",
                (blocked_action,),
            ),
            0,
        )


if __name__ == "__main__":
    unittest.main()
