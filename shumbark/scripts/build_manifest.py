#!/usr/bin/env python3
"""Generate plugin.json for Shumbark Studio 3D from one explicit declaration."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent_tools import contract  # noqa: E402

MANIFEST_PATH = ROOT / "plugin.json"
VERSION = "0.0.54"
PLUGIN_ID = "ai.branespace.shumbark"
PLUGIN_NAME = "Shumbark Studio 3D"
# Core keeps a view type's declaration fixed for its id in every home that activated it: the
# bridge v6 declaration with agent access is v2, so homes that ran v1 (bridge v5) can update.
VIEW_TYPE_ID = "shumbark.studio.workspace.v2"
SCRIPT_PATH = "web/shumbark.js"
STYLE_PATH = "web/shumbark.css"
# Packaged ADR-153 v5 resources: one classic worker for the compute seam.
RESOURCES: tuple[dict[str, str], ...] = (
    {"resource_id": "compute.worker", "path": "web/compute-worker.js", "kind": "worker"},
)
# The tool-result card for the scene tool (agent_tools/): its frame is the card preview bundle. Its title and
# description are part of its identity, so they are settled before any home activates it.
CARD_VIEW_TYPE_ID = "shumbark.scene.result.v1"
PREVIEW_SCRIPT_PATH = "web/shumbark-preview.js"
TOOL_PATHS = (
    "agent_tools/__init__.py",
    "agent_tools/contract.py",
    "agent_tools/scene.py",
    "agent_tools/vocabulary.py",
)
CONTRACT_REFERENCE = {
    "steward_plugin_id": PLUGIN_ID,
    "contract_id": contract.CONTRACT_ID,
    "contract_digest": contract.CONTRACT_DIGEST,
}
# The file card (ADR-153 bridge 7): a saved .shumbark file the conversation holds, shown by the same frame. The
# subject matches the Studio's file reader (ui/src/files/scene) and the frame's 16 MiB bound (platform/host/view.ts);
# tests/test_manifest.py checks both. Title and description follow Core's guide and are part of the view's identity.
FILE_VIEW_TYPE_ID = "shumbark.scene.preview.v1"
FILE_SUBJECT = {
    "kind": "file_version",
    "media_type": "application/vnd.branespace.shumbark",
    "extensions": [".shumbark"],
    "magic": "SHUMBARK",
    "max_bytes": 16 * 1024 * 1024,
}


def manifest() -> dict[str, Any]:
    return {
        "id": PLUGIN_ID,
        "name": PLUGIN_NAME,
        "version": VERSION,
        "type": "feature",
        # The scene tool: one read-only typed capability with its own plugin-stewarded contract.
        "entrypoints": {"python": "agent_tools:register"},
        "capabilities": {
            "provides": [
                {
                    "name": contract.CAPABILITY,
                    "risk_class": "low",
                    "contract_references": [CONTRACT_REFERENCE],
                }
            ],
            "requires": [],
            "contracts": [
                *json.loads((ROOT / "scripts/agent_contracts.json").read_text(encoding="utf-8")),
                contract.package(),
            ],
        },
        "brane_types": [],
        "relation_types": [],
        "event_types": [],
        "projections": [],
        "streams": [],
        "migrations": [],
        "settings_schema": {},
        "runtime_artifacts": [
            SCRIPT_PATH,
            STYLE_PATH,
            *(resource["path"] for resource in RESOURCES),
            PREVIEW_SCRIPT_PATH,
            *TOOL_PATHS,
        ],
        "view_types": [
            {
                "view_type_id": VIEW_TYPE_ID,
                "title": PLUGIN_NAME,
                "description": (
                    "A 3D modelling studio. Open, save and export .shumbark scene files "
                    "on your computer; each file action is confirmed in Branespace and "
                    "nothing is stored in Branespace."
                ),
                "script_path": SCRIPT_PATH,
                "style_path": STYLE_PATH,
                "bridge_version": 6,
                "agent_access": {
                    "describe": "shumbark.document.describe.v1",
                    "propose": "shumbark.document.propose.v1",
                },
                "placement": "workspace",
                "record_access": [],
                "operation_access": [],
                # Core stores file_access sorted; keep the manifest in the same order.
                "file_access": ["export", "open", "save"],
                "worker_access": True,
                "resources": [dict(resource) for resource in RESOURCES],
            },
            {
                "view_type_id": CARD_VIEW_TYPE_ID,
                "title": "Shumbark scene",
                "description": "Shows a 3D scene the Agent made with Shumbark, live and read-only.",
                "script_path": PREVIEW_SCRIPT_PATH,
                "bridge_version": 4,
                "placement": "contextual",
                "record_access": [],
                "operation_access": [],
                "tool_result_access": {
                    "provider_id": contract.PROVIDER_ID,
                    "capability_name": contract.CAPABILITY,
                    "contract_reference": CONTRACT_REFERENCE,
                    "response_field": "presentation_json",
                },
            },
            {
                "view_type_id": FILE_VIEW_TYPE_ID,
                "title": "3D scene",
                "description": "Explore a saved Shumbark scene.",
                "bridge_version": 7,
                "placement": "contextual",
                "script_path": PREVIEW_SCRIPT_PATH,
                "record_access": [],
                "operation_access": [],
                "subject_access": [dict(FILE_SUBJECT)],
            },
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
