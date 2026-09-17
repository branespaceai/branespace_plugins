"""Dedicated host-local projection maintenance worker.

This callable is a provider-runtime facet, not a generally invocable plugin
capability. Core supplies a sealed canonical batch and one immutable descriptor
authored by this provider's planner, then mediates embedding outside provider
transactions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingVectorSpace

from .accelerator import accelerator_available
from .compaction import materialize_inherited_state, require_seed_reservation
from .constants import (
    EXACT_INDEX_KIND_ID,
    EXACT_SCAN_LIMIT,
    HNSW_INDEX_KIND_ID,
    HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID,
    HOST_PROJECTION_PROVIDER_RECOVERY_OUTCOME_SCHEMA_ID,
    HOST_PROJECTION_WORKER_FACET_ID,
    HOST_PROJECTION_WORKER_REQUEST_SCHEMA_ID,
    KEY_PAGE_SIZE,
    MAX_COW_SCANNED_ROWS,
    MAX_GENERATION_CHAIN_DEPTH,
    MAX_INDEX_ITEMS,
    MUTATION_DOCUMENT_CHUNK_SIZE,
    MUTATION_TOMBSTONE_CHUNK_SIZE,
    PLUGIN_ID,
    QUERY_PROVIDER_ID,
)
from .ranking import (
    BaseGeneration,
    RankingDescriptor,
    TargetGeneration,
    parse_base_generation,
    parse_ranking_descriptor,
    parse_target_generation,
)
from .store import (
    Generation,
    apply_mutation_chunk,
    complete_apply_batch,
    complete_operation,
    document_stable_key,
    ensure_building_generation,
    finalize_generation,
    load_document_key_page,
    load_generation,
    load_ready_generation_chain,
    load_tombstone_key_page,
    mark_embedding_dispatched,
    projection_key_for,
    recover_detached_operation_result,
    recover_operation_result,
    reserve_operation,
    retire_superseded_building_generation,
    validate_ready_base_generation,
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
from .vectors import EmbeddingBatch, parse_embedding_response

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
    batch_digest: str | None = None
    indexed_through_revision: int | None = None
    items: tuple[dict[str, Any], ...] = ()
    tombstones: tuple[dict[str, Any], ...] = ()


def maintain_host_projection(request: Any, context: Any) -> dict[str, Any]:
    parsed = _parse_request(request)
    _validate_context_binding(parsed, context)
    if parsed.phase == "recover_receipt":
        return _recover_receipt(parsed, context)
    vector_space = _context_vector_space(context, ranking=parsed.ranking)
    if parsed.operation_kind == "seed":
        return _seed(parsed, context, vector_space)
    replay = _reserve(parsed, context, vector_space)
    if replay is not None:
        return replay
    if parsed.operation_kind == "apply":
        return _apply(parsed, context, vector_space)
    return _finalize(parsed, context)


def _seed(
    request: _MaintenanceRequest,
    context: Any,
    vector_space: _VectorSpace,
) -> dict[str, Any]:
    base_coordinate = request.base_generation
    if base_coordinate is None:
        failure()
    if (
        base_coordinate.maintenance_route_digest != request.maintenance_route_digest
        or base_coordinate.projection_space_digest
        != request.target_generation.projection_space_digest
        or base_coordinate.generation >= request.target_generation.generation
        or base_coordinate.indexed_through_revision > request.canonical_corpus_revision
    ):
        failure()
    coverage = (
        "complete"
        if base_coordinate.indexed_through_revision == request.canonical_corpus_revision
        else "lagging"
    )
    receipt = _provider_receipt(
        request=request,
        readiness="indexing",
        coverage=coverage,
        indexed_through_revision=base_coordinate.indexed_through_revision,
    )
    ancestors = _load_ready_ancestors(request, context, for_seed=True)
    if not ancestors or ancestors[-1].index_generation != base_coordinate.generation:
        failure()
    try:

        def work(database: Any) -> dict[str, Any] | None:
            current = load_generation(
                database,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
            )
            if current is None:
                retire_superseded_building_generation(
                    database,
                    provider_id=QUERY_PROVIDER_ID,
                    source_authority_id=request.source_authority_id,
                    source_plugin_id=request.source_plugin_id,
                    corpus_id=request.corpus_id,
                    index_generation=request.target_generation.generation,
                )
                validated_base = validate_ready_base_generation(
                    database,
                    projection_key=request.projection_key,
                    provider_id=QUERY_PROVIDER_ID,
                    corpus_id=request.corpus_id,
                    source_authority_id=request.source_authority_id,
                    target_authority_id=request.target_authority_id,
                    source_plugin_id=request.source_plugin_id,
                    privacy_scope_digest=request.privacy_scope_digest,
                    tenant_scope_digest=request.tenant_scope_digest,
                    authority_binding_digest=request.authority_binding_digest,
                    provider_runtime_artifact_digest=(request.provider_runtime_artifact_digest),
                    base_generation=base_coordinate,
                )
                if validated_base != ancestors[-1]:
                    failure()
                current = ensure_building_generation(
                    database,
                    projection_key=request.projection_key,
                    provider_id=QUERY_PROVIDER_ID,
                    corpus_id=request.corpus_id,
                    index_generation=request.target_generation.generation,
                    source_authority_id=request.source_authority_id,
                    target_authority_id=request.target_authority_id,
                    source_plugin_id=request.source_plugin_id,
                    privacy_scope_digest=request.privacy_scope_digest,
                    tenant_scope_digest=request.tenant_scope_digest,
                    authority_binding_digest=request.authority_binding_digest,
                    provider_runtime_artifact_digest=(request.provider_runtime_artifact_digest),
                    target_corpus_revision=request.canonical_corpus_revision,
                    target_generation=request.target_generation,
                    ranking=request.ranking,
                    vector_space_payload=vector_space.payload,
                    operation_id=request.operation_id,
                    base_generation=base_coordinate,
                    initial_indexed_through_revision=(base_coordinate.indexed_through_revision),
                )
            if (
                not _generation_matches_request(current, request)
                or current.created_operation_id != request.operation_id
            ):
                failure()
            replay = reserve_operation(
                database,
                operation_id=request.operation_id,
                operation_digest=request.operation_digest,
                request_digest=request.request_digest,
                operation_kind=request.operation_kind,
                batch_digest=None,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
            )
            if replay is not None:
                return _validate_provider_receipt(replay, request=request)
            return None

        replay = context.provider_database.with_transaction(work)
        if replay is not None:
            return replay
        materialized = len(ancestors) >= MAX_GENERATION_CHAIN_DEPTH // 2
        if materialized:
            materialize_inherited_state(
                context.provider_database,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
                operation_id=request.operation_id,
                ancestor_generations=tuple(item.index_generation for item in ancestors),
            )

        def finish(database: Any) -> dict[str, Any]:
            require_seed_reservation(
                database,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
                operation_id=request.operation_id,
            )
            if materialized:
                changed = database.execute(
                    "UPDATE relevance_local_vector_generations "
                    "SET inherited_state_materialized=1 "
                    "WHERE projection_key=? AND index_generation=? AND state='building'",
                    (request.projection_key, request.target_generation.generation),
                )
                if changed != 1:
                    failure()
            complete_operation(
                database,
                operation_id=request.operation_id,
                operation_digest=request.operation_digest,
                request_digest=request.request_digest,
                operation_kind=request.operation_kind,
                batch_digest=None,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
                response=receipt,
            )
            return receipt

        return context.provider_database.with_transaction(finish)
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def _recover_receipt(request: _MaintenanceRequest, context: Any) -> dict[str, Any]:
    not_committed_outcome = _provider_recovery_outcome(
        request,
        outcome="not_committed",
        operation_state="aborted",
    )
    outcome_unknown = _provider_recovery_outcome(
        request,
        outcome="outcome_unknown",
        operation_state="effect_unresolved",
    )
    try:

        def work(database: Any) -> dict[str, Any]:
            generation = load_generation(
                database,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
            )
            if generation is None:
                return recover_detached_operation_result(
                    database,
                    operation_id=request.operation_id,
                    operation_digest=request.operation_digest,
                    recovery_request_digest=request.request_digest,
                    operation_kind=request.operation_kind,
                    batch_digest=request.batch_digest,
                    projection_key=request.projection_key,
                    index_generation=request.target_generation.generation,
                    not_committed_outcome=not_committed_outcome,
                )
            if generation.state not in {
                "building",
                "ready",
                "abandoned",
            } or not _generation_coordinates_match(generation, request):
                failure()
            return recover_operation_result(
                database,
                operation_id=request.operation_id,
                operation_digest=request.operation_digest,
                operation_kind=request.operation_kind,
                batch_digest=request.batch_digest,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
                not_committed_outcome=not_committed_outcome,
                outcome_unknown=outcome_unknown,
            )

        result = context.provider_database.with_transaction(work)
        if result.get("schema_id") == HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID:
            return _validate_provider_receipt(result, request=request)
        return _validate_provider_recovery_outcome(result, request=request)
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def _apply(
    request: _MaintenanceRequest,
    context: Any,
    vector_space: _VectorSpace,
) -> dict[str, Any]:
    ancestors = _load_ready_ancestors(request, context)
    ancestor_generations = tuple(item.index_generation for item in ancestors)
    embedding: EmbeddingBatch | None = None
    if request.items:
        # No provider-private transaction spans the separately authorized model call.
        _mark_embedding_dispatched(request, context)
        response = context.embed_documents(
            text_inputs=tuple(item["document_text"] for item in request.items)
        )
        embedding = parse_embedding_response(response, expected_count=len(request.items))
        if (
            embedding.vector_space_digest != vector_space.digest
            or embedding.vector_space_payload != vector_space.payload
            or embedding.dimensions != vector_space.dimensions
        ):
            failure()
    encoded_vectors = () if embedding is None else embedding.encoded_vectors
    indexed_through = request.indexed_through_revision
    if indexed_through is None or request.batch_digest is None:
        failure()
    coverage = "complete" if indexed_through == request.canonical_corpus_revision else "lagging"
    receipt = _provider_receipt(
        request=request,
        readiness="indexing",
        coverage=coverage,
        indexed_through_revision=indexed_through,
    )
    try:
        for offset in range(0, len(request.tombstones), MUTATION_TOMBSTONE_CHUNK_SIZE):
            _apply_mutation(
                request,
                context,
                indexed_through=indexed_through,
                items=(),
                encoded_vectors=(),
                tombstones=request.tombstones[offset : offset + MUTATION_TOMBSTONE_CHUNK_SIZE],
                ancestor_generations=ancestor_generations,
            )
        for offset in range(0, len(request.items), MUTATION_DOCUMENT_CHUNK_SIZE):
            _apply_mutation(
                request,
                context,
                indexed_through=indexed_through,
                items=request.items[offset : offset + MUTATION_DOCUMENT_CHUNK_SIZE],
                encoded_vectors=encoded_vectors[offset : offset + MUTATION_DOCUMENT_CHUNK_SIZE],
                tombstones=(),
                ancestor_generations=ancestor_generations,
            )
        context.provider_database.with_transaction(
            lambda database: complete_apply_batch(
                database,
                operation_id=request.operation_id,
                operation_digest=request.operation_digest,
                request_digest=request.request_digest,
                batch_digest=request.batch_digest,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
                indexed_through_revision=indexed_through,
                response=receipt,
                ancestor_generations=ancestor_generations,
            )
        )
        return receipt
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def _apply_mutation(
    request: _MaintenanceRequest,
    context: Any,
    *,
    indexed_through: int,
    items: tuple[dict[str, Any], ...],
    encoded_vectors: tuple[bytes, ...],
    tombstones: tuple[dict[str, Any], ...],
    ancestor_generations: tuple[int, ...],
) -> None:
    batch_digest = request.batch_digest
    if batch_digest is None:
        failure()
    context.provider_database.with_transaction(
        lambda database: apply_mutation_chunk(
            database,
            operation_id=request.operation_id,
            operation_digest=request.operation_digest,
            request_digest=request.request_digest,
            batch_digest=batch_digest,
            projection_key=request.projection_key,
            index_generation=request.target_generation.generation,
            indexed_through_revision=indexed_through,
            items=items,
            encoded_vectors=encoded_vectors,
            tombstones=tombstones,
            ancestor_generations=ancestor_generations,
        )
    )


def _mark_embedding_dispatched(request: _MaintenanceRequest, context: Any) -> None:
    if request.operation_kind != "apply" or request.batch_digest is None or not request.items:
        failure()
    try:
        context.provider_database.with_transaction(
            lambda database: mark_embedding_dispatched(
                database,
                operation_id=request.operation_id,
                operation_digest=request.operation_digest,
                request_digest=request.request_digest,
                batch_digest=request.batch_digest,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
            )
        )
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def _finalize(request: _MaintenanceRequest, context: Any) -> dict[str, Any]:
    count = _logical_document_count(request, context)
    try:

        def work(database: Any) -> dict[str, Any]:
            generation = load_generation(
                database,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
            )
            if not _generation_matches_request(generation, request):
                failure()
            if generation.indexed_through_revision != request.canonical_corpus_revision:
                failure()
            is_unavailable = (
                count is None
                or count > MAX_INDEX_ITEMS
                or (
                    request.ranking.index_kind_id == EXACT_INDEX_KIND_ID
                    and count > EXACT_SCAN_LIMIT
                )
            ) or (
                request.ranking.index_kind_id == HNSW_INDEX_KIND_ID
                and not accelerator_available(dimensions=request.ranking.dimensions)
            )
            if is_unavailable:
                receipt = _provider_receipt(
                    request=request,
                    readiness="unavailable",
                    coverage="partial",
                    indexed_through_revision=generation.indexed_through_revision,
                )
                complete_operation(
                    database,
                    operation_id=request.operation_id,
                    operation_digest=request.operation_digest,
                    request_digest=request.request_digest,
                    operation_kind=request.operation_kind,
                    batch_digest=request.batch_digest,
                    projection_key=request.projection_key,
                    index_generation=request.target_generation.generation,
                    response=receipt,
                )
                return receipt
            receipt = _provider_receipt(
                request=request,
                readiness="ready",
                coverage="complete",
                indexed_through_revision=generation.indexed_through_revision,
            )
            finalize_generation(
                database,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
            )
            complete_operation(
                database,
                operation_id=request.operation_id,
                operation_digest=request.operation_digest,
                request_digest=request.request_digest,
                operation_kind=request.operation_kind,
                batch_digest=request.batch_digest,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
                response=receipt,
            )
            return receipt

        return context.provider_database.with_transaction(work)
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def _reserve(
    request: _MaintenanceRequest,
    context: Any,
    vector_space: _VectorSpace,
) -> dict[str, Any] | None:
    try:

        def work(database: Any) -> dict[str, Any] | None:
            generation = load_generation(
                database,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
            )
            if generation is None:
                if request.base_generation is not None:
                    failure()
                retire_superseded_building_generation(
                    database,
                    provider_id=QUERY_PROVIDER_ID,
                    source_authority_id=request.source_authority_id,
                    source_plugin_id=request.source_plugin_id,
                    corpus_id=request.corpus_id,
                    index_generation=request.target_generation.generation,
                )
                generation = ensure_building_generation(
                    database,
                    projection_key=request.projection_key,
                    provider_id=QUERY_PROVIDER_ID,
                    corpus_id=request.corpus_id,
                    index_generation=request.target_generation.generation,
                    source_authority_id=request.source_authority_id,
                    target_authority_id=request.target_authority_id,
                    source_plugin_id=request.source_plugin_id,
                    privacy_scope_digest=request.privacy_scope_digest,
                    tenant_scope_digest=request.tenant_scope_digest,
                    authority_binding_digest=request.authority_binding_digest,
                    provider_runtime_artifact_digest=(request.provider_runtime_artifact_digest),
                    target_corpus_revision=request.canonical_corpus_revision,
                    target_generation=request.target_generation,
                    ranking=request.ranking,
                    vector_space_payload=vector_space.payload,
                    operation_id=request.operation_id,
                )
            if not _generation_matches_request(generation, request):
                failure()
            replay = reserve_operation(
                database,
                operation_id=request.operation_id,
                operation_digest=request.operation_digest,
                request_digest=request.request_digest,
                operation_kind=request.operation_kind,
                batch_digest=request.batch_digest,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
            )
            if replay is not None:
                return replay
            return None

        return context.provider_database.with_transaction(work)
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def _load_ready_ancestors(
    request: _MaintenanceRequest,
    context: Any,
    *,
    for_seed: bool = False,
) -> tuple[Generation, ...]:
    try:
        if not for_seed and request.base_generation is not None:
            leaf = context.provider_database.with_transaction(
                lambda database: load_generation(
                    database,
                    projection_key=request.projection_key,
                    index_generation=request.target_generation.generation,
                )
            )
            if leaf is not None and leaf.inherited_state_materialized:
                if not _generation_matches_request(leaf, request):
                    failure()
                return ()
        return load_ready_generation_chain(
            context.provider_database,
            projection_key=request.projection_key,
            provider_id=QUERY_PROVIDER_ID,
            corpus_id=request.corpus_id,
            source_authority_id=request.source_authority_id,
            target_authority_id=request.target_authority_id,
            source_plugin_id=request.source_plugin_id,
            privacy_scope_digest=request.privacy_scope_digest,
            tenant_scope_digest=request.tenant_scope_digest,
            authority_binding_digest=request.authority_binding_digest,
            provider_runtime_artifact_digest=request.provider_runtime_artifact_digest,
            base_generation=request.base_generation,
            maintenance_route_digest=request.maintenance_route_digest,
            projection_space_digest=request.target_generation.projection_space_digest,
        )
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def _logical_document_count(
    request: _MaintenanceRequest,
    context: Any,
) -> int | None:
    try:
        leaf = context.provider_database.with_transaction(
            lambda database: _load_building_leaf(database, request=request)
        )
        chain = (*_load_ready_ancestors(request, context), leaf)
        current: dict[tuple[str, ...], tuple[str, ...]] = {}
        scanned = 0
        for generation in chain:
            generation_tombstones: set[tuple[str, ...]] = set()
            after_tombstone: tuple[str, ...] | None = None
            while True:
                tombstones = _load_tombstone_keys(
                    context,
                    generation=generation,
                    after_key=after_tombstone,
                )
                scanned += len(tombstones)
                if scanned > MAX_COW_SCANNED_ROWS:
                    return None
                for stable_key in tombstones:
                    if stable_key in generation_tombstones:
                        failure()
                    generation_tombstones.add(stable_key)
                    current.pop(stable_key, None)
                if len(tombstones) < KEY_PAGE_SIZE:
                    break
                after_tombstone = tombstones[-1]

            generation_documents: dict[tuple[str, ...], tuple[str, ...]] = {}
            after_document: tuple[str, ...] | None = None
            while True:
                documents = _load_document_keys(
                    context,
                    generation=generation,
                    after_key=after_document,
                )
                scanned += len(documents)
                if scanned > MAX_COW_SCANNED_ROWS:
                    return None
                for document_key in documents:
                    stable_key = document_stable_key(document_key)
                    existing = generation_documents.get(stable_key)
                    if (
                        existing is not None and existing != document_key
                    ) or stable_key in generation_tombstones:
                        failure()
                    generation_documents[stable_key] = document_key
                    current[stable_key] = document_key
                if len(documents) < KEY_PAGE_SIZE:
                    break
                after_document = documents[-1]

        context.provider_database.with_transaction(
            lambda database: _load_generation_page(
                database,
                expected=leaf,
                loader=lambda: None,
            )
        )
        return len(current)
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def _load_building_leaf(database: Any, *, request: _MaintenanceRequest) -> Generation:
    generation = load_generation(
        database,
        projection_key=request.projection_key,
        index_generation=request.target_generation.generation,
    )
    if not _generation_matches_request(generation, request):
        failure()
    return generation


def _load_generation_page(
    database: Any,
    *,
    expected: Generation,
    loader: Any,
) -> Any:
    current = load_generation(
        database,
        projection_key=expected.projection_key,
        index_generation=expected.index_generation,
    )
    if current != expected:
        failure()
    return loader()


def _load_tombstone_keys(
    context: Any,
    *,
    generation: Generation,
    after_key: tuple[str, ...] | None,
) -> tuple[tuple[str, ...], ...]:
    def work(database: Any) -> tuple[tuple[str, ...], ...]:
        return _load_generation_page(
            database,
            expected=generation,
            loader=lambda: load_tombstone_key_page(
                database,
                projection_key=generation.projection_key,
                index_generation=generation.index_generation,
                target_authority_id=generation.target_authority_id,
                after_key=after_key,
            ),
        )

    return context.provider_database.with_transaction(work)


def _load_document_keys(
    context: Any,
    *,
    generation: Generation,
    after_key: tuple[str, ...] | None,
) -> tuple[tuple[str, ...], ...]:
    def work(database: Any) -> tuple[tuple[str, ...], ...]:
        return _load_generation_page(
            database,
            expected=generation,
            loader=lambda: load_document_key_page(
                database,
                projection_key=generation.projection_key,
                index_generation=generation.index_generation,
                target_authority_id=generation.target_authority_id,
                after_key=after_key,
            ),
        )

    return context.provider_database.with_transaction(work)


def _generation_matches_request(
    generation: Generation | None,
    request: _MaintenanceRequest,
) -> bool:
    return (
        generation is not None
        and generation.state == "building"
        and _generation_coordinates_match(generation, request)
    )


def _generation_coordinates_match(
    generation: Generation,
    request: _MaintenanceRequest,
) -> bool:
    ranking = request.ranking
    target = request.target_generation
    return (
        generation.projection_key == request.projection_key
        and generation.provider_id == QUERY_PROVIDER_ID
        and generation.corpus_id == request.corpus_id
        and generation.index_generation == target.generation
        and generation.source_authority_id == request.source_authority_id
        and generation.target_authority_id == request.target_authority_id
        and generation.source_plugin_id == request.source_plugin_id
        and generation.privacy_scope_digest == request.privacy_scope_digest
        and generation.tenant_scope_digest == request.tenant_scope_digest
        and generation.authority_binding_digest == request.authority_binding_digest
        and generation.provider_runtime_artifact_digest == request.provider_runtime_artifact_digest
        and generation.target_corpus_revision == request.canonical_corpus_revision
        and generation.maintenance_route_digest == request.maintenance_route_digest
        and generation.target_generation_digest == target.digest
        and generation.projection_space_digest == target.projection_space_digest
        and generation.base_generation_payload
        == (
            None
            if request.base_generation is None
            else canonical_json(request.base_generation.payload)
        )
        and generation.base_generation_digest
        == (None if request.base_generation is None else request.base_generation.digest)
        and generation.ranking_descriptor_payload == ranking.canonical_payload
        and generation.vector_space_digest == ranking.vector_space_digest
        and generation.dimensions == ranking.dimensions
        and generation.algorithm_id == ranking.algorithm_id
        and generation.algorithm_digest == ranking.algorithm_digest
        and generation.index_kind_id == ranking.index_kind_id
        and generation.index_kind_digest == ranking.index_kind_digest
        and generation.ranking_space_id == ranking.ranking_space_id
        and generation.ranking_space_digest == ranking.ranking_space_digest
        and generation.metric == ranking.payload["metric"]
        and generation.normalization == ranking.payload["normalization"]
        and generation.exact_rerank_id == ranking.payload["exact_rerank_id"]
        and generation.exact_rerank_version == ranking.payload["exact_rerank_version"]
        and generation.rerank_rule_digest == ranking.payload["rerank_rule_digest"]
    )


def _context_vector_space(context: Any, *, ranking: RankingDescriptor) -> _VectorSpace:
    try:
        raw = context.vector_space
        parsed = ModelEmbeddingVectorSpace.from_payload(raw.payload)
        payload = canonical_json(dict(parsed.payload))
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
        request_digest=canonical_digest(payload),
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
        batch_digest=batch_digest,
        indexed_through_revision=indexed_through,
        items=items,
        tombstones=tombstones,
    )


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
