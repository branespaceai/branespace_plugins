"""Characters, structure limits, allowed files, platform wording and secret hygiene."""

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
    SETUP_MD,
    SKILL_DIR,
    SKILL_FILES,
    SKILL_MD,
    STALE_PLATFORM_PHRASES,
    normalized,
    read_text,
)

# Built from fragments so that this file does not match its own scans: Asana's token shapes
# ("1/" or "2/" followed by digits and hex), private keys, email addresses, and a quoted
# credential value that is not an obvious placeholder.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            r"(?<![0-9A-Za-z])[12]/[0-9]{8,}[:/]?[0-9a-fA-F]{16,}",
            "-" * 5 + "BEGIN",
            r"[A-Za-z0-9._%+-]+" + "@" + r"[A-Za-z0-9-]+\.[A-Za-z]{2,}",
            r"\"(client_secret|access_token|refresh_token|client_id)\"\s*:\s*\"(?!fake-)(?![A-Z_]+\")"
            r"(?!%s)[^\"]{12,}\"",
        )
    )
)
# Wording addressed to one kind of computer; the operating-system name "macOS" is fine.
_MAC = "m" + "ac"
_DEVICE_WORDING = re.compile(
    rf"(?i)\b(this|your|the user's|their|a|the) {_MAC}\b|\bon {_MAC}\b|\b{_MAC} users\b"
)
_OS = _MAC + "OS"
_SINGLE_PLATFORM = re.compile(
    rf"(?i)\b{_OS}[- ]only\b|\bonly on {_OS}\b(?! (and|or) Linux)|\bonly when [^.]* {_OS}\b"
)
_TOP = {".gitignore", "AGENTS.md", "README.md", "catalog.json", "plugin.json", "pyproject.toml"}
_TOP |= {"skills", "tests"}
_TESTS = {"__init__.py", "fakes.py", "support.py", "test_command_policy.py"}
_TESTS |= {"test_document_facts.py", "test_package.py", "test_repository_hygiene.py"}
_TESTS |= {"test_script_args.py", "test_script_attachments.py", "test_script_credentials.py"}
_TESTS |= {"test_script_oauth.py", "test_script_paging.py", "test_script_reads.py"}
_TESTS |= {"test_script_source.py", "test_script_transport.py"}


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
            data, name = path.read_bytes(), path.relative_to(ROOT).as_posix()
            self.assertTrue(set(data) <= allowed, f"{name} has control, bidi or non-ASCII bytes")
            if data:
                self.assertTrue(data.endswith(b"\n"), name)
                self.assertNotRegex(data.decode("ascii"), r"[ ]\n", name)

    def test_no_secret_or_email_shaped_values(self) -> None:
        for path in _files():
            self.assertIsNone(
                _SECRET_SHAPES.search(read_text(path)), path.relative_to(ROOT).as_posix()
            )

    def test_the_secret_scan_catches_real_shapes(self) -> None:
        for text in (
            "1/" + "1204567890123456:" + "0123456789abcdef" * 2,
            "2/" + "1204567890123456/" + "1204567890123457:" + "0123456789abcdef" * 2,
            "someone" + "@" + "example.com",
            '"client_' + 'secret": "a1b2c3d4e5f6a7b8c9"',
            '{"refresh_' + 'token":"0123456789abcdefXYZ"}',
        ):
            self.assertRegex(text, _SECRET_SHAPES)
        for text in (
            '"client_secret": "CLIENT_SECRET"',
            '"access_token":"%s"',
            '"client_id": "fake-id-1"',
            "1/2",
        ):
            self.assertNotRegex(text, _SECRET_SHAPES)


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

    def test_document_budgets(self) -> None:
        """The design's line budgets (section 10.1); setup.md, README.md and AGENTS.md were raised
        by 10, 20 and 5 lines for the review's OAuth scope, rotation and retention facts, and
        SKILL.md by 2 on 2026-12-05 for the Windows computer resource fact."""
        for path, lines in ((SKILL_MD, 242), (SKILL_DIR / "commands.md", 340), (SAFETY_MD, 170)):
            self.assertLessEqual(read_text(path).count("\n"), lines, path.name)
        for path, lines in ((SETUP_MD, 160), (README_MD, 520), (AGENTS_MD, 195)):
            self.assertLessEqual(read_text(path).count("\n"), lines, path.name)

    def test_only_the_expected_files_exist_and_none_is_executable(self) -> None:
        top = {entry.name for entry in ROOT.iterdir() if entry.name not in IGNORED_NAMES}
        self.assertEqual(top, _TOP)
        self.assertEqual({entry.name for entry in (ROOT / "skills").iterdir()}, {"asana"})
        self.assertEqual({entry.name for entry in SKILL_DIR.iterdir()}, set(SKILL_FILES))
        tests = {entry.name for entry in (ROOT / "tests").iterdir()}
        self.assertEqual(tests - IGNORED_NAMES, _TESTS)
        for path in _files():
            self.assertFalse(
                path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH),
                path.relative_to(ROOT).as_posix(),
            )


class WordingTests(unittest.TestCase):
    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            name = path.relative_to(ROOT).as_posix()
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, name)
            self.assertNotRegex(normalized(read_text(path)), _SINGLE_PLATFORM, name)

    def test_the_wording_scans_catch_one_kind_of_computer(self) -> None:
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
        for text in ("Core's computer resource is " + _OS + "-only today.", "only on " + _OS):
            self.assertRegex(text, _SINGLE_PLATFORM)
        self.assertNotRegex("the default shell on " + _OS + ", or bash", _SINGLE_PLATFORM)
        self.assertNotRegex("This script runs only on " + _OS + " or Linux.", _SINGLE_PLATFORM)

    def test_platform_status_is_stated_plainly(self) -> None:
        """Windows has a computer resource but cannot run these commands; Linux is untested."""
        for path in (README_MD, SKILL_MD, SAFETY_MD, CATALOG_JSON, AGENTS_MD):
            text = normalized(read_text(path)).replace("`", "")
            for phrase in PLATFORM_PHRASES:
                self.assertIn(phrase.replace("`", ""), text, path.name)
            for phrase in STALE_PLATFORM_PHRASES:
                self.assertNotIn(phrase, text, path.name)
        self.assertIn(
            "On Linux it is the distribution's python3 package.", normalized(read_text(SETUP_MD))
        )


if __name__ == "__main__":
    unittest.main()
