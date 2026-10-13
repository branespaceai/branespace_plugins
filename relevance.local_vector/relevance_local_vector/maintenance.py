"""Dedicated host-local projection maintenance worker.

This callable is a provider-runtime facet, not a generally invocable plugin
capability. Core supplies a sealed canonical batch and one immutable descriptor
authored by this provider's planner, then mediates embedding outside provider
transactions.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from .accelerator import accelerator_available
from .compaction import (
    load_seed_ancestors,
    materialize_inherited_state,
    require_seed_reservation,
    seed_source_coordinates,
)
from .constants import (
    EXACT_INDEX_KIND_ID,
    EXACT_SCAN_LIMIT,
    HNSW_INDEX_KIND_ID,
    HOST_PROJECTION_PROVIDER_RECEIPT_SCHEMA_ID,
    KEY_PAGE_SIZE,
    MAX_COW_SCANNED_ROWS,
    MAX_GENERATION_CHAIN_DEPTH,
    MAX_INDEX_ITEMS,
    MUTATION_DOCUMENT_CHUNK_SIZE,
    MUTATION_TOMBSTONE_CHUNK_SIZE,
    QUERY_PROVIDER_ID,
)
from .maintenance_protocol import (
    _context_vector_space,
    _MaintenanceRequest,
    _parse_request,
    _provider_receipt,
    _provider_recovery_outcome,
    _validate_context_binding,
    _validate_provider_receipt,
    _validate_provider_recovery_outcome,
    _VectorSpace,
)
from .store import (
    Generation,
    ensure_building_generation,
    finalize_generation,
    load_generation,
    validate_ready_base_generation,
)
from .store.journal import (
    _generation_has_unsettled_operation,
    complete_operation,
    load_ready_generation_chain,
    mark_embedding_dispatched,
    recover_detached_operation_result,
    recover_operation_result,
    reserve_operation,
    retire_superseded_building_generation,
)
from .store.records import (
    apply_mutation_chunk,
    complete_apply_batch,
    document_stable_key,
    load_document_key_page,
    load_tombstone_key_page,
)
from .validation import (
    LocalVectorRelevanceError,
    canonical_json,
    failure,
)
from .vectors import EmbeddingBatch, parse_embedding_response


def maintain_host_projection(request: Any, context: Any) -> dict[str, Any]:
    parsed = _parse_request(request)
    _validate_context_binding(parsed, context)
    if parsed.phase == "abandon_generation":
        from .recovery import retire_generation

        return retire_generation(parsed, context)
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
        (
            base_coordinate.maintenance_route_digest != request.maintenance_route_digest
            and request.base_generation_handoff is None
        )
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
    ancestors = load_seed_ancestors(request, context, vector_space)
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
                    **seed_source_coordinates(request),
                    provider_id=QUERY_PROVIDER_ID,
                    corpus_id=request.corpus_id,
                    source_authority_id=request.source_authority_id,
                    target_authority_id=request.target_authority_id,
                    source_plugin_id=request.source_plugin_id,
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
        materialized = (
            request.base_generation_handoff is not None
            or len(ancestors) >= MAX_GENERATION_CHAIN_DEPTH // 2
        )
        if materialized:
            materialize_inherited_state(
                context.provider_database,
                projection_key=request.projection_key,
                index_generation=request.target_generation.generation,
                operation_id=request.operation_id,
                ancestor_generations=tuple(item.index_generation for item in ancestors),
                ancestor_projection_key=ancestors[-1].projection_key,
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
        multimodal = (
            context.vector_space.payload["schema_id"] == "model.embed.multimodal.vector_space.v1"
        )
        invoke = context.embed_materials if multimodal else context.embed_documents
        inputs = (
            {
                "inputs": tuple(
                    item.get(
                        "document_material", {"type": "text", "text": item.get("document_text")}
                    )
                    for item in request.items
                )
            }
            if multimodal
            else {"text_inputs": tuple(item["document_text"] for item in request.items)}
        )
        response = invoke(
            **inputs,
            before_dispatch=lambda: _mark_embedding_dispatched(request, context),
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
            # Core may coalesce new canonical mutations into the same sealed
            # generation. Its target watermark is progress, not route identity.
            if (
                generation.state == "building"
                and _generation_coordinates_match(generation, request)
                and generation.target_corpus_revision < request.canonical_corpus_revision
            ):
                if _generation_has_unsettled_operation(
                    database,
                    projection_key=request.projection_key,
                    index_generation=request.target_generation.generation,
                ):
                    failure()
                changed = database.execute(
                    "UPDATE relevance_local_vector_generations "
                    "SET target_corpus_revision = ? "
                    "WHERE projection_key = ? AND index_generation = ? "
                    "AND state = 'building' AND target_corpus_revision = ?",
                    (
                        request.canonical_corpus_revision,
                        request.projection_key,
                        request.target_generation.generation,
                        generation.target_corpus_revision,
                    ),
                )
                if changed != 1:
                    failure()
                generation = replace(
                    generation, target_corpus_revision=request.canonical_corpus_revision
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
        and generation.target_corpus_revision == request.canonical_corpus_revision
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
