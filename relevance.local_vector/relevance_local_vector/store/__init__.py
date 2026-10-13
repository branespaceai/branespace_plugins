"""Provider-private generation coordinates and immutable projection metadata."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from ..constants import HOST_PROJECTION_GENERATION_SCHEMA_ID, PROVIDER_PROJECTION_KEY_PROTOCOL
from ..ranking import (
    BaseGeneration,
    RankingDescriptor,
    TargetGeneration,
    parse_base_generation,
    parse_ranking_descriptor,
)
from ..validation import canonical_digest, canonical_json, failure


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
    lexical: dict[str, int] | None = None


@dataclass(frozen=True, slots=True)
class Tombstone:
    key: tuple[str, ...]
    source_revision: int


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
        or (
            parsed.maintenance_route_digest != generation.maintenance_route_digest
            and generation.inherited_state_materialized != 1
        )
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
        "WHERE projection_key = ? AND index_generation = ? "
        "UNION ALL SELECT 1 FROM relevance_local_vector_retirements "
        "WHERE projection_key = ? AND index_generation = ? LIMIT 1",
        (projection_key, index_generation, projection_key, index_generation),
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


def _validate_page_limit(limit: int, *, maximum: int) -> None:
    if type(limit) is not int or not 1 <= limit <= maximum:
        failure()
