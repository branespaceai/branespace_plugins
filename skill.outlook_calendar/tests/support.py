"""Shared facts and parsers for the Outlook calendar skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed forms has
to change this file, tests/policy.py, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "outlook-calendar"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"
DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)

PLUGIN_ID = "ai.branespace.skill.outlook_calendar"
SKILL_NAME = "outlook-calendar"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

GRAPH = "https://graph.microsoft.com/v1.0/"
ZONE_HEADER = 'Prefer: outlook.timezone="ZONE"'
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "90", "--max-filesize", "700000", "-K", "CONFIG", "-H",
    ZONE_HEADER,
)
CONFIG_INDEX = PREFIX.index("CONFIG")
HEADER_INDEX = PREFIX.index(ZONE_HEADER)

CALENDARS_SELECT = "$select=id,name,isDefaultCalendar,canEdit,isSharedWithMe,owner"
EVENTS_SELECT = (
    "$select=subject,start,end,isAllDay,showAs,isCancelled,type,location,organizer,"
    "responseStatus,sensitivity,transactionId"
)
BUSY_SELECT = "$select=start,end,showAs,isAllDay,isCancelled"
SELECTS = (CALENDARS_SELECT, EVENTS_SELECT, BUSY_SELECT)
ORDER = "$orderby=start/dateTime"
DEFAULT_VIEW = GRAPH + "me/calendar/calendarView"
EVENTS_URL = GRAPH + "me/calendar/events"
CALENDARS_URL = GRAPH + "me/calendars"


def _view(select: str, top: str) -> tuple[str, ...]:
    return (
        "--url-query", "startDateTime=FROM", "--url-query", "endDateTime=TO", "--url-query",
        select, "--url-query", ORDER, "--url-query", top, DEFAULT_VIEW,
    )


TAILS = {
    "list calendars": ("--url-query", CALENDARS_SELECT, "--url-query", "$top=100", CALENDARS_URL),
    "list events": _view(EVENTS_SELECT, "$top=25"),
    "busy times": _view(BUSY_SELECT, "$top=100"),
    "add event": ("--json", "EVENT", EVENTS_URL),
}
ALLOWED_FORMS = tuple(TAILS)
# The read file serves every form but "add event", which alone uses the write file.
CONFIG_PLACEHOLDERS = {label: "READ_CONFIG" for label in TAILS} | {"add event": "WRITE_CONFIG"}

EVENTS_MAX_DAYS = 31
BUSY_MAX_DAYS = 7
EVENTS_MAX_TOP = 25
BUSY_MAX_TOP = 100
MAX_SUBJECT = 200
MAX_PLACE = 200
MAX_NOTE = 1000
# A body holds at most 4,000 bytes, so that the approval's one argument stays short enough to
# compare with the review (the templates' 2026-10-16 hardening; see AGENTS.md for its history).
MAX_BODY_BYTES = 4000
MAX_EVENT_HOURS = 24
MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192

EVENT_TEMPLATE = (
    '{"subject":"SUBJECT","start":{"dateTime":"START","timeZone":"ZONE"},'
    '"end":{"dateTime":"END","timeZone":"ZONE"},"location":{"displayName":"PLACE"},'
    '"body":{"contentType":"text","content":"NOTE"},"transactionId":"TRANSACTION_ID"}'
)

# The user's terminal lines, in this order, in README.md and setup.md alike.
_DIR = "~/.config/brane-outlook-calendar"
ORTIE = f"ortie -c {_DIR}/ortie.toml"
READ_ACCOUNT = "outlook-calendar-read"
WRITE_ACCOUNT = "outlook-calendar-write"
ACCOUNT_NAMES = (READ_ACCOUNT, WRITE_ACCOUNT)
ENV_CHECK = (
    "env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir"
    "|curl_ca_bundle)='"
)
# Both checks read the default calendar's id, name and owner, so the user can compare the two
# sign-ins' accounts.
USER_CHECK_URL = GRAPH + "me/calendar"
_USER_CURL = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    "--max-time 90 --max-filesize 700000 -K {dir}/{name}.curl --url-query '$select=name,owner' "
    + USER_CHECK_URL
)


def token_file_lines(account: str, name: str) -> tuple[str, ...]:
    """The hand-off: Ortie refreshes and prints the token, the shell's printf writes the file."""
    return (
        "umask 077",
        f"{ORTIE} -a {account} token refresh",
        f'OC_TOKEN="$({ORTIE} -a {account} token show)"',
        "printf 'header = \"Authorization: Bearer %s\"\\n' \"$OC_TOKEN\" > "
        f"{_DIR}/{name}.curl",
        "unset OC_TOKEN",
        f"chmod 600 {_DIR}/{name}.curl",
    )


USER_TERMINAL_LINES = (
    "curl --version",
    "command -v curl",
    "ortie --version",
    ENV_CHECK,
    f"mkdir -p -m 700 {_DIR}",
    f"chmod 700 {_DIR}",
    f"{ORTIE} -a {READ_ACCOUNT} auth get",
    f"{ORTIE} -a {READ_ACCOUNT} token inspect",
    f"{ORTIE} -a {WRITE_ACCOUNT} auth get",
    f"{ORTIE} -a {WRITE_ACCOUNT} token inspect",
    *token_file_lines(READ_ACCOUNT, "read"),
    f"ls -ld {_DIR} {_DIR}/read.curl",
    _USER_CURL.format(dir=_DIR, name="read"),
    *token_file_lines(WRITE_ACCOUNT, "write"),
    _USER_CURL.format(dir=_DIR, name="write"),
    f"rm {_DIR}/write.curl",
    f"rm -f {_DIR}/read.curl {_DIR}/write.curl",
    f"security delete-generic-password -s ortie -a {READ_ACCOUNT}",
    f"security delete-generic-password -s ortie -a {WRITE_ACCOUNT}",
    f"secret-tool clear service ortie account {READ_ACCOUNT}",
    f"secret-tool clear service ortie account {WRITE_ACCOUNT}",
)
CORE_LIFECYCLE_LINES = (
    re.compile(r"export BRANESPACE_(CORE|PLUGINS|HOME)=/absolute/path/to/[a-z_-]+"),
    re.compile(
        r'"\$BRANESPACE_CORE/\.venv/bin/branespace" plugins (install|enable|activate) '
        + re.escape(PLUGIN_ID)
        + r' --home "\$BRANESPACE_HOME"( --plugin-source-root "\$BRANESPACE_PLUGINS")?'
    ),
)
_SCOPE = "https://graph.microsoft.com/"
SCOPES = {
    READ_ACCOUNT: [_SCOPE + "User.Read", _SCOPE + "Calendars.ReadBasic", "offline_access"],
    WRITE_ACCOUNT: [_SCOPE + "User.Read", _SCOPE + "Calendars.ReadWrite", "offline_access"],
}
CLIENT_IDS = {READ_ACCOUNT: "READ-APP-CLIENT-ID", WRITE_ACCOUNT: "WRITE-APP-CLIENT-ID"}
SETUP_MESSAGE = """\
Outlook calendar setup
curl: /usr/bin/curl
read: /Users/alice/.config/brane-outlook-calendar/read.curl
zone: Europe/Prague
"""

# The tool-path rule's folders, worded as in every sibling skill.
FOLDERS = (
    "`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`,"
    " `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a"
    " top-level folder whose name starts with a dot"
)
REASON = (
    ", such as `/.vol`, which other accounts or removable disks can fill or which lead into such"
    " folders"
)

_FENCE = re.compile(r"^```([a-z]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
_SPAN = re.compile(r"`([^`]+)`")

# Quotation marks of any kind: Unicode's Quotation_Mark characters and look-alikes such as primes,
# the ditto mark and the ornamental quotes (the mail template's list). The approval dialog shows
# each argument in double quotes, one space apart, and shows these marks without a backslash,
# apart from the ASCII `"`, so two of them with only spaces between them can look like the end
# of one argument and the start of another.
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


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_languages(text: str) -> list[str]:
    return [lang for lang, _ in _FENCE.findall(text)]


def without_fences(text: str) -> str:
    return _FENCE.sub("", text)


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


def prose_spans(text: str) -> list[str]:
    """Return the backticked spans outside fenced blocks, normalized."""
    return [normalized(span) for span in _SPAN.findall(without_fences(text))]


def sh_lines(path: Path) -> list[str]:
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def hidden_characters(text: str, allowed: str = " ") -> list[str]:
    """Control, format, private-use, unassigned and separator characters, apart from `allowed`.

    The files are ASCII, but a JSON escape such as \\u2028 still decodes to one of these.
    """
    return [char for char in text if unicodedata.category(char)[0] in "CZ" and char not in allowed]


def quote_pair(text: str) -> str | None:
    """Return the first two quotation marks with only spaces between them, or None.

    `' '` or a typographic pair such as U+201D, a space and U+201C all count; quotes around
    words, an empty `''` and quotes on either side of a line break do not.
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
