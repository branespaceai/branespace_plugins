"""Bounded logical-record DML syntax, independent of storage and the host SDK."""

from __future__ import annotations

import json
import math
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

MAX_REQUEST_BYTES = 32_768
MAX_RESULT_BYTES = 65_536
MAX_SCAN = 50
MAX_READS = 61
OPERATIONS = ("schema", "select", "insert", "update", "delete", "report")
COMPARISONS = (
    "eq",
    "ne",
    "lt",
    "le",
    "gt",
    "ge",
    "in",
    "contains",
    "starts_with",
    "is_null",
)
MISSING = object()
COUNT_GUIDANCE = (
    'For total contacts use {"operation":"select","record_type_id":"crm.contact.v2",'
    '"fields":["lifecycle_stage"],"limit":50}. Omit where unless a filter is requested. '
    "Active records already exclude deleted entries. Follow next unchanged until null. "
    "Count each returned row once, never scanned or repeated matched_in_window counts."
)


class DmlRejected(ValueError):
    """A content-free, safe-to-disclose language or bounded-query failure."""


def reject(code: str = "invalid_statement") -> None:
    raise DmlRejected(code)


def plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, str | bytes):
        return [plain(item) for item in value]
    return value


def encode(value: Any) -> str:
    result = json.dumps(
        plain(value),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    if len(result.encode("utf-8")) > MAX_RESULT_BYTES:
        reject("result_too_large_reduce_fields_or_limit")
    return result


def _object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            reject("duplicate_json_key")
        result[key] = value
    return result


def parse(text: str) -> dict[str, Any]:
    if type(text) is not str:
        reject()
    try:
        if len(text.encode("utf-8")) > MAX_REQUEST_BYTES:
            reject("statement_too_large")
        value = json.loads(text, object_pairs_hook=_object, parse_constant=lambda _: reject())
    except UnicodeError, json.JSONDecodeError, RecursionError:
        reject()
    nodes = 0

    def bounded(item: Any, depth: int = 0) -> None:
        nonlocal nodes
        nodes += 1
        if nodes > 2048 or depth > 12:
            reject("statement_too_complex")
        if isinstance(item, dict):
            for key, child in item.items():
                bounded(key, depth + 1)
                bounded(child, depth + 1)
        elif isinstance(item, list):
            for child in item:
                bounded(child, depth + 1)
        elif isinstance(item, str):
            try:
                item.encode("utf-8")
            except UnicodeError:
                reject()
        elif type(item) is int and abs(item) > 9_007_199_254_740_991:
            reject("integer_out_of_range")
        elif type(item) is float and not math.isfinite(item):
            reject()

    bounded(value)
    if type(value) is not dict or value.get("operation") not in OPERATIONS:
        reject()
    operation = value["operation"]
    fields = {
        "schema": ({"operation"}, {"record_type_id"}),
        "select": (
            {"operation", "record_type_id"},
            {
                "where",
                "fields",
                "order_by",
                "limit",
                "cursor",
                "offset",
                "corpus_revision",
            },
        ),
        "report": ({"operation", "title", "query_description", "select"}, set()),
        "insert": ({"operation", "record_type_id", "document"}, set()),
        "update": (
            {
                "operation",
                "record_type_id",
                "record_id",
                "expected_revision",
                "document",
            },
            set(),
        ),
        "delete": (
            {"operation", "record_type_id", "record_id", "expected_revision"},
            set(),
        ),
    }
    required, optional = fields[operation]
    if not required <= value.keys() or value.keys() - required - optional:
        reject()
    for name in ("record_type_id", "record_id"):
        if name in value and (
            type(value[name]) is not str or not value[name] or len(value[name]) > 255
        ):
            reject()
    if "expected_revision" in value and (
        type(value["expected_revision"]) is not int or value["expected_revision"] < 1
    ):
        reject()
    if "document" in value and type(value["document"]) is not dict:
        reject()
    if operation == "select":
        for name, low, high in (("limit", 1, 50), ("offset", 0, MAX_SCAN)):
            if name in value and (type(value[name]) is not int or not low <= value[name] <= high):
                reject()
        if (
            "cursor" in value
            and value["cursor"] is not None
            and (
                type(value["cursor"]) is not str
                or not value["cursor"]
                or len(value["cursor"]) > 16_384
            )
        ):
            reject()
        if "corpus_revision" in value and (
            type(value["corpus_revision"]) is not int or value["corpus_revision"] < 0
        ):
            reject()
        if value.get("offset", 0) and "corpus_revision" not in value:
            reject("continuation_requires_corpus_revision")
    if operation == "report":
        for name, maximum in (("title", 160), ("query_description", 512)):
            if (
                type(value[name]) is not str
                or not value[name].strip()
                or len(value[name]) > maximum
            ):
                reject("invalid_report_description")
        selection = value["select"]
        if (
            type(selection) is not dict
            or selection.get("record_type_id") != "crm.contact.v2"
            or selection.keys() - {"record_type_id", "where", "order_by", "limit"}
        ):
            reject("invalid_report_selection")
        if "limit" in selection and (
            type(selection["limit"]) is not int or not 1 <= selection["limit"] <= 50
        ):
            reject("invalid_report_selection")
    return value


def normalize(value: Any, mode: str) -> Any:
    if mode == "exact" or not isinstance(value, str):
        return value
    normalized = unicodedata.normalize("NFKD", value).casefold()
    return "".join(char for char in normalized if not unicodedata.combining(char))


def compare(actual: Any, predicate: Mapping[str, Any]) -> bool:
    operator = predicate["op"]
    value = predicate.get("value")
    if operator == "is_null":
        return (actual is MISSING or actual is None) == value
    if actual is MISSING or actual is None:
        return False
    mode = predicate.get("text", "exact")
    actual = normalize(actual, mode)
    if operator == "in":
        return any(_equal(actual, normalize(item, mode)) for item in value)
    value = normalize(value, mode)
    if operator == "eq":
        return _equal(actual, value)
    if operator == "ne":
        return not _equal(actual, value)
    if operator in ("contains", "starts_with"):
        if isinstance(actual, str) and isinstance(value, str):
            return value in actual if operator == "contains" else actual.startswith(value)
        if (
            operator == "contains"
            and isinstance(actual, Sequence)
            and not isinstance(actual, str | bytes)
        ):
            return any(_equal(normalize(item, mode), value) for item in actual)
        return False
    if not _same_kind(actual, value) or type(actual) not in (str, int, float):
        return False
    return {
        "lt": actual < value,
        "le": actual <= value,
        "gt": actual > value,
        "ge": actual >= value,
    }[operator]


def _same_kind(first: Any, second: Any) -> bool:
    return type(first) is type(second) or (
        type(first) in (int, float) and type(second) in (int, float)
    )


def _equal(first: Any, second: Any) -> bool:
    return _same_kind(first, second) and first == second


def validate_where(value: Any, check_path, depth: int = 0) -> None:
    if type(value) is not dict or depth > 6:
        reject("invalid_predicate")
    if set(value) in ({"and"}, {"or"}):
        terms = next(iter(value.values()))
        if type(terms) is not list or not 1 <= len(terms) <= 16:
            reject("invalid_predicate")
        for term in terms:
            validate_where(term, check_path, depth + 1)
    elif set(value) == {"not"}:
        validate_where(value["not"], check_path, depth + 1)
    else:
        if not {"field", "op", "value"} <= value.keys() or value.keys() - {
            "field",
            "op",
            "value",
            "text",
        }:
            reject("invalid_predicate")
        check_path(value["field"])
        if value["op"] not in COMPARISONS or value.get("text", "exact") not in (
            "exact",
            "folded",
        ):
            reject("invalid_predicate")
        if value["op"] == "is_null" and type(value["value"]) is not bool:
            reject("invalid_predicate")
        if value["op"] == "in" and (type(value["value"]) is not list or len(value["value"]) > 64):
            reject("invalid_predicate")
        if value["op"] != "in" and isinstance(value["value"], dict | list):
            reject("invalid_predicate")


def matches(value: Mapping[str, Any], resolve) -> bool:
    if "and" in value:
        return all(matches(term, resolve) for term in value["and"])
    if "or" in value:
        return any(matches(term, resolve) for term in value["or"])
    if "not" in value:
        return not matches(value["not"], resolve)
    return compare(resolve(value["field"]), value)


def language_description() -> dict[str, Any]:
    return {
        "language": "logical_record_dml.v1",
        "operations": list(OPERATIONS),
        "predicate_operators": list(COMPARISONS),
        "boolean_predicates": ["and", "or", "not"],
        "text_modes": ["exact", "folded"],
        "field_paths": "Declared fields, or dot-separated declared outgoing references (maximum three hops).",
        "selection": (
            "Active records only. At most 50 records per scan window; reference paths "
            "reduce the window to fit 64 host calls. Order applies within that window. "
            "Follow next unchanged until null before claiming exhaustive results."
        ),
        "counting": COUNT_GUIDANCE,
        "mutations": (
            "One record per statement. Update completely replaces the document at "
            "expected_revision. Delete is a logical tombstone. Never retry an uncertain outcome."
        ),
        "reports": (
            "Use report only when asked to save an interactive contact report or chart. "
            "It persists one historical snapshot of at most 50 contacts, with names, lifecycle "
            "stages and job titles. The inner select accepts crm.contact.v2, where, order_by "
            "and limit only; it captures the first bounded window and exposes coverage. "
            "It does not refresh itself or prove a complete corpus when incomplete. "
            "Report documents cannot be inserted or updated directly. Plain select never saves."
        ),
        "syntax": {
            "report": {
                "operation": "report",
                "title": "Contact cohort",
                "query_description": "Contacts matching the requested criteria",
                "select": {"record_type_id": "crm.contact.v2", "limit": 50},
            },
            "schema": {"operation": "schema"},
            "select": {
                "operation": "select",
                "record_type_id": "TYPE",
                "where": {
                    "field": "FIELD",
                    "op": "eq",
                    "value": "VALUE",
                    "text": "folded",
                },
                "fields": ["FIELD"],
                "order_by": [{"field": "FIELD", "direction": "asc"}],
                "limit": 25,
            },
            "insert": {"operation": "insert", "record_type_id": "TYPE", "document": {}},
            "update": {
                "operation": "update",
                "record_type_id": "TYPE",
                "record_id": "ID",
                "expected_revision": 1,
                "document": {},
            },
            "delete": {
                "operation": "delete",
                "record_type_id": "TYPE",
                "record_id": "ID",
                "expected_revision": 1,
            },
        },
    }
