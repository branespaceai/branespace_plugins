"""Characters, line width, structure limits, platform wording and secret hygiene."""

from __future__ import annotations

import re
import stat
import unittest
from pathlib import Path

from tests.support import (
    AGENTS_MD,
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

# Built from fragments so that this file does not match its own scans. Airtable personal access
# tokens start with `pat`, 14 letters and digits and a dot; the format of OAuth tokens and client
# secrets is not documented in the pages read, so runs of 64 hexadecimal characters, a filled
# bearer header, a token, code or key in a URL or in JSON, signed tokens and private keys are
# matched (best-effort). The documents name the token only as "...".
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "[0-9A-Fa-f]{64}",
            "(?<![A-Za-z])p" + "at[A-Za-z0-9]{14}[.]",
            "Bearer" + " [A-Za-z0-9._~+/=-]{20}",
            r"[?&](?:api_key|access_token|refresh_token|code|client_secret)=[0-9A-Za-z]{8}",
            r'"(?:access|refresh)_token"\s*:\s*"[A-Za-z0-9]',
            "ey" + r"J[0-9A-Za-z_-]{8,}\.ey" + "J",
            "-" * 5 + "BEGIN",
        )
    )
)
_DEVICE_WORDING = re.compile("(?i)" + "this" + " " + "mac" + r"\b")
# Built from fragments so that this file does not match itself.
_STALE_PLATFORM = re.compile("macOS" + "-only|only on " + "macOS" + r"\b")
WIDTH = 78
# Each place that states where the skill runs, with whether it also says "runs on macOS and
# Linux"; the catalog states it in its description.
_PLATFORM_PARTS = (
    (SKILL_MD, "## Before the first command", True),
    (SAFETY_MD, "## Platform limits", True),
    (SETUP_MD, "## 1. Check curl", False),
    (README_MD, "### 1. Check curl", False),
    (README_MD, "## Platforms", True),
    (AGENTS_MD, "## Repository invariants", True),
)
_CODE_SPAN = re.compile(r"`[^`\n]+`")
_LIST_MARKER = re.compile(r"^(?:[-*] |[0-9]+\. )")


def _walk(directory: Path):
    entries = sorted(entry for entry in directory.iterdir() if entry.name not in IGNORED_NAMES)
    yield directory, entries
    for entry in entries:
        if entry.is_dir() and not entry.is_symlink():
            yield from _walk(entry)


def _files() -> list[Path]:
    return [entry for _, entries in _walk(ROOT) for entry in entries if entry.is_file()]


def _part(path: Path, heading: str) -> str:
    """The text under a heading, up to the next heading of the same or a higher level."""
    text = read_text(path)
    level = len(heading) - len(heading.lstrip("#"))
    start = text.index(heading + "\n")
    end = re.compile(rf"^#{{1,{level}}} ", re.MULTILINE).search(text, start + len(heading))
    return normalized(text[start : end.start() if end else len(text)])


def _too_wide(text: str) -> list[str]:
    """Markdown prose lines wider than WIDTH, outside the frontmatter, fences and table rows.

    A wider line is allowed only when it cannot be broken: apart from its indentation and list
    marker it is one word, such as a long URL, or one code span with the punctuation after it.
    """
    lines = text.split("\n")
    if lines[0] == "---":
        lines = lines[lines.index("---", 1) + 1 :]
    found = []
    fenced = False
    for line in lines:
        if re.match(r" *```", line):
            fenced = not fenced
            continue
        if fenced or line.lstrip().startswith("|") or len(line) <= WIDTH:
            continue
        rest = _LIST_MARKER.sub("", line.lstrip(), count=1)
        if " " in _CODE_SPAN.sub("code", rest):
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

    def test_markdown_prose_is_wrapped(self) -> None:
        for path in _files():
            if path.suffix == ".md":
                self.assertEqual(_too_wide(read_text(path)), [], path.relative_to(ROOT).as_posix())

    def test_wrap_check_allows_only_unbreakable_lines(self) -> None:
        url = "https://airtable.com/developers/web/api/" + "x" * 50 + "/"
        span = ('`{"id":"usrL2PNC5o3H4lBEi","scopes":["data.records:read",'
                '"schema.bases:read"]}`')
        for line in ("  " + url, "- " + url, "(" + url + ",", "  " + span + ",", "| " + "x " * 50):
            self.assertEqual(_too_wide("text\n" + line + "\n"), [], line)
        for line in ("- Source: " + url, "word " * 20, "  " + span + " and more words"):
            self.assertEqual(_too_wide("text\n" + line + "\n"), [line], line)
        self.assertEqual(_too_wide("```sh\n" + "word " * 20 + "\n```\n"), [])

    def test_no_secret_shaped_values(self) -> None:
        for path in _files():
            self.assertIsNone(
                _SECRET_SHAPES.search(read_text(path)), path.relative_to(ROOT).as_posix()
            )

    def test_secret_shapes_are_recognised(self) -> None:
        hexadecimal = "0123456789abcdef" * 4
        token = "oaa" + "Tst0" * 4 + "." + "v1" + "." + "payload" * 4
        for text in (
            hexadecimal,
            "p" + "at" + "AbCdEfGhIjKlMn" + "." + hexadecimal,
            'header = "Authorization: ' + "Bearer " + token + '"',
            "https://api.airtable.com/v0/meta/whoami?" + "api_key=" + "keyAbCdEfGhIjKl",
            "http://127.0.0.1:8766/callback?" + "code=" + "AbCdEfGh12345678",
            '{"' + "access_token" + '": "' + token + '"}',
            "ey" + "JhbGciOiJIUzI1NiJ9" + ".ey" + "JzdWIiOiIxIn0",
        ):
            self.assertRegex(text, _SECRET_SHAPES, text)
        for text in (
            'header = "Authorization: Bearer ..."',
            "printf 'header = \"Authorization: Bearer %s\"\\n' \"$AIRTABLE_TOKEN\"",
            "never `api_key=` or a token in a URL", "appLkNDICXNqxSDhG", "usrL2PNC5o3H4lBEi",
            "itrUq0TQ5HS6fBtX5/rec560UJdUtocSouk", "the `access_token` field",
            "patterns and paths.", "fldK2mPq7RtX9vB4a",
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
        catalog = normalized(read_text(CATALOG_JSON))
        parts = [(path.name + " " + heading, _part(path, heading), both)
                 for path, heading, both in _PLATFORM_PARTS]
        for name, text, both in [*parts, (CATALOG_JSON.name, catalog, True)]:
            self.assertIn("runs on macOS, Linux and Windows", text, name)
            self.assertIn("may run only Windows PowerShell commands, each approved on its own",
                          text, name)
            if both:
                self.assertRegex(text, r"(runs|works) on macOS and Linux", name)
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
