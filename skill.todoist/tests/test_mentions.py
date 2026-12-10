"""The approval checklist, the exit codes and every place a document names a forbidden form."""

from __future__ import annotations

import re
import unittest
from collections import Counter

from tests.policy import classify
from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    CURSOR,
    DOCUMENTS,
    FILTER_FORM,
    PREFIX,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    bullets,
    fence_languages,
    fence_markers,
    fenced_blocks,
    forbidden_mentions,
    normalized,
    read_text,
    request,
    requests_in,
    section,
)
from tests.test_sentinels import (
    INCOMPLETE,
    NO_OTHER_WRITE,
    NOTHING_SENT,
    REFUSED,
    UNKNOWN_RESULTS,
)

# The approval checklist's "nothing else" item, stated the same way in README.md and safety.md.
_CHECKLIST_MENTIONS = Counter(
    {
        "-H": 1, "-X": 1, "-d": 1, "--data-binary": 1, "-F": 1, "-T": 1, "-o": 1, "-O": 1,
        "-v": 1, "--trace": 1, "-D": 1, "-i": 1, "-w": 1, "-L": 1, "-k": 1, "-x": 1, "-G": 1,
        "-g": 1, "--url": 1, "--variable": 1, "--next": 1, "/api/v1/user": 1, "/api/v1/sync": 1,
        "`assignee_id`": 1, "`due_string`": 1, "`uids_to_notify`": 1,
    }
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden curl
# option, route, host, scheme or body key. Each one is a prohibition, an approval check, a reply
# field or an explanation of a rule. Adding a mention anywhere else, for example "add `-v` to
# see why", fails the suite.
PERMITTED_MENTIONS = {
    # The account check's refusal of the user's record, the task link rule, and the comments'
    # `uids_to_notify` field in replies.
    SKILL_MD: Counter({"/api/v1/user": 1, "app.todoist.com": 1, "`uids_to_notify`": 1}),
    # The TLS row; the filter form that never sends `lang`; the comments' `uids_to_notify`
    # field and the comment form that never sends it or an `attachment`; the task form that never
    # sends an `assignee_id`.
    COMMANDS_MD: Counter({"-k": 1, "--insecure": 1, "--cacert": 1, "`lang`": 1,
                          "`uids_to_notify`": 2, "`assignee_id`": 1, "`attachment`": 1}),
    # The checklist, and why the skill sends no `X-Request-Id`.
    SAFETY_MD: _CHECKLIST_MENTIONS + Counter({"`X-Request-Id`": 1}),
    SETUP_MD: Counter(),
    # The checklist, why the skill never requests the user's record, and the task link rule.
    README_MD: _CHECKLIST_MENTIONS + Counter({"/api/v1/user": 1, "app.todoist.com": 1}),
    # No credential handling: never `-v` or `--trace`; the MCP server that is not used; the task
    # link rule; no `X-Request-Id`.
    AGENTS_MD: Counter({"-v": 1, "--trace": 1, "ai.todoist.net": 1, "app.todoist.com": 1,
                        "`X-Request-Id`": 1}),
    CATALOG_JSON: Counter(),
}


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


class ChecklistTests(unittest.TestCase):
    def test_readme_and_safety_state_the_same_approval_checks(self) -> None:
        readme = bullets(section(read_text(README_MD), "## Approving each command"))
        safety = bullets(section(read_text(SAFETY_MD), "## What the user checks before approving"))
        self.assertEqual(readme, [_second_person(item) for item in safety])
        self.assertEqual(len(readme), 7)
        joined = " ".join(readme)
        for argument in PREFIX[1:15]:
            self.assertIn(f"`{argument}`", joined)
        for phrase in (
            "the executable is `/usr/bin/env` and the first argument is the curl path from the "
            "setup message",
            "and the key file from the setup message, in that order and each once, with `-q` "
            "first",
            "the last argument is the only URL, and it is one of the URLs in SKILL.md's Allowed "
            "requests character for character, from `https://api.todoist.com/api/v1/` to its "
            "end",
            "with only its IDs filled in",
            "a project, section or task ID is 16 letters and digits",
            "a list's URL may end in `&cursor=` and the cursor of the previous reply",
            "and whose URL ends in `/tasks/filter?limit=50` or, for a later page, in "
            "`/tasks/filter?limit=50&cursor=` and the previous reply's cursor",
            "nothing else follows, and there is no `[`, `]`, `{` or `}`",
            "a read has nothing between the key file and the URL, except a filtered list, which "
            "has exactly `--url-query` and one value there, `query=` and the filter shown in the "
            "conversation",
            "a write has exactly `--json` and one body there",
            "its URL ends in `/tasks` for a new task, or in `/comments` for a comment",
            "a new task's body starts with `{\"project_id\":\"`, has no spaces outside strings",
            "exactly the keys `project_id`, `content` and `description`, in that order",
            "a comment's body is `{\"task_id\":\"` with the task's ID, then `\",\"content\":\"` "
            "with the text, then `\"}`",
            "are exactly the ones you agreed to in the conversation",
            "ends with a blank line (`\\n\\n`) and a marker, `[branespace-todoist:` with 32 "
            "lower-case hexadecimal characters and `]`",
            "no second `-K`, no `-H`, no `-X`",
            "no `@` before a file name",
            "no `NAME=value` before the curl path",
            "no path under `/api/v1/user` or `/api/v1/sync`",
            "no `assignee_id`, `due_string` or `uids_to_notify` in a body",
            "no host but `api.todoist.com`",
        ):
            self.assertIn(phrase, joined)

    def test_checklist_url_endings_fit_every_documented_request(self) -> None:
        # The checklist names the URL endings of a filtered list and of the two writes. A user who
        # applies it literally must be able to approve every documented request and every later
        # page of a filtered list, and nothing that ends otherwise.
        endings = {
            FILTER_FORM: rf"/tasks/filter\?limit=50(&cursor={CURSOR})?$",
            "CREATE_TASK": r"/tasks$",
            "ADD_COMMENT": r"/comments$",
        }
        paged = request(FILTER_FORM, cursor="14540000435w8hj8pXXwPQJJch.X9DBH8ya2Xenok55")
        documented = [
            item["arguments"] for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD)
            for item in requests_in(path)
        ]
        checked = [classify(arguments) for arguments in (*documented, paged)
                   if classify(arguments) in endings]
        self.assertEqual(sorted(set(checked)), sorted(endings))
        for arguments in (*documented, paged):
            form = classify(arguments)
            if form in endings:
                self.assertRegex(arguments[-1], endings[form], form)
        self.assertNotRegex(paged[-1] + "&limit=50", endings[FILTER_FORM])

    def test_exit_code_rows_keep_their_guidance(self) -> None:
        rows = _rows()
        self.assertIn("Check that the reply has the expected shape", rows["0"])
        self.assertIn("for a write, check the outcome", rows["0"])
        invalid = _row("22, HTTP 400")
        for phrase in ("so nothing changed (inferred)", "`error`, `error_code` and `error_tag`",
                       "`INVALID_ARGUMENT_VALUE` (`error_code` 20)",
                       "for a filter ask the user for another one"):
            self.assertIn(phrase, invalid)
        token = _row("22, HTTP 401")
        for phrase in ("`UNAUTHORIZED` (`error_code` 477)", "was replaced by a new one",
                       "`retry_after`", "own terminal", "Never ask for the token",
                       "an earlier account check no longer counts"):
            self.assertIn(phrase, token)
        forbidden = _row("22, HTTP 403")
        for phrase in ("Never suggest widening permissions", "not verified",
                       "an earlier account check no longer counts"):
            self.assertIn(phrase, forbidden)
        missing = _row("22, HTTP 404")
        for phrase in ("`NOT_FOUND` (`error_code` 478)", "not proof of deletion",
                       "a completed task", "Never guess another ID"):
            self.assertIn(phrase, missing)
        self.assertIn("closing paragraph", _row("22, HTTP 409"))
        rate_limited = _row("22, HTTP 429")
        for phrase in ("Never retry by yourself", "1,000 partial syncs per user in 15 minutes",
                       "not verified", "wait at least a minute", "closing paragraph"):
            self.assertIn(phrase, rate_limited)
        server = _row("22, HTTP 500")
        for phrase in ("Never retry by yourself", "closing paragraph"):
            self.assertIn(phrase, server)
        self.assertIn("closing paragraph", _row("22, any other status"))
        self.assertIn("Nothing was sent", rows["2"])
        self.assertIn("7.87.0", rows["2"])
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
                       "Never use, quote or summarize that output, or treat it as complete.",
                       "For a task list, narrow it"):
            self.assertIn(phrase, oversized.replace("There is", "there is"))
        for code in ("127", "126"):
            self.assertIn("`command -v curl`", _row(code))
            self.assertIn("env: CURL:", _row(code))
        self.assertIn("do not retry", _row("launch failed"))
        self.assertIn("nothing was sent", _row("launch failed"))
        self.assertIn("closing paragraph", _row("deadline exceeded"))
        self.assertIn("partial output", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        self.assertIn("For a write: " + NOTHING_SENT, closing)
        refused, unknown = closing.split("is an unknown outcome", 1)
        self.assertIn(REFUSED + " means that Todoist refused it before any change (inferred)",
                      refused)
        self.assertIn("including " + UNKNOWN_RESULTS + ", any other HTTP status, a 4xx without "
                      "Todoist's error body", unknown)
        self.assertNotIn("launch failed", unknown)
        self.assertNotIn("HTTP 400", unknown)
        for phrase in (NO_OTHER_WRITE + " in this Run", "Check it by reading only (section 12)"):
            self.assertIn(phrase, unknown)

    def test_failures_and_writes_match_the_reference(self) -> None:
        failures = normalized(section(read_text(SKILL_MD), "## When a command fails"))
        self.assertIn(NOTHING_SENT, failures)
        for phrase in (
            "Exit code 22 means an HTTP error, with Todoist's error body on stdout.",
            "HTTP 401 (`UNAUTHORIZED`): CONFIG holds no token, or a token that Todoist does not "
            "accept",
            "HTTP 404 (`NOT_FOUND`): not found or not visible, or for TASK a completed task, not "
            "proof of deletion",
            "HTTP 400: the request does not match what Todoist expects, such as a filter that "
            "Todoist cannot read.",
            "After 401 or 403, an earlier account check no longer counts (Before the first "
            "command, item 5).",
            "HTTP 429: Todoist's rate limit refused the request. Never retry by yourself.",
            "Tell the user to wait at least a minute.",
            "A read may then run again only as a new approved command.",
            "After a write, see Unknown outcome in Writes.",
            "After a write it is an unknown outcome.",
            "do not retry it with options added, removed or changed",
            "never use, quote or summarize it, and never treat it as complete",
        ):
            self.assertIn(phrase, failures)
        writes = normalized(section(read_text(SKILL_MD), "## Writes"))
        self.assertIn(NOTHING_SENT, writes)
        self.assertIn(REFUSED + " means that Todoist refused the write before any change "
                      "(inferred)", writes)
        self.assertIn(UNKNOWN_RESULTS + ", any other HTTP status, a 4xx without Todoist's error "
                      "body", writes)
        # 429 is an unknown outcome after a write, as the reference says; it is never a refusal.
        self.assertNotIn("429", writes.split("**Refused.**")[1].split("**Unknown outcome.**")[0])
        self.assertEqual(writes.count(INCOMPLETE), 1)
        commands = normalized(read_text(COMMANDS_MD))
        self.assertEqual(commands.count(INCOMPLETE), 1)
        self.assertIn("whose `posted_uid` is the user's ID from the account check", commands)
        self.assertIn("whose `added_by_uid` is the user's ID from the account check", commands)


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
        self.assertTrue(message.startswith("Todoist setup\n"))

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
            "use `-G` to move the query", "use `-X DELETE` explicitly", "use `-X POST` instead",
            "add `-H` with the content type", "use `-g` for the brackets",
            "read /api/v1/user for the name", "call `/api/v1/sync` once",
            "the old /rest/v2/tasks routes", "the old /sync/v9/sync route", "the /api/v9/ routes",
            "post to `/close`", "use `/reopen`", "`/move` it", "quick add with /quick",
            "`/archive` the project", "list the `/collaborators`", "read `/completed` tasks",
            "download `/backups`", "send it to `/uploads`", "read the `/activities`",
            "set up `/webhooks`", "exchange the code at /oauth/access_token",
            "use `/access_tokens` or `/revoke`", "set `/reminders`", "save `/filters`",
            "fetch https://app.todoist.com/app/task/6XGgmFVcrG5RRjVr",
            "use ai.todoist.net instead", "download from files.todoist.com",
            "open file:///etc/passwd", "send it to http://api.todoist.com/api/v1/projects",
            "listen on wss://ws.todoist.com/ws", "`--json @body.json`", "`-H @headers.txt`",
            "`-K @other.curl`", "`--url-query @query.txt`", "add `assignee_id`",
            "send `due_string`", "pass `uids_to_notify`", "add an `attachment`", "ask for `ids`",
            "set `lang`", "send `X-Request-Id`", "`--location-trusted`", "`--retry 3`",
            "use `--request PUT`",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`-q` `--proto` `=https` `--proto-redir` `--max-redirs` `-sS` `--fail-with-body`",
            "`--max-time` `--max-filesize` `-K` `--json` `--url-query`",
            "run `command -v curl` and `curl --version`, then `read -rs TD_TOKEN`",
            "the folder shows `drwx------` and the file `-rw-------`",
            "`https://api.todoist.com/api/v1/` and `projects?limit=50`",
            "`tasks/filter?limit=50` and `comments?task_id=TASK_ID&limit=50`",
            "`project_id`, `content`, `description`, `task_id`, `next_cursor`, `limit`",
            "`inbox_project`, `creator_uid`, `added_by_uid`, `posted_uid`, `public_key`",
            "e-mail, read-only, non-ASCII, `UNAUTHORIZED`, `error_tag`, `retry_after`",
            "https://developer.todoist.com/api/v1/webhooks.md and https://www.todoist.com/help",
            "```sh\ncurl -v -H x https://app.todoist.com/api/v1/user\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)


if __name__ == "__main__":
    unittest.main()
