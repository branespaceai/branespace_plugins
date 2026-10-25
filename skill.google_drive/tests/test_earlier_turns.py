"""Facts that later turns need stay within Branespace's history window: the Agent restates GOG
and ACCOUNT, keeps each reply small, and the documents tell the user so."""

from __future__ import annotations

import unittest

from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    README_MD,
    SETUP_MD,
    SKILL_MD,
    load_manifest,
    normalized,
    read_text,
)

# What this skill lists; everything else here is worded the same in every gog skill (Gmail,
# Google Contacts, Google Calendar and Google Drive).
LISTED = "files or shared drives"
HISTORY = (
    "Branespace passes on at most 10 earlier turns within 12,000 characters, newest first, and"
    " the next turn fails when the newest turn alone is longer: keep each reply under about"
    f" 6,000 characters, show at most 25 {LISTED} in one reply and offer the rest, and restate"
    " in each reply the facts that a later turn will need."
)
RESTATE = (
    "These include GOG and ACCOUNT: restate both verbatim, in one short line, in every reply"
    " that shows a review or reports a command's result, so that later turns still have them"
    " when the user's messages that gave them are no longer passed on."
)
ASK_AGAIN = (
    "If neither those messages nor such a line of yours is visible, ask the user for both again"
    " and run nothing until they give them."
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

    def test_an_answer_about_file_content_keeps_the_same_limit(self) -> None:
        # Reading file content once allowed about 8,000 characters; one limit now covers every
        # reply, so that earlier turns keep room in the history window.
        self.assertIn(
            "keep the whole answer under about 6,000 characters, because a longer answer can make"
            " the next turn in the conversation fail (Before the first command, item 5).",
            normalized(read_text(SKILL_MD)),
        )

    def test_agents_records_the_port_and_the_kept_version(self) -> None:
        agents = normalized(read_text(AGENTS_MD))
        version = load_manifest()["version"]
        self.assertIn(
            "2026-10-16: the owner had the hardening of the Runway, Hostinger Email, QuickBooks"
            f" and Superhuman Mail reviews ported here, in R&D, keeping the version at {version}"
            " although the runtime artifacts changed (see Versioning)",
            agents,
        )
        self.assertIn("The Earlier turns sentences are worded the same in every gog skill.", agents)


if __name__ == "__main__":
    unittest.main()
