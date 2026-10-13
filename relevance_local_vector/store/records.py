"""Bounded document and tombstone reads and transactional mutations."""

from __future__ import annotations

from typing import Any

from ..constants import (
    DOCUMENT_PAGE_SIZE,
    KEY_PAGE_SIZE,
    MAX_GENERATION_CHAIN_DEPTH,
    MUTATION_DOCUMENT_CHUNK_SIZE,
    MUTATION_TOMBSTONE_CHUNK_SIZE,
)
from ..validation import canonical_json, failure, stable_facet_key, target_key
from ..vectors import decode_f32, lexical_document_payload, read_lexical_features
from . import (
    Document,
    Generation,
    Tombstone,
    _response_json,
    _validate_page_limit,
    load_generation,
    storage_base_generation,
)
from .journal import (
    _require_apply_operation_in_progress,
    complete_operation,
    completed_batch,
)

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
    claim = _response_json(row[8])
    lexical = read_lexical_features(claim.pop("_lexical"))
    return Document(
        key=key,
        claim_payload=claim,
        lexical=lexical,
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
    claim_payload = lexical_document_payload(item)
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
