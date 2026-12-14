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
    SETUP_MD,
    SKILL_DIR,
    SKILL_MD,
    normalized,
    read_text,
)

# Built from fragments so that this file does not match its own scans: a filled ActiveCampaign
# key header, long runs of hexadecimal digits such as an API key might be (ActiveCampaign does
# not document the key's format), and signed tokens and private keys. The documents name a key
# only as "...", and markers have 32 hexadecimal characters.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "Api" + r"-Token: *[0-9A-Za-z]",
            "[0-9A-Fa-f]{" + "48,}",
            "ey" + r"J[0-9A-Za-z_-]{8,}\.ey" + "J",
            "-" * 5 + "BEGIN",
        )
    )
)
_DEVICE_WORDING = re.compile("(?i)" + "this" + " " + "mac" + r"\b")
# Built from fragments so that this file does not match itself.
_STALE_PLATFORM = re.compile("macOS" + "-only|only on " + "macOS" + r"\b")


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

    def test_secret_shapes_are_recognised(self) -> None:
        key = "0123456789abcdef" * 4 + "01234567"
        for text in (
            'header = "Api' + '-Token: ' + key + '"',
            "Api" + "-Token: k",
            key,
            "ey" + "JhbGciOiJIUzI1NiJ9.ey" + "J0ZXN0IjoxfQ",
            "-" * 5 + "BEGIN PRIVATE KEY",
        ):
            self.assertRegex(text, _SECRET_SHAPES, text)
        for text in (
            'header = "Api-Token: ..."',
            'printf \'header = "Api-Token: %s"\\n\'',
            "`Api-Token` header",
            "[branespace-activecampaign:" + "3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1" + "]",
        ):
            self.assertNotRegex(text, _SECRET_SHAPES, text)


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
            # The limit is 1,000 lines; keep headroom for later wording.
            self.assertLessEqual(
                read_text(path).count("\n"), 900, path.relative_to(ROOT).as_posix()
            )

    def test_no_file_is_executable_and_no_script_is_shipped(self) -> None:
        for path in _files():
            name = path.relative_to(ROOT).as_posix()
            self.assertFalse(
                path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH), name
            )
            self.assertFalse(path.read_bytes().startswith(b"#!"), name)
            if not name.startswith("tests/"):
                self.assertIn(path.suffix, {".md", ".json", ".toml", ""}, name)

    def test_skill_folder_holds_only_markdown(self) -> None:
        for path in SKILL_DIR.iterdir():
            if path.name not in IGNORED_NAMES:
                self.assertEqual(path.suffix, ".md", path.name)

    def test_key_files_are_ignored(self) -> None:
        self.assertIn("\n*.curl\n", read_text(ROOT / ".gitignore"))


class WordingTests(unittest.TestCase):
    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, path.relative_to(ROOT).as_posix())

    def test_platform_support_is_stated_plainly(self) -> None:
        for path in (SKILL_MD, SAFETY_MD, SETUP_MD, README_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            self.assertIn("runs on macOS, Linux and Windows", text, path.name)
            self.assertIn("may run only Windows PowerShell commands, each approved on its own",
                          text, path.name)
            if path != SETUP_MD:
                self.assertRegex(text, r"(runs|works) on macOS and Linux", path.name)
        for path in _files():
            name = path.relative_to(ROOT).as_posix()
            self.assertNotRegex(normalized(read_text(path)), _STALE_PLATFORM, name)

    def test_stale_platform_wording_is_recognised(self) -> None:
        for text in (
            "Core's computer resource is " + "macOS" + "-only today.",
            "The skill works only on\n" + "macOS today.",
            "It runs only on " + "macOS.",
        ):
            self.assertRegex(normalized(text), _STALE_PLATFORM, text)
        self.assertNotRegex(normalized("runs on macOS and Linux"), _STALE_PLATFORM)


if __name__ == "__main__":
    unittest.main()
