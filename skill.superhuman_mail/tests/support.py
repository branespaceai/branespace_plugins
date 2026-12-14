"""Shared facts and parsers for the Superhuman Mail skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed commands,
tools, argument keys or limits has to change this file, policy.py, the
documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "superhuman-mail"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

# Every document the tests read for command forms, fences and terminal lines.
DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)

PLUGIN_ID = "ai.branespace.skill.superhuman_mail"
SKILL_NAME = "superhuman-mail"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The server's name in the user's config file. mcporter keeps one stored sign-in per server name
# and address, so the name must be one no general mcporter setup uses (never "superhuman-mail").
SERVER = "brane-superhuman-mail"
BASE_URL = "https://mcp.mail.superhuman.com/mcp"
# The Superhuman tools the skill may call, in the order every document lists them.
READ_TOOLS = (
    "list_threads",
    "get_thread",
    "get_message",
    "list_drafts",
    "get_draft",
    "list_labels",
    "list_accounts",
    "get_availability",
    "query_email_and_calendar",
)
WRITE_TOOL = "create_or_update_draft"
TOOL_NAMES = (*READ_TOOLS, WRITE_TOOL)

# The argument object SKILL.md's map shows for each tool; the write takes one of the two draft
# forms, named DRAFT_ARGS in the map.
DRAFT_ARGS = "DRAFT_ARGS"
SHOWN_ARGS = {
    "list_threads": {"labels": ["INBOX"], "limit": 20},
    "get_thread": {"thread_id": "THREAD_ID"},
    "get_message": {"message_id": "MESSAGE_ID"},
    "list_drafts": {},
    "get_draft": {"draft_id": "DRAFT_ID"},
    "list_labels": {},
    "list_accounts": {},
    "get_availability": {
        "participants": ["ADDRESS"],
        "start_date": "START",
        "end_date": "END",
        "duration_minutes": 30,
    },
    "query_email_and_calendar": {"query": "QUESTION"},
    WRITE_TOOL: DRAFT_ARGS,
}
REQUIRED_KEYS = {
    "list_threads": frozenset({"limit"}),
    "get_thread": frozenset({"thread_id"}),
    "get_message": frozenset({"message_id"}),
    "list_drafts": frozenset(),
    "get_draft": frozenset({"draft_id"}),
    "list_labels": frozenset(),
    "list_accounts": frozenset(),
    "get_availability": frozenset({"participants", "start_date", "end_date", "duration_minutes"}),
    "query_email_and_calendar": frozenset({"query"}),
}
OPTIONAL_KEYS = {
    "list_threads": frozenset({"labels", "from", "to", "is_unread", "is_starred", "cursor"}),
    "get_thread": frozenset(),
    "get_message": frozenset(),
    "list_drafts": frozenset(),
    "get_draft": frozenset(),
    "list_labels": frozenset(),
    "list_accounts": frozenset(),
    "get_availability": frozenset({"working_hours_only"}),
    "query_email_and_calendar": frozenset(),
}
# The two draft forms, with exactly these keys in this order.
DRAFT_FORMS = {
    "new": {"type": "new", "to": ["ADDRESS"], "subject": "SUBJECT", "body": "BODY"},
    "reply": {"type": "reply", "thread_id": "THREAD_ID", "body": "BODY"},
}
DRAFT_KEYS = {name: tuple(form) for name, form in DRAFT_FORMS.items()}

CHECK_TAIL = ("list", SERVER, "--json", "--no-oauth")
CALL_TAIL = ("call", f"{SERVER}.TOOL", "--args", "ARGS", "--output", "json", "--no-oauth")
TAILS = {"check": CHECK_TAIL, "call": CALL_TAIL}
CHECK_LABEL = "check"
CALL_LABEL = "call"
BASE = ("MCPORTER", "--config", "CONFIG")
SUFFIX = ("--output", "json", "--no-oauth")

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_LIMIT = 20
MAX_ID = 1024
MAX_CURSOR = 4096
MAX_ADDRESS = 254
MAX_RECIPIENTS = 10
MAX_PARTICIPANTS = 10
MAX_WINDOW_DAYS = 14
MIN_DURATION = 15
MAX_DURATION = 240
MAX_QUESTION = 500
MAX_SUBJECT = 200
# A review shows the whole body, so it stays within the about 6,000 characters of one reply
# that SKILL.md allows (Before the first command, item 5). The owner raised it from 3,000 on
# 2026-12-05, once compaction had replaced Core's old window of earlier turns.
MAX_BODY = 5000

# The config file the user writes, stated identically in README.md and setup.md.
REQUESTED_SCOPE = "openid email profile offline_access"
# The scopes Superhuman's sign-in server advertised on 2026-10-08: identity only.
ADVERTISED_SCOPES = frozenset({"openid", "email", "profile", "offline_access"})
REDIRECT_PORT = 41734
REDIRECT_URL = f"http://127.0.0.1:{REDIRECT_PORT}/callback"
FALLBACK_REDIRECT_URL = "http://localhost/callback"
CONFIG_FILE = {
    "mcpServers": {
        SERVER: {
            "baseUrl": BASE_URL,
            "auth": "oauth",
            "oauthRequestedScope": REQUESTED_SCOPE,
            "oauthRedirectUrl": REDIRECT_URL,
            "allowedTools": list(TOOL_NAMES),
        }
    },
    "imports": [],
}

# The concrete paths the documents show; any other config path is not this skill's config.
EXAMPLE_MCPORTER = "/Users/you/.local/bin/mcporter"
EXAMPLE_CONFIG = "/Users/you/.config/brane-superhuman/mcporter.json"
# The only mcporter lines the user runs, in README.md and setup.md.
USER_CONFIG = "~/.config/brane-superhuman/mcporter.json"
USER_TERMINAL_COMMANDS = frozenset(
    {
        "mcporter --version",
        f"mcporter --config {USER_CONFIG} auth {SERVER} --no-browser",
        f"mcporter --config {USER_CONFIG} list {SERVER}",
        f"mcporter --config {USER_CONFIG} auth {SERVER} --reset --no-browser",
        f"mcporter --config {USER_CONFIG} vault clear {SERVER}",
    }
)
ENV_CHECK = "env | grep -oE '^(MCPORTER_[A-Z_]*|XDG_DATA_HOME)='"
# mcporter keeps one stored sign-in per server name and address; stated in safety.md, setup.md and
# README.md.
SHARED_SIGN_IN = (
    "mcporter keeps one stored sign-in per server name and address, not per config file, and "
    "reuses it whatever scopes it holds."
)
# mcporter's standalone build reads .env and bunfig.toml from its folder, so the user's mcporter
# lines run from the config folder, which holds only mcporter.json.
CONFIG_HOME = "~/.config/brane-superhuman"
# mcporter's own folder: its vault file keeps the mode of an existing file, so setup step 4 makes
# the folder private before the sign-in writes the token.
VAULT_HOME = "~/.mcporter"
CONFIG_DIR_CD = f"cd {CONFIG_HOME}"
# The other lines the user runs in README.md and setup.md: install checks and the config folder.
OTHER_TERMINAL_LINES = frozenset(
    {
        ENV_CHECK,
        CONFIG_DIR_CD,
        "command -v mcporter",
        "shasum -a 256 mcporter_0.14.2_darwin_arm64.tar.gz",
        "grep darwin_arm64 checksums.txt",
        "tar -xzf mcporter_0.14.2_darwin_arm64.tar.gz",
        f"mkdir -p -m 700 {CONFIG_HOME} {VAULT_HOME}",
        f"chmod 700 {CONFIG_HOME} {VAULT_HOME}",
        f"chmod 600 {USER_CONFIG}",
        f"ls -A {CONFIG_HOME}",
        f"ls -ld {CONFIG_HOME} {USER_CONFIG} {VAULT_HOME}",
        f"rm {USER_CONFIG}",
    }
)
# Core's plugin lifecycle, shown in README.md only.
CORE_LIFECYCLE_LINES = frozenset(
    {
        "export BRANESPACE_CORE=/absolute/path/to/branespace",
        "export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins",
        "export BRANESPACE_HOME=/absolute/path/to/existing-home",
        *(
            f'"$BRANESPACE_CORE/.venv/bin/branespace" plugins {verb} {PLUGIN_ID} '
            f'--home "$BRANESPACE_HOME"{roots}'
            for verb, roots in (
                ("install", ' --plugin-source-root "$BRANESPACE_PLUGINS"'),
                ("enable", ""),
                ("activate", ' --plugin-source-root "$BRANESPACE_PLUGINS"'),
            )
        ),
    }
)
# AGENTS.md's verification commands, its only fenced lines.
VERIFICATION_LINES = (
    'PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover'
    " -s tests -t .",
    '"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .',
)

# Superhuman tools outside the skill: the ones that send, change or delete, the reads it leaves
# out, and older or reported names.
SUPERHUMAN_WRITE_TOOLS = (
    "send_draft",
    "undo_send",
    "discard_draft",
    "update_thread",
    "trash_thread",
    "mark_spam",
    "unsubscribe",
    "create_or_update_event",
    "create_or_update_reminder",
    "discard_reminder",
    "update_personalization",
    "add_account",
    "remove_account",
    "set_default_account",
)
SUPERHUMAN_OTHER_TOOLS = (
    "get_draft_send_status",
    "get_attachment",
    "get_read_status_feed",
    "get_read_statuses",
    "list_splits",
    "list_reminders",
)
SUPERHUMAN_STALE_TOOLS = (
    "send_email",
    "list_email",
    "get_email_thread",
    "update_email",
    "get_availability_calendar",
    "update_preferences_email_and_calendar",
    "get_labels",
    "move_to_folder",
    "delete_draft",
)
EXCLUDED_TOOLS = SUPERHUMAN_WRITE_TOOLS + SUPERHUMAN_OTHER_TOOLS + SUPERHUMAN_STALE_TOOLS
# Draft keys the skill never sends, counted where a document names them as code.
FORBIDDEN_DRAFT_KEYS = frozenset({"instructions", "cc", "bcc", "reply_all", "smart_send"})

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
# Letters that Unicode classes as Lo but that show nothing: the Hangul fillers.
_INVISIBLE_LETTERS = frozenset({"\u115f", "\u1160", "\u3164", "\uffa0"})
# Marks that show nothing (the combining grapheme joiner, the Khmer inherent vowels, the
# Mongolian free variation selectors, the variation selectors VS1 to VS256 and the Khitan small
# script filler U+16FE4), and two symbols of category So that show nothing: the blank Braille
# pattern and the musical null notehead U+1D159. The list is best-effort: the Agent's rule to
# point out every character that is not plain ASCII stays the backstop.
_INVISIBLE_MARKS = frozenset(
    {
        "\u034f", "\u17b4", "\u17b5", "\u2800", "\U00016fe4", "\U0001d159",
        *map(chr, range(0x180B, 0x1810)),
        *map(chr, range(0xFE00, 0xFE10)),
        *map(chr, range(0xE0100, 0xE01F0)),
    }
)
# VS16 asks for the emoji form of the character before it, so it shows only right after an
# emoji or symbol that has one, as in U+2764 U+FE0F. Anywhere else it shows nothing; after a
# symbol of another category, such as U+2194 (Sm), it is refused too, which is the safe side.
_EMOJI_SELECTOR = "\ufe0f"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_languages(text: str) -> list[str]:
    """The language of every fenced block the fence parser recognises, "" when untagged."""
    return [lang for lang, _ in _FENCE.findall(text)]


def fence_markers(text: str) -> int:
    """Every line that opens or closes a fence, whether or not the parser recognises it."""
    return len(re.findall(r"^ *```", text, re.MULTILINE))


def without_fences(text: str) -> str:
    return _FENCE.sub("", text)


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def sh_lines(path: Path) -> list[str]:
    """Every non-empty line of the sh blocks, without the indentation of a list item."""
    return [
        line.strip()
        for block in fenced_blocks(read_text(path), "sh")
        for line in block.splitlines()
        if line.strip()
    ]


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def bullets(text: str) -> list[str]:
    """The top-level bullets of a list, each joined into one normalized line."""
    items: list[str] = []
    for line in text.splitlines():
        if line.startswith("- "):
            items.append(line[2:])
        elif line.startswith("  ") and items:
            items[-1] += " " + line.strip()
    return [normalized(item) for item in items]


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def _hidden(character: str) -> bool:
    return (
        (character != " " and unicodedata.category(character)[0] in {"C", "Z"})
        or character in _INVISIBLE_LETTERS
        or character in _INVISIBLE_MARKS
    )


def hidden_characters(text: str) -> list[str]:
    """Control, format, private-use, surrogate, unassigned and separator characters, apart from
    the ASCII space, the invisible Hangul fillers and marks, the blank Braille pattern, the
    musical null notehead, and the emoji selector U+FE0F unless it follows a visible emoji or
    symbol (So): line and paragraph separators and non-ASCII spaces break or hide text that the
    documents call one visible line, and the others show nothing."""
    found = []
    previous = ""
    for character in text:
        if character == _EMOJI_SELECTOR:
            if not previous or unicodedata.category(previous) != "So" or _hidden(previous):
                found.append(character)
        elif _hidden(character):
            found.append(character)
        previous = character
    return found


def compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def call(tool: str, arguments: object, *, base: tuple[str, ...] = BASE) -> tuple[str, ...]:
    """A whole argument list for one call; a dict or list is written compactly."""
    raw = arguments if isinstance(arguments, str) else compact(arguments)
    return (*base, "call", f"{SERVER}.{tool}", "--args", raw, *SUFFIX)


def check_request(*, base: tuple[str, ...] = BASE) -> tuple[str, ...]:
    return (*base, *CHECK_TAIL)


# ---------------------------------------------------------------------------------------------
# mcporter's tool-name correction (src/cli/identifier-helpers.ts at v0.14.2)


def normalize_identifier(value: str) -> str:
    """mcporter drops every character that is not a letter or a digit, then lowercases."""
    return re.sub(r"[^a-z0-9]", "", value, flags=re.IGNORECASE).lower()


def levenshtein(first: str, second: str) -> int:
    previous = list(range(len(second) + 1))
    for row, left in enumerate(first, 1):
        current = [row]
        for column, right in enumerate(second, 1):
            current.append(
                min(previous[column] + 1, current[column - 1] + 1,
                    previous[column - 1] + (left != right))
            )
        previous = current
    return previous[-1]


def would_auto_correct(requested: str, candidate: str) -> bool:
    """True when mcporter would call `candidate` after the server said `requested` is missing:
    distance at most max(2, floor(0.3 x the longer normalized length))."""
    first, second = normalize_identifier(requested), normalize_identifier(candidate)
    threshold = max(2, int(max(len(first), len(second), 1) * 0.3))
    return levenshtein(first, second) <= threshold


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden mcporter commands, options, Superhuman tools and draft keys outside fences

# mcporter 0.14.2's commands and the subcommands a mention may name. A word after `mcporter`
# that is not listed here ends the mention, so prose such as "mcporter run by Branespace"
# names no command.
_MCPORTER_COMMANDS = {
    "auth": (),
    "call": (),
    "config": ("add", "doctor", "get", "import", "list", "login", "logout", "remove"),
    "daemon": (),
    "describe": (),
    "emit-ts": (),
    "generate-cli": (),
    "inspect-cli": (),
    "list": (),
    "list-tools": (),
    "record": (),
    "replay": (),
    "resource": (),
    "resources": (),
    "serve": (),
    "vault": ("clear", "set"),
}
_ALLOWED_PATHS = frozenset({"list", "call"})
# Global options mcporter reads with a value, skipped when a mention names a command after them.
_GLOBAL_OPTIONS = frozenset({"--config", "--root", "--log-level", "--oauth-timeout"})
# A lone backticked `auth` is the issue kind of a failed sign-in, not the command.
_VALUE_WORDS = frozenset({"auth"})
# Options the documented requests and the user's setup lines use; any other option counts.
_ALLOWED_OPTIONS = frozenset({"--config", "--args", "--output", "--no-oauth", "--json", "--version"})
# How the documents describe mcporter's argument forms, not an option. `--name` is not one:
# mcporter reads it as the name of an ad-hoc server.
_FORM_WORDS = frozenset({"--key"})
_FILE_MODE = re.compile(r"[d-][r-][w-][x-][r-][w-][x-][r-][w-][x-]")
_SPAN = re.compile(r"`([^`]+)`")
_PROSE_MENTION = re.compile(r"\bmcporter(?:\s+[a-z][a-z-]*)+")
_OPTION_MENTION = re.compile(r"(?<![\w-])(--?[A-Za-z][A-Za-z-]*)")
_STDIN_ARGS = re.compile(r"--args -(?![\w-])")
_KEY_SPAN = re.compile(r'`"?([A-Za-z_][A-Za-z0-9_-]*)"?`')
# A tool name with an underscore counts wherever it appears. `unsubscribe` is also an English
# word, which the documents use for what the skill never does, so it counts only as code.
_TOOL_MENTIONS = {
    name: re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])" if "_" in name else rf"`{name}`")
    for name in EXCLUDED_TOOLS
}


def command_path(mention: str) -> str:
    """Return the mcporter command a mention names, such as "vault clear" or "auth", or ''.

    A mention names a command when it starts with `mcporter`, or with an mcporter command
    word. After `mcporter`, global options and their values are skipped.
    """
    words = mention.split()
    if words[:1] == ["mcporter"]:
        words = words[1:]
        while words and words[0].startswith("-"):
            words = words[2:] if words[0] in _GLOBAL_OPTIONS else words[1:]
    elif len(words) == 1 and words[0] in _VALUE_WORDS:
        return ""
    if not words or words[0] not in _MCPORTER_COMMANDS:
        return ""
    if len(words) > 1 and words[1] in _MCPORTER_COMMANDS[words[0]]:
        return " ".join(words[:2])
    return words[0]


def names_forbidden_command(mention: str) -> bool:
    """Allowlist check: any mcporter command except the check (`list`) and `call`."""
    path = command_path(mention)
    return bool(path) and path not in _ALLOWED_PATHS


def _forbidden_options(text: str) -> list[str]:
    if _FILE_MODE.fullmatch(text.strip()):
        return []
    found = [match.group(0) for match in _STDIN_ARGS.finditer(text)]
    for name in _OPTION_MENTION.findall(text):
        if name not in _ALLOWED_OPTIONS and name not in _FORM_WORDS:
            found.append(name)
    return found


def _names_mcporter(span: str) -> bool:
    """A span about mcporter: an option, `mcporter ...` or an mcporter command word."""
    first = span.split()[0]
    return first.startswith("-") or first == "mcporter" or (
        first in _MCPORTER_COMMANDS and span.strip() not in _VALUE_WORDS
    )


def forbidden_mentions(text: str) -> Counter:
    """Count the forbidden mcporter commands and options, Superhuman tools and draft keys named
    outside fences.

    A command mention is a backticked span, or plain text where `mcporter` is followed by a
    command word. An option counts in a span about mcporter and anywhere in plain text. A
    Superhuman tool outside the skill counts wherever its exact name appears, and a draft key
    the skill never sends counts where a document names it as code.
    """
    prose = without_fences(text)
    spans = [normalized(span) for span in _SPAN.findall(prose)]
    plain = _SPAN.sub(" ~ ", prose)
    mentions = spans + [normalized(match) for match in _PROSE_MENTION.findall(plain)]
    counted = Counter(
        command_path(mention) for mention in mentions if names_forbidden_command(mention)
    )
    for span in spans:
        if _names_mcporter(span):
            counted.update(_forbidden_options(span))
    counted.update(_forbidden_options(plain))
    for name, pattern in _TOOL_MENTIONS.items():
        found = len(pattern.findall(prose))
        if found:
            counted[name] += found
    for key in _KEY_SPAN.findall(prose):
        if key in FORBIDDEN_DRAFT_KEYS:
            counted["`" + key + "`"] += 1
    return counted
