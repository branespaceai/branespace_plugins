"""Generate plugin.json; ``--check`` compares the generated text with the file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ha_runtime.contracts import CAPABILITY, CONTRACT_DIGEST, CONTRACT_ID  # noqa: E402
from ha_runtime.contracts import package as tool_package  # noqa: E402
from ha_runtime.records import (  # noqa: E402
    AREA,
    AUTHORITY_MODE_ID,
    CONNECTION_TYPE_ID,
    DEVICE,
    ENTITY,
    HISTORY_DAY,
    INSTANCE,
    LOCAL_MODE_ID,
    PLUGIN_ID,
    PROVIDER_ID,
    SCHEMA_IDS,
)

MANIFEST_PATH = ROOT / "plugin.json"
VERSION = "0.2.0"
VIEW_TYPE_ID = "ha.device_tile.contextual.v1"
EXTERNAL_AUTHORITY_DIGEST = (
    "sha256:cd4afa70d0d3e3e1216df2231a26f78f43e919317a11c953b27edcd7077100b8"
)
RUNTIME_MODULES = (
    "__init__",
    "authority",
    "catalog",
    "client",
    "contracts",
    "history",
    "provider",
    "records",
    "scope",
    "tool",
    "transport",
    "websocket",
)
WEB_ASSETS = ("web/device_tile.js", "web/device_tile.css")


def text(minimum: int, maximum: int) -> dict[str, Any]:
    value: dict[str, Any] = {"type": "string", "maxLength": maximum}
    if minimum:
        value["minLength"] = minimum
    return value


def count() -> dict[str, Any]:
    return {"type": "integer", "minimum": 0, "maximum": 1_000_000}


def closed(properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": required,
    }


def numeric_summary() -> dict[str, Any]:
    names = ["count", "first", "last", "max", "min"]
    return closed({name: text(0, 64) for name in names}, names)


def points(maximum: int) -> dict[str, Any]:
    pair = {"type": "array", "items": text(0, 64), "minItems": 2, "maxItems": 2}
    return {"type": "array", "items": pair, "maxItems": maximum}


RECORDS: tuple[dict[str, Any], ...] = (
    {
        "id": INSTANCE,
        "stem": "instance",
        "properties": {
            "name": text(1, 160),
            "version": text(0, 64),
            "time_zone": text(0, 64),
            "unit_system": text(0, 256),
            "entity_count": count(),
            "area_count": count(),
            "device_count": count(),
            "excluded_entity_count": count(),
            "capped_entity_count": count(),
            "withheld_record_count": count(),
            "observed_at": text(1, 32),
        },
        "required": [
            "name",
            "entity_count",
            "area_count",
            "device_count",
            "excluded_entity_count",
            "capped_entity_count",
            "withheld_record_count",
            "observed_at",
        ],
        "summary": ["version", "time_zone", "observed_at"],
        "semantic": ["name"],
    },
    {
        "id": AREA,
        "stem": "area",
        "properties": {
            "identity_key": text(1, 255),
            "name": text(1, 160),
            "floor_id": text(0, 64),
            "instance_record_id": text(36, 36),
        },
        "required": ["identity_key", "name", "instance_record_id"],
        "summary": ["floor_id"],
        "semantic": ["name", "floor_id"],
    },
    {
        "id": DEVICE,
        "stem": "device",
        "properties": {
            "identity_key": text(1, 255),
            "name": text(1, 160),
            "manufacturer": text(0, 160),
            "model": text(0, 160),
            "sw_version": text(0, 160),
            "area_name": text(0, 160),
            "area_record_id": text(36, 36),
            "instance_record_id": text(36, 36),
        },
        "required": ["identity_key", "name", "instance_record_id"],
        "summary": ["manufacturer", "model", "area_name"],
        "semantic": ["name", "manufacturer", "model", "area_name"],
    },
    {
        "id": ENTITY,
        "stem": "entity",
        "properties": {
            "identity_key": text(1, 255),
            "entity_id": text(3, 255),
            "registry_id": text(1, 255),
            "platform": text(0, 64),
            "domain": text(1, 64),
            "name": text(1, 160),
            "area_name": text(0, 160),
            "device_name": text(0, 160),
            "state": text(0, 255),
            "availability": {"type": "string", "enum": ["available", "unavailable", "unknown"]},
            "unit": text(0, 64),
            "device_class": text(0, 64),
            "state_class": text(0, 64),
            "entity_category": text(0, 32),
            "last_changed": text(0, 32),
            "last_updated": text(0, 32),
            "observed_at": text(1, 32),
            "instance_record_id": text(36, 36),
            "area_record_id": text(36, 36),
            "device_record_id": text(36, 36),
            "attributes": {
                "type": "array",
                "items": closed({"name": text(1, 64), "value": text(0, 256)}, ["name", "value"]),
                "maxItems": 24,
            },
            "digest": text(1, 1_024),
            "recent_24h": closed(
                {
                    "unit": text(0, 64),
                    "summary": numeric_summary(),
                    "points": points(96),
                    "truncated": {"type": "boolean"},
                },
                ["summary", "points", "truncated"],
            ),
        },
        "required": [
            "identity_key",
            "entity_id",
            "domain",
            "name",
            "state",
            "availability",
            "last_changed",
            "last_updated",
            "observed_at",
            "instance_record_id",
            "attributes",
            "digest",
        ],
        "summary": [
            "identity_key",
            "entity_id",
            "domain",
            "state",
            "unit",
            "availability",
            "observed_at",
            "digest",
        ],
        "semantic": [
            "name",
            "entity_id",
            "domain",
            "device_class",
            "platform",
            "area_name",
            "device_name",
        ],
    },
    {
        "id": HISTORY_DAY,
        "stem": "history_day",
        "properties": {
            "name": text(1, 160),
            "entity_id": text(3, 255),
            "date": text(10, 10),
            "unit": text(0, 64),
            "summary": numeric_summary(),
            "points": points(200),
            "truncated": {"type": "boolean"},
        },
        "required": ["name", "entity_id", "date", "summary", "points", "truncated"],
        "summary": ["entity_id", "date", "unit"],
        "semantic": ["name", "entity_id"],
    },
)

READ_PRESENTATIONS = {
    INSTANCE: (
        "Home Assistant instance",
        "The connected Home Assistant, read live. Counts cover what this plugin may show.",
        (
            ("name", "Name", "text"),
            ("version", "Version", "text"),
            ("time_zone", "Time zone", "text"),
            ("unit_system", "Units", "text"),
            ("entity_count", "Entities shown", "integer"),
            ("area_count", "Areas", "integer"),
            ("device_count", "Devices shown", "integer"),
            ("excluded_entity_count", "Entities excluded by the privacy policy", "integer"),
            ("capped_entity_count", "Entities beyond the 2,000 limit", "integer"),
            ("withheld_record_count", "Records withheld by the credential scan", "integer"),
            ("observed_at", "Read at (UTC)", "text"),
        ),
    ),
    AREA: (
        "Home Assistant area",
        "An area from Home Assistant, read live.",
        (("name", "Name", "text"), ("floor_id", "Floor", "text")),
    ),
    DEVICE: (
        "Home Assistant device",
        "A device from Home Assistant, read live.",
        (
            ("name", "Name", "text"),
            ("manufacturer", "Manufacturer", "text"),
            ("model", "Model", "text"),
            ("sw_version", "Software version", "text"),
            ("area_name", "Area", "text"),
        ),
    ),
}


def declaration(record: dict[str, Any]) -> dict[str, Any]:
    stem = "ha." + record["stem"]
    return {
        "record_type_id": record["id"],
        "stable_brane_type": stem,
        "version_brane_type": stem + ".version",
        "has_version_relation_type": stem + ".has_version",
        "version_content_relation_type": stem + ".version.has_content_object",
        "created_event_type": stem + ".created",
        "replaced_event_type": stem + ".replaced",
        "tombstoned_event_type": stem + ".tombstoned",
        "record_schema_id": SCHEMA_IDS[record["id"]],
        "record_schema": closed(record["properties"], record["required"]),
        "display": {
            "label_field": "/name",
            "summary_fields": ["/" + name for name in record["summary"]],
        },
        "semantic_fields": ["/" + name for name in record["semantic"]],
    }


def presentations() -> list[dict[str, Any]]:
    return [
        {
            "id": record_type_id.removesuffix(".v1") + ".presentation.read.v1",
            "domain_record_type_id": record_type_id,
            "operation": "read",
            "title": title,
            "description": description,
            "fields": [
                {"name": name, "label": label, "control": control}
                for name, label, control in fields
            ],
        }
        for record_type_id, (title, description, fields) in READ_PRESENTATIONS.items()
    ]


def build_manifest() -> dict[str, Any]:
    declarations = [declaration(record) for record in RECORDS]
    runtime_artifacts = [f"ha_runtime/{name}.py" for name in RUNTIME_MODULES] + list(WEB_ASSETS)
    return {
        "id": PLUGIN_ID,
        "name": "Home Assistant",
        "version": VERSION,
        "type": "feature",
        "entrypoints": {"python": "ha_runtime.provider:register"},
        "capabilities": {
            "provides": [
                {
                    "name": "domain.records.external_authority",
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": "ai.branespace.core.domain_records",
                            "contract_id": "domain.records.external_authority.v1",
                            "contract_digest": EXTERNAL_AUTHORITY_DIGEST,
                        }
                    ],
                },
                {
                    "name": CAPABILITY,
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": PLUGIN_ID,
                            "contract_id": CONTRACT_ID,
                            "contract_digest": CONTRACT_DIGEST,
                        }
                    ],
                },
            ],
            "requires": [],
            "contracts": [tool_package()],
        },
        "brane_types": [
            name
            for item in declarations
            for name in (item["stable_brane_type"], item["version_brane_type"])
        ],
        "relation_types": [
            name
            for item in declarations
            for name in (item["has_version_relation_type"], item["version_content_relation_type"])
        ],
        "event_types": [
            name
            for item in declarations
            for name in (
                item["created_event_type"],
                item["replaced_event_type"],
                item["tombstoned_event_type"],
            )
        ],
        "projections": [],
        "streams": [],
        "migrations": [],
        "settings_schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "storage_mode": {"type": "string", "enum": [LOCAL_MODE_ID, AUTHORITY_MODE_ID]}
            },
            "required": ["storage_mode"],
        },
        "connection_types": [
            {
                "id": CONNECTION_TYPE_ID,
                "display_name": "Home Assistant",
                "aliases": ["home_assistant"],
                "settings_schema": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {"base_url": {"type": "string"}},
                    "required": ["base_url"],
                },
                "secret_requirements": {
                    "access_token": {
                        "kind": "bearer_token",
                        "required": True,
                        "display_name": "Long-lived access token",
                    }
                },
                "advertised_roles": ["domain.records.external_authority"],
                "default_recommended": True,
            }
        ],
        "runtime_artifacts": runtime_artifacts,
        "domain_record_authority": {
            "selector_setting": "/storage_mode",
            "default_mode": LOCAL_MODE_ID,
            "modes": [
                {"id": LOCAL_MODE_ID, "kind": "core_local"},
                {
                    "id": AUTHORITY_MODE_ID,
                    "kind": "external_provider",
                    "provider_id": PROVIDER_ID,
                    "connection_type_id": CONNECTION_TYPE_ID,
                },
            ],
        },
        "domain_record_types": declarations,
        "domain_record_presentations": presentations(),
        "view_types": [
            {
                "view_type_id": VIEW_TYPE_ID,
                "title": "Home Assistant device",
                "description": (
                    "Live state, attributes and a 24 hour chart of one Home Assistant entity. "
                    "Read only: nothing here changes a device."
                ),
                "script_path": WEB_ASSETS[0],
                "style_path": WEB_ASSETS[1],
                "record_access": [{"record_type_id": ENTITY, "operations": ["read"]}],
                "bridge_version": 3,
                "placement": "contextual",
                "subject_access": [{"kind": "domain_record", "record_type_id": ENTITY}],
            }
        ],
    }


def render() -> str:
    return json.dumps(build_manifest(), indent=2, ensure_ascii=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    arguments = parser.parse_args()
    rendered = render()
    if arguments.check:
        return 0 if MANIFEST_PATH.read_text(encoding="utf-8") == rendered else 1
    MANIFEST_PATH.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
