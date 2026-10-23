from __future__ import annotations

import json
import unittest

from tests.support import IGNORED_DIRECTORIES, PLUGIN_ID, ROOT

LINE_LIMIT = 1000
ENTRY_LIMIT = 15
COUNTED_SUFFIXES = {".py", ".ts", ".tsx", ".mjs", ".css", ".md", ".html", ".toml"}


def tracked_directories():
    for directory in (ROOT, *(path for path in ROOT.rglob("*") if path.is_dir())):
        if any(part in IGNORED_DIRECTORIES for part in directory.relative_to(ROOT).parts):
            continue
        if "vendor" in directory.relative_to(ROOT).parts:
            continue
        yield directory


class StructureTests(unittest.TestCase):
    def test_directories_stay_within_fifteen_entries(self) -> None:
        for directory in tracked_directories():
            entries = [
                entry for entry in directory.iterdir() if entry.name not in IGNORED_DIRECTORIES
            ]
            self.assertLessEqual(len(entries), ENTRY_LIMIT, directory)

    def test_source_files_stay_within_a_thousand_lines(self) -> None:
        for directory in tracked_directories():
            for path in directory.iterdir():
                if path.is_file() and path.suffix in COUNTED_SUFFIXES:
                    self.assertLessEqual(
                        len(path.read_text(encoding="utf-8").splitlines()), LINE_LIMIT, path
                    )

    def test_catalog_sidecar_is_bounded_plain_text(self) -> None:
        raw = (ROOT / "catalog.json").read_bytes()
        self.assertLessEqual(len(raw), 8192)
        value = json.loads(raw)
        self.assertEqual(sorted(value), ["description", "plugin_id", "schema_version", "summary"])
        self.assertEqual(value["schema_version"], 1)
        self.assertEqual(value["plugin_id"], PLUGIN_ID)
        self.assertLessEqual(len(value["summary"].encode()), 512)
        self.assertLessEqual(len(value["description"].encode()), 4096)
        for text in (value["summary"], value["description"]):
            self.assertTrue(text.strip())
            self.assertFalse(any(ord(char) < 32 and char not in "\n\t" for char in text))

    def test_disposable_rd_tooling_is_not_part_of_the_runtime_artifacts(self) -> None:
        value = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        for path in value["runtime_artifacts"]:
            self.assertFalse(path.startswith(("rd/", "docs/", "ui/", "tests/", "scripts/")), path)


if __name__ == "__main__":
    unittest.main()
