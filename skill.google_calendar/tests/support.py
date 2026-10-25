"""Shared facts and parsers for the Google Calendar skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed commands
has to change this file, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "google-calendar"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.google_calendar"
SKILL_NAME = "google-calendar"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

ALLOWED_COMMANDS = (
    "calendar.calendars",
    "calendar.events",
    "calendar.event",
    "calendar.freebusy",
)
ALLOWLIST_ARGUMENT = "--enable-commands-exact=" + ",".join(ALLOWED_COMMANDS)
PREFIX = (
    "GOG",
    "--account=ACCOUNT",
    "--json",
    "--no-input",
    "--readonly",
    "--wrap-untrusted",
    ALLOWLIST_ARGUMENT,
)
VERSION_ARGUMENTS = ("GOG", "--version")

TAILS = {
    "list calendars": ("calendar", "calendars", "--max=50"),
    "list events": ("calendar", "events", "CALENDAR_ID", "--from=FROM", "--to=TO", "--max=25"),
    "read event": ("calendar", "event", "CALENDAR_ID", "EVENT_ID"),
    "check availability": ("calendar", "freebusy", "CALENDAR_IDS", "--from=FROM", "--to=TO"),
}
EVENTS_MAX_DAYS = 31
FREEBUSY_MAX_DAYS = 7
FREEBUSY_MAX_CALENDARS = 5

_SCOPE = "https://www.googleapis.com/auth/"
SIGN_IN = "gog auth add you@gmail.com --services calendar --readonly"
ALL_SKILLS = (
    "gog auth add you@gmail.com --services gmail,people,calendar,drive --readonly "
    f"--gmail-scope readonly --extra-scopes {_SCOPE}gmail.compose,{_SCOPE}contacts.readonly"
)
SIGN_IN_LINES = (SIGN_IN, ALL_SKILLS)
# The sign-in rule block shared byte for byte by every gog skill, without its fenced ALL_SKILLS
# line, which follows "For all four skills the line is:" in an `sh` block.
SIGN_IN_RULE = """\
gog keeps one sign-in per account and OAuth client, so a later sign-in for
the same address replaces this one, and this one replaces an earlier one. To
use several gog skills with one account, sign in once with a line built by
this rule instead of each skill's own line:

1. After `--services`, list the service of each gog skill in use, in this
   order and separated by commas: `gmail` for Gmail, `people` for Google
   Contacts, `calendar` for Google Calendar and `drive` for Google Drive.
2. Always add `--readonly`.
3. With `gmail`, add `--gmail-scope readonly`.
4. Add `--extra-scopes` followed by, in this order and separated by commas,
   `https://www.googleapis.com/auth/gmail.compose` with `gmail` and
   `https://www.googleapis.com/auth/contacts.readonly` with `people`. Leave
   `--extra-scopes` out when neither applies.
5. Before signing in, check the line with `--json --dry-run` right after
   `gog`, as shown below.

For all four skills the line is:

Every skill's own line follows the same rule. `gmail.compose`, which the Gmail
skill needs for drafts, also permits sending, so leave `gmail` out unless the
Gmail skill is in use. The Gmail skill's no-send guards are gog
configuration, not part of the sign-in, so they stay in place.
"""
DRY_RUN = "gog --json --dry-run auth add you@gmail.com --services calendar --readonly"
USER_TERMINAL_COMMANDS = (
    re.compile(r"gog --version"),
    re.compile(r"gog auth credentials \S+"),
    *(re.compile(re.escape(line)) for line in (*SIGN_IN_LINES, DRY_RUN)),
    re.compile(r"gog auth doctor --check"),
    re.compile(r"gog auth list"),
    re.compile(r"gog --account you@gmail\.com --readonly calendar calendars --max=1"),
)
ENV_CHECK = "env | grep -oE '^(GOG_[A-Z_]*|XDG_(CONFIG|DATA)_HOME)='"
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
FORBIDDEN_PATHS = frozenset(
    {
        "*",
        "all",
        "calendar",
        "calendar.create",
        "calendar.update",
        "calendar.delete",
        "calendar.move",
        "calendar.respond",
        "calendar.propose-time",
        "calendar.focus-time",
        "calendar.out-of-office",
        "calendar.working-location",
        "calendar.subscribe",
        "calendar.unsubscribe",
        "calendar.create-calendar",
        "calendar.delete-calendar",
        "calendar.alias",
        "calendar.search",
        "calendar.raw",
        "calendar.acl",
        "calendar.users",
        "calendar.team",
        "calendar.changed",
        "calendar.conflicts",
        "calendar.colors",
        "calendar.time",
        "gmail",
        "contacts",
        "people",
        "auth",
        "config",
        "api",
        "mcp",
    }
)
FORBIDDEN_ARGUMENTS = frozenset(
    {
        "cal",
        "create",
        "add",
        "new",
        "update",
        "edit",
        "set",
        "delete",
        "rm",
        "del",
        "remove",
        "move",
        "transfer",
        "respond",
        "rsvp",
        "reply",
        "propose-time",
        "focus-time",
        "focus",
        "out-of-office",
        "ooo",
        "working-location",
        "wl",
        "subscribe",
        "sub",
        "unsubscribe",
        "unsub",
        "create-calendar",
        "new-calendar",
        "delete-calendar",
        "alias",
        "search",
        "find",
        "query",
        "raw",
        "acl",
        "permissions",
        "perms",
        "users",
        "team",
        "changed",
        "conflicts",
        "colors",
        "time",
        "list",
        "ls",
        "get",
        "info",
        "show",
        "gmail",
        "contacts",
        "people",
        "auth",
        "config",
        "api",
        "mcp",
        "-y",
    }
)
FORBIDDEN_FLAG_PREFIXES = (
    "--all",
    "--cal",
    "--cursor",
    "--limit",
    "--select",
    "--pick",
    "--project",
    "--fields",
    "--results-only",
    "--today",
    "--tomorrow",
    "--week",
    "--days",
    "--timezone",
    "--tz",
    "--event-types",
    "--fail-empty",
    "--sort",
    "--order",
    "--private-prop-filter",
    "--shared-prop-filter",
    "--force",
    "--yes",
    "--dry-run",
    "--access-token",
    "--client",
    "--home",
    "--plain",
    "--verbose",
    "--enable-commands=",
    "--disable-commands",
)
# Every gog root command name and alias in gog v0.42.0 (internal/cmd/root.go:66-114): 48
# commands and 34 aliases, the canonical name first, including the hidden __complete helper.
# The action-first shortcuts are also ordinary words and field names, such as an event's
# `status`, so a mention counts them only after `gog`.
_SHORTCUT_NAMES = (
    ("send",),
    ("ls", "list"),
    ("search", "find"),
    ("open", "browse"),
    ("download", "dl"),
    ("upload", "up", "put"),
    ("login",),
    ("logout",),
    ("status", "st"),
    ("me",),
    ("whoami", "who-am-i"),
)
_COMMAND_NAMES = (
    ("auth",),
    ("backup",),
    ("batch",),
    ("groups", "group"),
    ("admin",),
    ("drive", "drv"),
    ("docs", "doc"),
    ("slides", "slide"),
    ("calendar", "cal"),
    ("maps", "map"),
    ("classroom", "class"),
    ("time",),
    ("update",),
    ("gmail", "mail", "email"),
    ("chat",),
    ("contacts", "contact"),
    ("tasks", "task"),
    ("people", "person"),
    ("keep",),
    ("sheets", "sheet"),
    ("forms", "form"),
    ("sites", "site"),
    ("meet", "meeting"),
    ("zoom",),
    ("appscript", "script", "apps-script"),
    ("analytics", "ga"),
    ("searchconsole", "gsc", "search-console", "webmasters"),
    ("adsense",),
    ("youtube", "yt"),
    ("photos", "photo"),
    ("api",),
    ("config",),
    ("schema", "help-json", "helpjson"),
    ("mcp",),
    ("version",),
    ("completion",),
    ("__complete",),
)
_TOP_LEVEL = {name: names[0] for names in (*_SHORTCUT_NAMES, *_COMMAND_NAMES) for name in names}
GOG_ROOT_WORDS = frozenset(_TOP_LEVEL)
_SHORTCUTS = frozenset(name for names in _SHORTCUT_NAMES for name in names)
# Lone words that name a gog service, not a command: this skill's own group and the services
# of the shared sign-in rule. A root alias written alone counts as the service it names.
_GROUP_PATHS = frozenset({"calendar", "gmail", "people", "drive"})
# Root options that take a separate value: --account (also --acct and -a) and a short cluster
# ending in a, such as -ja. Another option's separate value is skipped only when it looks like
# one: it does not start with "-" and contains @, = or /.
_ACCOUNT_OPTION = re.compile(r"--account|--acct|-[a-z]*a")
_VALUE_MARK = re.compile(r"[@=/]")
_PUNCTUATION = ".,;:!?)"

_FENCE = re.compile(r"^```([a-z]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
_SPAN = re.compile(r"`([^`]+)`")
_COMMAND_WORD = re.compile(r"_*[a-z][a-z-]*")
# Every "gog" that stands as a word, examined on its own: the lookahead consumes nothing after it.
_PROSE_GOG = re.compile(r"(?<![\w./-])[Gg]og(?=\s)")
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
_CALENDAR_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._%+#-]*@[A-Za-z0-9.-]+\.[A-Za-z]+")
_EVENT_ID = re.compile(r"[A-Za-z0-9_]+")
_PAGE = re.compile(r"--page=(PAGE_TOKEN|[0-9A-Za-z_.~+/=][0-9A-Za-z_.~+/=-]*)")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_INSTANT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(Z|[+-][0-9]{2}:[0-9]{2})")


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


def sh_lines(path: Path) -> list[str]:
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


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
    """Join the leading command words; a word that ends in punctuation, such as ':', ends it."""
    path = []
    for word in words:
        bare = word.rstrip(_PUNCTUATION)
        if not _COMMAND_WORD.fullmatch(bare):
            break
        path.append(bare)
        if bare != word:
            break
    return ".".join(path)


def command_path(mention: str) -> str:
    """Return the dotted gog command path that a mention names, or ''.

    After `gog`, options and their separate values are skipped and the next word starts the
    path. Otherwise the mention must start with a gog root word other than an action-first
    shortcut. The path is the run of lower-case words, spelled as written.
    """
    words = mention.split()
    if words[:1] == ["gog"]:
        return _path_from(_skip_options(words[1:]))
    if not words or words[0] in _SHORTCUTS or words[0] not in _TOP_LEVEL:
        return ""
    return _path_from(words)


def names_forbidden_command(mention: str) -> bool:
    """Allowlist check: only an allowed command or a lone service word passes.

    After `gog`, the lone word must name this skill's own service, so `gog gmail`, and a word
    that a later gog version may add, count as mentions.
    """
    path = command_path(mention)
    if not path or path in ALLOWED_COMMANDS:
        return False
    service = _TOP_LEVEL.get(path)
    if mention.split()[0] == "gog":
        return service != "calendar"
    return service not in _GROUP_PATHS


def _prose_mentions(plain: str) -> list[str]:
    """Return "gog" and the root-word path that follows each "gog" in plain text.

    Prose also uses gog as a name ("gog prints", "gog run by Branespace"), so only a path that
    starts with a gog root word counts. Each "gog" is examined on its own, so the second one
    in "ask gog to gog gmail send" is seen.
    """
    mentions = []
    for match in _PROSE_GOG.finditer(plain):
        path = _path_from(_skip_options(plain[match.end() :].split()))
        if path.split(".")[0] in _TOP_LEVEL:
            mentions.append("gog " + path.replace(".", " "))
    return mentions


def forbidden_mentions(text: str) -> Counter:
    """Count the mentions outside fenced blocks that name a forbidden gog command.

    A mention is a backticked span, or plain text where "gog" is followed by a root word.
    """
    prose = _FENCE.sub("", text)
    mentions = [normalized(span) for span in _SPAN.findall(prose)]
    mentions += _prose_mentions(_SPAN.sub(" ~ ", prose))
    return Counter(mention for mention in mentions if names_forbidden_command(mention))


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
        if _ENV_ASSIGNMENT.match(argument):
            raise AssertionError(f"environment assignment {argument!r} in {arguments!r}")
    if arguments[: len(PREFIX)] != PREFIX:
        raise AssertionError(f"request does not start with the fixed prefix: {arguments!r}")
    return _classify_tail(arguments[len(PREFIX) :])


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
        case ("calendar", "calendars", maximum, *rest) if len(rest) <= 1:
            _check_max(maximum, 100)
            for page in rest:
                _check_page(page)
            return "calendar.calendars"
        case ("calendar", "events", calendar, start, end, maximum, *rest):
            _check_calendar(calendar)
            _check_window(start, end, EVENTS_MAX_DAYS)
            _check_max(maximum, 50)
            _check_events_options(rest)
            return "calendar.events"
        case ("calendar", "event", calendar, event):
            _check_calendar(calendar)
            if event != "EVENT_ID" and not _EVENT_ID.fullmatch(event):
                raise AssertionError(f"unexpected event ID {event!r}")
            return "calendar.event"
        case ("calendar", "freebusy", calendars, start, end):
            if calendars != "CALENDAR_IDS":
                parts = calendars.split(",")
                if not 1 <= len(parts) <= FREEBUSY_MAX_CALENDARS or len(set(parts)) != len(parts):
                    raise AssertionError(f"availability takes one to five calendars: {calendars!r}")
                for part in parts:
                    _check_calendar(part)
            _check_window(start, end, FREEBUSY_MAX_DAYS)
            return "calendar.freebusy"
    raise AssertionError(f"tail is not one of the four allowed commands: {tail!r}")


def _check_max(argument: str, limit: int) -> None:
    match = re.fullmatch(r"--max=([0-9]+)", argument)
    if match is None or not 1 <= int(match.group(1)) <= limit:
        raise AssertionError(f"--max must be attached and between 1 and {limit}: {argument!r}")


def _check_page(argument: str) -> None:
    if not _PAGE.fullmatch(argument):
        raise AssertionError(f"--page must carry one attached page token: {argument!r}")


def _check_calendar(calendar: str) -> None:
    if calendar not in {"CALENDAR_ID", "primary"} and not _CALENDAR_ID.fullmatch(calendar):
        raise AssertionError(f"calendar must be primary or a calendar ID: {calendar!r}")


def _check_events_options(options: list[str]) -> None:
    if len(options) > 2:
        raise AssertionError(f"too many event list options: {options!r}")
    if options and options[0].startswith("--query="):
        words = options.pop(0).partition("=")[2]
        if not words or words.startswith("-"):
            raise AssertionError(f"--query needs words not starting with '-': {words!r}")
    if len(options) > 1:
        raise AssertionError(f"unexpected event list options: {options!r}")
    for page in options:
        _check_page(page)


def _bound(argument: str, name: str) -> date | datetime | None:
    prefix = f"--{name}="
    if not argument.startswith(prefix):
        raise AssertionError(f"expected {prefix}: {argument!r}")
    value = argument[len(prefix) :]
    if value == name.upper():
        return None
    if _DATE.fullmatch(value):
        return date.fromisoformat(value)
    if _INSTANT.fullmatch(value):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    raise AssertionError(f"{prefix} takes a date or a time with an offset: {argument!r}")


def _check_window(start: str, end: str, limit_days: int) -> None:
    """Windows count the user's calendar days, so a week across a clock change is 7 days."""
    begin, finish = _bound(start, "from"), _bound(end, "to")
    if begin is None or finish is None:
        if (begin is None) != (finish is None):
            raise AssertionError(f"mix of placeholder and value: {start!r} {end!r}")
        return
    if type(begin) is not type(finish):
        raise AssertionError(f"use two dates or two offset times: {start!r} {end!r}")
    if isinstance(begin, datetime):
        if finish <= begin or finish - begin > timedelta(days=limit_days, hours=2):
            raise AssertionError(f"window must be 1 to {limit_days} days: {start!r} {end!r}")
        at_midnight = finish.timetz().replace(tzinfo=None) == datetime.min.time()
        days = (finish.date() - begin.date()).days + (0 if at_midnight else 1)
    else:
        days = (finish - begin).days + 1
    if not 1 <= days <= limit_days:
        raise AssertionError(f"window must be 1 to {limit_days} days: {start!r} {end!r}")
