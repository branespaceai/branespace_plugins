"""The manifest's own shape, one version everywhere, and the folder's text hygiene."""

from __future__ import annotations

import json
import re
import tomllib
import unittest
from pathlib import Path

from mattermost_channel import rest_api, websocket

ROOT = Path(__file__).parents[1]
_GENERATED = frozenset(("__pycache__", ".ruff_cache"))


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "plugin.json").read_text("utf-8")
        self.manifest = json.loads(self.text)

    def test_manifest_round_trips_canonically(self):
        self.assertEqual(json.dumps(self.manifest, indent=2, ensure_ascii=False) + "\n", self.text)

    def test_runtime_artifacts_are_sorted_and_exactly_the_package_files(self):
        artifacts = self.manifest["runtime_artifacts"]
        self.assertEqual(artifacts, sorted(set(artifacts)))
        package = sorted(
            f"mattermost_channel/{path.name}"
            for path in (ROOT / "mattermost_channel").iterdir()
            if path.suffix in (".py", ".json")
        )
        self.assertEqual(artifacts, package)

    def test_one_version_everywhere(self):
        version = self.manifest["version"]
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
        self.assertEqual(project["version"], version)
        agent = "Branespace-Mattermost-Channel/" + ".".join(version.split(".")[:2])
        self.assertEqual((rest_api._USER_AGENT, websocket._USER_AGENT), (agent, agent))
        readme = (ROOT / "README.md").read_text("utf-8")
        pattern = r"`ai\.branespace\.channel\.mattermost` " + re.escape(version) + r"\b"
        self.assertIsNotNone(re.search(pattern, readme))

    def test_catalog_prose_names_this_plugin_within_core_bounds(self):
        catalog = json.loads((ROOT / "catalog.json").read_text("utf-8"))
        self.assertEqual(set(catalog), {"schema_version", "plugin_id", "summary", "description"})
        self.assertEqual((catalog["schema_version"], catalog["plugin_id"]), (1, self.manifest["id"]))
        self.assertLessEqual(len(catalog["summary"]), 512)
        self.assertLessEqual(len(catalog["description"]), 4096)
        for claim in ("not made or endorsed by Mattermost", "not been run against a real"):
            self.assertIn(claim, catalog["description"])


class HygieneTests(unittest.TestCase):
    def test_every_file_is_printable_ascii_with_lf_and_small(self):
        for path in sorted(ROOT.rglob("*")):
            if _GENERATED.intersection(path.relative_to(ROOT).parts) or not path.is_file():
                continue
            data = path.read_bytes()
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertEqual([b for b in data if not (32 <= b < 127 or b == 10)], [])
                self.assertTrue(data.endswith(b"\n") or not data)
                self.assertLessEqual(data.count(b"\n"), 1000)

    def test_no_directory_holds_more_than_fifteen_entries(self):
        for folder in [ROOT, *sorted(p for p in ROOT.rglob("*") if p.is_dir())]:
            if _GENERATED.intersection(folder.relative_to(ROOT).parts):
                continue
            entries = [p for p in folder.iterdir() if p.name not in _GENERATED]
            with self.subTest(folder=str(folder.relative_to(ROOT))):
                self.assertLessEqual(len(entries), 15)


if __name__ == "__main__":
    unittest.main()
