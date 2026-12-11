"""Shared facts and parsers for the Notion skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed forms has
to change this file, policy.py, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "notion"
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

PLUGIN_ID = "ai.branespace.skill.notion"
SKILL_NAME = "notion"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

NOTION_VERSION = "2026-03-11"
VERSION_HEADER = "Notion-Version: " + NOTION_VERSION
# The byte-exact prefix: CURL, fourteen fixed arguments, CONFIG, then the version header.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "90", "--max-filesize", "700000", "-K", "CONFIG",
    "-H", VERSION_HEADER,
)
CONFIG_INDEX = PREFIX.index("CONFIG")
API = "https://api.notion.com/v1/"

TAILS = {
    "whoami": (API + "users/me",),
    "search": ("--json", "SEARCH_BODY", API + "search"),
    "read page": (API + "pages/ID",),
    "read markdown": (API + "pages/ID/markdown",),
    "read database": (API + "databases/ID",),
    "read data source": (API + "data_sources/ID",),
    "read block": (API + "blocks/ID",),
    "read children": ("--url-query", "page_size=50", API + "blocks/ID/children"),
    "read property": ("--url-query", "page_size=50", API + "pages/ID/properties/PROPERTY_ID"),
    "query rows": ("--json", "QUERY_BODY", API + "data_sources/ID/query"),
    "append note": ("-X", "PATCH", "--json", "NOTE_BODY", API + "blocks/ID/children"),
    "create child page": ("--json", "CHILD_PAGE_BODY", API + "pages"),
}
FORMS = tuple(TAILS)
# The forms that change the workspace: an unclear outcome is never repeated.
INSERTS = ("append note", "create child page")
READS = tuple(form for form in FORMS if form not in INSERTS)

SORT = {"timestamp": "last_edited_time", "direction": "descending"}
PARAGRAPH = {
    "object": "block",
    "type": "paragraph",
    "paragraph": {"rich_text": [{"type": "text", "text": {"content": "NOTE"}}]},
}
# The four bodies with their defaults, in the documented key order.
BODIES = {
    "SEARCH_BODY": {
        "query": "TEXT", "filter": {"property": "object", "value": "page"}, "sort": SORT,
        "page_size": 20,
    },
    "QUERY_BODY": {"sorts": [SORT], "page_size": 20},
    "NOTE_BODY": {"children": [PARAGRAPH], "position": {"type": "end"}},
    "CHILD_PAGE_BODY": {
        "parent": {"page_id": "ID"},
        "properties": {"title": {"title": [{"type": "text", "text": {"content": "TITLE"}}]}},
        "children": [PARAGRAPH],
    },
}
BODY_FORMS = {
    "SEARCH_BODY": "search", "QUERY_BODY": "query rows", "NOTE_BODY": "append note",
    "CHILD_PAGE_BODY": "create child page",
}

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192
MAX_TEXT = 200
MAX_TITLE = 200
MAX_NOTE = 3000
MAX_SEGMENT = 1900
MAX_SEGMENTS = 4
MAX_CURSOR = 2048
MAX_PROPERTY_ID = 100
MARKER_PREFIX = "[branespace-notion:"

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup.
CONFIG_HOME = "~/.config/brane-notion"
CONFIG_FILE = CONFIG_HOME + "/notion.curl"
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 90 --max-filesize 700000 -K {CONFIG_FILE} -H '{VERSION_HEADER}' {API}users/me"
)
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# What the token lines show when they wait for the token.
TOKEN_PROMPT = "Notion token (hidden), then Return: "
# Characters that a token never has but a shell command does: the loop empties a value with any of
# them, with a space, a tab or another control character, or with fewer than 16 characters, such as
# `fg`, and asks again. A quote or a backslash would also break the quoted header line.
REFUSED_CHARACTERS = "'\"();$|&<>\\`"
TOKEN_MIN_LENGTH = 16
TOKEN_CHECK_LINE = (
    f'NT_TOKEN=; while [ -z "$NT_TOKEN" ]; do printf \'{TOKEN_PROMPT}\'; '
    "read -rs NT_TOKEN || { NT_TOKEN=; break; }; printf '\\n'; "
    'case "$NT_TOKEN" in *[[:space:][:cntrl:]' + "".join("\\" + c for c in REFUSED_CHARACTERS)
    + "]*) NT_TOKEN= ;; " + "?" * TOKEN_MIN_LENGTH + "*) ;; *) NT_TOKEN= ;; esac; done"
)
# Written in one block, in this order. The parentheses make the shell read the whole pasted block
# before it runs any line, so `read -rs` waits for the token even in a shell that runs pasted lines
# one at a time (macOS's bash 3.2), and make the block a subshell, so the token and the umask end
# with it however it ends. Its first line turns off tracing and exporting and drops the name, for
# the block only. Its second turns off job control in the block and makes it ignore Control-Z:
# stopped at the prompt and resumed with `fg`, it would show the token as it is pasted, and with job
# control on, as zsh with POSIX_JOBS leaves it, zsh would refuse the trap. It also drops a DEBUG
# trap inherited from a bash with functrace or extdebug, which in bash 5.1 and 5.2 gives the
# terminal back to the user's shell after `mkdir` and `chmod`, so the block still asks but stops in
# `read -rs`, and a token pasted then goes to the user's shell. Its `ulimit -c 0` keeps the block
# and its commands from leaving a core file, which would hold the token. The token is read in a loop
# that shows its prompt and asks again after an empty line, so the Return that the user presses
# after pasting the block is harmless whether or not the shell is already running it, and after
# anything that cannot be the token, such as `fg` typed after Control-Z or a line of the block
# pasted a second time, after which the token pasted next would run as a command. `trap - TSTP`
# after the loop lets Control-Z stop the block again (under the trap, zsh hung after Control-Z
# during `rm`), the next line says that nothing was saved if the loop ended without a token, and the
# last line writes the file only when a token was entered and otherwise ends with status 0, which
# keeps a shell with errexit open; `command` skips an alias or a function named rm. The token is
# read without echo and written by the shell's own printf, so it is in no command line, no history
# and no other process's argv.
KEY_LINES = (
    "(",
    "set +x +a; unset NT_TOKEN",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    TOKEN_CHECK_LINE,
    "trap - TSTP",
    "[ -n \"$NT_TOKEN\" ] || printf '\\nNothing was saved.\\n'",
    '[ -z "$NT_TOKEN" ] || { '
    f"command rm -f {CONFIG_FILE} && "
    f"printf 'header = \"Authorization: Bearer %s\"\\n' \"$NT_TOKEN\" >| {CONFIG_FILE} && "
    f"chmod 600 {CONFIG_FILE}; }}",
    ")",
)
USER_TERMINAL_LINES = frozenset(
    {
        "curl --version",
        "command -v curl",
        ENV_LINE,
        *KEY_LINES,
        f"ls -ld {CONFIG_HOME} {CONFIG_FILE}",
        CHECK_LINE,
        f"rm {CONFIG_FILE}",
    }
)
# README.md's local install lines, which are not part of the skill's setup.
INSTALL_LINES = frozenset(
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

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
# Control, format, private-use and surrogate characters.
_HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Co", "Cs"})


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


def hidden_characters(text: str) -> list[str]:
    return [character for character in text if unicodedata.category(character) in _HIDDEN_CATEGORIES]


def compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def paragraph(*segments: str) -> dict:
    """A note paragraph with the given rich-text segments, in the documented shape."""
    return {
        "object": "block",
        "type": "paragraph",
        "paragraph": {
            "rich_text": [{"type": "text", "text": {"content": segment}} for segment in segments]
        },
    }


def split_note(text: str, size: int = MAX_SEGMENT) -> list[str]:
    """The kick-start's split: consecutive slices of at most `size` characters."""
    return [text[index : index + size] for index in range(0, len(text), size)]


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, methods, routes, schemes and body keys outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "-H", "--url-query", "--json", "-X", "--version",
    }
)
# Body keys and headers the skill never sends, counted where a document names them as code.
FORBIDDEN_KEYS = frozenset(
    {
        "icon", "cover", "template", "allow_async", "after", "after_block", "annotations", "link",
        "mention", "include_transcript", "filter_properties", "archived", "Notion-Beta",
        "insert_content", "replace_content", "update_content", "external_url", "is_inline",
        "Idempotency-Key",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
_METHOD = re.compile(r"-X`?\s+`?([A-Z]+)")
_ROUTE = re.compile(
    r"/v1/(comments|file_uploads|oauth|views|meeting_notes|agents|custom_emojis)(?![\w-])"
    r"|/v1/users(?!/me)(?![\w-])|/v1/databases/[\w-]+/query|/v1/pages/[\w-]+/move|(?<![\w.])/admin\b"
)
_SCHEME = re.compile(r"(?<![\w.+-])(file|ftp|gopher|dict|ldap|telnet)://|http://api\.notion")
_AT_FILE = re.compile(r"(?:-H|--json|--url-query|-d|--data[a-z-]*|-T|-F)\s+[A-Za-z_]*@")
_KEY_SPAN = re.compile(r'`"?([A-Za-z][A-Za-z0-9_-]*)"?`')


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, methods, routes, schemes and body keys outside fences.

    `command -v`, `read -rs`, `rm -f` and `ulimit -c` are shell commands the user runs in their
    own terminal, not curl options.
    """
    prose = _FENCE.sub("", text)
    for command in ("command -v", "read -rs", "rm -f", "ulimit -c"):
        prose = re.sub(rf"\b{re.escape(command)}\b", command.split()[0], prose)
    counted: Counter = Counter()
    for option in _OPTION.findall(prose):
        if option not in ALLOWED_OPTIONS and not _FILE_MODE.fullmatch(option):
            counted[option] += 1
    for method in _METHOD.findall(prose):
        if method != "PATCH":
            counted["-X " + method] += 1
    for match in _ROUTE.finditer(prose):
        counted[match.group(0)] += 1
    for match in _SCHEME.finditer(prose):
        counted[match.group(0)] += 1
    for _ in _AT_FILE.findall(prose):
        counted["@file"] += 1
    for key in _KEY_SPAN.findall(prose):
        if key in FORBIDDEN_KEYS:
            counted["`" + key + "`"] += 1
    return counted
