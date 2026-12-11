"""The limits every document states, the figures and wording that must stay out, the points that
every document marks as not verified, and the numbered setup steps that README.md and setup.md
share."""

from __future__ import annotations

import re
import unittest

from tests.policy import classify
from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    MAX_FILTER,
    MAX_NAME,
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

from branespace.kernel.domain.agents.sessions.history_contracts import (
    CONVERSATION_HISTORY_SELECTION_CONTRACT,
)

# Figures from the templates, Todoist's older APIs or older curl that must not reach this skill:
# other page sizes, the templates' ID and time shapes, their headers and their curl minimum.
_WRONG_FIGURES = (
    "--max-time 60", "limit=200", "limit=100", "100 at a time", "25 at a time", "20 at a time",
    "at most 5 pages", "often 64", "Bearer pk", "60 seconds, with exit code 28",
    "1 to 19 digits", "13 digits", "API-Version", "Notion-Version", "monday.com",
    "450 requests", "1 to 15,000 characters of plain text", "up to 15,000 characters",
)
# Wording that the port from the templates replaced, matched whatever its case: the account check
# is no USER read, the skill writes no status, a refusal is not an unknown outcome, the check after
# an unclear write is not tied to a date and never calls a miss "not saved", notifications are not
# promised away, and the user's record, whose reply holds the token, is never read. The Core facts
# that changed stay out too: earlier turns are compacted to the model's budget, not capped; the Web
# Shell can let an identical command repeat within one prompt; Core installs Registry packages.
# Todoist's reference says that the API ignores `X-Request-Id`, and user IDs are digits.
_RETIRED = (
    "notifies no one", "nobody is notified", "silent comment", "silent task", "SHA-256",
    "refusal is an unknown outcome", "the skill is read-only", "a read-only token for",
    "it was not saved", "a bare `curl`", "is not on the sealed `PATH`",
    'write `"` as `\\"`', "The absolute path of the user's file, ending in",
    "the user's file ending in", "usually starts with `/home/`",
    "has no spaces outside strings, and has exactly the keys", "run USER", "Identity check",
    "whoami", "Workspace ID", "`ECODE`", "the day before the write",
    "the write's date (UTC)", "read the user's record", "run the user read",
    "the token never expires", "personal tokens never expire",
    "10 earlier turns", "within 12,000 characters", "newest turns", "newest turn alone",
    "is no longer passed on", "each approval applies to that one command only",
    "cannot yet install packages", "does not yet install packages", "remote package acquisition",
    "whose effect it does not describe", "whose effect Todoist does not document",
    "before the first other command", "every ID in Todoist's reference", "the form of every ID in",
    "Open for the owner",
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
                "50 at a time", "read 50 items at a time", "16 ASCII letters and digits",
                "at most 2,048 characters in all",
                f"one line of 1 to {MAX_FILTER} characters in Todoist's English filter syntax",
                "at most 8,192 bytes, each key once", f"one line of 1 to {MAX_NAME} characters",
                f"1 to {MAX_TEXT:,} characters of plain text",
                "32 new random lower-case hexadecimal",
                "Read at most 4 pages (200 items) of one list", "larger than 700,000 bytes",
                "(often 16)", "at most 4 pages in all",
            ),
            COMMANDS_MD: (
                "| `--max-time 90` |", "stops after 90 seconds", "120 seconds", "786,432 bytes",
                "larger than 700,000 bytes", "at most 50 active projects",
                "at most 50 active tasks of the project", "at most 50 comments of the task",
                "at most 4 pages in all", "(often 16)", "curl 7.87.0 or newer",
                "8.4.0 or newer is recommended", "1,000 partial syncs per user in 15 minutes",
                "at most 8,192 bytes", "at most 1,024 characters",
                f"this skill takes at most {MAX_FILTER} characters and no comma",
                "15 seconds of processing", "1 to 15,000 characters",
            ),
            README_MD: (
                "50 at a time", f"a name of up to {MAX_NAME} characters",
                f"a plain description of up to {MAX_TEXT:,} characters",
                f"a plain comment of up to {MAX_TEXT:,} characters", "`--max-time 90`",
                "at most 4 pages (200 items) of one list",
                f"one line of 1 to {MAX_NAME} characters",
                f"1 to {MAX_TEXT:,} characters of plain text before the marker",
                "fits one 8,192-byte argument", "1,000 partial syncs per user in 15 minutes",
                "768 KiB and 120 seconds", "curl 7.87.0 or newer", "16 letters and digits",
                f"at most {MAX_FILTER} characters", "the 700,000-byte cut",
            ),
            SAFETY_MD: (
                "curl 7.87.0 or newer", "16 letters and digits",
                "32 lower-case hexadecimal characters", "at most 4 pages",
            ),
            SETUP_MD: (
                "curl 7.87.0 or newer", "40 lower-case hexadecimal characters",
                "exactly 40 characters",
            ),
            AGENTS_MD: (
                "`--max-time 90`", f"one line of at most {MAX_NAME} characters",
                f"texts of at most {MAX_TEXT:,} characters before the marker",
                "at most 4 pages of one list unless the user asks for more",
                "curl 7.87.0 or newer", "IDs of 16 ASCII letters and digits",
                "cursors of at most 2,048 characters", "at most 8,192 bytes", "pages of 50",
                f"a filter of one line of 1 to {MAX_FILTER} characters",
            ),
            CATALOG_JSON: ("50 at a time", "version 1"),
        }
        for path, phrases in figures.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, f"{path.name} lost: {phrase}")
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            # The forms need 7.87.0; 7.82.0 and 7.83.0 are named only for `--json` and exit 26.
            self.assertNotRegex(text, r"(forms|commands) need curl 7\.8[0-6]\.", path.name)
            found = [wrong for wrong in _WRONG_FIGURES if _present(text, wrong)]
            self.assertEqual(found, [], path.name)

    def test_wrong_figures_check_reads_whole_numbers(self) -> None:
        self.assertTrue(_present("use --max-time 60 here", "--max-time 60"))
        self.assertTrue(_present("pages of limit=200", "limit=200"))
        self.assertFalse(_present("within 12,000 characters", "2,000 characters"))
        self.assertFalse(_present("the limit=2000 form", "limit=200"))

    def test_retired_wording_stays_out(self) -> None:
        for path in DOCUMENTS:
            text = normalized(read_text(path))
            self.assertEqual(_retired_in(text), [], path.name)
            self.assertNotRegex(text, r"(?i)(notif\w*).{0,40}\b(nobody|no one|silent)",
                                path.name)
            self.assertNotRegex(text, r"(?i)day before (today|the check|the write)", path.name)

    def test_retired_wording_check_ignores_case(self) -> None:
        for text in ("Nobody Is Notified.", "THE SKILL IS READ-ONLY.", "It Was Not Saved.",
                     "A Bare `CURL` is fine.", "Sha-256 of the text", "Run USER first.",
                     "The WHOAMI check."):
            self.assertTrue(_retired_in(text), text)
        self.assertEqual(_retired_in("Todoist gives a personal API token no scopes."), [])

    def test_shared_links_are_never_repeated_on_request(self) -> None:
        # A comment attachment's links lead to its files and a project's `public_key` belongs to
        # its public access: no rule that lets the user's request repeat a link may name them.
        for path in (SKILL_MD, SAFETY_MD):
            for sentence in re.split(r"(?<=[.!?])\s+", normalized(read_text(path))):
                if re.search(r"(unless|only when) the user asks", sentence):
                    self.assertNotRegex(sentence, r"(?i)attachment|public_key|file_url|`image`",
                                        path.name)

    def test_unverified_points_are_marked(self) -> None:
        # The research left these open; every document that states one says it is not verified.
        points = {
            README_MD: ("Todoist documents no expiry for the personal token (not verified).",
                        "(with exit code 6, 7, 28 or 60; not verified)",
                        "(that every Todoist token passes this check is not verified)",
                        "which Todoist should refuse with HTTP 400 (not verified)",
                        "that the old token stops working at once is not stated there (not "
                        "verified)",
                        "whether the old token then stops working at once is not verified",
                        "That this is your own user ID is inferred, not verified",
                        "That 50 tasks or comments fit the 700,000-byte cut is an estimate (not "
                        "verified)",
                        "(that every such ID has it is not verified)",
                        "that Todoist reads them back as the filter is not verified",
                        "into a label or a mention that notifies someone is not verified",
                        "and whether it notifies the people in a shared project about a new task "
                        "or comment, are not verified",
                        "how the routes of this skill are limited is not verified",
                        "The order of a task's comments is not documented (not verified)",
                        "is not stated by Todoist's help center (not verified)",
                        "Todoist may notify the people in a shared project (not verified)"),
            COMMANDS_MD: ("(most likely with exit code 6, 7 or 28; not verified)",
                          "state their size in advance is not verified",
                          "usually on the first page (not verified)",
                          "That 50 tasks fit the 700,000-byte cut is an estimate (not verified)",
                          "that Todoist reads them back as the filter is not verified",
                          "The order of the comments is not documented (not verified)",
                          "That 50 comments fit the 700,000-byte cut is an estimate (not "
                          "verified)",
                          "Whether Todoist shows Markdown in them as formatting is not verified",
                          "Todoist may notify them (not verified)",
                          "Whether Todoist notifies anyone about such a comment is not verified",
                          "Todoist's error tags for these routes are not verified",
                          "how these routes are limited and what such a reply holds are not "
                          "verified",
                          "for it (inferred)"),
            SKILL_MD: ("That every ID has it is not verified",
                       "is not verified, so the skill never writes one",
                       "That the Inbox's `creator_uid` is the account's own user ID is inferred, "
                       "not verified",
                       "Their order is not documented (not verified)",
                       "whether an attachment's link opens its file without signing in is not "
                       "verified",
                       "Todoist may show task names and descriptions the same way (not "
                       "verified)",
                       "stops here (inferred)"),
            SAFETY_MD: ("(not verified)",
                        "which catches a key file that now holds another account's token "
                        "(inferred)",
                        "Todoist documents no expiry for it (not verified)",
                        "may be able to add text by e-mail (not verified)"),
            SETUP_MD: ("Todoist documents no expiry for the personal token (not verified).",
                       "(that every Todoist token passes this check is not verified)",
                       "which Todoist should refuse with HTTP 400 (not verified)",
                       "that the old token stops working at once is not stated there (not "
                       "verified)",
                       "whether the old token then stops working at once is not verified",
                       "(with exit code 6, 7, 28 or 60; not verified)"),
        }
        for path, phrases in points.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, f"{path.name} lost: {phrase}")


class CoreFactTests(unittest.TestCase):
    def test_history_is_compacted_to_the_model_budget(self) -> None:
        # SKILL.md item 4, commands.md section 12, safety.md and AGENTS.md say that older turns may
        # reach a later turn only as a summary, and that a turn that did not complete passes on no
        # reply. Core pins both in its history contract; if it changes, review those texts.
        contract = CONVERSATION_HISTORY_SELECTION_CONTRACT
        self.assertEqual(
            contract["selection_policy"], "complete_terminal_coverage_model_budget_compaction_v1"
        )
        self.assertEqual(contract["generated_text_states"], ["completed"])


def _prose(text: str) -> str:
    return normalized(without_fences(text))


def _setup_message(path) -> list[str]:
    return [
        block
        for block in fenced_blocks(read_text(path), "text")
        if block.startswith("Todoist setup")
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
                "`https://api.todoist.com/api/v1/`",
                "avatar at the top left",
                "Settings, then the Integrations tab and its Developer tab",
                "Copy API token",
                "40 lower-case hexadecimal characters",
                "with the same access",
                "including completing and deleting tasks and deleting projects, and it cannot be "
                "limited to reading or to some projects",
                "Todoist gives a personal API token no scopes",
                "only for OAuth applications",
                "Todoist documents no expiry for the personal token (not verified)",
                "are the only limits",
                "disposable project of",
                "need curl 7.87.0 or newer: 7.87.0 added `--url-query`",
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
                "`case` in the loop keeps the token only when it holds nothing but letters and "
                "digits and has exactly 40 characters",
                "(that every Todoist token passes this check is not verified)",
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
                "`header = \"Authorization: Bearer ...\"`",
                "`TODOIST_API_TOKEN`",
                "`drwx------`",
                "`-rw-------`",
                "is the skill's PROJECTS read",
                "`\"inbox_project\":true`",
                "`UNAUTHORIZED`",
                "zsh, the default shell on macOS",
                "keep zsh from reading its `?` as a file pattern",
                "without `~`",
                "only the two paths",
                "a new test task",
                "the approval dialog and choosing \"Approve once\"",
                "whose `added_by_uid` must equal",
                "must show the test task with the marker in its `description`",
                "shows how Todoist keeps the line break",
                "which Todoist should refuse with HTTP 400 (not verified)",
                "Issue a new API token",
                "logs the account out of Todoist on all devices",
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
            ("a PROJECTS read", "a read of one project and a list of its sections",
             "a list of that project's tasks", "a filtered list with a space, an `&` and a `#`",
             "a read of one task and its comments", "a list of the user's labels",
             "a new test task", "must show the test task with the marker",
             "a comment of two lines", "a filter that Todoist cannot read"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        for item in (items[6], items[8]):
            self.assertIn("a read that confirms it", item)
        # The account check takes the Inbox's creator as the user, so the first new task
        # confirms it; the check after an unclear new task reads the marker on a task page.
        self.assertIn("whose `added_by_uid` must equal the user's ID from the account check",
                      items[6])
        self.assertIn("after checking the review and the approval dialog", items[6])
        # A write is approved once, so that it can never repeat within the prompt unasked.
        self.assertIn("and choosing \"Approve once\"", items[6])
        self.assertIn("marker in its `description`", items[7])
        self.assertIn("which must show the same tasks as the same filter in Todoist", items[3])
        self.assertIn("which Todoist should refuse with HTTP 400 (not verified)", items[9])

    def test_setup_message_names_only_the_two_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        arguments = request("PROJECTS", curl=fields["curl"], config=fields["config"])
        self.assertEqual(classify(arguments), "PROJECTS")
        self.assertTrue(fields["config"].endswith("/.config/brane-todoist/todoist.curl"))


if __name__ == "__main__":
    unittest.main()
