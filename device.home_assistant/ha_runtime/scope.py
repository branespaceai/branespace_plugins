"""The fixed 0.1.0 scope and privacy policy (design section 6).

Inclusion, the attribute allow list, sanitization, numeric parsing and the
first-layer token scan. Nothing here performs input or output.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Mapping
from typing import Any

# Presence and location of people, proxy tokens in pictures, free text,
# password-mode helpers, prose notifications and release notes.
DENIED_DOMAINS = frozenset(
    {
        "assist_satellite",
        "calendar",
        "camera",
        "conversation",
        "device_tracker",
        "geo_location",
        "image",
        "input_text",
        "notify",
        "person",
        "persistent_notification",
        "stt",
        "tag",
        "text",
        "tts",
        "update",
        "zone",
    }
)
COMMON_ATTRIBUTES = ("friendly_name", "unit_of_measurement", "device_class", "state_class", "icon")
DOMAIN_ATTRIBUTES: Mapping[str, tuple[str, ...]] = {
    "automation": ("last_triggered", "mode"),
    "climate": (
        "current_temperature",
        "temperature",
        "target_temp_low",
        "target_temp_high",
        "hvac_action",
        "preset_mode",
    ),
    "cover": ("current_position", "current_tilt_position"),
    "fan": ("percentage",),
    "humidifier": ("humidity", "current_humidity"),
    "input_datetime": ("has_date", "has_time"),
    "input_number": ("min", "max", "step", "mode"),
    "input_select": ("options",),
    "light": ("brightness", "color_mode"),
    "media_player": ("source", "volume_level", "is_volume_muted"),
    "number": ("min", "max", "step", "mode"),
    "script": ("last_triggered", "mode"),
    "select": ("options",),
    "sun": (
        "next_dawn",
        "next_dusk",
        "next_midnight",
        "next_noon",
        "next_rising",
        "next_setting",
    ),
    "vacuum": ("battery_level",),
    "weather": (
        "temperature",
        "apparent_temperature",
        "dew_point",
        "humidity",
        "pressure",
        "wind_speed",
        "wind_bearing",
        "wind_gust_speed",
        "cloud_coverage",
        "uv_index",
        "visibility",
        "temperature_unit",
        "pressure_unit",
        "wind_speed_unit",
        "visibility_unit",
        "precipitation_unit",
    ),
}
FORBIDDEN_ATTRIBUTES = frozenset(
    {
        "attribution",
        "changed_by",
        "configuration_url",
        "connections",
        "device_trackers",
        "entity_picture",
        "gps_accuracy",
        "host_name",
        "identifiers",
        "in_zones",
        "ip",
        "latitude",
        "longitude",
        "mac",
        "release_summary",
        "serial_number",
        "source_type",
        "user_id",
    }
)
INSTANCE_CONFIG_FIELDS = ("location_name", "version", "time_zone", "unit_system")
UNIT_SYSTEM_FIELDS = (
    ("temperature", "temperature"),
    ("length", "length"),
    ("mass", "mass"),
    ("pressure", "pressure"),
    ("volume", "volume"),
    ("wind_speed", "wind speed"),
    ("accumulated_precipitation", "precipitation"),
    ("area", "area"),
)

MAX_NAME_BYTES = 160
MAX_STATE_BYTES = 255
MAX_VALUE_BYTES = 256
MAX_SHORT_BYTES = 64
MAX_ATTRIBUTES = 24
MAX_ENTITIES = 2_000

_ENTITY_ID = re.compile(r"[a-z0-9_]+\.[a-z0-9_]+")
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def clean_text(value: Any, maximum_bytes: int) -> str:
    """NFC, printable and bounded text; anything that is not text becomes empty."""
    if type(value) is not str:
        return ""
    text = unicodedata.normalize("NFC", value)
    text = "".join(character for character in text if character.isprintable())
    text = unicodedata.normalize("NFC", text).strip()
    if len(text.encode("utf-8")) <= maximum_bytes:
        return text
    text = text.encode("utf-8")[:maximum_bytes].decode("utf-8", errors="ignore")
    text = unicodedata.normalize("NFC", text)
    while len(text.encode("utf-8")) > maximum_bytes:
        text = unicodedata.normalize("NFC", text[:-1])
    return text.rstrip()


def valid_entity_id(value: Any) -> bool:
    return type(value) is str and len(value) <= 255 and _ENTITY_ID.fullmatch(value) is not None


def entity_domain(entity_id: str) -> str:
    return entity_id.partition(".")[0]


def entity_in_scope(entity_id: str, entry: Mapping[str, Any] | None) -> bool:
    """Allowed domain; registry entry, if any, neither disabled nor hidden nor categorized."""
    if not valid_entity_id(entity_id) or entity_domain(entity_id) in DENIED_DOMAINS:
        return False
    if entry is None:
        return True
    return (
        entry.get("disabled_by") is None
        and entry.get("hidden_by") is None
        and entry.get("entity_category") in (None, "")
    )


def attribute_allowed(name: str, domain: str) -> bool:
    if name in FORBIDDEN_ATTRIBUTES or name.endswith("_url") or "token" in name:
        return False
    return name in COMMON_ATTRIBUTES or name in DOMAIN_ATTRIBUTES.get(domain, ())


def attribute_text(value: Any) -> str:
    """Scalar or list-of-scalar attribute values as bounded text; others are dropped."""
    if isinstance(value, list):
        parts = [_scalar_text(item) for item in value[:64]]
        if any(part is None for part in parts):
            return ""
        return clean_text(", ".join(part for part in parts if part), MAX_VALUE_BYTES)
    text = _scalar_text(value)
    return "" if text is None else clean_text(text, MAX_VALUE_BYTES)


def project_attributes(domain: str, attributes: Mapping[str, Any]) -> list[dict[str, str]]:
    """At most 24 allow-listed name and value pairs, in allow-list order."""
    names = COMMON_ATTRIBUTES + DOMAIN_ATTRIBUTES.get(domain, ())
    pairs: list[dict[str, str]] = []
    for name in names:
        if len(pairs) >= MAX_ATTRIBUTES:
            break
        if name not in attributes or not attribute_allowed(name, domain):
            continue
        text = attribute_text(attributes[name])
        if text:
            pairs.append({"name": name, "value": text})
    return pairs


def parse_number(value: Any) -> float | None:
    """A finite decimal number from an HA state text, or None."""
    if type(value) is not str or len(value) > 64 or _NUMBER.fullmatch(value) is None:
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def availability(state: str) -> str:
    if state in ("unavailable", "unknown"):
        return state
    return "available"


def unit_system_text(value: Any) -> str:
    """Home Assistant's unit system object as one short, ordered text."""
    if not isinstance(value, Mapping):
        return ""
    parts = []
    for key, label in UNIT_SYSTEM_FIELDS:
        unit = clean_text(value.get(key), MAX_SHORT_BYTES)
        if unit:
            parts.append(f"{label} {unit}")
    return clean_text(", ".join(parts), MAX_VALUE_BYTES)


def contains_secret(value: Any, secret: str) -> bool:
    """Substring scan over every key and text leaf, as Core's reflection scan does."""
    if not secret:
        return False
    if isinstance(value, str):
        return secret in value
    if isinstance(value, Mapping):
        return any(
            contains_secret(key, secret) or contains_secret(item, secret)
            for key, item in value.items()
        )
    if isinstance(value, list | tuple):
        return any(contains_secret(item, secret) for item in value)
    return False


def _scalar_text(value: Any) -> str | None:
    if value is None:
        return ""
    if type(value) is bool:
        return "true" if value else "false"
    if type(value) is int:
        return str(value)
    if type(value) is float:
        return repr(value) if math.isfinite(value) else None
    if type(value) is str:
        return value
    return None


__all__ = (
    "COMMON_ATTRIBUTES",
    "DENIED_DOMAINS",
    "DOMAIN_ATTRIBUTES",
    "FORBIDDEN_ATTRIBUTES",
    "INSTANCE_CONFIG_FIELDS",
    "MAX_ATTRIBUTES",
    "MAX_ENTITIES",
    "MAX_NAME_BYTES",
    "MAX_SHORT_BYTES",
    "MAX_STATE_BYTES",
    "MAX_VALUE_BYTES",
    "attribute_allowed",
    "attribute_text",
    "availability",
    "clean_text",
    "contains_secret",
    "entity_domain",
    "entity_in_scope",
    "parse_number",
    "project_attributes",
    "unit_system_text",
    "valid_entity_id",
)
