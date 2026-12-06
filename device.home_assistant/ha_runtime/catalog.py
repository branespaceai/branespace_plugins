"""Record documents computed from one call's live Home Assistant data.

A ``Catalog`` applies the scope policy, derives identities and revisions,
builds every allow-listed document and withholds any record whose text
contains the revealed token. It lives for one authority call only.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from ha_runtime.client import Home
from ha_runtime.records import (
    AREA,
    DEVICE,
    ENTITY,
    HISTORY_DAY,
    INSTANCE,
    RevisionFacts,
    corpus_revision,
    history_day_key,
    instance_record_id,
    normalized_time,
    parse_utc_seconds,
    record_id,
    record_row,
    registry_revision,
    utc_text,
)
from ha_runtime.scope import (
    MAX_ENTITIES,
    MAX_NAME_BYTES,
    MAX_SHORT_BYTES,
    MAX_STATE_BYTES,
    availability,
    clean_text,
    contains_secret,
    entity_domain,
    entity_in_scope,
    parse_number,
    project_attributes,
    unit_system_text,
)
from ha_runtime.transport import Origin

MAX_COUNT = 1_000_000
_MAX_KEY_BYTES = 255


@dataclass(frozen=True, slots=True)
class EntityFacts:
    entity_id: str
    domain: str
    identity_key: str
    record_id: str
    state: Mapping[str, Any]
    entry: Mapping[str, Any] | None
    device_id: str
    area_id: str
    last_changed_seconds: float

    @property
    def numeric(self) -> bool:
        return parse_number(self.state.get("state")) is not None


class Catalog:
    def __init__(self, *, home: Home, origin: Origin, secret: str) -> None:
        self._home = home
        self._secret = secret
        self.instance_id = instance_record_id(origin.identity)
        registries = home.registries
        self.corpus_revision = corpus_revision(
            (registries.areas, registries.devices, registries.entities)
        )
        self.observed_seconds = home.observed_seconds
        self.observed_at = utc_text(home.observed_seconds)
        self._areas = _by_key(registries.areas, "area_id")
        devices = _by_key(registries.devices, "id")
        entries = _by_key(registries.entities, "entity_id")
        in_scope = []
        excluded = 0
        for state in sorted(home.states, key=lambda item: item["entity_id"]):
            entry = entries.get(state["entity_id"])
            if entity_in_scope(state["entity_id"], entry):
                in_scope.append((state, entry))
            else:
                excluded += 1
        self.excluded_count = excluded
        self.capped_count = max(0, len(in_scope) - MAX_ENTITIES)
        self.entities = tuple(
            self._entity_facts(state, entry, devices) for state, entry in in_scope[:MAX_ENTITIES]
        )
        used = {facts.device_id for facts in self.entities if facts.device_id}
        self._devices = {
            key: value
            for key, value in devices.items()
            if key in used and value.get("disabled_by") is None
        }
        self._documents: dict[tuple[str, str], dict[str, Any] | None] = {}

    # Ordered keys -----------------------------------------------------------------

    def keys(self, record_type_id: str) -> list[tuple[str, ...]]:
        """Every candidate key of one type in query order."""
        if record_type_id == ENTITY:
            return [(facts.entity_id,) for facts in self.entities]
        if record_type_id == AREA:
            return sorted(((self._area_name(key), key) for key in self._areas), key=_name_order)
        if record_type_id == DEVICE:
            return sorted(((self._device_name(key), key) for key in self._devices), key=_name_order)
        if record_type_id == INSTANCE:
            return [("instance",)]
        return []

    def snapshot_keys(self) -> list[tuple[str, tuple[str, ...]]]:
        """Instance, areas and devices by name, then entities by most recent change."""
        ordered = [(INSTANCE, ("instance",))]
        ordered += [(AREA, key) for key in self.keys(AREA)]
        ordered += [(DEVICE, key) for key in self.keys(DEVICE)]
        entities = sorted(
            self.entities, key=lambda item: (-item.last_changed_seconds, item.entity_id)
        )
        ordered += [(ENTITY, (facts.entity_id,)) for facts in entities]
        return ordered

    def candidate_ids(self, record_type_id: str, history_dates: tuple[str, ...]) -> dict[str, Any]:
        """Record id to key for every readable record of one type (id inversion)."""
        if record_type_id == INSTANCE:
            return {self.instance_id: ("instance",)}
        if record_type_id == HISTORY_DAY:
            return {
                record_id(
                    self.instance_id, HISTORY_DAY, history_day_key(facts.identity_key, date)
                ): (
                    facts.entity_id,
                    date,
                )
                for facts in self.entities
                if facts.numeric
                for date in history_dates
            }
        if record_type_id == ENTITY:
            return {facts.record_id: (facts.entity_id,) for facts in self.entities}
        return {
            record_id(self.instance_id, record_type_id, key[-1]): key
            for key in self.keys(record_type_id)
        }

    def entity(self, entity_id: str) -> EntityFacts | None:
        for facts in self.entities:
            if facts.entity_id == entity_id:
                return facts
        return None

    # Rows ---------------------------------------------------------------------------

    def row(
        self,
        record_type_id: str,
        key: tuple[str, ...],
        declaration_digest: str,
        *,
        extra: Mapping[str, Any] | None = None,
        document: Mapping[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        """One canonical row, or None when the token scan withholds it."""
        if document is None:
            document = self.document(record_type_id, key)
            if document is None:
                return None
        if extra:
            document = {**document, **extra}
        if contains_secret(document, self._secret):
            return None
        identifier, facts = self._identity(record_type_id, key)
        value = record_row(
            record_type_id=record_type_id,
            declaration_digest=declaration_digest,
            identifier=identifier,
            facts=facts,
            document=document,
        )
        return None if contains_secret(value, self._secret) else value

    def document(self, record_type_id: str, key: tuple[str, ...]) -> dict[str, Any] | None:
        cache_key = (record_type_id, "\0".join(key))
        if cache_key not in self._documents:
            builder = {
                INSTANCE: lambda: self._instance_document(),
                AREA: lambda: self._area_document(key[-1]),
                DEVICE: lambda: self._device_document(key[-1]),
                ENTITY: lambda: self._entity_document(key[0]),
            }[record_type_id]
            document = builder()
            self._documents[cache_key] = (
                None if document is None or contains_secret(document, self._secret) else document
            )
        return self._documents[cache_key]

    def withheld(self, document: Mapping[str, Any]) -> bool:
        return contains_secret(document, self._secret)

    def entity_name(self, facts: EntityFacts) -> str:
        attributes = facts.state.get("attributes") or {}
        entry = facts.entry or {}
        for candidate in (
            attributes.get("friendly_name"),
            entry.get("name"),
            entry.get("original_name"),
        ):
            text = clean_text(candidate, MAX_NAME_BYTES)
            if text:
                return text
        # Entity ids may hold 255 characters; the record schemas cap a name at 160.
        return clean_text(facts.entity_id, MAX_NAME_BYTES)

    def entity_unit(self, facts: EntityFacts) -> str:
        attributes = facts.state.get("attributes") or {}
        return clean_text(attributes.get("unit_of_measurement"), MAX_SHORT_BYTES)

    # Documents ----------------------------------------------------------------------

    def _instance_document(self) -> dict[str, Any]:
        config = self._home.config
        withheld = sum(
            1
            for record_type_id in (AREA, DEVICE, ENTITY)
            for key in self.keys(record_type_id)
            if self.document(record_type_id, key) is None
        )
        document: dict[str, Any] = {
            "area_count": min(MAX_COUNT, len(self._areas)),
            "capped_entity_count": min(MAX_COUNT, self.capped_count),
            "device_count": min(MAX_COUNT, len(self._devices)),
            "entity_count": min(MAX_COUNT, len(self.entities)),
            "excluded_entity_count": min(MAX_COUNT, self.excluded_count),
            "name": clean_text(config.get("location_name"), MAX_NAME_BYTES) or "Home Assistant",
            "observed_at": self.observed_at,
            "withheld_record_count": min(MAX_COUNT, withheld),
        }
        _optional(document, "version", clean_text(config.get("version"), MAX_SHORT_BYTES))
        _optional(document, "time_zone", clean_text(config.get("time_zone"), MAX_SHORT_BYTES))
        _optional(document, "unit_system", unit_system_text(config.get("unit_system")))
        return document

    def _area_document(self, area_id: str) -> dict[str, Any] | None:
        entry = self._areas.get(area_id)
        if entry is None:
            return None
        document: dict[str, Any] = {
            "identity_key": area_id,
            "instance_record_id": self.instance_id,
            "name": self._area_name(area_id),
        }
        _optional(document, "floor_id", clean_text(entry.get("floor_id"), MAX_SHORT_BYTES))
        return document

    def _device_document(self, device_id: str) -> dict[str, Any] | None:
        entry = self._devices.get(device_id)
        if entry is None:
            return None
        document: dict[str, Any] = {
            "identity_key": device_id,
            "instance_record_id": self.instance_id,
            "name": self._device_name(device_id),
        }
        for field_name, source in (
            ("manufacturer", "manufacturer"),
            ("model", "model"),
            ("sw_version", "sw_version"),
        ):
            _optional(document, field_name, clean_text(entry.get(source), MAX_NAME_BYTES))
        area_id = _text_key(entry.get("area_id"))
        if area_id in self._areas:
            document["area_name"] = self._area_name(area_id)
            document["area_record_id"] = record_id(self.instance_id, AREA, area_id)
        return document

    def _entity_document(self, entity_id: str) -> dict[str, Any] | None:
        facts = self.entity(entity_id)
        if facts is None:
            return None
        state = clean_text(facts.state.get("state"), MAX_STATE_BYTES)
        attributes = facts.state.get("attributes") or {}
        area_name = self._area_name(facts.area_id) if facts.area_id in self._areas else ""
        device_name = self._device_name(facts.device_id) if facts.device_id in self._devices else ""
        unit = self.entity_unit(facts)
        document: dict[str, Any] = {
            "attributes": project_attributes(facts.domain, attributes),
            "availability": availability(state),
            "digest": _digest(area_name, device_name, unit),
            "domain": facts.domain,
            "entity_id": facts.entity_id,
            "identity_key": facts.identity_key,
            "instance_record_id": self.instance_id,
            "last_changed": normalized_time(facts.state.get("last_changed")),
            "last_updated": normalized_time(facts.state.get("last_updated")),
            "name": self.entity_name(facts),
            "observed_at": self.observed_at,
            "state": state,
        }
        entry = facts.entry or {}
        if facts.entry is not None and facts.identity_key != facts.entity_id:
            document["registry_id"] = facts.identity_key
        _optional(document, "platform", clean_text(entry.get("platform"), MAX_SHORT_BYTES))
        _optional(document, "unit", unit)
        _optional(document, "area_name", area_name)
        _optional(document, "device_name", device_name)
        for name in ("device_class", "state_class"):
            _optional(document, name, clean_text(attributes.get(name), MAX_SHORT_BYTES))
        _optional(document, "entity_category", clean_text(entry.get("entity_category"), 32))
        if area_name:
            document["area_record_id"] = record_id(self.instance_id, AREA, facts.area_id)
        if device_name:
            document["device_record_id"] = record_id(self.instance_id, DEVICE, facts.device_id)
        return document

    # Helpers ------------------------------------------------------------------------

    def _identity(self, record_type_id: str, key: tuple[str, ...]) -> tuple[str, RevisionFacts]:
        observed = self.observed_seconds
        if record_type_id == INSTANCE:
            return self.instance_id, registry_revision(None, observed_seconds=observed)
        if record_type_id == AREA:
            entry = self._areas[key[-1]]
            return record_id(self.instance_id, AREA, key[-1]), registry_revision(
                entry, observed_seconds=observed
            )
        if record_type_id == DEVICE:
            entry = self._devices[key[-1]]
            return record_id(self.instance_id, DEVICE, key[-1]), registry_revision(
                entry, observed_seconds=observed
            )
        if record_type_id == ENTITY:
            facts = self.entity(key[0])
            if facts is None:
                raise KeyError(key)
            entry = facts.entry if facts.identity_key != facts.entity_id else None
            return facts.record_id, registry_revision(entry, observed_seconds=observed)
        facts = self.entity(key[0])
        if facts is None:
            raise KeyError(key)
        identifier = record_id(
            self.instance_id, HISTORY_DAY, history_day_key(facts.identity_key, key[1])
        )
        return identifier, registry_revision(None, observed_seconds=observed)

    def _entity_facts(
        self,
        state: Mapping[str, Any],
        entry: Mapping[str, Any] | None,
        devices: Mapping[str, Mapping[str, Any]],
    ) -> EntityFacts:
        entity_id = state["entity_id"]
        registry_id = _text_key(entry.get("id")) if entry is not None else ""
        identity_key = registry_id or entity_id
        device_id = _text_key(entry.get("device_id")) if entry is not None else ""
        area_id = _text_key(entry.get("area_id")) if entry is not None else ""
        if not area_id and device_id in devices:
            area_id = _text_key(devices[device_id].get("area_id"))
        changed = parse_utc_seconds(state.get("last_changed"))
        return EntityFacts(
            entity_id=entity_id,
            domain=entity_domain(entity_id),
            identity_key=identity_key,
            record_id=record_id(self.instance_id, ENTITY, identity_key),
            state=state,
            entry=entry,
            device_id=device_id,
            area_id=area_id,
            last_changed_seconds=0.0 if changed is None else changed,
        )

    def _area_name(self, area_id: str) -> str:
        entry = self._areas.get(area_id) or {}
        # Area keys may hold 255 bytes; the record schemas cap a name at 160.
        return clean_text(entry.get("name"), MAX_NAME_BYTES) or clean_text(area_id, MAX_NAME_BYTES)

    def _device_name(self, device_id: str) -> str:
        entry = self._devices.get(device_id) or {}
        for candidate in (entry.get("name_by_user"), entry.get("name")):
            text = clean_text(candidate, MAX_NAME_BYTES)
            if text:
                return text
        return "Device"


def _by_key(
    entries: tuple[Mapping[str, Any], ...], field_name: str
) -> dict[str, Mapping[str, Any]]:
    result: dict[str, Mapping[str, Any]] = {}
    for entry in entries:
        key = _text_key(entry.get(field_name))
        if key and key not in result:
            result[key] = entry
    return result


def _text_key(value: Any) -> str:
    """A registry key kept only when it is already clean, short text."""
    text = clean_text(value, _MAX_KEY_BYTES)
    return text if text and text == value else ""


def _name_order(key: tuple[str, ...]) -> tuple[str, str, str]:
    return (key[0].casefold(), key[0], key[-1])


def _optional(document: dict[str, Any], name: str, value: str) -> None:
    if value:
        document[name] = value


def _digest(area_name: str, device_name: str, unit: str) -> str:
    """A compact, exactly parseable place digest: a JSON array of area, device and unit.

    Query pages carry only labels and summaries, so the read tool filters on
    this summary field. Its parts are already bounded (160, 160 and 64 bytes).
    """
    text = json.dumps([area_name, device_name, unit], ensure_ascii=False, separators=(",", ":"))
    return unicodedata.normalize("NFC", text)


__all__ = ("MAX_COUNT", "Catalog", "EntityFacts")
