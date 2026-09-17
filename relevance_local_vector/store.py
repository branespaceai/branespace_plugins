"""Provider-private SQLite projection store.

Every function receives either the narrow transaction facade or the
provider-database transaction handle supplied by Core. This module has no path
discovery and never reaches canonical Core tables.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .constants import (
    DOCUMENT_PAGE_SIZE,
    HOST_PROJECTION_GENERATION_SCHEMA_ID,
    KEY_PAGE_SIZE,
    MAX_GENERATION_CHAIN_DEPTH,
    MUTATION_DOCUMENT_CHUNK_SIZE,
    MUTATION_TOMBSTONE_CHUNK_SIZE,
    PROVIDER_PROJECTION_KEY_PROTOCOL,
)
from .ranking import (
    BaseGeneration,
    RankingDescriptor,
    TargetGeneration,
    parse_base_generation,
    parse_ranking_descriptor,
)
from .validation import (
    canonical_digest,
    canonical_json,
    failure,
    stable_facet_key,
    target_key,
    unavailable,
)
from .vectors import decode_f32


@dataclass(frozen=True, slots=True)
class Generation:
    projection_key: str
    provider_id: str
    corpus_id: str
    index_generation: int
    source_authority_id: str
    target_authority_id: str
    source_plugin_id: str
    privacy_scope_digest: str
    tenant_scope_digest: str
    authority_binding_digest: str
    provider_runtime_artifact_digest: str
    state: str
    target_corpus_revision: int
    indexed_through_revision: int
    maintenance_route_digest: str
    target_generation_digest: str
    projection_space_digest: str
    base_generation_payload: str | None
    base_generation_digest: str | None
    ranking_descriptor_payload: str
    vector_space_digest: str
    vector_space_payload: str
    dimensions: int
    algorithm_id: str
    algorithm_digest: str
    index_kind_id: str
    index_kind_digest: str
    ranking_space_id: str
    ranking_space_digest: str
    metric: str
    normalization: str
    exact_rerank_id: str
    exact_rerank_version: int
    rerank_rule_digest: str
    created_operation_id: str
    inherited_state_materialized: int


@dataclass(frozen=True, slots=True)
class Document:
    key: tuple[str, ...]
    claim_payload: dict[str, Any]
    vector: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Tombstone:
    key: tuple[str, ...]
    source_revision: int


RECEIPT_PAGE_LIMIT = 128
MAX_RECEIPT_SCAN_ROWS = 16_384
_WATERMARK_KEY_CHUNK_SIZE = 128
_DOCUMENT_COMPARE_CHUNK_SIZE = 16

_DOCUMENT_KEY_COLUMNS = (
    "target_authority_id",
    "target_brane_type_id",
    "target_brane_id",
    "target_version_brane_type_id",
    "target_version_brane_id",
    "facet_source_plugin_id",
    "facet_id",
    "facet_declaration_digest",
)
_STABLE_KEY_COLUMNS = (
    "target_authority_id",
    "target_brane_type_id",
    "target_brane_id",
    "facet_source_plugin_id",
    "facet_id",
    "facet_declaration_digest",
)


_GENERATION_SELECT = """
SELECT projection_key, provider_id, corpus_id, index_generation,
       source_authority_id, target_authority_id, source_plugin_id,
       privacy_scope_digest, tenant_scope_digest, authority_binding_digest,
       provider_runtime_artifact_digest, state,
       target_corpus_revision, indexed_through_revision, maintenance_route_digest,
       target_generation_digest, projection_space_digest,
       base_generation_payload, base_generation_digest,
       ranking_descriptor_payload, vector_space_digest, vector_space_payload,
       dimensions, algorithm_id, algorithm_digest, index_kind_id,
       index_kind_digest, ranking_space_id, ranking_space_digest, metric,
       normalization, exact_rerank_id, exact_rerank_version, rerank_rule_digest,
       created_operation_id, inherited_state_materialized
FROM relevance_local_vector_generations
WHERE projection_key = ? AND index_generation = ?
""".strip()


def generation_from_row(row: Any) -> Generation | None:
    if row is None:
        return None
    if type(row) is not tuple or len(row) != 36:
        failure()
    try:
        return Generation(*row)
    except TypeError:
        failure()


def projection_key_for(
    *,
    provider_id: str,
    target_authority_id: str,
    source_plugin_id: str,
    corpus_id: str,
    privacy_scope_digest: str,
    tenant_scope_digest: str,
) -> str:
    return canonical_digest(
        {
            "digest_protocol": PROVIDER_PROJECTION_KEY_PROTOCOL,
            "provider_id": provider_id,
            "target_authority_id": target_authority_id,
            "source_plugin_id": source_plugin_id,
            "corpus_id": corpus_id,
            "privacy_scope_digest": privacy_scope_digest,
            "tenant_scope_digest": tenant_scope_digest,
        }
    )


def load_generation(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
) -> Generation | None:
    return generation_from_row(
        database.fetch_one(_GENERATION_SELECT, (projection_key, index_generation))
    )


def stored_base_generation(generation: Generation) -> BaseGeneration | None:
    payload = generation.base_generation_payload
    digest = generation.base_generation_digest
    if payload is None:
        if digest is not None:
            failure()
        return None
    if digest is None:
        failure()
    parsed = parse_base_generation(
        _response_json(payload),
        expected_digest=digest,
    )
    if parsed is None or canonical_json(parsed.payload) != payload:
        failure()
    if (
        parsed.generation >= generation.index_generation
        or parsed.maintenance_route_digest != generation.maintenance_route_digest
        or parsed.projection_space_digest != generation.projection_space_digest
    ):
        failure()
    return parsed


def storage_base_generation(generation: Generation) -> BaseGeneration | None:
    """Public ancestry remains provenance after inherited storage is flattened."""
    base = stored_base_generation(generation)
    if generation.inherited_state_materialized not in (0, 1):
        failure()
    return None if generation.inherited_state_materialized else base


def validate_generation_descriptor(generation: Generation) -> RankingDescriptor:
    ranking = parse_ranking_descriptor(_response_json(generation.ranking_descriptor_payload))
    target_payload = {
        "schema_id": HOST_PROJECTION_GENERATION_SCHEMA_ID,
        "schema_version": 1,
        "generation": generation.index_generation,
        "maintenance_route_digest": generation.maintenance_route_digest,
        "projection_space_digest": generation.projection_space_digest,
        "base_generation_digest": generation.base_generation_digest,
    }
    expected = (
        generation.projection_space_digest,
        generation.vector_space_digest,
        generation.dimensions,
        generation.algorithm_id,
        generation.algorithm_digest,
        generation.index_kind_id,
        generation.index_kind_digest,
        generation.ranking_space_id,
        generation.ranking_space_digest,
        generation.metric,
        generation.normalization,
        generation.exact_rerank_id,
        generation.exact_rerank_version,
        generation.rerank_rule_digest,
        generation.target_generation_digest,
    )
    actual = (
        ranking.projection_space_digest,
        ranking.vector_space_digest,
        ranking.dimensions,
        ranking.algorithm_id,
        ranking.algorithm_digest,
        ranking.index_kind_id,
        ranking.index_kind_digest,
        ranking.ranking_space_id,
        ranking.ranking_space_digest,
        ranking.payload["metric"],
        ranking.payload["normalization"],
        ranking.payload["exact_rerank_id"],
        ranking.payload["exact_rerank_version"],
        ranking.payload["rerank_rule_digest"],
        canonical_digest(target_payload),
    )
    if actual != expected:
        failure()
    return ranking


def ensure_building_generation(
    database: Any,
    *,
    projection_key: str,
    provider_id: str,
    corpus_id: str,
    index_generation: int,
    source_authority_id: str,
    target_authority_id: str,
    source_plugin_id: str,
    privacy_scope_digest: str,
    tenant_scope_digest: str,
    authority_binding_digest: str,
    provider_runtime_artifact_digest: str,
    target_corpus_revision: int,
    target_generation: TargetGeneration,
    ranking: RankingDescriptor,
    vector_space_payload: str,
    operation_id: str,
    base_generation: BaseGeneration | None = None,
    initial_indexed_through_revision: int = 0,
) -> Generation:
    ranking_payload = ranking.payload
    terminal = database.fetch_one(
        "SELECT 1 FROM relevance_local_vector_detached_recovery_outcomes "
        "WHERE projection_key = ? AND index_generation = ?",
        (projection_key, index_generation),
    )
    if terminal is not None:
        if terminal != (1,):
            failure()
        failure()
    current = load_generation(
        database,
        projection_key=projection_key,
        index_generation=index_generation,
    )
    expected = (
        projection_key,
        provider_id,
        corpus_id,
        index_generation,
        source_authority_id,
        target_authority_id,
        source_plugin_id,
        privacy_scope_digest,
        tenant_scope_digest,
        authority_binding_digest,
        provider_runtime_artifact_digest,
        "building",
        target_corpus_revision,
        initial_indexed_through_revision,
        target_generation.maintenance_route_digest,
        target_generation.digest,
        target_generation.projection_space_digest,
        None if base_generation is None else canonical_json(base_generation.payload),
        None if base_generation is None else base_generation.digest,
        ranking.canonical_payload,
        ranking.vector_space_digest,
        vector_space_payload,
        ranking.dimensions,
        ranking.algorithm_id,
        ranking.algorithm_digest,
        ranking.index_kind_id,
        ranking.index_kind_digest,
        ranking.ranking_space_id,
        ranking.ranking_space_digest,
        ranking_payload["metric"],
        ranking_payload["normalization"],
        ranking_payload["exact_rerank_id"],
        ranking_payload["exact_rerank_version"],
        ranking_payload["rerank_rule_digest"],
        operation_id,
    )
    if current is None:
        database.execute(
            """
            INSERT INTO relevance_local_vector_generations (
                projection_key, provider_id, corpus_id, index_generation, source_authority_id,
                target_authority_id, source_plugin_id, privacy_scope_digest,
                tenant_scope_digest, authority_binding_digest,
                provider_runtime_artifact_digest,
                state, target_corpus_revision, indexed_through_revision,
                maintenance_route_digest, target_generation_digest,
                projection_space_digest, base_generation_payload,
                base_generation_digest,
                ranking_descriptor_payload, vector_space_digest,
                vector_space_payload, dimensions, algorithm_id,
                algorithm_digest, index_kind_id, index_kind_digest,
                ranking_space_id, ranking_space_digest, metric, normalization,
                exact_rerank_id, exact_rerank_version, rerank_rule_digest,
                created_operation_id
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """.strip(),
            (
                projection_key,
                provider_id,
                corpus_id,
                index_generation,
                source_authority_id,
                target_authority_id,
                source_plugin_id,
                privacy_scope_digest,
                tenant_scope_digest,
                authority_binding_digest,
                provider_runtime_artifact_digest,
                "building",
                target_corpus_revision,
                initial_indexed_through_revision,
                target_generation.maintenance_route_digest,
                target_generation.digest,
                target_generation.projection_space_digest,
                None if base_generation is None else canonical_json(base_generation.payload),
                None if base_generation is None else base_generation.digest,
                ranking.canonical_payload,
                ranking.vector_space_digest,
                vector_space_payload,
                ranking.dimensions,
                ranking.algorithm_id,
                ranking.algorithm_digest,
                ranking.index_kind_id,
                ranking.index_kind_digest,
                ranking.ranking_space_id,
                ranking.ranking_space_digest,
                ranking_payload["metric"],
                ranking_payload["normalization"],
                ranking_payload["exact_rerank_id"],
                ranking_payload["exact_rerank_version"],
                ranking_payload["rerank_rule_digest"],
                operation_id,
            ),
        )
        current = load_generation(
            database,
            projection_key=projection_key,
            index_generation=index_generation,
        )
    if current is None:
        failure()
    actual = (
        current.projection_key,
        current.provider_id,
        current.corpus_id,
        current.index_generation,
        current.source_authority_id,
        current.target_authority_id,
        current.source_plugin_id,
        current.privacy_scope_digest,
        current.tenant_scope_digest,
        current.authority_binding_digest,
        current.provider_runtime_artifact_digest,
        current.state,
        current.target_corpus_revision,
        current.indexed_through_revision,
        current.maintenance_route_digest,
        current.target_generation_digest,
        current.projection_space_digest,
        current.base_generation_payload,
        current.base_generation_digest,
        current.ranking_descriptor_payload,
        current.vector_space_digest,
        current.vector_space_payload,
        current.dimensions,
        current.algorithm_id,
        current.algorithm_digest,
        current.index_kind_id,
        current.index_kind_digest,
        current.ranking_space_id,
        current.ranking_space_digest,
        current.metric,
        current.normalization,
        current.exact_rerank_id,
        current.exact_rerank_version,
        current.rerank_rule_digest,
        current.created_operation_id,
    )
    # A replay may observe advanced indexing progress, but all immutable fields
    # and the still-building state must remain exact.
    if (
        actual[:13] != expected[:13]
        or actual[14:] != expected[14:]
        or current.indexed_through_revision < initial_indexed_through_revision
    ):
        failure()
    return current


def validate_ready_base_generation(
    database: Any,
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
    base_generation: BaseGeneration,
) -> Generation:
    base = load_generation(
        database,
        projection_key=projection_key,
        index_generation=base_generation.generation,
    )
    if base is None or base.state != "ready":
        failure()
    ranking = validate_generation_descriptor(base)
    if (
        base.projection_key != projection_key
        or base.provider_id != provider_id
        or base.corpus_id != corpus_id
        or base.source_authority_id != source_authority_id
        or base.target_authority_id != target_authority_id
        or base.source_plugin_id != source_plugin_id
        or base.privacy_scope_digest != privacy_scope_digest
        or base.tenant_scope_digest != tenant_scope_digest
        or base.authority_binding_digest != authority_binding_digest
        or base.provider_runtime_artifact_digest != provider_runtime_artifact_digest
        or base.maintenance_route_digest != base_generation.maintenance_route_digest
        or base.projection_space_digest != base_generation.projection_space_digest
        or base.target_generation_digest != base_generation.target_generation_digest
        or ranking.digest != base_generation.ranking_descriptor_digest
        or base.indexed_through_revision != base_generation.indexed_through_revision
    ):
        failure()
    return base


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
) -> tuple[Generation, ...]:
    """Resolve an immutable COW lineage using fresh bounded transactions.

    The returned tuple is oldest-to-newest and excludes the caller's leaf.
    """

    if base_generation is None:
        return ()
    newest_to_oldest: list[Generation] = []
    seen: set[int] = set()
    coordinate: BaseGeneration | None = base_generation
    while coordinate is not None:
        if (
            coordinate.generation in seen
            or len(newest_to_oldest) >= MAX_GENERATION_CHAIN_DEPTH
            or coordinate.maintenance_route_digest != maintenance_route_digest
            or coordinate.projection_space_digest != projection_space_digest
        ):
            failure()
        seen.add(coordinate.generation)
        exact_coordinate = coordinate

        def load_one(
            database: Any,
            base_coordinate: BaseGeneration = exact_coordinate,
        ) -> Generation:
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

        generation = provider_database.with_transaction(load_one)
        if not _provider_receipt_digest_exists(
            provider_database,
            projection_key=projection_key,
            index_generation=generation.index_generation,
            receipt_digest=coordinate.provider_receipt_digest,
        ):
            failure()
        revalidated = provider_database.with_transaction(load_one)
        if revalidated != generation:
            failure()
        newest_to_oldest.append(generation)
        parent = storage_base_generation(generation)
        if parent is not None and parent.generation >= coordinate.generation:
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
) -> bool:
    after_operation_id: str | None = None
    scanned = 0
    while scanned < MAX_RECEIPT_SCAN_ROWS:
        page_cursor = after_operation_id
        rows = provider_database.with_transaction(
            lambda database, cursor=page_cursor: load_finalize_receipt_page(
                database,
                projection_key=projection_key,
                index_generation=index_generation,
                after_operation_id=cursor,
            )
        )
        for _, payload in rows:
            if canonical_digest(_response_json(payload)) == receipt_digest:
                return True
        scanned += len(rows)
        if len(rows) < RECEIPT_PAGE_LIMIT:
            return False
        after_operation_id = rows[-1][0]
    return False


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
    generation_has_embedding_dispatch = _generation_has_embedding_dispatch(
        database,
        projection_key=projection_key,
        index_generation=index_generation,
    )
    if row is None:
        if generation.state != "building":
            unavailable()
        state = "effect_unresolved" if generation_has_embedding_dispatch else "aborted"
        response = outcome_unknown if generation_has_embedding_dispatch else not_committed_outcome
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
    unsafe_to_rebuild = embedding_was_dispatched == 1 or generation_has_embedding_dispatch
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


def _generation_has_embedding_dispatch(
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
          AND embedding_was_dispatched = 1
        LIMIT 1
        """.strip(),
        (projection_key, index_generation),
    )
    if row is None:
        return False
    if row != (1,):
        failure()
    return True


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


def apply_mutation_chunk(
    database: Any,
    *,
    operation_id: str,
    operation_digest: str,
    request_digest: str,
    batch_digest: str,
    projection_key: str,
    index_generation: int,
    indexed_through_revision: int,
    items: tuple[dict[str, Any], ...],
    encoded_vectors: tuple[bytes, ...],
    tombstones: tuple[dict[str, Any], ...],
    ancestor_generations: tuple[int, ...] = (),
) -> None:
    """Idempotently stage one homogeneous overlay chunk on a building generation.

    A chunk deliberately does not advance the durable batch watermark. A crash
    therefore leaves only an unqueryable building overlay, and replay can stage
    every chunk again before ``complete_apply_batch`` publishes the receipt.
    """

    if (
        len(items) != len(encoded_vectors)
        or (not items and not tombstones)
        or (bool(items) and bool(tombstones))
        or len(items) > MUTATION_DOCUMENT_CHUNK_SIZE
        or len(tombstones) > MUTATION_TOMBSTONE_CHUNK_SIZE
    ):
        failure()
    _validate_ancestor_generations(
        ancestor_generations,
        leaf_generation=index_generation,
    )
    generation = load_generation(
        database,
        projection_key=projection_key,
        index_generation=index_generation,
    )
    if generation is None or generation.state != "building":
        failure()
    _require_apply_operation_in_progress(
        database,
        operation_id=operation_id,
        operation_digest=operation_digest,
        request_digest=request_digest,
        batch_digest=batch_digest,
        projection_key=projection_key,
        index_generation=index_generation,
    )
    _validate_supplied_ancestry(
        leaf=generation,
        ancestor_generations=ancestor_generations,
    )
    if indexed_through_revision > generation.target_corpus_revision:
        failure()
    lineage_generations = (*ancestor_generations, index_generation)
    accepted_items, accepted_vectors, accepted_tombstones = _plan_mutations(
        database,
        projection_key=projection_key,
        lineage_generations=lineage_generations,
        source_revision=indexed_through_revision,
        dimensions=generation.dimensions,
        items=items,
        encoded_vectors=encoded_vectors,
        tombstones=tombstones,
    )
    _write_tombstones(
        database,
        projection_key=projection_key,
        corpus_id=generation.corpus_id,
        index_generation=index_generation,
        source_revision=indexed_through_revision,
        tombstones=accepted_tombstones,
    )
    _write_documents(
        database,
        projection_key=projection_key,
        corpus_id=generation.corpus_id,
        index_generation=index_generation,
        source_revision=indexed_through_revision,
        dimensions=generation.dimensions,
        items=accepted_items,
        encoded_vectors=accepted_vectors,
    )


def complete_apply_batch(
    database: Any,
    *,
    operation_id: str,
    operation_digest: str,
    request_digest: str,
    batch_digest: str,
    projection_key: str,
    index_generation: int,
    indexed_through_revision: int,
    response: dict[str, Any],
    ancestor_generations: tuple[int, ...] = (),
) -> None:
    """Atomically publish progress and the lost-response recovery receipt."""

    _validate_ancestor_generations(
        ancestor_generations,
        leaf_generation=index_generation,
    )
    generation = load_generation(
        database,
        projection_key=projection_key,
        index_generation=index_generation,
    )
    if generation is None or generation.state != "building":
        failure()
    _validate_supplied_ancestry(
        leaf=generation,
        ancestor_generations=ancestor_generations,
    )
    if indexed_through_revision > generation.target_corpus_revision:
        failure()
    if (
        completed_batch(
            database,
            batch_digest=batch_digest,
            request_digest=request_digest,
            projection_key=projection_key,
            index_generation=index_generation,
        )
        is not None
    ):
        complete_operation(
            database,
            operation_id=operation_id,
            operation_digest=operation_digest,
            request_digest=request_digest,
            operation_kind="apply",
            batch_digest=batch_digest,
            projection_key=projection_key,
            index_generation=index_generation,
            response=response,
        )
        return
    database.execute(
        """
        UPDATE relevance_local_vector_generations
        SET indexed_through_revision = MAX(indexed_through_revision, ?)
        WHERE projection_key = ? AND index_generation = ? AND state = 'building'
        """.strip(),
        (indexed_through_revision, projection_key, index_generation),
    )
    database.execute(
        """
        INSERT INTO relevance_local_vector_batches (
            batch_digest, request_digest, operation_id, projection_key, index_generation,
            indexed_through_revision, response_payload
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """.strip(),
        (
            batch_digest,
            request_digest,
            operation_id,
            projection_key,
            index_generation,
            indexed_through_revision,
            canonical_json(response),
        ),
    )
    complete_operation(
        database,
        operation_id=operation_id,
        operation_digest=operation_digest,
        request_digest=request_digest,
        operation_kind="apply",
        batch_digest=batch_digest,
        projection_key=projection_key,
        index_generation=index_generation,
        response=response,
    )


def finalize_generation(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
) -> Generation:
    generation = load_generation(
        database,
        projection_key=projection_key,
        index_generation=index_generation,
    )
    if (
        generation is None
        or generation.state != "building"
        or generation.indexed_through_revision != generation.target_corpus_revision
    ):
        failure()
    changed = database.execute(
        """
        UPDATE relevance_local_vector_generations
        SET state = 'ready'
        WHERE projection_key = ? AND index_generation = ? AND state = 'building'
        """.strip(),
        (projection_key, index_generation),
    )
    if changed != 1:
        failure()
    promoted = load_generation(
        database,
        projection_key=projection_key,
        index_generation=index_generation,
    )
    if promoted is None or promoted.state != "ready":
        failure()
    return promoted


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


def load_document_page(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
    target_authority_id: str,
    after_key: tuple[str, ...] | None = None,
    limit: int = DOCUMENT_PAGE_SIZE,
) -> tuple[Document, ...]:
    _validate_page_limit(limit, maximum=DOCUMENT_PAGE_SIZE)
    cursor_sql, cursor_parameters = _keyset_cursor(
        after_key,
        columns=_DOCUMENT_KEY_COLUMNS,
    )
    sql = (
        """
        SELECT target_authority_id, target_brane_type_id, target_brane_id,
               target_version_brane_type_id, target_version_brane_id,
               facet_source_plugin_id, facet_id, facet_declaration_digest,
               claim_payload, dimensions, vector_data
        FROM relevance_local_vector_documents
        WHERE projection_key = ? AND index_generation = ?
          AND target_authority_id = ?
        """.strip()
        + cursor_sql
        + " ORDER BY "
        + ", ".join(_DOCUMENT_KEY_COLUMNS)
        + " LIMIT ?"
    )
    rows = database.fetch_all(
        sql,
        (
            projection_key,
            index_generation,
            target_authority_id,
            *cursor_parameters,
            limit,
        ),
    )
    if len(rows) > limit:
        failure()
    return tuple(_document_from_row(row) for row in rows)


def load_tombstone_page(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
    target_authority_id: str,
    after_key: tuple[str, ...] | None = None,
    limit: int = KEY_PAGE_SIZE,
) -> tuple[Tombstone, ...]:
    _validate_page_limit(limit, maximum=KEY_PAGE_SIZE)
    cursor_sql, cursor_parameters = _keyset_cursor(
        after_key,
        columns=_STABLE_KEY_COLUMNS,
    )
    sql = (
        """
        SELECT target_authority_id, target_brane_type_id, target_brane_id,
               facet_source_plugin_id, facet_id, facet_declaration_digest,
               tombstoned_at_revision
        FROM relevance_local_vector_tombstones
        WHERE projection_key = ? AND index_generation = ?
          AND target_authority_id = ?
        """.strip()
        + cursor_sql
        + " ORDER BY "
        + ", ".join(_STABLE_KEY_COLUMNS)
        + " LIMIT ?"
    )
    rows = database.fetch_all(
        sql,
        (
            projection_key,
            index_generation,
            target_authority_id,
            *cursor_parameters,
            limit,
        ),
    )
    if len(rows) > limit:
        failure()
    tombstones: list[Tombstone] = []
    for row in rows:
        if (
            type(row) is not tuple
            or len(row) != 7
            or not all(type(value) is str for value in row[:6])
            or type(row[6]) is not int
        ):
            failure()
        tombstones.append(Tombstone(key=tuple(row[:6]), source_revision=row[6]))
    return tuple(tombstones)


def load_document_key_page(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
    target_authority_id: str,
    after_key: tuple[str, ...] | None = None,
    limit: int = KEY_PAGE_SIZE,
) -> tuple[tuple[str, ...], ...]:
    _validate_page_limit(limit, maximum=KEY_PAGE_SIZE)
    cursor_sql, cursor_parameters = _keyset_cursor(
        after_key,
        columns=_DOCUMENT_KEY_COLUMNS,
    )
    sql = (
        "SELECT "
        + ", ".join(_DOCUMENT_KEY_COLUMNS)
        + " FROM relevance_local_vector_documents"
        + " WHERE projection_key = ? AND index_generation = ?"
        + " AND target_authority_id = ?"
        + cursor_sql
        + " ORDER BY "
        + ", ".join(_DOCUMENT_KEY_COLUMNS)
        + " LIMIT ?"
    )
    rows = database.fetch_all(
        sql,
        (
            projection_key,
            index_generation,
            target_authority_id,
            *cursor_parameters,
            limit,
        ),
    )
    return _key_rows(rows, width=8, limit=limit)


def load_tombstone_key_page(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
    target_authority_id: str,
    after_key: tuple[str, ...] | None = None,
    limit: int = KEY_PAGE_SIZE,
) -> tuple[tuple[str, ...], ...]:
    _validate_page_limit(limit, maximum=KEY_PAGE_SIZE)
    cursor_sql, cursor_parameters = _keyset_cursor(
        after_key,
        columns=_STABLE_KEY_COLUMNS,
    )
    sql = (
        "SELECT "
        + ", ".join(_STABLE_KEY_COLUMNS)
        + " FROM relevance_local_vector_tombstones"
        + " WHERE projection_key = ? AND index_generation = ?"
        + " AND target_authority_id = ?"
        + cursor_sql
        + " ORDER BY "
        + ", ".join(_STABLE_KEY_COLUMNS)
        + " LIMIT ?"
    )
    rows = database.fetch_all(
        sql,
        (
            projection_key,
            index_generation,
            target_authority_id,
            *cursor_parameters,
            limit,
        ),
    )
    return _key_rows(rows, width=6, limit=limit)


def document_stable_key(key: tuple[str, ...]) -> tuple[str, ...]:
    _validate_key(key, width=8)
    return (key[0], key[1], key[2], key[5], key[6], key[7])


def _document_from_row(row: Any) -> Document:
    if type(row) is not tuple or len(row) != 11:
        failure()
    key = tuple(row[:8])
    _validate_key(key, width=8)
    dimensions = row[9]
    if type(dimensions) is not int:
        failure()
    return Document(
        key=key,
        claim_payload=_response_json(row[8]),
        vector=decode_f32(row[10], dimensions=dimensions),
    )


def _keyset_cursor(
    after_key: tuple[str, ...] | None,
    *,
    columns: tuple[str, ...],
) -> tuple[str, tuple[str, ...]]:
    if after_key is None:
        return "", ()
    _validate_key(after_key, width=len(columns))
    return (
        " AND (" + ", ".join(columns) + ") > (" + ", ".join("?" for _ in columns) + ")",
        after_key,
    )


def _key_rows(
    rows: tuple[tuple[object, ...], ...],
    *,
    width: int,
    limit: int,
) -> tuple[tuple[str, ...], ...]:
    if len(rows) > limit:
        failure()
    keys: list[tuple[str, ...]] = []
    for row in rows:
        if type(row) is not tuple:
            failure()
        key = tuple(row)
        _validate_key(key, width=width)
        keys.append(key)
    return tuple(keys)


def _validate_key(key: tuple[str, ...], *, width: int) -> None:
    if type(key) is not tuple or len(key) != width or not all(type(value) is str for value in key):
        failure()


def _validate_page_limit(limit: int, *, maximum: int) -> None:
    if type(limit) is not int or not 1 <= limit <= maximum:
        failure()


def _validate_ancestor_generations(
    generations: tuple[int, ...],
    *,
    leaf_generation: int,
) -> None:
    if (
        type(generations) is not tuple
        or len(generations) > MAX_GENERATION_CHAIN_DEPTH
        or any(type(value) is not int or value < 1 for value in generations)
        or tuple(sorted(set(generations))) != generations
        or any(value >= leaf_generation for value in generations)
    ):
        failure()


def _validate_supplied_ancestry(
    *,
    leaf: Generation,
    ancestor_generations: tuple[int, ...],
) -> None:
    coordinate = storage_base_generation(leaf)
    if not ancestor_generations:
        if coordinate is not None:
            failure()
        return
    if coordinate is None or coordinate.generation != ancestor_generations[-1]:
        failure()


def _plan_mutations(
    database: Any,
    *,
    projection_key: str,
    lineage_generations: tuple[int, ...],
    source_revision: int,
    dimensions: int,
    items: tuple[dict[str, Any], ...],
    encoded_vectors: tuple[bytes, ...],
    tombstones: tuple[dict[str, Any], ...],
) -> tuple[tuple[dict[str, Any], ...], tuple[bytes, ...], tuple[dict[str, Any], ...]]:
    stable_keys = tuple(
        sorted({stable_facet_key(item["target"], item["facet"]) for item in (*items, *tombstones)})
    )
    document_watermarks, tombstone_watermarks = _load_lineage_watermarks(
        database,
        projection_key=projection_key,
        lineage_generations=lineage_generations,
        stable_keys=stable_keys,
    )
    accepted_items: list[dict[str, Any]] = []
    accepted_vectors: list[bytes] = []
    equal_revision: list[tuple[tuple[int | str, ...], tuple[object, ...]]] = []
    for item, vector in zip(items, encoded_vectors, strict=True):
        stable_key = stable_facet_key(item["target"], item["facet"])
        tombstone = tombstone_watermarks.get(stable_key)
        if tombstone is not None and tombstone[0] >= source_revision:
            continue
        document = document_watermarks.get(stable_key)
        if document is not None and document[0] > source_revision:
            continue
        expected = _document_values(
            item=item,
            vector=vector,
            source_revision=source_revision,
            dimensions=dimensions,
        )
        if document is not None and document[0] == source_revision:
            equal_revision.append(((document[1], *stable_key), expected))
            continue
        accepted_items.append(item)
        accepted_vectors.append(vector)

    inherited = _load_documents_for_coordinates(
        database,
        projection_key=projection_key,
        coordinates=tuple(coordinate for coordinate, _ in equal_revision),
    )
    for coordinate, expected in equal_revision:
        stored = inherited.get(coordinate)
        # Evidence and the sealed vector space identify the source projection.
        # Retain the first staged vector because a crash retry may re-embed to
        # numerically different f32 bytes without changing the source evidence.
        if stored is None or stored[:12] != expected[:12]:
            failure()

    accepted_tombstones: list[dict[str, Any]] = []
    for tombstone in tombstones:
        stable_key = stable_facet_key(tombstone["target"], tombstone["facet"])
        document = document_watermarks.get(stable_key)
        prior_tombstone = tombstone_watermarks.get(stable_key)
        if document is not None and document[0] > source_revision:
            continue
        if prior_tombstone is not None and prior_tombstone[0] >= source_revision:
            continue
        accepted_tombstones.append(tombstone)
    return (
        tuple(accepted_items),
        tuple(accepted_vectors),
        tuple(accepted_tombstones),
    )


def _load_lineage_watermarks(
    database: Any,
    *,
    projection_key: str,
    lineage_generations: tuple[int, ...],
    stable_keys: tuple[tuple[str, ...], ...],
) -> tuple[dict[tuple[str, ...], tuple[int, int]], dict[tuple[str, ...], tuple[int, int]]]:
    documents: dict[tuple[str, ...], tuple[int, int]] = {}
    tombstones: dict[tuple[str, ...], tuple[int, int]] = {}
    generations_payload = canonical_json(list(lineage_generations))
    stable_columns = ", ".join("d." + column for column in _STABLE_KEY_COLUMNS)
    key_match = " AND ".join(
        "d." + column + "=json_extract(k.value,'$[" + str(position) + "]')"
        for position, column in enumerate(_STABLE_KEY_COLUMNS)
    )
    # Drive composite-index lookups from the small requested key set. A computed
    # json_array(column,...) filter would scan a generation for every batch.
    parts = []
    for table, kind, revision in (
        ("relevance_local_vector_documents", "document", "source_corpus_revision"),
        ("relevance_local_vector_tombstones", "tombstone", "tombstoned_at_revision"),
    ):
        parts.append(
            "SELECT '"
            + kind
            + "', "
            + ", ".join(_STABLE_KEY_COLUMNS)
            + ", revision, index_generation FROM (SELECT "
            + stable_columns
            + ", d."
            + revision
            + " AS revision, d.index_generation, ROW_NUMBER() OVER "
            + "(PARTITION BY "
            + stable_columns
            + " ORDER BY d."
            + revision
            + " DESC, d.index_generation DESC) AS n FROM json_each(?3) k CROSS JOIN "
            + table
            + " d WHERE d.projection_key=?1 AND d.index_generation IN "
            + "(SELECT CAST(value AS INTEGER) FROM json_each(?2)) AND "
            + key_match
            + ") WHERE n=1"
        )
    sql = " UNION ALL ".join(parts)
    for key_chunk in _chunks(stable_keys, size=_WATERMARK_KEY_CHUNK_SIZE):
        key_payload = canonical_json([list(key) for key in key_chunk])
        rows = database.fetch_all(sql, (projection_key, generations_payload, key_payload))
        if len(rows) > len(key_chunk) * 2:
            failure()
        for row in rows:
            if (
                type(row) is not tuple
                or len(row) != 9
                or row[0] not in {"document", "tombstone"}
                or not all(type(value) is str for value in row[1:7])
                or type(row[7]) is not int
                or type(row[8]) is not int
            ):
                failure()
            key = tuple(row[1:7])
            destination = documents if row[0] == "document" else tombstones
            if key in destination:
                failure()
            destination[key] = (row[7], row[8])
    return documents, tombstones


def _load_documents_for_coordinates(
    database: Any,
    *,
    projection_key: str,
    coordinates: tuple[tuple[int | str, ...], ...],
) -> dict[tuple[int | str, ...], tuple[object, ...]]:
    result: dict[tuple[int | str, ...], tuple[object, ...]] = {}
    if not coordinates:
        return result
    stable_columns = ", ".join(_STABLE_KEY_COLUMNS)
    coordinate_json = "json_array(index_generation, " + stable_columns + ")"
    sql = (
        "SELECT target_authority_id,target_brane_type_id,target_brane_id,"
        "target_version_brane_type_id,target_version_brane_id,facet_source_plugin_id,"
        "facet_id,facet_declaration_digest,source_corpus_revision,claim_payload,"
        "evidence_digest,dimensions,vector_data,index_generation FROM "
        "relevance_local_vector_documents WHERE projection_key=?1 AND "
        + coordinate_json
        + " IN (SELECT value FROM json_each(?2))"
    )
    for coordinate_chunk in _chunks(coordinates, size=_DOCUMENT_COMPARE_CHUNK_SIZE):
        payload = canonical_json([list(coordinate) for coordinate in coordinate_chunk])
        rows = database.fetch_all(sql, (projection_key, payload))
        if len(rows) > len(coordinate_chunk):
            failure()
        for row in rows:
            if not _valid_stored_document_row(row):
                failure()
            coordinate = (row[13], row[0], row[1], row[2], row[5], row[6], row[7])
            if coordinate in result:
                failure()
            result[coordinate] = row[:13]
    return result


def _write_tombstones(
    database: Any,
    *,
    projection_key: str,
    corpus_id: str,
    index_generation: int,
    source_revision: int,
    tombstones: tuple[dict[str, Any], ...],
) -> None:
    if not tombstones:
        return
    keyed = tuple(
        (stable_facet_key(item["target"], item["facet"]), source_revision) for item in tombstones
    )
    _execute_many(
        database,
        "INSERT INTO relevance_local_vector_tombstones "
        "(projection_key,corpus_id,index_generation,target_authority_id,target_brane_type_id,"
        "target_brane_id,facet_source_plugin_id,facet_id,facet_declaration_digest,"
        "tombstoned_at_revision) VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT "
        "(projection_key,index_generation,target_authority_id,target_brane_type_id,"
        "target_brane_id,facet_source_plugin_id,facet_id,facet_declaration_digest) "
        "DO UPDATE SET tombstoned_at_revision=excluded.tombstoned_at_revision WHERE "
        "excluded.tombstoned_at_revision>relevance_local_vector_tombstones."
        "tombstoned_at_revision",
        tuple(
            (projection_key, corpus_id, index_generation, *key, revision) for key, revision in keyed
        ),
    )
    _delete_documents_for_thresholds(
        database,
        projection_key=projection_key,
        index_generation=index_generation,
        keyed_revisions=keyed,
        inclusive=True,
    )


def _write_documents(
    database: Any,
    *,
    projection_key: str,
    corpus_id: str,
    index_generation: int,
    source_revision: int,
    dimensions: int,
    items: tuple[dict[str, Any], ...],
    encoded_vectors: tuple[bytes, ...],
) -> None:
    if not items:
        return
    keyed = tuple(
        (stable_facet_key(item["target"], item["facet"]), source_revision) for item in items
    )
    stable_payload = canonical_json([list(key) for key, _ in keyed])
    stable_columns = ", ".join(_STABLE_KEY_COLUMNS)
    database.execute(
        "DELETE FROM relevance_local_vector_tombstones WHERE projection_key=?1 "
        "AND index_generation=?2 AND json_array("
        + stable_columns
        + ") IN (SELECT value FROM json_each(?3))",
        (projection_key, index_generation, stable_payload),
    )
    _delete_documents_for_thresholds(
        database,
        projection_key=projection_key,
        index_generation=index_generation,
        keyed_revisions=keyed,
        inclusive=False,
    )
    _execute_many(
        database,
        "INSERT INTO relevance_local_vector_documents "
        "(projection_key,corpus_id,index_generation,target_authority_id,target_brane_type_id,"
        "target_brane_id,target_version_brane_type_id,target_version_brane_id,"
        "facet_source_plugin_id,facet_id,facet_declaration_digest,"
        "source_corpus_revision,claim_payload,evidence_digest,dimensions,vector_data) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        tuple(
            (
                projection_key,
                corpus_id,
                index_generation,
                *_document_values(
                    item=item,
                    vector=vector,
                    source_revision=source_revision,
                    dimensions=dimensions,
                ),
            )
            for item, vector in zip(items, encoded_vectors, strict=True)
        ),
    )


def _delete_documents_for_thresholds(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
    keyed_revisions: tuple[tuple[tuple[str, ...], int], ...],
    inclusive: bool,
) -> None:
    payload = canonical_json([[*key, revision] for key, revision in keyed_revisions])
    comparisons = " AND ".join(
        column + "=json_extract(value,'$[" + str(position) + "]')"
        for position, column in enumerate(_STABLE_KEY_COLUMNS)
    )
    operator = "<=" if inclusive else "<"
    database.execute(
        "DELETE FROM relevance_local_vector_documents WHERE projection_key=?1 "
        "AND index_generation=?2 AND EXISTS (SELECT 1 FROM json_each(?3) WHERE "
        + comparisons
        + " AND source_corpus_revision"
        + operator
        + "CAST(json_extract(value,'$[6]') AS INTEGER))",
        (projection_key, index_generation, payload),
    )


def _document_values(
    *,
    item: dict[str, Any],
    vector: bytes,
    source_revision: int,
    dimensions: int,
) -> tuple[object, ...]:
    claim_payload = canonical_json(
        {
            "target": item["target"],
            "facet": item["facet"],
            "presentable_parent": item["presentable_parent"],
            "source_lineage": item["source_lineage"],
            "evidence": item["evidence"],
        }
    )
    return (
        *target_key(item["target"], item["facet"]),
        source_revision,
        claim_payload,
        item["evidence"]["evidence_digest"],
        dimensions,
        vector,
    )


def _valid_stored_document_row(row: Any) -> bool:
    return (
        type(row) is tuple
        and len(row) == 14
        and all(type(value) is str for value in row[:8])
        and type(row[8]) is int
        and type(row[9]) is str
        and type(row[10]) is str
        and type(row[11]) is int
        and type(row[12]) is bytes
        and type(row[13]) is int
    )


def _execute_many(
    database: Any,
    sql: str,
    parameter_sets: tuple[tuple[object, ...], ...],
) -> None:
    execute_many = getattr(database, "execute_many", None)
    if not callable(execute_many):
        failure()
    execute_many(sql, parameter_sets)


def _chunks[T](values: tuple[T, ...], *, size: int) -> tuple[tuple[T, ...], ...]:
    return tuple(values[offset : offset + size] for offset in range(0, len(values), size))


def _response_json(value: Any) -> dict[str, Any]:
    if type(value) is not str:
        failure()
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError, TypeError:
        failure()
    if type(parsed) is not dict:
        failure()
    return parsed
