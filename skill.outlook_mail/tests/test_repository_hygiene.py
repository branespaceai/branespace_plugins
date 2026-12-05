"""Characters, structure limits, platform wording and secret hygiene."""

from __future__ import annotations

import re
import stat
import unittest
from pathlib import Path

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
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

# Built from fragments so that this file does not match its own scans: Google and Microsoft
# token shapes, a JWT header, a private key and JSON token fields.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "GOC" + "SPX-",
            re.escape("ya" + "29."),
            re.escape("1/" + "/0") + "[0-9A-Za-z_-]{10}",
            "ey" + "J0eXAi",
            "ey" + "JhbGci",
            "-" * 5 + "BEGIN",
            r"\"(client_secret|refresh_token|access_token)\"\s*:",
        )
    )
)
_DEVICE_WORDING = re.compile("(?i)" + "this" + " " + "mac" + r"\b")
# Stale platform claims. Only the canonical "supported only on macOS today" may remain.
_STALE_PLATFORM = re.compile("macOS" + "-only|(?<!supported )only on " + "macOS" + r"\b")
# The Windows disclosure (2026-12-05), in any letter case: Core has had a Windows computer
# resource since 2026-10-13, and since 2026-12-02 a conversation there may run only Windows
# PowerShell commands, each approved on its own, not the commands this skill uses.
WINDOWS = (
    "Core's computer resource runs on macOS, Linux and Windows",
    "on Windows a conversation may run only Windows PowerShell commands",
    "each approved on its own",
    "not the `/usr/bin/env` commands this skill uses",
    "so the skill cannot run there",
)
# What SKILL.md's first rule tells the Agent about platforms, in any letter case.
_SKILL_PLATFORMS = (
    "if the plan admits only a shell, such as Windows PowerShell or `/bin/sh`, or no computer",
    "tell the user this skill cannot run here and stop",
    "the keyring tools that Ortie uses probably cannot be reached from commands run by Branespace",
    "so this skill is supported only on macOS today",
)
# The dated correction in AGENTS.md, in any letter case.
_AGENTS_WINDOWS = (
    "2026-12-05 correction: Core has had a Windows computer resource since 2026-10-13",
    "since 2026-12-02 a conversation there may run Windows PowerShell commands",
    "so the skill cannot run there",
)


def _lacks(path: Path, fragments: tuple[str, ...]) -> list[str]:
    """Return the fragments a document lacks, ignoring letter case and line breaks."""
    text = normalized(read_text(path)).lower()
    return [fragment for fragment in fragments if fragment.lower() not in text]
# What the documents said before that correction. AGENTS.md keeps it in its dated records.
_STALE_WINDOWS = re.compile("Windows has " + "no|Windows has " + "none|runs on macOS and " + "Linux")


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

    def test_no_executable_files(self) -> None:
        for path in _files():
            self.assertFalse(
                path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH),
                path.relative_to(ROOT).as_posix(),
            )

    def test_skill_folder_holds_only_markdown(self) -> None:
        for path in SKILL_DIR.iterdir():
            if path.name not in IGNORED_NAMES:
                self.assertEqual(path.suffix, ".md", path.name)


class WordingTests(unittest.TestCase):
    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, path.relative_to(ROOT).as_posix())

    def test_platform_support_is_stated_plainly(self) -> None:
        for path in (SKILL_MD, README_MD, CATALOG_JSON):
            self.assertIn("supported only on macOS today", normalized(read_text(path)), path.name)
        for path in (SKILL_MD, SAFETY_MD, CATALOG_JSON):
            self.assertIn("runs on macOS, Linux and Windows", normalized(read_text(path)), path.name)
        for path in (SKILL_MD, SAFETY_MD, SETUP_MD, README_MD):
            self.assertEqual(_lacks(path, WINDOWS), [], path.name)
        self.assertEqual(_lacks(SKILL_MD, _SKILL_PLATFORMS), [])
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, CATALOG_JSON):
            self.assertNotRegex(normalized(read_text(path)), _STALE_WINDOWS, path.name)
        self.assertEqual(_lacks(AGENTS_MD, _AGENTS_WINDOWS), [])
        # Every file, including AGENTS.md and the tests, whose own patterns are built from
        # fragments.
        for path in _files():
            text = normalized(read_text(path))
            self.assertNotRegex(text, _STALE_PLATFORM, path.relative_to(ROOT).as_posix())

    def test_fragments_ignore_case_and_line_breaks(self) -> None:
        self.assertEqual(_lacks(SKILL_MD, tuple(fragment.upper() for fragment in WINDOWS)), [])
        self.assertEqual(_lacks(SKILL_MD, ("not in any document 7f3a",)), ["not in any document 7f3a"])

    def test_stale_platform_phrases_are_caught(self) -> None:
        for text in (
            "Core's computer resource is " + "macOS" + "-only today.",
            "The skill runs Himalaya only on " + "macOS" + " today, because",
            "It works only on " + "macOS.",
        ):
            self.assertRegex(text, _STALE_PLATFORM, text)
        self.assertNotRegex("so this skill is supported only on " + "macOS today.", _STALE_PLATFORM)


if __name__ == "__main__":
    unittest.main()
