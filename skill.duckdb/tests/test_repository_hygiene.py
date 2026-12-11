"""Characters, structure limits, platform wording, public copy and secret hygiene."""

from __future__ import annotations

import re
import stat
import unittest
from pathlib import Path

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    DOCUMENTS,
    IGNORED_NAMES,
    PLUGIN_JSON,
    README_MD,
    ROOT,
    SAFETY_MD,
    SKILL_DIR,
    SKILL_MD,
    normalized,
    read_text,
)

# Built from fragments so that this file does not match its own scans: private keys, bearer
# tokens, and the access tokens of common hosts.
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "-" * 5 + "BEGIN",
            "Bearer" + " [0-9A-Za-z._-]{20}",
            "gh" + "[pousr]_[0-9A-Za-z]{30}",
            "hf" + "_[0-9A-Za-z]{30}",
            "AK" + "IA[0-9A-Z]{16}",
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

    def test_no_executable_or_script_files(self) -> None:
        for path in _files():
            name = path.relative_to(ROOT).as_posix()
            self.assertFalse(path.stat().st_mode & stat.S_IXUSR, name)
            if not name.startswith("tests/"):
                self.assertNotIn(path.suffix, {".py", ".sh", ".sql", ".js"}, name)


class WordingTests(unittest.TestCase):
    def test_platform_wording_is_neutral(self) -> None:
        for path in _files():
            self.assertNotRegex(read_text(path), _DEVICE_WORDING, path.relative_to(ROOT).as_posix())

    def test_platform_support_is_stated_plainly(self) -> None:
        for path in (SKILL_MD, SAFETY_MD, README_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            self.assertIn("runs on macOS, Linux and Windows", text, path.name)
            self.assertIn("only Windows PowerShell commands", text, path.name)
        for path in (SKILL_MD, SAFETY_MD, README_MD):
            self.assertIn(
                "has not yet been run through Branespace on either",
                normalized(read_text(path)),
                path.name,
            )
        for path in (README_MD, SKILL_MD, SAFETY_MD, CATALOG_JSON):
            self.assertNotIn("macOS-only", read_text(path), path.name)

    def test_no_stale_core_facts(self) -> None:
        # Facts older plugins predate: Core offers "Allow for this request" (73677b440), selects
        # history without a fixed window (305c0dd10) and installs signed Registry packages
        # (ADR-176).
        for path in (*DOCUMENTS, PLUGIN_JSON):
            text = normalized(read_text(path)).lower()
            for phrase in (
                "that one command only",
                "10 earlier turns",
                "12,000 characters",
                "passes on only the newest turns",
                "cannot yet install packages",
                "does not yet install packages",
                "remote package acquisition is not admitted",
            ):
                self.assertNotIn(phrase, text, f"{path.name}: {phrase}")

    def test_public_copy_has_no_rd_labels(self) -> None:
        # Built from fragments so that this file does not match its own scan.
        labels = ("R&D" + " candidate", "(" + "R&D" + ")")
        for path in _files():
            text = read_text(path)
            for label in labels:
                self.assertNotIn(label, text, path.relative_to(ROOT).as_posix())

    def test_test_status_and_independence_are_stated(self) -> None:
        for path in (README_MD, CATALOG_JSON, AGENTS_MD):
            text = normalized(read_text(path)).lower()
            self.assertRegex(text, r"not yet (?:been )?run through branespace", path.name)
            self.assertIn("with a real duckdb", text, path.name)
            self.assertNotRegex(text, r"not (?:yet )?(?:been )?run with a real duckdb", path.name)
        for path in (README_MD, CATALOG_JSON):
            self.assertIn(
                "not made or endorsed by the DuckDB project", normalized(read_text(path)), path.name
            )

    def test_readme_gives_the_registry_and_checkout_routes(self) -> None:
        text = normalized(read_text(README_MD))
        self.assertIn("[Branespace Registry](https://registry.branespace.ai/plugins)", text)
        self.assertIn("**System > Settings > Plugins Manager**", text)
        self.assertIn("--plugin-source-root", text)
        self.assertIn("onboarding first", text)


if __name__ == "__main__":
    unittest.main()
