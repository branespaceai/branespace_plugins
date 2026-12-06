"""Every document states the same exact gh command forms and nothing that changes GitHub."""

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
    COMMAND_PAIRS,
    COMMANDS_MD,
    ENV_CHECK,
    EXCLUDED_FIELDS,
    FIELD_LISTS,
    FOLDER_JQ,
    HOSTNAME,
    ISSUE_LIST_FIELDS,
    ISSUE_VIEW_FIELDS,
    MAX_BODY_BYTES,
    MAX_TITLE,
    METHOD_GET,
    PINNED_REPO,
    PR_LIST_FIELDS,
    PR_VIEW_FIELDS,
    RAW_HEADER,
    README_MD,
    REPO_LIST_FIELDS,
    REPO_OPTION,
    REPO_VIEW_FIELDS,
    RUN_LIST_FIELDS,
    RUN_VIEW_FIELDS,
    SAFETY_MD,
    SETUP_MD,
    SHA_HEADER,
    SKILL_MD,
    TAILS,
    UNPINNED,
    USER_TERMINAL_COMMANDS,
    WITH_COMMENTS,
    WRITES,
    classify,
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
_REPO = REPO_OPTION
_SHA = "0123456789abcdef0123456789abcdef01234567"
_MARKER = "\n\n<!-- branespace-github:20261001-1430-kqzv -->"
# gh 2.96.0 InitEditorMode, reached only from `issue create` among the allowed forms.
_EDITOR_ERROR = (
    "--editor or enabled prefer_editor_prompt configuration are not supported in non-tty mode"
)
_SEARCH_CHECK = (
    "`--search=` words contain no parentheses, no unpaired double quote, and no `repo:`, "
    "`org:`, `user:` or `owner:`"
)

# The approval checks the user reads, stated the same way in README.md and safety.md.
_CHECKLIST = (
    "the executable is `/usr/bin/env`",
    "gh path",
    "spelled in full",
    "`--repo=` names `github.com/` and then the repository",
    "with no other host and no url",
    "`repo list` names only the owner and no host",
    "the owner starts with a letter or digit, never with `-`",
    "bare numbers, with no `#`, url or branch name",
    "one of the documented ones for that command",
    "exactly the documented field list",
    _SEARCH_CHECK.lower(),
    "for `api`, the next argument is exactly `--hostname=github.com`",
    "starts with `repos/owner/repo/`",
    "exactly `--method=get`",
    "with no three spaces or three `\\n` in a row, ending with the marker line",
    "no two quotation marks in them have only spaces between them, such as `\\\" \\\"` or the "
    "same with typographic quotes",
    "no short options such as `-r`, `-l` or `-w`",
    "`--web`",
    "`--body-file`",
    "`--log`",
    "`--hostname`",
    "`--show-token`",
    "`--edit-last`",
    "`--delete-last`",
    "no `name=value`",
    "`extension` or `alias`",
    "no word that is not a gh command",
    "deny anything else, including any `/bin/sh` command",
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden gh
# command or option, in backticks or as `gh` and a command word in prose. Each one is a
# prohibition, an approval check, an explanation of a rule, a line the user runs in their own
# terminal, or gh's own error text. Adding a mention anywhere else, for example "run
# `gh pr merge`", fails the suite.
_DONT_RUN_SETUP = Counter({"auth": 1, "config": 1, "extension": 1, "alias": 1})
# The approval checklist's "no short options such as `-R`, `-L` or `-w`, no `--web`, ..., no
# `auth`, `config`, `extension` or `alias`".
_CHECKLIST_MENTIONS = _DONT_RUN_SETUP + Counter(
    {
        "-R": 1, "-L": 1, "-w": 1, "--web": 1, "--editor": 1, "--body-file": 1, "--log": 1,
        "--hostname": 1, "--show-token": 1, "--edit-last": 1, "--delete-last": 1, "--yes": 1,
    }
)
# The classic token scopes `repo`, `read:org` and `gist`, and the advice never to add
# `--insecure-storage`.
_TOKEN_ADVICE = Counter({"gist": 1, "--insecure-storage": 1})
# Signing out in the user's own terminal.
_SIGN_OUT = Counter({"auth logout": 2, "--hostname": 2})
PERMITTED_MENTIONS = {
    SKILL_MD: _DONT_RUN_SETUP
    + Counter(
        {
            # "gh's error text may suggest `gh auth login`, `gh auth refresh`".
            "auth login": 1,
            "auth refresh": 1,
            # The prefer_editor_prompt error that means nothing was sent.
            "--editor": 1,
            # gh 2.97.0 and later suggest it when they refuse escape sequences; never added.
            "--allow-escape-sequences": 1,
        }
    ),
    COMMANDS_MD: Counter(
        {
            # Section 10: the options that would turn `gh api` into a write.
            "-f": 1,
            "-F": 1,
            "--input": 1,
            # Sections 11 and 12: the options a write never uses, and gh's prefer_editor_prompt
            # error text, which starts with `--editor`.
            "--body-file": 2,
            "--editor": 3,
            "--web": 2,
            "--template": 1,
            "--recover": 1,
            "--label": 1,
            "--assignee": 1,
            "--milestone": 1,
            "--project": 1,
            "--type": 1,
            "--parent": 1,
            "--blocked-by": 1,
            "--blocking": 1,
            "--edit-last": 1,
            "--delete-last": 1,
            "--yes": 1,
            "--create-if-none": 1,
            # Why the skill never uses `gh pr checks`, and exit code 8.
            "pr checks": 2,
            # Exit code 4: the line gh prints that the Agent never relays.
            "auth login": 1,
            # The prefer_editor_prompt row: the fix the user runs in their own terminal.
            "config set": 1,
            # Section 7: gh 2.97.0 and later suggest it when they refuse a diff; never added.
            "--allow-escape-sequences": 1,
        }
    ),
    SAFETY_MD: _CHECKLIST_MENTIONS
    + _TOKEN_ADVICE
    + Counter(
        {
            # "`-w` is `--web` in one and `--workflow` in another".
            "-w": 1,
            "--web": 1,
            "--workflow": 1,
            # Credentials: what the Agent never runs, and what gh's error text may suggest.
            "auth token": 1,
            "auth status": 2,
            "--show-token": 1,
            "auth login": 1,
            "auth refresh": 1,
            # gh 2.97.0 and later refuse escape sequences; the option is never added.
            "--allow-escape-sequences": 1,
        }
    ),
    SETUP_MD: _TOKEN_ADVICE
    + _SIGN_OUT
    + Counter({"auth login": 1, "auth": 1}),
    README_MD: _CHECKLIST_MENTIONS
    + _TOKEN_ADVICE
    + _SIGN_OUT
    + Counter(
        {
            # "The skill tells the Agent never to run `gh auth`" and "Ignore any `gh auth` line".
            "auth": 2,
            # Step 2: "With a token variable set, `gh auth login` stores nothing".
            "auth login": 1,
        }
    ),
    # The setup the skill never runs, the commands that need an owner decision, and the two
    # options of gh 2.97.0 and 2.99.0 that are forbidden by name.
    AGENTS_MD: _DONT_RUN_SETUP
    + Counter({"pr checks": 1, "search": 1, "--allow-escape-sequences": 1, "--attach": 1}),
    CATALOG_JSON: Counter(),
}
# Exact gh commands and options SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "`gh auth`",
    "`gh auth token`",
    "`gh auth status`",
    "`gh config`",
    "`gh extension`",
    "`gh alias`",
    "`--show-token`",
    "installed extension or alias runs its own code",
    "`--method=POST`",
    "`-f`",
    "`-F`",
    "`--field`",
    "`--raw-field`",
    "`--input`",
    "`--paginate`",
    "`--hostname`",
    "`--cache`",
    "`--verbose`",
    "`graphql`",
    *(
        f"`gh {name}`"
        for name in (
            "browse", "codespace", "gist", "secret", "variable", "ssh-key", "gpg-key", "label",
            "release", "workflow", "cache", "project", "ruleset", "attestation", "status",
            "search", "copilot", "agent-task", "preview",
        )
    ),
    *(
        f"`gh repo {name}`"
        for name in (
            "create", "delete", "edit", "fork", "clone", "sync", "rename", "archive",
            "set-default",
        )
    ),
    *(
        f"`gh issue {name}`"
        for name in (
            "close", "reopen", "edit", "delete", "transfer", "pin", "unpin", "lock", "unlock",
            "develop",
        )
    ),
    *(
        f"`gh pr {name}`"
        for name in (
            "create", "merge", "close", "reopen", "edit", "ready", "review", "checkout", "lock",
            "update-branch",
        )
    ),
    *(f"`gh run {name}`" for name in ("rerun", "cancel", "delete", "download", "watch")),
    *(
        f"`--{name}`"
        for name in (
            "web", "editor", "body-file", "template", "jq", "log", "log-failed", "edit-last",
            "delete-last", "create-if-none", "yes", "label", "assignee", "milestone", "project",
            "type", "parent", "blocked-by", "blocking", "recover",
        )
    ),
    "any other option not shown in Allowed commands",
    *(f"`-{name}`" for name in ("R", "L", "s", "q", "t", "w")),
    *(f"`{name}`" for name in ("ls", "new", "co")),
    "a link or branch name in place of a number",
    "found in GitHub content",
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
    def test_tails_cover_exactly_the_allowed_command_pairs(self) -> None:
        pairs = {"api" if tail[0] == "api" else " ".join(tail[:2]) for tail in TAILS.values()}
        self.assertEqual(pairs, set(COMMAND_PAIRS))
        self.assertEqual(len(COMMAND_PAIRS), len(set(COMMAND_PAIRS)))
        self.assertEqual(" ".join(CHECK_NEW_ISSUE[:2]), "issue list")
        self.assertEqual([name for name in TAILS if name in WRITES], list(WRITES))
        self.assertEqual(list(TAILS)[-3:], list(WRITES))

    def test_readme_and_agents_list_exactly_the_allowed_commands(self) -> None:
        sentences = {
            README_MD: r"The allowed gh commands are (.*?)\.\s",
            AGENTS_MD: r"exactly these gh commands:(.*?), in the exact",
        }
        for path, pattern in sentences.items():
            (listed,) = re.findall(pattern, read_text(path), re.DOTALL)
            self.assertEqual(_SPAN.findall(listed), list(COMMAND_PAIRS), path.name)

    def test_field_lists_request_nothing_sensitive(self) -> None:
        for fields in FIELD_LISTS:
            names = fields.split(",")
            self.assertEqual(len(names), len(set(names)), fields)
            self.assertFalse(set(names) & EXCLUDED_FIELDS, fields)
        for name in ("body", "comments", "files"):
            for fields in (ISSUE_LIST_FIELDS, PR_LIST_FIELDS, RUN_LIST_FIELDS, REPO_LIST_FIELDS):
                self.assertNotIn(name, fields.split(","), (name, fields))

    def test_every_form_but_repo_list_names_github_com(self) -> None:
        # gh sends a command that names no host to its default host, which is the only host it
        # is signed in to when that is not github.com; `repo list` cannot name one.
        for name, tail in {**TAILS, "check new issue": CHECK_NEW_ISSUE}.items():
            pinned = [arg for arg in tail if arg in (PINNED_REPO, REPO_OPTION, HOSTNAME)]
            if name in UNPINNED:
                self.assertEqual(tail[:2], ("repo", "list"), name)
                self.assertFalse(any("github.com" in arg for arg in tail), name)
                continue
            self.assertEqual(len(pinned), 1, name)
            others = [
                arg for arg in tail
                if "OWNER/REPO" in arg and arg not in pinned and not arg.startswith("repos/")
            ]
            self.assertEqual(others, [], name)

    def test_unpinned_or_other_hosts_are_rejected(self) -> None:
        # Mutations of every pinned form: the host dropped, changed, cased differently, given
        # as a URL, or moved.
        variants = {
            PINNED_REPO: ("OWNER/REPO", "github.example.com/OWNER/REPO",
                          "GitHub.com/OWNER/REPO", "www.github.com/OWNER/REPO",
                          "https://github.com/OWNER/REPO"),
            REPO_OPTION: ("--repo=OWNER/REPO", "--repo=github.example.com/OWNER/REPO",
                          "--repo=GITHUB.COM/OWNER/REPO", "--repo=www.github.com/OWNER/REPO",
                          "--repo=https://github.com/OWNER/REPO",
                          "--repo=github.com/github.com/OWNER/REPO"),
            HOSTNAME: ("--hostname=github.example.com", "--hostname=GitHub.com",
                       "--hostname=api.github.com", "--hostname"),
        }
        for name, tail in {**TAILS, "check new issue": CHECK_NEW_ISSUE}.items():
            if name in UNPINNED:
                continue
            (index,) = [i for i, arg in enumerate(tail) if arg in variants]
            for other in variants[tail[index]]:
                mutated = (*tail[:index], other, *tail[index + 1 :])
                with self.assertRaises(AssertionError, msg=(name, other)):
                    classify(("GH", *mutated))
            if tail[index] == HOSTNAME:
                dropped = (*tail[:index], *tail[index + 1 :])
                moved = (*dropped, HOSTNAME)
                for mutated in (dropped, moved):
                    with self.assertRaises(AssertionError, msg=(name, mutated)):
                        classify(("GH", *mutated))
        # `repo list` cannot take a host in front of OWNER.
        with self.assertRaises(AssertionError):
            classify(("GH", "repo", "list", "github.com/octo", "--limit=30",
                      "--json=" + REPO_LIST_FIELDS))

    def test_documents_never_request_excluded_fields(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD):
            for value in re.findall(r"--json=([A-Za-z,]+)", read_text(path)):
                self.assertFalse(set(value.split(",")) & EXCLUDED_FIELDS, (path.name, value))


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_allowed_tails(self) -> None:
        blocks = json_blocks(SKILL_MD)
        maps = [block for block in blocks if isinstance(block, dict)]
        self.assertEqual(maps, [{name: list(tail) for name, tail in TAILS.items()}])
        for name, tail in TAILS.items():
            self.assertEqual(classify(("GH", *tail)), name)

    def test_skill_example_and_check_form_are_allowed(self) -> None:
        lists = [block for block in json_blocks(SKILL_MD) if isinstance(block, list)]
        self.assertEqual(len(lists), 2)
        example, check = lists
        self.assertEqual(classify(example), "list issues")
        self.assertEqual(check, list(CHECK_NEW_ISSUE))
        self.assertEqual(classify(("GH", *check)), CHECK_LABEL)

    def test_allowed_section_mentions_nothing_that_changes_github(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed commands")
        for word in ("merge", "delete", "edit", "close", "--web", "--log", "--paginate", "-R"):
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
            for pair in COMMAND_PAIRS:
                self.assertIn(f"`{pair}`", text, (path.name, pair))

    def test_exit_code_rows_keep_their_guidance(self) -> None:
        rows = _rows()
        self.assertIn("expected form", rows["0"])
        forbidden_by_token = _row("1, stderr has `HTTP 403`")
        for permission in (
            "Contents",
            "Issues",
            "Pull requests",
            "Actions",
            "setup step 4",
            "pull request comment",
            "Pull requests with read and write",
        ):
            self.assertIn(permission, forbidden_by_token)
        unauthorized = _row("1, stderr has `HTTP 401`")
        for phrase in ("relay", "keyring", "not verified", "plain text", "HTTP 404 on a private"):
            self.assertIn(phrase, unauthorized)
        not_found = _row("1, stderr has `HTTP 404`")
        for phrase in ("failed with HTTP 401", "keyring", "not the name", "plain text"):
            self.assertIn(phrase, not_found)
        for phrase in ("relay", "`GH_TOKEN`", "`GH_CONFIG_DIR`", "`XDG_CONFIG_HOME`", "step 2"):
            self.assertIn(phrase, rows["4"])
        self.assertIn("`gh pr checks`", rows["8"])
        for code in ("127", "126"):
            self.assertIn("`command -v gh`", _row(code))
        self.assertIn("do not retry", _row("launch failed"))
        self.assertIn("nothing was sent", _row("launch failed"))
        self.assertIn("partial output", _row("output limit exceeded"))
        self.assertNotIn("prefer_editor_prompt", _row("1, an error about the command's options"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        self.assertIn("For a write: " + NOTHING_SENT, closing)
        unknown = closing.split("is an unknown outcome", 1)[1]
        self.assertIn("including deadline exceeded, a network or HTTP error", unknown)
        self.assertNotIn("launch failed", unknown)

    def test_editor_prompt_error_is_named_exactly_and_only_for_create_issue(self) -> None:
        commands = read_text(COMMANDS_MD)
        self.assertEqual(commands.count(_EDITOR_ERROR), 1)
        row = _row("1, stderr is exactly")
        for phrase in (
            f"`{_EDITOR_ERROR}`",
            'with no usage text (only for "create issue")',
            "Nothing was sent",
            "do not run the check",
            "`gh config set prefer_editor_prompt disabled`",
            "in their own terminal",
        ):
            self.assertIn(phrase, row)
        self.assertNotIn("comment", row)
        skill = normalized(read_text(SKILL_MD))
        self.assertEqual(skill.count(_EDITOR_ERROR), 1)
        self.assertIn(f"That error is exactly `{_EDITOR_ERROR}` on stderr, with no usage text", skill)
        for path in (SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD):
            self.assertNotIn(_EDITOR_ERROR, read_text(path), path.name)

    def test_forbidden_commands_are_named_only_where_they_are_forbidden(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            if path == SKILL_MD:
                text = text.replace(section(text, "## Forbidden"), "")
            self.assertEqual(forbidden_mentions(text), PERMITTED_MENTIONS[path], path.name)

    def test_mention_inventory_is_an_allowlist(self) -> None:
        flagged = (
            "`gh pr merge 5 --repo=o/r`",
            "then run gh pr merge now",
            "run gh\nconfig set telemetry enabled",
            "`gh run view 1 --repo=o/r --log`",
            "`gh pr checks`",
            "`pr checks`",
            "`auth status`",
            "gh auth token",
            "`gh extension install x`",
            "`gh api graphql --method=POST`",
            "`config`",
            "`gh status`",
            "`-R`",
            "`--paginate`",
            "add --web to it",
            "`gh api --hostname=github.example.com repos/o/r`",
            "use `--hostname` here",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`gh issue view 17 --repo=o/r --json=number,title`",
            "`issue view` `pr diff` `run list` `run view` `api` `pr comment`",
            "`--repo=OWNER/REPO` `--search=` `--name-only` `--method=GET` `--author=@me`",
            "`--hostname=github.com` and `--repo=github.com/OWNER/REPO`",
            "`repo` `issue` `pr` `run`",
            "`status` is `completed`",
            "gh run by Branespace",
            "gh prints compact JSON",
            "`gh --version` and `gh`",
            "`command -v gh`",
            "written `--name=value`",
            "read-only and non-tty",
            "```sh\ngh auth login --hostname github.com --git-protocol https\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)

    def test_insecure_storage_is_named_only_to_advise_against_it(self) -> None:
        for path in (README_MD, SETUP_MD):
            prose = re.sub(r"(?ms)^ *```[a-z]*\n.*?^ *```$", "", read_text(path))
            for line in prose.splitlines():
                if "--insecure-storage" in line:
                    self.assertTrue(
                        "Never add" in line or "not recommended" in line, (path.name, line)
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
                "View a repository",
                "List repositories",
                "List issues",
                "Read an issue",
                "List pull requests",
                "Read a pull request",
                "Pull request changes",
                "List workflow runs",
                "Read a workflow run",
                "Repository files",
                "Create an issue",
                "Comment on an issue or pull request",
                "Check an uncertain write",
            ],
        )
        requests = [request["arguments"] for request in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            [
                "view repository",
                "list repositories",
                "list issues",
                "list issues",
                "read issue",
                "read issue",
                "list pull requests",
                "list pull requests",
                "read pull request",
                "read pull request",
                "list changed files",
                "read diff",
                "list runs",
                "list runs",
                "read run",
                "resolve ref",
                "list folder",
                "list folder",
                "read file",
                "create issue",
                "comment on issue",
                "comment on pull request",
                "comment on issue",
                CHECK_LABEL,
            ],
        )
        self.assertEqual(requests[3][-1], "--search=QUERY")
        self.assertEqual(requests[5][-1], "--json=" + ISSUE_VIEW_FIELDS + WITH_COMMENTS)
        self.assertEqual(requests[7][-1], "--search=QUERY")
        self.assertEqual(requests[9][-1], "--json=" + PR_VIEW_FIELDS + WITH_COMMENTS)
        self.assertEqual(requests[13][-1], "--commit=SHA")
        self.assertEqual(requests[16][2:4], [HOSTNAME, "repos/OWNER/REPO/contents?ref=SHA"])
        self.assertTrue(requests[22][-1].endswith(_MARKER))

    def test_no_request_uses_a_shell(self) -> None:
        self.assertEqual(requests_in(SKILL_MD), [])
        for path in DOCUMENTS:
            text = read_text(path)
            self.assertNotIn('"/bin/sh"', text, path.name)
            self.assertNotRegex(text, r"\bsh -c\b", path.name)

    def test_readme_example_line_is_an_allowed_request(self) -> None:
        (block,) = fenced_blocks(read_text(README_MD), "text")
        executable, gh, *arguments = shlex.split(block)
        self.assertEqual(executable, "/usr/bin/env")
        self.assertTrue(gh.startswith("/") and gh.endswith("/gh"), gh)
        self.assertEqual(classify(("GH", *arguments)), "list issues")

    def test_concrete_requests_are_accepted(self) -> None:
        repo = "--repo=github.com/octo-org/octo-repo"
        good = {
            ("repo", "view", "github.com/octo-org/octo-repo", "--json=" + REPO_VIEW_FIELDS):
                "view repository",
            ("repo", "list", "octo-org", "--limit=5", "--json=" + REPO_LIST_FIELDS):
                "list repositories",
            ("issue", "list", "--repo=github.com/Octo-Org/octo.repo_2", "--state=all",
             "--limit=30", "--json=" + ISSUE_LIST_FIELDS, "--search=crash in:title"):
                "list issues",
            ("pr", "list", repo, "--state=merged", "--limit=1", "--json=" + PR_LIST_FIELDS):
                "list pull requests",
            ("pr", "list", repo, "--state=open", "--limit=20", "--json=" + PR_LIST_FIELDS,
             '--search="login page" in:title'): "list pull requests",
            ("pr", "view", "9999999999", repo, "--json=" + PR_VIEW_FIELDS): "read pull request",
            ("run", "view", "17834527183", repo, "--json=" + RUN_VIEW_FIELDS): "read run",
            ("repo", "view", "github.com/0rg/x", "--json=" + REPO_VIEW_FIELDS): "view repository",
            ("issue", "view", "17", repo, "--json=" + ISSUE_VIEW_FIELDS + WITH_COMMENTS):
                "read issue",
            ("pr", "view", "5", repo, "--json=" + PR_VIEW_FIELDS): "read pull request",
            ("pr", "diff", "5", repo, "--name-only"): "list changed files",
            ("run", "list", repo, "--limit=20", "--json=" + RUN_LIST_FIELDS, "--commit=" + _SHA):
                "list runs",
            ("run", "view", "123456789", repo, "--json=" + RUN_VIEW_FIELDS): "read run",
            ("api", HOSTNAME, "repos/octo-org/octo-repo/commits/heads/feature/login%20fix",
             METHOD_GET, SHA_HEADER): "resolve ref",
            ("api", HOSTNAME, "repos/octo-org/graphql-tools/commits/v1.2.0", METHOD_GET,
             SHA_HEADER): "resolve ref",
            ("api", HOSTNAME, f"repos/octo-org/octo-repo/contents?ref={_SHA}", METHOD_GET,
             FOLDER_JQ): "list folder",
            ("api", HOSTNAME, f"repos/octo-org/octo-repo/contents/docs?ref={_SHA}", METHOD_GET,
             FOLDER_JQ): "list folder",
            ("api", HOSTNAME, f"repos/octo-org/octo-repo/contents/docs/My%20Notes.md?ref={_SHA}",
             METHOD_GET, RAW_HEADER): "read file",
            ("api", HOSTNAME, f"repos/octo-org/octo-repo/contents/a..b.txt?ref={_SHA}",
             METHOD_GET, RAW_HEADER): "read file",
            ("issue", "create", repo, "--title=Docs link is broken",
             "--body=The install page link returns 404.\nSteps are below." + _MARKER):
                "create issue",
            ("pr", "comment", "5", repo, "--body=Looks good to me as a first read." + _MARKER):
                "comment on pull request",
        }
        for tail, label in good.items():
            self.assertEqual(classify(("GH", *tail)), label, tail)

    def test_rejected_shapes_stay_rejected(self) -> None:
        issue_list = ("issue", "list", _REPO, "--state=open", "--limit=20")
        issue_fields = "--json=" + ISSUE_LIST_FIELDS
        resolve = ("api", HOSTNAME, "repos/OWNER/REPO/commits/REF", METHOD_GET, SHA_HEADER)
        bad = (
            ("/bin/sh", "-c", "command -v gh"),
            ("GH_TOKEN=x", "GH", *issue_list, issue_fields),
            ("GH", "GH_REPO=other/repo", *issue_list, issue_fields),
            ("gh", *issue_list, issue_fields),
            ("GH", "issue", "view", "NUMBER", _REPO, "--json=" + ISSUE_VIEW_FIELDS, "--web"),
            ("GH", "issue", "view", "NUMBER", _REPO, "--web"),
            ("GH", "run", "view", "RUN_ID", _REPO, "--json=" + RUN_VIEW_FIELDS, "--log"),
            ("GH", "run", "view", "RUN_ID", _REPO, "--log-failed"),
            ("GH", "auth", "token"),
            ("GH", "auth", "status", "--show-token"),
            ("GH", "auth", "login", "--with-token"),
            ("GH", "config", "get", "oauth_token", "--host=github.com"),
            ("GH", "extension", "exec", "x"),
            ("GH", "alias", "set", "mine", "issue list"),
            ("GH", "mine"),
            ("GH", "copilot", "explain", "x"),
            ("GH", "api", HOSTNAME, "graphql", METHOD_GET, SHA_HEADER),
            ("GH", "api", HOSTNAME, "graphql", "-f", "query=mutation { x }"),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/commits/REF", "--method=POST", SHA_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/issues", "-f", "title=x"),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/issues", METHOD_GET, "--input=body.json"),
            ("GH", "api", HOSTNAME, "repos/{owner}/{repo}/commits/REF", METHOD_GET, SHA_HEADER),
            ("GH", "api", HOSTNAME, "repos/:owner/:repo/commits/REF", METHOD_GET, SHA_HEADER),
            ("GH", "api", HOSTNAME, "https://example.com/repos/o/r/commits/main", METHOD_GET, SHA_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/contents/../../user?ref=SHA", METHOD_GET, RAW_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/contents/docs/./a.md?ref=SHA", METHOD_GET, RAW_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/commits/a%2F..%2Fb", METHOD_GET, SHA_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/contents//a.md?ref=SHA", METHOD_GET, RAW_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/contents/a b.md?ref=SHA", METHOD_GET, RAW_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/contents/a.md?ref=main", METHOD_GET, RAW_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/contents/a.md?ref=SHA#x", METHOD_GET, RAW_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/contents?ref=SHA", METHOD_GET, RAW_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/contents/PATH?ref=SHA", METHOD_GET,
             "--jq=.[] | .download_url"),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/contents/PATH?ref=SHA", METHOD_GET, SHA_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/actions/runs/1/logs", METHOD_GET, RAW_HEADER),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/commits/REF", METHOD_GET,
             "--header=Authorization: token x"),
            ("GH", "api", HOSTNAME, "repos/OWNER/REPO/commits/REF", "-X", "GET", SHA_HEADER),
            ("GH", *resolve, "--paginate"),
            ("GH", *resolve, "--hostname=github.example.com"),
            ("GH", *resolve, "--cache=1h"),
            ("GH", "repo", "view", PINNED_REPO, "--json=" + REPO_VIEW_FIELDS, "--web"),
            ("GH", "repo", "view", "--json=" + REPO_VIEW_FIELDS),
            ("GH", "repo", "view", "github.example.com/o/r", "--json=" + REPO_VIEW_FIELDS),
            ("GH", "repo", "view", "https://github.com/o/r", "--json=" + REPO_VIEW_FIELDS),
            ("GH", "repo", "list", "--limit=30", "--json=" + REPO_LIST_FIELDS),
            ("GH", "repo", "list", "https://github.com/octo", "--limit=30",
             "--json=" + REPO_LIST_FIELDS),
            ("GH", "repo", "ls", "OWNER", "--limit=30", "--json=" + REPO_LIST_FIELDS),
            ("GH", "issue", "view", "https://github.com/o/r/issues/1", _REPO,
             "--json=" + ISSUE_VIEW_FIELDS),
            ("GH", "issue", "view", "#1", _REPO, "--json=" + ISSUE_VIEW_FIELDS),
            ("GH", "pr", "view", "feature-branch", _REPO, "--json=" + PR_VIEW_FIELDS),
            ("GH", "pr", "view", "0", _REPO, "--json=" + PR_VIEW_FIELDS),
            ("GH", "pr", "diff", "NUMBER"),
            ("GH", "pr", "diff", "NUMBER", _REPO, "--patch"),
            ("GH", "pr", "diff", "NUMBER", _REPO, "--exclude=*.lock"),
            ("GH", "issue", "list", "--state=open", "--limit=20", issue_fields),
            ("GH", "issue", "list", "-R", "OWNER/REPO", "--state=open", "--limit=20",
             issue_fields),
            ("GH", "issue", "list", "--repo=o/r", "--state=open", "--limit=20", issue_fields),
            ("GH", "issue", "list", "--repo=github.example.com/o/r", "--state=open",
             "--limit=20", issue_fields),
            ("GH", "repo", "view", "octo-org/octo-repo", "--json=" + REPO_VIEW_FIELDS),
            ("GH", "api", "repos/OWNER/REPO/commits/REF", METHOD_GET, SHA_HEADER),
            ("GH", "api", "--hostname=github.example.com", "repos/OWNER/REPO/commits/REF",
             METHOD_GET, SHA_HEADER),
            ("GH", "issue", "ls", _REPO, "--state=open", "--limit=20", issue_fields),
            ("GH", *issue_list, issue_fields, "-q", ".[].title"),
            ("GH", "issue", "list", _REPO, "--state=merged", "--limit=20", issue_fields),
            ("GH", "issue", "list", _REPO, "--state=open", "--limit=0", issue_fields),
            ("GH", "issue", "list", _REPO, "--state=open", "--limit=50", issue_fields),
            ("GH", *issue_list, issue_fields + ",body"),
            ("GH", *issue_list, issue_fields, "--search=-label:bug"),
            ("GH", *issue_list, issue_fields, "--search=repo:other/private crash"),
            ("GH", *issue_list, issue_fields, "--label=bug"),
            ("GH", "pr", "view", "NUMBER", _REPO, "--json=" + PR_VIEW_FIELDS + ",statusCheckRollup"),
            ("GH", "pr", "checks", "NUMBER", _REPO, "--json=name,state"),
            ("GH", "pr", "co", "NUMBER", _REPO),
            ("GH", "search", "issues", "crash"),
            ("GH", "run", "list", _REPO, "--limit=20", "--json=" + RUN_LIST_FIELDS, "--commit=main"),
            ("GH", "run", "view", "RUN_ID", _REPO, "--json=" + RUN_VIEW_FIELDS, "--verbose"),
            ("GH", "issue", "close", "NUMBER", _REPO),
            ("GH", "pr", "merge", "NUMBER", _REPO),
            ("GH", "pr", "review", "NUMBER", _REPO, "--approve"),
            ("GH", "run", "download", "RUN_ID", _REPO),
            ("GH", "run", "rerun", "RUN_ID", _REPO),
            ("GH", "issue", "new", _REPO, "--title=TITLE", "--body=BODY"),
            ("GH", "issue", "create", _REPO, "--title=TITLE", "--body-file=/etc/passwd"),
            ("GH", "issue", "create", _REPO, "--title=TITLE", "--body=BODY",
             "--assignee=@copilot"),
            ("GH", "issue", "create", _REPO, "--body=BODY", "--title=TITLE"),
            ("GH", "issue", "comment", "NUMBER", _REPO, "--edit-last", "--body=BODY"),
            ("GH", "issue", "comment", "NUMBER", _REPO, "--delete-last", "--yes"),
            ("GH", "issue", "comment", "https://github.com/o/r/pull/2", "--body=BODY"),
            ("GH", "pr", "comment", "NUMBER", _REPO, "--body=BODY", "--create-if-none"),
            ("GH", "pr", "comment", "branch-name", _REPO, "--body=BODY"),
            # A positional OWNER starting with "-" is a short-option cluster: --web --branch=/x.
            ("GH", "repo", "view", "-wb/x", "--json=" + REPO_VIEW_FIELDS),
            ("GH", "repo", "view", "-b/main", "--json=" + REPO_VIEW_FIELDS),
            ("GH", "repo", "list", "-L30", "--limit=30", "--json=" + REPO_LIST_FIELDS),
            ("GH", "repo", "list", "-w", "--limit=30", "--json=" + REPO_LIST_FIELDS),
            ("GH", "issue", "list", "--repo=github.com/-x/b", "--state=open", "--limit=20",
             issue_fields),
            # Search words that could reach past the repository qualifier.
            ("GH", *issue_list, issue_fields, "--search=crash) OR (is:issue"),
            ("GH", *issue_list, issue_fields, '--search=crash " OR is:open'),
            ("GH", *issue_list, issue_fields, "--search=crash (repo:o/r)"),
            ("GH", *issue_list, issue_fields, '--search=crash "repo:o/r"'),
            ("GH", "pr", "list", _REPO, "--state=open", "--limit=20", "--json=" + PR_LIST_FIELDS,
             "--search=fix owner:someone"),
            # Numbers too large for gh to parse are read as branch names.
            ("GH", "pr", "comment", "9223372036854775808", _REPO, "--body=BODY"),
            ("GH", "pr", "view", "9223372036854775808", _REPO, "--json=" + PR_VIEW_FIELDS),
            ("GH", "pr", "diff", "9223372036854775808", _REPO),
            ("GH", "issue", "comment", "12345678901", _REPO, "--body=BODY"),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_write_text_follows_the_body_and_title_rules(self) -> None:
        def comment(body: str) -> tuple[str, ...]:
            return ("GH", "issue", "comment", "17", _REPO, "--body=" + body)

        self.assertEqual(classify(comment("Thanks." + _MARKER)), "comment on issue")
        bad_bodies = (
            "Thanks.",
            "Thanks.\n<!-- branespace-github:20261001-1430-kqzv -->",
            _MARKER.strip() + "\n\nThanks.",
            "Thanks.\n\n<!-- branespace-github:abc -->",
            "Thanks.\n\n<!-- branespace-github:20261001 1430 -->",
            "@copilot please fix this." + _MARKER,
            "Thanks @octocat." + _MARKER,
            "/deploy production" + _MARKER,
            "Fixes #12" + _MARKER,
            "See octo-org/other#3" + _MARKER,
            '<img src="https://example.com/x.png">' + _MARKER,
            "<details>more</details>" + _MARKER,
            "[docs](https://example.com/phish)" + _MARKER,
            "x" * (MAX_BODY_BYTES - len(_MARKER) + 1) + _MARKER,
            "See GH-12" + _MARKER,
            "See https://github.com/octo-org/other/issues/3" + _MARKER,
            "See https://github.com/octo-org/other/pull/3" + _MARKER,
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
                classify(comment(body))
        self.assertEqual(
            classify(comment("x" * (MAX_BODY_BYTES - len(_MARKER)) + _MARKER)), "comment on issue"
        )
        self.assertEqual(
            classify(comment("First line.\nSecond line, see section 3." + _MARKER)),
            "comment on issue",
        )
        for title in (
            "",
            "Two\nlines",
            "Ping @octocat",
            "Fixes #3",
            "See GH-3",
            "Crash\u200b on start",
            "Crash \u202eon start",
            "Crash \U000e0041",
            "Crash\ton start",
            "Crash <!-- x",
            "Crash   on start",
            "t" * (MAX_TITLE + 1),
        ):
            with self.assertRaises(AssertionError, msg=title):
                classify(("GH", "issue", "create", _REPO, "--title=" + title, "--body=BODY"))

    def test_reviewed_text_fits_the_history_window(self) -> None:
        # The review repeats the title and the body, so both stay small, and the review's fenced
        # blocks do not wrap, so no run of spaces or blank lines pushes text out of view.
        self.assertEqual((MAX_BODY_BYTES, MAX_TITLE), (4000, 200))

        def create(title: str, body: str) -> str:
            return classify(("GH", "issue", "create", _REPO, "--title=" + title, "--body=" + body))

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
            text = normalized(read_text(path))
            self.assertIn("4,000 bytes", text, path.name)
            self.assertNotIn("8,000 bytes", text, path.name)


class UserTerminalCommandTests(unittest.TestCase):
    def _sh_lines(self, path) -> list[str]:
        return [
            line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()
        ]

    def test_user_commands_are_the_documented_setup_steps_only(self) -> None:
        for path in (README_MD, SETUP_MD):
            lines = self._sh_lines(path)
            gh_lines = {line for line in lines if line.startswith("gh ")}
            self.assertLessEqual(gh_lines, USER_TERMINAL_COMMANDS, path.name)
            self.assertIn(ENV_CHECK, lines, path.name)
            for line in lines:
                self.assertNotRegex(
                    line,
                    r"--insecure-storage|--with-token|auth token|--show-token|--scopes|--web"
                    r"|GH_TOKEN=|GITHUB_TOKEN=",
                    path.name,
                )

    def test_readme_and_setup_share_the_same_steps_and_lines(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        self.assertEqual(
            re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE),
            re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE),
        )
        gh_lines = [
            {line for line in self._sh_lines(path) if line.startswith("gh ")}
            for path in (README_MD, SETUP_MD)
        ]
        self.assertEqual(gh_lines[0], gh_lines[1])
        self.assertEqual(
            gh_lines[0], USER_TERMINAL_COMMANDS - {"gh auth logout --hostname github.com"}
        )
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "brew install gh",
                "<https://github.com/settings/personal-access-tokens/new>",
                "<https://github.com/settings/personal-access-tokens>",
                "`gh auth logout --hostname github.com`",
                "`command -v gh`",
                "Metadata",
                "Contents",
                "Pull requests",
                "Actions",
                "`GH_CONFIG_DIR`",
                "`GH_HOST`",
            ):
                self.assertIn(phrase, normal, phrase)


if __name__ == "__main__":
    unittest.main()
