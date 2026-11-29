"""Facts that later turns need survive Branespace's summaries of earlier turns: the Agent
restates CURL, READ_CONFIG and ZONE, keeps each reply small, and the documents tell the user so.

Core removed the window of 10 earlier turns within 12,000 characters on 2026-10-25 (commit
305c0dd10) and now summarizes earlier turns to fit the model's context budget.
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

# What this skill lists; the rest is worded as in the templates.
LISTED = "calendars or events"
HISTORY = (
    "Branespace summarizes earlier turns when they no longer fit the model's context budget, and"
    " a summary need not keep paths, IDs or times character for character. So keep each reply"
    f" under about 6,000 characters, show at most 25 {LISTED} in one reply and offer the rest,"
    " and restate in each reply the facts that a later turn will need."
)
RESTATE = (
    "These include CURL, READ_CONFIG and ZONE: restate them verbatim, in one short line, in every"
    " reply that shows a review or reports a command's result, so that later turns still have"
    " them when the setup message is no longer passed on word for word."
)
ASK_AGAIN = (
    "If neither the setup message nor such a line of yours is visible, ask the user to send the"
    " setup message again and run nothing until they do."
)
REUSE = (
    "all character for character as in the user's setup message in this conversation, in the"
    " format of setup step 8 ([setup.md](setup.md)), or as an earlier message of yours restated"
    " them (item 4)."
)
PLACEHOLDERS = (
    "Placeholders: CURL is curl's absolute path, READ_CONFIG the user's read file and ZONE the"
    " user's time zone, all from the user's setup message or as an earlier message of yours"
    " restated them (SKILL.md, Before the first command, item 4)"
)
SETUP_RESTATED = (
    "The message holds no token, only the paths and the zone. The Agent restates them in its"
    " replies, so that later turns of a long conversation still have them, and asks for this"
    " message again when it no longer sees them."
)
README_RESTATED = (
    "The message holds no token. The Agent restates these values in its replies, so that later"
    " turns of a long conversation still have them, and asks you for the message again when it"
    " no longer sees them."
)


def earlier_turns_item() -> str:
    """Return SKILL.md's Earlier turns item, up to the next item."""
    text = read_text(SKILL_MD)
    start = text.index("4. **Earlier turns.**")
    return normalized(text[start : text.index("\n5. ", start)])


class EarlierTurnsTests(unittest.TestCase):
    def test_earlier_turns_item_keeps_the_history_window_rules(self) -> None:
        item = earlier_turns_item()
        skill = normalized(read_text(SKILL_MD))
        for sentence in (HISTORY, RESTATE, ASK_AGAIN):
            self.assertIn(sentence, item)
            self.assertEqual(skill.count(sentence), 1, sentence)

    def test_setup_values_may_come_from_a_restated_line(self) -> None:
        self.assertIn(REUSE, normalized(read_text(SKILL_MD)))

    def test_placeholders_and_setup_say_the_agent_restates_them(self) -> None:
        self.assertIn(PLACEHOLDERS, normalized(read_text(COMMANDS_MD)))
        self.assertIn(SETUP_RESTATED, normalized(read_text(SETUP_MD)))
        self.assertIn(README_RESTATED, normalized(read_text(README_MD)))

    def test_no_document_states_the_removed_history_window(self) -> None:
        stale = (
            "10 earlier turns", "12,000", "newest turn alone", "keeps only the newest turns",
            "passes on only the newest turns", "keeps no reply",
        )
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, CATALOG_JSON):
            text = normalized(read_text(path))
            for phrase in stale:
                self.assertNotIn(phrase, text, f"{path.name}: {phrase}")
        # AGENTS.md names the old window only as the templates' reason that Core removed.
        agents = normalized(read_text(AGENTS_MD))
        self.assertEqual(agents.count("12,000"), 1)
        self.assertIn(
            "The templates gave Branespace's window of at most 10 earlier turns within 12,000"
            " characters as the reason. Core removed that window on 2026-10-25 (commit 305c0dd10)"
            " and now summarizes earlier turns to fit the model's context budget",
            agents,
        )

    def test_agents_records_the_ported_hardening(self) -> None:
        agents = normalized(read_text(AGENTS_MD))
        self.assertIn(
            "From both templates (2026-10-16): the hardening of the Runway, Hostinger Email,"
            " QuickBooks and Superhuman Mail reviews",
            agents,
        )
        self.assertIn(
            "the values the user gave, here CURL, READ_CONFIG and ZONE, are restated in one short"
            " line in every reply that reviews or runs commands",
            agents,
        )


if __name__ == "__main__":
    unittest.main()
