"""Plugin-owned logical operations using only the granted record-service API."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .language import (
    MAX_READS,
    MAX_SCAN,
    MISSING,
    language_description,
    matches,
    normalize,
    parse,
    plain,
    reject,
    validate_where,
)


def execute(statement: str, service: Any, *, presentation_names=None) -> dict[str, Any]:
    command = parse(statement)
    catalog = service.describe()
    definitions = {item["record_type_id"]: item for item in catalog["record_types"]}
    operation = command["operation"]
    record_type = command.get("record_type_id")
    if record_type is not None and record_type not in definitions:
        reject("record_type_not_declared")
    if operation == "schema":
        types = list(definitions.values()) if record_type is None else [definitions[record_type]]
        return {
            "status": "completed",
            "record_types": plain(types),
            "dml": language_description(),
        }
    if operation == "select":
        selection = Selection(service, definitions, command)
        result = selection.execute()
        label_field = definitions[record_type].get("display", {}).get("label_field")
        if presentation_names is not None and isinstance(label_field, str):
            for row in result["rows"]:
                original = selection.cache[record_type, row["record_id"]]
                if original.get("label"):
                    presentation_names[row["record_id"]] = (label_field, original["label"])
        return result
    if operation == "report":
        from .reports import save_report

        return save_report(command, service, definitions, Selection)
    if record_type == "crm.query_report.v2" and operation in ("insert", "update"):
        reject("reports_require_explicit_report_operation")
    arguments = {key: value for key, value in command.items() if key != "operation"}
    # Host schema/reference checks, current authority, durable action identity and
    # compare-and-set belong to the existing record service. Never retry here.
    mutation = {
        "insert": service.create,
        "update": service.replace,
        "delete": service.tombstone,
    }[operation]
    return {"status": "mutation_result", "result": plain(mutation(**arguments))}


class Selection:
    def __init__(
        self,
        service: Any,
        definitions: Mapping[str, Any],
        command: dict[str, Any],
        *,
        max_reads: int = MAX_READS,
    ):
        self.max_reads = max_reads
        self.service = service
        self.definitions = definitions
        self.command = command
        self.record_type = command["record_type_id"]
        self.cache: dict[tuple[str, str], Any] = {}
        self.corpus_revision: int | None = command.get("corpus_revision")
        self.read_count = 0
        self.reference_paths: set[str] = set()
        self.fields = command.get("fields")
        if self.fields is not None:
            if (
                type(self.fields) is not list
                or not 1 <= len(self.fields) <= 32
                or any(type(item) is not str for item in self.fields)
            ):
                reject("invalid_fields")
            if len(set(self.fields)) != len(self.fields):
                reject("invalid_fields")
            for field in self.fields:
                self.check_path(field)
        self.order = command.get("order_by", [])
        if type(self.order) is not list or len(self.order) > 4:
            reject("invalid_order")
        for item in self.order:
            if (
                type(item) is not dict
                or set(item) != {"field", "direction"}
                or item["direction"] not in ("asc", "desc")
            ):
                reject("invalid_order")
            self.check_path(item["field"])
        if "where" in command:
            validate_where(command["where"], self.check_path)

    def check_path(self, field: str) -> None:
        if type(field) is not str or not field or len(field) > 255:
            reject("field_not_declared")
        parts = field.split(".")
        if len(parts) > 4:
            reject("reference_depth_exceeded")
        definition = self.definitions[self.record_type]
        for index, part in enumerate(parts):
            if part not in definition["record_schema"]["properties"]:
                reject("field_not_declared")
            if index < len(parts) - 1:
                references = {
                    ref["field"]: ref["target_record_type_id"]
                    for ref in definition["record_references"]
                    if "field" in ref
                }
                target = references.get(part)
                if target not in self.definitions:
                    reject("reference_not_declared")
                self.reference_paths.add(".".join(parts[: index + 1]))
                definition = self.definitions[target]

    def observe_revision(self, result: Mapping[str, Any]) -> None:
        revision = result["corpus_revision"]
        if self.corpus_revision is None:
            self.corpus_revision = revision
        elif self.corpus_revision != revision:
            reject("corpus_changed_restart_selection")

    def read(self, record_type: str, record_id: str) -> Any:
        key = record_type, record_id
        if key not in self.cache:
            if self.read_count >= self.max_reads:
                reject("query_read_budget_exceeded")
            self.read_count += 1
            result = self.service.read(record_type_id=record_type, record_id=record_id)
            if result is not None:
                self.observe_revision(result)
            self.cache[key] = result
        return self.cache[key]

    def resolve(self, record: Mapping[str, Any], field: str) -> Any:
        parts = field.split(".")
        current = record
        definition = self.definitions[self.record_type]
        for index, part in enumerate(parts):
            value = current["document"].get(part, MISSING)
            if index == len(parts) - 1 or value is MISSING or value is None:
                return value
            references = {
                ref["field"]: ref["target_record_type_id"]
                for ref in definition["record_references"]
                if "field" in ref
            }
            target = references[part]
            current = self.read(target, value)
            if current is None or current["lifecycle_state"] != "active":
                return MISSING
            definition = self.definitions[target]
        raise AssertionError("Validated field path had no terminal field")

    def execute(self) -> dict[str, Any]:
        rows = []
        scanned = 0
        start_cursor = self.command.get("cursor")
        cursor = start_cursor
        window_size = min(MAX_SCAN, self.max_reads // (1 + len(self.reference_paths)))
        if window_size < 1:
            reject("selection_reference_budget_exceeded")
        page = self.service.query(record_type_id=self.record_type, limit=window_size, cursor=cursor)
        self.observe_revision(page)
        for summary in page["records"]:
            scanned += 1
            record = self.read(self.record_type, summary["record_id"])
            if (
                record is None
                or record["revision"] != summary["revision"]
                or record["lifecycle_state"] != "active"
            ):
                reject("corpus_changed_restart_selection")

            def resolve(field, record=record):
                return self.resolve(record, field)

            if "where" not in self.command or matches(self.command["where"], resolve):
                rows.append(record)
        cursor = page.get("next_cursor")
        if cursor is not None and (not scanned or cursor == start_cursor):
            reject("invalid_service_pagination")
        # Each query window has a deterministic record-id tie break. Explicit
        # order never claims to sort a not-yet-read remainder of the corpus.
        rows.sort(key=lambda row: row["record_id"])
        for ordering in reversed(self.order):
            rows.sort(
                key=lambda row: self.sort_key(self.resolve(row, ordering["field"])),
                reverse=ordering["direction"] == "desc",
            )
        offset = self.command.get("offset", 0)
        limit = self.command.get("limit", 25)
        selected = rows[offset : offset + limit]
        end = offset + len(selected)
        continuation = None
        if end < len(rows):
            continuation = {
                "cursor": start_cursor,
                "offset": end,
                "corpus_revision": self.corpus_revision,
            }
        elif cursor is not None:
            continuation = {
                "cursor": cursor,
                "offset": 0,
                "corpus_revision": self.corpus_revision,
            }
        projected = [self.project(row) for row in selected]
        # A missing reference has no read result carrying a revision. Recheck
        # the corpus after all reads so disappearing references cannot mix epochs.
        self.observe_revision(
            self.service.query(record_type_id=self.record_type, limit=1, cursor=None)
        )
        return {
            "status": "completed",
            "record_type_id": self.record_type,
            "rows": projected,
            "scanned": scanned,
            "matched_in_window": len(rows),
            "scan_complete": cursor is None,
            "order_scope": "scanned_window",
            "corpus_revision": self.corpus_revision,
            "next": continuation,
        }

    @staticmethod
    def sort_key(value: Any) -> tuple[Any, ...]:
        if value is MISSING or value is None:
            return (0, "")
        if type(value) is bool:
            return (1, value)
        if type(value) in (int, float):
            return (2, value)
        if isinstance(value, str):
            return (3, normalize(value, "folded"), value)
        reject("order_requires_scalar_field")

    def project(self, row: Mapping[str, Any]) -> dict[str, Any]:
        document = row["document"]
        if self.fields is not None:
            document = {}
            for field in self.fields:
                value = self.resolve(row, field)
                document[field] = None if value is MISSING else value
        return {
            "record_id": row["record_id"],
            "revision": row["revision"],
            "document": plain(document),
        }
