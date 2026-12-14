"""Characters, structure limits, platform wording, status and secret hygiene."""

from __future__ import annotations

import re
import stat
import unittest
from pathlib import Path

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    IGNORED_NAMES,
    PLUGIN_JSON,
    README_MD,
    ROOT,
    SAFETY_MD,
    SETUP_MD,
    SKILL_DIR,
    SKILL_MD,
    normalized,
    read_text,
)

# Built from fragments so that this file does not match its own scans: private keys, bearer
# tokens, and AWS, GitHub, Slack and OpenAI-style keys.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "-" * 5 + "BEGIN",
            "Bearer" + " [0-9A-Za-z._-]{20}",
            "AK" + "IA[0-9A-Z]{16}",
            "gh" + "[pousr]_[0-9A-Za-z]{30}",
            "xo" + "x[abpr]-[0-9A-Za-z-]{10}",
            r"\bs" + "k-[0-9A-Za-z_-]{20}",
        )
    )
)
_DEVICE_WORDING = re.compile("(?i)" + "this" + " " + "mac" + r"\b")
# The repository allows 1,000 lines per file; keep headroom for later edits.
_MAX_LINES = 900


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
        for sample in ("-" * 5 + "BEGIN PRIVATE KEY", "AK" + "IA" + "A" * 16, "gh" + "p_" + "a" * 36):
            self.assertIsNotNone(_SECRET_SHAPES.search(sample))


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
                read_text(path).count("\n"), _MAX_LINES, path.relative_to(ROOT).as_posix()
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
        for path in (SKILL_MD, SAFETY_MD, SETUP_MD, README_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            self.assertIn("runs on macOS, Linux and Windows", text, path.name)
            self.assertIn("Windows PowerShell", text, path.name)
        for path in (SKILL_MD, SAFETY_MD, README_MD):
            self.assertIn("has not yet been run on either", normalized(read_text(path)), path.name)
        self.assertIn("Windows is not supported", normalized(read_text(AGENTS_MD)))
        for path in (README_MD, SKILL_MD, SAFETY_MD, CATALOG_JSON):
            self.assertNotIn("macOS-only", read_text(path), path.name)

    def test_no_stale_core_facts(self) -> None:
        # Facts older templates state: Core now also offers "Allow for this request", selects
        # history without a fixed window (context compaction) and installs signed Registry
        # packages.
        for path in (*DOCUMENTS, PLUGIN_JSON):
            text = normalized(read_text(path)).lower()
            for phrase in (
                "that one command only",
                "each approval applies",
                "10 earlier turns",
                "12,000 characters",
                "passes on only the newest turns",
                "keeps no reply",
                "cannot yet install packages",
                "does not yet install packages",
                "remote package acquisition is not admitted",
            ):
                self.assertNotIn(phrase, text, f"{path.name}: {phrase}")

    def test_no_research_labels(self) -> None:
        # Built from fragments so that this file does not match its own scan.
        labels = ("R&" + "D candidate", "(R&" + "D)")
        for path in _files():
            text = read_text(path)
            for label in labels:
                self.assertFalse(label in text, f"{path.relative_to(ROOT).as_posix()}: {label}")

    def test_untested_status_and_independence_are_stated(self) -> None:
        for path in (README_MD, CATALOG_JSON, AGENTS_MD):
            self.assertIn("not yet run on real pdfs", normalized(read_text(path)).lower(), path.name)
        self.assertIn("None of these commands has been run", normalized(read_text(COMMANDS_MD)))
        for path in (README_MD, CATALOG_JSON):
            self.assertIn(
                "not made or endorsed by the Poppler, qpdf or Ghostscript projects",
                normalized(read_text(path)),
                path.name,
            )


if __name__ == "__main__":
    unittest.main()
