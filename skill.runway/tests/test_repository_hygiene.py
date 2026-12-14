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

# Built from fragments so that this file does not match its own scans: Runway keys, signed
# tokens, private keys, filled Authorization headers and stored secrets with a value. The
# documents name a key only as `%s`, `...` or `key_` alone, which none of these match.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "key" + r"_[0-9a-f]{16}",
            "ey" + r"J[0-9A-Za-z_-]{20}",
            "-" * 5 + "BEGIN",
            "Authori" + r"zation: [0-9A-Za-z._~+/=|-]{12}",
            "Bearer" + r" [0-9A-Za-z._~+/=|-]{12}",
            "(access|refresh|api)" + r'_(token|key|secret)"?\s*[:=]\s*"?[0-9A-Za-z]',
            "RUNWAYML_API_SECRET" + r"=\S",
        )
    )
)
_DEVICE_WORDING = re.compile("(?i)" + "this" + " " + "mac" + r"\b")
# Built from fragments so that this file does not match itself.
_STALE_PLATFORM = re.compile("macOS" + "-only|only on " + "macOS" + r"\b")
_FENCE_LINE = re.compile(r"^ *```")
MAX_PROSE_COLUMNS = 78
MAX_FILE_LINES = 650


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
            "key" + "_" + "0123456789abcdef" * 8,
            "ey" + "JhbGciOiJIUzI1NiJ9" + "AbCdEfGhIjKlMnOpQrStUvWxYz",
            'header = "Authori' + 'zation: Bearer ' + "key" + "_" + "abcdef0123456789" + '"',
            "Authori" + "zation: 0123456789abcdef",
            "Bearer" + " 0123456789abcdef",
            '"api' + '_key": "abc"',
            "RUNWAYML_API_SECRET" + "=" + "key_x",
        ):
            self.assertRegex(text, _SECRET_SHAPES, text)
        for text in ('header = "Authorization: Bearer %s"', 'header = "Authorization: Bearer ..."',
                     "`Authorization`", "`key_`", "`key_` followed by 128 hexadecimal characters",
                     "17f20503-6c24-4c16-946b-35dbbce2af2f", "4294967295",
                     "`RUNWAYML_API_SECRET`", "0123456789abcdef", "?_jwt=abc.def-ghi_jkl"):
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
        for path in (SKILL_MD, SAFETY_MD, README_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            self.assertIn("runs on macOS, Linux and Windows", text, path.name)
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

    def test_unverified_items_are_marked(self) -> None:
        for path in (SKILL_MD, README_MD, SAFETY_MD):
            self.assertRegex(normalized(read_text(path)), r"not (been )?verified", path.name)
        self.assertRegex(normalized(read_text(CATALOG_JSON)), r"Not yet run against", "catalog")


if __name__ == "__main__":
    unittest.main()
