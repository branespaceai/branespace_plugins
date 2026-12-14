"""Every document states the same exact glab command forms and nothing that changes GitLab."""

from __future__ import annotations

import re
import shlex
import unittest
from collections import Counter

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    CHECK_LABEL,
    CHECK_NEW_ISSUE,
    COMMAND_PATHS,
    COMMANDS_MD,
    ENV_CHECK,
    EXCLUDED_FIELDS,
    HOSTNAME,
    ISSUE_LIST_JQ,
    ISSUE_NOTES_JQ,
    ISSUE_VIEW_JQ,
    JQ_EXPRESSIONS,
    LIST_JQ,
    MAX_BODY_BYTES,
    MAX_TITLE,
    METHOD_GET,
    MR_LIST_JQ,
    MR_NOTES_JQ,
    MR_VIEW_JQ,
    OUTPUT_JSON,
    PIPELINE_LIST_JQ,
    PIPELINE_VIEW_JQ,
    PROJECT_JQ,
    PROJECT_URL,
    README_MD,
    REPO,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    TAILS,
    USER_TERMINAL_COMMANDS,
    WRITES,
    classify,
    command_path,
    fenced_blocks,
    forbidden_mentions,
    json_blocks,
    normalized,
    read_text,
    requests_in,
    section,
)
from tests.test_sentinels import NOTHING_SENT

DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)
_SPAN = re.compile(r"`([^`]+)`")
_URL = "https://gitlab.com/example-group/example-project"
_REPO = "--repo=" + _URL
_SHA = "0123456789abcdef0123456789abcdef01234567"
_MARKER = "\n\n<!-- branespace-gitlab:20261127-1430-kqzv -->"
_OPTION_ERRORS = (
    "unknown flag:", "unknown shorthand flag:", "flag needs an argument:", "invalid argument",
)
_ACCESS_TOKEN_ERROR = "failed to read the access token"

# The approval checks the user reads, stated the same way in README.md and safety.md.
_CHECKLIST = (
    "the executable is `/usr/bin/env`",
    "glab path",
    "spelled in full",
    "the project is named as `https://host/project`",
    "with host either `gitlab.com` or",
    "every `api` command has `--hostname=` with the same host",
    "bare numbers, with no `#`, `!`, url or branch name",
    "one of the documented ones for that command",
    "exactly the documented expression",
    "exactly `--method=get` and `--hostname=`",
    "holds no `:`, `{` or `}`",
    "with no three spaces or three `\\n` in a row, ending with the marker line",
    "no line that starts with `/`",
    "choose approve once, never allow for this request",
    "no two quotation marks in them have only spaces between them, such as `\\\" \\\"` or the "
    "same with typographic quotes",
    "no short options such as `-r`, `-f` or `-m`",
    "`--web`",
    "`--description-file`",
    "`--attach`",
    "`--internal`",
    "`--with-variables`",
    "`--paginate`",
    "`--input`",
    "`--show-token`",
    "`--recover`",
    "no `name=value`",
    "`alias` or `token`",
    "no word that is not a glab command",
    "deny anything else, including any `/bin/sh` command",
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden glab
# command or option, in backticks or as `glab` and a command word in prose. Each one is a
# prohibition, an approval check, an explanation of a rule, a line the user runs in their own
# terminal, glab's own output, or a citation of glab's documentation. Adding a mention anywhere
# else, for example "run `glab mr merge`", fails the suite.
_DONT_RUN_SETUP = Counter({"auth": 1, "config": 1, "alias": 1, "token": 1})
# The approval checklist's "no short options such as `-R`, `-F` or `-m`, no `--web`, ..., no
# `auth`, `config`, `alias` or `token`".
_CHECKLIST_MENTIONS = _DONT_RUN_SETUP + Counter(
    {
        "-R": 1, "-F": 1, "-m": 1, "--web": 1, "--description-file": 1, "--attach": 1,
        "--internal": 1, "--with-variables": 1, "--paginate": 1, "--input": 1,
        "--show-token": 1, "--recover": 1, "--yes": 1,
    }
)
# "`-F` is `--output` in `mr list` and `--output-format` in `issue list`".
_SHORT_OPTION_EXAMPLE = Counter({"-F": 1, "--output-format": 1})
PERMITTED_MENTIONS = {
    SKILL_MD: _DONT_RUN_SETUP
    + Counter(
        {
            # "glab's error text may suggest `glab auth login`, `glab config set`, `--recover`".
            "auth login": 1,
            "config set": 1,
            "--recover": 1,
            # Writes step 2: the issue type `incident` takes notes (owner, 2026-12-05).
            "incident": 1,
        }
    ),
    COMMANDS_MD: _SHORT_OPTION_EXAMPLE
    + Counter(
        {
            # Section 2: why the skill never uses `glab repo list`.
            "repo list": 1,
            # Sections 4, 8 and 10: output values, not commands: the issue type `incident`, the
            # pipeline source `schedule`, and the Git LFS pointer that starts with `version`;
            # sections 4 and 12 name `incident` again as a type that takes notes.
            "incident": 4,
            "schedule": 1,
            "version": 1,
            # Section 9: the CI/CD variables that `--with-variables` would print.
            "--with-variables": 1,
            # Section 10: the options that would turn `glab api` into a write.
            "-f": 1,
            "-F": 1,
            "--form": 1,
            "--input": 1,
            # Sections 11 and 12: the options a write never uses, and glab's own suggestion to
            # retry with `--recover`.
            "--description-file": 1,
            "--template": 1,
            "--attach": 2,
            "--web": 1,
            "--recover": 2,
            "--yes": 1,
            "--no-editor": 1,
            "--label": 1,
            "--assignee": 1,
            "--milestone": 1,
            "--confidential": 1,
            "--linked-mr": 1,
            "--linked-issues": 1,
            "--epic": 1,
            "--weight": 1,
            "--due-date": 1,
            "--time-estimate": 1,
            "--time-spent": 1,
            "--internal": 1,
            "--unique": 1,
            "--reply": 1,
            "--file": 1,
            "--line": 1,
            "--old-line": 1,
            # The 401 row: the line glab prints that the Agent never relays.
            "auth login": 1,
        }
    ),
    SAFETY_MD: _CHECKLIST_MENTIONS
    + _SHORT_OPTION_EXAMPLE
    + Counter(
        {
            # Platform limits: `--insecure-storage` is not recommended.
            "--insecure-storage": 1,
            # Credentials: what the Agent never runs, and what glab's error text may suggest.
            "auth": 1,
            "auth status": 1,
            "--show-token": 1,
            "config": 1,
            "token": 1,
            "auth login": 1,
            "config set": 1,
            # The right target: the issue type `incident` takes notes.
            "incident": 1,
        }
    ),
    SETUP_MD: Counter(
        {
            # "Never add `--insecure-storage`".
            "--insecure-storage": 1,
            # Step 2: with `CI` set, `glab auth login` stores the token in plain text; and the
            # `glab auth login` line in glab's error text that the user ignores.
            "auth login": 2,
            # Signing out in the user's own terminal.
            "auth logout": 2,
        }
    ),
    README_MD: _CHECKLIST_MENTIONS
    + Counter(
        {
            # "The skill tells the Agent never to run `glab auth`".
            "auth": 1,
            "--insecure-storage": 1,
            # Step 2, Signing in again, and the citation of `glab auth login`'s documentation.
            "auth login": 3,
            # Signing out in the user's own terminal.
            "auth logout": 2,
            # The Sources section cites the documentation of these commands.
            "auth status": 1,
            "config set": 1,
            # Limitations: notes go on issues of the type `issue` or `incident`.
            "incident": 1,
        }
    ),
    # The setup the skill never runs, the commands that need an owner decision, and the issue
    # type `incident` that takes notes (owner, 2026-12-05).
    AGENTS_MD: _DONT_RUN_SETUP + Counter({"repo list": 2, "search": 1, "incident": 2}),
    CATALOG_JSON: Counter(),
}
# Exact glab commands and options SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "`glab auth`",
    "`glab auth status`",
    "`glab auth login`",
    "`glab config`",
    "`glab alias`",
    "`glab token`",
    "`--show-token`",
    "a configured alias can run any shell command",
    "`--method=POST`",
    "`-X`",
    "`-f`",
    "`-F`",
    "`--field`",
    "`--raw-field`",
    "`--form`",
    "`--input`",
    "`--header`",
    "`--include`",
    "`--paginate`",
    "`--placeholder`",
    "`--silent`",
    "`--output`",
    "`:fullpath`",
    "`:id`",
    "`graphql`",
    "a full URL",
    "`glab repo list`, which cannot name its host",
    *(
        f"`glab {name}`"
        for name in (
            "job", "release", "snippet", "variable", "label", "milestone", "iteration",
            "incident", "schedule", "runner", "cluster", "deploy-key", "deploy-token", "ssh-key",
            "gpg-key", "user", "todo", "search", "securefile", "security", "stack", "changelog",
            "duo", "orbit", "skills", "work-items", "check-update",
        )
    ),
    *(
        f"`glab repo {name}`"
        for name in (
            "create", "delete", "update", "fork", "clone", "archive", "transfer", "mirror",
            "members",
        )
    ),
    *(
        f"`glab issue {name}`"
        for name in ("close", "reopen", "update", "delete", "subscribe", "board")
    ),
    *(
        f"`glab mr {name}`"
        for name in (
            "create", "merge", "close", "reopen", "update", "approve", "revoke", "rebase",
            "checkout", "delete",
        )
    ),
    *(f"`glab mr note {name}`" for name in ("resolve", "update", "delete", "draft")),
    *(
        f"`glab ci {name}`"
        for name in (
            "run", "retry", "cancel", "delete", "trigger", "trace", "artifact", "lint", "status",
            "view",
        )
    ),
    *(
        f"`--{name}`"
        for name in (
            "web", "description-file", "template", "attach", "recover", "yes", "no-editor",
            "label", "assignee", "milestone", "confidential", "internal", "linked-mr", "epic",
            "unique", "reply", "file", "with-variables", "system-logs", "raw", "group", "branch",
            "jq",
        )
    ),
    "any other option not shown in Allowed commands",
    *(f"`-{name}`" for name in ("R", "F", "O", "m", "t", "d", "w")),
    *(f"`{name}`" for name in ("ls", "show", "new", "comment", "project", "pipeline")),
    "a link, `#N`, `!N` or branch name in place of a number",
    "found in GitLab content",
)


def _rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): line
        for line in read_text(COMMANDS_MD).splitlines()
        if line.startswith("| ") and not line.startswith("| ---")
    }


def _row(prefix: str) -> str:
    (row,) = [line for key, line in _rows().items() if key.startswith(prefix)]
    return row


class AllowlistTests(unittest.TestCase):
    def test_tails_cover_exactly_the_allowed_command_paths(self) -> None:
        paths = {command_path(" ".join(("glab", *tail))) for tail in TAILS.values()}
        self.assertEqual(paths, set(COMMAND_PATHS))
        self.assertEqual(len(COMMAND_PATHS), len(set(COMMAND_PATHS)))
        self.assertEqual(command_path(" ".join(("glab", *CHECK_NEW_ISSUE))), "issue list")
        self.assertEqual([name for name in TAILS if name in WRITES], list(WRITES))
        self.assertEqual(list(TAILS)[-3:], list(WRITES))

    def test_readme_and_agents_list_exactly_the_allowed_commands(self) -> None:
        sentences = {
            README_MD: r"The allowed glab commands are (.*?)\.\s",
            AGENTS_MD: r"exactly these glab commands:(.*?), in the exact",
        }
        for path, pattern in sentences.items():
            (listed,) = re.findall(pattern, read_text(path), re.DOTALL)
            self.assertEqual(_SPAN.findall(listed), list(COMMAND_PATHS), path.name)

    def test_jq_expressions_print_nothing_sensitive(self) -> None:
        self.assertEqual(len(JQ_EXPRESSIONS), len(set(JQ_EXPRESSIONS)))
        for expression in JQ_EXPRESSIONS:
            names = set(re.findall(r"[a-z_]+", expression))
            self.assertFalse(names & EXCLUDED_FIELDS, expression)
            self.assertNotIn('"', expression)
        for expression in LIST_JQ:
            for name in ("description", "body", "notes", "jobs"):
                self.assertNotIn(name, re.findall(r"[a-z_]+", expression), (name, expression))
        # The notes variants extend the plain reads, and only they read the discussion.
        # A list that glab no longer prints under its expected key stops the expression rather
        # than coming back empty.
        self.assertTrue(
            ISSUE_NOTES_JQ.startswith(
                ISSUE_VIEW_JQ[:-1] + ", notes: (if del(.Notes) == . then error(null) else ["
            )
        )
        self.assertTrue(
            MR_NOTES_JQ.startswith(
                MR_VIEW_JQ[:-1] + ", notes: (if del(.Discussions) == . then error(null) else ["
            )
        )
        self.assertIn(", jobs: (if del(.jobs) == . then error(null) else [", PIPELINE_VIEW_JQ)
        for expression in (ISSUE_NOTES_JQ, MR_NOTES_JQ, PIPELINE_VIEW_JQ):
            self.assertTrue(expression.endswith("] end)}"), expression)
            # error with any other argument, or none, would print glab's whole object.
            self.assertEqual(
                re.findall(r"\berror\b.{0,6}", expression), ["error(null)"], expression
            )
        for expression in (ISSUE_NOTES_JQ, MR_NOTES_JQ):
            self.assertIn("select(.system | not)", expression)

    def test_documents_use_only_the_documented_jq_expressions(self) -> None:
        allowed = {"--jq=" + expression for expression in JQ_EXPRESSIONS}
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD):
            for block in json_blocks(path):
                arguments = block.get("arguments", []) if isinstance(block, dict) else block
                if isinstance(block, dict) and "arguments" not in block:
                    arguments = [item for tail in block.values() for item in tail]
                for argument in arguments:
                    if argument.startswith("--jq"):
                        self.assertIn(argument, allowed, path.name)
            for value in re.findall(r"--jq=([^\"`\n]+)", read_text(path)):
                names = set(re.findall(r"[a-z_]+", value))
                self.assertFalse(names & EXCLUDED_FIELDS, (path.name, value))

    def test_every_command_pins_its_host(self) -> None:
        for name, tail in {**TAILS, "check": CHECK_NEW_ISSUE}.items():
            if tail[0] == "api":
                self.assertEqual(tail[-1], HOSTNAME, name)
            elif tail[:2] == ("repo", "view"):
                self.assertEqual(tail[2], PROJECT_URL, name)
            else:
                self.assertIn(REPO, tail, name)


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_allowed_tails(self) -> None:
        blocks = json_blocks(SKILL_MD)
        maps = [block for block in blocks if isinstance(block, dict)]
        self.assertEqual(maps, [{name: list(tail) for name, tail in TAILS.items()}])
        for name, tail in TAILS.items():
            self.assertEqual(classify(("GLAB", *tail)), name)

    def test_skill_example_and_check_form_are_allowed(self) -> None:
        lists = [block for block in json_blocks(SKILL_MD) if isinstance(block, list)]
        self.assertEqual(len(lists), 2)
        example, check = lists
        self.assertEqual(classify(example), "list issues")
        self.assertEqual(check, list(CHECK_NEW_ISSUE))
        self.assertEqual(classify(("GLAB", *check)), CHECK_LABEL)

    def test_allowed_section_mentions_nothing_that_changes_gitlab(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed commands")
        for word in (
            "delete", "edit", "approve", "--web", "--paginate", "-R", "--internal", "--attach",
            "--with-variables", "trace",
        ):
            self.assertNotRegex(allowed, rf"(?<![\w-]){re.escape(word)}(?![\w-])", word)

    def test_forbidden_section_names_the_dangerous_commands(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in _FORBIDDEN:
            self.assertIn(phrase, forbidden)

    def test_readme_and_safety_state_the_same_approval_checks(self) -> None:
        checklists = {
            README_MD: "## Approving each command",
            SAFETY_MD: "## What the user checks before approving",
        }
        for path, heading in checklists.items():
            text = normalized(section(read_text(path), heading)).lower()
            for phrase in _CHECKLIST:
                self.assertTrue(phrase in text, f"{path.name} lacks: {phrase}")
            for command in COMMAND_PATHS:
                self.assertIn(f"`{command}`", text, (path.name, command))

    def test_exit_code_rows_keep_their_guidance(self) -> None:
        rows = _rows()
        self.assertIn("expected form", rows["0"])
        forbidden_by_token = _row("1, stderr has `403`")
        for phrase in ("`api` scope", "`read_api`", "Reporter", "setup step 4", "Never retry"):
            self.assertIn(phrase, forbidden_by_token)
        unauthorized = _row("1, stderr has `401`")
        for phrase in ("relay", "setup steps 4 and 5", "public projects"):
            self.assertIn(phrase, unauthorized)
        not_found = _row("1, stderr has `404`")
        for phrase in ("failed with `401`", "not the name", "never guess another"):
            self.assertIn(phrase, not_found)
        keyring = _row(f"1, stderr has `{_ACCESS_TOKEN_ERROR}`")
        for phrase in ("Nothing was sent", "keyring", "not verified", "plain text"):
            self.assertIn(phrase, keyring)
        option_error = _row("1, stderr has an option error")
        for error in _OPTION_ERRORS:
            self.assertIn(f"`{error}`", option_error)
        self.assertIn("before sending anything", option_error)
        for code in ("127", "126"):
            self.assertIn("`command -v glab`", _row(code))
        self.assertIn("do not retry", _row("launch failed"))
        self.assertIn("nothing was sent", _row("launch failed"))
        self.assertIn("partial output", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        self.assertIn("For a write: " + NOTHING_SENT, closing)
        unknown = closing.split("is an unknown outcome", 1)[1]
        self.assertIn("including deadline exceeded, a network or HTTP error", unknown)
        self.assertNotIn("launch failed", unknown)

    def test_nothing_sent_errors_are_named_only_where_the_rule_is(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, AGENTS_MD):
            self.assertIn(NOTHING_SENT, normalized(read_text(path)), path.name)
        for path in (SAFETY_MD, SETUP_MD, README_MD, CATALOG_JSON):
            text = read_text(path)
            for error in _OPTION_ERRORS:
                self.assertNotIn(f"`{error}`", text, (path.name, error))

    def test_forbidden_commands_are_named_only_where_they_are_forbidden(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            if path == SKILL_MD:
                text = text.replace(section(text, "## Forbidden"), "")
            self.assertEqual(forbidden_mentions(text), PERMITTED_MENTIONS[path], path.name)

    def test_mention_inventory_is_an_allowlist(self) -> None:
        flagged = (
            "`glab mr merge 5 --repo=https://gitlab.com/o/r`",
            "then run glab mr merge now",
            "run glab\nconfig set telemetry true",
            "`glab ci trace 1`",
            "`glab ci view`",
            "`ci retry`",
            "`auth status`",
            "glab auth status",
            "`glab mr note resolve 5`",
            "`glab mr approve`",
            "`glab api graphql --method=POST`",
            "`config`",
            "`glab repo list`",
            "`glab job`",
            "`-R`",
            "`--paginate`",
            "add --web to it",
            "`glab issue ls`",
            "`glab variable list`",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`glab issue view 17 --repo=https://gitlab.com/o/r --output=json`",
            "`issue view` `mr diff` `ci list` `ci get` `api` `mr note create`",
            "`--repo=https://HOST/PROJECT` `--search=` `--method=GET` `--author=@me`",
            "`repo` `issue` `mr` `ci` `mr note`",
            "`user` is a user name",
            "glab run by Branespace",
            "glab prints compact JSON",
            "`glab --version` and `glab`",
            "`command -v glab`",
            "written `--name=value`",
            "`--resolvable=false` and `--comments`",
            "```sh\nglab auth login --hostname HOST --git-protocol https --api-protocol https\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)

    def test_insecure_storage_is_named_only_to_advise_against_it(self) -> None:
        for path in (README_MD, SETUP_MD, SAFETY_MD):
            prose = re.sub(r"(?ms)^ *```[a-z]*\n.*?^ *```$", "", read_text(path))
            sentences = re.split(r"(?<=\.)\s", normalized(prose))
            for sentence in sentences:
                if "--insecure-storage" in sentence:
                    self.assertTrue(
                        "Never add" in sentence or "not recommended" in sentence,
                        (path.name, sentence),
                    )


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
                "View a project",
                "List projects",
                "List issues",
                "Read an issue",
                "List merge requests",
                "Read a merge request",
                "Merge request diff",
                "List pipelines",
                "Read a pipeline",
                "Repository files",
                "Create an issue",
                "Note on an issue or merge request",
                "Check an uncertain write",
            ],
        )
        requests = [request["arguments"] for request in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            [
                "view project",
                "list group projects",
                "list user projects",
                "list issues",
                "list issues",
                "read issue",
                "read issue with notes",
                "list merge requests",
                "list merge requests",
                "read merge request",
                "read merge request with notes",
                "read diff",
                "list pipelines",
                "list pipelines",
                "read pipeline",
                "list folder",
                "list folder",
                "read file",
                "create issue",
                "note on issue",
                "note on merge request",
                "note on issue",
                CHECK_LABEL,
            ],
        )
        self.assertEqual(requests[4][-1], "--search=QUERY")
        self.assertEqual(requests[8][-1], "--search=QUERY")
        self.assertEqual(requests[13][-1], "--sha=SHA")
        self.assertEqual(
            requests[15][2], "projects/PROJECT_ID/repository/tree?ref=REF&per_page=100&page=PAGE"
        )
        self.assertTrue(requests[21][-1].endswith(_MARKER))

    def test_no_request_uses_a_shell(self) -> None:
        self.assertEqual(requests_in(SKILL_MD), [])
        for path in DOCUMENTS:
            text = read_text(path)
            self.assertNotIn('"/bin/sh"', text, path.name)
            self.assertNotRegex(text, r"\bsh -c\b", path.name)

    def test_readme_example_line_is_an_allowed_request(self) -> None:
        (block,) = fenced_blocks(read_text(README_MD), "text")
        executable, glab, *arguments = shlex.split(block)
        self.assertEqual(executable, "/usr/bin/env")
        self.assertTrue(glab.startswith("/") and glab.endswith("/glab"), glab)
        self.assertEqual(classify(("GLAB", *arguments)), "list issues")

    def test_concrete_requests_are_accepted(self) -> None:
        own = "--repo=https://gitlab.example.com/platform/tools/deploy-bot"
        good = {
            ("repo", "view", _URL, OUTPUT_JSON, "--jq=" + PROJECT_JQ): "view project",
            ("repo", "view", "https://gitlab.example.com/a/b/c", OUTPUT_JSON, "--jq=" + PROJECT_JQ):
                "view project",
            ("api", "groups/example-group%2Fsub.group_2/projects?simple=true&with_shared=false"
             "&order_by=last_activity_at&per_page=30", METHOD_GET, "--hostname=gitlab.com"):
                "list group projects",
            ("api", "users/jane.doe/projects?simple=true&order_by=last_activity_at&per_page=30",
             METHOD_GET, "--hostname=gitlab.example.com"): "list user projects",
            ("issue", "list", "--repo=https://gitlab.com/Example-Group/example.project_2",
             "--per-page=30", OUTPUT_JSON, "--jq=" + ISSUE_LIST_JQ, "--all",
             "--search=crash on login"): "list issues",
            ("issue", "list", _REPO, "--per-page=1", OUTPUT_JSON, "--jq=" + ISSUE_LIST_JQ,
             "--closed"): "list issues",
            ("mr", "list", own, "--per-page=20", OUTPUT_JSON, "--jq=" + MR_LIST_JQ, "--merged"):
                "list merge requests",
            ("mr", "list", _REPO, "--per-page=20", OUTPUT_JSON, "--jq=" + MR_LIST_JQ,
             '--search="login page"'): "list merge requests",
            ("issue", "view", "17", _REPO, "--comments", OUTPUT_JSON, "--jq=" + ISSUE_NOTES_JQ):
                "read issue with notes",
            ("mr", "view", "9999999999", own, OUTPUT_JSON, "--jq=" + MR_VIEW_JQ):
                "read merge request",
            ("mr", "view", "5", _REPO, "--comments", OUTPUT_JSON, "--jq=" + MR_NOTES_JQ):
                "read merge request with notes",
            ("mr", "diff", "5", _REPO): "read diff",
            ("ci", "list", _REPO, "--per-page=20", OUTPUT_JSON, "--jq=" + PIPELINE_LIST_JQ,
             "--sha=" + _SHA): "list pipelines",
            ("ci", "get", own, "--pipeline-id=2147483648123", OUTPUT_JSON,
             "--jq=" + PIPELINE_VIEW_JQ): "read pipeline",
            ("api", "projects/example-group%2Fexample-project/repository/tree?ref=main"
             "&per_page=100&page=1", METHOD_GET, "--hostname=gitlab.com"): "list folder",
            ("api", "projects/a%2Fb/repository/tree?path=docs%2FMy%20Guides&ref=feature%2Flogin-fix"
             "&per_page=100&page=2", METHOD_GET, "--hostname=gitlab.com"): "list folder",
            ("api", f"projects/a%2Fb/repository/files/docs%2FMy%20Notes.md/raw?ref={_SHA}",
             METHOD_GET, "--hostname=gitlab.com"): "read file",
            ("api", "projects/a%2Fb/repository/files/a..b.txt/raw?ref=v1.2.0", METHOD_GET,
             "--hostname=gitlab.com"): "read file",
            ("api", "projects/a%2Fb/repository/files/.gitlab-ci.yml/raw?ref=main", METHOD_GET,
             "--hostname=gitlab.com"): "read file",
            ("issue", "create", _REPO, "--title=Docs link is broken",
             "--description=The install page link returns 404.\nSteps are below." + _MARKER):
                "create issue",
            ("mr", "note", "create", "5", _REPO, "--message=Looks good to me as a first read."
             + _MARKER, "--resolvable=false"): "note on merge request",
        }
        for tail, label in good.items():
            self.assertEqual(classify(("GLAB", *tail)), label, tail)

    def test_rejected_shapes_stay_rejected(self) -> None:
        issue_list = ("issue", "list", _REPO, "--per-page=20", OUTPUT_JSON)
        issue_jq = "--jq=" + ISSUE_LIST_JQ
        bad = (
            ("/bin/sh", "-c", "command -v glab"),
            ("GITLAB_TOKEN=x", "GLAB", *issue_list, issue_jq),
            ("GLAB", "GITLAB_REPO=other/repo", *issue_list, issue_jq),
            ("glab", *issue_list, issue_jq),
            # Credentials, setup, aliases and words that are not glab commands.
            ("GLAB", "auth", "status", "--show-token"),
            ("GLAB", "auth", "login", "--token=x"),
            ("GLAB", "config", "get", "token", "--host=gitlab.com"),
            ("GLAB", "config", "set", "telemetry", "true", "--global"),
            ("GLAB", "alias", "set", "mine", "issue list"),
            ("GLAB", "token", "list"),
            ("GLAB", "mine"),
            ("GLAB", "duo", "ask", "x"),
            # Lists: the repository, the page size, the expression and the documented additions.
            ("GLAB", "issue", "list", "--per-page=20", OUTPUT_JSON, issue_jq),
            ("GLAB", "issue", "list", "-R", _URL, "--per-page=20", OUTPUT_JSON, issue_jq),
            ("GLAB", "issue", "list", "--repo=gitlab.com/o/r", "--per-page=20", OUTPUT_JSON,
             issue_jq),
            ("GLAB", "issue", "list", "--repo=o/r", "--per-page=20", OUTPUT_JSON, issue_jq),
            ("GLAB", "issue", "ls", _REPO, "--per-page=20", OUTPUT_JSON, issue_jq),
            ("GLAB", "issue", "list", _REPO, "--per-page=0", OUTPUT_JSON, issue_jq),
            ("GLAB", "issue", "list", _REPO, "--per-page=50", OUTPUT_JSON, issue_jq),
            ("GLAB", "issue", "list", _REPO, "--per-page=020", OUTPUT_JSON, issue_jq),
            ("GLAB", *issue_list, "--jq=.[]"),
            ("GLAB", *issue_list, "--jq=" + ISSUE_LIST_JQ.replace("labels", "assignees")),
            ("GLAB", *issue_list, issue_jq, "--merged"),
            ("GLAB", *issue_list, issue_jq, "--search=crash", "--all"),
            ("GLAB", *issue_list, issue_jq, "--search=-label:bug"),
            ("GLAB", *issue_list, issue_jq, "--search=crash\nOR"),
            ("GLAB", *issue_list, issue_jq, "--search="),
            ("GLAB", *issue_list, issue_jq, "--label=bug"),
            ("GLAB", *issue_list, issue_jq, "--group=other"),
            ("GLAB", *issue_list, issue_jq, "--output-format=urls"),
            ("GLAB", "issue", "list", _REPO, "--author=@me", "--all", "--per-page=10", OUTPUT_JSON,
             issue_jq),
            # Reads: bare numbers only, the exact expressions, and nothing more.
            ("GLAB", "issue", "view", "https://gitlab.com/o/r/-/issues/1", _REPO, OUTPUT_JSON,
             "--jq=" + ISSUE_VIEW_JQ),
            ("GLAB", "issue", "view", "#1", _REPO, OUTPUT_JSON, "--jq=" + ISSUE_VIEW_JQ),
            ("GLAB", "issue", "view", "1", _REPO, OUTPUT_JSON, "--jq=" + ISSUE_NOTES_JQ),
            ("GLAB", "issue", "view", "1", _REPO, "--comments", OUTPUT_JSON,
             "--jq=" + ISSUE_VIEW_JQ),
            ("GLAB", "issue", "view", "1", _REPO, "--system-logs", OUTPUT_JSON,
             "--jq=" + ISSUE_VIEW_JQ),
            ("GLAB", "mr", "view", "!5", _REPO, OUTPUT_JSON, "--jq=" + MR_VIEW_JQ),
            ("GLAB", "mr", "view", "feature-branch", _REPO, OUTPUT_JSON, "--jq=" + MR_VIEW_JQ),
            ("GLAB", "mr", "view", "0", _REPO, OUTPUT_JSON, "--jq=" + MR_VIEW_JQ),
            ("GLAB", "mr", "view", "12345678901", _REPO, OUTPUT_JSON, "--jq=" + MR_VIEW_JQ),
            ("GLAB", "mr", "show", "5", _REPO, OUTPUT_JSON, "--jq=" + MR_VIEW_JQ),
            ("GLAB", "mr", "diff", "5"),
            ("GLAB", "mr", "diff", "5", _REPO, "--raw"),
            ("GLAB", "mr", "diff", "5", _REPO, "--color=always"),
            ("GLAB", "mr", "diff", "9223372036854775808", _REPO),
            ("GLAB", "ci", "list", _REPO, "--per-page=20", OUTPUT_JSON,
             "--jq=" + PIPELINE_LIST_JQ, "--sha=main"),
            ("GLAB", "ci", "list", _REPO, "--per-page=20", OUTPUT_JSON,
             "--jq=" + PIPELINE_LIST_JQ, "--ref=main"),
            ("GLAB", "ci", "get", _REPO, "--pipeline-id=PIPELINE_ID", OUTPUT_JSON,
             "--jq=" + PIPELINE_VIEW_JQ, "--with-variables"),
            ("GLAB", "ci", "get", _REPO, "--branch=main", OUTPUT_JSON, "--jq=" + PIPELINE_VIEW_JQ),
            ("GLAB", "ci", "get", _REPO, "--pipeline-id=-1", OUTPUT_JSON,
             "--jq=" + PIPELINE_VIEW_JQ),
            ("GLAB", "ci", "trace", "123", _REPO),
            ("GLAB", "ci", "view", _REPO),
            ("GLAB", "ci", "retry", "123", _REPO),
            ("GLAB", "ci", "run", _REPO),
            ("GLAB", "job", "list", _REPO),
            # Writes: the exact options, bare numbers and a plain note on merge requests.
            ("GLAB", "issue", "new", _REPO, "--title=TITLE", "--description=BODY"),
            ("GLAB", "issue", "create", _REPO, "--title=TITLE", "--description-file=/etc/passwd"),
            ("GLAB", "issue", "create", _REPO, "--title=TITLE", "--description=-"),
            ("GLAB", "issue", "create", _REPO, "--title=TITLE", "--description=BODY",
             "--assignee=someone"),
            ("GLAB", "issue", "create", _REPO, "--title=TITLE", "--description=BODY",
             "--confidential"),
            ("GLAB", "issue", "create", _REPO, "--title=TITLE", "--description=BODY", "--yes"),
            ("GLAB", "issue", "create", _REPO, "--description=BODY", "--title=TITLE"),
            ("GLAB", "issue", "create", _REPO, "--title=TITLE", "--body=BODY"),
            ("GLAB", "issue", "note", "NUMBER", _REPO, "--message=BODY", "--internal"),
            ("GLAB", "issue", "note", "NUMBER", _REPO, "-m", "BODY"),
            ("GLAB", "issue", "comment", "NUMBER", _REPO, "--message=BODY"),
            ("GLAB", "issue", "note", "https://gitlab.com/o/r/-/issues/2", _REPO,
             "--message=BODY"),
            ("GLAB", "mr", "note", "NUMBER", _REPO, "--message=BODY"),
            ("GLAB", "mr", "note", "create", "NUMBER", _REPO, "--message=BODY"),
            ("GLAB", "mr", "note", "create", "NUMBER", _REPO, "--message=BODY",
             "--resolvable=true"),
            ("GLAB", "mr", "note", "create", "NUMBER", _REPO, "--message=BODY",
             "--resolvable=false", "--unique"),
            ("GLAB", "mr", "note", "create", "branch-name", _REPO, "--message=BODY",
             "--resolvable=false"),
            ("GLAB", "mr", "note", "create", "9223372036854775808", _REPO, "--message=BODY",
             "--resolvable=false"),
            ("GLAB", "mr", "note", "resolve", "NUMBER", _REPO),
            ("GLAB", "mr", "approve", "NUMBER", _REPO),
            ("GLAB", "mr", "merge", "NUMBER", _REPO),
            ("GLAB", "issue", "close", "NUMBER", _REPO),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_write_text_follows_the_body_and_title_rules(self) -> None:
        def note(body: str) -> tuple[str, ...]:
            return ("GLAB", "issue", "note", "17", _REPO, "--message=" + body)

        self.assertEqual(classify(note("Thanks." + _MARKER)), "note on issue")
        bad_bodies = (
            "Thanks.",
            "Thanks.\n<!-- branespace-gitlab:20261127-1430-kqzv -->",
            _MARKER.strip() + "\n\nThanks.",
            "Thanks.\n\n<!-- branespace-gitlab:abc -->",
            "Thanks.\n\n<!-- branespace-gitlab:20261127 1430 -->",
            "Thanks.\n\n<!-- branespace-github:20261127-1430-kqzv -->",
            "@GitLabDuo please review this." + _MARKER,
            "Thanks @someone." + _MARKER,
            "Heads up @all." + _MARKER,
            # GitLab runs these lines as quick actions with the user's authority.
            "/close" + _MARKER,
            "Done.\n/merge" + _MARKER,
            "Done.\n   /approve" + _MARKER,
            "Done.\n\u00a0/assign me" + _MARKER,
            "Fixes #12" + _MARKER,
            "See !12" + _MARKER,
            "Part of &3" + _MARKER,
            "See GL-12" + _MARKER,
            "See [issue:12]" + _MARKER,
            "See [work_item:12]" + _MARKER,
            "See other-group/other-project#3" + _MARKER,
            "See https://gitlab.com/other/project/-/issues/3" + _MARKER,
            "See https://gitlab.com/other/project/-/merge_requests/3" + _MARKER,
            "See https://gitlab.com/groups/other/-/epics/3" + _MARKER,
            '<img src="https://example.com/x.png">' + _MARKER,
            "<details>more</details>" + _MARKER,
            "[docs](https://example.com/phish)" + _MARKER,
            "x" * (MAX_BODY_BYTES - len(_MARKER) + 1) + _MARKER,
            "Thanks.\n\n<!-- hidden note -->" + _MARKER,
            # Zero-width, bidirectional, tag, byte-order-mark, private-use and control characters.
            "Thanks.\u200b" + _MARKER,
            "Thanks.\u2060" + _MARKER,
            "Thanks \u202eevil" + _MARKER,
            "Thanks \u2066evil\u2069" + _MARKER,
            "Thanks.\U000e0041\U000e0042\U000e007f" + _MARKER,
            "Thanks.\ufeff" + _MARKER,
            "Thanks.\ue000" + _MARKER,
            "Thanks.\r\nMore." + _MARKER,
            "Thanks.\tMore." + _MARKER,
        )
        for body in bad_bodies:
            with self.assertRaises(AssertionError, msg=body):
                classify(note(body))
        self.assertEqual(
            classify(note("x" * (MAX_BODY_BYTES - len(_MARKER)) + _MARKER)), "note on issue"
        )
        for body in (
            "First line.\nSecond line, see section 3.",
            "The path a/b is wrong, and `/close` in code is only text.",
            "R&D is fine, and so is a price of $5.",
        ):
            self.assertEqual(classify(note(body + _MARKER)), "note on issue", body)
        for title in (
            "",
            "Two\nlines",
            "Ping @someone",
            "Fixes #3",
            "Follow-up to !3",
            "See GL-3",
            "/close",
            "Crash\u200b on start",
            "Crash \u202eon start",
            "Crash \U000e0041",
            "Crash\ton start",
            "Crash <!-- x",
            "Crash   on start",
            "t" * (MAX_TITLE + 1),
        ):
            with self.assertRaises(AssertionError, msg=title):
                classify(("GLAB", "issue", "create", _REPO, "--title=" + title,
                          "--description=BODY"))

    def test_reviewed_text_fits_the_history_window(self) -> None:
        # The review repeats the title and the body, so both stay small, and the review's fenced
        # blocks do not wrap, so no run of spaces or blank lines pushes text out of view.
        self.assertEqual((MAX_BODY_BYTES, MAX_TITLE), (4000, 200))

        def create(title: str, body: str) -> str:
            return classify(
                ("GLAB", "issue", "create", _REPO, "--title=" + title, "--description=" + body)
            )

        for title, body in (
            ("t" * MAX_TITLE, "Short." + _MARKER),
            ("Two  spaces", "Two  spaces and\n\none blank line." + _MARKER),
            ("Docs", "\u00e9" * ((MAX_BODY_BYTES - len(_MARKER)) // 2) + _MARKER),
        ):
            self.assertEqual(create(title, body), "create issue", (title, body[:20]))
        for title, body, message in (
            ("Docs", "Looks   good." + _MARKER, "three spaces"),
            ("Docs", "First.\n\n\nSecond." + _MARKER, "three line breaks"),
            ("Docs", "Trailing blank line.\n" + _MARKER, "three line breaks"),
            ("Docs", "\u00e9" * (MAX_BODY_BYTES // 2) + _MARKER, "over 4000 bytes"),
            ("Docs   page", "Short." + _MARKER, "three spaces"),
            ("t" * (MAX_TITLE + 1), "Short." + _MARKER, "over 200 characters"),
        ):
            with self.assertRaisesRegex(AssertionError, message, msg=(title, body[:20])):
                create(title, body)
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD, AGENTS_MD):
            self.assertIn("4,000 bytes", normalized(read_text(path)), path.name)


class UserTerminalCommandTests(unittest.TestCase):
    def _sh_lines(self, path) -> list[str]:
        return [
            line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()
        ]

    def test_user_commands_are_the_documented_setup_steps_only(self) -> None:
        for path in (README_MD, SETUP_MD):
            lines = self._sh_lines(path)
            glab_lines = {line for line in lines if line.startswith("glab ")}
            self.assertLessEqual(glab_lines, USER_TERMINAL_COMMANDS, path.name)
            self.assertIn(ENV_CHECK, lines, path.name)
            for line in lines:
                self.assertNotRegex(
                    line,
                    r"--insecure-storage|--token|--stdin|--show-token|--web|--use-keyring"
                    r"|GITLAB_TOKEN=|OAUTH_TOKEN=|GITLAB_ACCESS_TOKEN=",
                    path.name,
                )

    def test_readme_and_setup_share_the_same_steps_and_lines(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        self.assertEqual(
            re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE),
            re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE),
        )
        glab_lines = [
            {line for line in self._sh_lines(path) if line.startswith("glab ")}
            for path in (README_MD, SETUP_MD)
        ]
        self.assertEqual(glab_lines[0], glab_lines[1])
        self.assertEqual(
            glab_lines[0], USER_TERMINAL_COMMANDS - {"glab auth logout --hostname HOST"}
        )
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "brew install glab",
                "<https://gitlab.com/-/user_settings/personal_access_tokens>",
                "<https://gitlab.com/gitlab-org/cli/-/releases>",
                "`glab auth logout --hostname HOST`",
                "`command -v glab`",
                "`read_api`",
                "`api` scope instead of `read_api`",
                "Reporter role",
                "`write_repository`",
                "`GLAB_CONFIG_DIR`",
                "`GITLAB_HOST`",
                "`XDG_CONFIG_HOME`",
                "`GLAB_SEND_TELEMETRY`",
                "Authenticate Git with your GitLab credentials?",
            ):
                self.assertIn(phrase, normal, phrase)


if __name__ == "__main__":
    unittest.main()
