"""Closed ranking descriptors for one preselected host-local generation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
    NativeVectorIndexCapability,
)

from .constants import (
    EXACT_ALGORITHM_DIGEST,
    EXACT_ALGORITHM_ID,
    EXACT_INDEX_KIND_DIGEST,
    EXACT_INDEX_KIND_ID,
    EXACT_RERANK_ID,
    EXACT_RERANK_VERSION,
    HNSW_ALGORITHM_DIGEST,
    HNSW_ALGORITHM_ID,
    HNSW_INDEX_KIND_DIGEST,
    HNSW_INDEX_KIND_ID,
    HOST_PROJECTION_BASE_GENERATION_SCHEMA_ID,
    HOST_PROJECTION_GENERATION_SCHEMA_ID,
    HOST_PROJECTION_RANKING_DESCRIPTOR_SCHEMA_ID,
    METRIC,
    NATIVE_IVF_ALGORITHM_DIGEST,
    NATIVE_IVF_ALGORITHM_ID,
    NORMALIZATION,
    QUERY_AGGREGATION_DIGEST,
    QUERY_AGGREGATION_ID,
    RANKING_SPACE_ID,
    RERANK_RULE_DIGEST,
)
from .validation import (
    canonical_digest,
    canonical_json,
    failure,
    require_digest,
    require_generation,
    require_identifier,
    require_mapping,
    require_revision,
    require_uuid,
)

_DESCRIPTOR_FIELDS = frozenset(
    {
        "schema_id",
        "schema_version",
        "algorithm_id",
        "algorithm_digest",
        "index_kind_id",
        "index_kind_digest",
        "index_generation",
        "projection_space_kind",
        "ranking_space_id",
        "ranking_space_digest",
        "vector_space_digest",
        "metric",
        "normalization",
        "dimensions",
        "exact_rerank_id",
        "exact_rerank_version",
        "rerank_rule_digest",
    }
)
_GENERATION_FIELDS = frozenset(
    {
        "schema_id",
        "schema_version",
        "generation",
        "maintenance_route_digest",
        "projection_space_digest",
        "base_generation_digest",
    }
)
_BASE_GENERATION_FIELDS = frozenset(
    {
        "schema_id",
        "schema_version",
        "job_id",
        "generation",
        "maintenance_route_digest",
        "projection_space_digest",
        "target_generation_digest",
        "ranking_descriptor_digest",
        "checkpoint_digest",
        "indexed_through_revision",
        "provider_receipt_digest",
    }
)
_SUPPORTED_PROFILES = {
    (
        EXACT_ALGORITHM_ID,
        EXACT_ALGORITHM_DIGEST,
        EXACT_INDEX_KIND_ID,
        EXACT_INDEX_KIND_DIGEST,
    ),
    (
        HNSW_ALGORITHM_ID,
        HNSW_ALGORITHM_DIGEST,
        HNSW_INDEX_KIND_ID,
        HNSW_INDEX_KIND_DIGEST,
    ),
}


@dataclass(frozen=True, slots=True)
class RankingDescriptor:
    payload: dict[str, Any]
    digest: str
    algorithm_id: str
    algorithm_digest: str
    index_kind_id: str
    index_kind_digest: str
    index_generation: int
    ranking_space_id: str
    ranking_space_digest: str
    vector_space_digest: str
    dimensions: int

    @property
    def canonical_payload(self) -> str:
        return canonical_json(self.payload)

    @property
    def projection_space_digest(self) -> str:
        return canonical_digest(
            {
                "schema_id": "relevance.projection.host_local.projection_space.v1",
                "schema_version": 1,
                "ranking_space_id": self.ranking_space_id,
                "ranking_space_digest": self.ranking_space_digest,
                "projection_space_kind": "vector",
                "vector_space_digest": self.vector_space_digest,
                "metric": self.payload["metric"],
                "normalization": self.payload["normalization"],
                "dimensions": self.dimensions,
                "exact_rerank_id": self.payload["exact_rerank_id"],
                "exact_rerank_version": self.payload["exact_rerank_version"],
                "rerank_rule_digest": self.payload["rerank_rule_digest"],
            }
        )


@dataclass(frozen=True, slots=True)
class TargetGeneration:
    payload: dict[str, Any]
    digest: str
    generation: int
    maintenance_route_digest: str
    projection_space_digest: str
    base_generation_digest: str | None


@dataclass(frozen=True, slots=True)
class BaseGeneration:
    payload: dict[str, Any]
    digest: str
    job_id: str
    generation: int
    maintenance_route_digest: str
    projection_space_digest: str
    target_generation_digest: str
    ranking_descriptor_digest: str
    checkpoint_digest: str
    indexed_through_revision: int
    provider_receipt_digest: str


def parse_ranking_descriptor(
    value: Any, *, require_current_recipe: bool = True
) -> RankingDescriptor:
    payload = require_mapping(value, fields=_DESCRIPTOR_FIELDS)
    if (
        payload["schema_id"] != HOST_PROJECTION_RANKING_DESCRIPTOR_SCHEMA_ID
        or payload["schema_version"] != 1
        or type(payload["schema_version"]) is not int
    ):
        failure()
    algorithm_id = require_identifier(payload["algorithm_id"])
    algorithm_digest = require_digest(payload["algorithm_digest"])
    index_kind_id = require_identifier(payload["index_kind_id"])
    index_kind_digest = require_digest(payload["index_kind_digest"])
    if require_current_recipe:
        if (
            algorithm_id,
            algorithm_digest,
            index_kind_id,
            index_kind_digest,
        ) not in _SUPPORTED_PROFILES and (algorithm_id, algorithm_digest) != (
            NATIVE_IVF_ALGORITHM_ID,
            NATIVE_IVF_ALGORITHM_DIGEST,
        ):
            failure()
    elif algorithm_id != NATIVE_IVF_ALGORITHM_ID and (algorithm_id, index_kind_id) not in {
        (profile[0], profile[2]) for profile in _SUPPORTED_PROFILES
    }:
        failure()
    index_generation = require_generation(payload["index_generation"])
    if payload["projection_space_kind"] != "vector":
        failure()
    ranking_space_id = require_identifier(payload["ranking_space_id"])
    if ranking_space_id != RANKING_SPACE_ID:
        failure()
    ranking_space_digest = require_digest(payload["ranking_space_digest"])
    vector_space_digest = require_digest(payload["vector_space_digest"])
    if payload["metric"] != METRIC or payload["normalization"] != NORMALIZATION:
        failure()
    dimensions = payload["dimensions"]
    if type(dimensions) is not int or not 1 <= dimensions <= 8_192:
        failure()
    require_identifier(payload["exact_rerank_id"])
    require_generation(payload["exact_rerank_version"])
    require_digest(payload["rerank_rule_digest"])
    if require_current_recipe and (
        payload["exact_rerank_id"] != EXACT_RERANK_ID
        or payload["exact_rerank_version"] != EXACT_RERANK_VERSION
        or type(payload["exact_rerank_version"]) is not int
        or payload["rerank_rule_digest"] != RERANK_RULE_DIGEST
    ):
        failure()
    if require_current_recipe and ranking_space_digest != ranking_space_digest_for(
        vector_space_digest
    ):
        failure()
    return RankingDescriptor(
        payload=payload,
        digest=canonical_digest(payload),
        algorithm_id=algorithm_id,
        algorithm_digest=algorithm_digest,
        index_kind_id=index_kind_id,
        index_kind_digest=index_kind_digest,
        index_generation=index_generation,
        ranking_space_id=ranking_space_id,
        ranking_space_digest=ranking_space_digest,
        vector_space_digest=vector_space_digest,
        dimensions=dimensions,
    )


def parse_target_generation(
    value: Any,
    *,
    expected_digest: Any,
    ranking: RankingDescriptor,
    base_generation_digest: str | None,
) -> TargetGeneration:
    payload = require_mapping(value, fields=_GENERATION_FIELDS)
    if (
        payload["schema_id"] != HOST_PROJECTION_GENERATION_SCHEMA_ID
        or payload["schema_version"] != 1
        or type(payload["schema_version"]) is not int
    ):
        failure()
    generation = require_generation(payload["generation"])
    if generation != ranking.index_generation:
        failure()
    maintenance_route_digest = require_digest(payload["maintenance_route_digest"])
    projection_space_digest = require_digest(payload["projection_space_digest"])
    if (
        projection_space_digest != ranking.projection_space_digest
        or payload["base_generation_digest"] != base_generation_digest
    ):
        failure()
    digest = canonical_digest(payload)
    if digest != require_digest(expected_digest):
        failure()
    return TargetGeneration(
        payload=payload,
        digest=digest,
        generation=generation,
        maintenance_route_digest=maintenance_route_digest,
        projection_space_digest=projection_space_digest,
        base_generation_digest=base_generation_digest,
    )


def parse_base_generation(
    value: Any,
    *,
    expected_digest: Any,
) -> BaseGeneration | None:
    if value is None:
        if expected_digest is not None:
            failure()
        return None
    digest = require_digest(expected_digest)
    payload = require_mapping(value, fields=_BASE_GENERATION_FIELDS)
    if (
        payload["schema_id"] != HOST_PROJECTION_BASE_GENERATION_SCHEMA_ID
        or payload["schema_version"] != 1
        or type(payload["schema_version"]) is not int
    ):
        failure()
    parsed = BaseGeneration(
        payload=payload,
        digest=canonical_digest(payload),
        job_id=require_uuid(payload["job_id"]),
        generation=require_generation(payload["generation"]),
        maintenance_route_digest=require_digest(payload["maintenance_route_digest"]),
        projection_space_digest=require_digest(payload["projection_space_digest"]),
        target_generation_digest=require_digest(payload["target_generation_digest"]),
        ranking_descriptor_digest=require_digest(payload["ranking_descriptor_digest"]),
        checkpoint_digest=require_digest(payload["checkpoint_digest"]),
        indexed_through_revision=require_revision(payload["indexed_through_revision"]),
        provider_receipt_digest=require_digest(payload["provider_receipt_digest"]),
    )
    if parsed.digest != digest:
        failure()
    return parsed


def ranking_space_digest_for(vector_space_digest: str) -> str:
    return canonical_digest(
        {
            "schema_id": "relevance.local_vector.ranking_space.v1",
            "schema_version": 1,
            "vector_space_digest": require_digest(vector_space_digest),
            "metric": METRIC,
            "normalization": NORMALIZATION,
            "exact_rerank_id": EXACT_RERANK_ID,
            "exact_rerank_version": EXACT_RERANK_VERSION,
            "rerank_rule_digest": RERANK_RULE_DIGEST,
            "query_aggregation_id": QUERY_AGGREGATION_ID,
            "query_aggregation_digest": QUERY_AGGREGATION_DIGEST,
        }
    )


def ranking_descriptor_for(
    *,
    index_generation: int,
    vector_space_digest: str,
    dimensions: int,
    use_hnsw: bool,
    native_index: NativeVectorIndexCapability | None = None,
) -> dict[str, Any]:
    """Build and self-validate one exact provider-owned ranking recipe."""

    if type(use_hnsw) is not bool or type(dimensions) is not int or not 1 <= dimensions <= 8_192:
        failure()
    if native_index is not None:
        if (
            type(native_index) is not NativeVectorIndexCapability
            or native_index.algorithm != "ivf"
            or use_hnsw
            or not native_index.minimum_dimensions <= dimensions <= native_index.maximum_dimensions
        ):
            failure()
        algorithm_id, algorithm_digest = NATIVE_IVF_ALGORITHM_ID, NATIVE_IVF_ALGORITHM_DIGEST
        index_kind_id, index_kind_digest = (
            native_index.index_kind_id,
            native_index.index_kind_digest,
        )
    elif use_hnsw:
        algorithm_id = HNSW_ALGORITHM_ID
        algorithm_digest = HNSW_ALGORITHM_DIGEST
        index_kind_id = HNSW_INDEX_KIND_ID
        index_kind_digest = HNSW_INDEX_KIND_DIGEST
    else:
        algorithm_id = EXACT_ALGORITHM_ID
        algorithm_digest = EXACT_ALGORITHM_DIGEST
        index_kind_id = EXACT_INDEX_KIND_ID
        index_kind_digest = EXACT_INDEX_KIND_DIGEST
    payload = {
        "schema_id": HOST_PROJECTION_RANKING_DESCRIPTOR_SCHEMA_ID,
        "schema_version": 1,
        "algorithm_id": algorithm_id,
        "algorithm_digest": algorithm_digest,
        "index_kind_id": index_kind_id,
        "index_kind_digest": index_kind_digest,
        "index_generation": index_generation,
        "projection_space_kind": "vector",
        "ranking_space_id": RANKING_SPACE_ID,
        "ranking_space_digest": ranking_space_digest_for(vector_space_digest),
        "vector_space_digest": require_digest(vector_space_digest),
        "metric": METRIC,
        "normalization": NORMALIZATION,
        "dimensions": dimensions,
        "exact_rerank_id": EXACT_RERANK_ID,
        "exact_rerank_version": EXACT_RERANK_VERSION,
        "rerank_rule_digest": RERANK_RULE_DIGEST,
    }
    return parse_ranking_descriptor(payload).payload
