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
VERSION = "0.7.2"
PLUGIN_ID = "ai.branespace.cutroom"
PLUGIN_NAME = "Cutroom Studio"
# The workspace view uses the ADR-153 v6 application profile: physical files, a worker and the
# Agent's live document. Core fixes a view id's declaration for a home's whole history, so a
# change to the bridge version or to agent_access needs a new id (v2 was the bridge v5 view).
VIEW_TYPE_ID = "cutroom.studio.view.v3"
SCRIPT_PATH = "web/cutroom.js"
STYLE_PATH = "web/cutroom.css"
WORKER_RESOURCE_ID = "render.worker"
WORKER_PATH = "web/render_worker.js"
FILE_ACCESS = ("export", "open", "save")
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
    {
        "view_type_id": "cutroom.editor.contextual.v1",
        "title": "Cutroom editor",
        "description": (
            "Opens Cutroom Studio on this project beside the conversation. The saved cut "
            "loads with its clips, effects, transitions and titles; media files are "
            "re-opened from your disk and matched by fingerprint. Saving replaces the "
            "project's timeline through Branespace's review. The bytes never leave your "
            "computer."
        ),
        "stem": "project",
        "script_path": "web/editor.js",
        "style_path": "web/editor.css",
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


def boolean() -> dict[str, Any]:
    return {"type": "boolean"}


def closed(properties: dict[str, dict[str, Any]], required: tuple[str, ...]) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": list(required),
    }


def array(items: dict[str, Any], maximum: int) -> dict[str, Any]:
    return {"type": "array", "items": items, "maxItems": maximum}


# The saved cut: the `cutroom.project.timeline.v1` document of ui/src/timeline/model.ts in its
# stored form (ui/src/timeline/storage.ts): integers only, closed objects, and absent keys where
# the editor keeps null. tests/test_contextual.py checks the vocabulary against the TypeScript.
TIMELINE_SCHEMA_ID = "cutroom.project.timeline.v1"
DAY_US = 86_400_000_000
MAX_TIMELINE_MEDIA = 64
MAX_TIMELINE_TRACKS = 8
MAX_TIMELINE_CLIPS = 256
MAX_CLIP_EFFECTS = 16
EFFECT_TYPES = (
    "color",
    "grayscale",
    "sepia",
    "invert",
    "blur",
    "sharpen",
    "vignette",
    "pixelate",
    "chroma_key",
)
TRANSITION_TYPES = (
    "cross_dissolve",
    "dip_to_black",
    "wipe_left",
    "wipe_right",
    "slide_left",
    "slide_right",
)
MAX_KEYFRAMES = 32
EASINGS = ("linear", "ease_in_out")
# Keyframe value ranges per animated clip property (ui/src/timeline/keyframes.ts PROPERTY_RANGES);
# the static transform and level fields share them.
ANIMATED_PROPERTIES: dict[str, tuple[int, int]] = {
    "x_milli": (-2000, 2000),
    "y_milli": (-2000, 2000),
    "scale_milli": (1, 10_000),
    "rotation_millideg": (-3_600_000, 3_600_000),
    "opacity_milli": (0, 1000),
    "gain_milli": (0, 2000),
    "mask_x_milli": (-1000, 1000),
    "mask_y_milli": (-1000, 1000),
    "mask_width_milli": (0, 2000),
    "mask_height_milli": (0, 2000),
    "mask_feather_milli": (0, 1000),
}
MEDIA_KINDS = ("file", "title", "image", "audio", "shape")
SHAPE_TYPES = ("rectangle", "ellipse", "polygon", "star")
MASK_SHAPES = ("rectangle", "ellipse")
MATTE_MODES = ("alpha", "alpha_inverted", "luma", "luma_inverted")
# Every effect parameter of the catalogue with the widest range any effect gives it.
EFFECT_PARAMETERS: dict[str, tuple[int, int]] = {
    "brightness_milli": (-1000, 1000),
    "contrast_milli": (0, 3000),
    "saturation_milli": (0, 3000),
    "hue_millideg": (-180_000, 180_000),
    "amount_milli": (0, 2000),
    "radius_px": (0, 60),
    "softness_milli": (0, 1000),
    "size_px": (2, 200),
    "red": (0, 255),
    "green": (0, 255),
    "blue": (0, 255),
    "similarity_milli": (0, 1000),
    "smoothness_milli": (0, 1000),
}


def timeline_schema() -> dict[str, Any]:
    identifier = text(minimum=1, maximum=64)
    time_us = integer(maximum=DAY_US)
    settings = closed(
        {
            "width": integer(minimum=2, maximum=16_384),
            "height": integer(minimum=2, maximum=16_384),
            "fps_num": integer(minimum=1, maximum=1000),
            "fps_den": integer(minimum=1, maximum=1001),
            "sample_rate": integer(minimum=8000, maximum=192_000),
        },
        ("width", "height", "fps_num", "fps_den", "sample_rate"),
    )
    title = closed(
        {
            "text": text(maximum=400),
            "font_px": integer(minimum=8, maximum=400),
            "color": text(minimum=7, maximum=7),
            "background": text(minimum=7, maximum=7),
            "align": choice("left", "center", "right"),
            "y_milli": integer(maximum=1000),
            "weight": choice("normal", "bold"),
        },
        ("text", "font_px", "color", "align", "y_milli", "weight"),
    )
    shape = closed(
        {
            "type": choice(*SHAPE_TYPES),
            "fill": text(minimum=7, maximum=7),
            "stroke": text(minimum=7, maximum=7),
            "stroke_px": integer(maximum=200),
            "radius_milli": integer(maximum=500),
            "points": integer(minimum=3, maximum=12),
            "inner_milli": integer(minimum=100, maximum=900),
            "width_milli": integer(minimum=10, maximum=2000),
            "height_milli": integer(minimum=10, maximum=2000),
        },
        (
            "type",
            "stroke_px",
            "radius_milli",
            "points",
            "inner_milli",
            "width_milli",
            "height_milli",
        ),
    )
    media = closed(
        {
            "id": identifier,
            "name": text(minimum=1, maximum=255),
            "size_bytes": integer(),
            "fingerprint": text(maximum=80),
            "duration_us": time_us,
            "width": integer(minimum=1, maximum=16_384),
            "height": integer(minimum=1, maximum=16_384),
            "has_video": boolean(),
            "has_audio": boolean(),
            "kind": choice(*MEDIA_KINDS),
            "title": title,
            "shape": shape,
        },
        ("id", "name", "size_bytes", "fingerprint", "duration_us", "has_video", "has_audio"),
    )
    track = closed(
        {
            "id": text(minimum=1, maximum=16),
            "kind": choice("video", "audio"),
            "name": text(minimum=1, maximum=32),
            "hidden": boolean(),
            "muted": boolean(),
            "locked": boolean(),
        },
        ("id", "kind", "name"),
    )
    bounded = {
        name: integer(minimum=low, maximum=high)
        for name, (low, high) in ANIMATED_PROPERTIES.items()
    }
    mask = closed(
        {
            "shape": choice(*MASK_SHAPES),
            "x_milli": bounded["mask_x_milli"],
            "y_milli": bounded["mask_y_milli"],
            "width_milli": bounded["mask_width_milli"],
            "height_milli": bounded["mask_height_milli"],
            "feather_milli": bounded["mask_feather_milli"],
            "rotation_millideg": bounded["rotation_millideg"],
            "invert": boolean(),
        },
        (
            "shape",
            "x_milli",
            "y_milli",
            "width_milli",
            "height_milli",
            "feather_milli",
            "rotation_millideg",
            "invert",
        ),
    )
    transform = closed(
        {
            name: bounded[name]
            for name in ("x_milli", "y_milli", "scale_milli", "rotation_millideg")
        },
        ("x_milli", "y_milli", "scale_milli", "rotation_millideg"),
    )
    animation = closed(
        {
            name: array(
                closed(
                    {"t_us": time_us, "value": bounded[name], "ease": choice(*EASINGS)},
                    ("t_us", "value", "ease"),
                ),
                MAX_KEYFRAMES,
            )
            for name in ANIMATED_PROPERTIES
        },
        (),
    )
    effect = closed(
        {
            "id": identifier,
            "type": choice(*EFFECT_TYPES),
            "enabled": boolean(),
            "params": closed(
                {
                    key: integer(minimum=low, maximum=high)
                    for key, (low, high) in EFFECT_PARAMETERS.items()
                },
                (),
            ),
        },
        ("id", "type", "enabled", "params"),
    )
    transition = closed(
        {"type": choice(*TRANSITION_TYPES), "duration_us": integer(minimum=1, maximum=DAY_US)},
        ("type", "duration_us"),
    )
    clip = closed(
        {
            "id": identifier,
            "media_id": identifier,
            "track": integer(maximum=MAX_TIMELINE_TRACKS - 1),
            "start_us": time_us,
            "in_us": time_us,
            "out_us": integer(minimum=1, maximum=DAY_US),
            "gain_milli": bounded["gain_milli"],
            "opacity_milli": bounded["opacity_milli"],
            "transform": transform,
            "effects": array(effect, MAX_CLIP_EFFECTS),
            "transition_in": transition,
            "fade_in_us": time_us,
            "fade_out_us": time_us,
            "animation": animation,
            "mask": mask,
            "matte": choice(*MATTE_MODES),
        },
        (
            "id",
            "media_id",
            "track",
            "start_us",
            "in_us",
            "out_us",
            "gain_milli",
            "opacity_milli",
            "transform",
            "effects",
            "fade_in_us",
            "fade_out_us",
        ),
    )
    return closed(
        {
            "schema": choice(TIMELINE_SCHEMA_ID),
            "settings": settings,
            "media": array(media, MAX_TIMELINE_MEDIA),
            "tracks": array(track, MAX_TIMELINE_TRACKS),
            "clips": array(clip, MAX_TIMELINE_CLIPS),
        },
        ("schema", "settings", "media", "tracks", "clips"),
    )


PROJECT_FIELDS: dict[str, dict[str, Any]] = {
    "name": text(minimum=1, maximum=160),
    "description": text(maximum=1024),
    "format": choice("1080p", "720p", "vertical_1080x1920", "square_1080", "custom"),
    # A custom frame: both apply only when format is "custom"; H.264 needs even numbers, so the
    # Studio rounds odd values down.
    "custom_width": integer(minimum=16, maximum=8192),
    "custom_height": integer(minimum=16, maximum=8192),
    "frame_rate": choice("24", "25", "30", "50", "60"),
    "status": choice("draft", "in_progress", "rendered", "archived"),
    "tags": tags(),
    "notes": text(maximum=4096),
    "yield_text": text(maximum=2048),
    "timeline": timeline_schema(),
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
    "custom_width": "integer",
    "custom_height": "integer",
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
    "custom_width": "Custom width (px)",
    "custom_height": "Custom height (px)",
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
        "form_fields": (
            "name",
            "description",
            "format",
            "custom_width",
            "custom_height",
            "frame_rate",
            "status",
            "tags",
            "notes",
        ),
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
        "capabilities": {
            "provides": [],
            "requires": [],
            "contracts": json.loads(
                (ROOT / "scripts/agent_contracts.json").read_text(encoding="utf-8")
            ),
        },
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
            WORKER_PATH,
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
                    "Arrange media on a timeline, apply effects, titles and shapes, and "
                    "render in the browser. Projects and media assets are Branespace "
                    "records. The File menu opens and saves Cutroom project files on your "
                    "computer and the Render sheet exports the finished MP4; Branespace "
                    "confirms every file action. Rendering runs in a worker. With a "
                    "conversation open beside the Studio, the Branespace Agent can read a "
                    "description of the open cut and stage a title as a preview. You confirm "
                    "who receives the description first, and only your Apply changes the cut."
                ),
                "script_path": SCRIPT_PATH,
                "style_path": STYLE_PATH,
                "bridge_version": 6,
                "agent_access": {
                    "describe": "cutroom.document.describe.v1",
                    "propose": "cutroom.document.propose.v1",
                },
                "placement": "workspace",
                "file_access": list(FILE_ACCESS),
                "worker_access": True,
                "resources": [
                    {"resource_id": WORKER_RESOURCE_ID, "path": WORKER_PATH, "kind": "worker"}
                ],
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
