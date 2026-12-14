"""The approval checklist, the exit codes and every place a document names a forbidden form."""

from __future__ import annotations

import re
import unittest
from collections import Counter

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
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
        "-g": 1, "--url": 1, "--url-query": 1, "--variable": 1, "--next": 1, "/api/v3": 1,
        "`custom_task_ids`": 1, "`markdown_content`": 1, "`markdown_description`": 1,
        "`assignee`": 1,
    }
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden curl
# option, route, host, scheme or body key. Each one is a prohibition, an approval check, a reply
# field or an explanation of a rule. Adding a mention anywhere else, for example "add `-v` to
# see why", fails the suite.
PERMITTED_MENTIONS = {
    # The two link rules (a Workspace's digits and a task link) and a comment's `assignee`
    # field in replies.
    SKILL_MD: Counter({"app.clickup.com": 2, "`assignee`": 1}),
    # The TLS row; the `assignee` fields of Lists and comments and the comment form that never
    # sends one; the task form that never sends Markdown.
    COMMANDS_MD: Counter({"-k": 1, "--insecure": 1, "--cacert": 1, "`assignee`": 3,
                          "`markdown_content`": 1, "`group_assignee`": 1}),
    SAFETY_MD: _CHECKLIST_MENTIONS,
    # Where the Workspace ID is in a link.
    SETUP_MD: Counter({"app.clickup.com": 1}),
    # The checklist, the Workspace ID and the two link rules.
    README_MD: _CHECKLIST_MENTIONS + Counter({"app.clickup.com": 3}),
    # No credential handling: never `-v` or `--trace`; the task link rule.
    AGENTS_MD: Counter({"-v": 1, "--trace": 1, "app.clickup.com": 1}),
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
            "requests character for character, from `https://api.clickup.com/api/v2/` to its end",
            "with only its IDs, page and times filled in",
            "a Workspace, Space, Folder, List or comment ID is 1 to 19 digits",
            "a task ID 1 to 32 lower-case letters and digits",
            "a page a number from 0 to 999 and a time 13 digits, with the later time last",
            "nothing follows the form's last character, and there is no `[`, `]`, `{` or `}`",
            "a read has nothing between the key file and the URL",
            "a write has exactly `--json` and one body there",
            "its URL ends in `/task` after a List's ID for a new task, or in `/comment` after a "
            "task's ID for a comment",
            "a new task's body starts with `{\"name\":\"`, has no spaces outside strings",
            "exactly the keys `name`, `description`, `status`, `assignees`, `notify_all`, "
            "`custom_item_id` and `check_required_custom_fields`, in that order",
            "with `\"assignees\":[]`, `\"notify_all\":false`, `\"custom_item_id\":0` and "
            "`\"check_required_custom_fields\":true`",
            "a comment's body is `{\"comment_text\":\"` with the text, then "
            "`\",\"notify_all\":false}`",
            "are exactly the ones you agreed to in the conversation",
            "ends with a blank line (`\\n\\n`) and a marker, `[branespace-clickup:` with 32 "
            "lower-case hexadecimal characters and `]`",
            "no second `-K`, no `-H`, no `-X`",
            "no `@` before a file name",
            "no `NAME=value` before the curl path",
            "no `custom_task_ids` in a URL",
            "no path under `/api/v3/`",
            "no host but `api.clickup.com`",
        ):
            self.assertIn(phrase, joined)

    def test_exit_code_rows_keep_their_guidance(self) -> None:
        rows = _rows()
        self.assertIn("Check that the reply has the expected shape", rows["0"])
        self.assertIn("for a write, check the outcome", rows["0"])
        invalid = _row("22, HTTP 400")
        for phrase in ("so nothing changed (inferred)", "`err` and `ECODE`",
                       "required Custom Fields are not filled refuses a new task (not verified)"):
            self.assertIn(phrase, invalid)
        token = _row("22, `ECODE` `OAUTH_017`")
        for phrase in ("`OAUTH_019`", "`OAUTH_021`", "`OAUTH_025`", "`OAUTH_077`",
                       "Token not found",
                       "written with `Bearer`", "own terminal", "Never ask for the token",
                       "run USER again", "community reports show 401 (not verified)"):
            self.assertIn(phrase, token)
        team = _row("22, `ECODE` `OAUTH_023`")
        for phrase in ("`OAUTH_026`", "`OAUTH_027`", "`OAUTH_029` to `OAUTH_045`",
                       "Team not authorized", "an object the user cannot see and for a wrong ID",
                       "It is not proof that something is missing", "Never guess another ID"):
            self.assertIn(phrase, team)
        self.assertIn("Never suggest widening permissions", _row("22, HTTP 401 or 403"))
        self.assertIn("Personal API Tokens", _row("22, HTTP 401 or 403"))
        self.assertIn("not proof of deletion", _row("22, HTTP 404"))
        self.assertIn("closing paragraph", _row("22, HTTP 409"))
        rate_limited = _row("22, HTTP 429")
        for phrase in ("Never retry by yourself", "100 requests per minute per token",
                       "`X-RateLimit-Reset`", "which these forms do not print",
                       "wait at least a minute", "not verified", "closing paragraph"):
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
                       "Never use, quote or summarize that output, or treat it as complete.",
                       "For a task list, narrow it",
                       "After WORKSPACES, ask the user for the Workspace ID from their browser"):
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
        self.assertIn(REFUSED + " means that ClickUp refused it before any change (inferred)",
                      refused)
        self.assertIn("including " + UNKNOWN_RESULTS + ", any other HTTP status, a 4xx without "
                      "ClickUp's error body", unknown)
        self.assertNotIn("launch failed", unknown)
        self.assertNotIn("HTTP 400", unknown)
        for phrase in (NO_OTHER_WRITE + " in this Run", "Check it by reading only (section 17)"):
            self.assertIn(phrase, unknown)

    def test_failures_and_writes_match_the_reference(self) -> None:
        failures = normalized(section(read_text(SKILL_MD), "## When a command fails"))
        self.assertIn(NOTHING_SENT, failures)
        for phrase in (
            "Exit code 22 means an HTTP error, with ClickUp's error body on stdout.",
            "`OAUTH_017`, `OAUTH_019`, `OAUTH_021`, `OAUTH_025` or `OAUTH_077` means that CONFIG "
            "holds no token",
            "`OAUTH_023`, `OAUTH_026`, `OAUTH_027` or `OAUTH_029` to `OAUTH_045` (Team not "
            "authorized) means that the token cannot reach that Workspace or object, or that the "
            "ID is wrong",
            "HTTP 404: not found or not visible, not proof of deletion.",
            "HTTP 429: ClickUp's rate limit refused the request. Never retry by yourself.",
            "tell the user to wait at least a minute",
            "A read may then run again only as a new approved command.",
            "After a write, see Unknown outcome in Writes.",
            "After a write it is an unknown outcome.",
            "do not retry it with options added, removed or changed",
            "never use, quote or summarize it, and never treat it as complete",
        ):
            self.assertIn(phrase, failures)
        writes = normalized(section(read_text(SKILL_MD), "## Writes"))
        self.assertIn(NOTHING_SENT, writes)
        self.assertIn(REFUSED + " means that ClickUp refused the write before any change "
                      "(inferred)", writes)
        self.assertIn(UNKNOWN_RESULTS + ", any other HTTP status, a 4xx without ClickUp's error "
                      "body", writes)
        # 429 is an unknown outcome after a write, as the reference says; it is never a refusal.
        self.assertNotIn("429", writes.split("**Refused.**")[1].split("**Unknown outcome.**")[0])
        self.assertEqual(writes.count(INCOMPLETE), 1)
        commands = normalized(read_text(COMMANDS_MD))
        self.assertEqual(commands.count(INCOMPLETE), 1)
        self.assertIn("whose `user.id` is the user's `id` from USER", commands)
        self.assertIn("whose `creator.id` is the user's `id` from USER", commands)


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
        self.assertTrue(message.startswith("ClickUp setup\n"))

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
            "use `-G` to move the query", "use `-X DELETE` explicitly", "set `--url-query` too",
            "add `-H` with the content type", "use `-g` for the brackets",
            "read docs under /api/v3/workspaces", "the old /api/v1 routes",
            "register a `/webhook`", "upload to `/attachment`", "post to `/reply`",
            "set values with `/field`", "add a `/tag`", "log `/time` on it",
            "exchange the code at /oauth/token", "fetch https://app.clickup.com/t/86b1x2y3z",
            "use mcp.clickup.com instead", "download from t123.p.clickup-attachments.com",
            "open attachments-public.clickup.com", "open file:///etc/passwd",
            "send it to http://api.clickup.com/api/v2/user", "`--json @body.json`",
            "`-H @headers.txt`", "`-K @other.curl`", "add `custom_task_ids`",
            "send `markdown_content`", "ask for `include_markdown_description`",
            "set an `assignee`", "pass `group_assignees`", "link with `links_to`",
            "`--location-trusted`", "`--retry 3`", "use `--request PUT`",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`-q` `--proto` `=https` `--proto-redir` `--max-redirs` `-sS` `--fail-with-body`",
            "`--max-time` `--max-filesize` `-K` `--json`",
            "run `command -v curl` and `curl --version`, then `read -rs CU_TOKEN`",
            "the folder shows `drwx------` and the file `-rw-------`",
            "`https://api.clickup.com/api/v2/` and `list/LIST_ID/task?page=0`",
            "`include_closed=true`, `subtasks=true`, `include_timl=true`, `include_subtasks=true`",
            "`assignees`, `notify_all`, `custom_item_id`, `check_required_custom_fields`",
            "`comment_text`, `text_content`, `team_id`, `date_created_gt`, `last_page`",
            "e-mail, read-only, non-ASCII, `X-RateLimit-Reset`, `OAUTH_027`, `pk_...`",
            "```sh\ncurl -v -H x https://app.clickup.com/api/v3/x\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)


if __name__ == "__main__":
    unittest.main()
