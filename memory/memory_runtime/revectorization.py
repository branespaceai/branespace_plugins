"""Restart-idempotent private vector-generation migration.

The host context is intentionally duck typed.  This module has no Core import
and receives no provider registry, secret, bearer, or generic invocation seam.
"""

from __future__ import annotations

import math
import struct
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, NoReturn
from uuid import NAMESPACE_URL, uuid5

from .strategy import (
    MAX_DATABASE_PAGE_ROWS,
    MODEL_EMBED_DISTANCE_METRIC,
    MODEL_EMBED_VECTOR_ENCODING,
    MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
    _failure,
    _Generation,
    _generation_from_row,
    _require_dimensions,
    _require_exact_text,
    _require_generation_matches,
    _require_identifier,
    _require_one_of,
    _require_proposition,
    _require_same_vector_space,
    _require_sha256,
    _VectorSpace,
)

_PHASE_BUILD = "build"
_PHASE_CANCEL_RECONCILIATION = "cancel_reconciliation"
_PHASE_CUTOVER_RECONCILIATION = "cutover_reconciliation"
_PHASE_PROMOTION_RECONCILIATION = "promotion_reconciliation"
_ROLE_SOURCE_ACTIVE = "source_active"
_ROLE_TARGET_ACTIVE = "target_active"

_GENERATION_BY_PIN_SELECT = """
SELECT generation_pin,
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
       desired_settings_revision
FROM memory_generations
WHERE memory_scope_id = ? AND generation_pin = ?
""".strip()

_ACTIVE_GENERATION_SELECT = """
SELECT generation_pin,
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
       desired_settings_revision
FROM memory_generations
WHERE memory_scope_id = ? AND state = 'active'
""".strip()

_ACTION_SELECT = """
SELECT action_id,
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
FROM memory_revectorizations
WHERE action_id = ?
""".strip()


class _RevectorizationResumeRequired(RuntimeError):
    """A host lifecycle fence changed and the Job must be reacquired."""


@dataclass(frozen=True, slots=True)
class _SourceVectorSpace:
    provider_id: str
    model_id: str
    schema_id: str
    digest: str


@dataclass(frozen=True, slots=True)
class _Inputs:
    job_id: str
    phase: str
    memory_scope_id: str
    operation_binding_digest: str
    desired_settings_revision: str
    source_space: _SourceVectorSpace
    target_space: _VectorSpace
    active_role: str


@dataclass(frozen=True, slots=True)
class _Action:
    job_id: str
    memory_scope_id: str
    source_generation_pin: str
    target_generation_pin: str
    desired_settings_revision: str
    state: str
    source_high_water: int
    checkpoint_mutation_sequence: int
    last_memory_id: str | None
    promotion_high_water: int | None


@dataclass(frozen=True, slots=True)
class _RevisionCandidate:
    mutation_sequence: int
    memory_id: str
    revision: int
    proposition_text: str


@dataclass(frozen=True, slots=True)
class _BuildState:
    source: _Generation
    target: _Generation
    action: _Action


def revectorize(request: Any, context: Any) -> dict[str, object]:
    """Build, resume, reconcile, or abandon one exact Job-owned generation."""

    inputs = _inputs(request, context)
    if inputs.phase == _PHASE_BUILD:
        _require_role(inputs, _ROLE_SOURCE_ACTIVE)
        return _build(context, inputs)
    if inputs.phase == _PHASE_CANCEL_RECONCILIATION:
        _require_role(inputs, _ROLE_SOURCE_ACTIVE)
        return _complete_abandonment(context, inputs)
    if inputs.phase == _PHASE_CUTOVER_RECONCILIATION:
        _require_role(inputs, _ROLE_SOURCE_ACTIVE)
        return _promote_ready(context, inputs, checkpoint="cutover_reserved")
    if inputs.phase == _PHASE_PROMOTION_RECONCILIATION:
        _require_role(inputs, _ROLE_TARGET_ACTIVE)
        return _confirm_promoted(context, inputs)
    raise _failure()


def _build(context: Any, inputs: _Inputs) -> dict[str, object]:
    state = context.provider_database.with_transaction(
        lambda database: _load_or_create_build(
            database=database,
            context=context,
            inputs=inputs,
        )
    )
    if type(state) is not _BuildState:
        raise _failure()

    while state.action.state == "building":
        _require_active_checkpoint(context, inputs)
        page = context.provider_database.with_transaction(
            lambda database, expected=state: _load_missing_page(
                database=database,
                context=context,
                inputs=inputs,
                expected=expected,
            )
        )
        if not page:
            state = context.provider_database.with_transaction(
                lambda database, expected=state: _mark_ready_if_complete(
                    database=database,
                    context=context,
                    inputs=inputs,
                    expected=expected,
                )
            )
            continue

        response = context.embed_documents(
            text_inputs=tuple(candidate.proposition_text for candidate in page)
        )
        vectors = _target_vectors_from_response(
            response,
            target=inputs.target_space,
            expected_count=len(page),
        )
        _require_active_checkpoint(context, inputs)
        state = context.provider_database.with_transaction(
            lambda database, expected=state, exact_page=page, exact_vectors=vectors: (
                _commit_page(
                    database=database,
                    context=context,
                    inputs=inputs,
                    expected=expected,
                    page=exact_page,
                    vectors=exact_vectors,
                )
            )
        )

    if state.action.state != "ready":
        raise _failure()
    return _promote_ready(context, inputs, checkpoint="active")


def _promote_ready(
    context: Any,
    inputs: _Inputs,
    *,
    checkpoint: str,
) -> dict[str, object]:
    _require_exact_checkpoint(context, checkpoint)
    context.promote(
        lambda database: _commit_promotion(
            database=database,
            context=context,
            inputs=inputs,
        )
    )
    return _activated_response()


def _confirm_promoted(context: Any, inputs: _Inputs) -> dict[str, object]:
    context.confirm_promoted(
        lambda database: _verify_promoted(
            database=database,
            context=context,
            inputs=inputs,
        )
    )
    return _activated_response()


def _complete_abandonment(
    context: Any,
    inputs: _Inputs,
) -> NoReturn:
    context.complete_abandonment(
        lambda database: _commit_abandonment(
            database=database,
            context=context,
            inputs=inputs,
        )
    )
    raise _failure()


def _load_or_create_build(
    *,
    database: Any,
    context: Any,
    inputs: _Inputs,
) -> _BuildState:
    source = _load_confirmed_active_generation(
        database=database,
        context=context,
        inputs=inputs,
        role=_ROLE_SOURCE_ACTIVE,
    )
    _require_source_space(source, inputs.source_space)
    if source.vector_space_digest == inputs.target_space.digest:
        raise _failure()

    action = _action_from_row(database.fetch_one(_ACTION_SELECT, (inputs.job_id,)))
    if action is None:
        target_pin = _target_generation_pin(inputs.job_id)
        high_water, _last_memory_id = _current_revision_cursor(
            database,
            memory_scope_id=inputs.memory_scope_id,
        )
        target = _generation_from_target(
            generation_pin=target_pin,
            desired_settings_revision=inputs.desired_settings_revision,
            target=inputs.target_space,
        )
        _insert_target_generation(
            database,
            memory_scope_id=inputs.memory_scope_id,
            job_id=inputs.job_id,
            target=target,
        )
        database.execute(
            """
            INSERT INTO memory_revectorizations (
                action_id, core_job_id, memory_scope_id,
                source_generation_pin, target_generation_pin,
                desired_settings_revision, state, source_high_water,
                checkpoint_mutation_sequence, last_memory_id,
                promotion_high_water
            ) VALUES (?, ?, ?, ?, ?, ?, 'building', ?, 0, NULL, NULL)
            """.strip(),
            (
                inputs.job_id,
                inputs.job_id,
                inputs.memory_scope_id,
                source.generation_pin,
                target.generation_pin,
                inputs.desired_settings_revision,
                high_water,
            ),
        )
        action = _action_from_row(database.fetch_one(_ACTION_SELECT, (inputs.job_id,)))
        if action is None:
            raise _failure()
    action = _require_action_identity(action, inputs)
    if action.source_generation_pin != source.generation_pin:
        raise _failure()
    target = _generation_from_row(
        database.fetch_one(
            _GENERATION_BY_PIN_SELECT,
            (inputs.memory_scope_id, action.target_generation_pin),
        )
    )
    if target is None:
        raise _failure()
    _require_target_generation(target, inputs)
    if action.state not in {"building", "ready"}:
        raise _failure()
    target_state = _generation_state(
        database,
        memory_scope_id=inputs.memory_scope_id,
        generation_pin=target.generation_pin,
    )
    if target_state != "building":
        raise _failure()
    return _BuildState(source=source, target=target, action=action)


def _load_missing_page(
    *,
    database: Any,
    context: Any,
    inputs: _Inputs,
    expected: _BuildState,
) -> tuple[_RevisionCandidate, ...]:
    current = _load_build_state(
        database=database,
        context=context,
        inputs=inputs,
        expected=expected,
        accepted_action_states={"building"},
    )
    cursor_id = current.action.last_memory_id or ""
    rows = database.fetch_all(
        """
        SELECT revision.mutation_sequence,
               revision.memory_id,
               revision.revision,
               revision.proposition_text
        FROM memories AS memory
        JOIN memory_revisions AS revision
          ON revision.memory_scope_id = memory.memory_scope_id
         AND revision.memory_id = memory.memory_id
         AND revision.revision = memory.current_revision
        LEFT JOIN memory_vectors AS vector
          ON vector.memory_scope_id = revision.memory_scope_id
         AND vector.generation_pin = ?
         AND vector.memory_id = revision.memory_id
         AND vector.memory_revision = revision.revision
        LEFT JOIN memory_item_tombstones AS tombstone
          ON tombstone.memory_scope_id = revision.memory_scope_id
         AND tombstone.memory_id = revision.memory_id
        WHERE revision.memory_scope_id = ?
          AND tombstone.memory_id IS NULL
          AND vector.memory_id IS NULL
          AND (
              revision.mutation_sequence > ?
              OR (
                  revision.mutation_sequence = ?
                  AND revision.memory_id > ?
              )
          )
        ORDER BY revision.mutation_sequence, revision.memory_id
        LIMIT ?
        """.strip(),
        (
            current.target.generation_pin,
            inputs.memory_scope_id,
            current.action.checkpoint_mutation_sequence,
            current.action.checkpoint_mutation_sequence,
            cursor_id,
            MAX_DATABASE_PAGE_ROWS,
        ),
    )
    if type(rows) is not tuple or len(rows) > MAX_DATABASE_PAGE_ROWS:
        raise _failure()
    return tuple(_revision_candidate_from_row(row) for row in rows)


def _commit_page(
    *,
    database: Any,
    context: Any,
    inputs: _Inputs,
    expected: _BuildState,
    page: tuple[_RevisionCandidate, ...],
    vectors: tuple[bytes, ...],
) -> _BuildState:
    if not page or len(page) != len(vectors):
        raise _failure()
    current = _load_build_state(
        database=database,
        context=context,
        inputs=inputs,
        expected=expected,
        accepted_action_states={"building"},
    )
    previous = (
        current.action.checkpoint_mutation_sequence,
        current.action.last_memory_id or "",
    )
    for candidate, vector_data in zip(page, vectors, strict=True):
        cursor = (candidate.mutation_sequence, candidate.memory_id)
        if cursor <= previous:
            raise _failure()
        previous = cursor
        row = database.fetch_one(
            """
            SELECT memory.current_revision,
                   revision.mutation_sequence,
                   revision.proposition_text
            FROM memories AS memory
            JOIN memory_revisions AS revision
              ON revision.memory_scope_id = memory.memory_scope_id
             AND revision.memory_id = memory.memory_id
             AND revision.revision = memory.current_revision
            LEFT JOIN memory_item_tombstones AS tombstone
              ON tombstone.memory_scope_id = revision.memory_scope_id
             AND tombstone.memory_id = revision.memory_id
            WHERE memory.memory_scope_id = ? AND memory.memory_id = ?
              AND tombstone.memory_id IS NULL
            """.strip(),
            (inputs.memory_scope_id, candidate.memory_id),
        )
        if row is None:
            continue
        if type(row) is not tuple or len(row) != 3:
            raise _failure()
        if row != (
            candidate.revision,
            candidate.mutation_sequence,
            candidate.proposition_text,
        ):
            continue
        changed = database.execute(
            """
            INSERT OR IGNORE INTO memory_vectors (
                memory_scope_id, generation_pin, memory_id,
                memory_revision, vector_space_digest, dimensions,
                vector_data
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """.strip(),
            (
                inputs.memory_scope_id,
                current.target.generation_pin,
                candidate.memory_id,
                candidate.revision,
                current.target.vector_space_digest,
                current.target.dimensions,
                vector_data,
            ),
        )
        if changed not in {0, 1}:
            raise _failure()
        if changed == 0:
            _require_exact_existing_vector(
                database,
                memory_scope_id=inputs.memory_scope_id,
                target=current.target,
                candidate=candidate,
                vector_data=vector_data,
            )

    last = page[-1]
    changed = database.execute(
        """
        UPDATE memory_revectorizations
        SET checkpoint_mutation_sequence = ?, last_memory_id = ?
        WHERE action_id = ? AND state = 'building'
          AND checkpoint_mutation_sequence = ?
          AND (
              (last_memory_id IS NULL AND ? IS NULL)
              OR last_memory_id = ?
          )
        """.strip(),
        (
            last.mutation_sequence,
            last.memory_id,
            inputs.job_id,
            current.action.checkpoint_mutation_sequence,
            current.action.last_memory_id,
            current.action.last_memory_id,
        ),
    )
    if changed != 1:
        raise _failure()
    return _load_mutated_build_state(
        database=database,
        inputs=inputs,
        expected=current,
        accepted_action_states={"building"},
    )


def _mark_ready_if_complete(
    *,
    database: Any,
    context: Any,
    inputs: _Inputs,
    expected: _BuildState,
) -> _BuildState:
    current = _load_build_state(
        database=database,
        context=context,
        inputs=inputs,
        expected=expected,
        accepted_action_states={"building"},
    )
    if _missing_current_revision_exists(
        database,
        memory_scope_id=inputs.memory_scope_id,
        target_generation_pin=current.target.generation_pin,
    ):
        return current
    cursor_sequence, cursor_memory_id = _current_revision_cursor(
        database,
        memory_scope_id=inputs.memory_scope_id,
    )
    changed = database.execute(
        """
        UPDATE memory_revectorizations
        SET state = 'ready', checkpoint_mutation_sequence = ?, last_memory_id = ?
        WHERE action_id = ? AND state = 'building'
          AND checkpoint_mutation_sequence = ?
          AND (
              (last_memory_id IS NULL AND ? IS NULL)
              OR last_memory_id = ?
          )
        """.strip(),
        (
            cursor_sequence,
            cursor_memory_id,
            inputs.job_id,
            current.action.checkpoint_mutation_sequence,
            current.action.last_memory_id,
            current.action.last_memory_id,
        ),
    )
    if changed != 1:
        raise _failure()
    return _load_mutated_build_state(
        database=database,
        inputs=inputs,
        expected=current,
        accepted_action_states={"ready"},
    )


def _commit_promotion(
    *,
    database: Any,
    context: Any,
    inputs: _Inputs,
) -> None:
    current = _load_build_state(
        database=database,
        context=context,
        inputs=inputs,
        expected=None,
        accepted_action_states={"ready"},
    )
    if _missing_current_revision_exists(
        database,
        memory_scope_id=inputs.memory_scope_id,
        target_generation_pin=current.target.generation_pin,
    ):
        raise _failure()
    high_water, last_memory_id = _current_revision_cursor(
        database,
        memory_scope_id=inputs.memory_scope_id,
    )
    if (
        high_water != current.action.checkpoint_mutation_sequence
        or last_memory_id != current.action.last_memory_id
        or high_water < current.action.source_high_water
    ):
        raise _failure()
    if (
        database.execute(
            """
            UPDATE memory_generations
            SET state = 'superseded'
            WHERE memory_scope_id = ? AND generation_pin = ? AND state = 'active'
            """.strip(),
            (inputs.memory_scope_id, current.source.generation_pin),
        )
        != 1
    ):
        raise _failure()
    if (
        database.execute(
            """
            UPDATE memory_generations
            SET state = 'active'
            WHERE memory_scope_id = ? AND generation_pin = ? AND state = 'building'
            """.strip(),
            (inputs.memory_scope_id, current.target.generation_pin),
        )
        != 1
    ):
        raise _failure()
    if (
        database.execute(
            """
            UPDATE memory_revectorizations
            SET state = 'promoted', promotion_high_water = ?
            WHERE action_id = ? AND state = 'ready'
              AND checkpoint_mutation_sequence = ?
              AND (
                  (last_memory_id IS NULL AND ? IS NULL)
                  OR last_memory_id = ?
              )
            """.strip(),
            (
                high_water,
                inputs.job_id,
                high_water,
                last_memory_id,
                last_memory_id,
            ),
        )
        != 1
    ):
        raise _failure()


def _verify_promoted(
    *,
    database: Any,
    context: Any,
    inputs: _Inputs,
) -> None:
    target = _load_confirmed_active_generation(
        database=database,
        context=context,
        inputs=inputs,
        role=_ROLE_TARGET_ACTIVE,
    )
    _require_target_generation(target, inputs)
    action = _action_from_row(database.fetch_one(_ACTION_SELECT, (inputs.job_id,)))
    if action is None:
        raise _failure()
    action = _require_action_identity(action, inputs)
    if (
        action.state != "promoted"
        or action.target_generation_pin != target.generation_pin
        or action.promotion_high_water is None
        or action.promotion_high_water != action.checkpoint_mutation_sequence
        or action.promotion_high_water < action.source_high_water
    ):
        raise _failure()
    source = _generation_from_row(
        database.fetch_one(
            _GENERATION_BY_PIN_SELECT,
            (inputs.memory_scope_id, action.source_generation_pin),
        )
    )
    if source is None:
        raise _failure()
    _require_source_space(source, inputs.source_space)
    if _generation_state(
        database,
        memory_scope_id=inputs.memory_scope_id,
        generation_pin=source.generation_pin,
    ) != "superseded" or _missing_current_revision_exists(
        database,
        memory_scope_id=inputs.memory_scope_id,
        target_generation_pin=target.generation_pin,
    ):
        raise _failure()


def _commit_abandonment(
    *,
    database: Any,
    context: Any,
    inputs: _Inputs,
) -> None:
    source = _load_confirmed_active_generation(
        database=database,
        context=context,
        inputs=inputs,
        role=_ROLE_SOURCE_ACTIVE,
    )
    _require_source_space(source, inputs.source_space)
    action = _action_from_row(database.fetch_one(_ACTION_SELECT, (inputs.job_id,)))
    if action is None:
        return
    action = _require_action_identity(action, inputs)
    if action.source_generation_pin != source.generation_pin or action.state not in {
        "requested",
        "building",
        "ready",
        "failed",
        "abandoned",
    }:
        raise _failure()
    if action.state == "abandoned":
        if (
            _generation_state(
                database,
                memory_scope_id=inputs.memory_scope_id,
                generation_pin=action.target_generation_pin,
            )
            != "abandoned"
        ):
            raise _failure()
        return
    target_state = _generation_state(
        database,
        memory_scope_id=inputs.memory_scope_id,
        generation_pin=action.target_generation_pin,
    )
    if target_state == "building":
        if (
            database.execute(
                """
                UPDATE memory_generations
                SET state = 'abandoned'
                WHERE memory_scope_id = ? AND generation_pin = ?
                  AND state = 'building'
                """.strip(),
                (inputs.memory_scope_id, action.target_generation_pin),
            )
            != 1
        ):
            raise _failure()
    elif target_state != "abandoned":
        raise _failure()
    if (
        database.execute(
            """
            UPDATE memory_revectorizations
            SET state = 'abandoned'
            WHERE action_id = ?
              AND state IN ('requested', 'building', 'ready', 'failed')
            """.strip(),
            (inputs.job_id,),
        )
        != 1
    ):
        raise _failure()


def _load_build_state(
    *,
    database: Any,
    context: Any,
    inputs: _Inputs,
    expected: _BuildState | None,
    accepted_action_states: set[str],
) -> _BuildState:
    source = _load_confirmed_active_generation(
        database=database,
        context=context,
        inputs=inputs,
        role=_ROLE_SOURCE_ACTIVE,
    )
    _require_source_space(source, inputs.source_space)
    action = _action_from_row(database.fetch_one(_ACTION_SELECT, (inputs.job_id,)))
    if action is None:
        raise _failure()
    action = _require_action_identity(action, inputs)
    if action.state not in accepted_action_states:
        raise _failure()
    target = _generation_from_row(
        database.fetch_one(
            _GENERATION_BY_PIN_SELECT,
            (inputs.memory_scope_id, action.target_generation_pin),
        )
    )
    if target is None or action.source_generation_pin != source.generation_pin:
        raise _failure()
    _require_target_generation(target, inputs)
    if (
        _generation_state(
            database,
            memory_scope_id=inputs.memory_scope_id,
            generation_pin=target.generation_pin,
        )
        != "building"
    ):
        raise _failure()
    current = _BuildState(source=source, target=target, action=action)
    if expected is not None:
        _require_generation_matches(expected.source, current.source)
        _require_generation_matches(expected.target, current.target)
        if expected.action != current.action:
            raise _failure()
    return current


def _load_mutated_build_state(
    *,
    database: Any,
    inputs: _Inputs,
    expected: _BuildState,
    accepted_action_states: set[str],
) -> _BuildState:
    """Reload action state after one already-confirmed private transaction.

    Core admits exactly one active-generation confirmation per transaction.
    The generation was confirmed by the initial ``_load_build_state`` call, so
    a same-transaction mutation may re-read only the action it changed.
    """

    action = _action_from_row(database.fetch_one(_ACTION_SELECT, (inputs.job_id,)))
    if action is None:
        raise _failure()
    action = _require_action_identity(action, inputs)
    if (
        action.state not in accepted_action_states
        or action.source_generation_pin != expected.source.generation_pin
        or action.target_generation_pin != expected.target.generation_pin
    ):
        raise _failure()
    return _BuildState(
        source=expected.source,
        target=expected.target,
        action=action,
    )


def _load_confirmed_active_generation(
    *,
    database: Any,
    context: Any,
    inputs: _Inputs,
    role: str,
) -> _Generation:
    if inputs.active_role != role:
        raise _failure()
    generation = _generation_from_row(
        database.fetch_one(_ACTIVE_GENERATION_SELECT, (inputs.memory_scope_id,))
    )
    if generation is None:
        raise _failure()
    context.active_generation.confirm_current(
        generation_pin=generation.generation_pin,
        embedding_provider_id=generation.embedding_provider_id,
        embedding_model_id=generation.embedding_model_id,
        vector_space_schema_id=generation.vector_space_schema_id,
        vector_space_digest=generation.vector_space_digest,
    )
    return generation


def _insert_target_generation(
    database: Any,
    *,
    memory_scope_id: str,
    job_id: str,
    target: _Generation,
) -> None:
    if (
        database.execute(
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
            ) VALUES (
                ?, ?, 'building', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                NULL, ?
            )
            """.strip(),
            (
                target.generation_pin,
                memory_scope_id,
                target.embedding_provider_id,
                target.embedding_provider_plugin_id,
                target.embedding_provider_artifact_digest,
                target.embedding_model_id,
                target.embedding_revision_kind,
                target.embedding_revision_id,
                target.vector_space_schema_id,
                target.vector_space_digest,
                target.dimensions,
                target.query_preprocessing_id,
                target.document_preprocessing_id,
                target.encoding,
                target.normalization,
                target.distance_metric,
                target.desired_settings_revision,
                job_id,
            ),
        )
        != 1
    ):
        raise _failure()


def _require_exact_existing_vector(
    database: Any,
    *,
    memory_scope_id: str,
    target: _Generation,
    candidate: _RevisionCandidate,
    vector_data: bytes,
) -> None:
    row = database.fetch_one(
        """
        SELECT vector_space_digest, dimensions, vector_data
        FROM memory_vectors
        WHERE memory_scope_id = ? AND generation_pin = ?
          AND memory_id = ? AND memory_revision = ?
        """.strip(),
        (
            memory_scope_id,
            target.generation_pin,
            candidate.memory_id,
            candidate.revision,
        ),
    )
    if row != (target.vector_space_digest, target.dimensions, vector_data):
        raise _failure()


def _missing_current_revision_exists(
    database: Any,
    *,
    memory_scope_id: str,
    target_generation_pin: str,
) -> bool:
    row = database.fetch_one(
        """
        SELECT 1
        FROM memories AS memory
        JOIN memory_revisions AS revision
          ON revision.memory_scope_id = memory.memory_scope_id
         AND revision.memory_id = memory.memory_id
         AND revision.revision = memory.current_revision
        LEFT JOIN memory_vectors AS vector
          ON vector.memory_scope_id = revision.memory_scope_id
         AND vector.generation_pin = ?
         AND vector.memory_id = revision.memory_id
         AND vector.memory_revision = revision.revision
        LEFT JOIN memory_item_tombstones AS tombstone
          ON tombstone.memory_scope_id = revision.memory_scope_id
         AND tombstone.memory_id = revision.memory_id
        WHERE revision.memory_scope_id = ?
          AND tombstone.memory_id IS NULL
          AND vector.memory_id IS NULL
        LIMIT 1
        """.strip(),
        (target_generation_pin, memory_scope_id),
    )
    if row is None:
        return False
    if row != (1,):
        raise _failure()
    return True


def _current_revision_cursor(
    database: Any,
    *,
    memory_scope_id: str,
) -> tuple[int, str | None]:
    row = database.fetch_one(
        """
        SELECT revision.mutation_sequence, revision.memory_id
        FROM memories AS memory
        JOIN memory_revisions AS revision
          ON revision.memory_scope_id = memory.memory_scope_id
         AND revision.memory_id = memory.memory_id
         AND revision.revision = memory.current_revision
        LEFT JOIN memory_item_tombstones AS tombstone
          ON tombstone.memory_scope_id = revision.memory_scope_id
         AND tombstone.memory_id = revision.memory_id
        WHERE revision.memory_scope_id = ?
          AND tombstone.memory_id IS NULL
        ORDER BY revision.mutation_sequence DESC, revision.memory_id DESC
        LIMIT 1
        """.strip(),
        (memory_scope_id,),
    )
    if row is None:
        return 0, None
    if type(row) is not tuple or len(row) != 2:
        raise _failure()
    sequence, memory_id = row
    if type(sequence) is not int or sequence <= 0:
        raise _failure()
    return sequence, _require_identifier(memory_id)


def _generation_state(
    database: Any,
    *,
    memory_scope_id: str,
    generation_pin: str,
) -> str:
    row = database.fetch_one(
        """
        SELECT state FROM memory_generations
        WHERE memory_scope_id = ? AND generation_pin = ?
        """.strip(),
        (memory_scope_id, generation_pin),
    )
    if type(row) is not tuple or len(row) != 1:
        raise _failure()
    return _require_one_of(row[0], {"building", "active", "superseded", "abandoned"})


def _action_from_row(row: Any) -> _Action | None:
    if row is None:
        return None
    if type(row) is not tuple or len(row) != 11:
        raise _failure()
    (
        action_id,
        core_job_id,
        memory_scope_id,
        source_pin,
        target_pin,
        desired_revision,
        state,
        source_high_water,
        checkpoint_sequence,
        last_memory_id,
        promotion_high_water,
    ) = row
    action_id = _require_identifier(action_id)
    if action_id != _require_identifier(core_job_id):
        raise _failure()
    if type(source_high_water) is not int or source_high_water < 0:
        raise _failure()
    if type(checkpoint_sequence) is not int or checkpoint_sequence < 0:
        raise _failure()
    if last_memory_id is not None:
        last_memory_id = _require_identifier(last_memory_id)
    if (checkpoint_sequence == 0) != (last_memory_id is None):
        raise _failure()
    if promotion_high_water is not None and (
        type(promotion_high_water) is not int or promotion_high_water < 0
    ):
        raise _failure()
    return _Action(
        job_id=action_id,
        memory_scope_id=_require_identifier(memory_scope_id),
        source_generation_pin=_require_identifier(source_pin, maximum=1_024),
        target_generation_pin=_require_identifier(target_pin, maximum=1_024),
        desired_settings_revision=_require_identifier(desired_revision),
        state=_require_one_of(
            state,
            {"requested", "building", "ready", "promoted", "failed", "abandoned"},
        ),
        source_high_water=source_high_water,
        checkpoint_mutation_sequence=checkpoint_sequence,
        last_memory_id=last_memory_id,
        promotion_high_water=promotion_high_water,
    )


def _revision_candidate_from_row(row: Any) -> _RevisionCandidate:
    if type(row) is not tuple or len(row) != 4:
        raise _failure()
    sequence, memory_id, revision, proposition = row
    if type(sequence) is not int or sequence <= 0:
        raise _failure()
    if type(revision) is not int or revision <= 0:
        raise _failure()
    return _RevisionCandidate(
        mutation_sequence=sequence,
        memory_id=_require_identifier(memory_id),
        revision=revision,
        proposition_text=_require_proposition(proposition),
    )


def _inputs(request: Any, context: Any) -> _Inputs:
    request_payload = request.payload
    if (
        not isinstance(request_payload, Mapping)
        or set(request_payload) != {"schema_version"}
        or type(request_payload["schema_version"]) is not int
        or request_payload["schema_version"] != 1
    ):
        raise _failure()
    source = context.source_vector_space
    target = context.target_vector_space
    source_space = _SourceVectorSpace(
        provider_id=_require_identifier(source.provider_id),
        model_id=_require_identifier(source.model_id),
        schema_id=_require_exact_text(
            source.schema_id,
            MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
        ),
        digest=_require_sha256(source.digest),
    )
    target_space = _vector_space_from_facade(target)
    if (
        _require_identifier(target.provider_id) != target_space.provider_id
        or _require_identifier(target.model_id) != target_space.model_id
        or _require_exact_text(
            target.schema_id,
            MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
        )
        != target_space.schema_id
        or _require_sha256(target.digest) != target_space.digest
    ):
        raise _failure()
    return _Inputs(
        job_id=_require_identifier(context.job_id),
        phase=_require_one_of(
            context.phase,
            {
                _PHASE_BUILD,
                _PHASE_CANCEL_RECONCILIATION,
                _PHASE_CUTOVER_RECONCILIATION,
                _PHASE_PROMOTION_RECONCILIATION,
            },
        ),
        memory_scope_id=_require_identifier(context.memory_scope_id),
        operation_binding_digest=_require_sha256(context.operation_binding_digest),
        desired_settings_revision=_require_identifier(
            context.desired_embedding_settings_revision
        ),
        source_space=source_space,
        target_space=target_space,
        active_role=_require_one_of(
            context.active_generation.role,
            {_ROLE_SOURCE_ACTIVE, _ROLE_TARGET_ACTIVE},
        ),
    )


def _vector_space_from_facade(value: Any) -> _VectorSpace:
    payload = value.payload
    if not isinstance(payload, Mapping):
        raise _failure()
    expected_fields = {
        "schema_id",
        "provider_id",
        "provider_plugin_id",
        "provider_artifact_digest",
        "model_id",
        "revision_kind",
        "revision_id",
        "dimensions",
        "query_preprocessing_id",
        "document_preprocessing_id",
        "encoding",
        "normalization",
        "distance_metric",
    }
    if set(payload) != expected_fields:
        raise _failure()
    return _VectorSpace(
        provider_id=_require_identifier(payload["provider_id"]),
        provider_plugin_id=_require_identifier(payload["provider_plugin_id"]),
        provider_artifact_digest=_require_sha256(payload["provider_artifact_digest"]),
        model_id=_require_identifier(payload["model_id"]),
        revision_kind=_require_one_of(
            payload["revision_kind"],
            {"immutable", "provider_managed"},
        ),
        revision_id=_require_identifier(payload["revision_id"]),
        schema_id=_require_exact_text(
            payload["schema_id"],
            MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
        ),
        digest=_require_sha256(value.digest),
        dimensions=_require_dimensions(payload["dimensions"]),
        query_preprocessing_id=_require_identifier(payload["query_preprocessing_id"]),
        document_preprocessing_id=_require_identifier(
            payload["document_preprocessing_id"]
        ),
        encoding=_require_exact_text(
            payload["encoding"],
            MODEL_EMBED_VECTOR_ENCODING,
        ),
        normalization=_require_one_of(payload["normalization"], {"none", "unit_l2"}),
        distance_metric=_require_exact_text(
            payload["distance_metric"],
            MODEL_EMBED_DISTANCE_METRIC,
        ),
    )


def _target_vectors_from_response(
    response: Any,
    *,
    target: _VectorSpace,
    expected_count: int,
) -> tuple[bytes, ...]:
    response_space = _vector_space_from_facade(response.vector_space)
    _require_same_vector_space(
        _generation_from_target(
            generation_pin="revectorization.target.response",
            desired_settings_revision="revectorization.target.response",
            target=target,
        ),
        response_space,
    )
    vectors = response.float_vectors
    if type(vectors) is not tuple or len(vectors) != expected_count:
        raise _failure()
    encoded: list[bytes] = []
    for vector in vectors:
        if type(vector) is not tuple or len(vector) != target.dimensions:
            raise _failure()
        if any(type(item) is not float or not math.isfinite(item) for item in vector):
            raise _failure()
        try:
            vector_data = struct.pack(f"<{target.dimensions}f", *vector)
        except OverflowError, struct.error:
            raise _failure() from None
        decoded = tuple(item[0] for item in struct.iter_unpack("<f", vector_data))
        norm = math.sqrt(math.fsum(item * item for item in decoded))
        if not math.isfinite(norm) or norm <= 0:
            raise _failure()
        if target.normalization == "unit_l2" and not math.isclose(
            norm,
            1.0,
            rel_tol=1e-4,
            abs_tol=1e-5,
        ):
            raise _failure()
        encoded.append(vector_data)
    return tuple(encoded)


def _generation_from_target(
    *,
    generation_pin: str,
    desired_settings_revision: str,
    target: _VectorSpace,
) -> _Generation:
    return _Generation(
        generation_pin=_require_identifier(generation_pin, maximum=1_024),
        embedding_provider_id=target.provider_id,
        embedding_provider_plugin_id=target.provider_plugin_id,
        embedding_provider_artifact_digest=target.provider_artifact_digest,
        embedding_model_id=target.model_id,
        embedding_revision_kind=target.revision_kind,
        embedding_revision_id=target.revision_id,
        vector_space_schema_id=target.schema_id,
        vector_space_digest=target.digest,
        dimensions=target.dimensions,
        query_preprocessing_id=target.query_preprocessing_id,
        document_preprocessing_id=target.document_preprocessing_id,
        encoding=target.encoding,
        normalization=target.normalization,
        distance_metric=target.distance_metric,
        desired_settings_revision=_require_identifier(desired_settings_revision),
    )


def _require_source_space(
    generation: _Generation,
    source: _SourceVectorSpace,
) -> None:
    if (
        generation.embedding_provider_id != source.provider_id
        or generation.embedding_model_id != source.model_id
        or generation.vector_space_schema_id != source.schema_id
        or generation.vector_space_digest != source.digest
    ):
        raise _failure()


def _require_target_generation(generation: _Generation, inputs: _Inputs) -> None:
    expected = _generation_from_target(
        generation_pin=generation.generation_pin,
        desired_settings_revision=inputs.desired_settings_revision,
        target=inputs.target_space,
    )
    _require_generation_matches(expected, generation)


def _require_action_identity(action: _Action, inputs: _Inputs) -> _Action:
    if (
        action.job_id != inputs.job_id
        or action.memory_scope_id != inputs.memory_scope_id
        or action.desired_settings_revision != inputs.desired_settings_revision
    ):
        raise _failure()
    return action


def _target_generation_pin(job_id: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"local-vector-memory:revectorize:{job_id}"))


def _require_active_checkpoint(context: Any, inputs: _Inputs) -> None:
    checkpoint = context.checkpoint()
    if checkpoint == "active":
        return
    if checkpoint == "cancel_requested":
        raise _RevectorizationResumeRequired(
            "local vector Memory revectorization requires cancellation reconciliation"
        )
    if checkpoint == "cutover_reserved":
        raise _RevectorizationResumeRequired(
            "local vector Memory revectorization requires reacquisition"
        )
    raise _failure()


def _require_exact_checkpoint(context: Any, expected: str) -> None:
    checkpoint = context.checkpoint()
    if type(checkpoint) is not str or checkpoint != expected:
        raise _RevectorizationResumeRequired(
            "local vector Memory revectorization lifecycle changed"
        )


def _require_role(inputs: _Inputs, expected: str) -> None:
    if inputs.active_role != expected:
        raise _failure()


def _activated_response() -> dict[str, object]:
    return {"schema_version": 1, "outcome": "activated"}
