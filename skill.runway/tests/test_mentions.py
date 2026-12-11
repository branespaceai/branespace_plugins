"""The approval checklist, the exit codes, the fenced blocks and every place a document names a
forbidden curl option, route, host, model or body key."""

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
    VERSION_HEADER,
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
    NO_OTHER_GENERATION,
    NOTHING_SENT,
    REFUSED,
    UNKNOWN_RESULTS,
)

# The approval checklist's "nothing else" item, stated the same way in README.md and safety.md.
_CHECKLIST_MENTIONS = Counter(
    {
        "-d": 1, "--data-binary": 1, "-F": 1, "-T": 1, "-o": 1, "-O": 1, "-v": 1, "--trace": 1,
        "-D": 1, "-i": 1, "-w": 1, "-L": 1, "-k": 1, "-x": 1, "-G": 1, "-g": 1, "--url": 1,
        "--variable": 1, "--retry": 1, "--next": 1, "/uploads": 1, "`contentModeration`": 1,
    }
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden curl
# option, route, host, scheme, model or body key. Each one is a prohibition, an approval check
# or a setup step. Adding a mention anywhere else, for example "add `-v` to see the headers",
# fails the suite.
PERMITTED_MENTIONS = {
    SKILL_MD: Counter(),
    # The TLS row of the exit codes.
    COMMANDS_MD: Counter({"-k": 1, "--insecure": 1, "--cacert": 1}),
    SAFETY_MD: _CHECKLIST_MENTIONS,
    # The developer portal, where the user creates the project and the key.
    SETUP_MD: Counter({"dev.runway.com": 1}),
    README_MD: _CHECKLIST_MENTIONS + Counter({"dev.runway.com": 1}),
    # The rejected hosted MCP server, the default of never `contentModeration`, and No credential
    # handling: never `-v` or `--trace`.
    AGENTS_MD: Counter({"mcp.runwayml.com": 1, "`contentModeration`": 1, "-v": 1, "--trace": 1}),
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
        self.assertEqual(len(readme), 8)
        joined = " ".join(readme)
        for argument in (*PREFIX[1:15], *PREFIX[16:]):
            self.assertIn(f"`{argument}`", joined)
        for phrase in (
            "the executable is `/usr/bin/env` and the first argument is the curl path from the "
            "setup message",
            "the next seventeen arguments are exactly",
            "the key file from the setup message, `-H` and `X-Runway-Version: 2024-11-06`, in that "
            "order and each once, with `-q` first",
            "the key file is your home folder, such as `/Users/alice`, followed directly by "
            "`/.config/brane-runway/runway.curl`",
            "the last argument is the only URL, and it is one of the URLs in SKILL.md's Allowed "
            "requests character for character, from `https://api.dev.runwayml.com/v1/` to its end",
            "`organization`, `organization/usage`, `text_to_image`, `text_to_video`, "
            "`image_to_video`, or `tasks/` and a task ID from an earlier reply, 36 characters of "
            "lower-case hexadecimal digits and hyphens",
            "nothing follows it, and there is no `[`, `]`, `{` or `}`",
            "a read of `organization` or of a task has nothing between "
            "`X-Runway-Version: 2024-11-06` and the URL",
            "the usage read has exactly `--json` and `{}` there",
            "a generation has exactly `--json` and one body there",
            "a cancel has exactly `-X` and `DELETE` there, its URL is a task's, and you approve it "
            "only for a task you asked to cancel, right after you approved a read of that same "
            "task in the same Run and never twice in one Run, knowing that a task that finishes "
            "first is deleted with its output",
            "a generation's body starts with `{\"model\":\"`",
            "has no spaces outside strings and no three spaces or three `\\n` in a row inside them",
            "with `seed` only at the end and only if you asked for one",
            "has no `\"` inside the prompt, which therefore ends at the first `\"` after "
            "`\"promptText\":\"`",
            "a generation is the only one in its Run and comes right after a read of "
            "`organization` in that Run: one generation per agreement, and never a repeat of one "
            "whose outcome was unclear",
            "until you have checked the developer portal's Request History and asked for it again",
            "such as after a timeout, a server error or a turn that ended without a reported "
            "result",
            "are exactly the ones you agreed to in the conversation, at the cost the review stated",
            "no second `-K`, no other `-H`, no `-X` but `DELETE` on a task URL",
            "no `@` before a file name",
            "no `NAME=value` before the curl path",
            "no `contentModeration` or any other key in a body",
            "no path with `/uploads` or any other route",
            "no host but `api.dev.runwayml.com`",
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
        self.assertIn("For a generation or a cancel, check the outcome", rows["0"])
        self.assertIn("such as a redirect page, is a failure", rows["0"])
        invalid = _row("22, HTTP 400")
        for phrase in ("No task was created (inferred)", "`issues`", "`reason`",
                       "never open `docUrl`", "never rephrase a prompt to get around a `SAFETY.` "
                       "reason", "with the user's agreement to the change", "closing paragraph"):
            self.assertIn(phrase, invalid)
        key = _row("22, HTTP 401")
        for phrase in ("wrong, disabled, or of a suspended account", "own terminal",
                       "Never ask for the key", "run ORG again"):
            self.assertIn(phrase, key)
        forbidden = _row("22, HTTP 403")
        for phrase in ("Runway documents no 403", "Never suggest another key or wider access",
                       "closing paragraph"):
            self.assertIn(phrase, forbidden)
        missing_task = _row("22, HTTP 404")
        for phrase in ("cancelled or deleted", "Never guess another task ID",
                       "not proof that a generation never ran", "closing paragraph"):
            self.assertIn(phrase, missing_task)
        self.assertIn("closing paragraph", _row("22, HTTP 405"))
        limited = _row("22, HTTP 429")
        for phrase in ("daily limit", "rolling 24 hours", "Never retry by yourself",
                       "closing paragraph"):
            self.assertIn(phrase, limited)
        server = _row("22, HTTP 500")
        for phrase in ("shedding load (502, 503)", "overloaded (504)", "Never retry by yourself",
                       "closing paragraph"):
            self.assertIn(phrase, server)
        other = _row("22, any other status")
        self.assertIn("closing paragraph", other)
        self.assertIn("balance does not cover is not documented (not verified)", other)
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
                       "Never use, quote or summarize that output, or treat it as complete."):
            self.assertIn(phrase, oversized)
        for code in ("127", "126"):
            self.assertIn("`command -v curl`", _row(code))
            self.assertIn("env: CURL:", _row(code))
        self.assertIn("do not retry", _row("launch failed"))
        self.assertIn("nothing was sent", _row("launch failed"))
        self.assertIn("closing paragraph", _row("deadline exceeded"))
        self.assertIn("partial output", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        generation, cancel = closing.split("For a cancel:", 1)
        self.assertIn("For a generation: " + NOTHING_SENT, generation)
        refused, unknown = generation.split("is an unknown outcome", 1)
        self.assertIn(REFUSED + " means that Runway refused it and created no task (inferred)",
                      refused)
        self.assertIn("including " + UNKNOWN_RESULTS + ", any other HTTP status, a 4xx without "
                      "Runway's error body", unknown)
        self.assertIn("a reply without an `id`", unknown)
        self.assertNotIn("launch failed", unknown)
        for code in ("400", "401", "403", "429"):
            self.assertNotIn(code, unknown)
        for phrase in (NO_OTHER_GENERATION + " in this Run", "Follow section 8"):
            self.assertIn(phrase, unknown)
        self.assertIn("HTTP 400, 401, 403, 404 or 429 with Runway's error body means that Runway "
                      "cancelled and deleted nothing (inferred)", cancel)
        self.assertIn("never send the cancel again by yourself", cancel)

    def test_failures_and_generating_match_the_reference(self) -> None:
        failures = normalized(section(read_text(SKILL_MD), "## When a command fails"))
        self.assertIn(NOTHING_SENT, failures)
        for phrase in (
            "Exit code 22 means an HTTP error, with Runway's error body on stdout.",
            "HTTP 401: CONFIG holds no key, or a key that Runway does not accept",
            "HTTP 403: refused, which Runway does not document.",
            "HTTP 404: not found, not proof that a generation never ran.",
            "Never retry by yourself; tell the user to wait.",
            "A read may then run again only as a new approved command.",
            "After a generation or a cancel it is an unknown outcome.",
            "do not retry it with options added, removed or changed",
            "never use, quote or summarize it, and never treat it as complete",
        ):
            self.assertIn(phrase, failures)
        generating = normalized(section(read_text(SKILL_MD), "## Generating"))
        self.assertIn(NOTHING_SENT, generating)
        self.assertIn(REFUSED + " means that Runway refused the generation and created no task "
                      "(inferred)", generating)
        self.assertIn(UNKNOWN_RESULTS + ", any other HTTP status, a 4xx without Runway's error "
                      "body, a reply without an `id`, deadline exceeded or cut-off output",
                      generating)
        # 404, 405, 409 and 5xx are unknown outcomes after a generation; never refusals.
        not_applied = generating.split("**Not applied.**")[1].split("**Unknown outcome.**")[0]
        for code in ("404", "405", "409", "5xx", "500"):
            self.assertNotIn(code, not_applied)
        cancelling = normalized(section(read_text(SKILL_MD), "## Cancelling"))
        self.assertIn(NOTHING_SENT, cancelling)
        self.assertIn("HTTP 400, 401, 403, 404 or 429 with Runway's error body means that Runway "
                      "cancelled and deleted nothing (inferred)", cancelling)
        agents = normalized(read_text(AGENTS_MD))
        self.assertIn("HTTP 400, 401, 403 or 429 with Runway's error body means refused", agents)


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
            "add `-v` to see the headers", "then run curl -o out.mp4", "`--trace-ascii`",
            "use `-G` to move the query", "set `--url-query` too", "use `-g` for the brackets",
            "use `-L` to follow the link", "`--location-trusted`", "`--retry 3`", "`-I`",
            "read docs under /v2/tasks", "upload it with /v1/uploads", "the /uploads route",
            "try /v1/video_to_video", "call /v1/generate/video", "set up /v1/routers",
            "list /v1/voices", "start /v1/realtime_sessions", "read /v1/organization/webapp/usage",
            "use mcp.runwayml.com instead", "open dev.runwayml.com", "the portal at dev.runway.com",
            "fetch https://dnznrvs05pmza.cloudfront.net/output.mp4", "use api.runwayml.com",
            "open file:///etc/passwd", "send it to http://api.dev.runwayml.com/v1/organization",
            "a runway://upload/abc link", "a data:image/png;base64 link", "`--json @body.json`",
            "`-H @headers.txt`", "`-K @other.curl`", "set `contentModeration`",
            "add `outputFormat`", "use `negativePrompt`", "set `publicFigureThreshold`",
            "use `proresProfile`", "use `gen3a_turbo`", "try `aleph2`", "switch to `veo3`",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`-q` `--proto` `=https` `--proto-redir` `--max-redirs` `-sS` `--fail-with-body`",
            "`--max-time` `--max-filesize` `-K` `-H` `--json` `-X` `DELETE`",
            "run `command -v curl` and `curl --version`, then `read -rs RW_KEY`",
            "the folder shows `drwx------` and the file `-rw-------`",
            "`https://api.dev.runwayml.com/v1/` and `tasks/TASK_ID`, `X-Runway-Version`",
            "`organization`, `organization/usage`, `text_to_image`, `text_to_video`",
            "`image_to_video`, `gen4_image`, `gen4_image_turbo`, `gen4.5`, `gen4_turbo`",
            "`veo3.1`, `veo3.1_fast`, `promptText`, `promptImage`, `referenceImages`, `seed`",
            "`ratio`, `duration`, `audio`, `uri`, `tag`, `position`, `estimatedCost`, `cost`",
            "text-to-video, image-to-video, read-only, 2-second, non-ASCII, `SAFETY.INPUT`",
            "```sh\ncurl -v -H x https://mcp.runwayml.com/v2/uploads\n```\n",
            "a cancel deletes a finished task with its output",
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
                checked = line.replace("command -v", "command").replace("read -rs", "read")
                # The check line's version header is the only `-H` a user line holds.
                checked = checked.replace(f"-H '{VERSION_HEADER}'", "")
                self.assertNotRegex(
                    checked,
                    r"(^| )-[kvoLdFGXHI]( |$)|--insecure|--trace|--data|--json|RUNWAYML_API_SECRET"
                    r"|\becho\b|\bexport RW|\bsudo\b|\bcat\b|history|Bearer [^%]|mcp\.runwayml"
                    r"|text_to_image|text_to_video|image_to_video|DELETE",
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
        self.assertTrue(message.startswith("Runway setup\n"))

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
