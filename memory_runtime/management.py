"""Bounded, plugin-private Memory management operations."""

from __future__ import annotations

import base64
import binascii
import json
from collections.abc import Mapping
from typing import Any, NoReturn
from uuid import UUID

MAX_QUERY_LIMIT = 50
# Core's sealed provider-database facade returns at most 256 rows.  Reserve one
# row as continuation evidence so each searchable scan remains provably bounded.
MAX_QUERY_SCAN_CANDIDATES = 255
MAX_QUERY_RESPONSE_BYTES = 917_504
MAX_SEARCH_CHARACTERS = 256
MAX_CURSOR_CHARACTERS = 512
MAX_PROPOSITION_CHARACTERS = 8_192
MAX_CONTRACT_INTEGER = 9_007_199_254_740_991

_STABLE_FORGET_OUTCOMES = {
    "forgotten",
    "already_forgotten",
    "not_found",
    "revision_conflict",
}


class LocalVectorMemoryManagementError(RuntimeError):
    """Sanitized manager failure; private Memory text is never included."""


def query_items(request: Any, context: Any) -> dict[str, object]:
    """Return one bounded newest-first page of active current revisions."""

    try:
        limit, search, cursor = _query_inputs(request)
        rows = context.provider_database.with_transaction(
            lambda database: _query_candidate_window(
                database=database,
                limit=limit,
                search=search,
                cursor=cursor,
            )
        )
        scan_limit = MAX_QUERY_SCAN_CANDIDATES if search is not None else limit + 1
        has_unscanned_candidates = len(rows) > scan_limit
        scanned_items = [_item_from_row(row) for row in rows[:scan_limit]]
        matching_items = (
            [
                item
                for item in scanned_items
                if search.casefold() in str(item["text"]).casefold()
            ]
            if search is not None
            else scanned_items
        )
        items = matching_items[:limit]
        continuation_item: dict[str, object] | None = None
        if len(matching_items) > limit:
            continuation_item = items[-1]
        elif has_unscanned_candidates:
            continuation_item = scanned_items[-1]
        return _bounded_page_response(
            items=items,
            continuation_item=continuation_item,
        )
    except LocalVectorMemoryManagementError:
        raise
    except Exception:
        raise _failure() from None


def forget_item(request: Any, context: Any) -> dict[str, object]:
    """Idempotently deactivate one exact current Memory revision."""

    try:
        action_id, memory_id, memory_scope_id, expected_revision = _forget_inputs(
            request
        )
        outcome = context.provider_database.with_transaction(
            lambda database: _forget_item_transaction(
                database=database,
                action_id=action_id,
                memory_id=memory_id,
                memory_scope_id=memory_scope_id,
                expected_revision=expected_revision,
            )
        )
        return {"schema_version": 1, "outcome": outcome}
    except LocalVectorMemoryManagementError:
        raise
    except Exception:
        raise _failure() from None


def _query_candidate_window(
    *,
    database: Any,
    limit: int,
    search: str | None,
    cursor: tuple[int, str] | None,
) -> tuple[tuple[Any, ...], ...]:
    cursor_sequence = cursor[0] if cursor is not None else None
    cursor_memory_id = cursor[1] if cursor is not None else None
    candidate_limit = MAX_QUERY_SCAN_CANDIDATES + 1 if search is not None else limit + 1
    rows = database.fetch_all(
        """
        SELECT revision.memory_id,
               revision.memory_scope_id,
               revision.revision,
               revision.mutation_sequence,
               revision.proposition_text
        FROM memory_revisions AS revision
        JOIN memories AS memory
          ON memory.memory_scope_id = revision.memory_scope_id
         AND memory.memory_id = revision.memory_id
         AND memory.current_revision = revision.revision
        LEFT JOIN memory_item_tombstones AS tombstone
          ON tombstone.memory_scope_id = revision.memory_scope_id
         AND tombstone.memory_id = revision.memory_id
        WHERE tombstone.memory_id IS NULL
          AND (
              ? IS NULL
              OR revision.mutation_sequence < ?
              OR (
                  revision.mutation_sequence = ?
                  AND revision.memory_id < ?
              )
          )
        ORDER BY revision.mutation_sequence DESC, revision.memory_id DESC
        LIMIT ?
        """.strip(),
        (
            cursor_sequence,
            cursor_sequence,
            cursor_sequence,
            cursor_memory_id,
            candidate_limit,
        ),
    )
    if type(rows) is not tuple or len(rows) > candidate_limit:
        raise _failure()
    return rows


def _forget_item_transaction(
    *,
    database: Any,
    action_id: str,
    memory_id: str,
    memory_scope_id: str,
    expected_revision: int,
) -> str:
    replay = database.fetch_one(
        """
        SELECT memory_scope_id, memory_id, expected_revision, outcome
        FROM memory_item_forget_actions
        WHERE action_id = ?
        """.strip(),
        (action_id,),
    )
    if replay is not None:
        return _replayed_outcome(
            replay,
            memory_scope_id=memory_scope_id,
            memory_id=memory_id,
            expected_revision=expected_revision,
        )

    live_revectorization = database.fetch_one(
        """
        SELECT 1
        FROM memory_revectorizations
        WHERE memory_scope_id = ?
          AND state IN ('requested', 'building', 'ready')
        LIMIT 1
        """.strip(),
        (memory_scope_id,),
    )
    if live_revectorization is not None:
        if live_revectorization != (1,):
            raise _failure()
        return "revectorization_in_progress"

    memory_row = database.fetch_one(
        """
        SELECT current_revision
        FROM memories
        WHERE memory_scope_id = ? AND memory_id = ?
        """.strip(),
        (memory_scope_id, memory_id),
    )
    if memory_row is None:
        return _record_forget_action(
            database=database,
            action_id=action_id,
            memory_scope_id=memory_scope_id,
            memory_id=memory_id,
            expected_revision=expected_revision,
            outcome="not_found",
        )
    if type(memory_row) is not tuple or len(memory_row) != 1:
        raise _failure()
    current_revision = _require_revision(memory_row[0])
    if current_revision != expected_revision:
        return _record_forget_action(
            database=database,
            action_id=action_id,
            memory_scope_id=memory_scope_id,
            memory_id=memory_id,
            expected_revision=expected_revision,
            outcome="revision_conflict",
        )

    tombstone = database.fetch_one(
        """
        SELECT forgotten_revision
        FROM memory_item_tombstones
        WHERE memory_scope_id = ? AND memory_id = ?
        """.strip(),
        (memory_scope_id, memory_id),
    )
    if tombstone is not None:
        if (
            type(tombstone) is not tuple
            or len(tombstone) != 1
            or _require_revision(tombstone[0]) > current_revision
        ):
            raise _failure()
        return _record_forget_action(
            database=database,
            action_id=action_id,
            memory_scope_id=memory_scope_id,
            memory_id=memory_id,
            expected_revision=expected_revision,
            outcome="already_forgotten",
        )

    _record_forget_action(
        database=database,
        action_id=action_id,
        memory_scope_id=memory_scope_id,
        memory_id=memory_id,
        expected_revision=expected_revision,
        outcome="forgotten",
    )
    changed = database.execute(
        """
        INSERT INTO memory_item_tombstones (
            memory_scope_id, memory_id, forgotten_revision, forget_action_id
        ) VALUES (?, ?, ?, ?)
        """.strip(),
        (memory_scope_id, memory_id, expected_revision, action_id),
    )
    if changed != 1:
        raise _failure()
    return "forgotten"


def _record_forget_action(
    *,
    database: Any,
    action_id: str,
    memory_scope_id: str,
    memory_id: str,
    expected_revision: int,
    outcome: str,
) -> str:
    normalized_outcome = _require_one_of(outcome, _STABLE_FORGET_OUTCOMES)
    changed = database.execute(
        """
        INSERT INTO memory_item_forget_actions (
            action_id, memory_scope_id, memory_id, expected_revision, outcome
        ) VALUES (?, ?, ?, ?, ?)
        """.strip(),
        (
            action_id,
            memory_scope_id,
            memory_id,
            expected_revision,
            normalized_outcome,
        ),
    )
    if changed != 1:
        raise _failure()
    return normalized_outcome


def _replayed_outcome(
    row: Any,
    *,
    memory_scope_id: str,
    memory_id: str,
    expected_revision: int,
) -> str:
    if type(row) is not tuple or len(row) != 4:
        raise _failure()
    replay_scope_id, replay_memory_id, replay_revision, outcome = row
    if (
        _require_identifier(replay_scope_id) != memory_scope_id
        or _require_identifier(replay_memory_id) != memory_id
        or _require_revision(replay_revision) != expected_revision
    ):
        raise _failure()
    return _require_one_of(outcome, _STABLE_FORGET_OUTCOMES)


def _item_from_row(row: Any) -> dict[str, object]:
    if type(row) is not tuple or len(row) != 5:
        raise _failure()
    memory_id, memory_scope_id, revision, retained_sequence, text = row
    return {
        "memory_id": _require_identifier(memory_id),
        "memory_scope_id": _require_identifier(memory_scope_id),
        "revision": _require_revision(revision),
        "retained_sequence": _require_positive_integer(retained_sequence),
        "text": _require_text(text, maximum=MAX_PROPOSITION_CHARACTERS),
    }


def _bounded_page_response(
    *,
    items: list[dict[str, object]],
    continuation_item: dict[str, object] | None,
) -> dict[str, object]:
    bounded_items = list(items)
    exact_continuation = continuation_item
    while True:
        response: dict[str, object] = {
            "schema_version": 1,
            "items": bounded_items,
        }
        if exact_continuation is not None:
            response["next_cursor"] = _encode_cursor(
                retained_sequence=exact_continuation["retained_sequence"],
                memory_id=exact_continuation["memory_id"],
            )
        if _serialized_response_bytes(response) <= MAX_QUERY_RESPONSE_BYTES:
            return response
        if len(bounded_items) <= 1:
            raise _failure()
        bounded_items.pop()
        exact_continuation = bounded_items[-1]


def _serialized_response_bytes(response: Mapping[str, object]) -> int:
    try:
        document = json.dumps(
            response,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
    except TypeError, UnicodeEncodeError, ValueError:
        raise _failure() from None
    return len(document)


def _query_inputs(request: Any) -> tuple[int, str | None, tuple[int, str] | None]:
    payload = _request_payload(request)
    if not {"schema_version", "limit"} <= set(payload) or not set(payload) <= {
        "schema_version",
        "limit",
        "search",
        "cursor",
    }:
        raise _failure()
    _require_schema_version(payload["schema_version"])
    limit = payload["limit"]
    if type(limit) is not int or not 1 <= limit <= MAX_QUERY_LIMIT:
        raise _failure()
    search = payload.get("search")
    if search is not None:
        search = _require_text(search, maximum=MAX_SEARCH_CHARACTERS)
    raw_cursor = payload.get("cursor")
    if raw_cursor is None:
        cursor = None
    else:
        raw_cursor = _require_text(raw_cursor, maximum=MAX_CURSOR_CHARACTERS)
        cursor = _decode_cursor(raw_cursor)
    return limit, search, cursor


def _forget_inputs(request: Any) -> tuple[str, str, str, int]:
    payload = _request_payload(request)
    if set(payload) != {
        "schema_version",
        "action_id",
        "memory_id",
        "memory_scope_id",
        "expected_revision",
    }:
        raise _failure()
    _require_schema_version(payload["schema_version"])
    return (
        _require_canonical_uuid(payload["action_id"]),
        _require_identifier(payload["memory_id"]),
        _require_identifier(payload["memory_scope_id"]),
        _require_revision(payload["expected_revision"]),
    )


def _request_payload(request: Any) -> Mapping[str, Any]:
    payload = request.payload
    if not isinstance(payload, Mapping):
        raise _failure()
    return payload


def _encode_cursor(*, retained_sequence: object, memory_id: object) -> str:
    document = json.dumps(
        {
            "schema_version": 1,
            "retained_sequence": _require_positive_integer(retained_sequence),
            "memory_id": _require_identifier(memory_id),
        },
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("ascii")
    cursor = base64.urlsafe_b64encode(document).rstrip(b"=").decode("ascii")
    if len(cursor) > MAX_CURSOR_CHARACTERS:
        raise _failure()
    return cursor


def _decode_cursor(value: str) -> tuple[int, str]:
    try:
        padding = "=" * (-len(value) % 4)
        document = base64.b64decode(
            value + padding,
            altchars=b"-_",
            validate=True,
        )
        payload = json.loads(
            document.decode("ascii"),
            object_pairs_hook=_reject_duplicate_json_keys,
            parse_constant=_reject_json_constant,
        )
    except UnicodeDecodeError, ValueError, binascii.Error:
        raise _failure() from None
    if type(payload) is not dict or set(payload) != {
        "schema_version",
        "retained_sequence",
        "memory_id",
    }:
        raise _failure()
    _require_schema_version(payload["schema_version"])
    return (
        _require_positive_integer(payload["retained_sequence"]),
        _require_identifier(payload["memory_id"]),
    )


def _require_schema_version(value: Any) -> None:
    if type(value) is not int or value != 1:
        raise _failure()


def _require_revision(value: Any) -> int:
    return _require_positive_integer(value)


def _require_positive_integer(value: Any) -> int:
    if type(value) is not int or not 1 <= value <= MAX_CONTRACT_INTEGER:
        raise _failure()
    return value


def _require_canonical_uuid(value: Any) -> str:
    if type(value) is not str:
        raise _failure()
    try:
        parsed = UUID(value)
    except ValueError:
        raise _failure() from None
    if str(parsed) != value:
        raise _failure()
    return value


def _require_identifier(value: Any) -> str:
    text = _require_text(value, maximum=255)
    if value != value.strip() or any(not character.isprintable() for character in text):
        raise _failure()
    return text


def _require_text(value: Any, *, maximum: int) -> str:
    if (
        type(value) is not str
        or not 1 <= len(value) <= maximum
        or any(0xD800 <= ord(character) <= 0xDFFF for character in value)
    ):
        raise _failure()
    return value


def _require_one_of(value: Any, accepted: set[str]) -> str:
    if type(value) is not str or value not in accepted:
        raise _failure()
    return value


def _reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _reject_json_constant(_value: str) -> NoReturn:
    raise ValueError


def _failure() -> LocalVectorMemoryManagementError:
    return LocalVectorMemoryManagementError(
        "local vector Memory manager operation failed"
    )
