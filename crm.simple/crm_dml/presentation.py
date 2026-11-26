"""Read-only visualization payloads from the exact returned SELECT window."""

from .language import encode, plain

MAX_BYTES = 24 * 1024


def selection_presentation(result, names=None):
    if result.get("status") != "completed" or "rows" not in result:
        return ""
    source = result["rows"]
    fields = sorted({key for row in source for key in row["document"]})
    # Bound display complexity without silently abbreviating or merging values.
    eligible = [
        field
        for field in fields
        if all(
            row["document"].get(field) is None
            or type(row["document"].get(field)) is bool
            or (
                type(row["document"].get(field)) is int
                and abs(row["document"][field]) <= 9_007_199_254_740_991
            )
            or (type(row["document"].get(field)) is str and len(row["document"][field]) <= 256)
            for row in source
        )
    ]
    selected = eligible[:12]
    value = {
        "schema_version": 1,
        "record_type_id": result["record_type_id"],
        "columns": selected,
        "omitted_columns": [field for field in fields if field not in selected],
        "rows": [],
        "source_corpus_revision": result["corpus_revision"],
        "scanned": result["scanned"],
        "matched_in_window": result["matched_in_window"],
        "selected_count": len(source),
        "scan_complete": result["scan_complete"],
        "has_more": result["next"] is not None,
        "truncated": False,
    }
    for row in source[:50]:
        captured = {
            "record_id": row["record_id"],
            "revision": row["revision"],
            "values": {field: plain(row["document"].get(field)) for field in selected},
        }
        value["rows"].append(captured)
        if len(encode(value).encode("utf-8")) > MAX_BYTES:
            value["rows"].pop()
            break
    value["truncated"] = len(value["rows"]) != len(source)
    # Preserve every projected row that fits before spending space on display names.
    remaining = MAX_BYTES - len(encode(value).encode("utf-8"))
    for captured in value["rows"] if names else ():
        selector, label = names.get(captured["record_id"], ("", None))
        if (
            selector.removeprefix("/") in selected
            or not isinstance(label, str)
            or not 0 < len(label) <= 256
        ):
            continue
        extra = len(encode({"record_label": label}).encode("utf-8")) - 1
        if extra <= remaining:
            captured["record_label"] = label
            remaining -= extra
    return encode(value)
