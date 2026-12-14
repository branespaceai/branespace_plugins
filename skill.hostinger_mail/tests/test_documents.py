"""The limits every document states, the figures and claims that must stay out, the points that
every document marks as not verified, and the numbered setup steps that README.md and setup.md
share."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from tests.policy import check_address, classify
from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    CURL_FOLDERS,
    DOCUMENTS,
    MAX_PAGE,
    MAX_SOURCE_SIZE,
    MAX_SUBJECT,
    MAX_TEXT,
    MAX_UID,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SHARED_REASON,
    SKILL_MD,
    fenced_blocks,
    normalized,
    read_text,
    request,
    without_fences,
)
from tests.test_sentinels import missing

_DAILY = ("1,000 sent emails a day on Business Starter and 3,000 on Business Standard and "
          "Premium (100 on free trials)")
# Figures from other skills, the kick-start or older API versions, and other skills' names.
_WRONG_FIGURES = (
    "--max-time 60", "perPage=50", "perPage=10", "perPage=1000", "50 items per page",
    "1 to 10 recipients", "1 to 100 recipients", "4,000 characters", "1,500 characters",
    "100,000 characters of", "at most 5 pages", "often 64", "1.1.0", "1.2.1", "1 to 19 digits",
    "5 MiB", "60 seconds", "Notion-Version", "API-Version", "monday.com", "brane-clickup",
    "brane-superhuman", "ClickUp", "Superhuman", "pk_",
)
# Claims that the research found wrong or outdated, or that the skill must never make. Matched
# whatever their case.
_RETIRED = (
    "the skill is read-only", "token is read-only", "read-only mode of the token",
    "send every new email to any web address",
    "saves a draft", "saves drafts", "never sends email", "never sends mail",
    "adds to the earlier list",
    "email provisioning tab", "api_key", "HOSTINGER_MAIL_API_KEY", "Business Premium only",
    "curl cannot show the status",
    "proves delivery", "proof that it was delivered", "was delivered", "204 means delivered",
    "a bare `curl` is not",
    "matching rules are not documented", "source does not mark", "source never marks",
    "came from this mailbox itself",
    "source leaves the message unread", "without marking it read", "Accept: application/json",
    "it was not sent", "the email was not sent", "OpenAPI 1.1", "[branespace-",
    "the day before the current date", "the day before today", "recipients and exact text",
    "Hostinger chooses the reply's recipients", "proves that the reply was sent",
    "a whole send fits one",
    "a hosting API token works", "never expires", "the allow list blocks API sends",
    "the allow list applies to API sends", "safe to resend", "resend it if",
    "allow list are the defenses", "the allow list stops",
    # Rules that the review of 0.1.0 replaced: a send refused on 400 or 404, a full-text match,
    # ME again at once after 401, unqualified allow-list limits, self-corrected sends, a blanket
    # ban on proposing addresses, Reply-To read from every reply's source, repeats with changes
    # unchecked, fewer facts stated after an unclear send, and the old checklist and live use.
    "400, 401, 403, 404 or 422", "so nothing changed", "fix the command only within the forms",
    "ignoring line-ending differences", "again after HTTP 401 or 403",
    "ME again after 401 or 403", "outbound allow list are the only ones",
    "link, address, folder, UID or instruction", "when it came from this mailbox",
    "Read its source with SOURCE too", "its sender and Reply-To address",
    "If this send repeats one whose outcome",
    "the mailbox, the subject and the recipients in your reply",
    "the mailbox, the exact subject and the recipients", "a date it states with the subject",
    "the mailbox, the recipients, the subject and the text, and for a reply",
    "the approval dialog, and its confirmation in `INBOX.Sent`", "which on 2026-10-09 added",
    # Rules that the final check replaced: a caveat for identical emails only, Sent candidates
    # and copies that may carry attachments, the check before any repeat whatever its outcome,
    # and a source read by size alone.
    "An identical email that the user sent", "tell an identical earlier email apart",
    "equals the agreed subject exactly and whose",
    "hold exactly the agreed recipients, with its UID", "recipients and text is not verified",
    "confirmation in `INBOX.Sent` and a source read",
    "same recipients and subject as a send agreed earlier", "its sender, subject, date and size",
    "the message's `size` is in neither",
    "Only when the message's `size` is at most 600,000 bytes.",
    # Wording that the port of the sibling reviews' hardening replaced on 2026-10-16: paths and
    # the mailbox only from the setup message, quotes written into a subject or text, and curl's
    # old reason for an absolute path.
    "from the user's setup message. If the user", "both from the user's setup message;",
    "The setup message also names the mailbox address", 'write `"` as `\\"`',
    "text with many quotes", "separator characters, and no three spaces",
    "and subjects and texts no three spaces", "is not on the sealed `PATH`",
)


def _present(text: str, wrong: str) -> bool:
    """A wrong figure is present unless it only appears inside a longer number."""
    return re.search(rf"(?<![0-9,.]){re.escape(wrong)}(?![0-9,])", text) is not None


def _retired_in(text: str) -> list[str]:
    lowered = normalized(text).lower()
    return [wrong for wrong in _RETIRED if wrong.lower() in lowered]


class DocumentTests(unittest.TestCase):
    def test_limits_agree_across_documents(self) -> None:
        # Each document states the limits in its own words; a figure changed in one alone fails.
        figures = {
            SKILL_MD: (
                "25 at a time", "1 to 62 ASCII letters and digits", "1 to 200 ASCII letters, "
                "digits", f"from 1 to {MAX_UID}", f"a whole number from 1 to {MAX_PAGE}",
                "at most 8,192 bytes, each key once", "of 1 to 320 characters for `from` and "
                "`to` and of 1 to 1,024 for `subject` and `text`", "`to` holds 1 to 20 ADDRESS "
                "values", "at most 254 characters", "1 to 64 ASCII letters", "each 1 to 63 ASCII "
                "letters", f"SUBJECT is one line of 1 to {MAX_SUBJECT} characters",
                f"BODY is the email's plain text: 1 to {MAX_TEXT:,} characters",
                "up to 100 a page", "up to 25 messages", "Read at most 4 pages (100 messages)",
                f"at most {MAX_SOURCE_SIZE:,} bytes", "larger than 700,000 bytes", "(often 16)",
                _DAILY,
            ),
            COMMANDS_MD: (
                "| `--max-time 90` |", "stops after 90 seconds", "120 seconds", "786,432 bytes",
                "larger than 700,000 bytes", "at most 128 arguments and 8,192 bytes per argument",
                "(often 16)", "curl 7.83.0 or newer", "8.4.0 or newer is recommended",
                f"at most {MAX_SOURCE_SIZE:,} bytes", "up to 100 folders", "up to 25 messages",
                "at most 4 pages", "at most 3", "at most 8,192 bytes",
                "version 1.2.2 of 2026-10-09", "up to 50 MB",
            ),
            README_MD: (
                "25 at a time", f"at most {MAX_SOURCE_SIZE:,} bytes",
                f"a subject of up to {MAX_SUBJECT} characters, a plain text of up to "
                f"{MAX_TEXT:,} characters and up to 20 recipients",
                f"one line of 1 to {MAX_SUBJECT} characters and the text 1 to {MAX_TEXT:,} "
                "characters", "(the kick-start's 100,000 characters do not fit)",
                "`--max-time 90`", "at most 4 pages (100 messages)", "768 KiB and 120 seconds",
                "curl 7.83.0 or newer", "`AC` and 1 to 62 letters and digits",
                f"a UID 1 to 10 digits and a page a number from 1 to {MAX_PAGE}",
                "at most 10 per order", "1,000 emails a day on Business Starter and 3,000 on "
                "Business Standard and Premium (100 on free trials)", "reference 1.2.2",
                "1 to 20 distinct plain ASCII addresses",
            ),
            SAFETY_MD: (
                "curl 7.83.0 or newer", "`AC` and 1 to 62 letters and digits",
                f"from 1 to {MAX_PAGE}", _DAILY,
            ),
            SETUP_MD: ("curl 7.83.0 or newer", "at most 10 tokens"),
            AGENTS_MD: (
                "`--max-time 90`", f"one line of at most {MAX_SUBJECT} characters",
                f"a plain text of at most {MAX_TEXT:,} characters",
                "(the kick-start's 100,000 does not fit one 8,192-byte argument)",
                "1 to 20 distinct plain ASCII recipients", f"at most {MAX_SOURCE_SIZE:,} bytes",
                "curl 7.83.0 or newer", "mailbox IDs of `AC` and 1 to 62 letters and digits",
                "folder paths of 1 to 200 letters", f"UIDs from 1 to {MAX_UID} and pages from 1 "
                f"to {MAX_PAGE}", "at most 8,192 bytes", "reference 1.2.2",
            ),
            CATALOG_JSON: ("25 at a time",),
        }
        for path, phrases in figures.items():
            self.assertEqual(missing(path, phrases), [], f"{path.name} lost figures")
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            found = [wrong for wrong in _WRONG_FIGURES if _present(text, wrong)]
            self.assertEqual(found, [], path.name)
            self.assertNotRegex(text, r"(forms|commands) need curl 7\.8[0-2]\.", path.name)

    def test_retired_wording_stays_out(self) -> None:
        # The API has no drafts, the skill sends, a 204 or a Sent copy is not delivery, search
        # matching is documented since 1.2.1, nothing says that the source read leaves mail
        # unread, the forms add no Accept header, an unclear send is never called "not sent",
        # the skill adds no marker, and the allow list's effect on API sends is not verified.
        for path in DOCUMENTS:
            self.assertEqual(_retired_in(read_text(path)), [], path.name)
            # The check after an unclear send keeps the send's date as its anchor, never today.
            self.assertNotRegex(normalized(read_text(path)),
                                r"(?i)day before (today|the current date|the check)", path.name)

    def test_retired_wording_check_ignores_case(self) -> None:
        for text in ("The Skill Is Read-Only.", "It was NOT sent.", "MATCHING RULES ARE NOT "
                     "documented.", "Accept: Application/JSON", "it Saves A Draft",
                     "[Branespace-mail:00]", "Long Text With Many Quotes"):
            self.assertTrue(_retired_in(text), text)
        self.assertEqual(_retired_in("The token is not read-only. Nothing was sent."), [])

    def test_wrong_figures_check_reads_whole_numbers(self) -> None:
        self.assertTrue(_present("written against 1.1.0", "1.1.0"))
        self.assertFalse(_present("version 11.1.0 and 1.1.01", "1.1.0"))
        self.assertTrue(_present("use --max-time 60 here", "--max-time 60"))

    def test_unverified_points_are_marked(self) -> None:
        # The research left these open; every document that states one says it is not verified.
        points = {
            README_MD: (
                "(whether the free email that comes with a hosting plan includes it is not "
                "verified)",
                "(with exit code 6, 7, 28 or 60; not verified)",
                "(that every Hostinger Mail API token passes this check is not verified)",
                "is not verified: step 8 tests it",
                "answers as sent and drops it (not verified)",
                "a token works until it is revoked (inferred)",
                "In which time zone the days count, and how matching works on a live mailbox, "
                "are not verified",
                "How Hostinger expects other characters in a folder path is not verified.",
                "whose effect on sends through the Mail API is not verified, are the only ones",
                "including the source as raw mail, is not verified",
                "That Hostinger refuses a hosting API token at the Mail API, and that every Mail "
                "API token passes the setup's character check, are not verified.",
                "whether that read marks the message read is not verified",
                "that Hostinger's copy keeps them unchanged is not verified",
            ),
            COMMANDS_MD: (
                "(most likely with exit code 6, 7 or 28; not verified)",
                "state their size in advance is not verified",
                "whether Hostinger refuses a read without them is not verified",
                "`size` is presumably in bytes (not verified)",
                "whether `date` is the message's Date header or the time the server received it "
                "is not documented",
                "(an estimate, not verified)",
                "The time zone of the days and the matching on a live mailbox are not verified.",
                "under usual mail-server practice it leaves the message unread (inferred)",
                "That Hostinger answers curl with the raw message is not verified.",
                "the check cannot tell them apart",
                "Whether this read marks the message read is not documented (not verified)",
                "or a hosting API token (not verified)",
                "Whether a token without the SMTP/IMAP permission gets the same answer is not "
                "verified.",
                "A server error can follow a real submission without a Sent copy (inferred)",
                "That Hostinger's copy keeps the agreed subject, recipients and text and lists no "
                "attachments is not verified",
            ),
            SKILL_MD: (
                "Whether this read marks the message read is not documented (not verified)",
                "means that Hostinger refused the send before sending anything (inferred)",
                "whose effect on sends through the Mail API is not verified, are the only ones",
                "a server error can follow a real submission without a Sent copy (inferred)",
            ),
            SAFETY_MD: (
                "whether a blocked send is refused or answered as sent and dropped, is not verified",
                "a server error can follow a real submission without a Sent copy (inferred)",
                "Whether the SOURCE read marks a message read is not documented (not verified)",
                "so it works until the user revokes it in hPanel (inferred)",
            ),
            SETUP_MD: (
                "(that every Hostinger Mail API token passes this check is not verified)",
                "(with exit code 6, 7, 28 or 60; not verified)",
                "is not verified: step 8 tests it",
                "answers as sent and drops it (not verified)",
                "so a token works until it is revoked (inferred)",
            ),
        }
        for path, phrases in points.items():
            self.assertEqual(missing(path, phrases), [], f"{path.name} lost unverified marks")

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


_STEPS = [
    "1. Check curl", "2. Create a Mail API token", "3. Limit outgoing mail",
    "4. Check the environment", "5. Save the token in a curl configuration file",
    "6. Check it", "7. Tell the Agent the paths", "8. First live use",
]


def _prose(text: str) -> str:
    return normalized(without_fences(text))


def _setup_message(path) -> list[str]:
    return [block for block in fenced_blocks(read_text(path), "text")
            if block.startswith("Hostinger Mail setup")]


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        self.assertEqual(re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE), _STEPS)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), _STEPS)
        for heading in ("Replacing the token", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "`https://api.mail.hostinger.com/api/v1/`",
                "Hostinger's MCP server, its `hostinger-mail` command-line tool, its hosting "
                "API and mailbox passwords are not supported",
                "Agentic mail in the sidebar, then API (some guides say API access)",
                "Mailbox access: Selected mailboxes, with only the mailbox or mailboxes the "
                "Agent should use; never All mailboxes, which also covers every mailbox added "
                "later.",
                "Permissions: Manage all SMTP/IMAP actions only; never Manage webhooks.",
                "Create token shows the token once",
                "An order holds at most 10 tokens (from Hostinger's hosting API reference).",
                "in its webmail under Settings, Agentic Mail, API access (from Hostinger's help "
                "center)",
                "The token is not read-only: Hostinger offers no read-only token, and Manage all "
                "SMTP/IMAP actions covers reading, sending, flagging, moving and permanently "
                "deleting mail and creating, renaming and deleting folders in the chosen "
                "mailboxes.",
                "So the token can do everything in those mailboxes, including deleting.",
                "the mailbox restriction and the allow list of step 3 are",
                "Hostinger documents no expiry date for these tokens",
                "carries the whole account's permissions and can create and revoke mail tokens "
                "and manage every mailbox",
                "When the allow list has entries, the mailbox can send only to the listed "
                "addresses or whole domains, and Hostinger recommends it for agents that send "
                "mail.",
                "An address on the block list is rejected at send time without a bounce, and "
                "the block list wins over the allow list (from Hostinger's help article).",
                "is not verified: step 8 tests it",
                "need curl 7.83.0 or newer: 7.82.0 added `--json`",
                "stops with exit code 26 when the `-K` file cannot be opened",
                "curl 7.82.0 carries on and sends the request without the token",
                "with no warning under the skill's `-sS`",
                "8.4.0",
                "Ubuntu 22.04 ships curl 7.81.0, which is too old",
                "on Windows a conversation may run only Windows PowerShell commands",
                "Branespace runs curl without them",
                "`CURL_HOME` does not matter",
                "`umask 077`",
                "`read -rs`",
                "`case` in the loop keeps the token only when it holds nothing but ASCII "
                "letters, digits and the characters `.`, `_`, `~`, `+`, `/`, `=`, `|` and `-`, "
                "listed one by one so that no language setting widens them",
                "(that every Hostinger Mail API token passes this check is not verified)",
                "Control-D at the prompt leaves an old file as it was",
                "Hostinger does not publish the token's format, so the check knows no prefix",
                "`printf` is built into the shell",
                "`command rm -f` first removes an old file, or a symbolic link in its place",
                "`command` skips an alias or a function named `rm`",
                "Control-C, not Return, to drop it (Control-U would keep it in the shell's",
                "in ksh, `read -rs` would show the token and save it in the shell history",
                "`bg` instead of `fg`, the block can spin in the background until",
                "`kill` with its job number", "pressed Return, the token is now on",
                "never written through that link",
                "`>|` writes the new file even when",
                "`noclobber` option is set",
                "`chmod 600` keeps it readable only by",
                "`(` and `)`",
                "pasted lines one at a time",
                "would run as a command",
                "subshell",
                "Control-C",
                "`set +x +a`",
                "`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`",
                "`POSIX_JOBS`",
                "`functrace`",
                "`extdebug`",
                "Control-Z",
                "asks again after an empty line",
                "`fg` typed after Control-Z",
                "a line of the block pasted a second time",
                "At the prompt, Control-Z does nothing, and Control-C cancels",
                "the trap has no effect once",
                "naming TSTP, a known limit",
                "`trap - TSTP` after the loop lets Control-Z stop the block again",
                "`ulimit -c 0` turns off core files for the block",
                "a race in zsh itself",
                "If the block prints \"Nothing was saved.\", it has ended without a",
                "a bash that sets `TMOUT`",
                "the line after `trap - TSTP` says \"Nothing was saved.\"",
                "Control-D on an empty line ends it",
                "`nocasematch` option set, the check also lets through",
                "has at least 16 characters",
                '`header = "Authorization: Bearer ..."`',
                "`HOSTINGER_MAIL_API_TOKEN`",
                "`drwx------`",
                "`-rw-------`",
                "is the skill's ME read",
                "`ERR_UNAUTHORIZED` (HTTP 401)",
                "it is wrong, revoked or not a Mail API token",
                "a new Mail API token if needed (step 2)",
                "zsh, the default shell on macOS",
                "without `~`",
                "`/Users/NAME/.config/brane-hostinger/hostinger.curl` on macOS, or "
                "`/home/NAME/.config/brane-hostinger/hostinger.curl` on Linux",
                "ccepts no other place",
                "is the address of the mailbox the Agent should use, one that the step 6 check "
                "listed",
                "only the paths and the address",
                "`curl` is the output of `command -v curl`. The skill refuses a curl under "
                + CURL_FOLDERS + ", such as `/.vol`, " + SHARED_REASON + ".",
                "The Agent restates them in its replies, so that later turns of a long "
                "conversation still have them",
                "Hostinger offers no way to regenerate a Mail API token.",
                "Revoking takes effect at once and cannot be undone (from Hostinger's hosting "
                "API reference).",
                "Deleting the key file alone does not end the token.",
            ):
                self.assertIn(phrase, normal, phrase)
        # setup.md also says that the block keeps a shell with errexit open.
        self.assertIn("the block ends with status 0, which keeps a shell with `errexit` "
                      "on open", normalized(setup))
        # The Agent asks for the setup message again when it no longer sees the restated line.
        for text, asks in ((setup, "asks for"), (readme, "asks you for")):
            self.assertIn(f"still have them, and {asks} this message again when it no longer "
                          "sees them.", normalized(text))

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        readme = _prose(read_text(README_MD))
        self.assertRegex(readme, r"\byour own terminal\b")
        self.assertNotRegex(readme, r"\bthe user (runs|checks|opens|saves|creates|copies)\b")

    def test_first_live_use_reads_before_it_sends(self) -> None:
        steps = re.search(r"## 8\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]+\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 9)
        for item, phrase in zip(
            items,
            ("a ME read, which must show the order and only the chosen mailboxes",
             "which must show `INBOX` and `INBOX.Sent` with `.` as their delimiter",
             "a list of the newest messages in `INBOX`", "a read of one message's details",
             "a source read of a small unread test message",
             "a text read of another test message, after agreeing that it will be marked read",
             "a send to another address of the user's own",
             "a reply to that test email, from its copy in `INBOX.Sent`",
             "a send to another address of the user's own that is not on the allow list"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        self.assertIn("which show whether the source read marked it read", items[4])
        self.assertIn("after checking the review and the approval dialog, of a text with a few "
                      "characters outside ASCII, then its confirmation in `INBOX.Sent`, which "
                      "must list no attachments, and a source read of that copy, which must show "
                      "the agreed subject, recipients and text", items[6])
        self.assertIn("checking that the reply goes to the same other address", items[7])
        self.assertIn("which must show the `\\Answered` flag", items[7])
        self.assertIn("refuses it or answers as sent and drops it (not verified)", items[8])
        # The README states the same nine steps in one paragraph.
        readme = normalized(read_text(README_MD))
        for phrase in ("a ME read, which must show the order and only the chosen mailboxes",
                       "which must show `INBOX` and `INBOX.Sent` with `.` as their delimiter",
                       "a list of the newest messages in `INBOX`",
                       "a read of one message's details",
                       "a source read of a small unread test message",
                       "which show whether the source read marked it read",
                       "a text read of another test message, after agreeing that it will be "
                       "marked read",
                       "a send to another address of your own, after checking the review and "
                       "the approval dialog, of a text with a few characters outside ASCII, "
                       "then its confirmation in `INBOX.Sent`, which must list no attachments, "
                       "and a source read of that copy, which must show the agreed subject, "
                       "recipients and text",
                       "a reply to that test email, from its copy in `INBOX.Sent`",
                       "and a new read of the copy's details, which must show the `\\Answered` "
                       "flag",
                       "a send to another address of your own that is not on the allow list",
                       "refuses it or answers as sent and drops it (not verified)"):
            self.assertIn(phrase, readme)

    def test_setup_message_names_the_paths_and_the_mailbox(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config", "mailbox"])
        self.assertEqual(classify(request("ME", curl=fields["curl"], config=fields["config"])),
                         "ME")
        self.assertTrue(fields["config"].endswith("/.config/brane-hostinger/hostinger.curl"))
        check_address(fields["mailbox"])


if __name__ == "__main__":
    unittest.main()
