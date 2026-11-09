"""Pure content-free construction and revalidation for local-vector ranking."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingVectorSpace
from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
    NativeVectorIndexCapability,
)

from .constants import (
    EXACT_ALGORITHM_ID,
    EXACT_SCAN_LIMIT,
    HNSW_ALGORITHM_ID,
    HOST_PROJECTION_EMBEDDING_TARGET_SCHEMA_ID,
    HOST_PROJECTION_PLANNER_FACET_ID,
    HOST_PROJECTION_PLANNER_REQUEST_SCHEMA_ID,
    HOST_PROJECTION_PLANNER_RESPONSE_SCHEMA_ID,
    MAX_ELIGIBLE_EMBEDDING_TARGETS,
    METRIC,
    NATIVE_ALGORITHM_DIGESTS,
    NATIVE_ALGORITHMS,
    NORMALIZATION,
    PLUGIN_ID,
    QUERY_PROVIDER_ID,
)
from .ranking import parse_ranking_descriptor, ranking_descriptor_for
from .validation import (
    LocalVectorRelevanceError,
    canonical_digest,
    failure,
    require_authority_id,
    require_digest,
    require_generation,
    require_identifier,
    require_mapping,
)
from .vectors import parse_vector_space

_REQUEST_FIELDS = frozenset(
    {
        "schema_id",
        "schema_version",
        "phase",
        "operation_route_digest",
        "maintenance_route_digest",
        "generation",
        "source_plugin_id",
        "source_authority_id",
        "source_corpus_id",
        "semantic_facet_set_digest",
        "provider_id",
        "provider_plugin_id",
        "provider_plugin_version",
        "activated_manifest_digest",
        "runtime_artifact_revision",
        "provider_artifact_digest",
        "route_support_digest",
        "settings_revision",
        "settings_digest",
        "validated_settings",
        "eligible_embedding_targets",
        "selection_digest",
        "selected_embedding_target",
        "embedding_binding_digest",
        "vector_space",
        "source_item_upper_bound",
        "storage_index_capabilities",
        "expected_ranking_descriptor",
    }
)
_TARGET_FIELDS = frozenset(
    {
        "schema_id",
        "schema_version",
        "provider_id",
        "provider_plugin_id",
        "provider_plugin_version",
        "provider_manifest_digest",
        "provider_runtime_artifact_revision",
        "provider_artifact_digest",
        "model_id",
    }
)
_SETTINGS_FIELDS = frozenset({"embedding_target"})
_EMBEDDING_TARGET_SETTING_FIELDS = frozenset({"provider_id", "model_id"})
_PHASES = frozenset({"select_embedding_target", "describe_ranking", "revalidate_ranking"})


def plan_host_projection(request: Any, context: Any) -> dict[str, Any]:
    """Select a model target or describe/revalidate one immutable ranking recipe."""

    try:
        payload = _request_payload(request)
        _validate_context(payload, context)
        settings = _settings(payload)
        phase = payload["phase"]
        if phase == "select_embedding_target":
            selected = _select_embedding_target(payload, settings=settings)
            descriptor = None
        else:
            selected = _ranking_target(payload, settings=settings)
            vector_space = _vector_space(payload, target=selected)
            if phase == "describe_ranking":
                descriptor = _describe_ranking(payload, vector_space=vector_space)
            else:
                descriptor = _revalidate_ranking(payload, vector_space=vector_space)
        return {
            "schema_id": HOST_PROJECTION_PLANNER_RESPONSE_SCHEMA_ID,
            "schema_version": 1,
            "phase": phase,
            "request_digest": require_digest(context.request_digest),
            "planning_key_digest": require_digest(context.planning_key_digest),
            "selected_embedding_target": selected,
            "ranking_descriptor": descriptor,
        }
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def _request_payload(value: Any) -> dict[str, Any]:
    fields = _REQUEST_FIELDS
    if isinstance(value, Mapping) and "retained_vector_space_digest" in value:
        fields = fields | {"retained_vector_space_digest"}
    payload = require_mapping(value, fields=fields)
    retained = payload.get("retained_vector_space_digest")
    if retained is not None:
        require_digest(retained)
    if (
        payload["schema_id"] != HOST_PROJECTION_PLANNER_REQUEST_SCHEMA_ID
        or type(payload["schema_version"]) is not int
        or payload["schema_version"] != 1
        or payload["phase"] not in _PHASES
    ):
        failure()
    require_digest(payload["operation_route_digest"])
    require_digest(payload["maintenance_route_digest"])
    require_generation(payload["generation"])
    require_identifier(payload["source_plugin_id"])
    require_authority_id(payload["source_authority_id"])
    require_identifier(payload["source_corpus_id"])
    require_digest(payload["semantic_facet_set_digest"])
    if payload["provider_id"] != QUERY_PROVIDER_ID:
        failure()
    require_identifier(payload["provider_plugin_id"])
    _text(payload["provider_plugin_version"], maximum=255)
    require_digest(payload["activated_manifest_digest"])
    require_digest(payload["runtime_artifact_revision"])
    require_digest(payload["provider_artifact_digest"])
    require_digest(payload["route_support_digest"])
    _text(payload["settings_revision"], maximum=255)
    require_digest(payload["settings_digest"])
    capabilities = tuple(
        NativeVectorIndexCapability.from_payload(value)
        for value in _sequence(payload["storage_index_capabilities"], maximum=8)
    )
    keys = tuple(value.index_kind_id for value in capabilities)
    if keys != tuple(sorted(set(keys))):
        failure()
    if capabilities:
        if payload["phase"] == "select_embedding_target":
            failure()
        space = parse_vector_space(payload["vector_space"])
        if any(not value.supports(space) for value in capabilities):
            failure()
    return payload


def _validate_context(payload: dict[str, Any], context: Any) -> None:
    route_support = context.route_support
    if not isinstance(route_support, Mapping):
        failure()
    expected = (
        HOST_PROJECTION_PLANNER_FACET_ID,
        payload["phase"],
        payload["provider_id"],
        payload["provider_plugin_id"],
        payload["provider_plugin_version"],
        payload["activated_manifest_digest"],
        payload["runtime_artifact_revision"],
        payload["provider_artifact_digest"],
        payload["route_support_digest"],
        payload.get("retained_vector_space_digest"),
    )
    actual = (
        context.facet_id,
        context.phase,
        context.provider_id,
        context.provider_plugin_id,
        context.provider_plugin_version,
        context.activated_manifest_digest,
        context.runtime_artifact_revision,
        context.provider_artifact_digest,
        context.route_support_digest,
        getattr(context, "retained_vector_space_digest", None),
    )
    if actual != expected or payload["provider_plugin_id"] != PLUGIN_ID:
        failure()
    if dict(route_support) != {
        "authority_kind": "core_local",
        "route_kind": "host_local_projection",
        "query_mode": "authority_query",
        "provider_class": "local_runtime",
        "connection_type_id": None,
        "destination_id": QUERY_PROVIDER_ID,
        "data_egress_class": "local_process",
        "host_vector_space_digests": [],
    }:
        failure()


def _settings(payload: dict[str, Any]) -> dict[str, str]:
    settings = require_mapping(payload["validated_settings"], fields=_SETTINGS_FIELDS)
    target = require_mapping(
        settings["embedding_target"],
        fields=_EMBEDDING_TARGET_SETTING_FIELDS,
    )
    provider_id = require_identifier(target["provider_id"])
    model_id = _text(target["model_id"], maximum=255)
    normalized = {
        "embedding_target": {
            "provider_id": provider_id,
            "model_id": model_id,
        }
    }
    if canonical_digest(normalized) != payload["settings_digest"]:
        failure()
    return normalized["embedding_target"]


def _select_embedding_target(
    payload: dict[str, Any],
    *,
    settings: dict[str, str],
) -> dict[str, Any]:
    _require_null_ranking_fields(payload, allow_candidates=True)
    candidates = _sequence(
        payload["eligible_embedding_targets"],
        maximum=MAX_ELIGIBLE_EMBEDDING_TARGETS,
    )
    if not candidates:
        failure()
    targets = tuple(_embedding_target(item) for item in candidates)
    digests = tuple(canonical_digest(target) for target in targets)
    if digests != tuple(sorted(digests)) or len(set(digests)) != len(digests):
        failure()
    matches = tuple(
        target
        for target in targets
        if target["provider_id"] == settings["provider_id"]
        and target["model_id"] == settings["model_id"]
    )
    if len(matches) != 1:
        failure()
    return matches[0]


def _ranking_target(
    payload: dict[str, Any],
    *,
    settings: dict[str, str],
) -> dict[str, Any]:
    if _sequence(payload["eligible_embedding_targets"], maximum=0):
        failure()
    require_digest(payload["selection_digest"])
    require_digest(payload["embedding_binding_digest"])
    target = _embedding_target(payload["selected_embedding_target"])
    if (
        target["provider_id"] != settings["provider_id"]
        or target["model_id"] != settings["model_id"]
    ):
        failure()
    return target


def _vector_space(
    payload: dict[str, Any],
    *,
    target: dict[str, Any],
) -> ModelEmbeddingVectorSpace:
    try:
        vector_space = parse_vector_space(payload["vector_space"])
    except TypeError, ValueError:
        failure()
    vector = vector_space.payload
    retained = payload.get("retained_vector_space_digest")
    if retained is not None and retained != vector_space.digest:
        failure()
    if (
        vector["provider_id"] != target["provider_id"]
        or vector["provider_plugin_id"] != target["provider_plugin_id"]
        or (
            vector["provider_artifact_digest"] != target["provider_artifact_digest"]
            and retained is None
        )
        or vector["model_id"] != target["model_id"]
        or vector["distance_metric"] != METRIC
        or vector["normalization"] != NORMALIZATION
    ):
        failure()
    return vector_space


def _describe_ranking(
    payload: dict[str, Any],
    *,
    vector_space: ModelEmbeddingVectorSpace,
) -> dict[str, Any]:
    upper_bound = payload["source_item_upper_bound"]
    if (
        type(upper_bound) is not int
        or not 0 <= upper_bound <= EXACT_SCAN_LIMIT
        or payload["expected_ranking_descriptor"] is not None
    ):
        failure()
    # Lexical corpus statistics still require the bounded whole-corpus reader.
    # Native nomination does not silently lift that separate bound.
    candidates = tuple(
        NativeVectorIndexCapability.from_payload(value)
        for value in payload["storage_index_capabilities"]
        if value["algorithm"] in NATIVE_ALGORITHMS
    )
    if len(candidates) > 1:
        failure()
    return ranking_descriptor_for(
        index_generation=payload["generation"],
        vector_space_digest=vector_space.digest,
        dimensions=vector_space.dimensions,
        use_hnsw=False,
        native_index=candidates[0] if candidates and upper_bound > 0 else None,
    )


def _revalidate_ranking(
    payload: dict[str, Any],
    *,
    vector_space: ModelEmbeddingVectorSpace,
) -> dict[str, Any]:
    if payload["source_item_upper_bound"] is not None:
        failure()
    expected = parse_ranking_descriptor(
        payload["expected_ranking_descriptor"], require_current_recipe=False
    )
    if (
        expected.index_generation != payload["generation"]
        or expected.vector_space_digest != vector_space.digest
        or expected.dimensions != vector_space.dimensions
        or expected.algorithm_id
        not in {EXACT_ALGORITHM_ID, HNSW_ALGORITHM_ID, *NATIVE_ALGORITHM_DIGESTS}
    ):
        failure()
    native_index = None
    if expected.algorithm_id in NATIVE_ALGORITHM_DIGESTS:
        candidates = tuple(
            NativeVectorIndexCapability.from_payload(value)
            for value in payload["storage_index_capabilities"]
            if value["algorithm"] in NATIVE_ALGORITHMS
            and NATIVE_ALGORITHMS[value["algorithm"]][0] == expected.algorithm_id
            and value["index_kind_id"] == expected.index_kind_id
            and value["index_kind_digest"] == expected.index_kind_digest
        )
        if len(candidates) != 1:
            failure()
        native_index = candidates[0]
    recomputed = ranking_descriptor_for(
        index_generation=payload["generation"],
        vector_space_digest=vector_space.digest,
        dimensions=vector_space.dimensions,
        use_hnsw=expected.algorithm_id == HNSW_ALGORITHM_ID,
        native_index=native_index,
    )
    # Core distinguishes a proved recipe change from unavailable validation.
    # Only this planner response may differ; storage and query parsing stay exact.
    return recomputed


def _embedding_target(value: Any) -> dict[str, Any]:
    target = require_mapping(value, fields=_TARGET_FIELDS)
    if (
        target["schema_id"] != HOST_PROJECTION_EMBEDDING_TARGET_SCHEMA_ID
        or type(target["schema_version"]) is not int
        or target["schema_version"] != 1
    ):
        failure()
    require_identifier(target["provider_id"])
    require_identifier(target["provider_plugin_id"])
    _text(target["provider_plugin_version"], maximum=255)
    require_digest(target["provider_manifest_digest"])
    require_digest(target["provider_runtime_artifact_revision"])
    require_digest(target["provider_artifact_digest"])
    _text(target["model_id"], maximum=255)
    return target


def _require_null_ranking_fields(
    payload: dict[str, Any],
    *,
    allow_candidates: bool,
) -> None:
    if not allow_candidates or any(
        payload.get(field) is not None
        for field in (
            "selection_digest",
            "selected_embedding_target",
            "embedding_binding_digest",
            "vector_space",
            "source_item_upper_bound",
            "expected_ranking_descriptor",
            "retained_vector_space_digest",
        )
    ):
        failure()


def _sequence(value: Any, *, maximum: int) -> tuple[Any, ...]:
    if (
        not isinstance(value, Sequence)
        or isinstance(value, (str, bytes, bytearray))
        or len(value) > maximum
    ):
        failure()
    return tuple(value)


def _text(value: Any, *, maximum: int) -> str:
    if (
        type(value) is not str
        or not value
        or value != value.strip()
        or len(value.encode("utf-8", errors="strict")) > maximum
    ):
        failure()
    return value


__all__ = ("plan_host_projection",)
