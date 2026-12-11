"""The approval checklist, the exit codes, the fenced blocks and every place a document names a
forbidden curl option, route, host or body key."""

from __future__ import annotations

import re
import unittest
from collections import Counter

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    INSTALL_LINES,
    PREFIX,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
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
    NEVER_PROBABLY,
    NO_OTHER_SEND,
    NOTHING_SENT,
    REFUSED,
    UNKNOWN_RESULTS,
)

# The approval checklist's "nothing else" item, stated the same way in README.md and safety.md.
_CHECKLIST_MENTIONS = Counter(
    {
        "-H": 1, "-X": 1, "-d": 1, "--data-binary": 1, "-F": 1, "-T": 1, "-o": 1, "-O": 1,
        "-v": 1, "--trace": 1, "-D": 1, "-i": 1, "-w": 1, "-L": 1, "-k": 1, "-x": 1, "-G": 1,
        "-g": 1, "--url": 1, "--url-query": 1, "--variable": 1, "--next": 1, "/flags": 1,
        "/move": 1, "/delete": 1, "/attachments": 1, "/webhooks": 1, "`bcc`": 1, "`html`": 1,
        "`attachments`": 1, "`displayName`": 1, "`forwardOf`": 1,
    }
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden curl
# option, route, host, scheme or body key. Each one is a prohibition, an approval check, a reply
# field or an explanation of a rule. Adding a mention anywhere else, for example "add `-v` to
# see why", fails the suite.
PERMITTED_MENTIONS = {
    # The reply fields of a message (`flags`, `bcc`, `attachments`) and of the text read
    # (`html`, twice: what it returns and when to read it).
    SKILL_MD: Counter({"`flags`": 1, "`bcc`": 1, "`attachments`": 1, "`html`": 2}),
    # The TLS row; the curl config's `header` keyword; the reply fields of a message and of the
    # text read.
    COMMANDS_MD: Counter({"-k": 1, "--insecure": 1, "--cacert": 1, "`header`": 1, "`flags`": 1,
                          "`bcc`": 1, "`attachments`": 1, "`html`": 1}),
    SAFETY_MD: _CHECKLIST_MENTIONS,
    SETUP_MD: Counter(),
    # The checklist, and Limits' "never need `--url-query`".
    README_MD: _CHECKLIST_MENTIONS + Counter({"--url-query": 1}),
    # The default of no `--url-query`, and No credential handling: never `-v` or `--trace`.
    AGENTS_MD: Counter({"--url-query": 1, "-v": 1, "--trace": 1}),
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
            "the key file is your home folder, such as `/Users/alice`, followed directly by "
            "`/.config/brane-hostinger/hostinger.curl`",
            "the last argument is the only URL, and it is one of the URLs in SKILL.md's Allowed "
            "requests character for character, from `https://api.mail.hostinger.com/api/v1/` to "
            "its end",
            "with only its mailbox ID, folder, UID and page filled in",
            "a mailbox ID is `AC` and 1 to 62 letters and digits",
            "a folder a path from the folder list in letters, digits, `_`, `-` and single dots",
            "a UID 1 to 10 digits and a page a number from 1 to 9999",
            "nothing follows the form's last character, and there is no `[`, `]`, `{` or `}`",
            "a read has nothing between the key file and the URL, except a search, which has "
            "exactly `--json` and one body there",
            "a send has exactly `--json` and one body there, and its URL ends in `/send` after "
            "the mailbox ID",
            "a URL that ends in `/text` marks the message read, so you approve it only for a "
            "message you agreed to that for",
            "a search body is one of the six forms of SKILL.md, starting with `{\"since\":\"`",
            "a send's body starts with `{\"to\":[`, has no spaces outside strings and no three "
            "spaces or three `\\n` in a row inside them",
            "has no `\"` inside the subject or the text, so that each ends at the first `\"` after "
            "its key",
            "exactly the keys `to`, `cc` (only for copies you agreed to), `subject` and `text`, "
            "in that order, and for a reply then `inReplyTo` with exactly `uid` and `folder`",
            "the mailbox ID in the URL is the one that the review showed with the sending "
            "address, and the recipients, the subject and the text, and for a reply the "
            "original's UID and folder, are exactly the ones you agreed to in the conversation",
            "no second `-K`, no `-H`, no `-X`",
            "no `@` before a file name",
            "no `NAME=value` before the curl path",
            "no `bcc`, `html`, `attachments`, `displayName` or `forwardOf` in a body",
            "no path with `/flags`, `/move`, `/delete`, `/attachments` or `/webhooks`",
            "no host but `api.mail.hostinger.com`",
        ):
            self.assertIn(phrase, joined)
        for path, deny in ((README_MD, "Deny anything else"),
                           (SAFETY_MD, "They should deny anything else")):
            self.assertIn(deny + ", including any `/bin/sh` command: the skill never uses a "
                          "shell.", normalized(read_text(path)))


class ExitCodeTests(unittest.TestCase):
    def test_exit_code_rows_keep_their_guidance(self) -> None:
        rows = _rows()
        self.assertIn("check that the reply is the expected one", rows["0"])
        self.assertIn("For a send, check the outcome", rows["0"])
        self.assertIn("such as a redirect page, is a failure", rows["0"])
        invalid = _row("22, HTTP 400")
        for phrase in ("so a read changed nothing (inferred)", "`error` and `code`",
                       "Hostinger documents no HTTP 400 for a send", "closing paragraph"):
            self.assertIn(phrase, invalid)
        token = _row("22, HTTP 401")
        for phrase in ("`ERR_UNAUTHORIZED`", "a hosting API token (not verified)", "own terminal",
                       "Never ask for the token", "run ME again"):
            self.assertIn(phrase, token)
        forbidden = _row("22, HTTP 403")
        for phrase in ("`ERR_FORBIDDEN`", "Never try another mailbox ID", "is not verified",
                       "never suggest wider permissions or another token"):
            self.assertIn(phrase, forbidden)
        self.assertIn("not proof of deletion", _row("22, HTTP 404"))
        self.assertIn("Never guess another UID or folder", _row("22, HTTP 404"))
        self.assertIn("closing paragraph", _row("22, HTTP 404"))
        self.assertIn("closing paragraph", _row("22, HTTP 409"))
        validation = _row("22, HTTP 422")
        for phrase in ("`ERR_VALIDATION_FAILED`", "`params`", "Nothing changed (inferred)",
                       "After a send, change nothing yourself"):
            self.assertIn(phrase, validation)
        rate_limited = _row("22, HTTP 429")
        for phrase in ("Never retry by yourself", "publishes no numbers or headers",
                       "block this computer's IP address", "closing paragraph"):
            self.assertIn(phrase, rate_limited)
        server = _row("22, HTTP 500")
        for phrase in ("`ERR_INTERNAL_SERVER_ERROR`", "`ERR_UPSTREAM_UNAVAILABLE`",
                       "`ERR_GATEWAY_TIMEOUT`", "Never retry by yourself", "closing paragraph"):
            self.assertIn(phrase, server)
        other = _row("22, any other status")
        self.assertIn("closing paragraph", other)
        self.assertIn("HTTP 207 belongs only to Hostinger's bulk flag changes", other)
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
        for phrase in ("There is no smaller form", "closing paragraph",
                       "stdout may hold the first part of the reply, cut off",
                       "Never use, quote or summarize that output, or treat it as complete.",
                       "After section 8 the message is marked read all the same."):
            self.assertIn(phrase, oversized)
        for code in ("127", "126"):
            self.assertIn("`command -v curl`", _row(code))
            self.assertIn("env: CURL:", _row(code))
        self.assertIn("do not retry", _row("launch failed"))
        self.assertIn("nothing was sent", _row("launch failed"))
        self.assertIn("closing paragraph", _row("deadline exceeded"))
        self.assertIn("partial output", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        self.assertIn("For a send: " + NOTHING_SENT, closing)
        refused, unknown = closing.split("is an unknown outcome", 1)
        self.assertIn(REFUSED + " means that Hostinger refused it before sending anything "
                      "(inferred)", refused)
        self.assertIn("including " + UNKNOWN_RESULTS + ", any other HTTP status, a 4xx without "
                      "Hostinger's error body", unknown)
        self.assertIn("any output after exit code 0", unknown)
        self.assertNotIn("launch failed", unknown)
        self.assertIn("never send it again by yourself, changed or not", refused)
        for code in ("401", "403", "422"):
            self.assertNotIn(code, unknown)
        for phrase in (NO_OTHER_SEND + " in this Run", "Check it by reading only (section 11)"):
            self.assertIn(phrase, unknown)

    def test_failures_and_sending_match_the_reference(self) -> None:
        failures = normalized(section(read_text(SKILL_MD), "## When a command fails"))
        self.assertIn(NOTHING_SENT, failures)
        for phrase in (
            "Exit code 22 means an HTTP error, with Hostinger's error body on stdout.",
            "HTTP 401 (`ERR_UNAUTHORIZED`) means that CONFIG holds no token",
            "HTTP 403 (`ERR_FORBIDDEN`) means that the token may not use that mailbox",
            "HTTP 404 (`ERR_NOT_FOUND`): not found or not visible, not proof that something was "
            "deleted.",
            "HTTP 422 (`ERR_VALIDATION_FAILED`)",
            "HTTP 429: Hostinger's rate limit refused the request",
            "Never retry by yourself; tell the user to wait.",
            "A read may then run again only as a new approved command.",
            "After a send, see Unknown outcome in Sending.",
            "After a send it is an unknown outcome.",
            "do not retry it with options added, removed or changed",
            "never use, quote or summarize it, and never treat it as complete",
            "Run ME again after 403, and after 401 only when the user says that the key file "
            "changed.",
        ):
            self.assertIn(phrase, failures)
        sending = normalized(section(read_text(SKILL_MD), "## Sending"))
        self.assertIn(NOTHING_SENT, sending)
        self.assertIn(REFUSED + " means that Hostinger refused the send before sending anything "
                      "(inferred)", sending)
        self.assertIn(UNKNOWN_RESULTS + ", any other HTTP status, a 4xx without Hostinger's "
                      "error body, any output after exit code 0", sending)
        # 429 and 409 are unknown outcomes after a send, as the reference says; never refusals.
        not_applied = sending.split("**Not applied.**")[1].split("**Unknown outcome.**")[0]
        self.assertNotIn("429", not_applied)
        self.assertNotIn("409", not_applied)
        self.assertNotIn("5xx", not_applied)
        self.assertNotIn("400", not_applied)
        self.assertNotIn("404", not_applied)
        self.assertEqual(sending.count(NEVER_PROBABLY), 1)
        unknown_step = sending.split("**Unknown outcome.**")[1].split(" 11. ")[0]
        for phrase in ("Every other result is an unknown outcome:",
                       ", deadline exceeded or cut-off output"):
            self.assertIn(phrase, unknown_step)
        agents = normalized(read_text(AGENTS_MD))
        self.assertIn("HTTP 401, 403 or 422 with Hostinger's error body means refused", agents)


class MentionTests(unittest.TestCase):
    def test_forbidden_forms_are_named_only_where_they_are_forbidden(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            if path == SKILL_MD:
                text = text.replace(section(text, "## Forbidden"), "")
            self.assertEqual(forbidden_mentions(text), PERMITTED_MENTIONS[path], path.name)

    def test_mention_inventory_is_an_allowlist(self) -> None:
        flagged = (
            "`rm -fr`", "run `subcommand -v` first",
            "add `-v` to see the headers", "then run curl -o out.eml", "`--trace-ascii`",
            "use `-G` to move the query", "use `-X DELETE` explicitly", "set `--url-query` too",
            "add `-H` with the accept type", "use `-g` for the brackets",
            "read docs under /api/v2/mailboxes", "call /api/mail/v1/orders", "the /core/v1 routes",
            "register a `/webhooks` hook", "download from `/attachments/ID`",
            "post to `/feedback`", "mark it with `/flags`", "`/move` it to Trash",
            "`/delete` the rest", "`/regenerate-secret` it", "open https://developers.hostinger.com",
            "use mcp.mail.hostinger.com instead", "log in at hpanel.hostinger.com",
            "read it on mail.hostinger.com", "open file:///etc/passwd",
            "send it to http://api.mail.hostinger.com/api/v1/me", "`--json @body.json`",
            "`-H @headers.txt`", "`-K @other.curl`", "add `bcc`", "send `html`",
            "add `attachments`", "set `displayName`", "use `forwardOf`", "search `flags`",
            "add `addFlags`", "set `targetFolder`", "pass `uids`", "use `header`",
            "`--location-trusted`", "`--retry 3`", "use `--request DELETE`", "`-I`",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`-q` `--proto` `=https` `--proto-redir` `--max-redirs` `-sS` `--fail-with-body`",
            "`--max-time` `--max-filesize` `-K` `--json`",
            "run `command -v curl` and `curl --version`, then `read -rs HM_TOKEN`",
            "the folder shows `drwx------` and the file `-rw-------`",
            "`https://api.mail.hostinger.com/api/v1/` and `mailboxes/AC1/folders?page=1`",
            "`sort=-uid`, `perPage`, `page`, `inReplyTo`, `uid`, `folder`, `to`, `cc`, `text`",
            "`since`, `before`, `from`, `subject`, `unseen`, `messageId`, `sizeBytes`",
            "e-mail, read-only, non-ASCII, `ERR_UNAUTHORIZED`, `/send`, `/source`, `/text`",
            "`/me`, `/search`, `/quota`, `/messages`, INBOX.Sent, api.mail.hostinger.com",
            "```sh\ncurl -v -H x https://developers.hostinger.com/api/v2/x\n```\n",
            "the TEXT read marks the message read",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)

    def test_user_lines_are_the_documented_setup_only(self) -> None:
        self.assertEqual(set(sh_lines(SETUP_MD)), set(USER_TERMINAL_LINES))
        self.assertEqual(set(sh_lines(README_MD)), USER_TERMINAL_LINES | INSTALL_LINES)
        for path in DOCUMENTS:
            if path not in (SETUP_MD, README_MD):
                self.assertFalse(set(sh_lines(path)) & USER_TERMINAL_LINES,
                                 f"{path.name} repeats setup lines")
        for path in (SETUP_MD, README_MD):
            for line in sh_lines(path):
                self.assertNotRegex(
                    line.replace("command -v", "command").replace("read -rs", "read"),
                    r"(^| )-[kvoLdFGXHI]( |$)|--insecure|--trace|--data|HOSTINGER_MAIL_API_TOKEN"
                    r"|HOSTINGER_API_TOKEN|\becho\b|\bexport HM|\bsudo\b|\bcat\b|history"
                    r"|Bearer [^%]|hapi|api_url|developers\.hostinger|mcp\.mail",
                    (path.name, line),
                )


class FenceTests(unittest.TestCase):
    def test_fenced_blocks_use_only_the_languages_each_document_needs(self) -> None:
        # forbidden_mentions() skips fence bodies, so every fence must be one the tests pin.
        languages = {
            SKILL_MD: ({"json", "text"}, {"json": 2, "text": 3}),
            COMMANDS_MD: ({"json"}, {}),
            SAFETY_MD: (set(), {}),
            SETUP_MD: ({"sh", "text"}, {"text": 1}),
            README_MD: ({"sh", "text"}, {"text": 2}),
            AGENTS_MD: ({"sh"}, {"sh": 1}),
        }
        for path, (allowed, counts) in languages.items():
            text = read_text(path)
            found = fence_languages(text)
            self.assertEqual(fence_markers(text), 2 * len(found), path.name)
            self.assertLessEqual(set(found), allowed, path.name)
            self.assertNotIn("", found, path.name)
            for language, count in counts.items():
                self.assertEqual(found.count(language), count, (path.name, language))
        example, message = fenced_blocks(read_text(README_MD), "text")
        self.assertTrue(example.startswith("/usr/bin/env ") and example.count("\n") == 1)
        self.assertEqual([message], fenced_blocks(read_text(SETUP_MD), "text"))
        self.assertTrue(message.startswith("Hostinger Mail setup\n"))

    def test_fence_checks_catch_unpinned_blocks(self) -> None:
        # Fences the parser cannot read, or that are never closed, leave markers unpaired.
        for text in ("```Sh\ncurl -v x\n```\n", "```sh title\ncurl -v x\n```\n",
                     "```sh\ncurl -v x\n"):
            self.assertNotEqual(fence_markers(text), 2 * len(fence_languages(text)), text)
        # Fences it reads carry a language that the per-document allowlist then checks.
        self.assertEqual(fence_languages("```bash\ncurl -v x\n```\n"), ["bash"])
        self.assertEqual(fence_languages("```\ncurl -v x\n```\n"), [""])


if __name__ == "__main__":
    unittest.main()
