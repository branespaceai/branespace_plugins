"""The limits every document states, the figures and wording that must stay out, and the points
that every document marks as not verified."""

from __future__ import annotations

import re
import unittest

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
# reply.
_WRONG_FIGURES = (
    "limit 50", '"limit":50', "1 to 50", "1 to 25", "10,000 characters", "2,000 characters",
    "4,000 characters", "port 41733", "brane-canva", "mcporter 0.14.1", "--timeout 110000",
    "110000", "often 64", "1 to 30 days", "at most 31 days", "5 minutes.",
)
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


if __name__ == "__main__":
    unittest.main()
