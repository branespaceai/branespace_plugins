"""Characters, structure limits, platform wording and secret hygiene."""

from __future__ import annotations

import re
import stat
import unittest
from pathlib import Path

from tests.support import (
    CATALOG_JSON,
    IGNORED_NAMES,
    README_MD,
    ROOT,
    SAFETY_MD,
    SKILL_DIR,
    SKILL_MD,
    normalized,
    read_text,
)

# Built from fragments so that this file does not match its own scans: JSON web tokens, private
# keys, and stored OAuth tokens or client secrets with a value.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "ey" + "J[0-9A-Za-z_-]{20}",
            "-" * 5 + "BEGIN",
            "(access|refresh)" + r'_token"\s*:\s*"[^"]',
            "client" + r'_secret"\s*:\s*"[^"]',
        )
    )
)
_DEVICE_WORDING = re.compile("(?i)" + "this" + " " + "mac" + r"\b")


def _walk(directory: Path):
    entries = sorted(entry for entry in directory.iterdir() if entry.name not in IGNORED_NAMES)
    yield directory, entries
    for entry in entries:
        if entry.is_dir() and not entry.is_symlink():
            yield from _walk(entry)


def _files() -> list[Path]:
    return [entry for _, entries in _walk(ROOT) for entry in entries if entry.is_file()]


class CharacterTests(unittest.TestCase):
    def test_every_file_is_printable_ascii_with_lf_endings(self) -> None:
        allowed = set(range(0x20, 0x7F)) | {0x0A}
        for path in _files():
            data = path.read_bytes()
            name = path.relative_to(ROOT).as_posix()
            self.assertTrue(set(data) <= allowed, f"{name} has control, bidi or non-ASCII bytes")
            if data:
                self.assertTrue(data.endswith(b"\n"), name)
                self.assertNotRegex(data.decode("ascii"), r"[ ]\n", name)

    def test_no_secret_shaped_values(self) -> None:
        for path in _files():
            self.assertIsNone(
                _SECRET_SHAPES.search(read_text(path)), path.relative_to(ROOT).as_posix()
            )


class StructureTests(unittest.TestCase):
    def test_directory_width_and_shape(self) -> None:
        for directory, entries in _walk(ROOT):
            name = directory.relative_to(ROOT).as_posix()
            self.assertLessEqual(len(entries), 15, name)
            self.assertFalse(any(entry.is_symlink() for entry in entries), name)
            if directory != ROOT:
                has_files = any(entry.is_file() for entry in entries)
                has_dirs = any(entry.is_dir() for entry in entries)
                self.assertFalse(has_files and has_dirs, f"{name} mixes files and folders")

    def test_file_length(self) -> None:
        for path in _files():
            self.assertLessEqual(
                read_text(path).count("\n"), 1000, path.relative_to(ROOT).as_posix()
            )

    def test_skill_folder_holds_only_non_executable_markdown(self) -> None:
        for path in SKILL_DIR.iterdir():
            if path.name in IGNORED_NAMES:
                continue
            self.assertEqual(path.suffix, ".md", path.name)
            self.assertFalse(
                path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH), path.name
            )

    def test_no_file_is_executable(self) -> None:
        for path in _files():
            self.assertFalse(
                path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH),
                path.relative_to(ROOT).as_posix(),
            )


class WordingTests(unittest.TestCase):
    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, path.relative_to(ROOT).as_posix())

    def test_platform_support_is_stated_plainly(self) -> None:
        for path in (SKILL_MD, README_MD, SAFETY_MD, CATALOG_JSON):
            self.assertIn("supported only on macOS today", normalized(read_text(path)), path.name)
        for path in (SKILL_MD, README_MD, SAFETY_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            self.assertIn("runs on macOS, Linux and Windows", text, path.name)
        for path in (README_MD, SKILL_MD, SAFETY_MD, CATALOG_JSON):
            self.assertNotIn("macOS-only", read_text(path), path.name)

    def test_unverified_items_are_marked(self) -> None:
        for path in (SKILL_MD, README_MD, SAFETY_MD, CATALOG_JSON):
            self.assertRegex(normalized(read_text(path)), r"not (been )?verified", path.name)


if __name__ == "__main__":
    unittest.main()
