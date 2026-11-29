"""Shared facts and parsers for the Google Sheets skill tests.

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
SKILL_DIR = ROOT / "skills" / "google-sheets"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.google_sheets"
SKILL_NAME = "google-sheets"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

ALLOWED_COMMANDS = ("drive.ls", "sheets.metadata", "sheets.get", "sheets.append", "sheets.update")
WRITE_COMMANDS = frozenset({"sheets.append", "sheets.update"})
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
# gog's --readonly transport would refuse the two writes, so they drop exactly that flag.
WRITE_PREFIX = tuple(argument for argument in READ_PREFIX if argument != "--readonly")
VERSION_ARGUMENTS = ("GOG", "--version")

SPREADSHEET_MIME = "application/vnd.google-apps.spreadsheet"
LIST_FIELDS = (
    "--fields=nextPageToken,files(id,name,mimeType,modifiedTime,"
    "ownedByMe,sharedWithMeTime,driveId,capabilities/canEdit)"
)
# The Google Drive skill's list mask, kept only as a rejected shape here.
DRIVE_SKILL_LIST_FIELDS = (
    "--fields=nextPageToken,files(id,name,mimeType,size,modifiedTime,"
    "ownedByMe,sharedWithMeTime,driveId,"
    "capabilities/canDownload,shortcutDetails(targetId,targetMimeType))"
)
RECENT_QUERY = f"--query=mimeType = '{SPREADSHEET_MIME}' and trashed = false"
NAME_QUERY = (
    f"--query=mimeType = '{SPREADSHEET_MIME}' and name contains 'NAME_TEXT' and trashed = false"
)
BOB_QUERY = f"--query=mimeType = '{SPREADSHEET_MIME}' and name contains 'Bob\\'s budget' and trashed = false"
RAW_INPUT = "--input=RAW"
INSERT_ROWS = "--insert=INSERT_ROWS"
APPEND_RANGE = "'TITLE'!A1"
VALUES_PLACEHOLDER = "--values-json=VALUES"

TAILS = {
    "list recent spreadsheets": ("drive", "ls", "--all", RECENT_QUERY, "--max=10", LIST_FIELDS),
    "find by name": ("drive", "ls", "--all", NAME_QUERY, "--max=10", LIST_FIELDS),
    "read metadata": ("sheets", "metadata", "SPREADSHEET_ID"),
    "read range": ("sheets", "get", "SPREADSHEET_ID", "RANGE"),
    "append rows": (
        "sheets",
        "append",
        "SPREADSHEET_ID",
        APPEND_RANGE,
        VALUES_PLACEHOLDER,
        INSERT_ROWS,
        RAW_INPUT,
    ),
    "update range": ("sheets", "update", "SPREADSHEET_ID", "RANGE", VALUES_PLACEHOLDER, RAW_INPUT),
}
TAIL_COMMANDS = {name: ".".join(tail[:2]) for name, tail in TAILS.items()}

READ_MAX_ROWS, READ_MAX_CELLS = 100, 500
WRITE_MAX_ROWS, WRITE_MAX_CELLS = 20, 100
VALUES_MAX_CHARACTERS, VALUES_MAX_BYTES = 2000, 8000
TITLE_MAX_CHARACTERS = 100
NAME_MAX_CHARACTERS = 200
NUMBER_MAX_DIGITS = 15
# Text that Google would read as a formula if --input=RAW were lost.
FORMULA_STARTS = ("=", "+", "-", "@")


def prefix_for(tail: tuple[str, ...]) -> tuple[str, ...]:
    return WRITE_PREFIX if ".".join(tail[:2]) in WRITE_COMMANDS else READ_PREFIX


_SCOPE = "https://www.googleapis.com/auth/"
METADATA_SCOPE = _SCOPE + "drive.metadata.readonly"
SHEETS_READ_SCOPE = _SCOPE + "spreadsheets.readonly"
SHEETS_WRITE_SCOPE = _SCOPE + "spreadsheets"
_CARRIER = "gog auth add you@gmail.com --services people --readonly"
SIGN_IN = f"{_CARRIER} --extra-scopes {METADATA_SCOPE},{SHEETS_READ_SCOPE}"
SIGN_IN_WRITES = f"{_CARRIER} --extra-scopes {METADATA_SCOPE},{SHEETS_WRITE_SCOPE}"
SIGN_IN_ALL_FOUR = (
    "gog auth add you@gmail.com --services gmail,people,calendar,drive --readonly "
    f"--gmail-scope readonly --extra-scopes {_SCOPE}gmail.compose,{_SCOPE}contacts.readonly"
)
SIGN_IN_ALL_FIVE = f"{SIGN_IN_ALL_FOUR},{SHEETS_READ_SCOPE}"
SIGN_IN_LINES = (SIGN_IN, SIGN_IN_WRITES, SIGN_IN_ALL_FOUR, SIGN_IN_ALL_FIVE)
DRY_RUN = "gog --json --dry-run " + SIGN_IN.removeprefix("gog ")
ENV_CHECK = "env | grep -oE '^(GOG_[A-Z_]*|XDG_(CONFIG|DATA)_HOME)='"
ENV_CHECK_POWERSHELL = "Get-ChildItem Env:GOG_*,Env:XDG_* | Select-Object Name"
CHECK_LINE = "gog --account you@gmail.com --readonly drive ls --max=1"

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


def sheets_sign_in(services: set[str] | frozenset[str], *, writes: bool) -> str:
    """Return the line that this skill's addition to the shared rule builds.

    With no other gog skill, `people` only carries the extra scopes, without the Contacts
    scope; Drive metadata is added unless `drive` already reads every file.
    """
    line = canonical_sign_in(services) if services else _CARRIER
    scopes = [] if "drive" in services else [METADATA_SCOPE]
    scopes.append(SHEETS_WRITE_SCOPE if writes else SHEETS_READ_SCOPE)
    joiner = "," if " --extra-scopes " in line else " --extra-scopes "
    return line + joiner + ",".join(scopes)


# The shared gog-skill sign-in block, byte for byte as the owner approved it for
# every gog skill. README.md and setup.md each carry it once, after this skill's
# own two lines and their scope explanation. Change it only together with the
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
# This skill's own paragraph after the shared block, the same in README.md and setup.md.
SHEETS_ADDITION = (
    "That rule names the four earlier gog skills; it does not cover Google Sheets yet. To add"
    " Google Sheets to a line built by it, before step 5: if no other gog skill is in use, list"
    " only `people` after `--services`, without the Contacts scope, which belongs to the Google"
    " Contacts skill; then add at the end of `--extra-scopes`, adding the flag when the line has"
    f" none, `{METADATA_SCOPE}` unless `drive` is listed, and then `{SHEETS_READ_SCOPE}`, or"
    f" `{SHEETS_WRITE_SCOPE}` with the writes, separated by commas. This skill's own two lines"
    " above are built that way. For all five skills, read-only, the line is:"
)

USER_TERMINAL_COMMANDS = (
    re.compile(r"gog --version"),
    re.compile(r"gog auth credentials \S+"),
    *(re.compile(re.escape(line)) for line in (*SIGN_IN_LINES, DRY_RUN)),
    re.compile(r"gog auth doctor --check"),
    re.compile(r"gog auth list"),
    re.compile(re.escape(CHECK_LINE)),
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


# Every top-level command name and alias in gog v0.48.1 (internal/cmd/root.go, CLI struct),
# unchanged since v0.42.0. "__complete" is hidden; it is listed for completeness.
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
# Every drive subcommand and alias in gog v0.48.1 (DriveCmd in internal/cmd/drive.go) except
# `ls`, the only one this skill runs.
FORBIDDEN_DRIVE_WORDS = tuple(
    (
        *("upload", "sync", "mkdir", "copy", "move", "rename", "delete", "rm", "del", "shortcut"),
        *("shortcuts", "share", "unshare", "bulk", "permissions", "audit", "labels", "label"),
        *("comments", "changes", "revisions", "revision", "activity", "raw", "tree", "inventory"),
        *("du", "url", "search", "drives", "get", "download"),
    )
)
# Every sheets subcommand and alias in gog v0.48.1 (SheetsCmd in internal/cmd/sheets.go) except
# the four this skill runs, `get`, `update`, `append` and `metadata`. Their aliases `read`,
# `show`, `edit`, `set`, `add` and `info` are forbidden spellings.
FORBIDDEN_SHEETS_WORDS = tuple(
    (
        *("read", "show", "edit", "set", "batch-update", "batch", "batch-request", "add"),
        *("insert", "delete-dimension", "delete-dim", "clear", "format", "conditional-format"),
        *("cf", "conditional-formats", "validation", "data-validation", "validations"),
        *("banding", "banded-ranges", "filter", "filters", "basic-filter", "basic-filters"),
        *("merge", "unmerge", "copy-paste", "fill", "copy-range", "number-format", "freeze"),
        *("resize-columns", "resize-rows", "read-format", "get-format", "format-read", "notes"),
        *("update-note", "set-note", "find-replace", "links", "hyperlinks", "named-ranges"),
        *("namedranges", "nr", "table", "tables", "datasource", "data-source", "data-sources"),
        *("connected-sheets", "info", "raw", "create", "new", "copy", "cp", "duplicate", "export"),
        *("download", "dl", "chart", "charts", "add-tab", "add-sheet", "duplicate-tab"),
        *("rename-tab", "rename-sheet", "delete-tab", "delete-sheet", "reorder-tab", "move-tab"),
        *("reorder-sheet", "move-sheet"),
    )
)
_SERVICES = ("drive", "sheets")
FORBIDDEN_PATHS = frozenset(
    {"*", "all", *_SERVICES}
    | {f"drive.{word}" for word in FORBIDDEN_DRIVE_WORDS}
    | {f"sheets.{word}" for word in FORBIDDEN_SHEETS_WORDS}
    | (GOG_TOP_LEVEL - set(_SERVICES))
)
# Parents that only name a service or group when written alone in prose.
_GROUP_PATHS = frozenset({"*", "all", *_SERVICES})
# The words of the six allowed tails; every other command word is a forbidden argument.
_TAIL_WORDS = frozenset({"drive", "ls", "sheets", "metadata", "get", "append", "update"})
FORBIDDEN_ARGUMENTS = (
    frozenset(FORBIDDEN_DRIVE_WORDS)
    | frozenset(FORBIDDEN_SHEETS_WORDS)
    | GOG_TOP_LEVEL
    | {"help", "--", "-y", "-n", "-j", "-p", "-v", "-a", "-q", "-h"}
) - _TAIL_WORDS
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
    "--parent",
    "--sort",
    "--order",
    "--output",
    "--out",
    "--overwrite",
    "--format",
    "--fail-empty",
    "--copy-validation-from",
    "--fail-on-formula-error",
    "--render",
    "--dimension",
    "--include-grid-data",
    "--sheet",
    "--pretty",
    "--data-json",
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
_NAME = re.compile(
    r"--query=mimeType = 'application/vnd\.google-apps\.spreadsheet' and name contains"
    r" '((?:[^'\\]|\\['\\])+)' and trashed = false"
)
# A sheet title between single quotes, each quote inside it doubled, then both corners.
_RANGE = re.compile(r"'((?:[^']|'')+)'!([A-Z]{1,2})([1-9][0-9]{0,6}):([A-Z]{1,2})([1-9][0-9]{0,6})")
_APPEND = re.compile(r"'((?:[^']|'')+)'!A1")
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?")
# SKILL.md allows no line breaks, tabs, other control characters, or invisible or
# bidirectional characters in NAME_TEXT, TITLE or text values. These categories cover controls
# (Cc), format and bidirectional controls (Cf), line and paragraph separators (Zl, Zp), and code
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
# Quotation marks of any kind: Unicode's Quotation_Mark characters and look-alikes such as primes,
# the ditto mark and the ornamental quotes. The approval dialog shows each argument in double
# quotes, one space apart, and shows these marks without a backslash, apart from the ASCII `"`,
# so two of them with only spaces between them can look like the end of one argument and the
# start of another.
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


def _invisible(character: str) -> bool:
    code = ord(character)
    return unicodedata.category(character) in _INVISIBLE_CATEGORIES or any(
        low <= code <= high for low, high in _DEFAULT_IGNORABLE
    )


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
    # Any `gog <word>` other than `gog drive ...` or `gog sheets ...` is outside the five
    # allowed commands, including a command that a later gog version adds.
    if span.split()[:1] == ["gog"] and path and path.split(".")[0] not in _SERVICES:
        return True
    return _is_forbidden_path(path)


def forbidden_mentions(text: str) -> Counter:
    """Count backticked spans outside fenced blocks that name a forbidden command."""
    return Counter(span for span in _SPAN.findall(prose(text)) if names_forbidden_command(span))


def plain_forbidden_mentions(text: str) -> Counter:
    """Count unquoted forbidden command words outside fenced blocks and backticked spans.

    Prose uses "gog", "drive" and "sheets" as ordinary words ("gog prints", "a shared drive",
    "its sheets and their sizes"), so only a path that starts right after "gog" and its options,
    or at "drive" or "sheets", counts.
    """
    words = _SPAN.sub(" | ", prose(text)).split()
    found: Counter = Counter()
    # Where a path after "gog" starts, so that its service word is not counted a second time.
    after_gog: set[int] = set()
    for index, word in enumerate(words):
        if word in ("gog", "Gog"):
            rest = _skip_options(words[index + 1 :])
            after_gog.add(len(words) - len(rest))
            path = _path_from(rest)
        elif word in _SERVICES and index not in after_gog:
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
        readonly, tail = True, arguments[len(READ_PREFIX) :]
    elif arguments[: len(WRITE_PREFIX)] == WRITE_PREFIX:
        readonly, tail = False, arguments[len(WRITE_PREFIX) :]
    else:
        raise AssertionError(f"request does not start with a fixed prefix: {arguments!r}")
    path = _classify_tail(tail)
    if readonly != (path not in WRITE_COMMANDS):
        raise AssertionError(
            f"--readonly must be present exactly when the command does not write: {arguments!r}"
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
        case ("drive", "ls", "--all", query, maximum, fields, *page):
            _check_query(query)
            _check_max(maximum)
            _check_fields(fields)
            _check_page(page)
            return "drive.ls"
        case ("sheets", "metadata", spreadsheet):
            _check_id(spreadsheet)
            return "sheets.metadata"
        case ("sheets", "get", spreadsheet, cells):
            _check_id(spreadsheet)
            range_shape(cells, max_rows=READ_MAX_ROWS, max_cells=READ_MAX_CELLS)
            return "sheets.get"
        case (
            "sheets",
            "append",
            spreadsheet,
            start,
            values,
            "--insert=INSERT_ROWS",
            "--input=RAW",
        ):
            _check_id(spreadsheet)
            _check_append_range(start)
            check_values(values, shape=None, update=False)
            return "sheets.append"
        case ("sheets", "update", spreadsheet, cells, values, "--input=RAW"):
            _check_id(spreadsheet)
            shape = range_shape(cells, max_rows=WRITE_MAX_ROWS, max_cells=WRITE_MAX_CELLS)
            check_values(values, shape=shape, update=True)
            return "sheets.update"
    raise AssertionError(f"tail is not one of the six allowed forms: {tail!r}")


def _check_id(value: str) -> None:
    if value != "SPREADSHEET_ID" and not _ID.fullmatch(value):
        raise AssertionError(f"IDs hold only letters, digits, '-' and '_': {value!r}")


def _check_max(argument: str) -> None:
    match = re.fullmatch(r"--max=([0-9]+)", argument)
    if match is None or not 1 <= int(match.group(1)) <= 25:
        raise AssertionError(f"--max must be attached and between 1 and 25: {argument!r}")


def _check_fields(argument: str) -> None:
    if argument != LIST_FIELDS:
        raise AssertionError(f"--fields must be exactly the documented mask: {argument!r}")


def _check_page(page: list[str]) -> None:
    if len(page) > 1 or (page and not _PAGE.fullmatch(page[0])):
        raise AssertionError(f"at most one --page= with one non-empty page token: {page!r}")


def _check_query(argument: str) -> None:
    if argument == RECENT_QUERY:
        return
    match = _NAME.fullmatch(argument)
    if match is None or len(match.group(1)) > NAME_MAX_CHARACTERS:
        raise AssertionError(f"not one of the two documented queries: {argument!r}")
    hidden = [f"U+{ord(character):04X}" for character in match.group(1) if _invisible(character)]
    if hidden:
        raise AssertionError(f"control or invisible characters {hidden} in {argument!r}")


def check_title(written: str) -> str:
    """Check a sheet title as the range writes it, each single quote doubled; return the title."""
    title = written.replace("''", "'")
    if written == "TITLE":
        return title
    if not 1 <= len(title) <= TITLE_MAX_CHARACTERS:
        raise AssertionError(f"a sheet title holds 1 to 100 characters: {title!r}")
    hidden = [f"U+{ord(character):04X}" for character in title if _invisible(character)]
    if hidden:
        raise AssertionError(f"control or invisible characters {hidden} in title {title!r}")
    pair = quote_pair(title)
    if pair is not None:
        raise AssertionError(f"title {title!r} holds the quote pair {pair!r}")
    return title


def _column(letters: str) -> int:
    number = 0
    for letter in letters:
        number = number * 26 + ord(letter) - ord("A") + 1
    return number


def range_shape(argument: str, *, max_rows: int, max_cells: int) -> tuple[int, int] | None:
    """Return (rows, columns) of an explicit range, None for the placeholder, or raise."""
    if argument == "RANGE":
        return None
    match = _RANGE.fullmatch(argument)
    if match is None:
        raise AssertionError(f"a range is 'TITLE'!FIRST:LAST with both corners: {argument!r}")
    written, first_column, first_row, last_column, last_row = match.groups()
    check_title(written)
    _check_range_quotes(argument)
    rows = int(last_row) - int(first_row) + 1
    columns = _column(last_column) - _column(first_column) + 1
    if rows < 1 or columns < 1:
        raise AssertionError(f"FIRST must be the top-left and LAST the bottom-right: {argument!r}")
    if rows > max_rows or rows * columns > max_cells:
        raise AssertionError(
            f"at most {max_rows} rows and {max_cells} cells: {argument!r} has {rows}x{columns}"
        )
    return rows, columns


def _check_append_range(argument: str) -> None:
    match = _APPEND.fullmatch(argument)
    if match is None:
        raise AssertionError(f"an append range is exactly 'TITLE'!A1: {argument!r}")
    check_title(match.group(1))
    _check_range_quotes(argument)


def _check_range_quotes(argument: str) -> None:
    """Refuse a range whose own single quotes complete a quote pair with the title.

    The dialog shows the whole argument, so a title that is spaces alone, starts with spaces
    and a quotation mark, or ends with a quotation mark and spaces shows a pair such as `' '`.
    """
    pair = quote_pair(argument)
    if pair is not None:
        raise AssertionError(f"range {argument!r} holds the quote pair {pair!r}")


def _reject_constant(constant: str) -> None:
    raise AssertionError(f"VALUES holds {constant}, which is not a plain decimal number")


def check_values(
    argument: str, *, shape: tuple[int, int] | None = None, update: bool = False
) -> list[list[object]] | None:
    """Check one --values-json= argument against SKILL.md's VALUES rules; return its rows."""
    if not argument.startswith("--values-json="):
        raise AssertionError(f"values come only as --values-json=: {argument!r}")
    text = argument.removeprefix("--values-json=")
    if text == "VALUES":
        return None
    if len(text) > VALUES_MAX_CHARACTERS or len(text.encode("utf-8")) > VALUES_MAX_BYTES:
        raise AssertionError("VALUES holds at most 2,000 characters and 8,000 bytes")
    try:
        rows = json.loads(text, parse_constant=_reject_constant)
    except json.JSONDecodeError as error:
        raise AssertionError(f"VALUES is not JSON: {text!r}") from error
    if json.dumps(rows, ensure_ascii=False, separators=(",", ":")) != text:
        raise AssertionError(f"VALUES is not compact JSON with every character as itself: {text!r}")
    if not isinstance(rows, list) or not 1 <= len(rows) <= WRITE_MAX_ROWS:
        raise AssertionError(f"VALUES holds 1 to 20 rows: {text!r}")
    if any(not isinstance(row, list) or not row for row in rows):
        raise AssertionError(f"each row of VALUES is a non-empty array: {text!r}")
    width = len(rows[0])
    if any(len(row) != width for row in rows) or width * len(rows) > WRITE_MAX_CELLS:
        raise AssertionError(f"rows of equal length and at most 100 cells: {text!r}")
    for row in rows:
        for cell in row:
            _check_cell(cell, update=update)
    # Delimiters around a cell of spaces alone also show as a pair in the dialog.
    pair = quote_pair(text)
    if pair is not None:
        raise AssertionError(f"VALUES holds the quote pair {pair!r}: {text!r}")
    if shape is not None and (len(rows), width) != shape:
        raise AssertionError(f"VALUES is {len(rows)}x{width}, the range is {shape[0]}x{shape[1]}")
    return rows


def _check_cell(cell: object, *, update: bool) -> None:
    if isinstance(cell, bool) or not isinstance(cell, (str, int, float)):
        raise AssertionError(f"a cell is text or a plain decimal number: {cell!r}")
    if not isinstance(cell, str):
        token = json.dumps(cell)
        if not _NUMBER.fullmatch(token) or sum(map(str.isdigit, token)) > NUMBER_MAX_DIGITS:
            raise AssertionError(f"numbers are plain decimals with at most 15 digits: {token}")
        return
    if update and cell == "":
        raise AssertionError("an update never writes empty text, which would clear a cell")
    if cell.startswith(FORMULA_STARTS):
        raise AssertionError(f"text never starts with =, +, - or @: {cell!r}")
    hidden = [f"U+{ord(character):04X}" for character in cell if _invisible(character)]
    if hidden:
        raise AssertionError(f"control or invisible characters {hidden} in {cell!r}")
    if "   " in cell:
        raise AssertionError(f"no three spaces in a row: {cell!r}")
    pair = quote_pair(cell)
    if pair is not None:
        raise AssertionError(f"cell {cell!r} holds the quote pair {pair!r}")
