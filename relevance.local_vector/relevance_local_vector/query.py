"""`relevance.query.v1` handler for one exact host-local projection."""

from __future__ import annotations

from collections import Counter, OrderedDict
from threading import RLock
from typing import Any

from branespace.plugin_api.contracts.relevance.query_v1 import (
    RELEVANCE_QUERY_RESPONSE_SCHEMA_ID,
    RelevanceQueryRequest,
    RelevanceQueryResponse,
    validate_relevance_query_response_for_request,
)

from .accelerator import document_snapshot_digest, hnsw_candidates
from .constants import (
    ANN_CANDIDATE_MULTIPLIER,
    ANN_MIN_CANDIDATES,
    EXACT_ALGORITHM_DIGEST,
    EXACT_ALGORITHM_ID,
    EXACT_SCAN_LIMIT,
    HNSW_ALGORITHM_DIGEST,
    HNSW_ALGORITHM_ID,
    MAX_COW_SCANNED_ROWS,
    MAX_INDEX_ITEMS,
    PLUGIN_ID,
    QUERY_PROVIDER_ID,
    SCORE_SEMANTICS_DIGEST,
    SCORE_SEMANTICS_ID,
)
from .conversation import canonical_priority, rank_conversation, reference_key
from .store import (
    Document,
    Generation,
    load_generation,
    projection_key_for,
    storage_base_generation,
    validate_generation_descriptor,
)
from .store.journal import load_ready_generation_chain
from .store.query_snapshot import (
    query_record_streams,
    revalidate_lineage,
)
from .store.records import document_stable_key
from .validation import (
    LocalVectorRelevanceError,
    canonical_digest,
    canonical_json,
    failure,
    normalize_json_value,
    unavailable,
)
from .vectors import (
    LexicalIndex,
    blend_relevance,
    canonical_score,
    cosine_f32,
    lexical_features,
    lexical_passages,
    parse_embedding_response,
    parse_vector_space,
)

_DOCUMENT_CACHE = OrderedDict()
_DOCUMENT_CACHE_LOCK = RLock()
# Aggregate retained derivation inputs, not a measurement of Python heap bytes.
# Limits are documents, lexical postings, and UTF-8 bytes in document/feature keys.
_LEXICAL_CACHE_LIMITS = (4096, 262144, 8 * 1024 * 1024)


def query_relevance(request: Any, context: Any) -> dict[str, Any]:
    try:
        parsed = RelevanceQueryRequest.from_payload(request.payload)
        route = parsed.payload["route"]
        _require_route(route, parsed.request_mode)
        _validate_context_binding(parsed, context)
        projection_key = _route_projection_key(route)
        generation = context.provider_database.with_transaction(
            lambda database: load_generation(
                database,
                projection_key=projection_key,
                index_generation=route["ranking"]["index_generation"],
            )
        )
        if not _generation_matches_route(generation, route):
            return _validated_response(parsed, _unavailable_response(parsed, generation))
        if not _context_vector_space_matches_generation(context, generation):
            return _validated_response(parsed, _unavailable_response(parsed, generation))

        if parsed.payload["query"].get("material_class") == "conversation.message_references":
            return _conversation_query(parsed, context, route, generation)

        try:
            embedding = parse_embedding_response(context.embed_query(), expected_count=1)
        except Exception:
            return _validated_response(parsed, _unavailable_response(parsed, generation))
        if (
            embedding.vector_space_digest != generation.vector_space_digest
            or embedding.vector_space_payload != generation.vector_space_payload
            or embedding.dimensions != generation.dimensions
        ):
            return _validated_response(parsed, _unavailable_response(parsed, generation))
        query_vector = embedding.vectors[0]
        target_classes = tuple(dict(item) for item in parsed.target_classes)
        generation = context.provider_database.with_transaction(
            lambda database: load_generation(
                database,
                projection_key=projection_key,
                index_generation=route["ranking"]["index_generation"],
            )
        )
        if not _generation_matches_route(generation, route):
            return _validated_response(parsed, _unavailable_response(parsed, generation))
        documents, lexical, documents_digest = _cached_index(
            context, route, generation, target_classes
        )
        candidates = _candidates(
            documents=documents,
            documents_digest=documents_digest,
            context=context,
            route=route,
            generation=generation,
            target_classes=target_classes,
            query_vector=query_vector,
            maximum=parsed.payload["max_results"],
        )
        if candidates is None:
            return _validated_response(parsed, _unavailable_response(parsed, generation))
        features = Counter()
        for item in parsed.payload["query"]["items"]:
            features.update(lexical_features(item["text"]))
        passages = tuple(
            passage
            for item in parsed.payload["query"]["items"]
            for passage in lexical_passages(item["text"])
        )
        lexical_scores = lexical.passage_scores(passages)
        by_key = {item.key: item for item in documents}
        lexical_keys = sorted(lexical_scores, key=lambda key: (-lexical_scores[key], key))[:512]
        candidates = tuple({item.key: item for item in candidates}.values()) + tuple(
            by_key[key] for key in lexical_keys if key not in {item.key for item in candidates}
        )
        ranked = sorted(
            (
                (
                    blend_relevance(
                        cosine_f32(query_vector, item.vector),
                        lexical_scores.get(item.key, 0),
                        text=item.lexical is not None,
                        has_lexical=bool(item.lexical),
                        query_has_lexical=bool(features),
                    ),
                    item,
                )
                for item in candidates
            ),
            key=lambda item: (-item[0], item[1].key),
        )[: parsed.payload["max_results"]]
        state, coverage, freshness = _coverage(generation, route["corpus_revision"])
        response = _response_base(
            parsed,
            generation=generation,
            state=state,
            coverage=coverage,
            freshness=freshness,
        )
        response["claims"] = [
            _claim(
                rank=rank,
                score=score,
                document=document,
                route=route,
                generation=generation,
                coverage=coverage,
                freshness=freshness,
            )
            for rank, (score, document) in enumerate(ranked, start=1)
        ]
        return _validated_response(parsed, response)
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def _candidates(
    *,
    context: Any,
    route: Any,
    generation: Generation,
    target_classes: tuple[dict[str, Any], ...],
    query_vector: tuple[float, ...],
    maximum: int,
    documents: tuple[Document, ...],
    documents_digest: str,
) -> tuple[Document, ...] | None:
    algorithm_id = route["ranking"]["algorithm_id"]
    if algorithm_id == EXACT_ALGORITHM_ID:
        return documents if len(documents) <= EXACT_SCAN_LIMIT else None
    if algorithm_id != HNSW_ALGORITHM_ID:
        return None
    count = max(ANN_MIN_CANDIDATES, maximum * ANN_CANDIDATE_MULTIPLIER)
    cache_key = canonical_digest(
        {
            "documents_digest": documents_digest,
            "projection_key": generation.projection_key,
            "source_authority_id": generation.source_authority_id,
            "target_authority_id": generation.target_authority_id,
            "authority_binding_digest": route["authority_binding_digest"],
            "privacy_scope_digest": route["privacy_scope_digest"],
            "tenant_scope_digest": route["tenant_scope_digest"],
            "provider_runtime_artifact_digest": route["provider_runtime_artifact_digest"],
            "corpus_id": route["corpus_id"],
            "index_generation": route["ranking"]["index_generation"],
            "target_generation_digest": generation.target_generation_digest,
            "ranking_space_digest": route["ranking"]["ranking_space_digest"],
            "target_classes": list(target_classes),
        }
    )
    try:
        return hnsw_candidates(
            cache_key=cache_key,
            load_documents=lambda: documents,
            query_vector=query_vector,
            candidate_count=count,
        )
    except LocalVectorRelevanceError:
        return None


def _load_current_documents(
    *,
    context: Any,
    route: Any,
    generation: Generation,
    target_classes: tuple[dict[str, Any], ...],
) -> tuple[Document, ...]:
    if not _generation_matches_route(generation, route):
        unavailable()
    leaf = generation
    ancestors = load_ready_generation_chain(
        context.provider_database,
        projection_key=leaf.projection_key,
        provider_id=leaf.provider_id,
        corpus_id=leaf.corpus_id,
        source_authority_id=leaf.source_authority_id,
        target_authority_id=leaf.target_authority_id,
        source_plugin_id=leaf.source_plugin_id,
        privacy_scope_digest=leaf.privacy_scope_digest,
        tenant_scope_digest=leaf.tenant_scope_digest,
        authority_binding_digest=leaf.authority_binding_digest,
        provider_runtime_artifact_digest=leaf.provider_runtime_artifact_digest,
        base_generation=storage_base_generation(leaf),
        maintenance_route_digest=leaf.maintenance_route_digest,
        projection_space_digest=leaf.projection_space_digest,
        snapshot_group_size=8,
    )
    classes = tuple(
        dict(item)
        for item in sorted(
            {canonical_json(item): item for item in target_classes}.values(),
            key=canonical_json,
        )
    )
    document_classes = frozenset(_document_class_key(item) for item in classes)
    tombstone_classes = frozenset(_tombstone_class_key(item) for item in classes)
    current: dict[tuple[str, ...], Document] = {}
    scanned = 0
    lineage = (*ancestors, leaf)
    document_stream, tombstone_stream, complete_snapshot = query_record_streams(
        context.provider_database, lineage
    )
    document_item = next(document_stream, None)
    tombstone_item = next(tombstone_stream, None)
    for generation in lineage:
        generation_tombstones: dict[tuple[str, ...], int] = {}
        while tombstone_item is not None and tombstone_item[0] == generation.index_generation:
            _, tombstone = tombstone_item
            scanned += 1
            if scanned > MAX_COW_SCANNED_ROWS:
                unavailable()
            if _stored_tombstone_class_key(tombstone.key) in tombstone_classes:
                existing = generation_tombstones.get(tombstone.key)
                if existing is not None and existing != tombstone.source_revision:
                    failure()
                generation_tombstones[tombstone.key] = tombstone.source_revision
                current.pop(tombstone.key, None)
            tombstone_item = next(tombstone_stream, None)

        generation_documents: dict[tuple[str, ...], tuple[str, ...]] = {}
        while document_item is not None and document_item[0] == generation.index_generation:
            _, document = document_item
            scanned += 1
            if scanned > MAX_COW_SCANNED_ROWS:
                unavailable()
            if _stored_document_class_key(document.key) in document_classes:
                stable_key = document_stable_key(document.key)
                existing = generation_documents.get(stable_key)
                if (
                    existing is not None and existing != document.key
                ) or stable_key in generation_tombstones:
                    failure()
                generation_documents[stable_key] = document.key
                current[stable_key] = document
            document_item = next(document_stream, None)

    if document_item is not None or tombstone_item is not None:
        failure()
    if not complete_snapshot:
        revalidate_lineage(context.provider_database, lineage)
    if len(current) > MAX_INDEX_ITEMS:
        unavailable()
    return tuple(sorted(current.values(), key=lambda document: document.key))


def _document_class_key(target_class: dict[str, Any]) -> tuple[str, ...]:
    return (
        target_class["source_plugin_id"],
        target_class["brane_type_id"],
        target_class["version_brane_type_id"],
        target_class["facet_id"],
        target_class["facet_declaration_digest"],
    )


def _tombstone_class_key(target_class: dict[str, Any]) -> tuple[str, ...]:
    return (
        target_class["source_plugin_id"],
        target_class["brane_type_id"],
        target_class["facet_id"],
        target_class["facet_declaration_digest"],
    )


def _stored_document_class_key(key: tuple[str, ...]) -> tuple[str, ...]:
    return (key[5], key[1], key[3], key[6], key[7])


def _stored_tombstone_class_key(key: tuple[str, ...]) -> tuple[str, ...]:
    return (key[3], key[1], key[4], key[5])


def _require_route(route: Any, request_mode: str) -> None:
    ranking = route["ranking"]
    expected_algorithm = {
        EXACT_ALGORITHM_ID: EXACT_ALGORITHM_DIGEST,
        HNSW_ALGORITHM_ID: HNSW_ALGORITHM_DIGEST,
    }
    if (
        route["route_kind"] != "host_local_projection"
        or route["authority_kind"] != "core_local"
        or request_mode != "authority_query"
        or route["query_mode"] != "authority_query"
        or route["provider_id"] != QUERY_PROVIDER_ID
        or route["provider_plugin_id"] != PLUGIN_ID
        or route["provider_class"] != "local_runtime"
        or route["destination"]
        != {"destination_id": QUERY_PROVIDER_ID, "egress_class": "local_process"}
        or expected_algorithm.get(ranking["algorithm_id"]) != ranking["algorithm_digest"]
    ):
        failure()


def _generation_matches_route(generation: Generation | None, route: Any) -> bool:
    if generation is None or generation.state != "ready":
        return False
    try:
        descriptor = validate_generation_descriptor(generation)
    except LocalVectorRelevanceError:
        return False
    ranking = route["ranking"]
    return (
        generation.projection_key == _route_projection_key(route)
        and generation.provider_id == route["provider_id"]
        and generation.corpus_id == route["corpus_id"]
        and generation.index_generation == ranking["index_generation"]
        and generation.target_authority_id == route["authority_id"]
        and generation.source_plugin_id == route["source_plugin_id"]
        and generation.privacy_scope_digest == route["privacy_scope_digest"]
        and generation.tenant_scope_digest == route["tenant_scope_digest"]
        and generation.authority_binding_digest == route["authority_binding_digest"]
        and generation.provider_runtime_artifact_digest == route["provider_runtime_artifact_digest"]
        and generation.algorithm_id == ranking["algorithm_id"]
        and generation.algorithm_digest == ranking["algorithm_digest"]
        and generation.ranking_space_id == ranking["ranking_space_id"]
        and generation.ranking_space_digest == ranking["ranking_space_digest"]
        and generation.rerank_rule_digest == ranking["rerank_rule_digest"]
        and descriptor.index_generation == ranking["index_generation"]
        and generation.indexed_through_revision <= route["corpus_revision"]
    )


def _route_projection_key(route: Any) -> str:
    return projection_key_for(
        provider_id=route["provider_id"],
        target_authority_id=route["authority_id"],
        source_plugin_id=route["source_plugin_id"],
        corpus_id=route["corpus_id"],
        privacy_scope_digest=route["privacy_scope_digest"],
        tenant_scope_digest=route["tenant_scope_digest"],
    )


def _context_vector_space_matches_generation(context: Any, generation: Generation) -> bool:
    try:
        parsed = parse_vector_space(context.vector_space.payload)
        return (
            parsed.digest == generation.vector_space_digest
            and parsed.dimensions == generation.dimensions
            and canonical_json(normalize_json_value(parsed.payload))
            == generation.vector_space_payload
        )
    except AttributeError, LocalVectorRelevanceError, TypeError, ValueError:
        return False


def _validate_context_binding(request: RelevanceQueryRequest, context: Any) -> None:
    payload = request.payload
    route = payload["route"]
    seal = payload["operation_seal"]
    caller = payload["caller"]
    try:
        binding = context.operation_binding_context
        expected = (
            request.operation_id,
            caller["plugin_id"],
            caller["purpose_id"],
            payload["deadline_unix_ms"],
            seal["request_digest"],
            route["route_digest"],
            route["authority_scope_digest"],
            route["source_plugin_id"],
            route["authority_kind"],
            route["authority_mode_id"],
            route["authority_id"],
            route["authority_binding_digest"],
            route["privacy_scope_digest"],
            route["tenant_scope_digest"],
            route["route_kind"],
            route["query_mode"],
            route["provider_id"],
            route["provider_plugin_id"],
            route["provider_runtime_artifact_digest"],
            route["contract_id"],
            route["contract_digest"],
            route["destination"]["destination_id"],
            route["destination"]["egress_class"],
            route["corpus_id"],
            route["corpus_revision"],
        )
        actual = (
            binding.operation_id,
            binding.caller_plugin_id,
            binding.purpose_id,
            binding.deadline_unix_ms,
            binding.request_digest,
            binding.route_digest,
            binding.authority_scope_digest,
            binding.source_plugin_id,
            binding.authority_kind,
            binding.authority_mode_id,
            binding.authority_id,
            binding.authority_binding_digest,
            binding.privacy_scope_digest,
            binding.tenant_scope_digest,
            binding.route_kind,
            binding.query_mode,
            binding.provider_id,
            binding.provider_plugin_id,
            binding.provider_runtime_artifact_digest,
            binding.contract_id,
            binding.contract_digest,
            binding.destination_id,
            binding.data_egress_class,
            binding.corpus_id,
            binding.corpus_revision,
        )
        if actual != expected:
            failure()
    except LocalVectorRelevanceError:
        raise
    except AttributeError, TypeError, ValueError:
        failure()


def _coverage(generation: Generation, corpus_revision: int) -> tuple[str, str, str]:
    if generation.indexed_through_revision == corpus_revision:
        return "ready", "complete", "current"
    if generation.indexed_through_revision < corpus_revision:
        return "degraded", "lagging", "stale"
    failure()


def _unavailable_response(
    request: RelevanceQueryRequest,
    generation: Generation | None,
) -> dict[str, Any]:
    route = request.payload["route"]
    indexed_through = 0
    if generation is not None:
        indexed_through = min(
            generation.indexed_through_revision,
            route["corpus_revision"],
        )
    response = _response_base(
        request,
        generation=None,
        state="unavailable",
        coverage="partial",
        freshness="indeterminate",
        indexed_through=indexed_through,
    )
    response["claims"] = []
    return response


def _response_base(
    request: RelevanceQueryRequest,
    *,
    generation: Generation | None,
    state: str,
    coverage: str,
    freshness: str,
    indexed_through: int | None = None,
) -> dict[str, Any]:
    route = request.payload["route"]
    ranking = route["ranking"]
    return {
        "schema_id": RELEVANCE_QUERY_RESPONSE_SCHEMA_ID,
        "schema_version": 1,
        "operation_id": request.operation_id,
        "route_digest": route["route_digest"],
        "state": state,
        "coverage": coverage,
        "freshness": freshness,
        "corpus_revision": route["corpus_revision"],
        "indexed_through_revision": (
            indexed_through if indexed_through is not None else generation.indexed_through_revision
        ),
        "provider_trace": {
            "authority_id": route["authority_id"],
            "provider_id": route["provider_id"],
            "provider_plugin_id": route["provider_plugin_id"],
            "provider_class": route["provider_class"],
            "provider_runtime_artifact_digest": route["provider_runtime_artifact_digest"],
            "contract_id": route["contract_id"],
            "contract_digest": route["contract_digest"],
            "algorithm_id": ranking["algorithm_id"],
            "algorithm_digest": ranking["algorithm_digest"],
            "corpus_id": route["corpus_id"],
            "index_generation": ranking["index_generation"],
            "ranking_space_id": ranking["ranking_space_id"],
            "ranking_space_digest": ranking["ranking_space_digest"],
            "rerank_rule_digest": ranking["rerank_rule_digest"],
        },
        "claims": [],
    }


def _claim(
    *,
    rank: int,
    score: float,
    document: Document,
    route: Any,
    generation: Generation,
    coverage: str,
    freshness: str,
) -> dict[str, Any]:
    value = dict(document.claim_payload)
    value["rank"] = rank
    value["basis"] = {
        "provider_id": route["provider_id"],
        "algorithm_digest": route["ranking"]["algorithm_digest"],
        "corpus_id": route["corpus_id"],
        "index_generation": route["ranking"]["index_generation"],
        "ranking_space_digest": route["ranking"]["ranking_space_digest"],
        "corpus_revision": route["corpus_revision"],
        "indexed_through_revision": generation.indexed_through_revision,
        "coverage": coverage,
        "freshness": freshness,
    }
    value["score"] = {
        "metric": "cosine_similarity",
        "value": canonical_score(score),
        "ranking_space_id": route["ranking"]["ranking_space_id"],
        "ranking_space_digest": route["ranking"]["ranking_space_digest"],
        "score_semantics_id": SCORE_SEMANTICS_ID,
        "score_semantics_digest": SCORE_SEMANTICS_DIGEST,
    }
    return value


def _validated_response(
    request: RelevanceQueryRequest,
    response: dict[str, Any],
) -> dict[str, Any]:
    parsed = RelevanceQueryResponse.from_payload(response)
    validate_relevance_query_response_for_request(request, parsed)
    return response


def _lexical_cache_cost(documents):
    if len(documents) > _LEXICAL_CACHE_LIMITS[0]:
        return None
    postings = key_bytes = 0
    for document in documents:
        features = document.lexical or {}
        postings += len(features)
        key_bytes += sum(len(key.encode("utf-8")) for key in document.key)
        key_bytes += sum(len(key.encode("utf-8")) for key in features)
        if postings > _LEXICAL_CACHE_LIMITS[1] or key_bytes > _LEXICAL_CACHE_LIMITS[2]:
            return None
    return len(documents), postings, key_bytes


def _cached_index(context, route, generation, classes):
    # Authority, lineage and record validation are fresh even on a derived-cache hit.
    documents = _load_current_documents(
        context=context, route=route, generation=generation, target_classes=classes
    )
    documents_digest = document_snapshot_digest(documents)
    key = (
        generation.projection_key,
        canonical_digest(
            {"generation": generation.target_generation_digest, "classes": list(classes)}
        ),
        documents_digest,
    )
    with _DOCUMENT_CACHE_LOCK:
        if not documents:
            for previous in tuple(_DOCUMENT_CACHE):
                if previous[0] == generation.projection_key:
                    del _DOCUMENT_CACHE[previous]
            return documents, LexicalIndex(documents), documents_digest
        cached = _DOCUMENT_CACHE.get(key)
        if cached is not None:
            _DOCUMENT_CACHE.move_to_end(key)
            return documents, cached[0], documents_digest
    cost = _lexical_cache_cost(documents)
    if cost is None:
        return documents, LexicalIndex(documents), documents_digest
    # Cold callers may derive in parallel; unrelated warm reads never wait for this work.
    lexical = LexicalIndex(documents)
    with _DOCUMENT_CACHE_LOCK:
        cached = _DOCUMENT_CACHE.get(key)
        if cached is None:
            cached = lexical, cost
            _DOCUMENT_CACHE[key] = cached
        _DOCUMENT_CACHE.move_to_end(key)
        while len(_DOCUMENT_CACHE) > 4 or any(
            sum(entry[1][axis] for entry in _DOCUMENT_CACHE.values()) > limit
            for axis, limit in enumerate(_LEXICAL_CACHE_LIMITS)
        ):
            _DOCUMENT_CACHE.popitem(last=False)
        return documents, cached[0], documents_digest


def _conversation_query(parsed, context, route, generation):
    classes = tuple(dict(item) for item in parsed.target_classes)
    documents, lexical, documents_digest = _cached_index(context, route, generation, classes)
    cache_key = canonical_digest(
        {
            "documents_digest": documents_digest,
            "generation": generation.target_generation_digest,
            "projection": generation.projection_key,
            "classes": list(classes),
        }
    )
    if not documents:
        # Exact generation and authority checks have already admitted this
        # corpus. No focus can rank a candidate in an empty target set.
        state, coverage, freshness = _coverage(generation, route["corpus_revision"])
        return _validated_response(
            parsed,
            _response_base(
                parsed,
                generation=generation,
                state=state,
                coverage=coverage,
                freshness=freshness,
            ),
        )
    lexical_focus = Counter()
    focus_lexical_scores = {}
    all_focus_keys = set()
    focus_references = []
    informative_focus = set()
    text_cursor = ""
    text_count = 0
    while True:
        page = context.read_focus_page(after=text_cursor, limit=128, include_text=True)
        if page["message_count"] != parsed.payload["query"]["snapshot"]["message_count"]:
            unavailable()
        for item in page["items"]:
            features = lexical_features(item["text"])
            lexical_focus.update(features)
            all_focus_keys.add(reference_key(item["reference"]))
            focus_references.append(dict(item["reference"]))
            for key, score in lexical.passage_scores(lexical_passages(item["text"])).items():
                focus_lexical_scores[key] = max(focus_lexical_scores.get(key, 0), score)
            if features:
                informative_focus.add(reference_key(item["reference"]))
            text_count += 1
        # Deterministic bounded whole-focus features; no chronology inferred from UUID order.
        if len(lexical_focus) > 8192:
            lexical_focus = Counter(
                dict(sorted(lexical_focus.items(), key=lambda pair: (-pair[1], pair[0]))[:8192])
            )
        text_cursor = page["next_cursor"]
        if text_cursor is None:
            break
    if (
        text_count != parsed.payload["query"]["snapshot"]["message_count"]
        or len(all_focus_keys) != text_count
    ):
        unavailable()
    by_reference = {reference_key(item.claim_payload["target"]): item for item in documents}
    focus = []
    expected_count = parsed.payload["query"]["snapshot"]["message_count"]
    multimodal = (
        context.vector_space.payload["schema_id"] == "model.embed.multimodal.vector_space.v1"
    )
    if multimodal:
        focus = _embed_paged_focus(context, generation, expected_count)
    else:
        # The lexical page already carries the exact sealed membership. Keep
        # only references and reuse it instead of rereading the entire focus.
        for reference in focus_references:
            document = by_reference.get(reference_key(reference))
            if document is None:
                if route["source_plugin_id"] == "ai.branespace.core.conversations":
                    unavailable()
                # Another source may use a different vector space. Its provider
                # explicitly embeds the same sealed focus in that space.
                focus = _embed_paged_focus(context, generation, expected_count)
                break
            focus.append((reference, document.vector))
    if (
        len(focus) != expected_count
        or len({reference_key(ref) for ref, _ in focus}) != expected_count
    ):
        unavailable()
    # Whole membership was read above. Stopword-only messages have zero lexical
    # topic weight once substantive conversation material exists.
    if informative_focus:
        focus = [(ref, vector) for ref, vector in focus if reference_key(ref) in informative_focus]
    assessments = []
    cursor = ""
    while True:
        page = context.read_feedback_page(after=cursor, limit=256)
        if page["revision"] != parsed.payload["query"]["snapshot"]["feedback_revision"]:
            unavailable()
        assessments.extend(page["items"])
        cursor = page["next_cursor"]
        if cursor is None:
            break
    nominate = None
    if route["ranking"]["algorithm_id"] == HNSW_ALGORITHM_ID:
        family_key = canonical_digest(
            {
                "projection": generation.projection_key,
                "space": generation.projection_space_digest,
                "classes": list(classes),
            }
        )

        def nominate(vector, count):
            return hnsw_candidates(
                cache_key=cache_key,
                load_documents=lambda: documents,
                query_vector=vector,
                candidate_count=count,
                family_key=family_key,
            )
    elif len(documents) > EXACT_SCAN_LIMIT:
        unavailable()
    ranked, _sigma, _neutral_count = rank_conversation(
        documents=documents,
        focus=tuple(focus),
        nominate=nominate,
        assessments=tuple(assessments),
        lexical_focus=dict(lexical_focus),
        lexical_index=lexical,
        lexical_scores=focus_lexical_scores,
        excluded_references=all_focus_keys,
    )
    state, coverage, freshness = _coverage(generation, route["corpus_revision"])
    response = _response_base(
        parsed, generation=generation, state=state, coverage=coverage, freshness=freshness
    )
    claims = []
    seen_parents = set()
    for item in ranked:
        parent = reference_key(item.document.claim_payload["presentable_parent"])
        if parent in seen_parents:
            continue
        seen_parents.add(parent)
        rank = len(claims) + 1
        claim = _claim(
            rank=rank,
            score=item.cosine,
            document=item.document,
            route=route,
            generation=generation,
            coverage=coverage,
            freshness=freshness,
        )
        claim["priority"] = canonical_priority(item.priority)
        claim["context_match"] = item.context_match
        claims.append(claim)
        if len(claims) == parsed.payload["max_results"]:
            break
    response["claims"] = claims
    return _validated_response(parsed, response)


def _embed_paged_focus(context, generation, expected_count):
    focus = []
    cursor = ""
    while True:
        page = context.embed_focus_page(after=cursor, limit=16)
        embedding = parse_embedding_response(
            page["embedding_response"], expected_count=len(page["items"])
        )
        if embedding.vector_space_digest != generation.vector_space_digest:
            unavailable()
        focus.extend(
            (dict(item["reference"]), vector)
            for item, vector in zip(page["items"], embedding.vectors, strict=True)
        )
        if len(focus) > expected_count:
            unavailable()
        cursor = page["next_cursor"]
        if cursor is None:
            return focus
