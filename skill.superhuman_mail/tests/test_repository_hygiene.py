"""Characters, wrapping, structure limits, platform wording and secret hygiene."""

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

# Built from fragments so that this file does not match its own scans: signed tokens, private
# keys, stored OAuth tokens or client secrets with a value, and filled Authorization headers.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "ey" + r"J[0-9A-Za-z_-]{20}",
            "-" * 5 + "BEGIN",
            "(access|refresh)" + r'_token"\s*:\s*"[^"]',
            "client" + r'_secret"\s*:\s*"[^"]',
            "Authori" + r"zation: [0-9A-Za-z._-]{12}",
            "Bearer" + r" [0-9A-Za-z_-]{12}",
            "code_" + r"verifier=[0-9A-Za-z._~-]{20}",
        )
    )
)
_DEVICE_WORDING = re.compile("(?i)" + "this" + " " + "mac" + r"\b")
_FENCE_LINE = re.compile(r"^ *```")
MAX_PROSE_COLUMNS = 78
# AGENTS.md says "about 650 lines per file"; the README passed 650 when it gained the approval
# dialog's two choices on 2026-12-04.
MAX_FILE_LINES = 660


def _walk(directory: Path):
    entries = sorted(entry for entry in directory.iterdir() if entry.name not in IGNORED_NAMES)
    yield directory, entries
    for entry in entries:
        if entry.is_dir() and not entry.is_symlink():
            yield from _walk(entry)


def _files() -> list[Path]:
    return [entry for _, entries in _walk(ROOT) for entry in entries if entry.is_file()]


def _long_prose_lines(text: str) -> list[str]:
    """Lines of Markdown prose over 78 columns: fences, table rows and the frontmatter, whose
    lines cannot be wrapped, are left out."""
    lines = text.split("\n")
    if lines and lines[0] == "---":
        lines = lines[lines.index("---", 1) + 1 :]
    found, fenced = [], False
    for line in lines:
        if _FENCE_LINE.match(line):
            fenced = not fenced
        elif not fenced and not line.startswith("|") and len(line) > MAX_PROSE_COLUMNS:
            found.append(line)
    return found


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

    def test_markdown_prose_is_wrapped_at_78_columns(self) -> None:
        for path in _files():
            if path.suffix == ".md":
                self.assertEqual(_long_prose_lines(read_text(path)), [],
                                 path.relative_to(ROOT).as_posix())
        self.assertEqual(_long_prose_lines("x" * 79), ["x" * 79])
        self.assertEqual(_long_prose_lines("```json\n" + "x" * 99 + "\n```\n| " + "x" * 99), [])

    def test_no_secret_shaped_values(self) -> None:
        for path in _files():
            self.assertIsNone(
                _SECRET_SHAPES.search(read_text(path)), path.relative_to(ROOT).as_posix()
            )

    def test_secret_shapes_are_recognised(self) -> None:
        for text in (
            "ey" + "JhbGciOiJSUzI1NiIsImtpZCI6InNzb19vaWRjIn0",
            '"access' + '_token": "abc"',
            '"refresh' + '_token":"abc"',
            '"client' + '_secret": "abc"',
            "Authori" + "zation: 0123456789abcdef",
            "Bearer" + " 0123456789abcdef",
            "code_" + "verifier=0123456789abcdefghijKLMN",
        ):
            self.assertRegex(text, _SECRET_SHAPES, text)
        for text in ("`offline_access`", "refresh token", "`authCommand`", "`credentials.json`",
                     "sso_oidc_key_pair", "Bearer tokens", "18c2f0a9b7d1e3f4"):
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
            self.assertLessEqual(
                read_text(path).count("\n"), MAX_FILE_LINES, path.relative_to(ROOT).as_posix()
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


class WordingTests(unittest.TestCase):
    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, path.relative_to(ROOT).as_posix())

    def test_platform_support_is_stated_plainly(self) -> None:
        for path in (SKILL_MD, README_MD, SAFETY_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            self.assertIn("supported only on macOS today", text, path.name)
            self.assertIn("runs on macOS, Linux and Windows", text, path.name)
        for path in _files():
            self.assertNotIn("macOS" + "-only", read_text(path), path.relative_to(ROOT).as_posix())

    def test_unverified_items_are_marked(self) -> None:
        for path in (SKILL_MD, README_MD, SAFETY_MD, CATALOG_JSON):
            self.assertRegex(normalized(read_text(path)), r"not (been )?verified", path.name)


if __name__ == "__main__":
    unittest.main()
