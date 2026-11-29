"""The ``ha_records`` typed read tool (design section 9).

The tool never receives the token and never reaches the network: every read
goes through the host's ``domain.records.service.v1``, which routes it to the
selected record authority. It has no write operation. Query pages carry only
labels and summaries, so ``list`` filters on the entity summary, whose last
line is the place digest (a JSON array of area, device and unit).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from ha_runtime.records import ENTITY, HISTORY_DAY, INSTANCE, history_day_key, record_id

OPERATIONS = ("schema", "list", "get", "history")
PAGE_SIZE = 32
MAX_PAGES = 32
CALL_BUDGET = 62
MAX_GET = 20
MAX_DATES = 7
MAX_LIST_ROWS = 200
RESULT_BUDGET_BYTES = 48 * 1_024
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_ENTITY_ID = re.compile(r"[a-z0-9_]+\.[a-z0-9_]+")
_DOMAIN = re.compile(r"[a-z0-9_]{1,64}")
_DOCUMENT_DROP = frozenset({"identity_key", "instance_record_id", "registry_id", "digest"})


class ToolRejected(ValueError):
    """A request the tool refuses before any service call; the text is fixed."""


class _Budget:
    def __init__(self, service: Any) -> None:
        self.service = service
        self.calls = 0

    def call(self, method: str, **arguments: Any) -> Any:
        if self.calls >= CALL_BUDGET:
            raise _Exhausted
        self.calls += 1
        # The host returns frozen JSON containers; work on plain values.
        return _plain(getattr(self.service, method)(**arguments))


class _Exhausted(Exception):
    pass


def handle(request: Any, context: Any) -> dict[str, Any]:
    from branespace.plugin_api.runtime.domain_records.service_v1 import DomainRecordServiceV1

    result = run(request.payload["request_json"], DomainRecordServiceV1(context))
    context.complete(
        {
            "settlement": "succeeded",
            "effect_certainty": "no_effect",
            "failure_kind": None,
            "recovery": "engine_may_replan",
            "diagnostic_code": None,
        }
    )
    return {"schema_version": 1, "result_json": encode(result)}


def run(request_json: str, service: Any) -> dict[str, Any]:
    try:
        request = _request(request_json)
    except ToolRejected as failure:
        result = _envelope("invalid", ok=False, notes=[str(failure)])
        result["coverage"]["service_calls"] = 0
        return result
    budget = _Budget(service)
    operation = request["operation"]
    handlers: dict[str, Callable[[_Budget, Mapping[str, Any]], dict[str, Any]]] = {
        "schema": _schema,
        "list": _list,
        "get": _get,
        "history": _history,
    }
    try:
        result = handlers[operation](budget, request)
    except _Exhausted:
        result = _envelope(
            operation, ok=False, notes=["The per-call read budget ran out before an answer."]
        )
    except Exception:
        # Host service failures carry no Home Assistant text; neither does this note.
        result = _envelope(
            operation,
            ok=False,
            notes=["Home Assistant records are unavailable right now. Try again later."],
        )
    result["coverage"]["service_calls"] = budget.calls
    return result


def encode(result: Mapping[str, Any]) -> str:
    text = json.dumps(result, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    if len(text.encode("utf-8")) <= RESULT_BUDGET_BYTES:
        return text
    trimmed = dict(result)
    trimmed["data"] = None
    trimmed["ok"] = False
    trimmed["notes"] = list(result.get("notes", ())) + ["The result exceeded its size budget."]
    return json.dumps(trimmed, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def parse_entity_summary(record: Mapping[str, Any]) -> dict[str, str] | None:
    """Recover entity fields from a query row's label and summary lines.

    Summary fields: identity_key, entity_id, domain, state, unit, availability,
    observed_at, digest. Core skips empty values, so only the state and unit
    lines can be absent; the digest says whether a unit exists.
    """
    summary, label = record.get("summary"), record.get("label")
    if type(summary) is not str or type(label) is not str:
        return None
    lines = summary.split("\n")
    if len(lines) < 6:
        return None
    try:
        place = json.loads(lines[-1])
    except ValueError:
        return None
    if not isinstance(place, list) or len(place) != 3 or not all(type(i) is str for i in place):
        return None
    area, device, unit = place
    middle = lines[3:-3]
    if len(middle) not in ((1, 2) if unit else (0, 1)):
        return None
    state = middle[0] if len(middle) == (2 if unit else 1) else ""
    entity_id = lines[1]
    if _ENTITY_ID.fullmatch(entity_id) is None or lines[2] != entity_id.partition(".")[0]:
        return None
    return {
        "area": area,
        "availability": lines[-3],
        "device": device,
        "domain": lines[2],
        "entity_id": entity_id,
        "identity_key": lines[0],
        "name": label,
        "observed_at": lines[-2],
        "record_id": str(record.get("record_id", "")),
        "state": state,
        "unit": unit,
    }


# Operations -----------------------------------------------------------------------


def _schema(budget: _Budget, request: Mapping[str, Any]) -> dict[str, Any]:
    described = budget.call("describe")
    types = []
    for item in described.get("record_types", ()):
        schema = item.get("record_schema", {})
        properties = schema.get("properties", {})
        types.append(
            {
                "fields": {name: value.get("type") for name, value in properties.items()},
                "label_field": item.get("display", {}).get("label_field"),
                "record_type_id": item.get("record_type_id"),
                "required": list(schema.get("required", ())),
            }
        )
    result = _envelope("schema", ok=True)
    result["data"] = {"operations": list(OPERATIONS), "record_types": types}
    result["coverage"]["complete"] = True
    return result


def _list(budget: _Budget, request: Mapping[str, Any]) -> dict[str, Any]:
    domain = request.get("domain")
    area = request.get("area", "").casefold()
    text = request.get("query", "").casefold()
    limit = request.get("limit", 50)
    rows: list[dict[str, str]] = []
    scanned, pages, complete, observed = 0, 0, False, None
    cursor = None
    while pages < MAX_PAGES:
        page = _page(budget, cursor)
        pages += 1
        records = list(page.get("records", ()))
        stopped_early = False
        for index, record in enumerate(records):
            entity = parse_entity_summary(record)
            if entity is None:
                continue
            scanned += 1
            observed = observed or entity["observed_at"]
            if domain and entity["domain"] != domain:
                continue
            if area and area not in entity["area"].casefold():
                continue
            haystack = " ".join(
                (entity["name"], entity["entity_id"], entity["area"], entity["device"])
            ).casefold()
            if text and text not in haystack:
                continue
            rows.append({key: value for key, value in entity.items() if key not in _LIST_DROP})
            if len(rows) >= limit:
                stopped_early = index < len(records) - 1
                break
        cursor = page.get("next_cursor")
        if len(rows) >= limit:
            complete = not cursor and not stopped_early
            break
        if not cursor:
            complete = True
            break
    result = _envelope("list", ok=True, observed_at=observed)
    result["data"] = {"entities": rows, "returned": len(rows)}
    result["coverage"] |= {"complete": complete, "entities_scanned": scanned, "pages": pages}
    if not complete:
        result["notes"].append(
            "Coverage is partial: more entities may match. Narrow the filters or raise the limit."
        )
    return result


def _get(budget: _Budget, request: Mapping[str, Any]) -> dict[str, Any]:
    wanted = list(dict.fromkeys(request["entity_ids"]))
    found, complete, pages = _resolve(budget, set(wanted))
    entities, missing, observed = [], [], None
    used = 0
    for entity_id in wanted:
        entity = found.get(entity_id)
        if entity is None:
            missing.append(entity_id)
            continue
        record = budget.call("read", record_type_id=ENTITY, record_id=entity["record_id"])
        if record is None:
            missing.append(entity_id)
            continue
        document = {
            key: value
            for key, value in dict(record.get("document", {})).items()
            if key not in _DOCUMENT_DROP
        }
        observed = observed or document.get("observed_at")
        size = _size(document)
        if used + size > RESULT_BUDGET_BYTES - 8_192 and "recent_24h" in document:
            block = dict(document["recent_24h"])
            block["points"] = []
            block["points_omitted"] = True
            document["recent_24h"] = block
            size = _size(document)
        if used + size > RESULT_BUDGET_BYTES - 4_096:
            missing.append(entity_id)
            continue
        used += size
        entities.append(document)
    result = _envelope("get", ok=True, observed_at=observed)
    result["data"] = {"entities": entities, "not_found": missing}
    result["coverage"] |= {"complete": complete, "pages": pages}
    if missing:
        result["notes"].append(
            "Entities in not_found are unknown, out of scope, withheld, or did not fit this reply."
        )
    if not complete:
        result["notes"].append("The entity scan stopped before covering every entity.")
    return result


def _history(budget: _Budget, request: Mapping[str, Any]) -> dict[str, Any]:
    instance = budget.call("query", record_type_id=INSTANCE, limit=1)
    instance_rows = instance.get("records", ())
    if not instance_rows:
        return _envelope("history", ok=False, notes=["The Home Assistant instance is unavailable."])
    instance_id = str(instance_rows[0]["record_id"])
    found, complete, pages = _resolve(budget, {request["entity_id"]})
    entity = found.get(request["entity_id"])
    days, missing, used = [], [], 0
    for date in request["dates"]:
        if entity is None:
            missing.append(date)
            continue
        identifier = record_id(
            instance_id, HISTORY_DAY, history_day_key(entity["identity_key"], date)
        )
        record = budget.call("read", record_type_id=HISTORY_DAY, record_id=identifier)
        if record is None:
            missing.append(date)
            continue
        document = dict(record.get("document", {}))
        size = _size(document)
        if used + size > RESULT_BUDGET_BYTES - 4_096:
            document["points"] = []
            document["points_omitted"] = True
            size = _size(document)
        used += size
        days.append(document)
    result = _envelope("history", ok=True)
    result["data"] = {"days": days, "entity_id": request["entity_id"], "not_found": missing}
    result["coverage"] |= {"complete": complete, "pages": pages}
    if missing:
        result["notes"].append(
            "Dates in not_found have no numeric history here: the entity is unknown, not "
            "numeric right now, out of scope, or the date is outside the last seven UTC dates."
        )
    return result


# Helpers ----------------------------------------------------------------------------

_LIST_DROP = frozenset({"identity_key", "record_id", "observed_at"})


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, str | int | float | bool) or value is None:
        return value
    if isinstance(value, Sequence):
        return [_plain(item) for item in value]
    raise ValueError("service value is not JSON")


def _size(value: Any) -> int:
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def _page(budget: _Budget, cursor: str | None) -> Mapping[str, Any]:
    arguments: dict[str, Any] = {"record_type_id": ENTITY, "limit": PAGE_SIZE}
    if cursor is not None:
        arguments["cursor"] = cursor
    page = budget.call("query", **arguments)
    if not isinstance(page, Mapping):
        raise ValueError("page invalid")
    return page


def _resolve(budget: _Budget, wanted: set[str]) -> tuple[dict[str, dict[str, str]], bool, int]:
    """Find entity ids on query pages, which are ordered by entity id."""
    found: dict[str, dict[str, str]] = {}
    last_wanted = max(wanted)
    cursor, pages = None, 0
    while pages < MAX_PAGES:
        page = _page(budget, cursor)
        pages += 1
        last_seen = ""
        for record in page.get("records", ()):
            entity = parse_entity_summary(record)
            if entity is None:
                continue
            last_seen = entity["entity_id"]
            if entity["entity_id"] in wanted:
                found[entity["entity_id"]] = entity
        cursor = page.get("next_cursor")
        if not cursor or len(found) == len(wanted) or last_seen > last_wanted:
            return found, True, pages
    return found, False, pages


def _request(request_json: Any) -> dict[str, Any]:
    if type(request_json) is not str or len(request_json) > 4_096:
        raise ToolRejected("request_json must be a JSON object of at most 4096 characters.")
    try:
        value = json.loads(request_json)
    except ValueError:
        raise ToolRejected("request_json is not valid JSON.") from None
    if not isinstance(value, dict) or value.get("operation") not in OPERATIONS:
        raise ToolRejected("operation must be one of: schema, list, get, history.")
    operation = value["operation"]
    allowed = {
        "schema": {"operation"},
        "list": {"operation", "domain", "area", "query", "limit"},
        "get": {"operation", "entity_ids"},
        "history": {"operation", "entity_id", "dates"},
    }[operation]
    if set(value) - allowed:
        raise ToolRejected(f"Unknown fields for {operation}: use only {sorted(allowed)}.")
    if operation == "list":
        for name in ("domain", "area", "query"):
            if name in value and (type(value[name]) is not str or len(value[name]) > 160):
                raise ToolRejected(f"{name} must be text of at most 160 characters.")
        if "domain" in value and _DOMAIN.fullmatch(value["domain"]) is None:
            raise ToolRejected("domain must be a Home Assistant domain such as light or sensor.")
        limit = value.get("limit", 50)
        if type(limit) is not int or not 1 <= limit <= MAX_LIST_ROWS:
            raise ToolRejected(f"limit must be an integer from 1 to {MAX_LIST_ROWS}.")
    if operation == "get":
        ids = value.get("entity_ids")
        if (
            not isinstance(ids, list)
            or not 1 <= len(ids) <= MAX_GET
            or not all(type(item) is str and _ENTITY_ID.fullmatch(item) for item in ids)
        ):
            raise ToolRejected(f"entity_ids must list 1 to {MAX_GET} entity ids.")
    if operation == "history":
        entity_id, dates = value.get("entity_id"), value.get("dates")
        if type(entity_id) is not str or _ENTITY_ID.fullmatch(entity_id) is None:
            raise ToolRejected("entity_id must be one entity id such as sensor.kitchen.")
        if (
            not isinstance(dates, list)
            or not 1 <= len(dates) <= MAX_DATES
            or not all(type(item) is str and _DATE.fullmatch(item) for item in dates)
        ):
            raise ToolRejected("dates must list 1 to 7 UTC dates as YYYY-MM-DD.")
        value["dates"] = list(dict.fromkeys(dates))
    return value


def _envelope(
    operation: str, *, ok: bool, notes: list[str] | None = None, observed_at: Any = None
) -> dict[str, Any]:
    return {
        "coverage": {"complete": False},
        "data": None,
        "notes": list(notes or ()),
        "observed_at": observed_at,
        "ok": ok,
        "operation": operation,
    }


__all__ = (
    "CALL_BUDGET",
    "MAX_PAGES",
    "OPERATIONS",
    "PAGE_SIZE",
    "RESULT_BUDGET_BYTES",
    "ToolRejected",
    "encode",
    "handle",
    "parse_entity_summary",
    "run",
)
