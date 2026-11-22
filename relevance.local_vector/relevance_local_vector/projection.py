"""Provider-owned ranking values and typed selected-database reads."""

import json
from dataclasses import dataclass
from typing import Any

from branespace.plugin_api.contracts.relevance.projection_storage_v1 import MessageVectorCandidate

from .constants import (
    EXACT_SCAN_LIMIT,
    HOST_PROJECTION_GENERATION_SCHEMA_ID,
    PROVIDER_PROJECTION_KEY_PROTOCOL,
)
from .ranking import RankingDescriptor, parse_ranking_descriptor
from .validation import (
    canonical_digest,
    canonical_json,
    failure,
    normalize_json_value,
    target_key,
    unavailable,
)
from .vectors import decode_f32, encode_f32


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
    base_inheritance_complete: int


@dataclass(frozen=True, slots=True)
class Document:
    key: tuple[str, ...]
    claim_payload: dict[str, Any]
    vector: tuple[float, ...]
    lexical: dict[str, int] | None = None
    candidate: MessageVectorCandidate | None = None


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


def _generation(header, space):
    published, ranking = header.promoted, header.ranking
    descriptor = normalize_json_value(ranking.payload)
    return Generation(
        projection_key=projection_key_for(
            provider_id=header.provider_id,
            target_authority_id=header.target_authority_id,
            source_plugin_id=header.source_plugin_id,
            corpus_id=header.corpus_id,
            privacy_scope_digest=header.privacy_scope_digest,
            tenant_scope_digest=header.tenant_scope_digest,
        ),
        provider_id=header.provider_id,
        corpus_id=header.corpus_id,
        index_generation=published.generation,
        source_authority_id=header.source_authority_id,
        target_authority_id=header.target_authority_id,
        source_plugin_id=header.source_plugin_id,
        privacy_scope_digest=header.privacy_scope_digest,
        tenant_scope_digest=header.tenant_scope_digest,
        authority_binding_digest=header.authority_binding_digest,
        provider_runtime_artifact_digest=header.provider_runtime_artifact_digest,
        state=header.publication.state.value,
        target_corpus_revision=published.indexed_through_revision,
        indexed_through_revision=published.indexed_through_revision,
        maintenance_route_digest=published.maintenance_route_digest,
        target_generation_digest=published.target_generation_digest,
        projection_space_digest=published.projection_space_digest,
        base_generation_payload=None
        if header.base is None
        else canonical_json(normalize_json_value(header.base.payload)),
        base_generation_digest=None if header.base is None else header.base.digest,
        ranking_descriptor_payload=canonical_json(descriptor),
        vector_space_digest=space.digest,
        vector_space_payload=canonical_json(normalize_json_value(space.payload)),
        dimensions=space.dimensions,
        algorithm_id=descriptor["algorithm_id"],
        algorithm_digest=descriptor["algorithm_digest"],
        index_kind_id=descriptor["index_kind_id"],
        index_kind_digest=descriptor["index_kind_digest"],
        ranking_space_id=descriptor["ranking_space_id"],
        ranking_space_digest=descriptor["ranking_space_digest"],
        metric=descriptor["metric"],
        normalization=descriptor["normalization"],
        exact_rerank_id=descriptor["exact_rerank_id"],
        exact_rerank_version=descriptor["exact_rerank_version"],
        rerank_rule_digest=descriptor["rerank_rule_digest"],
        created_operation_id=header.publication.created_operation_id,
        base_inheritance_complete=int(header.publication.base_inheritance_complete),
    )


def read_generation(context):
    space = context.vector_space
    return context.projection_storage.with_snapshot(
        lambda view: _generation(view.generation(), space)
    )


def _message_facet(header, target_classes):
    facets = tuple(item for item in header.facets.declarations if item.facet_id == "message.text")
    if len(facets) != 1:
        unavailable()
    facet = {"source_plugin_id": header.source_plugin_id, **dict(facets[0].payload)}
    target_class = {
        **facet,
        "brane_type_id": "core.message",
        "version_brane_type_id": "core.message",
    }
    return facet if target_class in target_classes else None


def _document(row, header, space, facet, *, lexical_only=False):
    target = {
        "authority_id": header.target_authority_id,
        "brane_type_id": "core.message",
        "brane_id": row.message_id,
        "version_brane_type_id": "core.message",
        "version_brane_id": row.message_id,
    }
    return Document(
        key=target_key(target, facet),
        claim_payload={
            "target": target,
            "facet": facet,
            "presentable_parent": target,
            "source_lineage": [],
            "evidence": (
                {
                    "evidence_type_id": "relevance.material.raster_image.v1",
                    "evidence_digest": row.image_facet.material_evidence_digest,
                }
                if not lexical_only and row.image_facet is not None
                else {
                    "evidence_type_id": "relevance.material.v1",
                    "evidence_digest": canonical_digest(
                        {
                            "target": target,
                            "content_object_id": row.content_object_id.value,
                            "facet": facet,
                        }
                    ),
                }
            ),
        },
        vector=() if lexical_only else decode_f32(row.vector_f32le, dimensions=space.dimensions),
        lexical=None
        if not lexical_only and row.image_facet is not None
        else {term.token: term.count for term in row.lexical_terms},
        candidate=MessageVectorCandidate(
            row.message_id, row.content_object_id, None if lexical_only else row.image_facet
        ),
    )


def _record_documents(view, header, space, target_classes):
    facets = {}
    for declaration in header.semantic_facets:
        matches = tuple(
            facet for facet in header.facets.declarations if facet.facet_id == declaration.facet_id
        )
        if len(matches) != 1:
            unavailable()
        facet = {"source_plugin_id": header.source_plugin_id, **dict(matches[0].payload)}
        target_class = {
            **facet,
            "brane_type_id": declaration.stable_brane_type,
            "version_brane_type_id": declaration.version_brane_type,
        }
        facets[(declaration.facet_id, matches[0].facet_declaration_digest)] = (
            facet,
            declaration,
            target_class in target_classes,
        )
    count = view.vector_count()
    if count > EXACT_SCAN_LIMIT:
        unavailable()
    cursor, scanned, documents = None, 0, []
    while scanned < count:
        rows = view.record_vectors(after=cursor)
        if not rows or scanned + len(rows) > count:
            unavailable()
        for row in rows:
            source = row.source
            selected = facets.get((source.facet_id, source.facet_declaration_digest))
            if selected is None:
                unavailable()
            facet, declaration, requested = selected
            if not requested:
                continue
            target = {
                "authority_id": header.target_authority_id,
                "brane_type_id": declaration.stable_brane_type,
                "brane_id": source.record_id,
                "version_brane_type_id": declaration.version_brane_type,
                "version_brane_id": source.version_id,
            }
            documents.append(
                Document(
                    key=target_key(target, facet),
                    claim_payload={
                        "target": target,
                        "facet": facet,
                        "presentable_parent": target,
                        "source_lineage": [
                            {
                                "relation_type_id": declaration.presentable_source_relation_type,
                                "source": target,
                            }
                        ],
                        "evidence": {
                            "evidence_type_id": "relevance.material.v1",
                            "evidence_digest": canonical_digest(
                                {
                                    "target": target,
                                    "content_object_id": source.content_object_id.value,
                                    "facet": facet,
                                }
                            ),
                        },
                    },
                    vector=decode_f32(row.vector_f32le, dimensions=space.dimensions),
                    lexical={term.token: term.count for term in row.lexical_terms},
                )
            )
        if cursor == rows[-1].source.key:
            unavailable()
        cursor, scanned = rows[-1].source.key, scanned + len(rows)
    return tuple(sorted(documents, key=lambda item: item.key))


def read_documents(context, generation, target_classes):
    space = context.vector_space

    def read(view):
        header = view.generation()
        if _generation(header, space) != generation:
            unavailable()
        if header.corpus_id == "kernel.domain_records":
            return _record_documents(view, header, space, target_classes)
        facets = {
            item.facet_id: {"source_plugin_id": header.source_plugin_id, **dict(item.payload)}
            for item in header.facets.declarations
        }
        count = view.vector_count()
        if count > EXACT_SCAN_LIMIT:
            unavailable()
        cursor, scanned, documents = None, 0, []
        while scanned < count:
            rows = view.vector_facets(after=cursor)
            if not rows or scanned + len(rows) > count:
                unavailable()
            for row in rows:
                facet = facets.get(row.key[1])
                if facet is None or (
                    row.image_facet is not None
                    and row.image_facet.facet_declaration_digest
                    != facet["facet_declaration_digest"]
                ):
                    unavailable()
                target_class = {
                    **facet,
                    "brane_type_id": "core.message",
                    "version_brane_type_id": "core.message",
                }
                if target_class in target_classes:
                    documents.append(_document(row, header, space, facet))
            if cursor == rows[-1].key:
                unavailable()
            cursor, scanned = rows[-1].key, scanned + len(rows)
        return tuple(sorted(documents, key=lambda item: item.key))

    return context.projection_storage.with_snapshot(read)


def native_documents(
    context, generation, target_classes, vector, count, *, revision=None, view=None,
    nomination_documents=None,
):
    """Nominate exact identities; hydrate here unless the caller hydrates its union."""
    space = context.vector_space

    def read(view):
        header = view.generation()
        if _generation(header, space) != generation:
            unavailable()
        facet = _message_facet(header, target_classes)
        if facet is None:
            return ()
        if revision is not None and view.lexical_revision() != revision:
            unavailable()
        candidates = view.native_candidates(query_f32le=encode_f32(vector), limit=min(count, 2048))
        if nomination_documents is not None:
            if revision is None:
                unavailable()
            try:
                return tuple(nomination_documents[item] for item in candidates)
            except KeyError:
                unavailable()
        documents = []
        for offset in range(0, len(candidates), 32):
            documents.extend(
                _document(row, header, space, facet)
                for row in view.candidate_vectors(candidates[offset : offset + 32])
            )
        return tuple(documents)

    return context.projection_storage.with_snapshot(read) if view is None else read(view)
