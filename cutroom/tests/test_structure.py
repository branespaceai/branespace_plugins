from __future__ import annotations

import json
import unicodedata
import unittest

from tests.support import IGNORED_DIRECTORIES, PLUGIN_ID, ROOT

LINE_LIMIT = 1000
ENTRY_LIMIT = 15
COUNTED_SUFFIXES = {".py", ".ts", ".tsx", ".mjs", ".css", ".md", ".html", ".toml"}
PREVIEW_PATH = "registry/preview.webp"
ALT = (
    "Cutroom Studio editing a travel teaser: the media bin, a sunrise under the title "
    "Northern Coast in the Program monitor, the clip inspector and a four-track timeline"
)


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

    def test_catalog_sidecar_is_bounded_plain_text_with_a_preview(self) -> None:
        # Core reads a catalog.json beside plugin.json first, so the one in registry/ stays alone.
        self.assertFalse((ROOT / "catalog.json").exists())
        raw = (ROOT / "registry" / "catalog.json").read_bytes()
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
        self.assertEqual(value["preview"], {"path": PREVIEW_PATH, "alt": ALT})
        self.assertLessEqual(len(ALT.encode()), 256)
        self.assertEqual(ALT, ALT.strip())
        self.assertFalse(any(unicodedata.category(char) == "Cc" for char in ALT))
        for text in (value["summary"], value["description"], ALT):
            self.assertTrue(text.strip())
            self.assertFalse(any(ord(char) < 32 and char not in "\n\t" for char in text))

    def test_catalog_preview_is_a_bounded_webp_outside_the_runtime_artifacts(self) -> None:
        image = ROOT / PREVIEW_PATH
        self.assertFalse(image.parent.is_symlink() or image.is_symlink())
        self.assertTrue(image.is_file())
        content = image.read_bytes()
        self.assertLessEqual(len(content), 524_288)
        # Core identifies the format from the bytes; the file name says the same.
        self.assertEqual((content[:4], content[8:12]), (b"RIFF", b"WEBP"))
        # A new screenshot must never change the release identity or ask for a version bump.
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertNotIn(PREVIEW_PATH, manifest["runtime_artifacts"])

    def test_disposable_rd_tooling_is_not_part_of_the_runtime_artifacts(self) -> None:
        value = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        for path in value["runtime_artifacts"]:
            self.assertFalse(path.startswith(("rd/", "docs/", "ui/", "tests/", "scripts/")), path)


if __name__ == "__main__":
    unittest.main()
