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
    PLUGIN_JSON,
    README_MD,
    ROOT,
    SAFETY_MD,
    SETUP_MD,
    SKILL_DIR,
    SKILL_FILES,
    SKILL_MD,
    read_text,
)

DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)
DOCUMENTS += (PLUGIN_JSON,)

# Built from fragments so that this file does not match its own scans.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "-" * 5 + "BEGIN",
            r"\"(client_" + r"secret|access_" + r"token)\"\s*:",
            "ey" + r"J[A-Za-z0-9_-]{10,}\.",
            "X-Amz-" + "Signature=",
            "X-Amz-" + "Credential=",
            "p8" + r"e-[A-Za-z0-9_-]{16,}",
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

    def test_secret_scan_sees_the_adobe_shapes(self) -> None:
        for sample in (
            '{"client_' + 'secret": "x"}',
            '"access_' + 'token" : 1',
            "ey" + "JhbGciOiJSUzI1NiJ9.x",
            "?X-Amz-" + "Signature=abc",
            "p8" + "e-abcdefghijklmnop1234",
        ):
            self.assertIsNotNone(_SECRET_SHAPES.search(sample), sample)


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

    def test_skill_folder_holds_the_four_pages_and_the_script_none_executable(self) -> None:
        names = sorted(path.name for path in SKILL_DIR.iterdir() if path.name not in IGNORED_NAMES)
        self.assertEqual(names, sorted(SKILL_FILES))
        for path in SKILL_DIR.iterdir():
            if path.name in IGNORED_NAMES:
                continue
            self.assertFalse(
                path.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH), path.name
            )


class WordingTests(unittest.TestCase):
    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, path.relative_to(ROOT).as_posix())

    def test_computer_resource_platforms_are_stated_plainly(self) -> None:
        # Owner update 2026-10-01: Core's computer resource runs on macOS and Linux; this
        # skill is untested on Linux, whose tested runtime lacks /usr/bin/python3. (Corrected
        # 2026-12-05: Core has had a Windows computer resource since 2026-10-13; since
        # 2026-12-02 a conversation there may run Windows PowerShell commands, each approved on
        # its own, but not the `/usr/bin/env` commands this skill uses.)
        for path in (README_MD, SKILL_MD, SAFETY_MD, AGENTS_MD):
            text = " ".join(read_text(path).split())
            for phrase in (
                "Core's computer resource runs on macOS, Linux and Windows",
                "on Windows a conversation may run only Windows PowerShell commands",
                "the distribution's",
                "untested",
            ):
                self.assertIn(phrase, text, path.name)
        catalog = " ".join(read_text(CATALOG_JSON).split())
        self.assertIn("Core provides on macOS, Linux and Windows", catalog)
        stale = ("macOS-" + "only", "only on " + "macOS", "no computer resource for " + "Linux")
        stale += ("until a computer resource exists",)
        for path in DOCUMENTS:
            text = " ".join(read_text(path).split())
            for phrase in stale:
                self.assertNotIn(phrase, text, (path.name, phrase))

    def test_corrected_statements_stay_corrected(self) -> None:
        stale = {
            SAFETY_MD: ("kick-" + "start", "by third parties"),
            README_MD: ("third parties may not use Adobe output",),
            COMMANDS_MD: ("has_" + "structure",),
            SETUP_MD: ('ends with `"ok": true`',),
        }
        for path, phrases in stale.items():
            text = " ".join(read_text(path).split())
            for phrase in phrases:
                self.assertNotIn(phrase, text, (path.name, phrase))

    def test_adobe_attribution_and_disclaimer_are_stated(self) -> None:
        for path in (README_MD, CATALOG_JSON):
            text = " ".join(read_text(path).split())
            self.assertIn("Powered by Adobe Document Cloud", text, path.name)
            self.assertIn("not made or endorsed by Adobe", text, path.name)
        self.assertIn("<http://acrobat.adobe.com>", read_text(README_MD))


if __name__ == "__main__":
    unittest.main()
