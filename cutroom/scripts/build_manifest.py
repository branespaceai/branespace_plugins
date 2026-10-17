#!/usr/bin/env python3
"""Generate plugin.json for Cutroom Studio from one explicit declaration."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "plugin.json"
VERSION = "0.3.0"
PLUGIN_ID = "ai.branespace.cutroom"
PLUGIN_NAME = "Cutroom Studio"
VIEW_TYPE_ID = "cutroom.studio.view.v1"
SCRIPT_PATH = "web/cutroom.js"
STYLE_PATH = "web/cutroom.css"
# Contextual mini-apps (bridge v3): one bound record each, opened from that record's particle.
CONTEXTUAL_VIEWS: tuple[dict[str, Any], ...] = (
    {
        "view_type_id": "cutroom.project_card.contextual.v1",
        "title": "Cutroom project card",
        "description": (
            "Shows a project's format, frame rate, status, tags, description and notes "
            "beside the conversation. Read-only: it changes nothing."
        ),
        "stem": "project",
        "script_path": "web/project_card.js",
        "style_path": "web/project_card.css",
        "operations": ["read"],
    },
    {
        "view_type_id": "cutroom.media_player.contextual.v1",
        "title": "Cutroom media player",
        "description": (
            "Plays a media asset after you re-open its file from your disk, verifies the "
            "file by fingerprint, and lets you set in and out marks. Saving the file's facts "
            "and your marks goes through Branespace's review. The bytes never leave your "
            "computer."
        ),
        "stem": "media",
        "script_path": "web/media_player.js",
        "style_path": "web/media_player.css",
        "operations": ["read", "propose_update"],
    },
)
RECIPE = "semantic.text.field_utf8_nfkc.v1"
MAX_SAFE_INTEGER = 9_007_199_254_740_991


def text(*, minimum: int = 0, maximum: int) -> dict[str, Any]:
    value: dict[str, Any] = {"type": "string", "maxLength": maximum}
    if minimum:
        value["minLength"] = minimum
    return value


def choice(*values: str) -> dict[str, Any]:
    return {"type": "string", "enum": list(values)}


def integer(*, minimum: int = 0, maximum: int = MAX_SAFE_INTEGER) -> dict[str, Any]:
    return {"type": "integer", "minimum": minimum, "maximum": maximum}


def tags() -> dict[str, Any]:
    return {
        "type": "array",
        "items": {"type": "string", "minLength": 1, "maxLength": 64},
        "maxItems": 16,
    }


PROJECT_FIELDS: dict[str, dict[str, Any]] = {
    "name": text(minimum=1, maximum=160),
    "description": text(maximum=1024),
    "format": choice("1080p", "720p", "vertical_1080x1920", "square_1080"),
    "frame_rate": choice("24", "25", "30", "50", "60"),
    "status": choice("draft", "in_progress", "rendered", "archived"),
    "tags": tags(),
    "notes": text(maximum=4096),
    "yield_text": text(maximum=2048),
}
MEDIA_FIELDS: dict[str, dict[str, Any]] = {
    "name": text(minimum=1, maximum=255),
    "kind": choice("video", "audio", "image"),
    "description": text(maximum=1024),
    "container": text(maximum=64),
    "video_codec": text(maximum=64),
    "audio_codec": text(maximum=64),
    "duration_ms": integer(maximum=86_400_000),
    "width": integer(maximum=16_384),
    "height": integer(maximum=16_384),
    "size_bytes": integer(),
    "fingerprint": text(maximum=80),
    "tags": tags(),
    "notes": text(maximum=4096),
    "marks": {
        "type": "array",
        "maxItems": 32,
        "items": {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "label": text(minimum=1, maximum=80),
                "in_ms": integer(maximum=86_400_000),
                "out_ms": integer(maximum=86_400_000),
            },
            "required": ["label", "in_ms", "out_ms"],
        },
    },
    "yield_text": text(maximum=2048),
}
CONTROLS = {
    "name": "text",
    "description": "multiline_text",
    "format": "select",
    "frame_rate": "select",
    "status": "select",
    "kind": "select",
    "container": "text",
    "video_codec": "text",
    "audio_codec": "text",
    "duration_ms": "integer",
    "width": "integer",
    "height": "integer",
    "size_bytes": "integer",
    "fingerprint": "text",
    "tags": "tags",
    "notes": "multiline_text",
}
LABELS = {
    "name": "Name",
    "description": "Description",
    "format": "Format",
    "frame_rate": "Frame rate",
    "status": "Status",
    "kind": "Kind",
    "container": "Container",
    "video_codec": "Video codec",
    "audio_codec": "Audio codec",
    "duration_ms": "Duration (ms)",
    "width": "Width (px)",
    "height": "Height (px)",
    "size_bytes": "Size (bytes)",
    "fingerprint": "Fingerprint",
    "tags": "Tags",
    "notes": "Notes",
}
RECORDS: tuple[dict[str, Any], ...] = (
    {
        "stem": "project",
        "singular": "project",
        "plural": "Projects",
        "description": "A Cutroom Studio project: its format, frame rate, status and notes.",
        "fields": PROJECT_FIELDS,
        "required": ("name", "format", "frame_rate", "status"),
        "form_fields": ("name", "description", "format", "frame_rate", "status", "tags", "notes"),
        "summary": ("format", "frame_rate", "status"),
        "semantic": ("name", "description", "notes", "yield_text"),
    },
    {
        "stem": "media",
        "singular": "media asset",
        "plural": "Media assets",
        "description": (
            "A media asset known to Cutroom Studio: a video, audio or image file "
            "described by name, kind, format facts, notes and trim marks. The bytes "
            "stay in the user's files."
        ),
        "fields": MEDIA_FIELDS,
        "required": ("name", "kind"),
        "form_fields": (
            "name",
            "kind",
            "description",
            "container",
            "video_codec",
            "audio_codec",
            "duration_ms",
            "width",
            "height",
            "size_bytes",
            "fingerprint",
            "tags",
            "notes",
        ),
        "summary": ("kind", "container", "video_codec"),
        "semantic": ("name", "description", "notes", "yield_text"),
    },
)


def record_type_id(stem: str) -> str:
    return f"cutroom.{stem}.v1"


def domain_record_type(record: dict[str, Any]) -> dict[str, Any]:
    stem = record["stem"]
    return {
        "record_type_id": record_type_id(stem),
        "stable_brane_type": f"cutroom.{stem}",
        "version_brane_type": f"cutroom.{stem}.version",
        "has_version_relation_type": f"cutroom.{stem}.has_version",
        "version_content_relation_type": f"cutroom.{stem}.version.has_content_object",
        "created_event_type": f"cutroom.{stem}.created",
        "replaced_event_type": f"cutroom.{stem}.replaced",
        "tombstoned_event_type": f"cutroom.{stem}.tombstoned",
        "record_schema_id": f"cutroom.{stem}.record.v1",
        "record_schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": dict(record["fields"]),
            "required": list(record["required"]),
        },
        "display": {
            "label_field": "/name",
            "summary_fields": [f"/{name}" for name in record["summary"]],
        },
        "semantic_fields": [f"/{name}" for name in record["semantic"]],
    }


def presentation_fields(names: tuple[str, ...]) -> list[dict[str, str]]:
    return [{"name": name, "label": LABELS[name], "control": CONTROLS[name]} for name in names]


def presentations(record: dict[str, Any]) -> list[dict[str, Any]]:
    stem = record["stem"]
    singular = record["singular"]
    type_id = record_type_id(stem)
    fields = presentation_fields(record["form_fields"])
    return [
        {
            "id": f"cutroom.{stem}.presentation.create.v1",
            "domain_record_type_id": type_id,
            "operation": "create",
            "title": f"Create {singular}",
            "description": f"Add a {singular} to Cutroom Studio.",
            "fields": fields,
            "action_label": f"Create {singular}",
        },
        {
            "id": f"cutroom.{stem}.presentation.read.v1",
            "domain_record_type_id": type_id,
            "operation": "read",
            "title": f"{singular.capitalize()} details",
            "description": f"Review the current {singular} record.",
            "fields": fields,
        },
        {
            "id": f"cutroom.{stem}.presentation.update.v1",
            "domain_record_type_id": type_id,
            "operation": "update",
            "title": f"Update {singular}",
            "description": f"Replace the current {singular} fields.",
            "fields": fields,
            "action_label": "Save changes",
        },
        {
            "id": f"cutroom.{stem}.presentation.delete.v1",
            "domain_record_type_id": type_id,
            "operation": "delete",
            "title": f"Remove {singular}",
            "description": f"Logically remove this {singular} from Cutroom Studio.",
            "action_label": f"Remove {singular}",
            "confirmation": (
                f"Remove this {singular}? Its history stays in Branespace; "
                "the record is tombstoned, not erased."
            ),
        },
    ]


def semantic_facets(record: dict[str, Any]) -> list[dict[str, Any]]:
    stem = record["stem"]
    return [
        {
            "facet_id": f"cutroom.{stem}.{name}.text.v1",
            "stable_brane_type": f"cutroom.{stem}",
            "version_brane_type": f"cutroom.{stem}.version",
            "has_version_relation_type": f"cutroom.{stem}.has_version",
            "material_kind": "text",
            "material_selector": f"/{name}",
            "representation_recipe_id": RECIPE,
            "presentable_source_relation_type": f"cutroom.{stem}.has_version",
        }
        for name in record["semantic"]
    ]


def contextual_view(view: dict[str, Any]) -> dict[str, Any]:
    type_id = record_type_id(view["stem"])
    return {
        "view_type_id": view["view_type_id"],
        "title": view["title"],
        "description": view["description"],
        "script_path": view["script_path"],
        "style_path": view["style_path"],
        "record_access": [{"record_type_id": type_id, "operations": list(view["operations"])}],
        "bridge_version": 3,
        "placement": "contextual",
        "subject_access": [{"kind": "domain_record", "record_type_id": type_id}],
    }


def manifest() -> dict[str, Any]:
    stems = [record["stem"] for record in RECORDS]
    return {
        "id": PLUGIN_ID,
        "name": PLUGIN_NAME,
        "version": VERSION,
        "type": "feature",
        "entrypoints": {},
        "capabilities": {"provides": [], "requires": []},
        "brane_types": [
            name for stem in stems for name in (f"cutroom.{stem}", f"cutroom.{stem}.version")
        ],
        "relation_types": [
            name
            for stem in stems
            for name in (
                f"cutroom.{stem}.has_version",
                f"cutroom.{stem}.version.has_content_object",
            )
        ],
        "event_types": [
            f"cutroom.{stem}.{event}"
            for stem in stems
            for event in ("created", "replaced", "tombstoned")
        ],
        "projections": [],
        "streams": [],
        "migrations": [],
        "settings_schema": {},
        "runtime_artifacts": [
            SCRIPT_PATH,
            STYLE_PATH,
            *(
                path
                for view in CONTEXTUAL_VIEWS
                for path in (view["script_path"], view["style_path"])
            ),
        ],
        "domain_record_types": [domain_record_type(record) for record in RECORDS],
        "domain_record_presentations": [
            item for record in RECORDS for item in presentations(record)
        ],
        "semantic_facets": [item for record in RECORDS for item in semantic_facets(record)],
        "relevance_routes": [{"authority_mode_id": "local", "kind": "host_local_projection"}],
        "view_types": [
            {
                "view_type_id": VIEW_TYPE_ID,
                "title": PLUGIN_NAME,
                "description": (
                    "Arrange media on a timeline, apply effects and titles, and render "
                    "in the browser. Projects and media assets are Branespace records; "
                    "the cut itself stays in this tab."
                ),
                "script_path": SCRIPT_PATH,
                "style_path": STYLE_PATH,
                "record_access": [
                    {
                        "record_type_id": record_type_id(record["stem"]),
                        "operations": [
                            "query",
                            "read",
                            "present_create",
                            "present_update",
                            "present_delete",
                        ],
                    }
                    for record in RECORDS
                ],
            },
            *(contextual_view(view) for view in CONTEXTUAL_VIEWS),
        ],
    }


def render() -> str:
    return json.dumps(manifest(), indent=2, ensure_ascii=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify plugin.json is current.")
    args = parser.parse_args()
    expected = render()
    if args.check:
        current = MANIFEST_PATH.read_text(encoding="utf-8") if MANIFEST_PATH.is_file() else ""
        if current != expected:
            print("plugin.json is stale; run scripts/build_manifest.py", file=sys.stderr)
            return 1
        return 0
    MANIFEST_PATH.write_text(expected, encoding="utf-8")
    print(f"wrote {MANIFEST_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
