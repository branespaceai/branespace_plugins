"""Bounded, ordered record streams over one verified immutable generation chain.

A compact snapshot validates the whole generation chain together with its
records. Paged reads validate contributing generations within each page and
finish with grouped metadata rereads covering empty generations. No facade or
database authority is retained.
"""

from dataclasses import fields
from typing import Any

from ..constants import DOCUMENT_PAGE_SIZE, KEY_PAGE_SIZE
from ..validation import failure, unavailable
from . import _GENERATION_SELECT, Generation, Tombstone, generation_from_row
from .records import _DOCUMENT_KEY_COLUMNS, _STABLE_KEY_COLUMNS, _document_from_row

_QUERY_DOCUMENT_PAGE_SIZE = 4
_GENERATION_GROUP_SIZE = 8
_COMPACT_GENERATIONS = 16
_COMPACT_ROWS = 128
_COMPACT_METADATA_BYTES = 256 * 1024
_COMPACT_RECORD_BYTES = 512 * 1024


def revalidate_generations(database: Any, generations: tuple[Generation, ...]) -> None:
    if not generations:
        return
    expected = {item.index_generation: item for item in generations}
    if len(expected) != len(generations):
        failure()
    projection = generations[0].projection_key
    if any(item.projection_key != projection for item in generations):
        failure()
    sql = _GENERATION_SELECT.replace(
        "index_generation = ?", "index_generation IN (" + ",".join("?" for _ in expected) + ")"
    )
    rows = database.fetch_all(sql, (projection, *expected))
    if len(rows) != len(expected):
        unavailable()
    actual = {}
    for row in rows:
        item = generation_from_row(row)
        if item is None or item.index_generation in actual:
            unavailable()
        actual[item.index_generation] = item
    if actual != expected:
        unavailable()


def revalidate_lineage(provider_database: Any, generations: tuple[Generation, ...]) -> None:
    for offset in range(0, len(generations), _GENERATION_GROUP_SIZE):
        group = generations[offset : offset + _GENERATION_GROUP_SIZE]
        provider_database.with_transaction(
            lambda database, group=group: revalidate_generations(database, group)
        )


def iter_lineage_documents(provider_database: Any, generations: tuple[Generation, ...]):
    # A mixed page can join several generation descriptors. Halve the existing
    # document page bound to leave room for their metadata and large vectors.
    limit = DOCUMENT_PAGE_SIZE if len(generations) == 1 else _QUERY_DOCUMENT_PAGE_SIZE
    yield from _iter_records(provider_database, generations, documents=True, limit=limit)


def iter_lineage_tombstones(provider_database: Any, generations: tuple[Generation, ...]):
    # The row bound alone could otherwise join metadata for the entire chain.
    # Groups also cap the combined descriptor bytes in one tombstone snapshot.
    for offset in range(0, len(generations), _GENERATION_GROUP_SIZE):
        group = generations[offset : offset + _GENERATION_GROUP_SIZE]
        yield from _iter_records(provider_database, group, documents=False, limit=KEY_PAGE_SIZE)


def query_record_streams(provider_database: Any, generations: tuple[Generation, ...]):
    """Promote the first page to a complete small snapshot when its bytes fit.

    Metadata reserves 256 KiB and records 512 KiB. At most 258 two-integer
    lookahead rows plus 16 descriptor-size rows add at most 4,384 bytes.
    The complete result has at most 3,684 cells and six SELECTs, including
    current descriptor byte lengths. A larger corpus reuses this callback's
    normal first page;
    a facade failure never serves as an eligibility probe or authorizes retry.
    """
    expected = _expected_generations(generations)
    limit = DOCUMENT_PAGE_SIZE if len(generations) == 1 else _QUERY_DOCUMENT_PAGE_SIZE
    eligible = (
        len(generations) <= _COMPACT_GENERATIONS
        and sum(_generation_bytes(item) for item in generations) <= _COMPACT_METADATA_BYTES
    )

    def read_first(database):
        document_sizes = None
        reserved_bytes = 0
        if eligible:
            document_sizes = _record_sizes(database, expected, documents=True)
            reserved_bytes = len(document_sizes) * 16
            if len(document_sizes) <= _COMPACT_ROWS:
                tombstone_sizes = _record_sizes(database, expected, documents=False)
                reserved_bytes += len(tombstone_sizes) * 16
                if (
                    len(tombstone_sizes) <= _COMPACT_ROWS
                    and sum(size for _, size in (*document_sizes, *tombstone_sizes))
                    <= _COMPACT_RECORD_BYTES
                ):
                    _revalidate_generation_sizes(database, expected)
                    documents = _read_records(
                        database, expected, documents=True, limit=_COMPACT_ROWS, after=None
                    )
                    tombstones = _read_records(
                        database, expected, documents=False, limit=_COMPACT_ROWS, after=None
                    )
                    if len(documents) != len(document_sizes) or len(tombstones) != len(
                        tombstone_sizes
                    ):
                        failure()
                    revalidate_generations(database, generations)
                    return True, documents, tombstones
        return (
            False,
            _read_page(
                database,
                expected,
                documents=True,
                limit=limit,
                after=None,
                measured_rows=document_sizes,
                reserved_bytes=reserved_bytes,
            ),
            (),
        )

    complete, documents, tombstones = provider_database.with_transaction(read_first)
    if complete:
        return iter(documents), iter(tombstones), True
    return (
        _iter_records(
            provider_database, generations, documents=True, limit=limit, first_page=documents
        ),
        iter_lineage_tombstones(provider_database, generations),
        False,
    )


def _generation_bytes(generation):
    total = 0
    for field in fields(generation):
        value = getattr(generation, field.name)
        if value is None:
            continue
        if type(value) in (int, float):
            total += 8
        elif type(value) is str:
            total += len(value.encode("utf-8"))
        elif type(value) is bytes:
            total += len(value)
        else:
            failure()
    return total


def _revalidate_generation_sizes(database, expected):
    # Inspect current byte lengths before fetching complete metadata. A changed
    # size is already proof of descriptor drift; full equality is checked later.
    columns = tuple(field.name for field in fields(Generation))
    expression = "+".join(
        "CASE typeof(" + name + ") WHEN 'integer' THEN 8 WHEN 'real' THEN 8 "
        "WHEN 'null' THEN 0 ELSE length(CAST(" + name + " AS BLOB)) END"
        for name in columns
    )
    first = next(iter(expected.values()))
    rows = database.fetch_all(
        "SELECT index_generation,"
        + expression
        + " FROM relevance_local_vector_generations WHERE projection_key=? "
        + "AND index_generation IN ("
        + ",".join("?" for _ in expected)
        + ")",
        (first.projection_key, *expected),
    )
    if (
        len(rows) != len(expected)
        or any(
            type(row) is not tuple
            or len(row) != 2
            or type(row[0]) is not int
            or row[0] not in expected
            or type(row[1]) is not int
            or row[1] != _generation_bytes(expected[row[0]])
            for row in rows
        )
        or len({row[0] for row in rows}) != len(expected)
    ):
        unavailable()


def _expected_generations(generations):
    expected = {item.index_generation: item for item in generations}
    if not expected or len(expected) != len(generations):
        failure()
    first = generations[0]
    if any(
        item.projection_key != first.projection_key
        or item.target_authority_id != first.target_authority_id
        for item in generations
    ):
        failure()
    return expected


def _record_query(expected, *, documents, after):
    first = next(iter(expected.values()))
    keys = _DOCUMENT_KEY_COLUMNS if documents else _STABLE_KEY_COLUMNS
    values = (
        (*keys, "claim_payload", "dimensions", "vector_data")
        if documents
        else (*keys, "tombstoned_at_revision")
    )
    columns = ("index_generation", *keys)
    table = "relevance_local_vector_documents" if documents else "relevance_local_vector_tombstones"
    cursor_sql = (
        ""
        if after is None
        else (" AND (" + ",".join(columns) + ") > (" + ",".join("?" for _ in columns) + ")")
    )
    suffix = (
        " FROM "
        + table
        + " WHERE projection_key=? AND target_authority_id=? AND index_generation IN ("
        + ",".join("?" for _ in expected)
        + ")"
        + cursor_sql
        + " ORDER BY "
        + ",".join(columns)
        + " LIMIT ?"
    )
    parameters = (first.projection_key, first.target_authority_id, *expected, *(after or ()))
    return ("index_generation", *values), suffix, parameters


def _record_sizes(database, expected, *, documents):
    columns, suffix, parameters = _record_query(expected, documents=documents, after=None)
    # CAST AS BLOB measures UTF-8 bytes, not characters. Eight extra bytes per
    # cell conservatively cover numeric values and keep the formula type-agnostic.
    expression = "+".join("coalesce(length(CAST(" + name + " AS BLOB)),0)+8" for name in columns)
    rows = database.fetch_all(
        "SELECT index_generation," + expression + suffix, (*parameters, _COMPACT_ROWS + 1)
    )
    if len(rows) > _COMPACT_ROWS + 1 or any(
        type(row) is not tuple
        or len(row) != 2
        or type(row[0]) is not int
        or row[0] not in expected
        or type(row[1]) is not int
        or row[1] < 0
        for row in rows
    ):
        failure()
    return rows


def _read_records(database, expected, *, documents, limit, after):
    columns, suffix, parameters = _record_query(expected, documents=documents, after=after)
    rows = database.fetch_all("SELECT " + ",".join(columns) + suffix, (*parameters, limit))
    if len(rows) > limit:
        failure()
    result = []
    for row in rows:
        if type(row) is not tuple or not row or type(row[0]) is not int or row[0] not in expected:
            failure()
        if documents:
            value = _document_from_row(row[1:])
        else:
            if (
                len(row) != 8
                or not all(type(v) is str for v in row[1:7])
                or type(row[7]) is not int
            ):
                failure()
            value = Tombstone(key=row[1:7], source_revision=row[7])
        result.append((row[0], value))
    return tuple(result)


def _read_page(
    database, expected, *, documents, limit, after, measured_rows=None, reserved_bytes=0
):
    page_limit = limit
    if documents and len(expected) > 1:
        if measured_rows is None:
            _, suffix, parameters = _record_query(expected, documents=True, after=after)
            lookahead = database.fetch_all(
                "SELECT index_generation" + suffix, (*parameters, DOCUMENT_PAGE_SIZE)
            )
        else:
            lookahead = tuple((ordinal,) for ordinal, _ in measured_rows[:DOCUMENT_PAGE_SIZE])
        if len(lookahead) > DOCUMENT_PAGE_SIZE or any(
            type(row) is not tuple
            or len(row) != 1
            or type(row[0]) is not int
            or row[0] not in expected
            for row in lookahead
        ):
            failure()
        if lookahead and all(row[0] == lookahead[0][0] for row in lookahead):
            page_limit = DOCUMENT_PAGE_SIZE
    if measured_rows:
        # Preflight consumes real result bytes too. Keep the normal page size
        # unless that extra bounded overhead would exhaust this snapshot; then
        # select a smaller prefix before fetching any document payload.
        while page_limit:
            prefix = measured_rows[:page_limit]
            metadata_bytes = sum(
                _generation_bytes(expected[ordinal]) for ordinal in {row[0] for row in prefix}
            )
            if reserved_bytes + metadata_bytes + sum(size for _, size in prefix) <= 1_048_576:
                break
            page_limit -= 1
        if not page_limit:
            unavailable()
    page = _read_records(database, expected, documents=documents, limit=page_limit, after=after)
    selected = {ordinal: expected[ordinal] for ordinal, _ in page}
    revalidate_generations(database, tuple(selected.values()))
    return page, page_limit


def _iter_records(provider_database, generations, *, documents, limit, first_page=None):
    expected = _expected_generations(generations)
    cursor = None
    while True:
        if first_page is None:
            page, page_limit = provider_database.with_transaction(
                lambda database, after=cursor: _read_page(
                    database, expected, documents=documents, limit=limit, after=after
                )
            )
        else:
            page, page_limit = first_page
            first_page = None
        yield from page
        if len(page) < page_limit:
            return
        generation, value = page[-1]
        cursor = (generation, *value.key)
