from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ID = "ai.branespace.cutroom"
VIEW_TYPE_ID = "cutroom.studio.view.v1"
RECORD_TYPE_IDS = ("cutroom.project.v1", "cutroom.media.v1")
RECORD_OPERATIONS = ["query", "read", "present_create", "present_update", "present_delete"]
SCRIPT_PATH = "web/cutroom.js"
STYLE_PATH = "web/cutroom.css"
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
