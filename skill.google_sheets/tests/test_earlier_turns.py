"""Facts that later turns need survive Branespace's summaries of earlier turns: the Agent restates
GOG and ACCOUNT, keeps each reply small, and the documents tell the user so.

Core removed its fixed window of 10 earlier turns within 12,000 characters on 2026-10-25: earlier
turns are now replaced with a summary when a conversation outgrows the model's context budget.
"""

from __future__ import annotations

import unittest

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    normalized,
    read_text,
)

# What this skill lists. The rest gives Core's current reason, which the other gog skills
# (Gmail, Google Contacts, Google Calendar and Google Drive) do not give yet.
LISTED = "spreadsheets, sheets or rows"
HISTORY = (
    "When a conversation outgrows the model's context budget, Branespace replaces earlier turns"
    " with a summary, which may not keep exact values: keep each reply under about 6,000"
    f" characters, show at most 25 {LISTED} in one reply and offer the rest, and restate in each"
    " reply the facts that a later turn will need."
)
RESTATE = (
    "These include GOG and ACCOUNT: restate both verbatim, in one short line, in every reply"
    " that shows a review or reports a command's result, so that later turns still have them"
    " when the user's messages that gave them survive only in a summary."
)
ASK_AGAIN = (
    "A summary is not such a message or line: if neither those messages nor such a line of"
    " yours is visible, ask the user for both again and run nothing until they give them."
)
# Sentences of the removed window that no document the user or the Agent reads may keep.
_REMOVED_WINDOW = (
    "12,000",
    "10 earlier turns",
    "newest turns",
    "passes on at most",
    "no longer passed on",
    "the next turn fails",
    "make the next turn",
    "makes the next turn fail",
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
# An agreed write whose result no reply reports is checked before any repeat, and restated.
UNREPORTED_WRITE = (
    "So is an agreed write whose result no later reply of yours reports, for example after a"
    " turn that was interrupted or failed or an approval that was never answered: Branespace"
    " keeps no reply of such a turn."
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

    def test_an_answer_about_values_keeps_the_same_limit(self) -> None:
        self.assertIn(
            "keep the whole answer under about 6,000 characters, because a longer answer makes"
            " Branespace summarize earlier turns sooner (Before the first command, item 5).",
            normalized(read_text(SKILL_MD)),
        )

    def test_no_document_keeps_the_removed_history_window(self) -> None:
        # AGENTS.md records the former reason; every other document gives the current one.
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            for phrase in _REMOVED_WINDOW:
                self.assertNotIn(phrase, text, (path.name, phrase))
        for path, phrase in (
            (
                COMMANDS_MD,
                "Branespace can replace earlier turns with a summary, which may not keep",
            ),
            (SAFETY_MD, "Branespace replaces earlier turns with a summary, which may not keep"),
            (SAFETY_MD, "because a summary of earlier turns may not keep its details."),
        ):
            self.assertIn(phrase, normalized(read_text(path)), path.name)

    def test_an_unreported_write_is_uncertain_and_restated(self) -> None:
        skill = normalized(read_text(SKILL_MD))
        self.assertEqual(skill.count(UNREPORTED_WRITE), 1)
        self.assertIn(
            "State in your reply at once, and again in each later reply until the check is"
            " complete, the spreadsheet's name and `id`, the TITLE, the RANGE or the word append,"
            " the number of rows and the first row.",
            skill,
        )

    def test_agents_records_the_carried_over_decisions(self) -> None:
        agents = normalized(read_text(AGENTS_MD))
        # The plugin's first version, which that record names; it never follows a later bump.
        self.assertIn(
            "The owner made these decisions on 2026-10-16 for the sibling gog skills. This plugin"
            " adopts them unchanged from its first version, 0.1.0:",
            agents,
        )
        self.assertIn(
            "Core removed that window on 2026-10-25, so this plugin gives the current reason"
            " (Scope, proposed 2026-11-28) and keeps the limits.",
            agents,
        )
        self.assertIn("The Earlier turns sentences give Core's current reason", agents)


if __name__ == "__main__":
    unittest.main()
