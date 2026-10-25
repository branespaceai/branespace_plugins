"""Shared facts and parsers for the Google Drive skill tests.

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
SKILL_DIR = ROOT / "skills" / "google-drive"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.google_drive"
SKILL_NAME = "google-drive"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

ALLOWED_COMMANDS = ("drive.ls", "drive.drives", "drive.get", "drive.download")
ALLOWLIST_ARGUMENT = "--enable-commands-exact=" + ",".join(ALLOWED_COMMANDS)
READ_PREFIX = (
    "GOG",
    "--account=ACCOUNT",
    "--json",
    "--no-input",
    "--readonly",
    "--wrap-untrusted",
    ALLOWLIST_ARGUMENT,
)
# gog refuses --json together with --out=-, so drive download drops exactly that flag.
CONTENT_PREFIX = tuple(argument for argument in READ_PREFIX if argument != "--json")
VERSION_ARGUMENTS = ("GOG", "--version")

LIST_FIELDS = (
    "--fields=nextPageToken,files(id,name,mimeType,size,modifiedTime,"
    "ownedByMe,sharedWithMeTime,driveId,"
    "capabilities/canDownload,shortcutDetails(targetId,targetMimeType))"
)
GET_FIELDS = (
    "--fields=id,name,mimeType,size,modifiedTime,version,trashed,"
    "ownedByMe,sharedWithMeTime,parents,driveId,"
    "capabilities(canDownload,canListChildren),shortcutDetails(targetId,targetMimeType)"
)
# The first published list mask, kept only as a rejected shape.
OLD_LIST_FIELDS = (
    "--fields=nextPageToken,files(id,name,mimeType,size,modifiedTime,"
    "capabilities/canDownload,shortcutDetails(targetId,targetMimeType))"
)
SHARED_QUERY = "--query=sharedWithMe = true and trashed = false"
STARRED_QUERY = "--query=starred = true and trashed = false"
NAME_QUERY = "--query=name contains 'NAME_TEXT' and trashed = false"
BOB_QUERY = "--query=name contains 'Bob\\'s plan' and trashed = false"

TAILS = {
    "list folder": ("drive", "ls", "--parent=FOLDER_ID", "--max=10", LIST_FIELDS),
    "list recent files": ("drive", "ls", "--all", "--max=10", LIST_FIELDS),
    "list shared with me": ("drive", "ls", "--all", SHARED_QUERY, "--max=10", LIST_FIELDS),
    "list starred": ("drive", "ls", "--all", STARRED_QUERY, "--max=10", LIST_FIELDS),
    "find by name": ("drive", "ls", "--all", NAME_QUERY, "--max=10", LIST_FIELDS),
    "list shared drives": ("drive", "drives", "--max=10"),
    "read details": ("drive", "get", "FILE_ID", GET_FIELDS),
    "read google doc": ("drive", "download", "FILE_ID", "--format=txt", "--out=-"),
    "read google sheet": ("drive", "download", "FILE_ID", "--format=csv", "--out=-"),
    "read text file": ("drive", "download", "FILE_ID", "--out=-"),
}
TAIL_COMMANDS = {
    name: ".".join(word for word in tail if word.islower() and not word.startswith("-"))
    for name, tail in TAILS.items()
}
READ_LIMIT_BYTES = 65536
TEXT_MIME_TYPES = ("text/plain", "text/markdown", "text/csv", "application/json")


def prefix_for(tail: tuple[str, ...]) -> tuple[str, ...]:
    return CONTENT_PREFIX if tail[:2] == ("drive", "download") else READ_PREFIX


_SCOPE = "https://www.googleapis.com/auth/"
SIGN_IN = "gog auth add you@gmail.com --services drive --readonly"
SIGN_IN_ALL_FOUR = (
    "gog auth add you@gmail.com --services gmail,people,calendar,drive --readonly "
    f"--gmail-scope readonly --extra-scopes {_SCOPE}gmail.compose,{_SCOPE}contacts.readonly"
)
# Drive-local and untried: it cannot be combined with other gog skills.
SIGN_IN_METADATA = (
    "gog auth add you@gmail.com --services people --readonly "
    f"--extra-scopes {_SCOPE}drive.metadata.readonly"
)
SIGN_IN_LINES = (SIGN_IN, SIGN_IN_ALL_FOUR, SIGN_IN_METADATA)
DRY_RUN = "gog --json --dry-run auth add you@gmail.com --services drive --readonly"
ENV_CHECK = "env | grep -oE '^(GOG_[A-Z_]*|XDG_(CONFIG|DATA)_HOME)='"
ENV_CHECK_POWERSHELL = "Get-ChildItem Env:GOG_*,Env:XDG_* | Select-Object Name"

# The rule of the shared gog-skill sign-in block, in executable form.
_CANONICAL_SERVICES = ("gmail", "people", "calendar", "drive")
_CANONICAL_EXTRA_SCOPES = {
    "gmail": _SCOPE + "gmail.compose",
    "people": _SCOPE + "contacts.readonly",
}


def canonical_sign_in(services: set[str] | frozenset[str]) -> str:
    """Return the sign-in line the shared rule builds for a set of gog services."""
    if not services or not set(services) <= set(_CANONICAL_SERVICES):
        raise ValueError(f"unknown gog skill services: {sorted(services)!r}")
    ordered = [service for service in _CANONICAL_SERVICES if service in services]
    line = f"gog auth add you@gmail.com --services {','.join(ordered)} --readonly"
    if "gmail" in services:
        line += " --gmail-scope readonly"
    extra = [_CANONICAL_EXTRA_SCOPES[s] for s in ordered if s in _CANONICAL_EXTRA_SCOPES]
    if extra:
        line += " --extra-scopes " + ",".join(extra)
    return line


# The shared gog-skill sign-in block, byte for byte as the owner approved it for
# every gog skill. README.md and setup.md each carry it once, after the
# Drive-only line and its scope explanation. Change it only together with the
# other gog skills.
CANONICAL_SIGN_IN_BLOCK = "\n".join(
    (
        "gog keeps one sign-in per account and OAuth client, so a later sign-in for",
        "the same address replaces this one, and this one replaces an earlier one. To",
        "use several gog skills with one account, sign in once with a line built by",
        "this rule instead of each skill's own line:",
        "",
        "1. After `--services`, list the service of each gog skill in use, in this",
        "   order and separated by commas: `gmail` for Gmail, `people` for Google",
        "   Contacts, `calendar` for Google Calendar and `drive` for Google Drive.",
        "2. Always add `--readonly`.",
        "3. With `gmail`, add `--gmail-scope readonly`.",
        "4. Add `--extra-scopes` followed by, in this order and separated by commas,",
        "   `https://www.googleapis.com/auth/gmail.compose` with `gmail` and",
        "   `https://www.googleapis.com/auth/contacts.readonly` with `people`. Leave",
        "   `--extra-scopes` out when neither applies.",
        "5. Before signing in, check the line with `--json --dry-run` right after",
        "   `gog`, as shown below.",
        "",
        "For all four skills the line is:",
        "",
        "```sh",
        SIGN_IN_ALL_FOUR,
        "```",
        "",
        "Every skill's own line follows the same rule. `gmail.compose`, which the Gmail",
        "skill needs for drafts, also permits sending, so leave `gmail` out unless the",
        "Gmail skill is in use. The Gmail skill's no-send guards are gog",
        "configuration, not part of the sign-in, so they stay in place.",
        "",
    )
)

USER_TERMINAL_COMMANDS = (
    re.compile(r"gog --version"),
    re.compile(r"gog auth credentials \S+"),
    *(re.compile(re.escape(line)) for line in (*SIGN_IN_LINES, DRY_RUN)),
    re.compile(r"gog auth doctor --check"),
    re.compile(r"gog auth list"),
    re.compile(r"gog --account you@gmail\.com --readonly drive ls --max=1"),
)
# The other lines the user runs in their own terminal: installing gog and the names-only
# environment check. README.md also shows Core's plugin lifecycle (CORE_LIFECYCLE_LINES).
OTHER_TERMINAL_LINES = (
    "brew install openclaw/tap/gogcli",
    "go install github.com/openclaw/gogcli/cmd/gog@latest",
    ENV_CHECK,
)
CORE_LIFECYCLE_LINES = (
    re.compile(r"export BRANESPACE_(CORE|PLUGINS|HOME)=/absolute/path/to/[a-z_-]+"),
    re.compile(
        r'"\$BRANESPACE_CORE/\.venv/bin/branespace" plugins (install|enable|activate) '
        + re.escape(PLUGIN_ID)
        + r' --home "\$BRANESPACE_HOME"( --plugin-source-root "\$BRANESPACE_PLUGINS")?'
    ),
)


def is_documented_terminal_line(line: str, *, readme: bool) -> bool:
    """A user-terminal line is a documented gog step, install line or check; README.md also
    shows Core's plugin lifecycle."""
    if any(pattern.fullmatch(line) for pattern in USER_TERMINAL_COMMANDS):
        return True
    if line in OTHER_TERMINAL_LINES:
        return True
    return readme and any(pattern.fullmatch(line) for pattern in CORE_LIFECYCLE_LINES)


# Every top-level command name and alias in gog v0.42.0 (internal/cmd/root.go:66-114).
# "__complete" is hidden; it is listed for completeness.
GOG_TOP_LEVEL = frozenset(
    (
        *("send", "ls", "list", "search", "find", "open", "browse", "download", "dl", "upload"),
        *("up", "put", "login", "logout", "status", "st", "me", "whoami", "who-am-i", "auth"),
        *("backup", "batch", "groups", "group", "admin", "drive", "drv", "docs", "doc", "slides"),
        *("slide", "calendar", "cal", "maps", "map", "classroom", "class", "time", "update"),
        *("gmail", "mail", "email", "chat", "contacts", "contact", "tasks", "task", "people"),
        *("person", "keep", "sheets", "sheet", "forms", "form", "sites", "site", "meet", "meeting"),
        *("zoom", "appscript", "script", "apps-script", "analytics", "ga", "searchconsole", "gsc"),
        *("search-console", "webmasters", "adsense", "youtube", "yt", "photos", "photo", "api"),
        *("config", "schema", "help-json", "helpjson", "mcp", "version", "completion"),
        "__complete",
    )
)
# Every drive subcommand and alias in gog v0.42.0 (DriveCmd in internal/cmd/drive.go)
# except the four allowed ones.
FORBIDDEN_DRIVE_WORDS = tuple(
    (
        *("upload", "sync", "mkdir", "copy", "move", "rename", "delete", "rm", "del", "shortcut"),
        *("shortcuts", "share", "unshare", "bulk", "permissions", "audit", "labels", "label"),
        *("comments", "changes", "revisions", "revision", "activity", "raw", "tree", "inventory"),
        *("du", "url", "search"),
    )
)
FORBIDDEN_PATHS = frozenset(
    {"*", "all", "drive"}
    | {f"drive.{word}" for word in FORBIDDEN_DRIVE_WORDS}
    | (GOG_TOP_LEVEL - {"drive"})
)
# Parents that only name a service or group when written alone in prose.
_GROUP_PATHS = frozenset({"*", "all", "drive"})
FORBIDDEN_ARGUMENTS = frozenset(
    {
        "upload",
        "up",
        "put",
        "sync",
        "mkdir",
        "copy",
        "move",
        "rename",
        "delete",
        "rm",
        "del",
        "shortcut",
        "shortcuts",
        "share",
        "unshare",
        "bulk",
        "labels",
        "label",
        "comments",
        "changes",
        "revisions",
        "revision",
        "permissions",
        "audit",
        "activity",
        "raw",
        "tree",
        "inventory",
        "du",
        "url",
        "search",
        "find",
        "list",
        "dl",
        "drv",
        "open",
        "docs",
        "doc",
        "sheets",
        "sheet",
        "slides",
        "slide",
        "forms",
        "sites",
        "backup",
        "batch",
        "gmail",
        "contacts",
        "people",
        "calendar",
        "auth",
        "login",
        "logout",
        "config",
        "api",
        "mcp",
        "browse",
        "form",
        "site",
        "send",
        "st",
        "me",
        "whoami",
        "who-am-i",
        "status",
        "help",
        "--",
        "-y",
        "-n",
        "-j",
        "-p",
        "-v",
        "-a",
        "-q",
        "-h",
    }
)
# Never "--no-" as a prefix: it would hit --no-input.
FORBIDDEN_FLAG_PREFIXES = (
    "--force",
    "--yes",
    "--assume-yes",
    "--dry-run",
    "--dryrun",
    "--noop",
    "--preview",
    "--access-token",
    "--client",
    "--home",
    "--quota-project",
    "--enable-commands=",
    "--disable-commands",
    "--results-only",
    "--select",
    "--pick",
    "--project",
    "--plain",
    "--tsv",
    "--machine",
    "--non-interactive",
    "--noninteractive",
    "--verbose",
    "--color",
    "--acct",
    "--limit",
    "--cursor",
    "--global",
    "--raw",
    "--all-",
    "--no-all-drives",
    "--drive",
    "--sort",
    "--order",
    "--output",
    "--overwrite",
    "--tab",
    "--permanent",
    "--notify",
    "--fail-empty",
    "--help",
)
# Each prefix flag may appear at most once: gog keeps the last value of a
# repeated flag and accepts root flags after the command words.
_PREFIX_FLAG_NAMES = (
    "--account",
    "--json",
    "--no-input",
    "--readonly",
    "--wrap-untrusted",
    "--enable-commands-exact",
)

_FENCE = re.compile(r"^```([a-z]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
_SPAN = re.compile(r"`([^`\n]+)`")
_COMMAND_WORD = re.compile(r"[a-z][a-z-]*")
# Root options that take a separate value: --account (also --acct and -a) and a short cluster
# ending in a, such as -ja. Another option's separate value is skipped only when it looks like
# one: it does not start with "-" and contains @, = or /.
_ACCOUNT_OPTION = re.compile(r"--account|--acct|-[a-z]*a")
_VALUE_MARK = re.compile(r"[@=/]")
_TOP_LEVEL = GOG_TOP_LEVEL
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_GOG_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*gog")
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
_ID = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]{0,199}")
_PAGE = re.compile(r"--page=(PAGE_TOKEN|[0-9A-Za-z_.~!+/=][0-9A-Za-z_.~!+/=-]*)")
_NAME = re.compile(r"--query=name contains '((?:[^'\\]|\\['\\])+)' and trashed = false")
# SKILL.md allows no line breaks, tabs, other control characters, or invisible or
# bidirectional characters in NAME_TEXT. These categories cover controls (Cc), format
# and bidirectional controls (Cf), line and paragraph separators (Zl, Zp), and code
# points that render as nothing (Cs, Co, Cn).
_INVISIBLE_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"})
# Unicode Default_Ignorable_Code_Point ranges that fall outside those categories.
_DEFAULT_IGNORABLE = (
    (0x034F, 0x034F),
    (0x115F, 0x1160),
    (0x17B4, 0x17B5),
    (0x180B, 0x180F),
    (0x3164, 0x3164),
    (0xFE00, 0xFE0F),
    (0xFFA0, 0xFFA0),
    (0xE0000, 0xE0FFF),
)


def _invisible(character: str) -> bool:
    code = ord(character)
    return unicodedata.category(character) in _INVISIBLE_CATEGORIES or any(
        low <= code <= high for low, high in _DEFAULT_IGNORABLE
    )


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def sh_lines(path: Path) -> list[str]:
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def prose(text: str) -> str:
    """Return the text with every fenced block removed."""
    return _FENCE.sub("", text)


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def normalized(text: str) -> str:
    return " ".join(text.split())


def setup_step(text: str, title: str) -> str:
    """Return one numbered setup step, from its heading to the next heading of any level."""
    start = re.search(rf"^#+ {re.escape(title)}\n", text, re.MULTILINE).start()
    end = re.compile(r"^#", re.MULTILINE).search(text, start + 1)
    return text[start : end.start() if end else len(text)]


def _skip_options(words: list[str]) -> list[str]:
    """Drop the options at the start of words, each with its separate value, if any."""
    index = 0
    while index < len(words) and words[index].startswith("-"):
        option = words[index]
        index += 1
        if "=" in option or index == len(words) or words[index].startswith("-"):
            continue
        if _ACCOUNT_OPTION.fullmatch(option) or _VALUE_MARK.search(words[index]):
            index += 1
    return words[index:]


def _path_from(words: list[str]) -> str:
    """Join the leading command words; a word with trailing punctuation ends the path."""
    path = []
    for word in words:
        bare = word.rstrip(".,;:!?)")
        if not _COMMAND_WORD.fullmatch(bare):
            break
        path.append(bare)
        if bare != word:
            break
    return ".".join(path)


def command_path(span: str) -> str:
    """Return the dotted gog command path a backticked span names, or ''."""
    words = span.split()
    if words[:1] == ["gog"] and len(words) > 1 and _COMMAND_WORD.fullmatch(words[1]):
        return _path_from(words[1:])
    start = next((i for i, word in enumerate(words) if word in _TOP_LEVEL), None)
    return "" if start is None else _path_from(words[start:])


def _is_forbidden_path(path: str) -> bool:
    parts = path.split(".")
    prefixes = {".".join(parts[: count + 1]) for count in range(len(parts))}
    return bool(prefixes & (FORBIDDEN_PATHS - _GROUP_PATHS))


def names_forbidden_command(span: str) -> bool:
    path = command_path(span)
    # Any `gog <word>` other than `gog drive ...` is outside the four allowed commands,
    # including a command that a later gog version adds.
    if span.split()[:1] == ["gog"] and path and path.split(".")[0] != "drive":
        return True
    return _is_forbidden_path(path)


def forbidden_mentions(text: str) -> Counter:
    """Count backticked spans outside fenced blocks that name a forbidden command."""
    return Counter(span for span in _SPAN.findall(prose(text)) if names_forbidden_command(span))


def plain_forbidden_mentions(text: str) -> Counter:
    """Count unquoted forbidden command words outside fenced blocks and backticked spans.

    Prose uses "gog" and "drive" as ordinary words ("gog prints", "shared drive
    names"), so only a path that starts right after "gog" and its options, or at
    "drive", counts.
    """
    words = _SPAN.sub(" | ", prose(text)).split()
    found: Counter = Counter()
    # Where a path after "gog" starts, so that its "drive" is not counted a second time.
    after_gog: set[int] = set()
    for index, word in enumerate(words):
        if word in ("gog", "Gog"):
            rest = _skip_options(words[index + 1 :])
            after_gog.add(len(words) - len(rest))
            path = _path_from(rest)
        elif word == "drive" and index not in after_gog:
            path = _path_from(words[index:])
        else:
            continue
        if path and _is_forbidden_path(path):
            found[path] += 1
    return found


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the allowlist path of one documented request, or raise AssertionError."""
    arguments = gog_placeholder(tuple(arguments))
    if arguments == VERSION_ARGUMENTS:
        return "version"
    for argument in arguments:
        if argument in FORBIDDEN_ARGUMENTS or argument.startswith(FORBIDDEN_FLAG_PREFIXES):
            raise AssertionError(f"forbidden argument {argument!r} in {arguments!r}")
        if argument.startswith("-") and not argument.startswith("--"):
            raise AssertionError(f"short flag {argument!r} in {arguments!r}")
        if _ENV_ASSIGNMENT.match(argument):
            raise AssertionError(f"environment assignment {argument!r} in {arguments!r}")
    names = [argument.split("=", 1)[0] for argument in arguments]
    for flag in _PREFIX_FLAG_NAMES:
        if names.count(flag) > 1:
            raise AssertionError(f"repeated prefix flag {flag!r} in {arguments!r}")
    if arguments[: len(READ_PREFIX)] == READ_PREFIX:
        has_json, tail = True, arguments[len(READ_PREFIX) :]
    elif arguments[: len(CONTENT_PREFIX)] == CONTENT_PREFIX:
        has_json, tail = False, arguments[len(CONTENT_PREFIX) :]
    else:
        raise AssertionError(f"request does not start with a fixed prefix: {arguments!r}")
    path = _classify_tail(tail)
    if has_json != (path != "drive.download"):
        raise AssertionError(
            f"--json must be present exactly when the command is not drive download: {arguments!r}"
        )
    return path


def gog_placeholder(arguments: tuple[str, ...]) -> tuple[str, ...]:
    """Put the documents' placeholder GOG in place of gog's absolute path.

    The path never lies in a folder that other accounts or removable disks can fill. A first
    argument that is not gog's absolute path, or that has a "." or ".." part, stays as it is,
    and the prefix check refuses it.
    """
    program = arguments[0] if arguments else ""
    if not _GOG_PATH.fullmatch(program) or {".", ".."} & set(program.split("/")):
        return arguments
    if _SHARED_FOLDER.match(program):
        raise AssertionError(
            "gog never runs from a folder that other accounts or removable disks can fill: "
            + repr(program)
        )
    return ("GOG", *arguments[1:])


def _classify_tail(tail: tuple[str, ...]) -> str:
    match tail:
        case ("drive", "ls", parent, maximum, fields, *page) if parent.startswith("--parent="):
            _check_id(parent.removeprefix("--parent="), "FOLDER_ID")
            _check_max(maximum)
            _check_fields(fields, LIST_FIELDS)
            _check_page(page)
            return "drive.ls"
        case ("drive", "ls", "--all", maximum, fields, *page) if maximum.startswith("--max="):
            _check_max(maximum)
            _check_fields(fields, LIST_FIELDS)
            _check_page(page)
            return "drive.ls"
        case ("drive", "ls", "--all", query, maximum, fields, *page):
            _check_query(query)
            _check_max(maximum)
            _check_fields(fields, LIST_FIELDS)
            _check_page(page)
            return "drive.ls"
        case ("drive", "drives", maximum, *page):
            _check_max(maximum)
            _check_page(page)
            return "drive.drives"
        case ("drive", "get", file_id, fields):
            _check_id(file_id, "FILE_ID")
            _check_fields(fields, GET_FIELDS)
            return "drive.get"
        case ("drive", "download", file_id, "--format=txt" | "--format=csv", "--out=-"):
            _check_id(file_id, "FILE_ID")
            return "drive.download"
        case ("drive", "download", file_id, "--out=-"):
            _check_id(file_id, "FILE_ID")
            return "drive.download"
    raise AssertionError(f"tail is not one of the ten allowed forms: {tail!r}")


def _check_id(value: str, placeholder: str) -> None:
    if value != placeholder and not _ID.fullmatch(value):
        raise AssertionError(f"IDs hold only letters, digits, '-' and '_': {value!r}")


def _check_max(argument: str) -> None:
    match = re.fullmatch(r"--max=([0-9]+)", argument)
    if match is None or not 1 <= int(match.group(1)) <= 25:
        raise AssertionError(f"--max must be attached and between 1 and 25: {argument!r}")


def _check_fields(argument: str, expected: str) -> None:
    if argument != expected:
        raise AssertionError(f"--fields must be exactly the documented mask: {argument!r}")


def _check_page(page: list[str]) -> None:
    if len(page) > 1 or (page and not _PAGE.fullmatch(page[0])):
        raise AssertionError(f"at most one --page= with one non-empty page token: {page!r}")


def _check_query(argument: str) -> None:
    if argument in (SHARED_QUERY, STARRED_QUERY):
        return
    match = _NAME.fullmatch(argument)
    if match is None or len(match.group(1)) > 200:
        raise AssertionError(f"not one of the three documented queries: {argument!r}")
    hidden = [f"U+{ord(character):04X}" for character in match.group(1) if _invisible(character)]
    if hidden:
        raise AssertionError(f"control or invisible characters {hidden} in {argument!r}")
