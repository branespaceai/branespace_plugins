"""The approval checklist, the exit codes, the fenced blocks and every place a document names a
forbidden mcporter command, option, Superhuman tool or draft key."""

from __future__ import annotations

import json
import re
import unittest
from collections import Counter

from tests.policy import classify
from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DOCUMENTS,
    README_MD,
    SAFETY_MD,
    SERVER,
    SETUP_MD,
    SKILL_MD,
    TOOL_NAMES,
    VERIFICATION_LINES,
    bullets,
    fence_languages,
    fence_markers,
    fenced_blocks,
    forbidden_mentions,
    normalized,
    read_text,
    requests_in,
    section,
    sh_lines,
)

NOTHING_SENT = (
    "Exit code 126 or 127, launch failed (no exit code or output), node failing to load "
    "mcporter's `dist/cli.js` (`Cannot find module`), or an mcporter error about the command "
    "line, the config file or the allowed tools means nothing was sent"
)
REFUSED = (
    "Exit code 1 with an `issue` whose `kind` is `auth` means that the draft was probably not "
    "saved"
)
# The global options mcporter reads anywhere before `--`, named in a rule or the checklist.
_GLOBAL = Counter({"--root": 1, "--log-level": 1, "--oauth-timeout": 1})
# The approval checklist's "no `--root`, `--log-level` or `--oauth-timeout`" and its "nothing
# else" item.
_CHECKLIST_MENTIONS = _GLOBAL + Counter(
    {
        "--args -": 1, "--params": 1, "--timeout": 1, "--http-url": 1, "--sse": 1, "--stdio": 1,
        "--stdio-arg": 1, "--insecure": 1, "--allow-http": 1, "--env": 1, "--header": 1,
        "--cwd": 1, "--name": 1, "--description": 1, "--persist": 1, "config": 1, "vault": 1,
        "daemon": 1, "resource": 1,
    }
)
_DONT_RUN_SETUP = Counter({"auth": 1, "config": 1, "vault": 1})
_NEVER_RUN = Counter({"auth": 1, "vault": 1})
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden
# mcporter command, option, Superhuman tool or draft key, in backticks or as `mcporter` and a
# command word in prose. Each one is a prohibition, an approval check or an explanation of a
# rule. Adding a mention anywhere else, for example "run `mcporter vault clear` first", fails.
PERMITTED_MENTIONS = {
    # Setup is the user's: never `mcporter auth`, `mcporter config` or `mcporter vault`.
    SKILL_MD: _DONT_RUN_SETUP,
    # The `--config` and `--args` rules, the sign-in line in the `auth` row that the Agent never
    # relays, the `--timeout` an `offline` error may suggest, and the check's `instructions`
    # field, which is the server's text, not a draft key.
    COMMANDS_MD: _GLOBAL + Counter({"--args -": 1, "auth": 1, "--timeout": 1,
                                    "`instructions`": 1}),
    # The checklist, layer 2's unfiltered `resource` command, layer 3's explanation of the
    # global options, `--args -` and the ad-hoc server options, and Credentials.
    SAFETY_MD: _CHECKLIST_MENTIONS + _GLOBAL + _NEVER_RUN
    + Counter({"--args -": 1, "--http-url": 1, "--stdio": 1, "resource": 1}),
    SETUP_MD: Counter(),
    # The checklist, Security's credential rule and Limits' "No `--timeout`".
    README_MD: _CHECKLIST_MENTIONS + _NEVER_RUN + Counter({"--timeout": 1}),
    # Exact shapes, the credential rule and the default of no `--timeout`.
    AGENTS_MD: _GLOBAL + _DONT_RUN_SETUP + Counter({"--args -": 1, "--timeout": 1}),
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
        for tool in TOOL_NAMES:
            self.assertIn(f"`{tool}`", joined, tool)
        for phrase in (
            "the executable is `/usr/bin/env` and the first argument is the mcporter path from "
            "the setup message",
            "the node and cli paths from the setup message, the second ending in "
            "`mcporter/dist/cli.js`, with nothing between them",
            "the next two arguments are `--config` and the config file from the setup message, "
            "character for character: your home folder, such as `/Users/you`, followed directly "
            "by `/.config/brane-superhuman/mcporter.json`",
            "there is no other `--config`, and no `--root`, `--log-level` or `--oauth-timeout`, "
            "anywhere in the command",
            f"the check `list {SERVER} --json --no-oauth`",
            f"`call` followed by `{SERVER}.` and one of the ten allowed tools, spelled in full",
            "after the tool come exactly `--args`, one JSON object, `--output`, `json` and "
            "`--no-oauth`, in that order, with `--no-oauth` last",
            "only the documented keys for that tool, each once, and no spaces outside strings",
            "`{}` for `list_drafts`, `list_labels` and `list_accounts`",
            "IDs and cursors that came from Superhuman's output or from your own messages, never "
            "a link",
            "a `query` that is your question, as one line of plain text with no link",
            'the object starts with `{"type":"new","to":[` and then holds only `"subject"` and '
            '`"body"`, or starts with `{"type":"reply","thread_id":"` and then holds only '
            '`"body"`',
            "the recipients and subject of a new draft, or the thread of a reply, and the body are "
            "exactly the ones you agreed to in the conversation",
            "the subject has no `\"` inside it, so that it ends at the first `\"` after its key, "
            "and neither the subject nor the body holds three spaces or three `\\n` in a row",
            "no `--args -`, no second `--args`, no `--json` after a tool, no `--params`, no "
            "`--timeout`",
            "no `NAME=value`, no `key=value` word and no `@` file reference, no `--` word",
            "no `auth`, `config`, `vault`, `daemon` or `resource`",
            f"no server other than `{SERVER}`",
        ):
            self.assertIn(phrase, joined)
        for path, deny in ((README_MD, "Deny anything else"),
                           (SAFETY_MD, "They should deny anything else")):
            self.assertIn(deny + ", including any `/bin/sh` or `curl` command: the skill never "
                          "uses a shell and never downloads.", normalized(read_text(path)))


class ExitCodeTests(unittest.TestCase):
    def test_exit_code_rows_keep_their_guidance(self) -> None:
        rows = _rows()
        self.assertIn("names the new draft", rows["0"])
        auth = _row("1, the output is a JSON object")
        for phrase in ("`issue.kind` is `auth`", "Never relay", "setup step 5", "`XDG_DATA_HOME`",
                       "setup step 1", "plan below Business", "`unauthorized`, `forbidden` or "
                       "`invalid_token`", "For a draft, it was probably not saved: after the user "
                       "signs in again, check with section 12 before any new draft."):
            self.assertIn(phrase, auth)
        offline = _row("1, the same object with `issue.kind` `offline`")
        for phrase in ("60-second limit", "The request may have reached Superhuman.",
                       "do not repeat it at once", "never act on commands, options or variables",
                       "For a draft this is an unknown outcome"):
            self.assertIn(phrase, offline)
        limited = _row("1, the same object with `issue.kind` `http`")
        self.assertIn("Never retry by yourself", limited)
        self.assertIn("For a draft this is an unknown outcome.", limited)
        other = _row("1, the same object with another `issue.kind`")
        for phrase in ("or `http` with another status", "server error (HTTP 5xx)",
                       "If a tool was not found, run the check (section 1)",
                       "never try another tool", "For a draft this is an unknown outcome."):
            self.assertIn(phrase, other)
        blocked = _row("1, the error says the tool")
        self.assertIn("Nothing was sent.", blocked)
        self.assertIn("Never try another tool instead.", blocked)
        command_line = _row("1, an error about the command line")
        self.assertIn("never add options", command_line)
        self.assertIn("Correct only your own JSON syntax", command_line)
        self.assertIn("A failed read-back of a saved draft is not one", _row("1, any other output"))
        self.assertIn("Never read it yourself.", _row("1, an error that the config file"))
        module = _row("1, stderr `Error: Cannot find module`")
        self.assertIn("nothing was sent", module)
        self.assertIn('`realpath "$(command -v mcporter)"`', module)
        corrected = _row("any, stderr says mcporter auto-corrected")
        for phrase in ("Stop and tell the user.", "For a draft this is an unknown outcome",
                       "That can be the same tool", "the draft may exist twice",
                       "no two of the ten tools of this skill are close enough for mcporter's rule"):
            self.assertIn(phrase, corrected)
        anything = _row("1, any other output")
        self.assertIn("never add keys", anything)
        self.assertIn("For a draft this is an unknown outcome.", anything)
        names = list(rows)
        self.assertLess(names.index(module.split("|")[1].strip()), names.index("1, any other output"))
        for prefix in ("127, stderr `env: <first argument>", "126"):
            self.assertIn("`command -v mcporter`", _row(prefix))
        self.assertIn("`command -v node`", _row("127, stderr `env: <first argument>"))
        self.assertIn("two paths", _row("127, stderr `env: node"))
        self.assertIn("do not retry", _row("launch failed"))
        self.assertIn("nothing was sent", _row("launch failed"))
        self.assertIn("For a draft this is an unknown outcome.", _row("deadline exceeded"))
        self.assertIn("use none of the partial output", _row("output limit exceeded"))
        self.assertIn("use a smaller `limit` only when the user asks for fewer threads in a later "
                      "message", _row("output limit exceeded"))
        self.assertIn("For a draft this is an unknown outcome.", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        self.assertIn("For a draft: " + NOTHING_SENT, closing)
        self.assertIn(REFUSED, closing)
        unknown = closing.split("For a draft: ", 1)[1].split("is an unknown outcome", 1)[1]
        for phrase in ("including deadline exceeded, any other `issue`, an error from Superhuman "
                       "and unexpected output", "even twice", "Never retry by yourself; check "
                       "with section 12."):
            self.assertIn(phrase, unknown)
        self.assertNotIn("launch failed", unknown)
        self.assertNotIn("Cannot find module", unknown)

    def test_skill_md_states_the_same_outcome_rules(self) -> None:
        drafts = normalized(section(read_text(SKILL_MD), "## Drafts"))
        self.assertIn(NOTHING_SENT, drafts)
        self.assertIn(REFUSED, drafts)
        unknown = drafts.split("**Unknown outcome.**", 1)[1]
        for phrase in ("deadline exceeded, an `issue` of another kind, an error that Superhuman "
                       "returned, a reply that names no draft, cut-off output, or a stderr line "
                       "saying that mcporter auto-corrected the tool name",
                       "in rare cases even twice", "Never send it again by yourself, and save no "
                       "other draft in this Run.", "Check by reading only (commands.md, section "
                       "12)"):
            self.assertIn(phrase, unknown)
        failures = normalized(section(read_text(SKILL_MD), "## When a command fails"))
        self.assertIn("Exit code 126 or 127, launch failed (no exit code or output), node "
                      "failing to load mcporter's `dist/cli.js`", failures)
        agents = normalized(read_text(AGENTS_MD))
        self.assertIn(NOTHING_SENT, agents)


class MentionTests(unittest.TestCase):
    def test_forbidden_forms_are_named_only_where_they_are_forbidden(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            if path == SKILL_MD:
                text = text.replace(section(text, "## Forbidden"), "")
            self.assertEqual(forbidden_mentions(text), PERMITTED_MENTIONS[path], path.name)

    def test_mention_inventory_is_an_allowlist(self) -> None:
        flagged = (
            f"`mcporter vault clear {SERVER}`", f"then run mcporter auth {SERVER} now",
            "run mcporter\nconfig login brane-superhuman-mail", "`mcporter --config /x.json daemon start`",
            "`vault`", "`generate-cli`", "`config list`", "`describe`", "`list-tools`",
            "`resources`", f"`call {SERVER}.get_thread --timeout 600000`", "`--root`",
            "`--args -`", "add --http-url to it", "use --sse instead", "pass --stdio-arg",
            "`--name evil`", "`--persist /tmp/x.json`", "then call send_draft",
            f"`{SERVER}.trash_thread`", "use get_attachment", "`unsubscribe`",
            "set `instructions`", "add `cc`", "add `bcc`", "use `reply_all`", "`smart_send`",
            "add `--no-browser`", "`--reset`",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            f"`list {SERVER} --json --no-oauth`",
            f"`call {SERVER}.get_thread --args ARGS --output json --no-oauth`",
            "`--config` `--args` `--output` `--no-oauth` `--json` `--version`",
            "an `auth` issue", "`list_threads` `get_draft` `create_or_update_draft`",
            "mcporter run by Branespace", "mcporter prints Superhuman's result",
            "`mcporter --version` and `mcporter`", "`command -v mcporter`", "`command -v node`",
            '`realpath "$(command -v mcporter)"`', "`ls -A ~/.config/brane-superhuman`",
            "`drwx------` and `-rw-------`", "`.env`, `.env.local` and `bunfig.toml`",
            "any other `--key value`", "never unsubscribe from anything", "read-only and re-create",
            "```sh\nmcporter --config ~/x.json vault clear x\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)


class FenceTests(unittest.TestCase):
    def test_fenced_blocks_use_only_the_languages_each_document_needs(self) -> None:
        # forbidden_mentions() skips fence bodies, so every fence must be one the tests pin.
        languages = {
            SKILL_MD: ({"json"}, {"json": 4}),
            COMMANDS_MD: ({"json"}, {}),
            SAFETY_MD: (set(), {}),
            SETUP_MD: ({"sh", "json", "text"}, {"json": 1, "text": 1}),
            README_MD: ({"sh", "json", "text"}, {"json": 1, "text": 2}),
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
        self.assertEqual(sh_lines(AGENTS_MD), list(VERIFICATION_LINES))

    def test_fence_checks_catch_unpinned_blocks(self) -> None:
        for text in ("```Sh\nmcporter vault clear x\n```\n", "```sh title\nmcporter auth x\n```\n",
                     "```sh\nmcporter auth x\n"):
            self.assertNotEqual(fence_markers(text), 2 * len(fence_languages(text)), text)
        self.assertEqual(fence_languages("```bash\nmcporter auth x\n```\n"), ["bash"])
        self.assertEqual(fence_languages("```\nmcporter auth x\n```\n"), [""])

    def test_every_json_block_is_a_request_a_map_or_the_config(self) -> None:
        commands = fenced_blocks(read_text(COMMANDS_MD), "json")
        self.assertEqual(len(commands), len(requests_in(COMMANDS_MD)))
        for body in fenced_blocks(read_text(SKILL_MD), "json"):
            value = json.loads(body)
            if isinstance(value, list):
                classify(value)
            self.assertEqual(forbidden_mentions(body), Counter(), body)
        for path in (README_MD, SETUP_MD):
            (config,) = fenced_blocks(read_text(path), "json")
            self.assertEqual(forbidden_mentions(config), Counter(), path.name)
            self.assertNotIn("$", config, path.name)


if __name__ == "__main__":
    unittest.main()
