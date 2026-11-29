"""The plugin's own shape: canonical manifest, declared artifacts, one version, hygiene."""

from __future__ import annotations

import json
import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
GENERATED = {"__pycache__", ".ruff_cache"}


def files():
    return sorted(
        path
        for path in ROOT.rglob("*")
        if path.is_file() and not GENERATED.intersection(path.relative_to(ROOT).parts)
    )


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
            f"email_channel/{path.name}"
            for path in (ROOT / "email_channel").iterdir()
            if path.is_file()
        )
        self.assertEqual(artifacts, package)

    def test_one_version_everywhere(self):
        version = self.manifest["version"]
        self.assertEqual(version, "0.1.0")
        project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
        self.assertEqual((project["version"], project["dependencies"]), (version, []))
        readme = (ROOT / "README.md").read_text("utf-8")
        pattern = r"`ai\.branespace\.channel\.email` " + re.escape(version) + r"\b"
        self.assertIsNotNone(re.search(pattern, readme))

    def test_catalog_entry_matches_and_is_bounded(self):
        catalog = json.loads((ROOT / "catalog.json").read_text("utf-8"))
        self.assertEqual(set(catalog), {"schema_version", "plugin_id", "summary", "description"})
        self.assertEqual(catalog["plugin_id"], self.manifest["id"])
        self.assertLessEqual(len(catalog["summary"].encode()), 512)
        self.assertLessEqual(len(catalog["description"].encode()), 4096)
        self.assertIn("not been run against a real mail account", catalog["description"])


class HygieneTests(unittest.TestCase):
    def test_every_file_is_printable_ascii_with_lf_and_bounded(self):
        for path in files():
            with self.subTest(path=str(path.relative_to(ROOT))):
                data = path.read_bytes()
                self.assertTrue(all(byte == 10 or 32 <= byte < 127 for byte in data))
                if data:
                    self.assertTrue(data.endswith(b"\n"))
                self.assertLessEqual(data.count(b"\n"), 1000)

    def test_no_directory_holds_more_than_fifteen_entries(self):
        directories = [ROOT] + [
            path
            for path in ROOT.rglob("*")
            if path.is_dir() and not GENERATED.intersection(path.relative_to(ROOT).parts)
        ]
        for directory in directories:
            entries = [entry for entry in directory.iterdir() if entry.name not in GENERATED]
            with self.subTest(directory=str(directory.relative_to(ROOT))):
                self.assertLessEqual(len(entries), 15)


if __name__ == "__main__":
    unittest.main()
