"""The rules that prevent an overwrite stay in the steps where the Agent meets them.

pdftotext, qpdf and Ghostscript replace an existing file without asking. What stops them is the
order of SKILL.md's numbered steps: check the account and the paths, then write right after, in
the same Run, with each write approved once. So these tests read each rule in its own step, not
anywhere in the file, and check every page cap and Ghostscript floor that a document states
against the policy in support.py.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from tests.support import (
    CHECK_OPTION,
    COMMANDS_MD,
    DOCUMENTS,
    GS_MINIMUM,
    LIST_PAGES,
    LS,
    PLUGIN_JSON,
    SHOW_PAGES,
    SKILL_MD,
    WRITES,
    classify,
    normalized,
    out_dir_allows_writes,
    read_text,
    section,
)

_STEP = re.compile(r"(?ms)^(\d+)\. (.*?)(?=^\d+\. |\Z)")
_FOLDER = "/Users/alice/Documents"
_PDF = f"{_FOLDER}/report.pdf"
_SAME_RUN = " right after, in the same Run"


def _steps(path: Path, heading: str) -> list[str]:
    """The numbered steps of a section, in order, with whitespace collapsed."""
    found = _STEP.findall(section(read_text(path), heading))
    numbers = [int(number) for number, _ in found]
    if numbers != list(range(1, len(numbers) + 1)):
        raise AssertionError(f"{heading} numbers its steps from 1: {numbers}")
    return [normalized(body) for _, body in found]


def _step(heading: str, number: int) -> str:
    return _steps(SKILL_MD, heading)[number - 1]


class ApprovalStepTests(unittest.TestCase):
    def test_each_write_asks_for_approve_once(self) -> None:
        step = _step("## Every job starts with the properties", 5)
        self.assertTrue(step.startswith("Approvals."), step)
        for name in WRITES:
            self.assertIn(f'"{name}"', step)
        self.assertIn("ask the user to choose **Approve once**", step)
        self.assertNotRegex(step, r"choose \*\*(?:Allow for this request|Deny)\*\*")
        self.assertIn("without asking", step)


class CheckBeforeWriteTests(unittest.TestCase):
    def test_extraction_checks_the_account_and_the_paths_first(self) -> None:
        step = _step("## Text", 3)
        self.assertTrue(step.startswith("**Extract text.**"), step)
        self.assertLess(step.index('run "check account"'), step.index('Run "check paths"'))
        for phrase in (
            "starts with `-`",
            "starts with `d`",
            "is the account",
            "6th or 9th character",
            "TEXTFILE is reported with `No such file or directory`",
            "If TEXTFILE already exists, never overwrite it",
            "owned by another account or writable by its group or others",
            "tell the user and stop",
        ):
            self.assertIn(phrase, step)

    def test_extraction_runs_right_after_the_check(self) -> None:
        self.assertTrue(_step("## Text", 4).startswith('Run "extract text"' + _SAME_RUN))
        self.assertTrue(_step("## Text", 5).startswith('Run "check paths" with only TEXTFILE'))

    def test_each_copy_is_checked_right_before_it_is_written(self) -> None:
        for number, name, placeholder in (
            (1, "compress losslessly", "LOSSLESS"),
            (5, "compress with Ghostscript", "GSFILE"),
        ):
            step = _step("## Smaller copy", number)
            check = step.find('"check paths" under the conditions of Text step 3')
            write = step.find(f'"{name}"{_SAME_RUN}')
            self.assertGreaterEqual(check, 0, step)
            self.assertGreater(write, check, step)
            self.assertIn(f"with {placeholder}", step[check:write])

    def test_no_step_runs_a_write_any_other_way(self) -> None:
        skill = normalized(read_text(SKILL_MD))
        for name in WRITES:
            self.assertEqual(skill.count(f'"{name}"{_SAME_RUN}'), 1, name)
            for match in re.finditer(rf'\b[Rr]un "{name}"', skill):
                self.assertTrue(skill.startswith(_SAME_RUN, match.end()), name)


class OutputFolderTests(unittest.TestCase):
    def test_only_a_folder_that_the_account_owns_and_nobody_else_can_write(self) -> None:
        date = "Dec  6 10:00"
        accepted = (
            f"drwxr-xr-x  5 alice  staff  160 {date} {_FOLDER}",
            f"drwx------  4 alice  staff  128 {date} /Users/alice/Desktop",
            f"drwxr-x---  2 alice  staff   64 {date} /Users/alice/My Files",
            # The check cannot read an access control list (+) or a security context (.).
            f"drwx------+ 4 alice  staff  128 {date} /Users/alice/Downloads",
            f"drwxr-xr-x. 2 alice alice 4096 {date} /home/alice/docs",
        )
        refused = (
            # macOS's Drop Box: other accounts may write to it without reading it.
            f"drwx-wx-wx  3 alice  staff   96 {date} /Users/alice/Public/Drop Box",
            f"drwxrwxr-x  2 alice  staff   64 {date} /Users/alice/Team",
            f"drwxrwsr-x  2 alice  staff   64 {date} /srv/team",
            f"drwxr-xrwx  2 alice  staff   64 {date} /Users/alice/Open",
            f"drwx----w-  2 alice  staff   64 {date} /Users/alice/Inbox",
            f"drwxr-xr-x  5 bob    staff  160 {date} /Users/bob/Documents",
            f"drwxr-xr-x  5 alicia staff  160 {date} /Users/alicia/Documents",
            f"drwxrwxrwt 12 root   wheel  384 {date} /private/tmp",
            f"lrwxr-xr-x  1 alice  staff   12 {date} /Users/alice/Docs -> /tmp",
            f"-rw-r--r--  1 alice  staff 2048 {date} {_PDF}",
            "ls: /Users/alice/Missing: No such file or directory",
            "drwxr-xr-x",
            "",
        )
        for line in accepted:
            self.assertTrue(out_dir_allows_writes(line, "alice"), line)
        for line in refused:
            self.assertFalse(out_dir_allows_writes(line, "alice"), line)

    def test_a_chosen_stem_is_a_file_name_only(self) -> None:
        allowed = normalized(section(read_text(SKILL_MD), "## Allowed commands"))
        names = normalized(section(read_text(COMMANDS_MD), "## Names of the new files"))
        for text in (allowed, names):
            self.assertIn("never holding `/`", text)
        self.assertIn("NEWFILE always lies directly in OUT_DIR", allowed)
        with self.assertRaisesRegex(AssertionError, "directly in OUT_DIR"):
            classify((LS, CHECK_OPTION, _PDF, _FOLDER, f"{_FOLDER}/archive/report.txt"))


class StructureStepTests(unittest.TestCase):
    def test_structure_runs_only_on_pdfs_that_are_not_encrypted(self) -> None:
        step = _step("## Properties", 2)
        self.assertIn('run "structure", but only when `Encrypted:` is `no`', step)
        self.assertIn("user password", step)
        for version in ("12.4.3", "12.4.1"):
            self.assertIn(f"before {version}", step)
        check = normalized(section(read_text(COMMANDS_MD), "## 3. Structure check"))
        self.assertIn('only when "properties" shows `Encrypted:` as `no`', check)


class CapTests(unittest.TestCase):
    def test_skill_md_states_the_policy_caps(self) -> None:
        allowed = normalized(section(read_text(SKILL_MD), "## Allowed commands"))
        tail = r"at most (\d+) pages \(LAST is at most FIRST \+ (\d+)\)"
        for forms, cap in (
            ('"show text" covers', SHOW_PAGES),
            ('"page sizes", "fonts" and "images" cover', LIST_PAGES),
        ):
            found = re.findall(re.escape(forms) + " " + tail, allowed)
            self.assertEqual(found, [(str(cap), str(cap - 1))], forms)
        self.assertIn(f'Run "show text" for at most {SHOW_PAGES} pages', _step("## Text", 2))
        self.assertIn(f'"fonts", at most {LIST_PAGES} pages', _step("## Properties", 3))
        self.assertIn(f"range of at most {LIST_PAGES} pages", _step("## Properties", 4))

    def test_commands_md_states_the_same_caps(self) -> None:
        commands = read_text(COMMANDS_MD)
        rules = normalized(section(commands, "## Rules for every command"))
        self.assertIn(
            f'at most {SHOW_PAGES} pages for "show text" and at most {LIST_PAGES} for "page sizes"',
            rules,
        )
        for heading, cap in (
            ("## 2. Page sizes, fonts and images", LIST_PAGES),
            ("## 4. Show text", SHOW_PAGES),
        ):
            text = normalized(section(commands, heading))
            self.assertIn(f"For at most {cap} pages per command", text)

    def test_every_stated_cap_is_a_policy_cap(self) -> None:
        for path in (*DOCUMENTS, PLUGIN_JSON):
            text = normalized(read_text(path))
            for value in re.findall(r"(?i)\b(?:at most|up to) (\d+) (?:pages\b|for \")", text):
                self.assertIn(int(value), (SHOW_PAGES, LIST_PAGES), path.name)
            for value in re.findall(r"FIRST \+ (\d+)", text):
                self.assertIn(int(value), (SHOW_PAGES - 1, LIST_PAGES - 1), path.name)


class GhostscriptFloorTests(unittest.TestCase):
    # Ghostscript's versions are 9 to 11 with a two-digit minor, such as 9.56.1 and 10.08.0, so
    # qpdf's 12.4.3 and Poppler's 26.11.0 do not match.
    _VERSION = r"((?:9|1[01])\.\d{2}\.\d+)"
    _FLOOR = re.compile(
        rf"\b{_VERSION} or later"
        rf"|\bonly (?:from|at|for)(?: version)? {_VERSION}"
        rf"|\bGhostscript before {_VERSION}"
    )

    def test_every_document_states_the_policy_floor(self) -> None:
        for path in DOCUMENTS:
            found = self._FLOOR.findall(normalized(read_text(path)))
            versions = {version for groups in found for version in groups if version}
            self.assertEqual(versions, {GS_MINIMUM}, path.name)

    def test_the_floor_is_where_the_version_is_checked(self) -> None:
        step = _step("## Smaller copy", 3)
        self.assertIn(f"a version of {GS_MINIMUM} or later", step)
        self.assertIn(f"only from {GS_MINIMUM}", step)
        check = section(read_text(COMMANDS_MD), "## 8. Check Ghostscript and the header")
        self.assertIn(f"Go on only for {GS_MINIMUM} or later", normalized(check))


if __name__ == "__main__":
    unittest.main()
