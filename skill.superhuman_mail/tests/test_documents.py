"""The limits every document states, the figures and wording that must stay out, and the points
that every document marks as not verified."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    MAX_BODY,
    MAX_CURSOR,
    MAX_DURATION,
    MAX_ID,
    MAX_LIMIT,
    MAX_PARTICIPANTS,
    MAX_QUESTION,
    MAX_RECIPIENTS,
    MAX_SUBJECT,
    MAX_WINDOW_DAYS,
    MIN_DURATION,
    README_MD,
    REDIRECT_PORT,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    normalized,
    read_text,
)

# Figures from other skills, the research's first proposals or older mcporter releases, and the
# body's cap of 4,000 characters, lowered to 3,000 on 2026-10-16 so that a review fits in one
# reply and raised to 5,000 on 2026-12-05.
_WRONG_FIGURES = (
    "limit 50", '"limit":50', "1 to 50", "1 to 25", "10,000 characters", "2,000 characters",
    "4,000 characters", "port 41733", "brane-canva", "mcporter 0.14.1", "--timeout 110000",
    "110000", "often 64", "1 to 30 days", "at most 31 days", "5 minutes.",
)
# The body's cap of 3,000 characters before 2026-12-05, which only AGENTS.md's records may name.
_RAISED_FIGURES = ("3,000 characters", "1 to 3,000")
# Claims that the research found wrong or that the skill must never make. Built partly from
# fragments where the repository's own scans would otherwise match this file.
_RETIRED = (
    "Authorization successful", "Authorization complete", "adds `offline_access` automatically",
    "adds offline_access", "a read-only scope for", "the skill is read-only", "read-only token",
    "stored in the keychain", "revokes the sign-in", "revokes the token", "never expire",
    "tokens last for", "tokens last one", "personal API token from Superhuman", "API key",
    "use the `instructions` parameter", "instructions-based", "AI-written draft",
    "reply-all draft", "sends the draft", "the skill sends", "config auth", "`--schema`",
    "list --schema", "Superhuman's REST API", "macOS" + "-only", "send_email is allowed",
    # Retired by the review of 2026-10-08.
    "it was not saved", "up to five minutes", "which those limits do not cover",
    "connects and may renew the sign-in before that", "never use the partial output as complete",
    "then read single messages", "or read single messages", "Output: the whole thread",
    "Read a whole thread", "Continue only if it lists exactly the ten tools",
    "the key that would select one is not known", "the key that selects one is not known",
    "the key that selects another account is not known",
    "refused the sign-in before running the tool (inferred)", "nothing was saved (inferred)",
    "an `auth` issue means refused", "published metadata names none",
    "published metadata does not name", "`.env.<NODE_ENV>`",
    "ran a tool other than the one in the command",
    "would end the other copy's sign-in at its next renewal",
    "from a terminal with another vault", "no-retention and no-training commitments",
    "Tell the user this the first time in a conversation", "can read (mode 0600",
    "take those only from the user", "without the user confirming it in the conversation",
    "the recipients or thread, the subject and the body are exactly",
    "a read may then run again only as a new approved command",
    "Fix the command only within the forms above", "pointing out when they differ",
    "One draft per approval: never batch drafts",
    "Wait for the user's explicit agreement to that exact account, recipients or thread",
    "an absolute path ending in", "the node path followed by mcporter's `dist/cli.js` path",
    "CURSOR is 1 to 4,096 characters", "RFC 3339 times",
    "ADDRESS is one plain ASCII e-mail address", "usually starts with `/home/`",
    # Retired by the final check of 2026-10-09.
    "put the user's question to Ask AI, or tell them", "For `list_threads`, lower `limit`",
    "which ends in `dist/cli.js`",
    # Wording that the port of the sibling reviews' hardening replaced on 2026-10-16.
    "If the outcome is unclear, it never saves the draft again by itself",
    "the exact text as plain text, points out", "pinned in `tests/test_documents.py`",
    "MCPORTER is mcporter's absolute path, CONFIG the absolute path",
)
# Platform claims that contradict "supported only on macOS today", in lower case.
_STALE_PLATFORM = re.compile(r"supported (on|under) (macos and )?linux|works on linux")


def _missing(path, phrases) -> list[str]:
    text = normalized(read_text(path))
    return [phrase for phrase in phrases if phrase not in text]


def _retired_in(text: str) -> list[str]:
    """Retired wording and stale platform claims, whatever their case."""
    lowered = normalized(text).lower()
    found = [wrong for wrong in _RETIRED if wrong.lower() in lowered]
    if _STALE_PLATFORM.search(lowered):
        found.append("a platform claim beyond macOS")
    return found


def _present(text: str, wrong: str) -> bool:
    """A wrong phrase is present unless it only appears inside a longer number."""
    return re.search(rf"(?<![0-9,]){re.escape(wrong)}(?![0-9,])", text) is not None


class DocumentTests(unittest.TestCase):
    def test_limits_agree_across_documents(self) -> None:
        # Each document states the limits in its own words; a figure changed in one alone fails.
        figures = {
            SKILL_MD: (
                "20 at a time", f"a whole number from 1 to {MAX_LIMIT}",
                f"1 to {MAX_CURSOR:,} printable ASCII characters",
                f"1 to {MAX_ID:,} printable ASCII characters", "at most 254 "
                "characters", f"1 to {MAX_PARTICIPANTS} addresses", f"at most {MAX_WINDOW_DAYS} "
                "days later", f"from {MIN_DURATION} to {MAX_DURATION}", f"one line of 1 to "
                f"{MAX_QUESTION} characters", f"SUBJECT is one line of 1 to {MAX_SUBJECT} "
                "characters", f"BODY is 1 to {MAX_BODY:,} characters", f"`to` holds 1 to "
                f"{MAX_RECIPIENTS} ADDRESS values", "at most 8,192 bytes", "(often 16)",
                "up to 10 participants", "within mcporter's 60 seconds",
                "its 60-second limit ends the call", "1 to 64 ASCII letters",
            ),
            COMMANDS_MD: (
                "at most 128 arguments and 8,192 bytes per argument", "786,432 bytes",
                "120 seconds", "after 60 seconds and on the check after 30 seconds", "(often 16)",
                "about 54 KB for 50 threads", "at most three", "mcporter 0.14.2",
            ),
            README_MD: (
                "20 at a time", "up to 10 participants", f"up to {MAX_BODY:,} characters",
                f"one line of 1 to {MAX_SUBJECT} characters", f"1 to {MAX_BODY:,} characters",
                f"1 to {MAX_RECIPIENTS} recipients", f"port {REDIRECT_PORT}",
                "after 60 seconds", "Branespace's 120 seconds", "768 KiB and 120 seconds",
                "mcporter 0.14.2", "Node.js 24 or later", "up to about five minutes",
            ),
            SETUP_MD: (f"port {REDIRECT_PORT}", "mcporter 0.14.2", "Node.js 24 or later",
                       "up to about five minutes", "up to about two days"),
            SAFETY_MD: ("after 60 seconds", "after 120"),
            AGENTS_MD: (
                f"port {REDIRECT_PORT}", f"at most {MAX_LIMIT} threads", f"at most {MAX_SUBJECT} "
                "characters", f"at most {MAX_BODY:,} characters", f"1 to {MAX_RECIPIENTS} "
                "recipients", "0.14.2 or later",
            ),
            CATALOG_JSON: ("Business plan or higher",),
        }
        for path, phrases in figures.items():
            self.assertEqual(_missing(path, phrases), [], f"{path.name} lost figures")
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            found = [wrong for wrong in _WRONG_FIGURES if _present(text, wrong)]
            if path != AGENTS_MD:
                found += [old for old in _RAISED_FIGURES if _present(text, old)]
            self.assertEqual(found, [], path.name)

    def test_wrong_figures_check_reads_whole_numbers(self) -> None:
        self.assertTrue(_present("a body of 1 to 4,000 characters", "4,000 characters"))
        self.assertTrue(_present("written against mcporter 0.14.1.", "mcporter 0.14.1"))
        self.assertFalse(_present("within 12,000 characters", "2,000 characters"))
        self.assertFalse(_present("within 14,000 characters", "4,000 characters"))
        self.assertFalse(_present("mcporter 0.14.10", "mcporter 0.14.1"))
        self.assertFalse(_present("1 to 250 characters", "1 to 25"))

    def test_retired_wording_stays_out(self) -> None:
        # Claims that the research found wrong or that the skill must never make: mcporter adds
        # offline_access only with a base scope, the sign-in ends without "Authorization
        # successful" under --no-browser, no read-only scope exists, the vault is not a keyring,
        # vault clear revokes nothing, the token lifetimes are unknown, and the skill never
        # asks Superhuman's AI to write a draft.
        for path in DOCUMENTS:
            self.assertEqual(_retired_in(read_text(path)), [], path.name)

    def test_retired_wording_check_ignores_case(self) -> None:
        for text in ("The skill is read-only.", "Read-only token.", "Sends the draft for you.",
                     "The skill is supported on macOS and Linux.", "It works on Linux too.",
                     "It was not saved.", "Wait for up to five minutes."):
            self.assertTrue(_retired_in(text), text)
        self.assertEqual(_retired_in("The skill is supported only on macOS today."), [])

    def test_unverified_points_are_marked(self) -> None:
        # The research left these open; every document that states one says it is not verified.
        points = {
            README_MD: ("Whether Superhuman issues one, how long its tokens last and whether "
                        "refresh tokens rotate are not verified.",
                        "whether Superhuman accepts `127.0.0.1` is not verified",
                        "the fallback `http://localhost/callback` is not verified either",
                        "Every argument name is unconfirmed until your first live check",
                        "Whether Superhuman keeps `body` word for word, reads it as plain text or "
                        "HTML, picks a reply's recipients and subject from the thread, and what "
                        "its reply to a saved draft looks like are not verified",
                        "under a key that is not verified",
                        "Sign-in through an address opened in Chrome with the Superhuman Mail "
                        "extension is not verified",
                        "whether Superhuman ever asks is not verified",
                        "That the released build reads these files was read from mcporter's "
                        "build script and Bun's documentation, not verified live.",
                        "acts on the default account (not verified live)",
                        "which the skill never sends (not verified)"),
            SKILL_MD: ("(not verified; see [commands.md](commands.md))",
                       "Superhuman picks its recipients and subject from the thread (not "
                       "verified)", "(the field names are not verified)",
                       "(read from its source, not verified)",
                       "acts on the default account (not verified live)",
                       "which this skill never sends (not verified)",
                       "(Superhuman chooses; not verified)"),
            COMMANDS_MD: ("(the field names are not verified)", "(from a public report; not "
                          "verified)", "(from a third-party client's test data; not verified)",
                          "whether it also appears in the Gmail or Outlook drafts folder is not "
                          "verified", "MCP not turned on for an Enterprise account (not "
                          "verified)", "Output: the labels of the default account (not "
                          "verified).", "a key this skill never sends (not verified)"),
            SAFETY_MD: ("(read from its source, not verified)", "(not verified)",
                        "(computed with the rule from mcporter's source)",
                        "is a separate grant (inferred)"),
            SETUP_MD: ("Whether Superhuman then issues a refresh token is not verified.",
                       "That Superhuman accepts this address is not verified",
                       "(not verified)", "Not verified.",
                       "is a separate grant (inferred)"),
        }
        for path, phrases in points.items():
            self.assertEqual(_missing(path, phrases), [], f"{path.name} lost unverified marks")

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
