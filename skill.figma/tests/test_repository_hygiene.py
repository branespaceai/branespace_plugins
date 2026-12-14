"""Characters, structure limits, platform wording and secret hygiene."""

from __future__ import annotations

import re
import stat
import unittest
from pathlib import Path

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    IGNORED_NAMES,
    PLATFORM_PHRASES,
    README_MD,
    ROOT,
    SAFETY_MD,
    SKILL_DIR,
    SKILL_FILES,
    SKILL_MD,
    normalized,
    read_text,
)

# Built from fragments so that this file does not match its own scans.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "fig" + "d_[A-Za-z0-9_-]{8,}",
            "fig" + "u_[A-Za-z0-9_-]{8,}",
            "GOC" + "SPX-",
            re.escape("ya" + "29."),
            "-" * 5 + "BEGIN",
            r"\"(client_secret|refresh_token|access_token)\"\s*:",
        )
    )
)
# Wording addressed to one kind of computer ("this", "your" or "a" plus the Apple brand name, or
# "on" plus it); the operating-system name "macOS" is fine. Built from fragments, as above.
_MAC = "m" + "ac"
_DEVICE_WORDING = re.compile(
    rf"(?i)\b(this|your|the user's|their|a|the) {_MAC}\b|\bon {_MAC}\b|\b{_MAC} users\b"
)
# The claim the owner update of 2026-10-01 retired: Core's computer resource now runs on Linux
# too. Built from fragments, as above.
_OS = _MAC + "OS"
_SINGLE_PLATFORM = re.compile(rf"(?i)\b{_OS}[- ]only\b|\bonly on {_OS}\b|\bonly when [^.]* {_OS}\b")
_TESTS = {
    "__init__.py",
    "fakes.py",
    "support.py",
    "test_command_policy.py",
    "test_document_facts.py",
    "test_manifest.py",
    "test_repository_hygiene.py",
    "test_script_args.py",
    "test_script_reads.py",
    "test_script_render.py",
    "test_script_source.py",
    "test_script_token.py",
    "test_script_transport.py",
    "test_skill_package.py",
}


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

    def test_skill_folder_holds_exactly_the_pages_and_the_script_none_executable(self) -> None:
        names = sorted(path.name for path in SKILL_DIR.iterdir())
        self.assertEqual(names, sorted(SKILL_FILES))
        for path in SKILL_DIR.iterdir():
            self.assertTrue(path.is_file() and not path.is_symlink(), path.name)
            self.assertFalse(
                path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH), path.name
            )

    def test_no_file_anywhere_is_executable(self) -> None:
        for path in _files():
            self.assertFalse(
                path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH),
                path.relative_to(ROOT).as_posix(),
            )

    def test_top_level_and_tests_entries(self) -> None:
        top = sorted(entry.name for entry in ROOT.iterdir() if entry.name not in IGNORED_NAMES)
        self.assertEqual(
            top,
            sorted(
                [".gitignore", "AGENTS.md", "README.md", "catalog.json", "plugin.json"]
                + ["pyproject.toml", "skills", "tests"]
            ),
        )
        tests = {entry.name for entry in (ROOT / "tests").iterdir()}
        self.assertEqual(tests - IGNORED_NAMES, _TESTS)
        self.assertEqual(sorted(entry.name for entry in (ROOT / "skills").iterdir()), ["figma"])


class WordingTests(unittest.TestCase):
    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, path.relative_to(ROOT).as_posix())

    def test_platform_wording_scan_catches_one_kind_of_computer(self) -> None:
        for text in (
            "on this M" + "ac",
            "in Terminal on your M" + "ac.",
            "on a M" + "ac",
            "M" + "ac users",
        ):
            self.assertRegex(text, _DEVICE_WORDING)
        for text in (
            "on macOS",
            "this computer",
            "Core's computer resource runs on macOS, Linux and Windows",
        ):
            self.assertNotRegex(text, _DEVICE_WORDING)

    def test_platform_status_is_stated_plainly(self) -> None:
        """Windows has a computer resource but cannot run these commands; Linux is barely tried."""
        for path in (README_MD, SKILL_MD, SAFETY_MD, CATALOG_JSON, AGENTS_MD):
            text = normalized(read_text(path))
            for phrase in PLATFORM_PHRASES:
                self.assertIn(phrase, text, path.name)

    def test_the_linux_runtime_qualifier_goes_with_the_platform_status(self) -> None:
        phrase = "starts only where Branespace runs on a Python build"
        for path in (README_MD, SKILL_MD, SAFETY_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            self.assertIn(phrase, text, path.name)
            # Core's Linux resource is no longer limited to one tested runtime, and the skill
            # still cannot run on Windows.
            for stale in ("one Linux runtime it was tested on", "the skill loads"):
                self.assertNotIn(stale, text, path.name)

    def test_no_file_says_the_computer_resource_is_for_one_system_only(self) -> None:
        for path in _files():
            self.assertNotRegex(
                normalized(read_text(path)), _SINGLE_PLATFORM, path.relative_to(ROOT).as_posix()
            )
        for text in (
            "Core's computer resource is " + _OS + "-only today.",
            "which Core provides only on " + _OS + " today",
            "only when Branespace runs on " + _OS,
        ):
            self.assertRegex(text, _SINGLE_PLATFORM)
        self.assertNotRegex("the default shell on " + _OS + ", or bash", _SINGLE_PLATFORM)


if __name__ == "__main__":
    unittest.main()
