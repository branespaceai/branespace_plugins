"""The limits every document states, the figures and wording that must stay out, the points that
every document marks as not verified, and the numbered setup steps that README.md and setup.md
share."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from tests.policy import classify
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
    fenced_blocks,
    normalized,
    read_text,
    request,
    without_fences,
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


def _prose(text: str) -> str:
    return normalized(without_fences(text))


def _setup_message(path) -> list[str]:
    return [
        block
        for block in fenced_blocks(read_text(path), "text")
        if block.startswith("ClickUp setup")
    ]


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Get the personal API token", "3. Check the environment",
             "4. Save the token in a curl configuration file", "5. Check it",
             "6. Tell the Agent the paths", "7. First live use"],
        )
        for heading in ("Replacing the token", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "`https://api.clickup.com/api/v2/`",
                "avatar in the upper-right corner",
                "Settings, then Apps in the sidebar, and under API Token",
                "Generate, or Regenerate if a token exists",
                "which starts with `pk_`",
                "limited members with full edit permission may use a personal API token",
                "on the Business Plus and Enterprise plans an admin can turn the Personal API "
                "Tokens permission off (from ClickUp's help center)",
                "it reaches every Workspace",
                "with the same access",
                "including deleting tasks, Lists and Spaces, and it cannot be limited to reading "
                "or to some Workspaces",
                "Personal tokens never expire",
                "there is no read-only token, and an OAuth app needs a Workspace admin and a "
                "client secret and has no scopes either",
                "are the only limits",
                "disposable List without consequential automations",
                "need curl 7.83.0 or newer: 7.82.0 added `--json`",
                "stops with exit code 26 when the `-K` file cannot be opened",
                "curl 7.82.0 carries on and sends the request without the token",
                "with no warning under the skill's `-sS`",
                "8.4.0",
                "Ubuntu 22.04 ships curl 7.81.0, which is too old",
                "Core's computer resource runs on macOS, Linux and Windows, but on Windows a "
                "conversation may run only Windows PowerShell commands, each approved on its own, "
                "not the `/usr/bin/env` commands this skill uses, so the skill cannot run there",
                "Branespace runs curl without them",
                "`CURL_HOME` does not matter",
                "`umask 077`",
                "`read -rs`",
                "`case` in the loop keeps the token only when it holds nothing but letters, "
                "digits and `_` and starts with `pk_`",
                "(that every ClickUp token passes this check is not verified)",
                "Control-D at the prompt leaves an old file as it was",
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
                "listed one by one",
                "no `Bearer`",
                "`CLICKUP_API_TOKEN`",
                "`drwx------`",
                "`-rw-------`",
                "is the skill's USER read",
                "`OAUTH_019`",
                "zsh, the default shell on macOS",
                "without `~`",
                "`workspace` is optional",
                "the digits right after `https://app.clickup.com/`",
                "sends the names and e-mail addresses of every member to the model provider",
                "only the paths and that ID",
                "a new test task",
                "tasks created since the start (00:00 UTC) of the day before the test",
                "both of which must show the test task with the marker in its `description` and "
                "`text_content`",
                "shows how ClickUp keeps the line break",
                "a required Custom Field, a new test task, which ClickUp should refuse (not "
                "verified)",
                "ClickUp's documentation does not say what happens to the old token",
                "(not verified)",
                "Deleting the key file alone does not end the token.",
            ):
                self.assertIn(phrase, normal, phrase)
        # setup.md also says that the block keeps a shell with errexit open.
        self.assertIn("the block ends with status 0, which keeps a shell with `errexit` "
                      "on open", normalized(setup))

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        self.assertRegex(_prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_first_live_use_reads_before_it_writes(self) -> None:
        steps = re.search(r"## 7\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]+\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 10)
        for item, phrase in zip(
            items,
            ("a USER read", "the Workspace's Spaces", "the Folders of one Space",
             "a read of one List, with its statuses", "a list of that List's tasks",
             "a read of one task and its comments", "a new test task",
             "tasks created since the start (00:00 UTC) of the day before the test",
             "a comment of two lines", "a required Custom Field"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        for item in (items[6], items[8]):
            self.assertIn("a read that confirms it", item)
        # The check after an unclear new task reads the marker on these pages, so the first
        # live use confirms that a task page carries it.
        self.assertIn("both of which must show the test task with the marker in its "
                      "`description` and `text_content`", items[7])
        self.assertIn("a read that shows that no task was created", items[9])
        self.assertIn("after checking the review and the approval dialog", items[6])

    def test_setup_message_names_the_paths_and_an_optional_workspace(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config", "workspace"])
        arguments = request("USER", curl=fields["curl"], config=fields["config"])
        self.assertEqual(classify(arguments), "USER")
        self.assertTrue(fields["config"].endswith("/.config/brane-clickup/clickup.curl"))
        spaces = request("SPACES", curl=fields["curl"], config=fields["config"],
                         TEAM_ID=fields["workspace"])
        self.assertEqual(classify(spaces), "SPACES")


if __name__ == "__main__":
    unittest.main()
