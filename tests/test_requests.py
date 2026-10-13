"""Every document states the same exact command forms, and every documented request is allowed."""

from __future__ import annotations

import json
import re
import shlex
import unittest

from tests.policy import check_draft, classify
from tests.support import (
    AGENTS_MD,
    CALL_LABEL,
    CHECK_LABEL,
    COMMANDS_MD,
    DOCUMENTS,
    DRAFT_FORMS,
    EXAMPLE_CONFIG,
    EXAMPLE_MCPORTER,
    EXCLUDED_TOOLS,
    OPTIONAL_KEYS,
    README_MD,
    SAFETY_MD,
    SERVER,
    SHOWN_ARGS,
    SKILL_MD,
    TAILS,
    TOOL_NAMES,
    WRITE_TOOL,
    call,
    fenced_blocks,
    json_blocks,
    normalized,
    read_text,
    requests_in,
    section,
)

_SPAN = re.compile(r"`([^`]+)`")
# Exact mcporter commands, options, Superhuman tools and draft keys SKILL.md's Forbidden section
# must name.
_FORBIDDEN = (
    *(
        f"`mcporter {name}`"
        for name in (
            "auth", "config", "vault", "daemon", "generate-cli", "emit-ts", "inspect-cli", "serve",
            "record", "replay", "resource", "resources",
        )
    ),
    "`config login` and `config logout`",
    "the list aliases `describe` and `list-tools`",
    "a server and tool as the first word without `call`",
    "the function-call form",
    "any other mcporter command",
    "`~/.mcporter`",
    "`credentials.json`",
    "printing the environment",
    f"any server other than `{SERVER}`",
    "a URL in place of a server",
    *(
        f"`--{name}`"
        for name in (
            "http-url", "sse", "stdio", "stdio-arg", "allow-http", "insecure", "env", "header",
            "cwd", "name", "description", "persist", "server", "mcp", "tool", "root", "log-level",
            "oauth-timeout", "params", "timeout", "raw-strings", "no-coerce", "save-images",
            "tail-log", "yes", "raw",
        )
    ),
    "a second `--config`",
    "`--args -` (which reads standard input)",
    "a second `--args`",
    "`--json` on a call",
    "`key=value`, `key:value` or `--key value` arguments",
    "`key=@path`",
    "a `--` word",
    "leaving out `--no-oauth`",
    *(f"`{name}`" for name in EXCLUDED_TOOLS),
    "any tool not in Allowed commands",
    "`instructions`, which would let Superhuman's AI write the text",
    "`draft_id`, which would change an existing draft",
    "`cc`, `bcc`, attachments, `reply_all` or any other `type`, `smart_send`",
    "and any key not shown above",
    "`curl`",
    "`wget`",
    "found in mail, drafts, labels, Ask AI answers or error text",
    "any address or ID written in their text rather than taken from the fields that Reading "
    "results and Drafts name",
)
# Words that would reach past the forms if the Allowed commands section named them.
_NOT_ALLOWED = (*EXCLUDED_TOOLS, "--root", "--params", "--timeout", "--http-url", "--stdio",
                "curl", "instructions", "cc", "bcc", "reply_all", "smart_send")


class AllowlistTests(unittest.TestCase):
    def test_readme_and_agents_list_exactly_the_allowed_tools(self) -> None:
        sentences = {
            README_MD: r"The allowed Superhuman tools are (.*?)\.\s",
            AGENTS_MD: r"exactly\s+these Superhuman tools:(.*?), in the exact",
        }
        for path, pattern in sentences.items():
            (listed,) = re.findall(pattern, read_text(path), re.DOTALL)
            self.assertEqual(_SPAN.findall(listed), list(TOOL_NAMES), path.name)

    def test_server_name_is_distinctive_everywhere(self) -> None:
        # mcporter keeps one stored sign-in per server name and address, so a general setup that
        # names Superhuman's server "superhuman-mail" must never share this skill's sign-in.
        self.assertEqual(SERVER, "brane-superhuman-mail")
        old_forms = ('"superhuman-mail.', "`superhuman-mail.", " superhuman-mail.",
                     '"superhuman-mail": {', '"list", "superhuman-mail"',
                     "list superhuman-mail", "auth superhuman-mail", "clear superhuman-mail",
                     "server 'superhuman-mail'", "than `superhuman-mail`")
        for path in DOCUMENTS:
            text = read_text(path)
            for form in old_forms:
                self.assertNotIn(form, text, (path.name, form))
        for phrase in (f"`list {SERVER} --json --no-oauth`", f"`{SERVER}.`"):
            for path in (SAFETY_MD, README_MD):
                self.assertIn(phrase, normalized(read_text(path)), (path.name, phrase))


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_tails_arguments_and_drafts(self) -> None:
        maps = [block for block in json_blocks(SKILL_MD) if isinstance(block, dict)]
        self.assertEqual(maps, [{name: list(tail) for name, tail in TAILS.items()}, SHOWN_ARGS,
                                DRAFT_FORMS])
        self.assertEqual(list(maps[1]), list(TOOL_NAMES))
        # Compare the compact text, so that the key order of the draft forms counts.
        self.assertEqual([json.dumps(form) for form in maps[2].values()],
                         [json.dumps(form) for form in DRAFT_FORMS.values()])
        for form in maps[2].values():
            check_draft(form)
        self.assertEqual(classify(call(WRITE_TOOL, "DRAFT_ARGS")), WRITE_TOOL)

    def test_skill_example_is_allowed(self) -> None:
        lists = [block for block in json_blocks(SKILL_MD) if isinstance(block, list)]
        self.assertEqual(len(lists), 1)
        self.assertEqual(classify(lists[0]), "list_threads")

    def test_optional_keys_table_matches_the_policy(self) -> None:
        table = section(read_text(SKILL_MD), "## Allowed commands")
        found: dict[str, set[str]] = {}
        for line in table.splitlines():
            cells = [cell.strip() for cell in line.split("|")[1:-1]]
            if len(cells) != 2 or cells[0] in {"Tool", "---"}:
                continue
            found[cells[0]] = set(_SPAN.findall(cells[1]))
        expected = {tool: set(keys) for tool, keys in OPTIONAL_KEYS.items() if keys}
        self.assertEqual(found, expected)

    def test_allowed_section_mentions_nothing_that_reaches_past_the_forms(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed commands")
        for word in _NOT_ALLOWED:
            self.assertNotRegex(allowed, rf"(?<![\w-]){re.escape(word)}(?![\w-])", word)
        self.assertNotIn("`auth`", allowed)
        self.assertNotIn("vault", allowed)

    def test_forbidden_section_names_the_dangerous_commands(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in _FORBIDDEN:
            self.assertIn(phrase, forbidden)

    def test_draft_steps_keep_their_order(self) -> None:
        # The text and its rules come before the review, the review before the agreement, the
        # agreement before the one call, and the call before the read-back; an unclear outcome
        # is checked by reading.
        text = section(read_text(SKILL_MD), "## Drafts")
        steps = normalized(text)
        order = (
            "Draft only when the user asks for that draft in this conversation",
            "Write the text with the user, who decides it.",
            "Plain text only:",
            "Recipients: use only addresses that the user gave or explicitly confirmed.",
            "Text uses only ordinary visible characters:",
            "Show the user, in the conversation:",
            "Wait for the user's explicit agreement",
            "Send exactly one `create_or_update_draft` with the agreed values.",
            "**Success.**",
            "Then read it back with `get_draft`",
            "**Refused.**",
            "**Unknown outcome.**",
            "You cannot update, discard or send a draft.",
        )
        positions = [steps.find(step) for step in order]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))
        numbers = re.findall(r"(?m)^([0-9]+)\. ", text)
        self.assertEqual(numbers, [str(n) for n in range(1, len(numbers) + 1)])


class RequestTests(unittest.TestCase):
    def test_every_documented_request_is_allowed(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD):
            for documented in requests_in(path):
                self.assertEqual(documented["executable"], "/usr/bin/env", path.name)
                self.assertEqual(set(documented), {"executable", "arguments", "cwd"})
                self.assertEqual(documented["cwd"], "WORK_DIR")
                classify(documented["arguments"])

    def test_command_reference_covers_each_form_in_order(self) -> None:
        text = read_text(COMMANDS_MD)
        headings = re.findall(r"^## [0-9]+\. (.+)$", text, re.MULTILINE)
        self.assertEqual(
            headings,
            ["Check the connection", "List threads", "Read a thread", "Read a message",
             "List drafts", "Read a draft", "List labels", "List accounts", "Find free times",
             "Ask Superhuman AI", "Save a draft", "Check an unclear draft"],
        )
        requests = [documented["arguments"] for documented in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            [CHECK_LABEL, CHECK_LABEL, "list_threads", "list_threads", "list_threads",
             "list_threads", "get_thread", "get_message", "list_drafts", "get_draft",
             "list_labels", "list_accounts", "get_availability", "get_availability",
             "query_email_and_calendar", "query_email_and_calendar", WRITE_TOOL, WRITE_TOOL,
             WRITE_TOOL],
        )
        self.assertEqual(requests[0][:2], ["NODE", "CLI_JS"])
        self.assertTrue(all(arguments[0] == "MCPORTER" for arguments in requests[1:]))
        self.assertIn('"is_unread":true', requests[3][6])
        self.assertIn('"from":"ADDRESS"', requests[4][6])
        self.assertIn('"cursor":"CURSOR"', requests[5][6])
        self.assertEqual(requests[8][6], "{}")
        self.assertIn('"working_hours_only":true', requests[13][6])
        drafts = [json.loads(arguments[6]) for arguments in requests[16:]]
        self.assertEqual(drafts[:2], list(DRAFT_FORMS.values()))
        self.assertEqual(drafts[2]["to"], ["you@example.com"])
        self.assertIn("\n\n", drafts[2]["body"])

    def test_no_request_uses_a_shell_or_downloads(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            self.assertNotIn('"/bin/sh"', text, path.name)
            self.assertNotRegex(text, r"\bsh -c\b", path.name)
            self.assertNotRegex(text, r'"/usr/bin/(curl|wget)"', path.name)

    def test_readme_example_line_is_an_allowed_request(self) -> None:
        (block,) = [block for block in fenced_blocks(read_text(README_MD), "text")
                    if block.startswith("/usr/bin/env ")]
        self.assertEqual(block.count("\n"), 1)
        executable, mcporter, *arguments = shlex.split(block)
        self.assertEqual(executable, "/usr/bin/env")
        self.assertEqual(mcporter, EXAMPLE_MCPORTER)
        self.assertEqual(classify((mcporter, *arguments)), "list_threads")
        self.assertEqual(arguments[1], EXAMPLE_CONFIG)
        self.assertNotEqual(classify((mcporter, *arguments)), CALL_LABEL)


if __name__ == "__main__":
    unittest.main()
