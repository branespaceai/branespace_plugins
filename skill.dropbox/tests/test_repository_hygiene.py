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

# Built from fragments so that this file does not match its own scans. Dropbox's short-lived access
# tokens start with `sl.`; refresh tokens and other secrets are long runs of letters, digits, `-`
# and `_` that mix digits, capitals and small letters (64 or more here, so that the 62 letters and
# digits that the token lines spell out, long names and rules of dashes are no match). Also: a
# filled authorization header, an app key filled into Ortie's configuration or any app secret, an
# authorization code in a redirect address, tokens in JSON, signed tokens and private keys. The
# documents name the token only as "...".
_SECRET_SHAPES = re.compile(
    "|".join(
        (
            "s" + r"l\.[A-Za-z0-9._-]{16,}",
            "Bear" + r"er [A-Za-z0-9._~+/=-]{16,}",
            r"(?<![A-Za-z0-9_-])(?=[A-Za-z_-]*[0-9])(?=[0-9a-z_-]*[A-Z])(?=[0-9A-Z_-]*[a-z])"
            r"[A-Za-z0-9_-]{64,}",
            "client-" + r"id = \"(?!APP-KEY\")[^\"]*\"",
            "client-" + r"secret\s*=",
            r"[?&]" + "code=[A-Za-z0-9_-]{8}",
            r"\"(?:access|refresh)" + r"_token\": ?\"[A-Za-z0-9._-]{8}",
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
        url = "https://docs.dropboxapi.com/dropbox-api/docs/technical-reference/" + "x" * 30
        span = ('`{"path": "/Notes/meeting notes.txt", "mode": "add", "autorename": false, '
                '"strict_conflict": true}`')
        self.assertGreater(len("  " + span + ","), WIDTH)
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
        run = "AbCdEfGh0123456789" * 4
        for text in (
            "s" + "l.u." + run[:20],
            "s" + "l." + run[:30],
            'header = "Authorization: Bear' + 'er ' + run[:30] + '"',
            run,
            "client-" + 'id = "a1b2c3d4e5f6g7h"',
            "client-" + 'secret = "APP-KEY"',
            "http://localhost:8765/?" + "code=" + run[:43],
            '{"access' + '_token": "' + run[:40] + '"}',
            '{"refresh' + '_token":"' + run[:40] + '"}',
        ):
            self.assertRegex(text, _SECRET_SHAPES, text)
        for text in (
            'header = "Authorization: Bearer ..."',
            'printf \'header = "Authorization: Bearer %s"\\n\' "$DROPBOX_TOKEN"',
            "client-" + 'id = "APP-KEY"',
            "*[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._~+/=-]*",
            "-" * 90, "COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID",
            "test_lines_replace_a_file_under_noclobber_and_report_a_failed_write",
            "There is no `client-secret` line",
            "`expired_access_token`, `invalid_access_token`",
            "https://docs.dropboxapi.com/dropbox-api/docs/technical-reference/"
            "request-response-formats",
            "an authorization code, never pasted",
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
