"""Bounded provider-private storage flattening before a seed receipt commits.

Ready ancestors stay immutable. Copy only their winning document or tombstone
for each stable facet, without decoding vectors or resolving a model binding.
"""

from typing import Any

from .constants import MAX_COW_SCANNED_ROWS, MUTATION_DOCUMENT_CHUNK_SIZE, QUERY_PROVIDER_ID
from .store import projection_key_for, validate_generation_descriptor
from .store.journal import load_ready_generation_chain
from .store.records import _STABLE_KEY_COLUMNS, _keyset_cursor, _load_lineage_watermarks
from .validation import canonical_json, failure


def require_seed_reservation(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
    operation_id: str,
) -> None:
    row = database.fetch_one(
        "SELECT 1 FROM relevance_local_vector_generations g "
        "JOIN relevance_local_vector_operations o ON o.operation_id=g.created_operation_id "
        "WHERE g.projection_key=? AND g.index_generation=? AND g.state='building' "
        "AND o.operation_id=? AND o.state='reserved' AND o.operation_kind='seed' "
        "AND o.embedding_was_dispatched=0 AND NOT EXISTS ("
        "SELECT 1 FROM relevance_local_vector_operations other "
        "WHERE other.projection_key=g.projection_key "
        "AND other.index_generation=g.index_generation AND other.operation_id!=o.operation_id)",
        (projection_key, index_generation, operation_id),
    )
    if row != (1,):
        failure()


def materialize_inherited_state(
    provider_database: Any,
    *,
    projection_key: str,
    index_generation: int,
    operation_id: str,
    ancestor_generations: tuple[int, ...],
    ancestor_projection_key: str | None = None,
) -> None:
    scanned = 0
    for ancestor in ancestor_generations:
        after = None
        while True:

            def copy_page(database: Any, cursor=after, ancestor=ancestor):
                require_seed_reservation(
                    database,
                    projection_key=projection_key,
                    index_generation=index_generation,
                    operation_id=operation_id,
                )
                return _copy_page(
                    database,
                    projection_key=projection_key,
                    index_generation=index_generation,
                    ancestor=ancestor,
                    after=cursor,
                    ancestor_projection_key=ancestor_projection_key,
                )

            keys = provider_database.with_transaction(copy_page)
            scanned += len(keys)
            if scanned > MAX_COW_SCANNED_ROWS:
                failure()
            if len(keys) < MUTATION_DOCUMENT_CHUNK_SIZE:
                break
            after = keys[-1]


def _copy_page(
    database: Any,
    *,
    projection_key: str,
    index_generation: int,
    ancestor: int,
    after: tuple[str, ...] | None,
    ancestor_projection_key: str | None = None,
) -> tuple[tuple[str, ...], ...]:
    source_key = projection_key if ancestor_projection_key is None else ancestor_projection_key
    columns = ", ".join(_STABLE_KEY_COLUMNS)
    cursor_sql, cursor_parameters = _keyset_cursor(after, columns=_STABLE_KEY_COLUMNS)
    selected = set()
    for table in ("relevance_local_vector_documents", "relevance_local_vector_tombstones"):
        selected.update(
            database.fetch_all(
                "SELECT DISTINCT "
                + columns
                + " FROM "
                + table
                + " WHERE projection_key=? AND index_generation=?"
                + cursor_sql
                + " ORDER BY "
                + columns
                + " LIMIT ?",
                (source_key, ancestor, *cursor_parameters, MUTATION_DOCUMENT_CHUNK_SIZE),
            )
        )
    keys = tuple(sorted(selected)[:MUTATION_DOCUMENT_CHUNK_SIZE])
    if not keys:
        return ()
    documents, tombstones = _load_lineage_watermarks(
        database,
        projection_key=source_key,
        lineage_generations=(ancestor,),
        stable_keys=keys,
    )
    current_documents, current_tombstones = _load_lineage_watermarks(
        database,
        projection_key=projection_key,
        lineage_generations=(index_generation,),
        stable_keys=keys,
    )
    for old, current in ((documents, current_documents), (tombstones, current_tombstones)):
        for key, coordinate in current.items():
            old[key] = max(old.get(key, coordinate), coordinate)
    document_keys = []
    tombstone_keys = []
    for key in keys:
        document = documents.get(key)
        tombstone = tombstones.get(key)
        if tombstone is not None and (document is None or tombstone[0] >= document[0]):
            if tombstone[1] == ancestor:
                tombstone_keys.append(key)
        elif document is not None:
            if document[1] == ancestor:
                document_keys.append(key)
        else:
            failure()
    changed_keys = document_keys + tombstone_keys
    if not changed_keys:
        return keys
    matches = " AND ".join(column + "=?" for column in _STABLE_KEY_COLUMNS)
    for table in ("relevance_local_vector_documents", "relevance_local_vector_tombstones"):
        database.execute_many(
            "DELETE FROM "
            + table
            + " WHERE projection_key=? AND index_generation=? AND "
            + matches,
            tuple((projection_key, index_generation, *key) for key in changed_keys),
        )
    key_match = " AND ".join(
        "d." + column + "=json_extract(k.value,'$[" + str(position) + "]')"
        for position, column in enumerate(_STABLE_KEY_COLUMNS)
    )
    # Indexed INSERT SELECT retains watermarks, evidence and float32 bytes.
    # Ready source generations are never changed. Each copy is bounded by keys,
    # rows and indexed work; no global UNION, sort or corpus scan per page.
    for table, selected_keys, value_columns in (
        (
            "relevance_local_vector_documents",
            document_keys,
            "target_authority_id,target_brane_type_id,target_brane_id,"
            "target_version_brane_type_id,target_version_brane_id,facet_source_plugin_id,"
            "facet_id,facet_declaration_digest,source_corpus_revision,claim_payload,"
            "evidence_digest,dimensions,vector_data",
        ),
        ("relevance_local_vector_tombstones", tombstone_keys, columns + ",tombstoned_at_revision"),
    ):
        if selected_keys:
            qualified = ",".join("d." + column.strip() for column in value_columns.split(","))
            changed = database.execute(
                "INSERT INTO "
                + table
                + " (projection_key,corpus_id,index_generation,"
                + value_columns
                + ") SELECT ?5,d.corpus_id,?3,"
                + qualified
                + " FROM json_each(?2) k CROSS JOIN "
                + table
                + " d "
                + "WHERE d.projection_key=?1 AND d.index_generation=?4 AND "
                + key_match,
                (
                    source_key,
                    canonical_json(selected_keys),
                    index_generation,
                    ancestor,
                    projection_key,
                ),
            )
            if changed != len(selected_keys):
                failure()
    return keys


def seed_source_coordinates(request):
    """Only Core's exact handoff may select a historical source partition."""
    handoff = request.base_generation_handoff
    privacy = request.privacy_scope_digest if handoff is None else handoff["privacy_scope_digest"]
    tenant = request.tenant_scope_digest if handoff is None else handoff["tenant_scope_digest"]
    return {
        "projection_key": projection_key_for(
            provider_id=QUERY_PROVIDER_ID,
            target_authority_id=request.target_authority_id,
            source_plugin_id=request.source_plugin_id,
            corpus_id=request.corpus_id,
            privacy_scope_digest=privacy,
            tenant_scope_digest=tenant,
        ),
        "privacy_scope_digest": privacy,
        "tenant_scope_digest": tenant,
        "authority_binding_digest": (
            request.authority_binding_digest
            if handoff is None
            else handoff["authority_binding_digest"]
        ),
        "provider_runtime_artifact_digest": (
            request.provider_runtime_artifact_digest
            if handoff is None
            else handoff["provider_runtime_artifact_digest"]
        ),
    }


def load_seed_ancestors(request, context, vector_space):
    base = request.base_generation
    if base is None:
        failure()
    ancestors = load_ready_generation_chain(
        context.provider_database,
        **seed_source_coordinates(request),
        provider_id=QUERY_PROVIDER_ID,
        corpus_id=request.corpus_id,
        source_authority_id=request.source_authority_id,
        target_authority_id=request.target_authority_id,
        source_plugin_id=request.source_plugin_id,
        base_generation=base,
        maintenance_route_digest=base.maintenance_route_digest,
        projection_space_digest=request.target_generation.projection_space_digest,
    )
    if not ancestors:
        failure()
    if request.base_generation_handoff is not None:
        expected = {k: v for k, v in request.ranking.payload.items() if k != "index_generation"}
        for ancestor in ancestors:
            descriptor = validate_generation_descriptor(ancestor)
            if {
                k: v for k, v in descriptor.payload.items() if k != "index_generation"
            } != expected or ancestor.vector_space_payload != vector_space.payload:
                failure()
    return ancestors
