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
    MAX_NAME,
    MAX_PAGE,
    MAX_STATUS,
    MAX_TEXT,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    normalized,
    read_text,
)

# Figures from the kick-start, the sibling skills or older curl, and other skills' headers.
_WRONG_FIGURES = (
    "--max-time 60", "1 to 20 digits", "1 to 30 digits", "at most 5 pages", "20 at a time",
    "50 at a time", "often 64", "Bearer pk", "60 seconds, with exit code 28",
    "10,000 characters of", "2,000 characters", "API-Version", "Notion-Version", "monday.com",
    "at most 2 MiB", "page 0 to 2,", "0.65",
)
# Wording that the research found wrong or that later fixes replaced. Matched whatever its case:
# notify_all false is not silent, a refusal is not an unknown outcome, the check after an unclear
# write looks for the marker rather than a hash of the whole text, from the write's own date and
# whatever the task's name, narrows only its own span, in parts at once, stays incomplete only
# while nothing matched, never calls a miss "not saved" and has the write's date confirmed before
# that report and before any repeat, the skill never takes the kick-start's read with tasks in
# other Lists left out and only a List's windows keep include_timl=true, ClickUp's reference
# gives every member an e-mail address, curl still reads its certificates, and what a regenerated
# token does is not verified.
_RETIRED = (
    "notifies no one", "nobody is notified", "silent comment", "silent task", "SHA-256",
    "include_timl=false", "refusal is an unknown outcome", "custom task IDs are supported",
    "the skill is read-only", "a read-only token for", "the day before the current date",
    "whose `name` equals the agreed name", "more than 10 candidates",
    "confirms each candidate task with its own read", "task candidate confirmed with its own read",
    "it was not saved", "possibly the e-mail addresses", "according to third-party guides, e-mail",
    "it reads only CONFIG", "narrow the window with section 11's second form",
    "`date_created_lt`), which keep `include_timl=true`", "wrong, regenerated or revoked",
    "never expire; the token works until", "in ClickUp, until the user regenerates it",
    "read again with section 11's second form",
    "Until every part of that span has been read to its last page, the check is incomplete",
    "until every part is read, the check is incomplete",
    "ask the user to confirm the write's date before you report that the write was probably not "
    "saved",
    "on any match, and also when the check is incomplete",
    "to confirm that date before it reports the write as probably not saved.",
    # Wording that the port of the sibling reviews' hardening replaced on 2026-10-16.
    "a bare `curl`", "is not on the sealed `PATH`",
    "State the write's date (UTC), the marker and any task `id` in the write's reply in your "
    "reply at once",
    "State in your reply at once the write's date, the date (UTC) on which it was sent",
    'write `"` as `\\"`', "ClickUp's guide says to write",
    "The absolute path of the user's file, ending in", "the user's file ending in",
    "usually starts with `/home/`", "has no spaces outside strings, and has exactly the keys",
)


def _present(text: str, wrong: str) -> bool:
    """A wrong figure is present unless it only appears inside a longer number or word."""
    return re.search(rf"(?<![0-9,.A-Za-z]){re.escape(wrong)}(?![0-9,])", text) is not None


def _retired_in(text: str) -> list[str]:
    lowered = normalized(text).lower()
    return [wrong for wrong in _RETIRED if wrong.lower() in lowered]


class DocumentTests(unittest.TestCase):
    def test_limits_agree_across_documents(self) -> None:
        # Each document states the limits in its own words; a figure changed in one alone fails.
        figures = {
            SKILL_MD: (
                "100 at a time", "25 at a time", "strings of 1 to 19 digits",
                "TASK_ID is 1 to 32 lower-case letters and digits",
                f"a whole number from 0 to {MAX_PAGE}", "13 digits",
                "at most 8,192 bytes, each key once", f"one line of 1 to {MAX_NAME} characters",
                f"1 to {MAX_TEXT:,} characters of plain text",
                f"a status of 1 to {MAX_STATUS} characters", "32 new random lower-case hexadecimal",
                "Read at most 3 pages (300 tasks)", "4 pages (100 comments)",
                "never more than 4 pages of one list in one Run", "larger than 700,000 bytes",
                "(often 16)", "at most 25, newest first", "`tasks`, at most 100",
            ),
            COMMANDS_MD: (
                "| `--max-time 90` |", "stops after 90 seconds", "120 seconds", "786,432 bytes",
                "larger than 700,000 bytes", "`tasks`, at most 100", "the 25 most recent",
                "at most 4 pages in all", "at most 3 pages", "the day before the write's date",
                "(often 16)", "curl 7.83.0 or newer", "8.4.0 or newer is recommended",
                "100 requests per minute per token", "1,000 on Business Plus and 10,000 on "
                "Enterprise", "at most 8,192 bytes",
            ),
            README_MD: (
                "100 at a time", "25 at a time", f"a name of up to {MAX_NAME} characters",
                f"a plain description of up to {MAX_TEXT:,} characters",
                f"a plain comment of up to {MAX_TEXT:,}", "`--max-time 90`",
                "at most 3 pages (300 tasks)", "4 pages (100 comments)",
                "never more than 4 pages of one list in one Run",
                f"one line of 1 to {MAX_NAME} characters",
                f"1 to {MAX_TEXT:,} characters of plain text before the marker",
                "the kick-start allowed 10,000, which does not fit one 8,192-byte argument",
                "100 requests per minute", "1,000 on Business Plus and 10,000 on Enterprise",
                "768 KiB and 120 seconds", "curl 7.83.0 or newer", "1 to 19 digits",
                "1 to 32 lower-case letters and digits", f"from 0 to {MAX_PAGE}",
                "a time 13 digits",
            ),
            SAFETY_MD: (
                "curl 7.83.0 or newer", "1 to 19 digits", f"from 0 to {MAX_PAGE}",
                "a time 13 digits", "32 lower-case hexadecimal characters",
            ),
            SETUP_MD: ("curl 7.83.0 or newer", "`pk_`"),
            AGENTS_MD: (
                "`--max-time 90`", f"one line of at most {MAX_NAME} characters",
                f"at most {MAX_TEXT:,} characters before the marker (the kick-start's 10,000 does "
                "not fit one 8,192-byte argument)", "at most 3 pages of one task list or window "
                "and 4 pages of comments", "never more than 4 pages of one list in one Run",
                "curl 7.83.0 or newer", "IDs of 1 to 19 digits",
                "task IDs of 1 to 32 lower-case letters and digits", f"pages 0 to {MAX_PAGE}",
                "times of 13 digits", "at most 8,192 bytes",
            ),
            CATALOG_JSON: ("lists tasks 100 at a time", "version 2"),
        }
        for path, phrases in figures.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, f"{path.name} lost: {phrase}")
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            # The forms need 7.83.0; 7.82.0 is named only for `--json` and the exit 26 behaviour.
            self.assertNotRegex(text, r"(forms|commands) need curl 7\.8[0-2]\.", path.name)
            found = [wrong for wrong in _WRONG_FIGURES if _present(text, wrong)]
            self.assertEqual(found, [], path.name)

    def test_wrong_figures_check_reads_whole_numbers(self) -> None:
        self.assertTrue(_present("use --max-time 60 here", "--max-time 60"))
        self.assertTrue(_present("at most 2,000 characters", "2,000 characters"))
        self.assertFalse(_present("within 12,000 characters", "2,000 characters"))
        self.assertFalse(_present("version 10.65", "0.65"))

    def test_retired_wording_stays_out(self) -> None:
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            self.assertEqual(_retired_in(text), [], path.name)
            self.assertNotRegex(text, r"(?i)notify_all.{0,40}\b(nobody|no one|anyone|silent)",
                                path.name)
            self.assertNotRegex(text, r"(?i)day before (today|the check)", path.name)

    def test_retired_wording_check_ignores_case(self) -> None:
        for text in ("Nobody Is Notified.", "THE SKILL IS READ-ONLY.", "It Was Not Saved.",
                     "A Bare `CURL` is fine.", "Sha-256 of the text"):
            self.assertTrue(_retired_in(text), text)
        self.assertEqual(_retired_in("ClickUp offers no read-only or narrower token for one "
                                     "person."), [])

    def test_bearer_links_are_never_repeated_on_request(self) -> None:
        # An attachment's link opens its file without signing in, a task's `sharing.token`
        # belongs to a public share and its `url` is its link: no rule that lets the user's
        # request repeat a link may name them.
        for path in (SKILL_MD, SAFETY_MD):
            for sentence in re.split(r"(?<=[.!?])\s+", normalized(read_text(path))):
                if re.search(r"(unless|only when) the user asks", sentence):
                    self.assertNotRegex(sentence, r"(?i)attachment|sharing|task's `url`|task link",
                                        path.name)

    def test_unverified_points_are_marked(self) -> None:
        # The research left these open; every document that states one says it is not verified.
        points = {
            README_MD: ("Which direction `order_by=id` with `reverse=false` sorts in is not "
                        "documented (not verified).",
                        "That the other replies fit the cut is an estimate (not verified).",
                        "into a mention that notifies someone is not verified",
                        "the status and error code of that refusal are not verified",
                        "(community reports show 401; not verified)",
                        "and whether a read without a `Content-Type` header is ever refused are "
                        "not verified",
                        "comes from third-party guides only (not verified)",
                        "(that every ClickUp token passes this check is not verified)",
                        "which ClickUp should refuse (not verified)",
                        "(with exit code 6, 7, 28 or 60; not verified)",
                        "by reports that are not verified, regenerated or written with `Bearer`",
                        "third-party guides say that the token works until you regenerate it "
                        "(not verified)"),
            COMMANDS_MD: ("(most likely with exit code 6, 7 or 28; not verified)",
                          "state their size in advance is not verified",
                          "whether ClickUp refuses a read without it is not verified",
                          "third-party guides also show a `role` (not verified)",
                          "(an estimate, not verified)",
                          "which direction that is, is not documented (not verified)",
                          "That 100 tasks fit the 700,000-byte cut is an estimate (not verified)",
                          "that ClickUp accepts 13-digit times here is not verified",
                          "appears again is not verified",
                          "with which status and `ECODE` is not verified",
                          "in other letter case is not verified",
                          "by reports that are not verified, regenerated or written with "
                          "`Bearer`",
                          "community reports show 401 (not verified)",
                          "the body of the reply and the unit of the reset time are not verified",
                          "from community reports (not verified)",
                          "whether it shows whether the Space is archived is not verified"),
            SKILL_MD: ("is not verified, so the skill never writes one",
                       "whether ClickUp repeats that comment on the next page is not verified",
                       "with which status and `ECODE` is not verified",
                       "a hidden Folder means that the List is in no Folder, inferred: ClickUp's "
                       "reference does not describe `hidden`",
                       "the forms with `archived=false` leave out archived ones (inferred)",
                       "by reports that are not verified, one that was regenerated or written with "
                       "`Bearer`"),
            SAFETY_MD: ("(not verified)", "(from ClickUp's help center)",
                        "Third-party guides say that it works until the user regenerates it (not "
                        "verified)."),
            SETUP_MD: ("(from ClickUp's help center)",
                       "(that every ClickUp token passes this check is not verified)",
                       "which ClickUp should refuse (not verified)",
                       "every other integration that uses it (not verified)",
                       "by reports that are not verified, regenerated or written with `Bearer`",
                       "third-party guides say that the token works until the user regenerates "
                       "it (not verified)"),
        }
        for path, phrases in points.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, f"{path.name} lost: {phrase}")


if __name__ == "__main__":
    unittest.main()
