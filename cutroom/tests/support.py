from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ID = "ai.branespace.cutroom"
VIEW_TYPE_ID = "cutroom.studio.view.v3"
RECORD_TYPE_IDS = ("cutroom.project.v1", "cutroom.media.v1")
RECORD_OPERATIONS = ["query", "read", "present_create", "present_update", "present_delete"]
SCRIPT_PATH = "web/cutroom.js"
STYLE_PATH = "web/cutroom.css"
WORKER_PATH = "web/render_worker.js"
WORKER_RESOURCE_ID = "render.worker"
FILE_ACCESS = ["export", "open", "save"]
CONTEXTUAL_VIEWS = {
    "cutroom.project_card.contextual.v1": {
        "record_type_id": "cutroom.project.v1",
        "operations": ["read"],
        "script_path": "web/project_card.js",
        "style_path": "web/project_card.css",
    },
    "cutroom.media_player.contextual.v1": {
        "record_type_id": "cutroom.media.v1",
        "operations": ["read", "propose_update"],
        "script_path": "web/media_player.js",
        "style_path": "web/media_player.css",
    },
    "cutroom.editor.contextual.v1": {
        "record_type_id": "cutroom.project.v1",
        "operations": ["read", "propose_update"],
        "script_path": "web/editor.js",
        "style_path": "web/editor.css",
    },
}
RUNTIME_ARTIFACTS = [
    SCRIPT_PATH,
    STYLE_PATH,
    WORKER_PATH,
    *(
        path
        for view in CONTEXTUAL_VIEWS.values()
        for path in (view["script_path"], view["style_path"])
    ),
]
IGNORED_DIRECTORIES = {"node_modules", ".git", "__pycache__", ".ruff_cache", ".pytest_cache"}


def manifest() -> dict:
    return json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))


def authored_sources() -> tuple[Path, ...]:
    return tuple(
        sorted(
            path
            for path in (ROOT / "ui" / "src").rglob("*")
            if path.is_file() and path.suffix in {".ts", ".tsx", ".css"}
        )
    )
