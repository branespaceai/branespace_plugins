"""Dedicated host-local projection maintenance worker.

This callable is a provider-runtime facet, not a generally invocable plugin
capability. Core supplies a sealed canonical batch and one immutable descriptor
authored by this provider's planner, then mediates embedding outside provider
transactions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
    projection_request_digest,
)

from .constants import (
    HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID,
    HOST_PROJECTION_PROVIDER_RECOVERY_OUTCOME_SCHEMA_ID,
    HOST_PROJECTION_WORKER_FACET_ID,
    HOST_PROJECTION_WORKER_REQUEST_SCHEMA_ID,
    PLUGIN_ID,
    QUERY_PROVIDER_ID,
)
from .projection import projection_key_for
from .ranking import (
    BaseGeneration,
    RankingDescriptor,
    TargetGeneration,
    parse_base_generation,
    parse_ranking_descriptor,
    parse_target_generation,
)
from .validation import (
    LocalVectorRelevanceError,
    canonical_digest,
    canonical_json,
    failure,
    normalize_json_value,
    require_authority_id,
    require_digest,
    require_identifier,
    require_mapping,
    require_revision,
    require_uuid,
    stable_facet_key,
    validate_maintenance_items,
    validate_tombstones,
)
from .vectors import parse_vector_space

_COMMON_FIELDS = frozenset(
    {
        "schema_id",
        "schema_version",
        "operation_id",
        "operation_digest",
        "phase",
        "operation_kind",
        "operation_route_digest",
        "maintenance_route_digest",
        "maintenance_authority_scope_digest",
        "source_authority_id",
        "target_authority_id",
        "source_plugin_id",
        "corpus_id",
        "privacy_scope_digest",
        "tenant_scope_digest",
        "authority_binding_digest",
        "provider_runtime_artifact_digest",
        "canonical_corpus_revision",
        "target_generation",
        "target_generation_digest",
        "base_generation",
        "base_generation_digest",
        "ranking_descriptor",
    }
)
_FIELDS_BY_PHASE_AND_OPERATION = {
    ("execute", "seed"): _COMMON_FIELDS,
    ("execute", "apply"): _COMMON_FIELDS
    | frozenset(
        {
            "batch_digest",
            "indexed_through_revision",
            "items",
            "tombstones",
        }
    ),
    ("execute", "finalize"): _COMMON_FIELDS,
    ("recover_receipt", "apply"): _COMMON_FIELDS
    | frozenset({"batch_digest", "indexed_through_revision"}),
    ("recover_receipt", "seed"): _COMMON_FIELDS,
    ("recover_receipt", "finalize"): _COMMON_FIELDS,
    ("abandon_generation", "apply"): _COMMON_FIELDS | {"batch_digest", "indexed_through_revision"},
    ("abandon_generation", "seed"): _COMMON_FIELDS,
    ("abandon_generation", "finalize"): _COMMON_FIELDS,
}
_RECEIPT_FIELDS = frozenset(
    {
        "schema_id",
        "schema_version",
        "operation_id",
        "operation_kind",
        "batch_digest",
        "target_generation",
        "target_generation_digest",
        "canonical_corpus_revision",
        "indexed_through_revision",
        "coverage",
        "readiness",
        "ranking_descriptor",
    }
)
_RECOVERY_OUTCOME_FIELDS = frozenset(
    {
        "schema_id",
        "schema_version",
        "outcome",
        "operation_state",
        "recovery_request_digest",
        "operation_digest",
        "operation_route_digest",
        "maintenance_route_digest",
        "target_generation_digest",
        "ranking_descriptor_digest",
    }
)


@dataclass(frozen=True, slots=True)
class _VectorSpace:
    digest: str
    payload: str
    dimensions: int


@dataclass(frozen=True, slots=True)
class _MaintenanceRequest:
    payload: dict[str, Any]
    request_digest: str
    operation_id: str
    operation_digest: str
    phase: str
    operation_kind: str
    operation_route_digest: str
    maintenance_route_digest: str
    maintenance_authority_scope_digest: str
    source_authority_id: str
    target_authority_id: str
    source_plugin_id: str
    corpus_id: str
    privacy_scope_digest: str
    tenant_scope_digest: str
    authority_binding_digest: str
    provider_runtime_artifact_digest: str
    projection_key: str
    canonical_corpus_revision: int
    target_generation: TargetGeneration
    base_generation: BaseGeneration | None
    ranking: RankingDescriptor
    base_generation_handoff: dict[str, str] | None = None
    batch_digest: str | None = None
    indexed_through_revision: int | None = None
    items: tuple[dict[str, Any], ...] = ()
    tombstones: tuple[dict[str, Any], ...] = ()


def _context_vector_space(context: Any, *, ranking: RankingDescriptor) -> _VectorSpace:
    try:
        raw = context.vector_space
        parsed = parse_vector_space(raw.payload)
        payload = canonical_json(normalize_json_value(parsed.payload))
        if parsed.digest != ranking.vector_space_digest or parsed.dimensions != ranking.dimensions:
            failure()
        return _VectorSpace(
            digest=parsed.digest,
            payload=payload,
            dimensions=parsed.dimensions,
        )
    except LocalVectorRelevanceError:
        raise
    except AttributeError, TypeError, ValueError:
        failure()


def _parse_request(request: Any) -> _MaintenanceRequest:
    try:
        raw = normalize_json_value(request.payload)
    except AttributeError:
        failure()
    phase = raw.get("phase")
    operation_kind = raw.get("operation_kind")
    fields = _FIELDS_BY_PHASE_AND_OPERATION.get((phase, operation_kind))
    if fields is None:
        failure()
    if "base_generation_handoff" in raw:
        fields = fields | {"base_generation_handoff"}
    payload = require_mapping(raw, fields=fields)
    if (
        payload["schema_id"] != HOST_PROJECTION_WORKER_REQUEST_SCHEMA_ID
        or payload["schema_version"] != 1
        or type(payload["schema_version"]) is not int
    ):
        failure()
    operation_id = require_uuid(payload["operation_id"])
    operation_digest = require_digest(payload["operation_digest"])
    operation_route_digest = require_digest(payload["operation_route_digest"])
    maintenance_route_digest = require_digest(payload["maintenance_route_digest"])
    maintenance_authority_scope_digest = require_digest(
        payload["maintenance_authority_scope_digest"]
    )
    source_authority_id = require_authority_id(payload["source_authority_id"])
    target_authority_id = require_authority_id(payload["target_authority_id"])
    source_plugin_id = require_identifier(payload["source_plugin_id"])
    if target_authority_id.split("/", 1)[0] != source_plugin_id:
        failure()
    corpus_id = require_identifier(payload["corpus_id"])
    privacy_scope_digest = require_digest(payload["privacy_scope_digest"])
    tenant_scope_digest = require_digest(payload["tenant_scope_digest"])
    authority_binding_digest = require_digest(payload["authority_binding_digest"])
    provider_runtime_artifact_digest = require_digest(payload["provider_runtime_artifact_digest"])
    projection_key = projection_key_for(
        provider_id=QUERY_PROVIDER_ID,
        target_authority_id=target_authority_id,
        source_plugin_id=source_plugin_id,
        corpus_id=corpus_id,
        privacy_scope_digest=privacy_scope_digest,
        tenant_scope_digest=tenant_scope_digest,
    )
    canonical_revision = require_revision(payload["canonical_corpus_revision"])
    ranking = parse_ranking_descriptor(payload["ranking_descriptor"])
    base_generation = parse_base_generation(
        payload["base_generation"],
        expected_digest=payload["base_generation_digest"],
    )
    handoff = _base_generation_handoff(
        payload.get("base_generation_handoff"), operation_kind=operation_kind, base=base_generation
    )
    target_generation = parse_target_generation(
        payload["target_generation"],
        expected_digest=payload["target_generation_digest"],
        ranking=ranking,
        base_generation_digest=(None if base_generation is None else base_generation.digest),
    )
    if target_generation.maintenance_route_digest != maintenance_route_digest:
        failure()
    # A successor seeds once. Its later apply/finalize operations retain the
    # same non-null lineage coordinate; a first generation has no seed phase.
    if operation_kind == "seed" and base_generation is None:
        failure()
    items: tuple[dict[str, Any], ...] = ()
    tombstones: tuple[dict[str, Any], ...] = ()
    batch_digest = None
    indexed_through = None
    if operation_kind == "apply":
        batch_digest = require_digest(payload["batch_digest"])
        indexed_through = require_revision(payload["indexed_through_revision"])
        if indexed_through > canonical_revision:
            failure()
        if phase == "execute":
            items = validate_maintenance_items(
                payload["items"],
                authority_id=target_authority_id,
                source_plugin_id=source_plugin_id,
            )
            tombstones = validate_tombstones(
                payload["tombstones"],
                authority_id=target_authority_id,
                source_plugin_id=source_plugin_id,
            )
            item_keys = {stable_facet_key(item["target"], item["facet"]) for item in items}
            tombstone_keys = {
                stable_facet_key(item["target"], item["facet"]) for item in tombstones
            }
            if item_keys & tombstone_keys:
                failure()
    return _MaintenanceRequest(
        payload=payload,
        request_digest=projection_request_digest(payload),
        operation_id=operation_id,
        operation_digest=operation_digest,
        phase=phase,
        operation_kind=operation_kind,
        operation_route_digest=operation_route_digest,
        maintenance_route_digest=maintenance_route_digest,
        maintenance_authority_scope_digest=maintenance_authority_scope_digest,
        source_authority_id=source_authority_id,
        target_authority_id=target_authority_id,
        source_plugin_id=source_plugin_id,
        corpus_id=corpus_id,
        privacy_scope_digest=privacy_scope_digest,
        tenant_scope_digest=tenant_scope_digest,
        authority_binding_digest=authority_binding_digest,
        provider_runtime_artifact_digest=provider_runtime_artifact_digest,
        projection_key=projection_key,
        canonical_corpus_revision=canonical_revision,
        target_generation=target_generation,
        base_generation=base_generation,
        ranking=ranking,
        base_generation_handoff=handoff,
        batch_digest=batch_digest,
        indexed_through_revision=indexed_through,
        items=items,
        tombstones=tombstones,
    )


def _base_generation_handoff(value, *, operation_kind, base):
    if value is None:
        return None
    if operation_kind != "seed" or base is None:
        failure()
    handoff = require_mapping(
        value,
        fields=frozenset(
            {
                "base_generation_digest",
                "authority_binding_digest",
                "privacy_scope_digest",
                "tenant_scope_digest",
                "provider_runtime_artifact_digest",
            }
        ),
    )
    for digest in handoff.values():
        require_digest(digest)
    if handoff["base_generation_digest"] != base.digest:
        failure()
    return handoff


def _validate_context_binding(request: _MaintenanceRequest, context: Any) -> None:
    try:
        binding = context.operation_binding_context
        expected_common = (
            request.operation_id,
            request.operation_digest,
            request.operation_kind,
            request.operation_route_digest,
            request.maintenance_route_digest,
            request.maintenance_authority_scope_digest,
            request.source_authority_id,
            request.target_authority_id,
            request.corpus_id,
            request.source_plugin_id,
            request.privacy_scope_digest,
            request.tenant_scope_digest,
            request.authority_binding_digest,
            request.provider_runtime_artifact_digest,
            QUERY_PROVIDER_ID,
            PLUGIN_ID,
            HOST_PROJECTION_WORKER_FACET_ID,
            request.target_generation.digest,
            None if request.base_generation is None else request.base_generation.digest,
            request.canonical_corpus_revision,
        )
        actual_common = (
            binding.operation_id,
            binding.operation_digest,
            binding.operation_kind,
            binding.operation_route_digest,
            binding.maintenance_route_digest,
            binding.maintenance_authority_scope_digest,
            binding.source_authority_id,
            binding.target_authority_id,
            binding.source_corpus_id,
            binding.source_plugin_id,
            binding.privacy_scope_digest,
            binding.tenant_scope_digest,
            binding.authority_binding_digest,
            binding.provider_runtime_artifact_digest,
            binding.provider_id,
            binding.provider_plugin_id,
            binding.worker_facet_id,
            binding.target_generation_digest,
            binding.base_generation_digest,
            binding.target_corpus_revision,
        )
        raw_binding_base = binding.base_generation
        binding_base = (
            None
            if raw_binding_base is None
            else dict(
                raw_binding_base.payload
                if hasattr(raw_binding_base, "payload")
                else raw_binding_base
            )
        )
        request_base = None if request.base_generation is None else request.base_generation.payload
        if (
            actual_common != expected_common
            or binding_base != request_base
            or binding.batch_digest != request.batch_digest
            or normalize_json_value(getattr(binding, "base_generation_handoff", None))
            != request.base_generation_handoff
        ):
            failure()
        if request.operation_kind == "seed":
            if (
                request.base_generation is None
                or binding.from_revision != 0
                or binding.through_revision != request.base_generation.indexed_through_revision
            ):
                failure()
        elif request.operation_kind == "apply":
            if binding.through_revision != request.indexed_through_revision:
                failure()
        elif binding.through_revision != request.canonical_corpus_revision:
            failure()
    except LocalVectorRelevanceError:
        raise
    except AttributeError, TypeError, ValueError:
        failure()


def _provider_receipt(
    *,
    request: _MaintenanceRequest,
    readiness: str,
    coverage: str,
    indexed_through_revision: int,
) -> dict[str, Any]:
    return {
        "schema_id": HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID,
        "schema_version": 1,
        "operation_id": request.operation_id,
        "operation_kind": request.operation_kind,
        "batch_digest": request.batch_digest,
        "target_generation": dict(request.target_generation.payload),
        "target_generation_digest": request.target_generation.digest,
        "canonical_corpus_revision": request.canonical_corpus_revision,
        "indexed_through_revision": indexed_through_revision,
        "coverage": coverage,
        "readiness": readiness,
        "ranking_descriptor": dict(request.ranking.payload),
    }


def _provider_recovery_outcome(
    request: _MaintenanceRequest,
    *,
    outcome: str,
    operation_state: str,
) -> dict[str, Any]:
    if (outcome, operation_state) not in {
        ("not_committed", "aborted"),
        ("outcome_unknown", "effect_unresolved"),
    }:
        failure()
    return {
        "schema_id": HOST_PROJECTION_PROVIDER_RECOVERY_OUTCOME_SCHEMA_ID,
        "schema_version": 1,
        "outcome": outcome,
        "operation_state": operation_state,
        "recovery_request_digest": request.request_digest,
        "operation_digest": request.operation_digest,
        "operation_route_digest": request.operation_route_digest,
        "maintenance_route_digest": request.maintenance_route_digest,
        "target_generation_digest": request.target_generation.digest,
        "ranking_descriptor_digest": canonical_digest(request.ranking.payload),
    }


def _validate_provider_recovery_outcome(
    value: Any,
    *,
    request: _MaintenanceRequest,
) -> dict[str, Any]:
    outcome = require_mapping(value, fields=_RECOVERY_OUTCOME_FIELDS)
    pair = (outcome["outcome"], outcome["operation_state"])
    if pair not in {
        ("not_committed", "aborted"),
        ("outcome_unknown", "effect_unresolved"),
    } or outcome != _provider_recovery_outcome(
        request,
        outcome=pair[0],
        operation_state=pair[1],
    ):
        failure()
    return outcome


def _validate_provider_receipt(
    value: Any,
    *,
    request: _MaintenanceRequest,
) -> dict[str, Any]:
    receipt = require_mapping(value, fields=_RECEIPT_FIELDS)
    if (
        receipt["schema_id"] != HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID
        or receipt["schema_version"] != 1
        or type(receipt["schema_version"]) is not int
        or receipt["operation_id"] != request.operation_id
        or receipt["operation_kind"] != request.operation_kind
        or receipt["batch_digest"] != request.batch_digest
        or receipt["target_generation"] != request.target_generation.payload
        or receipt["target_generation_digest"] != request.target_generation.digest
        or receipt["canonical_corpus_revision"] != request.canonical_corpus_revision
        or receipt["ranking_descriptor"] != request.ranking.payload
    ):
        failure()
    indexed_through = require_revision(receipt["indexed_through_revision"])
    if indexed_through > request.canonical_corpus_revision:
        failure()
    if request.operation_kind == "apply" and indexed_through != request.indexed_through_revision:
        failure()
    if (
        request.operation_kind == "finalize"
        and indexed_through != request.canonical_corpus_revision
    ):
        failure()
    if request.operation_kind != "finalize" and receipt["coverage"] != (
        "complete" if indexed_through == request.canonical_corpus_revision else "lagging"
    ):
        failure()
    if request.operation_kind == "seed" and (
        request.base_generation is None
        or indexed_through != request.base_generation.indexed_through_revision
    ):
        failure()
    outcome = (request.operation_kind, receipt["readiness"], receipt["coverage"])
    allowed = {
        ("seed", "indexing", "lagging"),
        ("seed", "indexing", "complete"),
        ("apply", "indexing", "lagging"),
        ("apply", "indexing", "complete"),
        ("finalize", "ready", "complete"),
        ("finalize", "unavailable", "partial"),
    }
    if outcome not in allowed:
        failure()
    return receipt
