from __future__ import annotations

import re
import subprocess
import sys
import tomllib
import unittest

from tests.support import (
    PLUGIN_ID,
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

    def test_manifest_declares_app_contracts_without_a_runtime(self) -> None:
        value = manifest()
        self.assertEqual(value["id"], PLUGIN_ID)
        self.assertEqual(value["type"], "feature")
        self.assertEqual(value["entrypoints"], {})
        capabilities = value["capabilities"]
        self.assertEqual(capabilities["provides"], [])
        self.assertEqual(capabilities["requires"], [])
        access = value["view_types"][0]["agent_access"]
        self.assertEqual(set(access), {"describe", "propose"})
        self.assertCountEqual(
            (contract["contract_id"] for contract in capabilities["contracts"]),
            access.values(),
        )
        for key in ("brane_types", "relation_types", "event_types", "projections", "streams"):
            self.assertEqual(value[key], [], key)
        self.assertEqual(value["migrations"], [])
        self.assertEqual(value["settings_schema"], {})
        self.assertNotIn("domain_record_types", value)
        self.assertEqual(value["runtime_artifacts"], RUNTIME_ARTIFACTS)
        for path in RUNTIME_ARTIFACTS:
            self.assertTrue((ROOT / path).is_file(), path)

    def test_studio_is_one_v6_workspace_with_a_document_files_and_one_worker(self) -> None:
        views = manifest()["view_types"]
        self.assertEqual(len(views), 1)
        view = views[0]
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
