"""Shared facts and parsers for the GitHub skill tests.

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

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "github"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.github"
SKILL_NAME = "github"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

REPO_VIEW_FIELDS = (
    "nameWithOwner,description,url,visibility,isArchived,isFork,defaultBranchRef,"
    "viewerPermission,hasIssuesEnabled,pushedAt,updatedAt"
)
REPO_LIST_FIELDS = "nameWithOwner,description,visibility,isArchived,isFork,pushedAt,url"
ISSUE_LIST_FIELDS = "number,title,state,author,labels,createdAt,updatedAt,url"
ISSUE_VIEW_FIELDS = (
    "number,title,state,stateReason,author,body,labels,createdAt,updatedAt,closedAt,url"
)
PR_LIST_FIELDS = (
    "number,title,state,author,isDraft,baseRefName,headRefName,createdAt,updatedAt,url"
)
PR_VIEW_FIELDS = (
    "number,title,state,author,body,isDraft,baseRefName,baseRefOid,headRefName,headRefOid,"
    "isCrossRepository,additions,deletions,changedFiles,files,createdAt,updatedAt,mergedAt,url"
)
RUN_LIST_FIELDS = (
    "databaseId,displayTitle,workflowName,event,status,conclusion,headBranch,headSha,createdAt,url"
)
RUN_VIEW_FIELDS = (
    "databaseId,displayTitle,workflowName,event,status,conclusion,headBranch,headSha,createdAt,"
    "updatedAt,url,jobs"
)
CHECK_FIELDS = "number,title,body,createdAt,url"
WITH_COMMENTS = ",comments"
FIELD_LISTS = (
    REPO_VIEW_FIELDS,
    REPO_LIST_FIELDS,
    ISSUE_LIST_FIELDS,
    ISSUE_VIEW_FIELDS,
    PR_LIST_FIELDS,
    PR_VIEW_FIELDS,
    RUN_LIST_FIELDS,
    RUN_VIEW_FIELDS,
    CHECK_FIELDS,
)

METHOD_GET = "--method=GET"
# Every form except "list repositories" names the host, because gh sends a command that names
# none to its default host, which is the only host it is signed in to when that is not
# github.com (pinned 2026-12-05). gh reads "--repo=HOST/OWNER/REPO" and a "repo view
# HOST/OWNER/REPO" argument as naming HOST, and `gh api --hostname=HOST` sends to HOST.
HOST = "github.com"
PINNED_REPO = HOST + "/OWNER/REPO"
REPO_OPTION = "--repo=" + PINNED_REPO
HOSTNAME = "--hostname=" + HOST
SHA_HEADER = "--header=Accept: application/vnd.github.sha"
RAW_HEADER = "--header=Accept: application/vnd.github.raw+json"
FOLDER_JQ = (
    '--jq=if type=="array" then .[] | [.type, (.size|tostring), .path] | @tsv '
    'else error("not a folder") end'
)

TAILS = {
    "view repository": ("repo", "view", PINNED_REPO, "--json=" + REPO_VIEW_FIELDS),
    "list repositories": ("repo", "list", "OWNER", "--limit=30", "--json=" + REPO_LIST_FIELDS),
    "list issues": (
        "issue", "list", REPO_OPTION, "--state=open", "--limit=20", "--json=" + ISSUE_LIST_FIELDS,
    ),
    "read issue": ("issue", "view", "NUMBER", REPO_OPTION, "--json=" + ISSUE_VIEW_FIELDS),
    "list pull requests": (
        "pr", "list", REPO_OPTION, "--state=open", "--limit=20", "--json=" + PR_LIST_FIELDS,
    ),
    "read pull request": ("pr", "view", "NUMBER", REPO_OPTION, "--json=" + PR_VIEW_FIELDS),
    "list changed files": ("pr", "diff", "NUMBER", REPO_OPTION, "--name-only"),
    "read diff": ("pr", "diff", "NUMBER", REPO_OPTION),
    "list runs": ("run", "list", REPO_OPTION, "--limit=20", "--json=" + RUN_LIST_FIELDS),
    "read run": ("run", "view", "RUN_ID", REPO_OPTION, "--json=" + RUN_VIEW_FIELDS),
    "resolve ref": ("api", HOSTNAME, "repos/OWNER/REPO/commits/REF", METHOD_GET, SHA_HEADER),
    "list folder": (
        "api", HOSTNAME, "repos/OWNER/REPO/contents/PATH?ref=SHA", METHOD_GET, FOLDER_JQ,
    ),
    "read file": (
        "api", HOSTNAME, "repos/OWNER/REPO/contents/PATH?ref=SHA", METHOD_GET, RAW_HEADER,
    ),
    "create issue": ("issue", "create", REPO_OPTION, "--title=TITLE", "--body=BODY"),
    "comment on issue": ("issue", "comment", "NUMBER", REPO_OPTION, "--body=BODY"),
    "comment on pull request": ("pr", "comment", "NUMBER", REPO_OPTION, "--body=BODY"),
}
WRITES = ("create issue", "comment on issue", "comment on pull request")
# The one form gh cannot pin: `repo list` always asks gh's default host.
UNPINNED = ("list repositories",)
CHECK_NEW_ISSUE = (
    "issue", "list", REPO_OPTION, "--author=@me", "--state=all", "--limit=10",
    "--json=" + CHECK_FIELDS,
)
CHECK_LABEL = "check new issue"
# The gh commands the skill may run, in the order README.md and AGENTS.md list them.
COMMAND_PAIRS = (
    "repo view",
    "repo list",
    "issue list",
    "issue view",
    "pr list",
    "pr view",
    "pr diff",
    "run list",
    "run view",
    "api",
    "issue create",
    "issue comment",
    "pr comment",
)
# Fields the skill never requests: check runs a fine-grained token cannot read, commit author
# emails, the user's own addresses, people lists and project data.
EXCLUDED_FIELDS = frozenset(
    {
        "statusCheckRollup",
        "commits",
        "latestReviews",
        "reviews",
        "reviewRequests",
        "projectCards",
        "projectItems",
        "projects",
        "projectsV2",
        "viewerDefaultCommitEmail",
        "viewerPossibleCommitEmails",
        "mentionableUsers",
        "assignableUsers",
        "assignees",
    }
)
ISSUE_STATES = frozenset({"open", "closed", "all"})
PR_STATES = frozenset({"open", "closed", "merged", "all"})
MAX_LIMIT = 30
# The review repeats the title and the body, so a body holds at most 4,000 bytes (8,000 before
# 2026-10-16) to keep the review short.
MAX_BODY_BYTES = 4000
MAX_TITLE = 200
MAX_ARGUMENT_BYTES = 8192

# The only gh lines the user runs, in README.md and setup.md, during setup.
USER_TERMINAL_COMMANDS = frozenset(
    {
        "gh --version",
        "gh config set telemetry disabled",
        "gh auth login --hostname github.com --git-protocol https",
        "gh auth status --hostname github.com",
        "gh repo view OWNER/REPO --json nameWithOwner,visibility",
        "gh auth logout --hostname github.com",
    }
)
ENV_CHECK = "env | grep -oE '^(GH_[A-Z_]*|GITHUB_TOKEN|XDG_CONFIG_HOME)='"

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_GH_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*gh")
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
# OWNER never starts with "-", so a positional OWNER/REPO cannot be read as short options.
_REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+")
_OWNER = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*")
# gh reads an issue or pull request number too large for an int as a branch name.
_NUMBER = re.compile(r"[1-9][0-9]{0,9}")
_RUN_ID = re.compile(r"[1-9][0-9]*")
_SHA = re.compile(r"[0-9a-f]{40}")
_PATH = re.compile(r"[A-Za-z0-9._~%-]+(/[A-Za-z0-9._~%-]+)*")
_PERCENT = re.compile(r"%(?![0-9A-F]{2})")
_ENCODED_SEPARATOR = re.compile(r"%2[EeFf]")
_SEARCH_SCOPE = re.compile(r"(?i)(^|[^A-Za-z0-9_])(repo|org|user|owner):")
_MARKER_END = re.compile(r"\n\n<!-- branespace-github:[0-9A-Za-z-]{6,64} -->\Z")
_REFERENCE = re.compile(r"(?i)(#|\bGH-)[0-9]")
_ISSUE_LINK = re.compile(r"(?i)github\.com/[^/\s]+/[^/\s]+/(issues|pull)/[0-9]")
_MENTION = re.compile(r"@[A-Za-z0-9]")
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

# gh 2.96.0's top-level commands and the subcommands and aliases a mention may name. A word
# after a group that is not listed here ends the mention, so prose such as "gh run by
# Branespace" names only the group.
_GH_COMMANDS = {
    "agent-task": ("create", "list", "view"),
    "alias": ("delete", "import", "list", "set"),
    "api": (),
    "attestation": ("download", "trusted-root", "verify"),
    "auth": ("login", "logout", "refresh", "setup-git", "status", "switch", "token"),
    "browse": (),
    "cache": ("delete", "list"),
    "codespace": (
        "code", "cp", "create", "delete", "edit", "jupyter", "list", "logs", "ports", "rebuild",
        "ssh", "stop", "view",
    ),
    "completion": (),
    "config": ("clear-cache", "get", "list", "set"),
    "copilot": (),
    "extension": (
        "browse", "create", "exec", "install", "list", "remove", "search", "upgrade",
    ),
    "gist": ("clone", "create", "delete", "edit", "list", "rename", "view"),
    "gpg-key": ("add", "delete", "list"),
    "issue": (
        "close", "comment", "create", "delete", "develop", "edit", "list", "lock", "ls", "new",
        "pin", "reopen", "status", "transfer", "unlock", "unpin", "view",
    ),
    "label": ("clone", "create", "delete", "edit", "list"),
    "org": ("list",),
    "pr": (
        "checkout", "checks", "close", "co", "comment", "create", "diff", "edit", "list", "lock",
        "ls", "merge", "new", "ready", "reopen", "revert", "review", "status", "unlock",
        "update-branch", "view",
    ),
    "preview": ("prompter",),
    "project": (
        "close", "copy", "create", "delete", "edit", "field-create", "field-delete",
        "field-list", "item-add", "item-archive", "item-create", "item-delete", "item-edit",
        "item-list", "link", "list", "mark-template", "unlink", "view",
    ),
    "release": (
        "create", "delete", "delete-asset", "download", "edit", "list", "upload", "verify",
        "verify-asset", "view",
    ),
    "repo": (
        "archive", "autolink", "clone", "create", "delete", "deploy-key", "edit", "fork",
        "gitignore", "license", "list", "ls", "rename", "set-default", "sync", "unarchive",
        "view",
    ),
    "ruleset": ("check", "list", "view"),
    "run": ("cancel", "delete", "download", "list", "rerun", "view", "watch"),
    "search": ("code", "commits", "issues", "prs", "repos"),
    "secret": ("delete", "list", "set"),
    "ssh-key": ("add", "delete", "list"),
    "status": (),
    "variable": ("delete", "get", "list", "set"),
    "workflow": ("disable", "enable", "list", "run", "view"),
}
_ALLOWED_PATHS = frozenset(COMMAND_PAIRS)
# A lone group word whose allowed subcommands the skill runs is not itself a command.
_ALLOWED_GROUPS = frozenset(pair.split()[0] for pair in COMMAND_PAIRS)
# Options the documented requests and the user's setup lines use; any other option is forbidden.
_ALLOWED_OPTIONS = frozenset(
    {
        "--repo", "--json", "--state", "--limit", "--search", "--commit", "--name-only",
        "--method", "--header", "--jq", "--title", "--body", "--author", "--version",
    }
)
# A single backticked word that is also a JSON field the skill reads, such as `status`, is a
# field, not a command.
_FIELD_NAMES = frozenset(name for fields in FIELD_LISTS for name in fields.split(","))
_SPAN = re.compile(r"`([^`]+)`")
_PROSE_MENTION = re.compile(r"\bgh(?:\s+[a-z][a-z-]*)+")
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
    """Return the gh command a mention names, such as "pr checks" or "auth", or ''.

    A mention names a command when it starts with `gh`, or with a gh top-level command word.
    After `gh`, leading options are skipped.
    """
    words = mention.split()
    if words[:1] == ["gh"]:
        words = words[1:]
        while words and words[0].startswith("-"):
            words = words[1:]
    elif len(words) == 1 and words[0] in _FIELD_NAMES:
        return ""
    if not words or words[0] not in _GH_COMMANDS:
        return ""
    if len(words) > 1 and words[1] in _GH_COMMANDS[words[0]]:
        return " ".join(words[:2])
    return words[0]


def names_forbidden_command(mention: str) -> bool:
    """Allowlist check: any command except an allowed pair or a lone allowed group word."""
    path = command_path(mention)
    return bool(path) and path not in _ALLOWED_PATHS and path not in _ALLOWED_GROUPS


def _forbidden_options(text: str) -> list[str]:
    found = []
    for name, value in _OPTION_MENTION.findall(text):
        if name + value == "--name=value":
            continue  # how the documents describe the option form, not an option
        if name + value == HOSTNAME:
            continue  # the pinned host of the three `api` forms
        if name == "--method" and value not in ("", "=GET"):
            found.append(name + value)
        elif name not in _ALLOWED_OPTIONS:
            found.append(name)
    return found


def _names_gh(span: str) -> bool:
    """A span about gh: an option, `gh ...` or a gh command word, not another program's line."""
    first = span.split()[0]
    return first.startswith("-") or first == "gh" or first in _GH_COMMANDS


def forbidden_mentions(text: str) -> Counter:
    """Count the forbidden gh commands and options named outside fenced blocks.

    A command mention is a backticked span, or plain text where `gh` is followed by a command
    word. An option counts in a span about gh and anywhere in plain text.
    """
    prose = _FENCE.sub("", text)
    spans = [normalized(span) for span in _SPAN.findall(prose)]
    plain = _SPAN.sub(" ~ ", prose)
    mentions = spans + [normalized(match) for match in _PROSE_MENTION.findall(plain)]
    counted = Counter(
        command_path(mention) for mention in mentions if names_forbidden_command(mention)
    )
    for span in spans:
        if _names_gh(span):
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
    arguments = gh_placeholder(tuple(arguments))
    if not arguments or arguments[0] != "GH":
        raise AssertionError(f"request does not start with gh's path: {arguments!r}")
    for argument in arguments[1:]:
        if _ENV_ASSIGNMENT.match(argument):
            raise AssertionError(f"environment assignment {argument!r} in {arguments!r}")
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            raise AssertionError(f"argument over {MAX_ARGUMENT_BYTES} bytes in {arguments!r}")
    return _classify_tail(arguments[1:])


def gh_placeholder(arguments: tuple[str, ...]) -> tuple[str, ...]:
    """Put the documents' placeholder GH in place of gh's absolute path.

    The path never lies in a folder that other accounts or removable disks can fill. A first
    argument that is not gh's absolute path, or that has a "." or ".." part, stays as it is,
    and classify() refuses it.
    """
    program = arguments[0] if arguments else ""
    if not _GH_PATH.fullmatch(program) or {".", ".."} & set(program.split("/")):
        return arguments
    if _SHARED_FOLDER.match(program):
        raise AssertionError(
            "gh never runs from a folder that other accounts or removable disks can fill: "
            + repr(program)
        )
    return ("GH", *arguments[1:])


def _classify_tail(tail: tuple[str, ...]) -> str:
    match tail:
        case ("repo", "view", repository, fields):
            _check_pinned_repository(repository)
            _check_fields(fields, REPO_VIEW_FIELDS)
            return "view repository"
        case ("repo", "list", owner, limit, fields):
            if owner != "OWNER" and not _OWNER.fullmatch(owner):
                raise AssertionError(f"OWNER must be a bare user or organization: {owner!r}")
            _check_limit(limit)
            _check_fields(fields, REPO_LIST_FIELDS)
            return "list repositories"
        case ("issue", "list", repository, "--author=@me", "--state=all", "--limit=10", fields):
            _check_repository_option(repository)
            _check_fields(fields, CHECK_FIELDS)
            return CHECK_LABEL
        case ("issue", "list", repository, state, limit, fields, *rest):
            _check_list(repository, state, ISSUE_STATES, limit, fields, ISSUE_LIST_FIELDS, rest)
            return "list issues"
        case ("pr", "list", repository, state, limit, fields, *rest):
            _check_list(repository, state, PR_STATES, limit, fields, PR_LIST_FIELDS, rest)
            return "list pull requests"
        case ("issue", "view", number, repository, fields):
            _check_number(number, "NUMBER")
            _check_repository_option(repository)
            _check_fields(fields, ISSUE_VIEW_FIELDS, ISSUE_VIEW_FIELDS + WITH_COMMENTS)
            return "read issue"
        case ("pr", "view", number, repository, fields):
            _check_number(number, "NUMBER")
            _check_repository_option(repository)
            _check_fields(fields, PR_VIEW_FIELDS, PR_VIEW_FIELDS + WITH_COMMENTS)
            return "read pull request"
        case ("pr", "diff", number, repository, *rest) if rest in ([], ["--name-only"]):
            _check_number(number, "NUMBER")
            _check_repository_option(repository)
            return "list changed files" if rest else "read diff"
        case ("run", "list", repository, limit, fields, *rest) if len(rest) <= 1:
            _check_repository_option(repository)
            _check_limit(limit)
            _check_fields(fields, RUN_LIST_FIELDS)
            for option in rest:
                commit = option.removeprefix("--commit=")
                if commit == option or (commit != "SHA" and not _SHA.fullmatch(commit)):
                    raise AssertionError(f"--commit= takes a full lower-case SHA: {option!r}")
            return "list runs"
        case ("run", "view", run_id, repository, fields):
            _check_number(run_id, "RUN_ID")
            _check_repository_option(repository)
            _check_fields(fields, RUN_VIEW_FIELDS)
            return "read run"
        case ("api", "--hostname=github.com", endpoint, "--method=GET", option):
            return _classify_api(endpoint, option)
        case ("issue", "create", repository, title, body):
            _check_repository_option(repository)
            _check_title(title)
            _check_body(body)
            return "create issue"
        case ("issue", "comment", number, repository, body):
            _check_number(number, "NUMBER")
            _check_repository_option(repository)
            _check_body(body)
            return "comment on issue"
        case ("pr", "comment", number, repository, body):
            _check_number(number, "NUMBER")
            _check_repository_option(repository)
            _check_body(body)
            return "comment on pull request"
    raise AssertionError(f"tail is not one of the allowed command forms: {tail!r}")


def _check_repository(value: str) -> None:
    if value == "OWNER/REPO":
        return
    if not _REPO.fullmatch(value) or value.split("/")[1] in {".", ".."}:
        raise AssertionError(f"repository must be OWNER/REPO with no host or URL: {value!r}")


def _check_pinned_repository(value: str) -> None:
    """github.com/OWNER/REPO: the host in front, in lower case, then OWNER/REPO."""
    repository = value.removeprefix(HOST + "/")
    if repository == value:
        raise AssertionError(f"repository must start with {HOST}/: {value!r}")
    _check_repository(repository)


def _check_repository_option(argument: str) -> None:
    value = argument.removeprefix("--repo=")
    if value == argument:
        raise AssertionError(f"expected {REPO_OPTION}: {argument!r}")
    _check_pinned_repository(value)


def _check_number(value: str, placeholder: str) -> None:
    pattern = _RUN_ID if placeholder == "RUN_ID" else _NUMBER
    if value != placeholder and not pattern.fullmatch(value):
        raise AssertionError(f"{placeholder} must be a bare decimal number: {value!r}")


def _check_fields(argument: str, *allowed: str) -> None:
    if argument not in {"--json=" + fields for fields in allowed}:
        raise AssertionError(f"--json= must carry exactly the documented fields: {argument!r}")


def _check_limit(argument: str) -> None:
    match = re.fullmatch(r"--limit=([0-9]+)", argument)
    if match is None or not 1 <= int(match.group(1)) <= MAX_LIMIT:
        raise AssertionError(f"--limit must be attached and between 1 and {MAX_LIMIT}: {argument!r}")


def _check_list(repository, state, states, limit, fields, expected, rest) -> None:
    _check_repository_option(repository)
    if state.removeprefix("--state=") not in states or not state.startswith("--state="):
        raise AssertionError(f"--state= must be one of {sorted(states)}: {state!r}")
    _check_limit(limit)
    _check_fields(fields, expected)
    if len(rest) > 1:
        raise AssertionError(f"unexpected list options: {rest!r}")
    for option in rest:
        query = option.removeprefix("--search=")
        if query == option or not query or query.startswith("-"):
            raise AssertionError(f"--search= needs words not starting with '-': {option!r}")
        if query != "QUERY" and _SEARCH_SCOPE.search(query):
            raise AssertionError(f"QUERY must not name a repository, owner or user: {option!r}")
        # gh sends "( QUERY ) repo:OWNER/REPO ..." unescaped: a ")" or an unclosed quote lets an
        # OR reach past the repository qualifier.
        if "(" in query or ")" in query or query.count('"') % 2:
            raise AssertionError(f"QUERY needs no parentheses and paired quotes: {option!r}")


def _classify_api(endpoint: str, option: str) -> str:
    # The endpoint must start with repos/, so the graphql endpoint and full URLs never match;
    # the substring checks name the reasons explicitly.
    for forbidden in ("://", "{", "}", "#", " ", "//", ":"):
        if forbidden in endpoint:
            raise AssertionError(f"endpoint contains {forbidden!r}: {endpoint!r}")
    if _PERCENT.search(endpoint) or _ENCODED_SEPARATOR.search(endpoint):
        raise AssertionError(f"endpoint percent-encoding is malformed or hides . or /: {endpoint!r}")
    parts = endpoint.split("/", 3)
    if len(parts) != 4 or parts[0] != "repos":
        raise AssertionError(f"endpoint must start with repos/OWNER/REPO/: {endpoint!r}")
    _check_repository("/".join(parts[1:3]))
    rest = parts[3]
    if rest.startswith("commits/"):
        ref = rest.removeprefix("commits/")
        if ref != "REF":
            _check_path(ref, "REF")
        if option != SHA_HEADER:
            raise AssertionError(f"resolve ref takes only the SHA header: {option!r}")
        return "resolve ref"
    match = re.fullmatch(r"contents(?:/(?P<path>[^?]+))?\?ref=(?P<sha>[^?&=]+)", rest)
    if match is None:
        raise AssertionError(f"endpoint is not one of the three gh api forms: {endpoint!r}")
    path, sha = match.group("path"), match.group("sha")
    if path is not None and path != "PATH":
        _check_path(path, "PATH")
    if sha != "SHA" and not _SHA.fullmatch(sha):
        raise AssertionError(f"?ref= takes a full lower-case SHA from resolve ref: {sha!r}")
    if option == FOLDER_JQ:
        return "list folder"
    if option == RAW_HEADER and path is not None:
        return "read file"
    raise AssertionError(f"unexpected option for the contents endpoint: {option!r}")


def _check_path(value: str, name: str) -> None:
    if not _PATH.fullmatch(value):
        raise AssertionError(f"{name} must be percent-encoded parts joined by '/': {value!r}")
    if any(part in {".", ".."} for part in value.split("/")):
        raise AssertionError(f"{name} must not contain '.' or '..' parts: {value!r}")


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


def _check_body(argument: str) -> None:
    value = argument.removeprefix("--body=")
    if value == argument or not value.strip():
        raise AssertionError(f"--body= takes the agreed text: {argument!r}")
    if value == "BODY":
        return
    if len(value.encode("utf-8")) > MAX_BODY_BYTES:
        raise AssertionError(f"body over {MAX_BODY_BYTES} bytes")
    _check_padding(value)
    if not _MARKER_END.search(value):
        raise AssertionError(f"body must end with the marker after a blank line: {value!r}")
    text = value[: _MARKER_END.search(value).start()]
    _check_text(text)
    if any(line.startswith("/") for line in text.split("\n")):
        raise AssertionError(f"no line may start with '/': {value!r}")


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
    if "<!--" in text:
        raise AssertionError(f"documented write text contains an HTML comment: {text!r}")
    for pattern, what in (
        (_MENTION, "an @ mention"),
        (_REFERENCE, "a #N or GH-N reference"),
        (_ISSUE_LINK, "a link to an issue or pull request"),
        (_HTML_TAG, "raw HTML"),
    ):
        if pattern.search(text):
            raise AssertionError(f"documented write text contains {what}: {text!r}")
    if "](" in text or "![" in text:
        raise AssertionError(f"documented write text contains a Markdown link or image: {text!r}")
