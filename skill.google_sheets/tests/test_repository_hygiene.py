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
    section,
)

# Built from fragments so that this file does not match its own scans.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "GOC" + "SPX-",
            re.escape("ya" + "29."),
            re.escape("1/" + "/0") + "[0-9A-Za-z_-]{10}",
            "-" * 5 + "BEGIN",
            r"\"(client_secret|refresh_token)\"\s*:",
        )
    )
)
_DEVICE_WORDING = re.compile("(?i)" + "this" + " " + "mac" + r"\b")
# Stale platform claims, such as those in test_stale_platform_phrases_are_caught. Only the
# canonical "works only on macOS today" may remain.
_STALE_PLATFORM = re.compile("macOS" + "-only|(?<!works )only on " + "macOS" + r"\b")
# On Windows, Core's conversation computer plan admits only the Windows PowerShell that the user
# selected, each command approved on its own (Core: computer_executions/approvals/
# shell_selection.py, conversation_computer_plan and requires_individual_command_review), so the
# skill's /usr/bin/env commands cannot run there. The owner approved this wording on 2026-12-05.
_WINDOWS = (
    "Core's computer resource runs on macOS, Linux and Windows, but on Windows a conversation may"
    " run only Windows PowerShell commands, each approved on its own, not the `/usr/bin/env`"
    " commands this skill uses, so the skill cannot run there."
)
# Claims that Core's computer resource stops at macOS and Linux, or that every Web Shell
# conversation admits /usr/bin/env, built from fragments so that this file does not match them.
_STALE_WINDOWS = re.compile(
    "|".join(
        (
            re.escape("resource runs on " + "macOS and Linux"),
            re.escape("Windows has " + "none"),
            re.escape("one on " + "macOS and Linux"),
            re.escape("local_linux" + "`), but"),
            re.escape("conversations " + "do)"),
            re.escape("conversations " + "admit."),
            re.escape("plan " + "admits."),
        )
    )
)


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


class WordingTests(unittest.TestCase):
    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, path.relative_to(ROOT).as_posix())

    def test_platform_support_is_stated_plainly(self) -> None:
        for path in (README_MD, SKILL_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            self.assertIn("works only on macOS today", text, path.name)
            self.assertIn("gog run by Branespace cannot read its saved sign-in", text, path.name)
        for path in (README_MD, SKILL_MD, SAFETY_MD):
            self.assertIn(_WINDOWS, normalized(read_text(path)), path.name)
        self.assertIn(
            "If the plan admits only a shell, such as Windows PowerShell or `/bin/sh`, or no"
            " computer, tell the user this skill cannot run here and stop.",
            normalized(read_text(SKILL_MD)),
        )
        self.assertIn(
            "Core provides one on macOS, Linux and Windows, but on Windows a conversation may run"
            " only Windows PowerShell commands, each approved on its own, not the /usr/bin/env"
            " commands this skill uses, and on Linux gog run by Branespace cannot read its saved"
            " sign-in, so the skill works only on macOS today.",
            read_text(CATALOG_JSON),
        )
        requirements = normalized(section(read_text(README_MD), "## Requirements"))
        self.assertIn(
            "Linux (`ai.branespace.provider.computer.local_linux`) and Windows"
            " (`ai.branespace.provider.computer.local_windows`, an R&D candidate), but this skill"
            " works only on macOS today (see [Platforms](#platforms)).",
            requirements,
        )
        # Every file, including AGENTS.md and the tests, whose own patterns are built from
        # fragments.
        for path in _files():
            text = normalized(read_text(path))
            self.assertNotRegex(text, _STALE_PLATFORM, path.relative_to(ROOT).as_posix())
            self.assertNotRegex(text, _STALE_WINDOWS, path.relative_to(ROOT).as_posix())

    def test_stale_platform_phrases_are_caught(self) -> None:
        for text in (
            "Core's computer resource is " + "macOS" + "-only today.",
            "The skill runs gog only on " + "macOS" + " today, because",
            "which Core provides only on " + "macOS" + " today.",
            "which runs only on " + "macOS.",
        ):
            self.assertRegex(text, _STALE_PLATFORM, text)
        self.assertNotRegex("so this skill works only on " + "macOS today.", _STALE_PLATFORM)
        # Claims that leave out Core's Windows computer resource, which Core has had since
        # 2026-10-13 (corrected 2026-12-05).
        for text in (
            "Core's computer resource runs on " + "macOS and Linux, but on Linux gog",
            "Core's computer resource runs on " + "macOS and Linux; Windows has " + "none yet.",
            "Core provides one on " + "macOS and Linux, but on Linux",
            "and Linux (`ai.branespace.provider.computer.local_linux" + "`), but this skill",
            "executable `/usr/bin/env` (Web Shell conversations " + "do).",
            "the exact executable that Web Shell conversations " + "admit. Channel routes",
            "the exact executable the Web Shell computer plan " + "admits. It runs",
        ):
            self.assertRegex(text, _STALE_WINDOWS, text)
        self.assertNotRegex(_WINDOWS, _STALE_WINDOWS)


if __name__ == "__main__":
    unittest.main()
