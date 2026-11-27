from __future__ import annotations

import json
import unicodedata
import unittest

from tests.support import IGNORED_DIRECTORIES, PLUGIN_ID, ROOT

LINE_LIMIT = 1000
ENTRY_LIMIT = 15
COUNTED_SUFFIXES = {".py", ".ts", ".tsx", ".mjs", ".css", ".md", ".html", ".toml", ".json"}
ALT = (
    "Shumbark Studio 3D in four viewports, with a path-traced copper teapot, glass sphere, "
    "gold ring and red block on marble"
)


def tracked_directories():
    for directory in (ROOT, *(path for path in ROOT.rglob("*") if path.is_dir())):
        parts = directory.relative_to(ROOT).parts
        if any(part in IGNORED_DIRECTORIES for part in parts) or "vendor" in parts:
            continue
        yield directory


class StructureTests(unittest.TestCase):
    def test_directories_stay_within_fifteen_entries(self) -> None:
        for directory in tracked_directories():
            entries = [
                entry for entry in directory.iterdir() if entry.name not in IGNORED_DIRECTORIES
            ]
            self.assertLessEqual(len(entries), ENTRY_LIMIT, directory)

    def test_directories_hold_files_or_subdirectories_but_not_both(self) -> None:
        # The plugin root and ui/ are package roots: their metadata files sit beside source folders.
        roots = {ROOT, ROOT / "ui"}
        for directory in tracked_directories():
            if directory in roots:
                continue
            entries = [
                entry for entry in directory.iterdir() if entry.name not in IGNORED_DIRECTORIES
            ]
            kinds = {entry.is_dir() for entry in entries}
            self.assertLessEqual(len(kinds), 1, directory)

    def test_source_files_stay_within_a_thousand_lines(self) -> None:
        for directory in tracked_directories():
            for path in directory.iterdir():
                if (
                    path.is_file()
                    and path.suffix in COUNTED_SUFFIXES
                    and path.name != "package-lock.json"
                ):
                    lines = len(path.read_text(encoding="utf-8").splitlines())
                    self.assertLessEqual(lines, LINE_LIMIT, path)

    def test_catalog_sidecar_is_bounded_plain_text(self) -> None:
        raw = (ROOT / "catalog.json").read_bytes()
        self.assertLessEqual(len(raw), 8192)
        value = json.loads(raw)
        self.assertEqual(
            sorted(value), ["description", "plugin_id", "preview", "schema_version", "summary"]
        )
        self.assertEqual(value["schema_version"], 2)
        self.assertEqual(value["plugin_id"], PLUGIN_ID)
        self.assertLessEqual(len(value["summary"].encode()), 512)
        self.assertLessEqual(len(value["description"].encode()), 4096)
        # The preview follows Core's sidecar rules: a plain relative path and trimmed one-line alt.
        self.assertEqual(value["preview"], {"path": "registry/preview.webp", "alt": ALT})
        self.assertLessEqual(len(ALT.encode()), 256)
        self.assertEqual(ALT, ALT.strip())
        self.assertFalse(any(unicodedata.category(char) == "Cc" for char in ALT))
        image = ROOT / "registry" / "preview.webp"
        self.assertFalse(image.parent.is_symlink() or image.is_symlink())
        self.assertTrue(image.is_file())
        self.assertLessEqual(image.stat().st_size, 524_288)
        for text in (value["summary"], value["description"], ALT):
            self.assertTrue(text.strip())
            self.assertFalse(any(ord(char) < 32 and char not in "\n\t" for char in text))
            # Public catalog text describes the style without third-party product marks.
            self.assertNotIn("3ds", text.casefold())
            self.assertNotIn("autodesk", text.casefold())

    def test_runtime_artifacts_are_the_web_bundles_and_the_tool_package(self) -> None:
        # The R&D harness (ui/harness) and every other source stay out of what Core installs.
        value = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        for path in value["runtime_artifacts"]:
            self.assertTrue(path.startswith(("web/", "agent_tools/")), path)


if __name__ == "__main__":
    unittest.main()
