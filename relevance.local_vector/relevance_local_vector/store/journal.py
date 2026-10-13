"""Bounded operation receipts, recovery state, and verified ready lineage."""

from __future__ import annotations

from typing import Any

from ..constants import MAX_GENERATION_CHAIN_DEPTH
from ..ranking import BaseGeneration
from ..validation import canonical_digest, canonical_json, failure, unavailable
from . import (
    Generation,
    _response_json,
    _validate_page_limit,
    load_generation,
    storage_base_generation,
    validate_ready_base_generation,
)

RECEIPT_PAGE_LIMIT = 128


MAX_RECEIPT_SCAN_ROWS = 16_384


def load_ready_generation_chain(
    provider_database: Any,
    *,
    projection_key: str,
    provider_id: str,
    corpus_id: str,
    source_authority_id: str,
    target_authority_id: str,
    source_plugin_id: str,
    privacy_scope_digest: str,
    tenant_scope_digest: str,
    authority_binding_digest: str,
    provider_runtime_artifact_digest: str,
    base_generation: BaseGeneration | None,
    maintenance_route_digest: str,
    projection_space_digest: str,
    snapshot_group_size: int = 1,
) -> tuple[Generation, ...]:
    """Resolve immutable ancestry, optionally grouping small query proofs.

    Grouped query reads inspect one receipt first so eight generation proofs
    remain bounded. Uncommon later receipts retain paging and exact reread.
    Maintenance's default keeps the original single-generation page profile.
    """
    if type(snapshot_group_size) is not int or snapshot_group_size not in (1, 8):
        failure()
    if base_generation is None:
        return ()
    receipt_limit = RECEIPT_PAGE_LIMIT if snapshot_group_size == 1 else 1
    newest_to_oldest: list[Generation] = []
    seen: set[int] = set()
    coordinate: BaseGeneration | None = base_generation

    def load_one(database, base_coordinate):
        return validate_ready_base_generation(
            database,
            projection_key=projection_key,
            provider_id=provider_id,
            corpus_id=corpus_id,
            source_authority_id=source_authority_id,
            target_authority_id=target_authority_id,
            source_plugin_id=source_plugin_id,
            privacy_scope_digest=privacy_scope_digest,
            tenant_scope_digest=tenant_scope_digest,
            authority_binding_digest=authority_binding_digest,
            provider_runtime_artifact_digest=provider_runtime_artifact_digest,
            base_generation=base_coordinate,
        )

    while coordinate is not None:

        def load_snapshot(database, first=coordinate):
            pending = []
            local_seen = set(seen)
            selected = first
            while selected is not None and len(pending) < snapshot_group_size:
                if (
                    selected.generation in local_seen
                    or len(newest_to_oldest) + len(pending) >= MAX_GENERATION_CHAIN_DEPTH
                    or selected.maintenance_route_digest != maintenance_route_digest
                    or selected.projection_space_digest != projection_space_digest
                ):
                    failure()
                local_seen.add(selected.generation)
                generation = load_one(database, selected)
                rows = load_finalize_receipt_page(
                    database,
                    projection_key=projection_key,
                    index_generation=generation.index_generation,
                    limit=receipt_limit,
                )
                confirmed = _receipt_page_matches(rows, selected.provider_receipt_digest)
                cursor = rows[-1][0] if len(rows) == receipt_limit else None
                pending.append((selected, generation, confirmed, cursor))
                if not confirmed:
                    break
                parent = storage_base_generation(generation)
                if parent is not None and parent.generation >= selected.generation:
                    failure()
                selected = parent
            return tuple(pending)

        pending = provider_database.with_transaction(load_snapshot)
        for selected, generation, confirmed, cursor in pending:
            if not confirmed:
                if cursor is None or not _provider_receipt_digest_exists(
                    provider_database,
                    projection_key=projection_key,
                    index_generation=generation.index_generation,
                    receipt_digest=selected.provider_receipt_digest,
                    after_operation_id=cursor,
                    scanned=receipt_limit,
                ):
                    failure()
                # Later receipt pages use fresh snapshots. Recheck the exact
                # generation before releasing any generation from this chunk.
                revalidated = provider_database.with_transaction(
                    lambda database, selected=selected: load_one(database, selected)
                )
                if revalidated != generation:
                    failure()
            newest_to_oldest.append(generation)
            seen.add(selected.generation)
            parent = storage_base_generation(generation)
            if parent is not None and parent.generation >= selected.generation:
                failure()
            coordinate = parent
    newest_to_oldest.reverse()
    return tuple(newest_to_oldest)


def load_finalize_receipt_page(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
    after_operation_id: str | None = None,
    limit: int = RECEIPT_PAGE_LIMIT,
) -> tuple[tuple[str, str], ...]:
    _validate_page_limit(limit, maximum=RECEIPT_PAGE_LIMIT)
    if after_operation_id is not None and type(after_operation_id) is not str:
        failure()
    cursor_sql = "" if after_operation_id is None else " AND operation_id > ?"
    parameters: tuple[object, ...] = (projection_key, index_generation)
    if after_operation_id is not None:
        parameters += (after_operation_id,)
    parameters += (limit,)
    rows = database.fetch_all(
        """
        SELECT operation_id, response_payload
        FROM relevance_local_vector_operations
        WHERE projection_key = ? AND index_generation = ?
          AND operation_kind = 'finalize' AND state = 'completed'
        """.strip()
        + cursor_sql
        + " ORDER BY operation_id LIMIT ?",
        parameters,
    )
    if len(rows) > limit:
        failure()
    result: list[tuple[str, str]] = []
    for row in rows:
        if (
            type(row) is not tuple
            or len(row) != 2
            or type(row[0]) is not str
            or type(row[1]) is not str
        ):
            failure()
        result.append((row[0], row[1]))
    return tuple(result)


def _provider_receipt_digest_exists(
    provider_database: Any,
    *,
    projection_key: str,
    index_generation: int,
    receipt_digest: str,
    after_operation_id: str,
    scanned: int,
) -> bool:
    while scanned < MAX_RECEIPT_SCAN_ROWS:
        page_cursor = after_operation_id
        limit = min(RECEIPT_PAGE_LIMIT, MAX_RECEIPT_SCAN_ROWS - scanned)
        rows = provider_database.with_transaction(
            lambda database, cursor=page_cursor, limit=limit: load_finalize_receipt_page(
                database,
                projection_key=projection_key,
                index_generation=index_generation,
                after_operation_id=cursor,
                limit=limit,
            )
        )
        if _receipt_page_matches(rows, receipt_digest):
            return True
        scanned += len(rows)
        if len(rows) < limit:
            return False
        after_operation_id = rows[-1][0]
    return False


def _receipt_page_matches(rows: tuple[tuple[str, str], ...], receipt_digest: str) -> bool:
    return any(canonical_digest(_response_json(payload)) == receipt_digest for _, payload in rows)


def reserve_operation(
    database: Any,
    *,
    operation_id: str,
    operation_digest: str,
    request_digest: str,
    operation_kind: str,
    batch_digest: str | None,
    projection_key: str,
    index_generation: int,
) -> dict[str, Any] | None:
    detached = database.fetch_one(
        "SELECT 1 FROM relevance_local_vector_detached_recovery_outcomes WHERE operation_id = ?",
        (operation_id,),
    )
    if detached is not None:
        if detached != (1,):
            failure()
        failure()
    row = database.fetch_one(
        """
        SELECT operation_digest, request_digest, operation_kind, batch_digest,
               projection_key, index_generation, embedding_was_dispatched,
               state, response_payload
        FROM relevance_local_vector_operations
        WHERE operation_id = ?
        """.strip(),
        (operation_id,),
    )
    if row is None:
        if _generation_has_unresolved_effect(
            database,
            projection_key=projection_key,
            index_generation=index_generation,
        ):
            failure()
        database.execute(
            """
            INSERT INTO relevance_local_vector_operations (
                operation_id, operation_digest, request_digest, operation_kind,
               batch_digest, projection_key, index_generation,
               embedding_was_dispatched, state, response_payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 'reserved', NULL)
            """.strip(),
            (
                operation_id,
                operation_digest,
                request_digest,
                operation_kind,
                batch_digest,
                projection_key,
                index_generation,
            ),
        )
        return None
    if type(row) is not tuple or len(row) != 9:
        failure()
    if row[:6] != (
        operation_digest,
        request_digest,
        operation_kind,
        batch_digest,
        projection_key,
        index_generation,
    ):
        failure()
    embedding_was_dispatched, state, response_payload = row[6:]
    if embedding_was_dispatched not in {0, 1}:
        failure()
    if state == "reserved" and embedding_was_dispatched == 0 and response_payload is None:
        if _generation_has_unresolved_effect(
            database,
            projection_key=projection_key,
            index_generation=index_generation,
        ):
            failure()
        return None
    if state != "completed" or type(response_payload) is not str:
        failure()
    return _response_json(response_payload)


def recover_detached_operation_result(
    database: Any,
    *,
    operation_id: str,
    operation_digest: str,
    recovery_request_digest: str,
    operation_kind: str,
    batch_digest: str | None,
    projection_key: str,
    index_generation: int,
    not_committed_outcome: dict[str, Any],
) -> dict[str, Any]:
    """Persist/replay proof that no provider reservation or model call occurred."""

    if (
        load_generation(
            database,
            projection_key=projection_key,
            index_generation=index_generation,
        )
        is not None
    ):
        failure()
    row = database.fetch_one(
        """
        SELECT operation_digest, recovery_request_digest, operation_kind,
               batch_digest, projection_key, index_generation, response_payload
        FROM relevance_local_vector_detached_recovery_outcomes
        WHERE operation_id = ?
        """.strip(),
        (operation_id,),
    )
    expected = (
        operation_digest,
        recovery_request_digest,
        operation_kind,
        batch_digest,
        projection_key,
        index_generation,
    )
    if row is None:
        database.execute(
            """
            INSERT INTO relevance_local_vector_detached_recovery_outcomes (
                operation_id, operation_digest, recovery_request_digest,
                operation_kind, batch_digest, projection_key, index_generation,
                response_payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """.strip(),
            (
                operation_id,
                *expected,
                canonical_json(not_committed_outcome),
            ),
        )
        return not_committed_outcome
    if type(row) is not tuple or len(row) != 7 or row[:6] != expected:
        failure()
    response = _response_json(row[6])
    if response != not_committed_outcome:
        failure()
    return response


def mark_embedding_dispatched(
    database: Any,
    *,
    operation_id: str,
    operation_digest: str,
    request_digest: str,
    batch_digest: str,
    projection_key: str,
    index_generation: int,
) -> None:
    generation = load_generation(
        database,
        projection_key=projection_key,
        index_generation=index_generation,
    )
    if generation is None or generation.state != "building":
        failure()
    changed = database.execute(
        """
        UPDATE relevance_local_vector_operations
        SET embedding_was_dispatched = 1, state = 'embedding_dispatched'
        WHERE operation_id = ? AND operation_digest = ? AND request_digest = ?
          AND operation_kind = 'apply' AND batch_digest = ? AND projection_key = ?
          AND index_generation = ? AND embedding_was_dispatched = 0
          AND state = 'reserved' AND response_payload IS NULL
        """.strip(),
        (
            operation_id,
            operation_digest,
            request_digest,
            batch_digest,
            projection_key,
            index_generation,
        ),
    )
    if changed != 1:
        failure()


def recover_operation_result(
    database: Any,
    *,
    operation_id: str,
    operation_digest: str,
    operation_kind: str,
    batch_digest: str | None,
    projection_key: str,
    index_generation: int,
    not_committed_outcome: dict[str, Any],
    outcome_unknown: dict[str, Any],
) -> dict[str, Any]:
    row = database.fetch_one(
        """
        SELECT operation_digest, operation_kind, batch_digest, projection_key,
               index_generation, embedding_was_dispatched, state, response_payload
        FROM relevance_local_vector_operations
        WHERE operation_id = ?
        """.strip(),
        (operation_id,),
    )
    generation = load_generation(
        database,
        projection_key=projection_key,
        index_generation=index_generation,
    )
    if generation is None:
        unavailable()
    from ..recovery import can_abort_generation

    if row is None:
        if generation.state != "building":
            unavailable()
        safe_to_abort = can_abort_generation(database, generation, operation_id=operation_id)
        state = "aborted" if safe_to_abort else "effect_unresolved"
        response = not_committed_outcome if safe_to_abort else outcome_unknown
        database.execute(
            """
            INSERT INTO relevance_local_vector_operations (
                operation_id, operation_digest, request_digest, operation_kind,
                batch_digest, projection_key, index_generation,
                embedding_was_dispatched, state, response_payload
            ) VALUES (?, ?, NULL, ?, ?, ?, ?, 0, ?, ?)
            """.strip(),
            (
                operation_id,
                operation_digest,
                operation_kind,
                batch_digest,
                projection_key,
                index_generation,
                state,
                canonical_json(response),
            ),
        )
        if state == "aborted":
            _abandon_building_generation(
                database,
                projection_key=projection_key,
                index_generation=index_generation,
            )
        return response
    if type(row) is not tuple or len(row) != 8:
        failure()
    if row[:5] != (
        operation_digest,
        operation_kind,
        batch_digest,
        projection_key,
        index_generation,
    ):
        failure()
    embedding_was_dispatched, state, response_payload = row[5:]
    if embedding_was_dispatched not in {0, 1}:
        failure()
    if state in {"completed", "aborted", "effect_unresolved"}:
        if type(response_payload) is not str:
            failure()
        return _response_json(response_payload)
    if (
        state not in {"reserved", "embedding_dispatched"}
        or response_payload is not None
        or (state == "reserved" and embedding_was_dispatched != 0)
        or (state == "embedding_dispatched" and embedding_was_dispatched != 1)
        or generation is None
        or generation.state != "building"
    ):
        failure()
    unsafe_to_rebuild = embedding_was_dispatched == 1 or not can_abort_generation(
        database, generation, operation_id=operation_id
    )
    response = outcome_unknown if unsafe_to_rebuild else not_committed_outcome
    terminal_state = "effect_unresolved" if unsafe_to_rebuild else "aborted"
    operation_changed = database.execute(
        """
        UPDATE relevance_local_vector_operations
        SET state = ?, response_payload = ?
        WHERE operation_id = ? AND operation_digest = ?
          AND state = ? AND response_payload IS NULL
        """.strip(),
        (
            terminal_state,
            canonical_json(response),
            operation_id,
            operation_digest,
            state,
        ),
    )
    if operation_changed != 1:
        failure()
    if not unsafe_to_rebuild:
        _abandon_building_generation(
            database,
            projection_key=projection_key,
            index_generation=index_generation,
        )
    return response


def _generation_has_unresolved_effect(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
) -> bool:
    row = database.fetch_one(
        """
        SELECT 1
        FROM relevance_local_vector_operations
        WHERE projection_key = ? AND index_generation = ?
          AND state = 'effect_unresolved'
        LIMIT 1
        """.strip(),
        (projection_key, index_generation),
    )
    if row is None:
        return False
    if row != (1,):
        failure()
    return True


def _generation_has_unsettled_operation(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
) -> bool:
    row = database.fetch_one(
        """
        SELECT 1
        FROM relevance_local_vector_operations
        WHERE projection_key = ? AND index_generation = ?
          AND state IN ('reserved', 'embedding_dispatched', 'effect_unresolved')
        LIMIT 1
        """.strip(),
        (projection_key, index_generation),
    )
    if row is None:
        return False
    if row != (1,):
        failure()
    return True


def _abandon_building_generation(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
) -> None:
    changed = database.execute(
        """
        UPDATE relevance_local_vector_generations
        SET state = 'abandoned'
        WHERE projection_key = ? AND index_generation = ? AND state = 'building'
        """.strip(),
        (projection_key, index_generation),
    )
    if changed != 1:
        failure()


def _require_apply_operation_in_progress(
    database: Any,
    *,
    operation_id: str,
    operation_digest: str,
    request_digest: str,
    batch_digest: str,
    projection_key: str,
    index_generation: int,
) -> None:
    row = database.fetch_one(
        """
        SELECT state, embedding_was_dispatched, response_payload
        FROM relevance_local_vector_operations
        WHERE operation_id = ? AND operation_digest = ? AND request_digest = ?
          AND operation_kind = 'apply' AND batch_digest = ? AND projection_key = ?
          AND index_generation = ?
        """.strip(),
        (
            operation_id,
            operation_digest,
            request_digest,
            batch_digest,
            projection_key,
            index_generation,
        ),
    )
    if (
        type(row) is not tuple
        or len(row) != 3
        or row[0] not in {"reserved", "embedding_dispatched"}
        or row[1] not in {0, 1}
        or (row[0] == "reserved" and row[1] != 0)
        or (row[0] == "embedding_dispatched" and row[1] != 1)
        or row[2] is not None
    ):
        failure()


def completed_batch(
    database: Any,
    *,
    batch_digest: str,
    request_digest: str,
    projection_key: str,
    index_generation: int,
) -> dict[str, Any] | None:
    row = database.fetch_one(
        """
        SELECT request_digest, projection_key, index_generation, response_payload
        FROM relevance_local_vector_batches
        WHERE batch_digest = ?
        """.strip(),
        (batch_digest,),
    )
    if row is None:
        return None
    if (
        type(row) is not tuple
        or len(row) != 4
        or row[:3] != (request_digest, projection_key, index_generation)
    ):
        failure()
    return _response_json(row[3])


def complete_operation(
    database: Any,
    *,
    operation_id: str,
    operation_digest: str,
    request_digest: str,
    operation_kind: str,
    batch_digest: str | None,
    projection_key: str,
    index_generation: int,
    response: dict[str, Any],
) -> None:
    changed = database.execute(
        """
        UPDATE relevance_local_vector_operations
        SET state = 'completed', response_payload = ?
        WHERE operation_id = ? AND operation_digest = ? AND request_digest = ?
          AND state IN ('reserved', 'embedding_dispatched')
        """.strip(),
        (canonical_json(response), operation_id, operation_digest, request_digest),
    )
    if changed != 1:
        existing = reserve_operation(
            database,
            operation_id=operation_id,
            operation_digest=operation_digest,
            request_digest=request_digest,
            operation_kind=operation_kind,
            batch_digest=batch_digest,
            projection_key=projection_key,
            index_generation=index_generation,
        )
        if existing != response:
            failure()


def retire_superseded_building_generation(
    database: Any,
    *,
    provider_id: str,
    source_authority_id: str,
    source_plugin_id: str,
    corpus_id: str,
    index_generation: int,
) -> None:
    """Release one completed-only lower build in the exact source custody.

    Core allocates monotonically increasing generations for this custody.  A
    strictly newer sealed request may retire a route/privacy-drifted build only
    after every provider operation is settled; an in-flight or unresolved
    effect remains a hard cross-projection quarantine.
    """

    row = database.fetch_one(
        """
        SELECT projection_key, index_generation
        FROM relevance_local_vector_generations
        WHERE provider_id = ? AND source_authority_id = ?
          AND source_plugin_id = ? AND corpus_id = ? AND state = 'building'
        """.strip(),
        (provider_id, source_authority_id, source_plugin_id, corpus_id),
    )
    if row is None:
        return
    if (
        type(row) is not tuple
        or len(row) != 2
        or type(row[0]) is not str
        or type(row[1]) is not int
        or row[1] >= index_generation
    ):
        failure()
    if _generation_has_unsettled_operation(
        database,
        projection_key=row[0],
        index_generation=row[1],
    ):
        failure()
    changed = database.execute(
        """
        UPDATE relevance_local_vector_generations
        SET state = 'abandoned'
        WHERE projection_key = ? AND index_generation = ? AND state = 'building'
        """.strip(),
        (row[0], row[1]),
    )
    if changed != 1:
        failure()
