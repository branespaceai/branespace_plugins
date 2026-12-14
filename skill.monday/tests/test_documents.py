"""The limits every document states, the figures and wording that must stay out, the points
that every document marks as not verified, the approval checklist and the forbidden forms."""

from __future__ import annotations

import re
import unittest
from collections import Counter
from pathlib import Path

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    INSTALL_LINES,
    KEY_LINES,
    PREFIX,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    TOKEN_CHECK_LINE,
    USER_TERMINAL_LINES,
    bullets,
    fence_languages,
    fence_markers,
    fenced_blocks,
    forbidden_mentions,
    normalized,
    read_text,
    section,
    sh_lines,
)
from tests.test_sentinels import (
    INCOMPLETE,
    NO_BASELINE,
    NO_OTHER_CHANGE,
    NOTHING_SENT,
    REFUSED,
    UNKNOWN_RESULTS,
)

# Figures from the kick-start, the sibling skills or older curl, and other API versions.
_WRONG_FIGURES = (
    "--max-time 60", "limit: 50", "limit: 100", "limit: 500", "2026-10\"",
    "API-Version: 2026-10", "5,000 characters of", "often 64", "at most 5 pages", "20 at a time",
    "1 to 13", "at most 2,048", "Bearer ey", "60 seconds, with exit code 28", "8,000 characters",
)
# Wording that the research found wrong or that later fixes replaced. Matched whatever its case:
# a lone match after an unclear change never proves that the item or update was created, an
# update's text is compared with its entities decoded and its spaces removed, the public file
# link's host is not stated as fact (community reports only), and a new item is looked for in
# every group, since an automation may have moved it.
_RETIRED = (
    "the item or update was created", "line breaks and spaces joined", "or, for reads only,",
    "link on another host", "shared with every integration",
    "the items in the reviewed group whose name",
    # Wording that the port of the sibling reviews' hardening replaced on 2026-10-16.
    "the values before included", "when a value before leaves too little room",
    "each with its value before, the user's", "with each value before, the user's",
    "a bare `curl`", "is not on the sealed `PATH`", 'write `"` as `\\"`',
    "The absolute path of the user's file, ending in", "the user's file ending in",
    "usually starts with `/home/`", "for one long text with many quotes",
    "a long text with many quotes, backslashes or emoji",
    "If a text is over its limit or the body would exceed",
    # Wording that the fix of an update's baseline replaced on 2026-12-04: the baseline is read
    # and stated in the review, never right before the change, whose turn may leave no reply.
    "then run UPDATES page 1 and state", "the page just read counts",
    "newer than the baseline (step 6)", "baseline update of SKILL.md's Changes step 6",
    "notes the newest update right before the change",
)

# The approval checklist's "nothing else" item, stated the same way in README.md and safety.md.
_CHECKLIST_MENTIONS = Counter(
    {
        "-d": 1, "--data-binary": 1, "-F": 1, "-T": 1, "-X": 1, "-o": 1, "-O": 1, "-v": 1,
        "--trace": 1, "-D": 1, "-i": 1, "-w": 1, "-L": 1, "-k": 1, "-x": 1, "-G": 1, "--url": 1,
        "--url-query": 1, "--variable": 1, "--next": 1, "/v2/file": 1, "/v2/get_schema": 1,
        "`Idempotency-Key`": 1, "`__schema`": 1, "`public_url`": 1, "`url_thumbnail`": 1,
        "`mentions_list`": 1,
    }
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden curl
# option, path, host, scheme or GraphQL name. Each one is a prohibition, an approval check or an
# explanation of a rule. Adding a mention anywhere else, for example "add `-v` to see why",
# fails the suite.
PERMITTED_MENTIONS = {
    SKILL_MD: Counter(),
    # The TLS row: "Never add `-k`, `--insecure`, `--cacert` or a proxy."; the board list's
    # missing hierarchy filter; the update form that never sends mentions or replies.
    COMMANDS_MD: Counter({"-k": 1, "--insecure": 1, "--cacert": 1, "`hierarchy_types`": 1,
                          "`mentions_list`": 1, "`parent_id`": 1}),
    SAFETY_MD: _CHECKLIST_MENTIONS,
    SETUP_MD: Counter(),
    README_MD: _CHECKLIST_MENTIONS,
    # No credential handling: never `-v` or `--trace`.
    AGENTS_MD: Counter({"-v": 1, "--trace": 1}),
    CATALOG_JSON: Counter(),
}


def _present(text: str, wrong: str) -> bool:
    """A wrong figure is present unless it only appears inside a longer number or word."""
    return re.search(rf"(?<![0-9,.A-Za-z]){re.escape(wrong)}(?![0-9,])", text) is not None


def _retired_in(text: str) -> list[str]:
    lowered = normalized(text).lower()
    return [wrong for wrong in _RETIRED if wrong.lower() in lowered]


def _rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): line
        for line in section(read_text(COMMANDS_MD), "## Exit codes and failures").splitlines()
        if line.startswith("| ") and not line.startswith("| ---")
    }


def _row(prefix: str) -> str:
    (row,) = [line for key, line in _rows().items() if key.startswith(prefix)]
    return row


def _second_person(text: str) -> str:
    """Map the safety page's "they" and "their" to the README's "you" and "your"."""
    return re.sub(r"\btheir\b", "your", re.sub(r"\bthey\b", "you", text))


class DocumentTests(unittest.TestCase):
    def test_limits_agree_across_documents(self) -> None:
        # Each document states the limits in its own words; a figure changed in one alone fails.
        figures = {
            SKILL_MD: (
                "version 2026-07", "List the boards the user can see, 25 at a time.",
                "25 at a time, with the text of their columns", "strings of 1 to 20 digits",
                "a whole number from 1 to 1,000", "at most 4,096 printable ASCII characters",
                "1 to 128 letters, digits, `_` or `-`", "VALUES maps 1 to 12 column IDs",
                "one line of 1 to 255 characters", "one line of 1 to 1,000 characters",
                "with 1 to 2,000 characters", "a whole number from 0 to 9,999",
                "1 to 12 digits, and optionally `.` with 1 to 6 digits",
                "1 to 1,000 characters of plain text", "The whole body is at most 8,192 bytes",
                "at most 8,192 bytes, each key once", "Read at most 4 pages of one list",
                "at most 10 pages (250 items)", "4 pages (100 updates)", "Show at most 100",
                "25 per page", "larger than 700,000 bytes", "(often 16)", "60 minutes",
                "hold at most 3,000 characters together", "over 3,000 characters together",
            ),
            COMMANDS_MD: (
                "API version 2026-07", "`--max-time 90`", "stops after 90 seconds",
                "120 seconds", "786,432 bytes", "larger than 700,000 bytes",
                "at most 25 active boards", "at most 25 active items with", "at most 25 updates",
                "read at most 4 pages (100 updates)", "for 60 minutes", "at most 4 reads",
                "pages 1 to 4", "1 to 12 column IDs", "at most 1,000 characters",
                "within 8,192 bytes", "10,000 items on a board", "(often 16)",
                "curl 7.83.0 or newer", "8.4.0 or newer is recommended", "up to 5",
            ),
            README_MD: (
                "25 at a time", "up to 12 of its text", "up to 1,000 characters",
                "`--max-time 90`", "at most 4 pages of one list", "at most 250 items",
                "100 updates of one item", "at most 100 subitems", "1 to 255 characters",
                "up to 1,000 characters, long text of up to 2,000",
                "a whole number from 0 to 9,999", "12 digits and 6 decimals", "at most 12 values",
                "the kick-start allowed 5,000, which does not fit one 8,192-byte argument",
                "10,000,000 complexity points per minute (1,000,000 on trial and free accounts)",
                "1,000 to 5,000 requests per minute", "1,000 calls a day on the Free, Basic and "
                "Standard plans (10,000 on Pro, 25,000 on Enterprise)", "768 KiB and 120 seconds",
                "per account and shared with other personal tokens and apps not from the "
                "marketplace or monday.com", "reset at midnight UTC",
                "curl 7.83.0 or newer", "`API-Version: 2026-07`",
                "hold at most 3,000 characters together",
            ),
            SAFETY_MD: ("curl 7.83.0 or newer", "1 to 12 column IDs", "1 to 1,000"),
            SETUP_MD: ("curl 7.83.0 or newer", "`API-Version: 2026-07`"),
            AGENTS_MD: (
                "`API-Version: 2026-07`", "`--max-time 90`", "pages of 25 boards, items and "
                "updates", "at most 4 pages of one list", "curl 7.83.0 or newer",
                "update texts of at most 1,000 characters (the kick-start's 5,000 does not fit "
                "one 8,192-byte argument once escaped)", "strings of 1 to 20 digits",
                "pages 1 to 1,000", "at most 8,192 bytes",
                "hold at most 3,000 characters together",
            ),
            CATALOG_JSON: ("version 2026-07", "lists items 25 at a time"),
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
        self.assertTrue(_present("at most 8,000 characters", "8,000 characters"))
        self.assertFalse(_present("within 18,000 characters", "8,000 characters"))
        self.assertFalse(_present("pages 1 to 130", "1 to 13"))
        self.assertTrue(_present("`limit: 50`", "limit: 50"))
        self.assertFalse(_present("`limit: 500`", "limit: 50"))

    def test_retired_wording_stays_out(self) -> None:
        for path in DOCUMENTS:
            self.assertEqual(_retired_in(read_text(path)), [], path.name)

    def test_retired_wording_check_ignores_case(self) -> None:
        for text in ("The Item Or Update Was Created.", "LINK ON ANOTHER HOST",
                     "A Bare `CURL` is fine.", "Usually Starts With `/HOME/`."):
            self.assertTrue(_retired_in(text), text)
        self.assertEqual(_retired_in("A curl outside the sealed `PATH`, such as Homebrew's, is "
                                     "not found by name."), [])

    def test_unverified_points_are_marked(self) -> None:
        # The research left these open; every document that states one says it is not verified.
        points = {
            README_MD: ("but no document has been sent to monday.com (not verified)",
                        "Whether the list then includes multi-level boards is not verified",
                        "that label IDs stay below that is not verified",
                        "how `text_body` returns entities and line breaks are not verified",
                        "whether monday.com accepts empty column values is not verified",
                        "confirms with a read (not verified)",
                        "Whether monday.com can apply part of a change with several values before "
                        "an error is not verified.",
                        "is an estimate (not verified)",
                        "(that every monday.com token passes this check is not verified)",
                        "Where exactly the regenerate button is shown is not verified."),
            COMMANDS_MD: ("(most likely with exit code 6, 7 or 28; not verified)",
                          "state their size in advance is not verified",
                          "what monday.com does with two version headers is not verified",
                          "(an estimate, not verified)", "is an estimate, not verified",
                          "How `text_body` returns entities and line breaks is not verified.",
                          "whether monday.com shows it as a mention is not verified",
                          "`DAILY_LIMIT_EXCEEDED` (its HTTP status is not verified)"),
            SKILL_MD: ("Whether monday.com can apply part of a CHANGE with several values before "
                       "an error is not verified",
                       "whether monday.com keeps them is not verified"),
            SAFETY_MD: ("(not verified)",),
            SETUP_MD: ("(from monday.com's support pages; not verified)",
                       "(that every monday.com token passes this check is not verified)",
                       "Where exactly the regenerate button is shown is not verified."),
        }
        for path, phrases in points.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, f"{path.name} lost: {phrase}")

    def test_setup_says_to_press_return_and_to_paste_the_token_only_when_asked(self) -> None:
        # Pasting the token at the shell's prompt, before the block asks for it, would show it
        # and keep it in the history; so both pages say to press Return after the block and to
        # wait.
        for path in (SETUP_MD, README_MD):
            text = read_text(path)
            start = text.index(TOKEN_CHECK_LINE)
            after = normalized(text[start:text.index("\n\n", text.index("```", start) + 4)])
            self.assertRegex(after, r"[Pp]astes? the whole block and press(es)? Return\.",
                             path.name)
            self.assertIn("When it asks for the token", after, path.name)
            self.assertRegex(after, r"[Nn]ever pastes? the token before the block asks for it",
                             path.name)

    def test_the_pasted_block_stays_within_1024_bytes(self) -> None:
        # Without bracketed paste, macOS's bash 3.2 now and then garbled a pasted block longer than
        # 1,024 bytes, so the block stays within that.
        self.assertLessEqual(len(("\n".join(KEY_LINES) + "\n").encode()), 1024)


class ChecklistTests(unittest.TestCase):
    def test_readme_and_safety_state_the_same_approval_checks(self) -> None:
        readme = bullets(section(read_text(README_MD), "## Approving each command"))
        safety = bullets(section(read_text(SAFETY_MD), "## What the user checks before approving"))
        self.assertEqual(readme, [_second_person(item) for item in safety])
        self.assertEqual(len(readme), 8)
        joined = " ".join(readme)
        for argument in (*PREFIX[1:15], *PREFIX[16:]):
            self.assertIn(f"`{argument}`", joined)
        for phrase in (
            "with `-q` first",
            "each once",
            "exactly three arguments follow: `--json`, one body, and `https://api.monday.com/v2`, "
            "which is the last argument and the whole URL, with nothing after `/v2`",
            "the body starts with `{\"query\":\"`, has no spaces outside strings",
            "exactly the keys `query` and `variables`, in that order",
            "the `query` text is one of the thirteen in SKILL.md's Allowed documents, character "
            "for character",
            "`variables` has exactly the keys shown there for it, in the same order",
            "every ID is digits in quotes, never a bare number",
            "in a read it stands alone in square brackets",
            "`page` is a number from 1 to 1,000",
            "are exactly the ones you agreed to in the conversation",
            "`values` holds 1 to 12 column IDs",
            "a status as `{\"index\":` with the label's `id`, never `\"label\"`",
            "a checkbox as `{\"checked\":\"true\"}` or `null`",
            "a cleared value as `null`, never `\"\"`",
            "an update's text sits between `<p>` and `</p>`",
            "no second `-K`",
            "no other `-H` (such as `Idempotency-Key` or a second `API-Version`)",
            "no `@` before a file name",
            "no `NAME=value` before the curl path",
            "no host but `api.monday.com`",
        ):
            self.assertIn(phrase, joined)

    def test_exit_code_rows_keep_their_guidance(self) -> None:
        rows = _rows()
        self.assertIn("Look for `errors` first", rows["0"])
        self.assertIn("for a change, check the outcome", rows["0"])
        with_errors = rows["0, with `errors`"]
        for phrase in ("with HTTP 200", "`ColumnValueException`", "`missingRequiredPermissions`",
                       "with `data` also present the reply is partial", "closing paragraph"):
            self.assertIn(phrase, with_errors)
        self.assertIn("so nothing changed (inferred)", _row("22, HTTP 400"))
        unauthorized = _row("22, HTTP 401")
        for phrase in ("own terminal", "Never ask for the token", "run CHECK again",
                       "`Your ip is restricted`"):
            self.assertIn(phrase, unauthorized)
        self.assertIn("Never suggest widening permissions", _row("22, HTTP 403"))
        self.assertIn("not proof of deletion", _row("22, HTTP 404"))
        self.assertIn("closing paragraph", _row("22, HTTP 409, 422 or 423"))
        rate_limited = _row("22, HTTP 429")
        for phrase in ("Never retry by yourself", "`retry_in_seconds`", "wait at least that long",
                       "`COMPLEXITY_BUDGET_EXHAUSTED`", "closing paragraph"):
            self.assertIn(phrase, rate_limited)
        server = _row("22, HTTP 500")
        for phrase in ("Never retry by yourself", "closing paragraph"):
            self.assertIn(phrase, server)
        self.assertIn("closing paragraph", _row("22, any other status"))
        self.assertIn("Nothing was sent", rows["2"])
        self.assertIn("7.82.0", rows["2"])
        self.assertIn("Nothing was sent (inferred)", rows["6 or 7"])
        self.assertIn("Never look for it yourself", rows["26"])
        self.assertIn("in these forms that is CONFIG (missing, not readable, or a broken path)",
                      rows["26"])
        self.assertIn("Act on the exit code, not on stderr text", rows["26"])
        self.assertIn("closing paragraph", rows["28"])
        self.assertIn("90 seconds", rows["28"])
        self.assertIn("Never add `-k`", _row("35 or 60"))
        self.assertIn("closing paragraph", _row("18, 52, 55, 56 or 92"))
        oversized = _row("63")
        for phrase in ("there is no smaller form", "closing paragraph",
                       "stdout may hold the first part of the reply, cut off",
                       "Never use, quote or summarize that output, or treat it as complete."):
            self.assertIn(phrase, oversized.replace("There is", "there is"))
        for code in ("127", "126"):
            self.assertIn("`command -v curl`", _row(code))
            self.assertIn("env: CURL:", _row(code))
        self.assertIn("do not retry", _row("launch failed"))
        self.assertIn("nothing was sent", _row("launch failed"))
        self.assertIn("closing paragraph", _row("deadline exceeded"))
        self.assertIn("partial output", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        self.assertIn("For a change: " + NOTHING_SENT, closing)
        refused, unknown = closing.split("is an unknown outcome", 1)
        self.assertIn(REFUSED + " means that monday.com refused it before any change "
                      "(inferred); after a refused CHANGE, read the item once", refused)
        self.assertIn("including `errors` together with an `id` for the mutation in `data`, "
                      + UNKNOWN_RESULTS, unknown)
        self.assertNotIn("launch failed", unknown)
        self.assertNotIn("HTTP 400", unknown)
        for phrase in (NO_OTHER_CHANGE + " in this Run", "Check it by reading only (section 14)"):
            self.assertIn(phrase, unknown)

    def test_failures_and_changes_match_the_reference(self) -> None:
        failures = normalized(section(read_text(SKILL_MD), "## When a command fails"))
        self.assertIn(NOTHING_SENT, failures)
        for phrase in (
            "Exit code 0 with `errors`: monday.com refused the request or part of it.",
            "HTTP 401: the token was rejected, revoked or missing in CONFIG",
            "HTTP 404: not found or not visible, not proof of deletion.",
            "HTTP 429: a rate, complexity, concurrency or IP limit refused the request. Never "
            "retry by yourself.",
            "`retry_in_seconds`",
            "A read may then run again only as a new approved command.",
            "After a change, see Unknown outcome in Changes.",
            "After a change it is an unknown outcome.",
            "do not retry it with options added, removed or changed",
            "never use, quote or summarize it, and never treat it as complete",
        ):
            self.assertIn(phrase, failures)
        changes = normalized(section(read_text(SKILL_MD), "## Changes"))
        self.assertIn(NOTHING_SENT, changes)
        self.assertIn(REFUSED + " means that monday.com refused the change before any change "
                      "(inferred)", changes)
        self.assertIn(UNKNOWN_RESULTS, changes)
        # 429 is an unknown outcome after a change, as the reference says.
        self.assertNotIn("429", changes.split("**Refused.**")[1].split("**Unknown outcome.**")[0])
        self.assertEqual(changes.count(INCOMPLETE), 1)
        commands = normalized(read_text(COMMANDS_MD))
        self.assertEqual(commands.count(INCOMPLETE), 1)
        self.assertIn("whose `creator.id` is the user's ID from CHECK", commands)
        # An update whose baseline no message states is never checked from a new one, in the
        # Unknown outcome step and in the reference's check, in the same words.
        unclear = normalized(section(read_text(COMMANDS_MD), "## 14. Check an unclear change"))
        self.assertEqual(changes.split("**Unknown outcome.**")[1].count(NO_BASELINE), 1)
        self.assertEqual(unclear.count(NO_BASELINE), 1)


class MentionTests(unittest.TestCase):
    def test_forbidden_forms_are_named_only_where_they_are_forbidden(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            if path == SKILL_MD:
                text = text.replace(section(text, "## Forbidden"), "")
            self.assertEqual(forbidden_mentions(text), PERMITTED_MENTIONS[path], path.name)

    def test_fenced_blocks_use_only_the_languages_each_document_needs(self) -> None:
        # forbidden_mentions() skips fence bodies, so every fence must be one the tests pin.
        languages = {
            SKILL_MD: {"json"},
            COMMANDS_MD: {"json"},
            SAFETY_MD: set(),
            SETUP_MD: {"sh", "text"},
            README_MD: {"sh", "text"},
            AGENTS_MD: {"sh"},
        }
        for path, allowed in languages.items():
            text = read_text(path)
            found = fence_languages(text)
            self.assertEqual(fence_markers(text), 2 * len(found), path.name)
            self.assertLessEqual(set(found), allowed, path.name)
            self.assertNotIn("", found, path.name)
        readme = fenced_blocks(read_text(README_MD), "text")
        setup = fenced_blocks(read_text(SETUP_MD), "text")
        self.assertEqual(len(readme), 2)
        self.assertEqual(len(setup), 1)
        example, message = readme
        self.assertTrue(example.startswith("/usr/bin/env ") and example.count("\n") == 1, example)
        self.assertEqual(message, setup[0])
        self.assertTrue(message.startswith("monday.com setup\n"))

    def test_fence_checks_catch_unpinned_blocks(self) -> None:
        # Fences the parser cannot read, or that are never closed, leave markers unpaired.
        for text in ("```Sh\ncurl -v x\n```\n", "```sh title\ncurl -v x\n```\n",
                     "```sh\ncurl -v x\n"):
            self.assertNotEqual(fence_markers(text), 2 * len(fence_languages(text)), text)
        # Fences it reads carry a language that the per-document allowlist then checks.
        self.assertEqual(fence_languages("```bash\ncurl -v x\n```\n"), ["bash"])
        self.assertEqual(fence_languages("```\ncurl -v x\n```\n"), [""])

    def test_mention_inventory_is_an_allowlist(self) -> None:
        flagged = (
            "`rm -fr`", "run `subcommand -v` first",
            "add `-v` to see the headers", "then run curl -o out.txt", "`--trace-ascii`",
            "use `-G` to move the body", "use `-X POST` explicitly", "set `--url-query` too",
            "upload it to `/v2/file`", "fetch the schema from /v2/get_schema", "the old /v1 API",
            "exchange the code at auth.monday.com", "use mcp.monday.com instead",
            "download from files-monday-com", "open file:///etc/passwd",
            "send it to http://api.monday.com/v2", "`--json @body.json`", "`-H @headers.txt`",
            "`-K @other.curl`", "ask for the `public_url`", "add `mentions_list` to notify",
            "reply with `parent_id`", "send an `Idempotency-Key`", "query `__schema` first",
            "use `change_simple_column_value`", "then `delete_item`", "`archive_item` the old one",
            "pass `hierarchy_types`", "set `operationName`", "`--location-trusted`", "`--retry 3`",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`-q` `--proto` `=https` `--proto-redir` `--max-redirs` `-sS` `--fail-with-body`",
            "`--max-time` `--max-filesize` `-K` `-H` `--json`",
            "run `command -v curl` and `curl --version`, then `read -rs MD_TOKEN`",
            "the folder shows `drwx------` and the file `-rw-------`",
            "`https://api.monday.com/v2` and `API-Version: 2026-07`",
            "`change_multiple_column_values`, `create_item`, `create_update`, `text_body`",
            "`create_labels_if_missing: false`, `exclude_nonactive`, `items_page`",
            "a 2026-07 version, read-only, non-ASCII, `next_items_page`, monday.com",
            "```sh\ncurl -v -H x https://api.monday.com/v2/file\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)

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

    def test_user_lines_are_the_documented_setup_only(self) -> None:
        self.assertEqual(set(sh_lines(SETUP_MD)), set(USER_TERMINAL_LINES))
        self.assertEqual(set(sh_lines(README_MD)), USER_TERMINAL_LINES | INSTALL_LINES)
        for path in DOCUMENTS:
            if path not in (SETUP_MD, README_MD):
                self.assertFalse(
                    set(sh_lines(path)) & USER_TERMINAL_LINES, f"{path.name} repeats setup lines"
                )
        for path in (SETUP_MD, README_MD):
            for line in sh_lines(path):
                self.assertNotRegex(
                    line.replace("command -v", "command").replace("read -rs", "read"),
                    r"(^| )-[kvoLdFGX]( |$)|--insecure|--trace|--data|MONDAY_API_TOKEN|MONDAY_TOKEN"
                    r"|\becho\b|\bexport MD|\bsudo\b|\bcat\b|history|Idempotency-Key|Bearer"
                    r"|\bey[J]",
                    (path.name, line),
                )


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
