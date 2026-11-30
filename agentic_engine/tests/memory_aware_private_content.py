"""Verify Memory content custody in the qualification fixture's selected SQLite database."""

import sqlite3
from collections import Counter
from contextlib import closing
from pathlib import Path


def assert_content_confined(
    database: Path,
    *,
    transient: tuple[str, ...],
    seeds: tuple[tuple[str, str], ...],
    memory_scope_id: str,
) -> None:
    # The request and model output never belong in storage, even on discarded pages.
    for path in (database, database.with_name(database.name + "-wal")):
        if path.is_file():
            raw = path.read_bytes()
            if any(text.encode() in raw for text in transient):
                raise AssertionError("The selected database persisted transient execution content")

    expected = Counter(seeds)
    seed_text = {text for _, text in seeds}
    markers = tuple(text.encode() for text in (*transient, *seed_text))
    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.execute("BEGIN")
        scopes = dict(
            connection.execute(
                "SELECT scope_key, plugin_id FROM memory_corpus_scopes WHERE memory_scope_id = ?",
                (memory_scope_id,),
            )
        )
        # ADR-175 stores the provider-owned corpus alongside content-free execution facts.
        # Only a complete fixture proposition in its intended owner's revision is admissible.
        tables = connection.execute(
            "SELECT name FROM sqlite_schema WHERE type = 'table' UNION ALL SELECT 'sqlite_schema'"
        )
        for (table,) in tables:
            quoted_table = '"' + table.replace('"', '""') + '"'
            rows = connection.execute("SELECT * FROM " + quoted_table)
            columns = tuple(column[0] for column in rows.description)
            for row in rows:
                for column, value in zip(columns, row, strict=True):
                    if (
                        table == "memory_corpus_revisions"
                        and column == "proposition_text"
                        and value in seed_text
                    ):
                        identity = (scopes.get(row[columns.index("scope_key")]), value)
                        if expected[identity] <= 0:
                            raise AssertionError(
                                "Unexpected owner or duplicate private Memory item"
                            )
                        expected[identity] -= 1
                        continue
                    raw_value = value.encode() if isinstance(value, str) else value
                    if isinstance(raw_value, bytes) and any(mark in raw_value for mark in markers):
                        raise AssertionError(f"Execution content leaked into {table}.{column}")
    if any(expected.values()):
        raise AssertionError("A seeded Memory item is missing from its owner's private corpus")
