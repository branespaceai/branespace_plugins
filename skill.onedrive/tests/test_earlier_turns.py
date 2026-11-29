"""Facts that later turns need survive Branespace's compaction of earlier turns: the Agent
restates CURL and the token files, keeps each reply small, takes no path or ID from a summary,
and the documents tell the user so."""

from __future__ import annotations

import unittest

from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    README_MD,
    SETUP_MD,
    SKILL_MD,
    normalized,
    read_text,
)

HISTORY = (
    "When a conversation no longer fits the model's budget, Branespace replaces older turns with"
    " a summary, which need not keep a path or an ID exactly, and a long reply makes that happen"
    " sooner: keep each reply under about 6,000 characters, show at most 25 files, folders, sites"
    " or libraries in one reply, and restate in each reply the facts that a later turn will need."
)
SUMMARY = "A summary of earlier turns is not an earlier message: take no path or ID from it."
RESTATE = (
    "These include CURL and READ_CONFIG and, once the user has given it, UPLOAD_CONFIG: restate"
    " them verbatim, in one short line, in every reply that shows a review or reports a"
    " command's result, so that later turns still have them when the setup message is no longer"
    " passed on word for word."
)
ASK_AGAIN = (
    "If neither the setup message nor such a line of yours is visible, ask the user to send the"
    " setup message again and run nothing until they do."
)
IDS = (
    "Reuse a DRIVE_ID, ITEM_ID, FOLDER_ID or SITE_ID from an earlier turn only if it appears"
    " verbatim in an earlier message; otherwise list or search again, which costs another"
    " approval. So state in your reply every ID that you may need again, with its item's name."
)
PLACEHOLDERS = (
    "Placeholders: CURL is curl's absolute path, READ_CONFIG the user's read token file and"
    " UPLOAD_CONFIG their upload token file, all from the user's setup message or as an earlier"
    " message of yours restated them (SKILL.md, Before the first command, item 4)"
)
RESTATED = {
    SETUP_MD: (
        "The message holds no token, only the paths. The Agent restates them in its replies, so"
        " that later turns of a long conversation still have them, and asks for them again when"
        " it no longer sees them."
    ),
    README_MD: (
        "The message holds no token, only the paths. The Agent restates them in its replies, so"
        " that later turns of a long conversation still have them, and asks you for them again"
        " when it no longer sees them."
    ),
}


def earlier_turns_item() -> str:
    """Return SKILL.md's Earlier turns item, up to the next item or heading."""
    text = read_text(SKILL_MD)
    start = text.index("4. **Earlier turns.**")
    ends = [end for end in (text.find("\n5. ", start), text.find("\n## ", start)) if end >= 0]
    return normalized(text[start : min(ends)])


class EarlierTurnsTests(unittest.TestCase):
    def test_earlier_turns_item_keeps_the_history_window_rules(self) -> None:
        item = earlier_turns_item()
        skill = normalized(read_text(SKILL_MD))
        for sentence in (HISTORY, RESTATE, SUMMARY, ASK_AGAIN, IDS):
            self.assertIn(sentence, item)
            self.assertEqual(skill.count(sentence), 1, sentence)

    def test_placeholders_and_setup_say_the_agent_restates_them(self) -> None:
        self.assertIn(PLACEHOLDERS, normalized(read_text(COMMANDS_MD)))
        for path, sentence in RESTATED.items():
            self.assertIn(sentence, normalized(read_text(path)), path.name)

    def test_answers_and_saved_texts_keep_the_window(self) -> None:
        skill = normalized(read_text(SKILL_MD))
        self.assertIn(
            "keep the whole answer under about 6,000 characters, because a longer answer makes"
            " Branespace summarize earlier turns sooner (Before the first command, item 4).",
            skill,
        )
        self.assertIn(
            "1 to 4,000 bytes, with line breaks written as real newlines (`\\n` inside the JSON"
            " string), because the review repeats it and each reply stays under about 6,000"
            " characters.",
            skill,
        )
        for path in (SKILL_MD, COMMANDS_MD, README_MD, AGENTS_MD):
            self.assertIn("4,000 bytes", normalized(read_text(path)), path.name)

    def test_agents_records_the_port(self) -> None:
        self.assertIn(
            "2026-10-16 hardening (outlook and google_drive): CURL, READ_CONFIG and, once given,"
            " UPLOAD_CONFIG are restated in one short line in every reply that shows a review or"
            " reports a command's result",
            normalized(read_text(AGENTS_MD)),
        )
        # The limits stay, for a reason that is not the removed cap, and the change is recorded.
        self.assertIn(
            "Core commit 305c0dd10 (2026-10-25) removed the cap of 10 earlier turns within 12,000"
            " characters",
            normalized(read_text(AGENTS_MD)),
        )


if __name__ == "__main__":
    unittest.main()
