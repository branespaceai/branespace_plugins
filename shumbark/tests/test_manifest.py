from __future__ import annotations

import re
import subprocess
import sys
import tomllib
import unittest

from tests.support import (
    CARD_VIEW_TYPE_ID,
    PLUGIN_ID,
    PREVIEW_SCRIPT_PATH,
    RESOURCES,
    ROOT,
    RUNTIME_ARTIFACTS,
    SCRIPT_PATH,
    STYLE_PATH,
    VIEW_TYPE_ID,
    manifest,
)


class ManifestTests(unittest.TestCase):
    def test_manifest_is_generated_output(self) -> None:
        completed = subprocess.run(
            (sys.executable, "-I", "-B", "scripts/build_manifest.py", "--check"),
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_manifest_declares_app_contracts_and_one_read_only_tool(self) -> None:
        value = manifest()
        self.assertEqual(value["id"], PLUGIN_ID)
        self.assertEqual(value["type"], "feature")
        # The scene tool is the only Python: a read-only typed capability with its own contract.
        self.assertEqual(value["entrypoints"], {"python": "agent_tools:register"})
        capabilities = value["capabilities"]
        self.assertEqual(
            [item["name"] for item in capabilities["provides"]], ["shumbark.scene.show"]
        )
        self.assertEqual(capabilities["provides"][0]["risk_class"], "low")
        self.assertEqual(capabilities["requires"], [])
        access = value["view_types"][0]["agent_access"]
        self.assertEqual(set(access), {"describe", "propose"})
        self.assertCountEqual(
            (contract["contract_id"] for contract in capabilities["contracts"]),
            [*access.values(), "shumbark.scene.show.v1"],
        )
        for key in ("brane_types", "relation_types", "event_types", "projections", "streams"):
            self.assertEqual(value[key], [], key)
        self.assertEqual(value["migrations"], [])
        self.assertEqual(value["settings_schema"], {})
        self.assertNotIn("domain_record_types", value)
        self.assertEqual(value["runtime_artifacts"], RUNTIME_ARTIFACTS)
        for path in RUNTIME_ARTIFACTS:
            self.assertTrue((ROOT / path).is_file(), path)

    def test_the_scene_card_is_a_script_only_tool_result_view(self) -> None:
        views = manifest()["view_types"]
        self.assertEqual(
            [view["view_type_id"] for view in views], [VIEW_TYPE_ID, CARD_VIEW_TYPE_ID]
        )
        card = views[1]
        self.assertEqual((card["bridge_version"], card["placement"]), (4, "contextual"))
        self.assertEqual(card["script_path"], PREVIEW_SCRIPT_PATH)
        self.assertNotIn("style_path", card)
        self.assertEqual((card["record_access"], card["operation_access"]), ([], []))
        self.assertEqual(card["tool_result_access"]["response_field"], "presentation_json")
        self.assertLessEqual(len(card["description"]), 100)

    def test_studio_is_one_v6_workspace_with_a_document_files_and_one_worker(self) -> None:
        view = manifest()["view_types"][0]
        self.assertEqual(
            sorted(view),
            sorted(
                [
                    "view_type_id",
                    "title",
                    "description",
                    "script_path",
                    "style_path",
                    "bridge_version",
                    "agent_access",
                    "placement",
                    "record_access",
                    "operation_access",
                    "file_access",
                    "worker_access",
                    "resources",
                ]
            ),
        )
        self.assertEqual(view["view_type_id"], VIEW_TYPE_ID)
        self.assertEqual(view["bridge_version"], 6)
        self.assertEqual(view["placement"], "workspace")
        self.assertEqual((view["script_path"], view["style_path"]), (SCRIPT_PATH, STYLE_PATH))
        self.assertEqual(view["record_access"], [])
        self.assertEqual(view["operation_access"], [])
        # Core normalises file_access to sorted order; the declaration matches it exactly.
        self.assertEqual(view["file_access"], ["export", "open", "save"])
        self.assertIs(view["worker_access"], True)
        self.assertEqual(view["resources"], RESOURCES)
        self.assertRegex(view["view_type_id"], r"^[a-z][a-z0-9_]*(\.[a-z0-9_]+)+$")
        self.assertLessEqual(len(view["description"].encode()), 512)
        self.assertNotIn("3ds", view["description"].casefold())

    def test_every_version_marker_agrees(self) -> None:
        version = manifest()["version"]
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(pyproject["project"]["version"], version)
        source = (ROOT / "ui" / "src" / "app" / "version.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r'VERSION = "([^"]+)"', source).group(1), version)
        self.assertIn(f"{version}", (ROOT / "README.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
