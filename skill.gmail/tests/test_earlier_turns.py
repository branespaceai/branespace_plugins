"""Facts that later turns need stay within Branespace's history window: the Agent restates GOG
and ACCOUNT, keeps each reply small, and the documents tell the user so."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    README_MD,
    SETUP_MD,
    SKILL_MD,
    normalized,
    read_text,
)

# What this skill lists; everything else here is worded the same in every gog skill (Gmail,
# Google Contacts, Google Calendar and Google Drive).
LISTED = "threads, messages, labels or drafts"
HISTORY = (
    "When a conversation outgrows the model's context budget, Branespace replaces earlier turns"
    " with a summary, which may not keep exact values: keep each reply under about 6,000"
    f" characters, show at most 25 {LISTED} in one reply and offer the rest, and restate in each"
    " reply the facts that a later turn will need."
)
RESTATE = (
    "These include GOG and ACCOUNT: restate both verbatim, in one short line, in every reply that"
    " shows a review or reports a command's result, so that later turns still have them when the"
    " user's messages that gave them survive only in a summary."
)
ASK_AGAIN = (
    "A summary is not such a message or line: if neither those messages nor such a line of yours"
    " is visible, ask the user for both again and run nothing until they give them."
)
ACCOUNT_REUSE = (
    "signed in with, as the user named it or as an earlier message of yours restated it (item"
    " 5). If the user has not named it in this conversation, ask."
)
PATH_REUSE = (
    "`/opt/homebrew/bin/gog`, as the user gave it or as an earlier message of yours restated it"
    " (item 5). If the user has not given it in this conversation,"
)
PLACEHOLDERS = (
    "Placeholders: GOG is gog's absolute path and ACCOUNT the user's Google address or gog"
    " alias, both as the user gave them or as an earlier message of yours restated them"
    " (SKILL.md, Before the first command, item 5); WORK_DIR is the plan's working directory."
)
SETUP_RESTATED = (
    "Then tell the Agent the account address and the output of `command -v gog` (in PowerShell,"
    " `(Get-Command gog).Source`). The Agent restates both in its replies, so that later turns of"
    " a long conversation still have them, and asks for them again when it no longer sees them."
)
README_RESTATED = (
    "give it to the Agent together with your account address. The skill never looks the path up"
    " itself. The Agent restates both in its replies, so that later turns of a long conversation"
    " still have them, and asks you for them again when it no longer sees them."
)


def earlier_turns_item() -> str:
    """Return SKILL.md's Earlier turns item, up to the next item or heading."""
    text = read_text(SKILL_MD)
    start = text.index("5. **Earlier turns.**")
    ends = [end for end in (text.find("\n6. ", start), text.find("\n## ", start)) if end >= 0]
    return normalized(text[start : min(ends)])


class EarlierTurnsTests(unittest.TestCase):
    def test_earlier_turns_item_keeps_the_history_window_rules(self) -> None:
        item = earlier_turns_item()
        skill = normalized(read_text(SKILL_MD))
        for sentence in (HISTORY, RESTATE, ASK_AGAIN):
            self.assertIn(sentence, item)
            self.assertEqual(skill.count(sentence), 1, sentence)

    def test_account_and_path_may_come_from_a_restated_line(self) -> None:
        skill = normalized(read_text(SKILL_MD))
        for clause in (ACCOUNT_REUSE, PATH_REUSE):
            self.assertIn(clause, skill)

    def test_placeholders_and_setup_say_the_agent_restates_them(self) -> None:
        self.assertIn(PLACEHOLDERS, normalized(read_text(COMMANDS_MD)))
        self.assertIn(SETUP_RESTATED, normalized(read_text(SETUP_MD)))
        self.assertIn(README_RESTATED, normalized(read_text(README_MD)))

    def test_agents_records_the_port_and_the_kept_version(self) -> None:
        agents = normalized(read_text(AGENTS_MD))
        # The version that dated record kept then; it never follows a later bump.
        version = "0.1.2"
        self.assertIn(
            "2026-10-16: the owner had the hardening of the Runway, Hostinger Email, QuickBooks"
            f" and Superhuman Mail reviews ported here, in R&D, keeping the version at {version}"
            " although the runtime artifacts changed (see Versioning)",
            agents,
        )
        self.assertIn("The Earlier turns sentences are worded the same in every gog skill.", agents)

# Core's approval dialog and earlier turns as they are today. Since Core commit 73677b440
# (2026-11-25) the dialog also offers "Allow for this request", which lets the identical
# command run again without asking until the prompt finishes. Since Core commit 305c0dd10
# (2026-10-25) Core keeps no fixed window of earlier turns: it replaces them with a summary
# when a conversation outgrows the model's context budget.
_CORE_PLUGIN = Path(__file__).resolve().parents[1]
_CORE_DOCUMENTS = sorted(
    path
    for path in _CORE_PLUGIN.rglob("*.md")
    if "tests" not in path.relative_to(_CORE_PLUGIN).parts
)
# Statements about Core that were true before those commits and are not any more.
_CORE_STALE = (
    "each approval applies to that one command only",
    "10 earlier turns",
    "within 12,000 characters",
    "next turn fails",
    "next turn does not start",
    "refuses to start a turn",
    "newest turns",
    "no longer passed on",
)
# This skill's commands change something or cost credits, so the user is asked to
# choose "Approve once" for them.
# The disclosures, in any letter case: the dialog's three choices, what "Allow for this request"
# repeats, and the request to choose "Approve once" for every command that changes something.
_CORE_CHOICES = ('"approve once"', '"allow for this request"', '"deny"')
_CORE_REPEAT = (
    "identical command", "run again without asking", "until the current prompt finishes",
)
_CORE_CHOOSE = ('choose "approve once" for every', "a second time")
_CORE_ASK = (
    'choose "approve once" in the approval dialog for every', 'never "allow for this request"',
)


def _core_normalized(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _core_lacks(path: Path, fragments: tuple[str, ...]) -> list[str]:
    """Return the fragments a document lacks, ignoring letter case and line breaks."""
    text = _core_normalized(path).lower()
    return [fragment for fragment in fragments if fragment.lower() not in text]


# AGENTS.md keeps its dated record of the old window as history, and a dated correction right
# after that record gives today's reason. The old window may appear nowhere else.
_CORE_AGENTS = _CORE_PLUGIN / "AGENTS.md"
_CORE_WINDOW = ("10 earlier turns", "within 12,000 characters")
_CORE_FIX = "\n- 2026-12-04 correction to the record above: "


def _core_window_records(text: str) -> list[str]:
    """Return each dated record that names the old window and that the correction follows."""
    return [
        record
        for record in re.findall(r"^- \d{4}-\d{2}-\d{2}.*(?:\n  .+)*", text, re.MULTILINE)
        if any(phrase in " ".join(record.split()) for phrase in _CORE_WINDOW)
        and text.split(record, 1)[1].startswith(_CORE_FIX)
    ]


class CoreApprovalChoiceTests(unittest.TestCase):
    def test_readme_names_both_choices(self) -> None:
        readme = _CORE_PLUGIN / "README.md"
        self.assertEqual(_core_lacks(readme, _CORE_CHOICES + _CORE_REPEAT), [])

    def test_writes_ask_for_approve_once(self) -> None:
        skill_md = next((_CORE_PLUGIN / "skills").glob("*/SKILL.md"))
        self.assertEqual(_core_lacks(_CORE_PLUGIN / "README.md", _CORE_CHOOSE), [])
        self.assertEqual(_core_lacks(skill_md, _CORE_ASK), [])

    def test_fragments_ignore_case_and_line_breaks(self) -> None:
        self.assertTrue(_core_lacks(_CORE_PLUGIN / "README.md", ("not in any readme 7f3a",)))
        self.assertFalse(
            _core_lacks(_CORE_PLUGIN / "README.md", tuple(f.upper() for f in _CORE_CHOICES))
        )


class CoreEarlierTurnsTests(unittest.TestCase):
    def test_no_document_keeps_a_removed_core_rule(self) -> None:
        for path in _CORE_DOCUMENTS:
            text = path.read_text(encoding="utf-8")
            if path == _CORE_AGENTS:
                for record in _core_window_records(text):
                    text = text.replace(record, "")
            text = " ".join(text.split())
            for phrase in _CORE_STALE:
                with self.subTest(document=path.name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_agents_md_corrects_its_record_of_the_old_window(self) -> None:
        text = _CORE_AGENTS.read_text(encoding="utf-8")
        records = _core_window_records(text)
        self.assertEqual(len(records), 1, records)
        self.assertTrue(records[0].startswith("- 2026-10-16: "), records[0])
        fix = re.match(r"\n(- .*(?:\n  .+)*)", text.split(records[0], 1)[1])
        fix_text = " ".join(fix[1].split())
        for fact in ("305c0dd10", "2026-10-25", "compaction", "summary", "rules are kept"):
            self.assertIn(fact, fix_text)


if __name__ == "__main__":
    unittest.main()
