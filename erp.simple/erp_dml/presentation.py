"""Private, read-only view data from the exact returned SELECT window."""

import re

from .language import MAX_RESULT_BYTES, encode

MAX_BYTES = 24 * 1024


def _scalar(value):
    return (
        value is None
        or type(value) is bool
        or (type(value) is int and abs(value) <= 9_007_199_254_740_991)
        or (type(value) is str and len(value) <= 256)
    )


def selection_presentation(result, labels=None, *, wire_budget=MAX_RESULT_BYTES):
    if result.get("status") != "completed" or "rows" not in result:
        return ""
    rows = result["rows"]
    fields = sorted({key for row in rows for key in row["document"]})
    columns = [key for key in fields if all(_scalar(row["document"].get(key)) for row in rows)][:12]
    view = {
        "schema_version": 1,
        "record_type_id": result["record_type_id"],
        "columns": columns,
        "omitted_columns": [key for key in fields if key not in columns],
        "rows": [],
        "source_corpus_revision": result["corpus_revision"],
        "scanned": result["scanned"],
        "matched_in_window": result["matched_in_window"],
        "selected_count": len(rows),
        "scan_complete": result["scan_complete"],
        "has_more": result["next"] is not None,
        "truncated": False,
    }
    remaining = MAX_BYTES

    def reserve(fragment):
        # The snapshot is JSON inside a JSON string. Count both byte limits.
        nonlocal remaining, wire_budget
        # Core stores control escapes as six bytes. Ignore literal backslashes.
        size = len(fragment.encode()) + 4 * len(
            re.findall(r"\\[bfnrt]", fragment.replace("\\\\", ""))
        )
        escaped = len(encode(fragment).encode()) - 2
        if size > remaining or escaped > wire_budget:
            return False
        remaining -= size
        wire_budget -= escaped
        return True

    if not reserve(encode(view)):
        return ""
    for row in rows[:50]:
        captured = {
            "record_id": row["record_id"],
            "revision": row["revision"],
            "values": {key: row["document"].get(key) for key in columns},
        }
        if not reserve(("," if view["rows"] else "") + encode(captured)):
            break
        view["rows"].append(captured)
    view["truncated"] = len(view["rows"]) != len(rows)
    # Spend space on unprojected display labels only after fitting the selected rows.
    for captured in view["rows"] if labels else ():
        selector, label = labels.get(captured["record_id"], ("", None))
        if selector.removeprefix("/") in columns or not (
            isinstance(label, str) and 0 < len(label) <= 256
        ):
            continue
        if reserve("," + encode({"record_label": label})[1:-1]):
            captured["record_label"] = label
    return encode(view)
