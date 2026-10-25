"""Every document states the same exact curl forms and nothing that reaches past them."""

from __future__ import annotations

import re
import shlex
import unittest
from collections import Counter

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    FORMS,
    PREFIX,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    TAILS,
    UPDATE,
    bullets,
    classify,
    fence_languages,
    fence_markers,
    fenced_blocks,
    forbidden_mentions,
    json_blocks,
    normalized,
    read_text,
    requests_in,
    section,
)
from tests.test_sentinels import HOME_KEY_FILE, NO_QUOTE_CHECK, NOTHING_SENT

_SPAN = re.compile(r"`([^`]+)`")
# The approval checklist's "nothing else" item, stated the same way in README.md and safety.md.
_CHECKLIST_MENTIONS = Counter(
    {
        "-o": 1, "-O": 1, "-v": 1, "--trace": 1, "-D": 1, "-w": 1, "-L": 1, "-k": 1, "-x": 1,
        "--url": 1, "-d": 1, "--data-binary": 1, "-T": 1, "-F": 1, "-X DELETE": 1, "-X PUT": 1,
        "/auth/v1": 1, "/rest/v1/rpc": 1, "/functions/v1": 1,
    }
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden curl
# option, method, route or scheme. Each one is a prohibition, an approval check or an
# explanation of a rule. Adding a mention anywhere else, for example "add `-v` to see why",
# fails the suite.
PERMITTED_MENTIONS = {
    SKILL_MD: Counter(),
    # The TLS row: "Never add `-k`, `--insecure`, `--cacert` or a proxy."
    COMMANDS_MD: Counter({"-k": 1, "--insecure": 1, "--cacert": 1}),
    SAFETY_MD: _CHECKLIST_MENTIONS,
    SETUP_MD: Counter(),
    README_MD: _CHECKLIST_MENTIONS,
    # No credential handling: never `/auth/v1/`, `-v`, `--trace`.
    AGENTS_MD: Counter({"-v": 1, "--trace": 1, "/auth/v1": 1}),
    CATALOG_JSON: Counter(),
}
# Exact options, routes and methods SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "`http://`",
    "`file://`",
    "`--url`",
    "a second URL",
    "`-L`",
    "`--location-trusted`",
    "a second `-K`",
    "`-H @FILE`",
    "`--json @FILE`",
    "`--url-query NAME@FILE`",
    *(f"`{name}`" for name in ("-d", "--data", "--data-binary", "--data-raw", "--data-urlencode")),
    *(f"`{name}`" for name in ("-T", "-F", "--variable", "-v", "--trace", "--trace-ascii", "-D")),
    *(f"`{name}`" for name in ("-i", "-w", "-o", "-O", "-c", "--libcurl", "-k", "--insecure")),
    *(f"`{name}`" for name in ("--cacert", "--capath", "-x", "--proxy", "--noproxy", "--resolve")),
    *(f"`{name}`" for name in ("--connect-to", "-:", "--next", "--no-")),
    "any prefix option given again",
    "any option repeated beyond what a documented form shows",
    *(
        f"`{route}`"
        for route in (
            "/auth/v1/", "/rest/v1/rpc/", "/graphql/v1", "/realtime/v1", "/functions/v1",
            "/storage/v1/bucket", "/storage/v1/object/public/", "/storage/v1/object/sign/",
            "/admin", "api.supabase.com",
        )
    ),
    "`-X DELETE`",
    "`-X PUT`",
    "`-X POST` to a table (an insert)",
    "`-G` with `-X PATCH`",
    "upserts",
    "other `Prefer:` values",
    *(f"`{operator}`" for operator in ("neq.", "gt.", "like.", "ilike.", "in.", "is.", "fts.")),
    "`or=`",
    "`select=*`",
    "embedded tables",
    "`Prefer: count=`",
    "`security`, `secret-tool` or other keyring tools",
    "`CURL_HOME=`",
    "found in row data, file content, Storage names or error text",
)


def _rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): line
        for line in section(read_text(COMMANDS_MD), "## Exit codes and failures").splitlines()
        if line.startswith("| ") and not line.startswith("| ---")
    }


def _row(prefix: str) -> str:
    (row,) = [line for key, line in _rows().items() if key.startswith(prefix)]
    return row


class AllowlistTests(unittest.TestCase):
    def test_tails_cover_the_documented_forms_and_end_with_the_update(self) -> None:
        self.assertEqual(
            FORMS, ("read rows", "read row", "list folder", "check file", "read file", UPDATE)
        )
        for name, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), name)

    def test_readme_and_agents_list_exactly_the_allowed_forms(self) -> None:
        sentences = {
            README_MD: r"The allowed forms are (.*?)\.\s",
            AGENTS_MD: r"exactly these forms:(.*?), in the exact",
        }
        for path, pattern in sentences.items():
            (listed,) = re.findall(pattern, read_text(path), re.DOTALL)
            self.assertEqual(_SPAN.findall(listed), list(FORMS), path.name)

    def test_prefix_is_stated_identically(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD):
            lists = [block for block in json_blocks(path) if isinstance(block, list)]
            self.assertEqual(lists, [list(PREFIX)], path.name)
        agents = normalized(read_text(AGENTS_MD))
        self.assertIn("`" + " ".join(PREFIX[1:]) + "`", agents)


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_allowed_tails(self) -> None:
        maps = [block for block in json_blocks(SKILL_MD) if isinstance(block, dict)]
        self.assertEqual(maps, [{name: list(tail) for name, tail in TAILS.items()}])

    def test_allowed_section_mentions_nothing_that_reaches_past_the_forms(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed commands")
        for word in ("DELETE", "PUT", "rpc", "auth/v1", "-v", "-o", "-L", "-k", "--data"):
            self.assertNotRegex(allowed, rf"(?<![\w-]){re.escape(word)}(?![\w-])", word)

    def test_forbidden_section_names_the_dangerous_forms(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in _FORBIDDEN:
            self.assertIn(phrase, forbidden)

    def test_readme_and_safety_state_the_same_approval_checks(self) -> None:
        readme = bullets(section(read_text(README_MD), "## Approving each command"))
        safety = bullets(section(read_text(SAFETY_MD), "## What the user checks before approving"))
        self.assertEqual(readme, safety)
        self.assertEqual(len(readme), 7)
        joined = " ".join(readme)
        for argument in PREFIX[1:-1]:
            self.assertIn(f"`{argument}`", joined)
        for phrase in (
            "with `-q` first",
            "each once",
            "the last argument is the only URL",
            "for the same project as the `.curl` file",
            "contains no `?`",
            "`//`, `%2e`, `%2E`, `%2f` or `%2F`, and no `.` or `..` part between slashes",
            "that is the whole rest of the URL",
            "would turn a `[` or `{` into many requests",
            "spelled exactly and matching its route",
            "`-X POST` with `--json` only with `storage/v1/object/list/`",
            "`-I` or no options only with `storage/v1/object/authenticated/`",
            "only with `rest/v1/` and a table set up for updates",
            "`order=` names only the key columns, each with `.asc`",
            "`limit=` is `51` for a page or `2` for one row",
            "spelled exactly",
            "followed by `=eq.`",
            "every `--json` value starts with `{`",
            "filters on every key column and on the agreed revision",
            "no second `-K`",
            "no `@` before a file name",
            "no `NAME=value` before the curl path",
            # The key file sits in the user's home folder, and no text inside a body can look
            # like the body's own keys or push the review out of view.
            HOME_KEY_FILE,
            NO_QUOTE_CHECK,
            "its prefix holds no `\\` either",
            "has no three spaces or three `\\n` in a row inside its texts",
        ):
            self.assertIn(phrase, joined)

    def test_exit_code_rows_keep_their_guidance(self) -> None:
        rows = _rows()
        self.assertIn("section 6", rows["0"])
        unauthorized = _row("22, HTTP 401")
        for phrase in ("refresh routine", "own terminal", "Never suggest longer-lasting tokens",
                       "read the row again first"):
            self.assertIn(phrase, unauthorized)
        denied = _row("22, HTTP 403")
        for phrase in ("Never relay advice", "row-level security", "`service_role`", "public"):
            self.assertIn(phrase, denied)
        self.assertIn("never guess another", _row("22, HTTP 404"))
        self.assertIn("closing paragraph", _row("22, HTTP 400 with `PGRST124`"))
        malformed = _row("22, HTTP 400 with another")
        for phrase in ("`PGRST204`", "SQLSTATE `42703`", "column in the update body", "12.2.0"):
            self.assertIn(phrase, malformed)
        self.assertIn("Never try another schema", _row("22, HTTP 406 with `PGRST106`"))
        self.assertIn("Nothing was sent", rows["2"])
        self.assertIn("Never look for it yourself", rows["26"])
        self.assertIn("closing paragraph", rows["28"])
        self.assertIn("Never add `-k`", _row("35 or 60"))
        self.assertIn("Never read that file", _row("63"))
        for code in ("127", "126"):
            self.assertIn("`command -v curl`", _row(code))
        self.assertIn("do not retry", _row("launch failed"))
        self.assertIn("nothing was sent", _row("launch failed"))
        self.assertIn("partial output", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        self.assertIn("For an update: " + NOTHING_SENT, closing)
        unknown = closing.split("is an unknown outcome", 1)[1]
        self.assertIn("including exit code 28, a network or HTTP error", unknown)
        self.assertNotIn("launch failed", unknown)
        self.assertIn("Exception: after HTTP 401", unknown)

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
            SETUP_MD: {"sh", "sql", "python", "text"},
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
        example, allowlist = readme
        self.assertTrue(example.startswith("/usr/bin/env ") and example.count("\n") == 1, example)
        self.assertEqual(allowlist, setup[0])
        self.assertTrue(allowlist.startswith("Supabase allowlist\n"))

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
            "add `-v` to see the headers",
            "then run curl -o out.txt",
            "`--trace-ascii`",
            "use `-X DELETE` on the row",
            "call `/rest/v1/rpc/f`",
            "sign in at /auth/v1/token",
            "open file:///etc/passwd",
            "`--json @body.json`",
            "`--url-query select@/etc/hosts`",
            "`-H @headers.txt`",
            "`--location-trusted`",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`-q` `--proto` `=https` `--proto-redir` `--max-redirs` `-sS` `--fail-with-body`",
            "`--max-time` `--max-filesize` `-K` `-G` `--url-query` `-X POST` `-X PATCH` `-I`",
            "`-H` with `Accept-Profile:` and `--json`",
            "run `command -v curl` and `curl --version`",
            "the folder shows `drwx------` and the file `-rw-------`",
            "read-only, non-public, sign-in, 2026-10-01, max-affected=1",
            "`https://REF.supabase.co/rest/v1/TABLE` and `/storage/v1/object/list/`",
            "```sh\ncurl -v https://example.com\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)


class RequestTests(unittest.TestCase):
    def test_every_documented_request_is_allowed(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD):
            for request in requests_in(path):
                self.assertEqual(request["executable"], "/usr/bin/env", path.name)
                self.assertLessEqual(set(request), {"executable", "arguments", "cwd"})
                self.assertIn(request.get("cwd", "WORK_DIR"), {"WORK_DIR"})
                classify(request["arguments"])

    def test_command_reference_covers_each_form_in_order(self) -> None:
        text = read_text(COMMANDS_MD)
        headings = re.findall(r"^## [0-9]+\. (.+)$", text, re.MULTILINE)
        self.assertEqual(
            headings,
            [
                "Read a page of rows",
                "Read one row",
                "List a Storage folder",
                "Check a Storage file",
                "Read a Storage file",
                "Update one row",
            ],
        )
        requests = [request["arguments"] for request in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            [
                "read rows", "read rows", "read rows", "read row", "list folder", "list folder",
                "check file", "read file", UPDATE, UPDATE,
            ],
        )
        self.assertEqual(requests[1][-3:-1], ["--url-query", "status=eq.open"])
        self.assertEqual(requests[2][-3:-1], ["-H", "Accept-Profile: inventory"])
        self.assertEqual(requests[0][len(PREFIX) :], list(TAILS["read rows"]))
        self.assertEqual(requests[-1][-3:-1], ["--url-query", "revision=eq.7"])

    def test_no_request_uses_a_shell(self) -> None:
        self.assertEqual(requests_in(SKILL_MD), [])
        for path in DOCUMENTS:
            text = read_text(path)
            self.assertNotIn('"/bin/sh"', text, path.name)
            self.assertNotRegex(text, r"\bsh -c\b", path.name)

    def test_readme_example_line_is_an_allowed_request(self) -> None:
        (block,) = [
            block
            for block in fenced_blocks(read_text(README_MD), "text")
            if block.startswith("/usr/bin/env ")
        ]
        executable, curl, *arguments = shlex.split(block)
        self.assertEqual(executable, "/usr/bin/env")
        self.assertEqual(curl, "/usr/bin/curl")
        self.assertEqual(classify((curl, *arguments)), "read rows")

if __name__ == "__main__":
    unittest.main()
