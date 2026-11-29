"""Record identity, revisions, canonical documents, digests and query cursors.

Everything here is pure computation over values the client already fetched.
Record and version ids are deterministic UUIDv5 values, so they stay stable
across calls and installs for the same configured Home Assistant host.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import math
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

PLUGIN_ID = "ai.branespace.device.home_assistant"
PROVIDER_ID = PLUGIN_ID + ".authority"
CONNECTION_TYPE_ID = PLUGIN_ID + ".connection.instance"
SECRET_REQUIREMENT = "access_token"
LOCAL_MODE_ID = "local"
AUTHORITY_MODE_ID = "home_assistant"

# Fixed plugin namespace. Changing it would change every record id.
NAMESPACE = uuid.UUID("993fde83-b065-4a66-a869-a365b5e0906d")

INSTANCE = "ha.instance.v1"
AREA = "ha.area.v1"
DEVICE = "ha.device.v1"
ENTITY = "ha.entity.v1"
HISTORY_DAY = "ha.history_day.v1"
# Core hands declarations to the provider ordered by record type id.
RECORD_TYPES = tuple(sorted((INSTANCE, AREA, DEVICE, ENTITY, HISTORY_DAY)))
SCHEMA_IDS = {
    INSTANCE: "ha.instance.record.v1",
    AREA: "ha.area.record.v1",
    DEVICE: "ha.device.record.v1",
    ENTITY: "ha.entity.record.v1",
    HISTORY_DAY: "ha.history_day.record.v1",
}

MAX_SAFE_INTEGER = 9_007_199_254_740_991
MAX_DOCUMENT_BYTES = 60 * 1_024
MAX_CURSOR_BYTES = 4_096
_CURSOR_PREFIX = "hac1."

# Core's canonical encoder rewrites JSON short escapes to six-byte escapes.
# The replacements are built from chr(92) so this file holds no escape text.
_BACKSLASH = chr(92)
_SHORT_ESCAPE = re.compile(r"\\(?:\\|[bfnrt])")
_SHORT_ESCAPE_REPLACEMENTS = {
    _BACKSLASH + letter: _BACKSLASH + "u" + format(code, "04x")
    for letter, code in (("b", 8), ("f", 12), ("n", 10), ("r", 13), ("t", 9))
}


class RecordValueError(ValueError):
    """A value cannot become a canonical record row."""


@dataclass(frozen=True, slots=True)
class RevisionFacts:
    """Revision and lifecycle coordinates of one record."""

    revision: int
    created_sequence: int
    changed_sequence: int
    created_at: str
    changed_at: str


def instance_record_id(host_identity: str) -> str:
    """The instance id follows the design formula: host, type and host."""
    return str(uuid.uuid5(NAMESPACE, f"{host_identity}|{INSTANCE}|{host_identity}"))


def record_id(instance_id: str, record_type_id: str, key: str) -> str:
    """Every other id lives in the instance id's UUID namespace.

    The read tool can then compute history-day ids from the instance record
    id and an entity's identity key without ever learning the host.
    """
    if record_type_id == INSTANCE or record_type_id not in SCHEMA_IDS:
        raise RecordValueError("record type is not keyed below the instance.")
    return str(uuid.uuid5(uuid.UUID(instance_id), f"{record_type_id}|{key}"))


def history_day_key(identity_key: str, date: str) -> str:
    return f"{identity_key}|{date}"


def version_brane_id(record_identifier: str, revision: int) -> str:
    return str(uuid.uuid5(NAMESPACE, f"{record_identifier}|{revision}"))


def whole_seconds(value: Any) -> int | None:
    """Whole seconds since the epoch from a registry timestamp, or None."""
    if type(value) is int:
        number = float(value)
    elif type(value) is float:
        number = value
    else:
        return None
    if not math.isfinite(number) or number < 0 or number > MAX_SAFE_INTEGER:
        return None
    return int(number)


def utc_text(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc_seconds(value: Any) -> float | None:
    """Seconds since the epoch from an ISO 8601 text with an explicit offset."""
    if type(value) is not str or not 10 <= len(value) <= 64:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    seconds = parsed.timestamp()
    if not math.isfinite(seconds) or seconds < 0 or seconds > MAX_SAFE_INTEGER:
        return None
    return seconds


def normalized_time(value: Any) -> str:
    """An HA time as compact UTC text, or an empty string when unusable."""
    seconds = parse_utc_seconds(value)
    return "" if seconds is None else utc_text(int(seconds))


def registry_revision(entry: Mapping[str, Any] | None, *, observed_seconds: int) -> RevisionFacts:
    """Revisions carry configuration, not readings (design D9).

    A registry entry contributes its modified_at as the revision and its
    created_at and modified_at as sequences. Records without an entry, or an
    entry from a Home Assistant release without registry timestamps, use
    revision 1, sequences 1 and the observation time.
    """
    created = None if entry is None else whole_seconds(entry.get("created_at"))
    modified = None if entry is None else whole_seconds(entry.get("modified_at"))
    if created is None or modified is None:
        observed = utc_text(observed_seconds)
        return RevisionFacts(1, 1, 1, observed, observed)
    created_sequence = max(1, created)
    changed_sequence = max(created_sequence, modified)
    return RevisionFacts(
        revision=max(1, modified),
        created_sequence=created_sequence,
        changed_sequence=changed_sequence,
        created_at=utc_text(created),
        changed_at=utc_text(max(created, modified)),
    )


def corpus_revision(registries: Sequence[Sequence[Mapping[str, Any]]]) -> int:
    """The largest registry modification time, at least 1.

    Deletions do not move it; a cursor may then continue over a shifted key
    order, which only affects one read page.
    """
    latest = 1
    for entries in registries:
        for entry in entries:
            modified = whole_seconds(entry.get("modified_at"))
            if modified is not None and modified > latest:
                latest = modified
    return latest


def canonical_json(value: Any) -> str:
    """The same bytes as Core's canonical encoder for plain JSON values."""
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
        check_circular=False,
    )
    return _SHORT_ESCAPE.sub(
        lambda match: _SHORT_ESCAPE_REPLACEMENTS.get(match[0], match[0]), encoded
    )


def content_digest(record_schema_id: str, document: Mapping[str, Any]) -> str:
    envelope = {"record_schema_id": record_schema_id, "value": document}
    return "sha256:" + hashlib.sha256(canonical_json(envelope).encode("utf-8")).hexdigest()


def record_row(
    *,
    record_type_id: str,
    declaration_digest: str,
    identifier: str,
    facts: RevisionFacts,
    document: Mapping[str, Any],
) -> dict[str, Any]:
    """One active external-authority record row with its canonical document."""
    document_json = canonical_json(document)
    if len(document_json.encode("utf-8")) > MAX_DOCUMENT_BYTES:
        raise RecordValueError("record document exceeds its byte bound.")
    return {
        "record_type_id": record_type_id,
        "declaration_digest": declaration_digest,
        "record_id": identifier,
        "revision": facts.revision,
        "version_brane_id": version_brane_id(identifier, facts.revision),
        "content_digest": content_digest(SCHEMA_IDS[record_type_id], document),
        "lifecycle_state": "active",
        "created_sequence": facts.created_sequence,
        "created_at": facts.created_at,
        "changed_sequence": facts.changed_sequence,
        "changed_at": facts.changed_at,
        "document_json": document_json,
    }


def encode_cursor(record_type_id: str, revision: int, key: Sequence[str]) -> str:
    """An opaque continuation holding the pinned corpus revision and last key."""
    payload = canonical_json({"k": list(key), "r": revision, "t": record_type_id, "v": 1})
    token = base64.urlsafe_b64encode(payload.encode("utf-8")).rstrip(b"=").decode("ascii")
    cursor = _CURSOR_PREFIX + token
    if len(cursor) > MAX_CURSOR_BYTES:
        raise RecordValueError("query cursor exceeds its byte bound.")
    return cursor


def decode_cursor(value: Any, record_type_id: str) -> tuple[int, tuple[str, ...]]:
    if (
        type(value) is not str
        or not value.startswith(_CURSOR_PREFIX)
        or len(value) > MAX_CURSOR_BYTES
    ):
        raise RecordValueError("query cursor is invalid.")
    token = value[len(_CURSOR_PREFIX) :]
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
        decoded = json.loads(raw.decode("utf-8"))
    except binascii.Error, UnicodeDecodeError, ValueError, RecursionError:
        raise RecordValueError("query cursor is invalid.") from None
    if (
        not isinstance(decoded, dict)
        or set(decoded) != {"k", "r", "t", "v"}
        or decoded["v"] != 1
        or decoded["t"] != record_type_id
        or type(decoded["r"]) is not int
        or not 1 <= decoded["r"] <= MAX_SAFE_INTEGER
        or not isinstance(decoded["k"], list)
        or not 1 <= len(decoded["k"]) <= 3
        or any(type(item) is not str for item in decoded["k"])
    ):
        raise RecordValueError("query cursor is invalid.")
    return decoded["r"], tuple(decoded["k"])


__all__ = (
    "AREA",
    "AUTHORITY_MODE_ID",
    "CONNECTION_TYPE_ID",
    "DEVICE",
    "ENTITY",
    "HISTORY_DAY",
    "INSTANCE",
    "LOCAL_MODE_ID",
    "MAX_SAFE_INTEGER",
    "NAMESPACE",
    "PLUGIN_ID",
    "PROVIDER_ID",
    "RECORD_TYPES",
    "SCHEMA_IDS",
    "SECRET_REQUIREMENT",
    "RecordValueError",
    "RevisionFacts",
    "canonical_json",
    "content_digest",
    "corpus_revision",
    "decode_cursor",
    "encode_cursor",
    "history_day_key",
    "instance_record_id",
    "normalized_time",
    "parse_utc_seconds",
    "record_id",
    "record_row",
    "registry_revision",
    "utc_text",
    "version_brane_id",
    "whole_seconds",
)
