"""Shared facts and parsers for the GitLab skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed commands
has to change this file, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "gitlab"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.gitlab"
SKILL_NAME = "gitlab"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The fixed --jq= expressions. glab prints whole GitLab objects, which also hold tokens, email
# addresses and settings, so each command prints only the fields its expression selects.
# glab 1.133.0 always prints its own Notes, Discussions and jobs keys, with null for an empty
# list. `del(.KEY) == .` holds only when the key is missing, so a glab that renames one stops
# with a --jq error instead of printing an empty list; error(null) prints nothing else.
PROJECT_JQ = (
    "{path_with_namespace, description, web_url, visibility, archived, default_branch, "
    "empty_repo, forked_from_project: .forked_from_project.path_with_namespace, permissions, "
    "issues_enabled, merge_requests_enabled, last_activity_at}"
)
ISSUE_LIST_JQ = (
    "[.[] | {iid, title, state, author: .author.username, labels, confidential, created_at, "
    "updated_at, web_url}]"
)
_ISSUE_FIELDS = (
    "iid, title, state, issue_type, confidential, discussion_locked, author: .author.username, "
    "description, labels, user_notes_count, created_at, updated_at, closed_at, web_url"
)
ISSUE_VIEW_JQ = "{" + _ISSUE_FIELDS + "}"
ISSUE_NOTES_JQ = (
    "{" + _ISSUE_FIELDS + ", notes: (if del(.Notes) == . then error(null) else "
    "[.Notes[]? | select(.system | not) | {id, author: .author.username, body, internal, "
    "created_at}] end)}"
)
MR_LIST_JQ = (
    "[.[] | {iid, title, state, draft, author: .author.username, source_branch, target_branch, "
    "labels, created_at, updated_at, web_url}]"
)
_MR_FIELDS = (
    "iid, title, state, draft, author: .author.username, description, source_branch, "
    "target_branch, source_project_id, target_project_id, sha, diff_refs, detailed_merge_status, "
    "has_conflicts, changes_count, user_notes_count, discussion_locked, "
    "head_pipeline_id: .head_pipeline.id, head_pipeline_status: .head_pipeline.status, labels, "
    "created_at, updated_at, merged_at, closed_at, web_url"
)
MR_VIEW_JQ = "{" + _MR_FIELDS + "}"
MR_NOTES_JQ = (
    "{" + _MR_FIELDS + ", notes: (if del(.Discussions) == . then error(null) else "
    "[.Discussions[]?.notes[]? | select(.system | not) | {id, type, author: .author.username, "
    "body, internal, resolved, created_at}] end)}"
)
PIPELINE_LIST_JQ = (
    "[.[] | {id, iid, status, source, ref, sha, name, created_at, updated_at, web_url}]"
)
PIPELINE_VIEW_JQ = (
    "{id, iid, status, source, ref, sha, before_sha, tag, yaml_errors, user: .user.username, "
    "created_at, started_at, finished_at, duration, web_url, jobs: (if del(.jobs) == . then "
    "error(null) else [.jobs[]? | {id, name, stage, status, allow_failure, failure_reason, "
    "started_at, finished_at, duration, web_url}] end)}"
)
CHECK_JQ = "[.[] | {iid, title, description, created_at, web_url}]"
JQ_EXPRESSIONS = (
    PROJECT_JQ,
    ISSUE_LIST_JQ,
    ISSUE_VIEW_JQ,
    ISSUE_NOTES_JQ,
    MR_LIST_JQ,
    MR_VIEW_JQ,
    MR_NOTES_JQ,
    PIPELINE_LIST_JQ,
    PIPELINE_VIEW_JQ,
    CHECK_JQ,
)
LIST_JQ = (ISSUE_LIST_JQ, MR_LIST_JQ, PIPELINE_LIST_JQ)

PROJECT_URL = "https://HOST/PROJECT"
REPO = "--repo=" + PROJECT_URL
OUTPUT_JSON = "--output=json"
METHOD_GET = "--method=GET"
HOSTNAME = "--hostname=HOST"
GROUP_PROJECTS_QUERY = "simple=true&with_shared=false&order_by=last_activity_at&per_page=30"
USER_PROJECTS_QUERY = "simple=true&order_by=last_activity_at&per_page=30"

TAILS = {
    "view project": ("repo", "view", PROJECT_URL, OUTPUT_JSON, "--jq=" + PROJECT_JQ),
    "list group projects": (
        "api", "groups/GROUP_ID/projects?" + GROUP_PROJECTS_QUERY, METHOD_GET, HOSTNAME,
    ),
    "list user projects": (
        "api", "users/USERNAME/projects?" + USER_PROJECTS_QUERY, METHOD_GET, HOSTNAME,
    ),
    "list issues": ("issue", "list", REPO, "--per-page=20", OUTPUT_JSON, "--jq=" + ISSUE_LIST_JQ),
    "read issue": ("issue", "view", "NUMBER", REPO, OUTPUT_JSON, "--jq=" + ISSUE_VIEW_JQ),
    "read issue with notes": (
        "issue", "view", "NUMBER", REPO, "--comments", OUTPUT_JSON, "--jq=" + ISSUE_NOTES_JQ,
    ),
    "list merge requests": ("mr", "list", REPO, "--per-page=20", OUTPUT_JSON, "--jq=" + MR_LIST_JQ),
    "read merge request": ("mr", "view", "NUMBER", REPO, OUTPUT_JSON, "--jq=" + MR_VIEW_JQ),
    "read merge request with notes": (
        "mr", "view", "NUMBER", REPO, "--comments", OUTPUT_JSON, "--jq=" + MR_NOTES_JQ,
    ),
    "read diff": ("mr", "diff", "NUMBER", REPO),
    "list pipelines": (
        "ci", "list", REPO, "--per-page=20", OUTPUT_JSON, "--jq=" + PIPELINE_LIST_JQ,
    ),
    "read pipeline": (
        "ci", "get", REPO, "--pipeline-id=PIPELINE_ID", OUTPUT_JSON, "--jq=" + PIPELINE_VIEW_JQ,
    ),
    "list folder": (
        "api", "projects/PROJECT_ID/repository/tree?path=PATH&ref=REF&per_page=100&page=PAGE",
        METHOD_GET, HOSTNAME,
    ),
    "read file": (
        "api", "projects/PROJECT_ID/repository/files/PATH/raw?ref=REF", METHOD_GET, HOSTNAME,
    ),
    "create issue": ("issue", "create", REPO, "--title=TITLE", "--description=BODY"),
    "note on issue": ("issue", "note", "NUMBER", REPO, "--message=BODY"),
    "note on merge request": (
        "mr", "note", "create", "NUMBER", REPO, "--message=BODY", "--resolvable=false",
    ),
}
WRITES = ("create issue", "note on issue", "note on merge request")
CHECK_NEW_ISSUE = (
    "issue", "list", REPO, "--author=@me", "--all", "--per-page=10", OUTPUT_JSON,
    "--jq=" + CHECK_JQ,
)
CHECK_LABEL = "check new issue"
# The glab commands the skill may run, in the order README.md and AGENTS.md list them.
COMMAND_PATHS = (
    "repo view",
    "issue list",
    "issue view",
    "mr list",
    "mr view",
    "mr diff",
    "ci list",
    "ci get",
    "api",
    "issue create",
    "issue note",
    "mr note create",
)
# Fields the skill never prints: tokens, email addresses, settings, people lists, commits with
# their authors' addresses, CI/CD variables and runner details.
EXCLUDED_FIELDS = frozenset(
    {
        "runners_token",
        "import_url",
        "service_desk_address",
        "service_desk_reply_to",
        "email",
        "public_email",
        "author_email",
        "committer_email",
        "owner",
        "assignees",
        "reviewers",
        "merge_user",
        "variables",
        "commit",
        "runner",
        "artifacts",
        "statistics",
        "custom_attributes",
        "shared_with_groups",
    }
)
ISSUE_STATES = frozenset({"--closed", "--all"})
MR_STATES = frozenset({"--closed", "--merged", "--all"})
MAX_PER_PAGE = 30
# The user checks the title and the body in the approval dialog, which shows the body as one long
# quoted argument, and one argument holds at most 8,192 bytes, so a body holds at most 4,000
# bytes, as in skill.github.
MAX_BODY_BYTES = 4000
MAX_TITLE = 200
MAX_ARGUMENT_BYTES = 8192
# The links of a write's targets, as GitLab returns them in `web_url` and glab prints them
# (SKILL.md, Writes items 2 and 7). GitLab now links an ordinary issue as /-/work_items/NUMBER,
# the form that tasks and other work items share, and older GitLab, and the types that keep the
# legacy issue view, such as incidents, as /-/issues/NUMBER (found on 2026-12-04). glab prints a
# new issue's web_url, and a note's URL as its target's web_url followed by #note_ID. glab checks
# no type before `glab issue note` posts, so only issue_type shows an issue. Notes go on issues and,
# from 2026-12-05 (the owner's decision), on incidents.
ITEM_LINK_FORMS = {
    "issue": ("https://HOST/PROJECT/-/work_items/NUMBER", "https://HOST/PROJECT/-/issues/NUMBER"),
    "merge request": ("https://HOST/PROJECT/-/merge_requests/NUMBER",),
}
NOTE_ANCHOR = "#note_ID"
NOTE_ISSUE_TYPES = frozenset({"issue", "incident"})
# GitLab's Support Bot is the author of every Service Desk ticket, and a project's Service Desk
# template can give a ticket the type `issue`, so a note on an issue also needs another author
# (found on 2026-12-05). A Support Bot that GitLab named otherwise is not detected.
SUPPORT_BOT = "support-bot"

# The only glab lines the user runs, in README.md and setup.md, during setup.
USER_TERMINAL_COMMANDS = frozenset(
    {
        "glab --version",
        "glab config set telemetry false --global",
        "glab config set check_update false --global",
        "glab auth login --hostname HOST --git-protocol https --api-protocol https",
        "glab auth status --hostname HOST",
        "glab repo view https://HOST/PROJECT --output json --jq .path_with_namespace",
        "glab auth logout --hostname HOST",
    }
)
ENV_CHECK = (
    "env | grep -oE '^(CI|GITLAB_[A-Z_]*|GLAB_[A-Z_]*|GL_HOST|OAUTH_TOKEN|XDG_CONFIG_HOME)='"
)

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_GLAB_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*glab")
# Folders that other accounts or removable disks can fill, in any case, since macOS file systems
# usually ignore it: macOS's /System/Volumes also reaches /private and /Users/Shared through its
# Data volume, every account can write to its /Library/Caches and /Library/AppStore, and its
# top-level dot folders such as /.vol, /.nofollow and /.resolve lead into any folder; Linux
# mounts removable disks under /media and /run/media and may share /run/lock and /run/shm.
_SHARED_FOLDER = re.compile(
    r"/(?:\.[^/]*|tmp|private|var|dev|volumes|system/volumes|media|run/media|run/lock|run/shm"
    r"|users/shared|library/caches|library/appstore)/",
    re.IGNORECASE,
)
# A bare DNS host name in lower case: no scheme, port, path or user name.
_HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+")
# One part of a GitLab group, project or user path. A part never starts with "-" or ".", so a
# positional project URL or path cannot be read as an option, and never is "." or "..".
_PATH_PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
# glab reads a merge request number too large for an int as a branch name.
_NUMBER = re.compile(r"[1-9][0-9]{0,9}")
_PIPELINE_ID = re.compile(r"[1-9][0-9]*")
_SHA = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_PAGE = re.compile(r"[1-9][0-9]?")
_PER_PAGE = re.compile(r"--per-page=([1-9][0-9]?)")
# A decoded REF that Git would refuse as a branch or tag name, or that could act as an option.
_BAD_REF = re.compile(r"\.\.|@\{|[\x00-\x20\x7f~^:?*\[\\]|//|^[-/]|/$|\.lock$|\.$|(?:^|/)\.")
_MARKER_END = re.compile(r"\n\n<!-- branespace-gitlab:[0-9A-Za-z-]{6,64} -->\Z")
# GitLab references that add a note to another issue, merge request, epic or work item.
_REFERENCE = re.compile(r"[#!&][0-9]|(?i:\bGL-[0-9])|(?i:\[(?:issue|work_item|epic):)")
_ISSUE_LINK = re.compile(r"(?i)/(?:-/)?(?:issues|merge_requests|epics|work_items)/[0-9]")
_MENTION = re.compile(r"@[A-Za-z0-9_]")
_HTML_TAG = re.compile(r"<\s*[A-Za-z/]")
# Control (apart from the newline), format, private-use and surrogate characters.
_HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Co", "Cs"})
# Quotation marks of any kind: Unicode's Quotation_Mark characters and look-alikes such as primes,
# the ditto mark and the ornamental quotes. The approval dialog shows each argument in double
# quotes, one space apart, and shows these marks without a backslash, apart from the ASCII `"`,
# so two of them with only spaces between them can look like the end of one argument and the
# start of another, such as a `--repo=` in pasted text.
QUOTE_MARKS = frozenset(
    "\"'\u00ab\u00bb\u2018\u2019\u201a\u201b\u201c\u201d\u201e\u201f\u2039\u203a\u2e42"
    "\u300c\u300d\u300e\u300f\u301d\u301e\u301f\ufe41\ufe42\ufe43\ufe44\uff02\uff07\uff62\uff63"
    "\u02ba\u02bc\u02dd\u02ee\u05f3\u05f4\u2032\u2033\u2035\u2036\u3003\u275b\u275c\u275d\u275e"
    "\U0001f676\U0001f677\U0001f678"
)
# Characters that show as a gap between two quotation marks: any space, including a line or
# paragraph separator, which the dialog does not escape. A line break shows as `\n` and ends the
# gap; an invisible format character neither shows nor ends it.
_GAP_SPACES = frozenset({"Zs", "Zl", "Zp"})

# glab 1.133.0's top-level commands, with the aliases that glab accepts, and the subcommands and
# aliases a mention may name. A word after a group that is not listed here ends the mention, so
# prose such as "glab run by Branespace" names no command.
_GLAB_COMMANDS = {
    "alias": ("delete", "list", "set"),
    "api": (),
    "artifact-registry": (),
    "attestation": (),
    "auth": ("login", "logout", "status"),
    "autoflow": (),
    "changelog": (),
    "check-update": (),
    "ci": (
        "artifact", "cancel", "config", "delete", "get", "lint", "list", "retry", "run",
        "run-trig", "stats", "status", "trace", "trigger", "view",
    ),
    "cluster": (),
    "completion": (),
    "config": ("edit", "get", "path", "set"),
    "container-registry": (),
    "dependency-firewall": (),
    "deploy-key": (),
    "deploy-token": (),
    "df": (),
    "duo": (),
    "govern": (),
    "gpg-key": (),
    "help": (),
    "incident": (),
    "issue": (
        "board", "close", "comment", "create", "delete", "list", "ls", "new", "note", "reopen",
        "show", "subscribe", "unsubscribe", "update", "view",
    ),
    "iteration": (),
    "job": (),
    "label": (),
    "milestone": (),
    "minder": (),
    "mr": (
        "approve", "approvers", "checkout", "close", "comment", "create", "delete", "diff", "for",
        "issues", "list", "ls", "merge", "new", "note", "rebase", "reopen", "revoke", "show",
        "subscribe", "todo", "unsubscribe", "update", "view",
    ),
    "opentofu": (),
    "orbit": (),
    "packages": (),
    "pipe": (),
    "pipeline": (),
    "project": (),
    "release": (),
    "repo": (
        "archive", "clone", "contributors", "create", "delete", "fork", "list", "ls", "members",
        "mirror", "prune", "publish", "remote", "search", "transfer", "update", "view",
    ),
    "runner": (),
    "runner-controller": (),
    "schedule": (),
    "search": (),
    "securefile": (),
    "security": (),
    "service-account": (),
    "skills": (),
    "snippet": (),
    "ssh-key": (),
    "stack": (),
    "timelog": (),
    "todo": (),
    "token": (),
    "update": (),
    "user": (),
    "variable": (),
    "version": (),
    "whatsnew": (),
    "work-items": (),
}
# Third-level commands: `glab mr note` has its own subcommands.
_GLAB_SUBCOMMANDS = {
    "mr note": ("create", "delete", "draft", "list", "reopen", "resolve", "update"),
}
_ALLOWED_PATHS = frozenset(COMMAND_PATHS)
# A lone group whose allowed subcommands the skill runs is not itself a command.
_ALLOWED_GROUPS = frozenset(
    " ".join(path.split()[:depth])
    for path in COMMAND_PATHS
    for depth in range(1, len(path.split()))
)
# Options the documented requests and the user's setup lines use; any other option is forbidden.
_ALLOWED_OPTIONS = frozenset(
    {
        "--repo", "--output", "--jq", "--per-page", "--search", "--closed", "--merged", "--all",
        "--comments", "--sha", "--pipeline-id", "--method", "--hostname", "--title",
        "--description", "--message", "--resolvable", "--author", "--version", "--global",
    }
)
# A single backticked word that is also a field the skill prints, such as `user`, is a field,
# not a command.
_FIELD_NAMES = frozenset(
    name for expression in JQ_EXPRESSIONS for name in re.findall(r"[a-z_]+", expression)
)
_SPAN = re.compile(r"`([^`]+)`")
_PROSE_MENTION = re.compile(r"\bglab(?:\s+[a-z][a-z-]*)+")
_OPTION_MENTION = re.compile(r"(?<![\w-])(--?[A-Za-z][A-Za-z-]*)(=[^\s`]*)?")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def command_path(mention: str) -> str:
    """Return the glab command a mention names, such as "mr merge" or "auth", or ''.

    A mention names a command when it starts with `glab`, or with a glab top-level command word.
    After `glab`, leading options are skipped.
    """
    words = mention.split()
    if words[:1] == ["glab"]:
        words = words[1:]
        while words and words[0].startswith("-"):
            words = words[1:]
    elif len(words) == 1 and words[0] in _FIELD_NAMES:
        return ""
    if not words or words[0] not in _GLAB_COMMANDS:
        return ""
    path = words[0]
    if len(words) > 1 and words[1] in _GLAB_COMMANDS[words[0]]:
        path = " ".join(words[:2])
        if len(words) > 2 and words[2] in _GLAB_SUBCOMMANDS.get(path, ()):
            path = " ".join(words[:3])
    return path


def names_forbidden_command(mention: str) -> bool:
    """Allowlist check: any command except an allowed path or a lone allowed group."""
    path = command_path(mention)
    return bool(path) and path not in _ALLOWED_PATHS and path not in _ALLOWED_GROUPS


def _forbidden_options(text: str) -> list[str]:
    found = []
    for name, value in _OPTION_MENTION.findall(text):
        if name + value == "--name=value":
            continue  # how the documents describe the option form, not an option
        if name == "--method" and value not in ("", "=GET"):
            found.append(name + value)
        elif name not in _ALLOWED_OPTIONS:
            found.append(name)
    return found


def _names_glab(span: str) -> bool:
    """A span about glab: an option, `glab ...` or a glab command word, not another program's."""
    first = span.split()[0]
    return first.startswith("-") or first == "glab" or first in _GLAB_COMMANDS


def forbidden_mentions(text: str) -> Counter:
    """Count the forbidden glab commands and options named outside fenced blocks.

    A command mention is a backticked span, or plain text where `glab` is followed by a command
    word. An option counts in a span about glab and anywhere in plain text.
    """
    prose = _FENCE.sub("", text)
    spans = [normalized(span) for span in _SPAN.findall(prose)]
    plain = _SPAN.sub(" ~ ", prose)
    mentions = spans + [normalized(match) for match in _PROSE_MENTION.findall(plain)]
    counted = Counter(
        command_path(mention) for mention in mentions if names_forbidden_command(mention)
    )
    for span in spans:
        if _names_glab(span):
            counted.update(_forbidden_options(span))
    counted.update(_forbidden_options(plain))
    return counted


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the label of one documented request, or raise AssertionError."""
    arguments = glab_placeholder(tuple(arguments))
    if not arguments or arguments[0] != "GLAB":
        raise AssertionError(f"request does not start with glab's path: {arguments!r}")
    for argument in arguments[1:]:
        if _ENV_ASSIGNMENT.match(argument):
            raise AssertionError(f"environment assignment {argument!r} in {arguments!r}")
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            raise AssertionError(f"argument over {MAX_ARGUMENT_BYTES} bytes in {arguments!r}")
    return _classify_tail(arguments[1:])


def glab_placeholder(arguments: tuple[str, ...]) -> tuple[str, ...]:
    """Put the documents' placeholder GLAB in place of glab's absolute path.

    The path never lies in a folder that other accounts or removable disks can fill. A first
    argument that is not glab's absolute path, or that has a "." or ".." part, stays as it is,
    and classify() refuses it.
    """
    program = arguments[0] if arguments else ""
    if not _GLAB_PATH.fullmatch(program) or {".", ".."} & set(program.split("/")):
        return arguments
    if _SHARED_FOLDER.match(program):
        raise AssertionError(
            "glab never runs from a folder that other accounts or removable disks can fill: "
            + repr(program)
        )
    return ("GLAB", *arguments[1:])


def _classify_tail(tail: tuple[str, ...]) -> str:
    match tail:
        case ("repo", "view", url, "--output=json", jq):
            _check_project_url(url)
            _check_jq(jq, PROJECT_JQ)
            return "view project"
        case ("issue", "list", repo, "--author=@me", "--all", "--per-page=10", "--output=json", jq):
            _check_repo_option(repo)
            _check_jq(jq, CHECK_JQ)
            return CHECK_LABEL
        case ("issue", "list", repo, per_page, "--output=json", jq, *rest):
            _check_list(repo, per_page, jq, ISSUE_LIST_JQ, rest, ISSUE_STATES)
            return "list issues"
        case ("mr", "list", repo, per_page, "--output=json", jq, *rest):
            _check_list(repo, per_page, jq, MR_LIST_JQ, rest, MR_STATES)
            return "list merge requests"
        case ("issue", "view", number, repo, "--output=json", jq):
            _check_item(number, repo, jq, ISSUE_VIEW_JQ)
            return "read issue"
        case ("issue", "view", number, repo, "--comments", "--output=json", jq):
            _check_item(number, repo, jq, ISSUE_NOTES_JQ)
            return "read issue with notes"
        case ("mr", "view", number, repo, "--output=json", jq):
            _check_item(number, repo, jq, MR_VIEW_JQ)
            return "read merge request"
        case ("mr", "view", number, repo, "--comments", "--output=json", jq):
            _check_item(number, repo, jq, MR_NOTES_JQ)
            return "read merge request with notes"
        case ("mr", "diff", number, repo):
            _check_number(number, "NUMBER")
            _check_repo_option(repo)
            return "read diff"
        case ("ci", "list", repo, per_page, "--output=json", jq, *rest) if len(rest) <= 1:
            _check_repo_option(repo)
            _check_per_page(per_page)
            _check_jq(jq, PIPELINE_LIST_JQ)
            for option in rest:
                sha = option.removeprefix("--sha=")
                if sha == option or (sha != "SHA" and not _SHA.fullmatch(sha)):
                    raise AssertionError(f"--sha= takes a full lower-case SHA: {option!r}")
            return "list pipelines"
        case ("ci", "get", repo, pipeline, "--output=json", jq):
            _check_repo_option(repo)
            value = pipeline.removeprefix("--pipeline-id=")
            if value == pipeline:
                raise AssertionError(f"expected --pipeline-id=PIPELINE_ID: {pipeline!r}")
            _check_number(value, "PIPELINE_ID")
            _check_jq(jq, PIPELINE_VIEW_JQ)
            return "read pipeline"
        case ("api", endpoint, "--method=GET", hostname):
            return _classify_api(endpoint, hostname)
        case ("issue", "create", repo, title, body):
            _check_repo_option(repo)
            _check_title(title)
            _check_body(body, "--description=")
            return "create issue"
        case ("issue", "note", number, repo, message):
            _check_number(number, "NUMBER")
            _check_repo_option(repo)
            _check_body(message, "--message=")
            return "note on issue"
        case ("mr", "note", "create", number, repo, message, "--resolvable=false"):
            _check_number(number, "NUMBER")
            _check_repo_option(repo)
            _check_body(message, "--message=")
            return "note on merge request"
    raise AssertionError(f"tail is not one of the allowed command forms: {tail!r}")


def _check_host(value: str) -> None:
    if value == "HOST":
        return
    if not _HOST.fullmatch(value) or value == "www.gitlab.com":
        raise AssertionError(f"HOST must be a bare lower-case host name: {value!r}")


def _check_path_parts(value: str, separator: str, least: int, most: int) -> None:
    parts = value.split(separator)
    if not least <= len(parts) <= most:
        raise AssertionError(f"a path of {least} to {most} parts was expected: {value!r}")
    for part in parts:
        if not _PATH_PART.fullmatch(part) or part.endswith((".git", ".atom")):
            raise AssertionError(f"not a GitLab path part: {part!r} in {value!r}")


def _check_project_url(value: str) -> None:
    """https://HOST/PROJECT: glab reads HOST/PROJECT without the scheme as a group on gitlab.com
    whenever it has no sign-in for HOST."""
    if value == PROJECT_URL:
        return
    match = re.fullmatch(r"https://([^/]+)/(.+)", value)
    if match is None:
        raise AssertionError(f"project must be named as https://HOST/PROJECT: {value!r}")
    _check_host(match.group(1))
    _check_path_parts(match.group(2), "/", 2, 21)


def _check_repo_option(argument: str) -> None:
    value = argument.removeprefix("--repo=")
    if value == argument:
        raise AssertionError(f"expected --repo=https://HOST/PROJECT: {argument!r}")
    _check_project_url(value)


def _check_number(value: str, placeholder: str) -> None:
    pattern = _PIPELINE_ID if placeholder == "PIPELINE_ID" else _NUMBER
    if value != placeholder and not pattern.fullmatch(value):
        raise AssertionError(f"{placeholder} must be a bare decimal number: {value!r}")


def _check_jq(argument: str, expected: str) -> None:
    if argument != "--jq=" + expected:
        raise AssertionError(f"--jq= must carry exactly the documented expression: {argument!r}")


def _check_per_page(argument: str) -> None:
    match = _PER_PAGE.fullmatch(argument)
    if match is None or int(match.group(1)) > MAX_PER_PAGE:
        raise AssertionError(f"--per-page must be attached and 1 to {MAX_PER_PAGE}: {argument!r}")


def _check_item(number, repo, jq, expected) -> None:
    _check_number(number, "NUMBER")
    _check_repo_option(repo)
    _check_jq(jq, expected)


def _check_list(repo, per_page, jq, expected, rest, states) -> None:
    _check_repo_option(repo)
    _check_per_page(per_page)
    _check_jq(jq, expected)
    rest = list(rest)
    if rest and rest[0] in states:
        rest.pop(0)
    if len(rest) > 1:
        raise AssertionError(f"unexpected list options: {rest!r}")
    for option in rest:
        query = option.removeprefix("--search=")
        if query == option or not query.strip() or query.startswith("-"):
            raise AssertionError(f"--search= needs words not starting with '-': {option!r}")
        if any(unicodedata.category(character) in _HIDDEN_CATEGORIES for character in query):
            raise AssertionError(f"QUERY is one line of visible words: {option!r}")


_API_FORMS = (
    (
        "list group projects",
        re.compile(r"groups/(?P<group>[^/?&=]+)/projects\?" + re.escape(GROUP_PROJECTS_QUERY)),
    ),
    (
        "list user projects",
        re.compile(r"users/(?P<user>[^/?&=]+)/projects\?" + re.escape(USER_PROJECTS_QUERY)),
    ),
    (
        "list folder",
        re.compile(
            r"projects/(?P<project>[^/?&=]+)/repository/tree\?(?:path=(?P<path>[^/?&=]+)&)?"
            r"ref=(?P<ref>[^/?&=]+)&per_page=100&page=(?P<page>[^/?&=]+)"
        ),
    ),
    (
        "read file",
        re.compile(
            r"projects/(?P<project>[^/?&=]+)/repository/files/(?P<path>[^/?&=]+)/raw"
            r"\?ref=(?P<ref>[^/?&=]+)"
        ),
    ),
)


def _classify_api(endpoint: str, hostname: str) -> str:
    _check_host(hostname.removeprefix("--hostname=") if hostname.startswith("--hostname=") else "")
    # glab fills words after ":" from the working folder's Git remote and sends an endpoint
    # holding "://" to the host it names; the other characters never occur in the forms.
    for forbidden in ("://", ":", "{", "}", "#", " ", "\\"):
        if forbidden in endpoint:
            raise AssertionError(f"endpoint contains {forbidden!r}: {endpoint!r}")
    for label, pattern in _API_FORMS:
        match = pattern.fullmatch(endpoint)
        if match is None:
            continue
        parts = match.groupdict()
        if parts.get("group") not in (None, "GROUP_ID"):
            _check_path_parts(parts["group"], "%2F", 1, 20)
        if parts.get("user") not in (None, "USERNAME"):
            _check_path_parts(parts["user"], "%2F", 1, 1)
        if parts.get("project") not in (None, "PROJECT_ID"):
            _check_path_parts(parts["project"], "%2F", 2, 21)
        if parts.get("path") is not None:
            _check_file_path(parts["path"])
        if parts.get("ref") is not None:
            _check_ref(parts["ref"])
        if parts.get("page") not in (None, "PAGE") and not _PAGE.fullmatch(parts["page"]):
            raise AssertionError(f"PAGE is a page number from 1 to 99: {endpoint!r}")
        return label
    raise AssertionError(f"endpoint is not one of the four glab api forms: {endpoint!r}")


def _decoded(value: str, name: str) -> str:
    """Return a canonically percent-encoded value decoded: every character that is not a letter,
    digit, "-", ".", "_" or "~" is encoded, "/" as "%2F", with upper-case hex digits."""
    if quote(unquote(value), safe="") != value:
        raise AssertionError(f"{name} must be percent-encoded, with / as %2F: {value!r}")
    decoded = unquote(value)
    if any(unicodedata.category(character) in _HIDDEN_CATEGORIES for character in decoded):
        raise AssertionError(f"{name} holds control or invisible characters: {value!r}")
    return decoded


def _check_file_path(value: str) -> None:
    if value == "PATH":
        return
    if any(part in {"", ".", ".."} for part in _decoded(value, "PATH").split("/")):
        raise AssertionError(f"PATH must not hold an empty, '.' or '..' part: {value!r}")


def _check_ref(value: str) -> None:
    if value == "REF":
        return
    decoded = _decoded(value, "REF")
    if not decoded or _BAD_REF.search(decoded):
        raise AssertionError(f"REF must be a branch, tag or commit SHA: {value!r}")


def _check_title(argument: str) -> None:
    value = argument.removeprefix("--title=")
    if value == argument or not value.strip() or "\n" in value:
        raise AssertionError(f"--title= takes one non-empty line: {argument!r}")
    if value != "TITLE":
        if len(value) > MAX_TITLE:
            raise AssertionError(f"title over {MAX_TITLE} characters: {value!r}")
        _check_padding(value)
        _check_text(value)


def _check_padding(value: str) -> None:
    """The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    rest of the text out of view."""
    if "   " in value or "\n\n\n" in value:
        raise AssertionError(f"three spaces or three line breaks in a row: {value!r}")


def _check_body(argument: str, prefix: str) -> None:
    value = argument.removeprefix(prefix)
    if value == argument or not value.strip():
        raise AssertionError(f"{prefix} takes the agreed text: {argument!r}")
    if value == "BODY":
        return
    if len(value.encode("utf-8")) > MAX_BODY_BYTES:
        raise AssertionError(f"body over {MAX_BODY_BYTES} bytes")
    _check_padding(value)
    if not _MARKER_END.search(value):
        raise AssertionError(f"body must end with the marker after a blank line: {value!r}")
    _check_text(value[: _MARKER_END.search(value).start()])


def quote_pair(text: str) -> str | None:
    """Return the first two quotation marks with only spaces between them, or None.

    `" "`, `' '` or a typographic pair such as U+201D, a space and U+201C all count; quotes
    around words, an empty `""` and quotes on either side of a line break do not.
    """
    for start, mark in enumerate(text):
        if mark not in QUOTE_MARKS:
            continue
        end, spaced = start + 1, False
        while end < len(text):
            category = unicodedata.category(text[end])
            if category in _GAP_SPACES:
                spaced = True
            elif category != "Cf":
                break
            end += 1
        if spaced and end < len(text) and text[end] in QUOTE_MARKS:
            return text[start : end + 1]
    return None


def quick_action(text: str) -> str | None:
    """Return the first line that GitLab could run as a quick action, or None.

    GitLab runs a line that starts with "/" when it saves a description or note, with the
    user's authority; leading spaces of any kind do not make such a line safe.
    """
    for line in text.split("\n"):
        if line.lstrip().startswith("/"):
            return line
    return None


def _check_text(text: str) -> None:
    """Check a title or the body before its marker; the title has no newline by then."""
    pair = quote_pair(text)
    if pair is not None:
        raise AssertionError(f"documented write text holds the quote pair {pair!r}")
    hidden = [
        character
        for character in text
        if character != "\n" and unicodedata.category(character) in _HIDDEN_CATEGORIES
    ]
    if hidden:
        raise AssertionError(f"documented write text contains hidden characters {hidden!r}")
    action = quick_action(text)
    if action is not None:
        raise AssertionError(f"documented write text holds the quick action line {action!r}")
    if "<!--" in text:
        raise AssertionError(f"documented write text contains an HTML comment: {text!r}")
    for pattern, what in (
        (_MENTION, "an @ mention"),
        (_REFERENCE, "a #N, !N, &N, GL-N or [issue:N] reference"),
        (_ISSUE_LINK, "a link to an issue, merge request, epic or work item"),
        (_HTML_TAG, "raw HTML"),
    ):
        if pattern.search(text):
            raise AssertionError(f"documented write text contains {what}: {text!r}")
    if "](" in text or "![" in text:
        raise AssertionError(f"documented write text contains a Markdown link or image: {text!r}")


# One link to an item of a project: the host, the project's path, the kind of item, its number
# and, for a note, the note's anchor. No space, query or other anchor fits.
_ITEM_LINK = re.compile(
    r"https://(?P<host>[^/\s]+)/(?P<project>[^#?\s]+?)/-/(?P<kind>[a-z_]+)"
    r"/(?P<number>[1-9][0-9]*)(?P<note>#note_[1-9][0-9]*)?"
)
_LINK_KINDS = {
    target: tuple(form.split("/-/")[1].split("/")[0] for form in forms)
    for target, forms in ITEM_LINK_FORMS.items()
}


def item_link(
    url: str, target: str, host: str, project: str, number: str | None = None, *, note: bool = False
) -> bool:
    """Whether url is exactly one of the target's link forms on HOST and PROJECT.

    HOST matches exactly, PROJECT in any ASCII letter case, and NUMBER when one is given; a new
    issue's number N may be any. A note's link ends with #note_ID, and no other link has an
    anchor.
    """
    match = _ITEM_LINK.fullmatch(url)
    return bool(
        match
        and match["host"] == host
        and match["project"].isascii()
        and match["project"].lower() == project.lower()
        and match["kind"] in _LINK_KINDS[target]
        and number in (None, match["number"])
        and bool(match["note"]) == note
    )


def may_note_on(target: str, read: dict, host: str, project: str, number: str) -> bool:
    """Whether "read issue" or "read merge request" output lets a note go on the target (SKILL.md,
    Writes item 2): an issue of `issue_type` `issue` or `incident` whose `author` is not the
    Support Bot, or a merge request whose `iid` is NUMBER,
    linked in one of its forms on HOST and PROJECT under NUMBER, with no locked discussion."""
    if read.get("discussion_locked") is True:
        return False
    if target == "issue":
        if not isinstance(read.get("issue_type"), str) or read["issue_type"] not in NOTE_ISSUE_TYPES:
            return False
        if "author" not in read or read["author"] == SUPPORT_BOT:
            return False
    elif isinstance(read.get("iid"), bool) or read.get("iid") != int(number):
        return False
    url = read.get("web_url")
    return isinstance(url, str) and item_link(url, target, host, project, number)


def write_succeeded(
    label: str,
    exit_code: int | None,
    stdout: str,
    host: str,
    project: str,
    number: str | None = None,
) -> bool:
    """Whether a write's result shows success (SKILL.md, Writes item 7): exit code 0 and stdout
    exactly one line with one URL of the expected form. Anything else is an unknown outcome, or
    nothing sent for the errors that glab reports before it contacts GitLab."""
    if exit_code != 0:
        return False
    url = stdout.removesuffix("\n")
    if label == "create issue":
        return number is None and item_link(url, "issue", host, project)
    target = {"note on issue": "issue", "note on merge request": "merge request"}[label]
    return number is not None and item_link(url, target, host, project, number, note=True)
