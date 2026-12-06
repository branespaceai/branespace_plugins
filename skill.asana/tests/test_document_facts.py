"""Facts the documents state, checked against the scripts: fences, extras, scopes and limits."""

from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from tests.fakes import (
    ATTACHMENT,
    DOWNLOAD_URL,
    ERROR_EXTRAS,
    OAUTH_CREDENTIAL,
    PROJECT,
    TASK,
    WORKSPACE,
    ScriptTestCase,
    attachment_node,
    downloads,
    oauth_steps,
    page,
    project_node,
    section_node,
    single,
    story_node,
    task_node,
    token_info,
    user_node,
    workspace_node,
)
from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    FETCH,
    README_MD,
    RELEASE_STATUS,
    SAFETY_MD,
    SCRIPT,
    SETUP_MD,
    SKILL_MD,
    bullet_items,
    fence_tags,
    fenced_blocks,
    json_blocks,
    load_module,
    load_script,
    normalized,
    prose,
    read_text,
    requests_in,
    section,
)

FENCE_TAGS = {
    README_MD: {"text", "sh"},
    SETUP_MD: {"sh"},
    SKILL_MD: {"json"},
    COMMANDS_MD: {"json", "text"},
    SAFETY_MD: set(),
    AGENTS_MD: {"sh"},
}
# The scope each request needs, from Asana's OAuth scope list: a route's scope, plus the scopes of
# its fields: custom_fields:read for custom-field values, and projects:read for a task's
# memberships (AS/reference/gettask.md:16-19; its project_sections:read is not offered). Sections
# have no scope, so they may need Full permissions (unverified).
ROUTE_SCOPES = (
    (r"/users/me", "users:read"),
    (r"/workspaces", "workspaces:read"),
    (r"/workspaces/[^/]+/projects", "projects:read"),
    (r"/projects/[^/]+", "projects:read"),
    (r"/projects/[^/]+/sections", None),
    (r"/projects/[^/]+/tasks", "tasks:read"),
    (r"/tasks/[^/]+", "tasks:read"),
    (r"/tasks/[^/]+/subtasks", "tasks:read"),
    (r"/tasks/[^/]+/stories", "stories:read"),
    (r"/attachments", "attachments:read"),
    (r"/attachments/[^/]+", "attachments:read"),
)
# SKILL.md's sentences about exit codes, with the error codes each one stands for. A new code for
# one of these exits fails the test until its sentence has been reviewed.
SKILL_EXIT_SENTENCES = {
    "3": (
        "3 means the credential or policy file is missing, unsafe, invalid or already there",
        {"credential_missing", "credential_unsafe", "credential_invalid", "credential_exists"}
        | {"policy_missing", "policy_unsafe", "policy_invalid"},
    ),
    "4": (
        "4 means Asana refused the credential, the access or the plan, or the credential holds scopes"
        " beyond reading",
        {"unauthorized", "forbidden", "premium_required", "legal_blocked", "scope_excess"}
        | {"refresh_rotated", "sign_in_refused"},
    ),
    "5": ("Exit code 5 means the object is outside the policy", {"outside_allowlist"}),
    "7": ("Exit code 7 means Asana's rate limit was reached", {"rate_limited"}),
    "8": (
        "On exit code 8, try once more only if the user agrees",
        {"network_error", "tls_failed", "deadline_exceeded", "asana_unavailable"},
    ),
    "9": (
        "every `attachment-text` stops with exit code 9",
        {"attachment_not_native", "attachment_not_text", "attachment_too_large"}
        | {"attachment_unavailable", "download_refused", "download_failed"},
    ),
}


class FenceTests(unittest.TestCase):
    def test_every_fence_has_a_tag_the_checks_read(self):
        for path, allowed in FENCE_TAGS.items():
            text = read_text(path)
            tags = fence_tags(text)
            self.assertLessEqual(set(tags), allowed, path.name)
            self.assertEqual(
                sum(len(fenced_blocks(text, tag)) for tag in allowed), len(tags), path.name
            )

    def test_the_fence_reader_refuses_odd_fences(self):
        self.assertEqual(fence_tags("```jsonc\n{}\n```\n"), ["jsonc"])
        self.assertEqual(fence_tags("````asana text\nx ``` y\n````\n"), ["asana text"])
        for text in ("```sh\nx\n", "```sh\nx\n````\n", "```sh\nx\n```sh\n"):
            with self.assertRaises(ValueError, msg=text):
                fence_tags(text)

    def test_every_json_block_in_commands_md_is_a_request(self):
        self.assertEqual(len(requests_in(COMMANDS_MD)), len(json_blocks(COMMANDS_MD)))


class ErrorExtrasTests(unittest.TestCase):
    def test_documented_extras_are_the_ones_the_tests_allow(self):
        documented = {}
        for item in bullet_items(section(read_text(COMMANDS_MD), "## Output")):
            fields, separator, codes = item.partition(": ")
            self.assertEqual(separator, ": ", item)
            (field,) = re.match(r"`([a-z_]+)`", fields).groups()
            for code in re.findall(r"`([a-z_]+)`", codes):
                documented.setdefault(code, set()).add(field)
        self.assertEqual(documented, ERROR_EXTRAS)
        self.assertLessEqual(set(ERROR_EXTRAS), set(load_script().ERRORS))


def _runs():
    s = single
    attachment = [s(task_node(full=True)), s(attachment_node(download_url=DOWNLOAD_URL))]
    attachment.append(s(task_node(full=True)))
    return {
        "whoami": (["whoami"], [s(user_node())]),
        "workspaces": (["workspaces"], [page([workspace_node()])]),
        "projects": (["projects", "--workspace=" + WORKSPACE], [page([project_node()])]),
        "project": (["project", "--project=" + PROJECT], [s(project_node(notes=""))]),
        "sections": (
            ["sections", "--project=" + PROJECT],
            [s(project_node()), page([section_node()])],
        ),
        "tasks": (["tasks", "--project=" + PROJECT], [s(project_node()), page([task_node()])]),
        "task": (["task", "--task=" + TASK], [s(task_node(full=True))]),
        "subtasks": (["subtasks", "--task=" + TASK], [s(task_node()), page([])]),
        "stories": (["stories", "--task=" + TASK], [s(task_node()), page([story_node()])]),
        "attachments": (
            ["attachments", "--task=" + TASK],
            [s(task_node()), page([attachment_node()])],
        ),
        "attachment-text": (
            ["attachment-text", "--task=" + TASK, "--attachment=" + ATTACHMENT],
            attachment + [s(attachment_node())],
        ),
    }


class ScopeTableTests(ScriptTestCase):
    """Run every network command once with OAuth and derive the scopes it needs from its requests."""

    def needed_scopes(self):
        home = self.home_with("oauth", credential=OAUTH_CREDENTIAL)
        needed = {}
        for command, (argv, steps) in _runs().items():
            hooks = {"download": downloads()} if command == "attachment-text" else {}
            code, _, opener, _ = self.execute(argv, *oauth_steps(), *steps, home=home, **hooks)
            self.assertEqual(code, 0, command)
            for request in opener.requests:
                if request["method"] != "GET":
                    continue
                path = urlsplit(request["url"]).path[len("/api/1.0") :]
                (scope,) = [scope for route, scope in ROUTE_SCOPES if re.fullmatch(route, path)]
                fields = dict(parse_qsl(urlsplit(request["url"]).query))["opt_fields"]
                names = [scope] + (["projects:read"] if "memberships." in fields else [])
                for name in names + (
                    ["custom_fields:read"] if "custom_fields.display_value" in fields else []
                ):
                    if name:
                        needed.setdefault(name, set()).add(command)
        return needed

    def documented_scopes(self, path):
        rows = re.findall(r"^\| `([a-z_]+:read)` \| (.*) \|$", read_text(path), re.MULTILINE)
        self.assertTrue(rows, path.name)
        return {scope: set(re.findall(r"`([a-z-]+)`", commands)) for scope, commands in rows}

    def test_both_scope_tables_name_the_commands_that_need_each_scope(self):
        needed = self.needed_scopes()
        for path in (README_MD, SETUP_MD):
            self.assertEqual(self.documented_scopes(path), needed, path.name)
        self.assertEqual(set(needed), set(self.asana.READ_SCOPES))


class SkillExitSentenceTests(unittest.TestCase):
    def test_skill_md_names_exit_codes_as_the_script_does(self):
        errors, text = load_script().ERRORS, normalized(read_text(SKILL_MD))
        for exit_code, (sentence, codes) in SKILL_EXIT_SENTENCES.items():
            self.assertIn(sentence, text)
            script = {code for code, (number, _) in errors.items() if str(number) == exit_code}
            self.assertEqual(script, codes, exit_code)
        mentioned = set()
        for first, second in re.findall(r"[Ee]xit codes? ([0-9]+)(?: and ([0-9]+))?", text):
            mentioned.update(number for number in (first, second) if number)
        self.assertEqual(mentioned, set(SKILL_EXIT_SENTENCES))


def script_statuses():
    """Every next_status value the script can set, read from its source: assignments to status or
    to an envelope's next_status, and the last argument of each _ok call."""
    found = set()
    for node in ast.walk(ast.parse(SCRIPT.read_text(encoding="ascii"))):
        pairs = []
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                    pairs += list(zip(target.elts, node.value.elts, strict=True))
                else:
                    pairs.append((target, node.value))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_ok":
            positional = [arg for arg in node.args if not isinstance(arg, ast.Starred)]
            pairs.append((ast.Name(id="status"), positional[-1]))
        for target, value in pairs:
            status = isinstance(target, ast.Name) and target.id == "status"
            slot = (
                isinstance(target, ast.Subscript) and ast.unparse(target.slice) == "'next_status'"
            )
            if (
                (status or slot)
                and isinstance(value, ast.Constant)
                and isinstance(value.value, str)
            ):
                found.add(value.value)
    return found


def documented_statuses(path):
    (item,) = [
        item
        for item in bullet_items(section(read_text(path), "## Paging"))
        if item.startswith("`next_status`")
    ]
    return {
        name for name in re.findall(r"`([a-z_]+)`", item) if name not in ("next_status", "next")
    }


class NextStatusTests(unittest.TestCase):
    def test_both_status_lists_name_exactly_the_statuses_the_script_sets(self):
        statuses = script_statuses()
        self.assertEqual(
            statuses,
            {
                "more",
                "none",
                "window_end",
                "repeated",
                "too_long",
                "budget",
                "deadline",
                "truncated",
            },
        )
        for path in (SKILL_MD, COMMANDS_MD):
            self.assertEqual(documented_statuses(path), statuses, path.name)


def documented_data_keys():
    """Each command's top-level data keys, as the "Output `data`:" sentence of its section in
    commands.md lists them, without the nested keys in parentheses."""
    keys = {}
    for part in read_text(COMMANDS_MD).split("\n## ")[1:]:
        words = {json.loads(block)["arguments"][5] for block in fenced_blocks(part, "json")}
        match = re.search(r"Output `data`: (.*?)\.(?:\s|$)", normalized(prose(part)))
        if not words or match is None:
            continue
        body, previous = match.group(1), None
        while body != previous:
            body, previous = re.sub(r"\([^()]*\)", "", body), body
        for word in words:
            keys[word] = sorted(re.findall(r"`([a-z0-9_]+)`", body))
    return keys


class DataKeyTests(ScriptTestCase):
    """Every command prints exactly the top-level data keys commands.md lists for it."""

    def test_every_command_prints_its_documented_data_keys(self):
        runs = dict(_runs(), check=(["check"], []))
        runs["whoami"] = (["whoami"], [single(user_node()), token_info()])
        documented = documented_data_keys()
        self.assertEqual(set(documented), set(runs))
        for command, (argv, steps) in runs.items():
            hooks = {"download": downloads()} if command == "attachment-text" else {}
            code, envelope, _, _ = self.execute(argv, *steps, **hooks)
            self.assertEqual((code, sorted(envelope["data"])), (0, documented[command]), command)


class LimitTests(unittest.TestCase):
    def test_documented_limits_are_the_script_constants(self):
        s = load_script()
        m, fetch = s.MODEL, load_module(FETCH)
        expected = {
            README_MD: (
                f"larger than {s.MAX_TOKEN_FILE // 1024} KiB, a policy file larger than"
                f" {s.MAX_POLICY_FILE // 1024} KiB",
                f"at most {s.MAX_PAGE} pages of {m.PAGE_SIZE} rows",
                f"Output over {s.STDOUT_BUDGET // 1024} KiB",
                f"up to {s.STDOUT_BUDGET // 1024} KiB of JSON per command",
                f"can return up to {m.PAGE_SIZE * 4} rows",
                f"stop after about {s.COMMAND_DEADLINE} seconds",
                f"first {m.TEXT_PREVIEW_BYTES:,} bytes",
                f"1 to {s.MAX_POLICY_IDS} workspace GIDs and 0 to {s.MAX_POLICY_IDS} project GIDs",
            ),
            SETUP_MD: (
                f"larger than {s.MAX_TOKEN_FILE // 1024} KiB, a policy file larger than"
                f" {s.MAX_POLICY_FILE // 1024} KiB",
                f"1 to {s.MAX_POLICY_IDS} workspace GIDs and 0 to {s.MAX_POLICY_IDS} project GIDs",
            ),
            SKILL_MD: (
                f"expires after {s.NEXT_LIFETIME // 60} minutes",
                f"at most {s.MAX_PAGE} pages of {m.PAGE_SIZE}",
                "N from 2 to 4",
                f"first {m.TEXT_PREVIEW_BYTES:,} bytes",
                f"up to {fetch.MAX_FILE // (1024 * 1024)} MiB",
            ),
            COMMANDS_MD: (
                f"the script itself prints less than {s.STDOUT_BUDGET:,}",
                f"stop after about {s.COMMAND_DEADLINE} seconds",
                f"with less than {s.MIN_SECONDS_FOR_REQUEST} seconds left",
                f"makes at most {s.MAX_API_REQUESTS} requests to Asana's API and at most"
                f" {s.MAX_REQUESTS} requests in all",
                f"at most {s.MAX_NEXT_ARGUMENT:,} bytes",
                f"fits in {s.MAX_NEXT_ARGUMENT:,} bytes",
                f"at most {s.MAX_PAGE} pages of {m.PAGE_SIZE} rows",
                f"from page P at most {s.MAX_PAGE + 1} - P",
                f"only for {s.NEXT_LIFETIME // 60} minutes",
                f"names allow {m.MAX_NAME} characters, attachment names {m.MAX_FILE_NAME}, project notes"
                f" {m.MAX_PROJECT_NOTES:,}, task notes {m.MAX_TASK_NOTES:,}, story text {m.MAX_STORY_TEXT:,}"
                f" and custom-field values {m.MAX_FIELD_VALUE:,}",
                f"More than {m.MAX_ENTRIES} memberships or custom fields refuse the reply.",
                f"at most {s.MAX_EXCESS_SCOPES} granted scopes",
                f"from 1 to {m.MAX_RETRY_AFTER:,}, rounded up",
                f"the first {m.TEXT_PREVIEW_BYTES:,} bytes",
                f"at most {fetch.MAX_FILE // (1024 * 1024)} MiB",
                "of 1 to 128 letters, digits, `_` or `-`",
                f"at most {s.MAX_ARGUMENT:,} bytes per argument",
            ),
            SAFETY_MD: (
                f"notes of up to {m.MAX_TASK_NOTES:,} characters",
                f"up to {m.TEXT_PREVIEW_BYTES:,} bytes",
            ),
        }
        for path, phrases in expected.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, path.name)
        self.assertEqual((fetch.MAX_ANSWERS, fetch.MAX_URL, m.MAX_OFFSET), (32, 16384, 8192))
        self.assertEqual((len(s.READ_SCOPES), s._PAGES.pattern), (7, "[2-4]"))


class EgressFactTests(unittest.TestCase):
    def test_the_readme_lists_exactly_the_hosts_and_paths_the_script_contacts(self):
        s = load_script()
        hosts = section(read_text(README_MD), "## Hosts the script contacts")
        urls = re.findall(r"`(https://[^`]+)`", hosts)
        self.assertEqual(
            urls,
            [
                s.API_ROOT,
                s.TOKEN_INFO_URL,
                s.OAUTH_TOKEN_URL,
                "https://app.asana.com/-/oauth_authorize",
            ],
        )
        self.assertIn("The script contacts no other host.", normalized(hosts))
        self.assertIn("that list is empty in this version", normalized(hosts))

    def test_the_other_recipients_and_the_profile_are_named_everywhere(self):
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for name, text in (
            ("SKILL.md", read_text(SKILL_MD)),
            ("README.md", read_text(README_MD)),
            ("safety.md", read_text(SAFETY_MD)),
            ("catalog.json", catalog),
        ):
            text = normalized(text).lower().replace("-", " ")
            for phrase in (
                "web search",
                "image generation",
                "mcp" if name != "catalog.json" else "tool",
            ):
                self.assertIn(phrase, text, (name, phrase))
            if name != "SKILL.md":
                self.assertIn("memory", text, name)
                self.assertIn("profile", text, name)

    def test_both_credentials_and_the_three_open_facts_are_stated_everywhere(self):
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for name, text in (
            ("README.md", read_text(README_MD)),
            ("setup.md", read_text(SETUP_MD)),
            ("catalog", catalog),
        ):
            text = normalized(text)
            for phrase in (
                "Three facts are unverified",
                "out-of-band redirect",
                "whether the read scopes reach sections and a task's memberships",
                "a scope",
                "does not offer",
                "rotates the refresh token",
                "about 10 years",
                "cannot be scoped",
            ):
                self.assertIn(phrase, text, (name, phrase))
            self.assertIn("dedicated", text, name)
        for path in (README_MD, SETUP_MD):
            text = normalized(read_text(path))
            self.assertIn("urn:ietf:wg:oauth:2.0:oob", text)
            self.assertIn("not Full permissions", text)
            self.assertIn("`project_sections:read`", text)
            self.assertIn("`refresh_rotated`", text)
            self.assertIn("`rm ~/.config/branespace-asana/token.json`", text, "the file goes first")

    def test_the_release_status_is_one_sentence_in_the_readme(self):
        # Since the owner's catalog rewrite of 2026-11-30 the README's install sentence is the
        # one place that names the Registry, and no "Release status" remains.
        text = normalized(read_text(README_MD))
        self.assertEqual(text.count(RELEASE_STATUS), 1)
        self.assertNotIn("Release status", text)
        self.assertEqual(text.count("Registry"), RELEASE_STATUS.count("Registry"))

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


def _core_normalized(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


class CoreApprovalChoiceTests(unittest.TestCase):
    def test_readme_names_both_choices(self) -> None:
        readme = _core_normalized(_CORE_PLUGIN / "README.md")
        self.assertIn('offers "Approve once", "Allow for this request" and "Deny"', readme)
        self.assertIn(
            '"Allow for this request" lets the identical command, with the same arguments in the'
            " same folder, run again without asking until the current prompt finishes",
            readme,
        )


class CoreEarlierTurnsTests(unittest.TestCase):
    def test_no_document_keeps_a_removed_core_rule(self) -> None:
        for path in _CORE_DOCUMENTS:
            text = _core_normalized(path)
            for phrase in _CORE_STALE:
                with self.subTest(document=path.name, phrase=phrase):
                    self.assertNotIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
