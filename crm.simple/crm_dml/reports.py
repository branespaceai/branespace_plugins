"""Explicitly saved, bounded historical contact reports owned by Simple CRM."""

from __future__ import annotations

import json
from collections import Counter
from uuid import UUID

from .language import plain, reject
from .report_query import snapshot

REPORT_TYPE = "crm.query_report.v2"
SOURCE_TYPE = "crm.contact.v2"
SELECTED_FIELDS = ["full_name", "lifecycle_stage", "job_title"]
MAX_REPORT_BYTES = 24_576
MAX_SAFE_INTEGER = 9_007_199_254_740_991


def compact(value) -> str:
    return json.dumps(plain(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def captured_row(row):
    identity, revision, fields = row["record_id"], row["revision"], row["document"]
    try:
        valid_id = str(UUID(identity)) == identity
    except ValueError, TypeError, AttributeError:
        valid_id = False
    if not valid_id or type(revision) is not int or not 1 <= revision <= MAX_SAFE_INTEGER:
        reject("invalid_report_source_identity")
    name, stage = fields.get("full_name"), fields.get("lifecycle_stage")
    if (
        type(name) is not str
        or not 1 <= len(name) <= 160
        or stage not in ("lead", "qualified", "customer", "other")
    ):
        reject("invalid_report_source_document")
    result = {
        "record_id": identity,
        "revision": revision,
        "full_name": name,
        "lifecycle_stage": stage,
    }
    title = fields.get("job_title")
    if title is not None:
        if type(title) is not str or len(title) > 160:
            reject("invalid_report_source_document")
        result["job_title"] = title
    return result


def save_report(command, service, definitions, selection_type):
    if REPORT_TYPE not in definitions or SOURCE_TYPE not in definitions:
        reject("record_type_not_declared")
    selection = {
        "operation": "select",
        **command["select"],
        "fields": SELECTED_FIELDS,
        "limit": command["select"].get("limit", 50),
    }
    if len(compact(selection).encode("utf-8")) > 4096:
        reject("report_query_too_large")
    # Reserve the 64th granted host call for one create after describe, two
    # query calls and at most 60 record reads. Selection never retries.
    prepared = selection_type(service, definitions, selection, max_reads=60)
    query = snapshot(selection)
    result = prepared.execute()
    rows = [captured_row(row) for row in result["rows"]]
    if len({row["record_id"] for row in rows}) != len(rows):
        reject("invalid_report_source_identity")
    complete = result["scan_complete"] and result["next"] is None
    stages = Counter(row["lifecycle_stage"] for row in rows)
    summary = (
        "Historical contact report: "
        f"{len(rows)} captured, {result['matched_in_window']} matched among "
        f"{result['scanned']} scanned. {'Complete selection' if complete else 'Partial selection'}. "
        + "; ".join(f"{stage}: {stages[stage]}" for stage in sorted(stages))
        + f". {command['title']}. {command['query_description']}"
    )
    # Preserve coverage even when non-ASCII description text reaches its limit.
    summary = summary.encode("utf-8")[:1800].decode("utf-8", errors="ignore")
    document = {
        "schema_version": 2,
        "title": command["title"],
        "query_description": command["query_description"],
        "source_record_type": SOURCE_TYPE,
        "query": query,
        "row_projection": "crm.contact.summary.v1",
        "source_corpus_revision": result["corpus_revision"],
        "selected_fields": SELECTED_FIELDS,
        "scanned": result["scanned"],
        "matched_in_window": result["matched_in_window"],
        "returned_count": len(rows),
        "offset": 0,
        "limit": selection["limit"],
        "order_scope": result["order_scope"],
        "scan_complete": result["scan_complete"],
        "complete": complete,
        "has_more": result["next"] is not None,
        "rows": rows,
        "semantic_summary": summary,
    }
    if len(compact(document).encode("utf-8")) > MAX_REPORT_BYTES:
        reject("report_too_large_reduce_limit")
    # This later transaction persists a snapshot; it is not atomic with the
    # source query. An unknown create must propagate without retry or receipt.
    mutation = service.create(record_type_id=REPORT_TYPE, document=document)
    return {
        "status": "mutation_result",
        "result": plain(mutation),
        "report": {
            "record_type_id": REPORT_TYPE,
            "title": command["title"],
            "returned_count": len(rows),
            "complete": complete,
            "has_more": document["has_more"],
        },
    }
