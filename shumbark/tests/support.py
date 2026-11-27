from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ID = "ai.branespace.shumbark"
VIEW_TYPE_ID = "shumbark.studio.workspace.v2"
SCRIPT_PATH = "web/shumbark.js"
STYLE_PATH = "web/shumbark.css"
WORKER_PATH = "web/compute-worker.js"
RUNTIME_ARTIFACTS = [SCRIPT_PATH, STYLE_PATH, WORKER_PATH]
# The card preview's bundle: built and checked like the others, declared once Core admits its view (bridge version 7).
PREVIEW_SCRIPT_PATH = "web/shumbark-preview.js"
RESOURCES = [{"resource_id": "compute.worker", "path": WORKER_PATH, "kind": "worker"}]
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
