"""Shared facts and parsers for the monday.com skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed documents
has to change this file, policy.py, the documents and AGENTS.md together.
"""

from __future__ import annotations

import functools
import json
import re
import resource
import shutil
import subprocess
import sys
import unicodedata
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "monday"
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

PLUGIN_ID = "ai.branespace.skill.monday"
SKILL_NAME = "monday"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

API_VERSION = "2026-07"
VERSION_HEADER = "API-Version: " + API_VERSION
# The byte-exact prefix: CURL, fourteen fixed arguments, CONFIG, then the version header.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "90", "--max-filesize", "700000", "-K", "CONFIG",
    "-H", VERSION_HEADER,
)
CONFIG_INDEX = PREFIX.index("CONFIG")
API = "https://api.monday.com/v2"
# The one tail: every command posts one body to the one URL.
TAIL = ("--json", "BODY", API)

# The exact GraphQL documents. Every user value travels in `variables`; the texts hold only
# names, enum, Boolean and Int literals, so they need no JSON escaping and compare byte for byte.
QUERIES = {
    "CHECK": "query BraneCheck { me { id name account { id name } } version { kind value } }",
    "BOARDS": (
        "query BraneBoards($page: Int!) { boards(limit: 25, page: $page, state: active) { id name "
        "type state board_kind hierarchy_type access_level workspace_id items_count updated_at } }"
    ),
    "BOARD": (
        "query BraneBoard($board: [ID!]!) { boards(ids: $board) { id name type state board_kind "
        "hierarchy_type access_level workspace_id updated_at groups { id title archived deleted } "
        "columns { id title type archived settings } } }"
    ),
    "ITEMS": (
        "query BraneItems($board: [ID!]!) { boards(ids: $board) { id items_page(limit: 25) { "
        "cursor items { id name state updated_at group { id title } column_values { id type "
        "text } } } } }"
    ),
    "NEXT_ITEMS": (
        "query BraneNextItems($cursor: String!) { next_items_page(limit: 25, cursor: $cursor) { "
        "cursor items { id name state updated_at board { id } group { id title } column_values { "
        "id type text } } } }"
    ),
    "ITEM": (
        "query BraneItem($item: [ID!]!) { items(ids: $item, exclude_nonactive: true) { id name "
        "state created_at updated_at board { id name } group { id title } parent_item { id } "
        "column_values { id type text value } } }"
    ),
    "SUBITEMS": (
        "query BraneSubitems($item: [ID!]!) { items(ids: $item) { id subitems { id name state "
        "board { id } parent_item { id } column_values { id type text } } } }"
    ),
    "UPDATES": (
        "query BraneUpdates($item: [ID!]!, $page: Int!) { items(ids: $item) { id updates(limit: "
        "25, page: $page) { id text_body created_at updated_at creator { id name } } } }"
    ),
    "ASSETS": (
        "query BraneAssets($item: [ID!]!) { items(ids: $item) { id assets { id name "
        "file_extension file_size created_at } } }"
    ),
    "CHANGE": (
        "mutation BraneChange($board: ID!, $item: ID!, $values: JSON!) { "
        "change_multiple_column_values(board_id: $board, item_id: $item, column_values: $values, "
        "create_labels_if_missing: false) { id } }"
    ),
    "CREATE": (
        "mutation BraneCreate($board: ID!, $group: String!, $name: String!, $values: JSON!) { "
        "create_item(board_id: $board, group_id: $group, item_name: $name, column_values: "
        "$values, create_labels_if_missing: false) { id } }"
    ),
    "CREATE_NAME": (
        "mutation BraneCreateName($board: ID!, $group: String!, $name: String!) { "
        "create_item(board_id: $board, group_id: $group, item_name: $name) { id } }"
    ),
    "POST_UPDATE": (
        "mutation BranePostUpdate($item: ID!, $body: String!) { create_update(item_id: $item, "
        "body: $body) { id } }"
    ),
}
FORMS = tuple(QUERIES)
# The forms that change monday.com: an unclear outcome is never repeated.
WRITES = ("CHANGE", "CREATE", "CREATE_NAME", "POST_UPDATE")
READS = tuple(form for form in FORMS if form not in WRITES)
# The mutation field whose `id` a successful write returns.
WRITE_FIELDS = {
    "CHANGE": "change_multiple_column_values", "CREATE": "create_item",
    "CREATE_NAME": "create_item", "POST_UPDATE": "create_update",
}

# Each document's variables with their placeholders, in the documented order, and the GraphQL
# type the query text declares for each.
VARIABLES = {
    "CHECK": {},
    "BOARDS": {"page": 1},
    "BOARD": {"board": ["BOARD_ID"]},
    "ITEMS": {"board": ["BOARD_ID"]},
    "NEXT_ITEMS": {"cursor": "CURSOR"},
    "ITEM": {"item": ["ITEM_ID"]},
    "SUBITEMS": {"item": ["ITEM_ID"]},
    "UPDATES": {"item": ["ITEM_ID"], "page": 1},
    "ASSETS": {"item": ["ITEM_ID"]},
    "CHANGE": {"board": "BOARD_ID", "item": "ITEM_ID", "values": "VALUES"},
    "CREATE": {"board": "BOARD_ID", "group": "GROUP_ID", "name": "NAME", "values": "VALUES"},
    "CREATE_NAME": {"board": "BOARD_ID", "group": "GROUP_ID", "name": "NAME"},
    "POST_UPDATE": {"item": "ITEM_ID", "body": "<p>TEXT</p>"},
}
VARIABLE_TYPES = {
    "CHECK": {},
    "BOARDS": {"page": "Int!"},
    "BOARD": {"board": "[ID!]!"},
    "ITEMS": {"board": "[ID!]!"},
    "NEXT_ITEMS": {"cursor": "String!"},
    "ITEM": {"item": "[ID!]!"},
    "SUBITEMS": {"item": "[ID!]!"},
    "UPDATES": {"item": "[ID!]!", "page": "Int!"},
    "ASSETS": {"item": "[ID!]!"},
    "CHANGE": {"board": "ID!", "item": "ID!", "values": "JSON!"},
    "CREATE": {"board": "ID!", "group": "String!", "name": "String!", "values": "JSON!"},
    "CREATE_NAME": {"board": "ID!", "group": "String!", "name": "String!"},
    "POST_UPDATE": {"item": "ID!", "body": "String!"},
}
# The thirteen bodies with their placeholders, in the documented key order.
BODIES = {form: {"query": QUERIES[form], "variables": VARIABLES[form]} for form in FORMS}
PLACEHOLDERS = frozenset({"BOARD_ID", "ITEM_ID", "GROUP_ID", "NAME", "CURSOR", "VALUES", "TEXT"})

# The six writable column types, plus the item name under the column ID `name`.
WRITABLE_TYPES = ("text", "long_text", "status", "date", "numbers", "checkbox")

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192
MAX_PAGE = 1000
MAX_CURSOR = 4096
MAX_ID_DIGITS = 20
MAX_KEY_ID = 128
MAX_VALUES = 12
MAX_NAME = 255
MAX_TEXT = 1000
MAX_LONG_TEXT = 2000
MAX_UPDATE = 1000
# The names and texts of one change, the values before included, so that its review fits
# one short reply.
MAX_REVIEW_TEXT = 3000
MAX_LABEL_ID = 9999
MAX_NUMBER_DIGITS = 12
MAX_DECIMALS = 6

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup.
CONFIG_HOME = "~/.config/brane-monday"
CONFIG_FILE = CONFIG_HOME + "/monday.curl"
CHECK_BODY = json.dumps(BODIES["CHECK"], separators=(",", ":"))
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 90 --max-filesize 700000 -K {CONFIG_FILE} -H '{VERSION_HEADER}' "
    f"--json '{CHECK_BODY}' {API}"
)
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# The token's character check: a token with `"`, `\` or a space would break the quoted header line,
# so the loop keeps the token only if every character is an ASCII letter, a digit, `.`, `_` or `-`.
# The letters are listed one by one: under bash 3.2 and a UTF-8 locale a range such as A-Z also
# matches accented letters. The hyphen comes last, so it stands for itself.
TOKEN_CHARACTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-"
# What the token lines show when they wait for the token.
TOKEN_PROMPT = "monday.com API token (hidden), then Return: "
# The shortest value that the loop keeps: a shorter word, such as `fg`, is no token.
TOKEN_MIN_LENGTH = 16
TOKEN_CHECK_LINE = (
    f'MD_TOKEN=; while [ -z "$MD_TOKEN" ]; do printf \'{TOKEN_PROMPT}\'; '
    "read -rs MD_TOKEN || { MD_TOKEN=; break; }; printf '\\n'; "
    f'case "$MD_TOKEN" in *[^{TOKEN_CHARACTERS}]*) MD_TOKEN= ;; '
    + "?" * TOKEN_MIN_LENGTH + "*) ;; *) MD_TOKEN= ;; esac; done"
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
    "set +x +a; unset MD_TOKEN",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    TOKEN_CHECK_LINE,
    "trap - TSTP",
    "[ -n \"$MD_TOKEN\" ] || printf '\\nNothing was saved.\\n'",
    f'[ -z "$MD_TOKEN" ] || {{ command rm -f {CONFIG_FILE} && '
    f'printf \'header = "Authorization: %s"\\n\' "$MD_TOKEN" >| {CONFIG_FILE} && '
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
# Letters that Unicode classes as Lo but that show nothing: the Hangul fillers.
_INVISIBLE_LETTERS = frozenset({"\u115f", "\u1160", "\u3164", "\uffa0"})
# Default-ignorable marks that show nothing (the combining grapheme joiner, the Khmer
# inherent vowels, the Mongolian free variation selectors and the variation selectors VS1 to
# VS256), and the blank Braille pattern, which Unicode classes as So.
_INVISIBLE_MARKS = frozenset(
    {
        "\u034f", "\u17b4", "\u17b5", "\u2800",
        *map(chr, range(0x180B, 0x1810)),
        *map(chr, range(0xFE00, 0xFE10)),
        *map(chr, range(0xE0100, 0xE01F0)),
    }
)
# VS16 asks for the emoji form of the character before it, so it shows only right after an
# emoji or symbol that has one, as in U+2764 U+FE0F. After a letter such as U+00E9 or U+0436,
# after a combining accent and anywhere else it is a default-ignorable character that shows
# nothing. Only a visible character of category So may come before it; after a symbol of
# another category, such as U+2194 (Sm), it is refused too, which is the safe side.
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
    the ASCII space, the invisible Hangul fillers and marks, the blank Braille pattern, and the
    emoji selector U+FE0F unless it follows a visible emoji or symbol (So): line and paragraph
    separators and non-ASCII spaces break or hide text that the documents call one visible
    line, and the others show nothing."""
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


def body(form: str, **variables: object) -> str:
    """The compact body of one document, with the given variables replacing the placeholders."""
    values = dict(VARIABLES[form])
    for name, value in variables.items():
        if name not in values:
            raise KeyError(name)
        values[name] = value
    return compact({"query": QUERIES[form], "variables": values})


def update_html(text: str) -> str:
    """The kick-start's safe_update_body: escaped plain text, line breaks as <br>, in one <p>."""
    escaped = (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        .replace('"', "&quot;").replace("'", "&#x27;")
    )
    return "<p>" + escaped.replace("\n", "<br>") + "</p>"


def request(form: str, *, config: str = "CONFIG", curl: str = "CURL", **variables: object):
    """A whole argument list for one document."""
    return (curl, *PREFIX[1:CONFIG_INDEX], config, *PREFIX[CONFIG_INDEX + 1 :], "--json",
            body(form, **variables), API)


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, paths, hosts, schemes and GraphQL names outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "-H", "--json", "--version",
    }
)
# Operations, fields, arguments and headers the skill never sends, counted where a document
# names them as code.
FORBIDDEN_KEYS = frozenset(
    {
        "public_url", "url_thumbnail", "mentions_list", "parent_id", "operationName",
        "Idempotency-Key", "__schema", "__type", "__typename", "change_column_value",
        "change_simple_column_value", "delete_item", "archive_item", "duplicate_item",
        "move_item_to_group", "move_item_to_board", "create_subitem", "edit_update",
        "delete_update", "delete_board", "archive_board", "create_board", "create_group",
        "create_column", "create_notification", "create_webhook", "add_file_to_column",
        "add_file_to_update", "all_monday_api", "hierarchy_types",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
_PATH = re.compile(r"/v2/[\w-]+|(?<![\w.])/v1\b")
_HOST = re.compile(r"\b(?:auth|mcp|files)\.monday\.com\b|files-monday-com")
_SCHEME = re.compile(r"(?<![\w.+-])(file|ftp|gopher|dict|ldap|telnet)://|http://api\.monday")
_AT_FILE = re.compile(r"(?:-H|--json|-d|--data[a-z-]*|-T|-F|-K|--variable)\s+[A-Za-z_]*@")
_KEY_SPAN = re.compile(r'`"?([A-Za-z_][A-Za-z0-9_-]*)"?`')


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, paths, hosts, schemes and GraphQL names outside fences.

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
    for pattern in (_PATH, _HOST, _SCHEME):
        for match in pattern.finditer(prose):
            counted[match.group(0)] += 1
    for _ in _AT_FILE.findall(prose):
        counted["@file"] += 1
    for key in _KEY_SPAN.findall(prose):
        if key in FORBIDDEN_KEYS:
            counted["`" + key + "`"] += 1
    return counted


# The shells and the terminal that the setup tests run the user's lines in.
@functools.cache
def _locales() -> tuple[str, ...]:
    """C and a UTF-8 locale that bash accepts here: en_US.UTF-8, as on macOS, or else C.UTF-8,
    as in a python:3.14-slim container, which has no en_US.UTF-8."""
    for name in ("en_US.UTF-8", "C.UTF-8"):
        probe = subprocess.run(
            [shutil.which("bash") or "bash", "--noprofile", "--norc", "-c", ":"],
            env={"PATH": "/usr/bin:/bin", "LANG": name, "LC_ALL": name},
            capture_output=True, text=True, check=False,
        )
        if probe.returncode == 0 and not probe.stderr:
            return ("C", name)
    return ("C",)


def _shells() -> dict[str, list[str]]:
    """bash, and zsh where it is installed, each without the user's startup files."""
    shells = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        program = shutil.which(name)
        if program:
            shells[name] = [program, *options]
    return shells


def _pty_variants(case: unittest.TestCase) -> dict[str, tuple[str, list[str], str]]:
    """bash without bracketed paste, as macOS's bash 3.2 runs, also with a DEBUG trap under set -T
    or extdebug, and with it on where bash is 4.4 or later; where installed, zsh with and without
    bracketed paste and zsh with POSIX_JOBS, which leaves job control on in the block; each starting
    from umask 022 so that CHECK shows whether the block's umask 077 stayed behind."""
    history_on = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY; umask 022"
    shells = _shells()
    case.assertIn("bash", shells)
    # bash 5 turns bracketed paste on; off, it runs pasted lines one at a time as macOS's bash
    # 3.2 does, which ignores the setting.
    bash_prelude = "umask 022; bind 'set enable-bracketed-paste off' 2>/dev/null"
    variants = {"bash": ("bash", ["--noprofile", "--norc", "-i"], bash_prelude)}
    # functrace or extdebug with a DEBUG trap, as bash-preexec can set them: the block inherits the
    # trap (not with extdebug alone in bash 3.2), which in bash 5.1 and 5.2 gives the terminal back
    # to the shell after `mkdir` and `chmod`, and in any bash sees the token in $_ once saved.
    for name, option in (("functrace", "set -T"), ("extdebug", "shopt -s extdebug")):
        debug = f"{bash_prelude}; {option}; trap 'echo \"$_\" >>~/dbg' DEBUG"
        variants[f"bash, {name} and a DEBUG trap"] = ("bash", variants["bash"][1], debug)
    # One variant keeps bracketed paste on where bash has it (4.4 and later; default from 5.1).
    version = subprocess.run([shells["bash"][0], "--noprofile", "--norc", "-c",
                              'echo "${BASH_VERSINFO[@]:0:2}"'], capture_output=True, text=True,
                             check=False).stdout.split()
    if tuple(int(part) for part in version if part.isdigit()) >= (4, 4):
        variants["bash, bracketed paste"] = ("bash", ["--noprofile", "--norc", "-i"],
                                             "umask 022; bind 'set enable-bracketed-paste on'")
    if "zsh" in shells:
        variants["zsh, bracketed paste"] = ("zsh", ["-f", "-i"], history_on)
        variants["zsh, no bracketed paste"] = (
            "zsh", ["-f", "-i"], history_on + "; unset zle_bracketed_paste"
        )
        variants["zsh, POSIX_JOBS"] = (
            "zsh", ["-f", "-i"], history_on + "; setopt POSIX_JOBS"
        )
    return variants


def _terminal(home: str) -> dict[str, str]:
    return {
        "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color", "LANG": "C",
        "PS1": "$ ", "HISTFILE": str(Path(home, "history")),
    }


# Shown by a stand-in that ignores Control-Z and waits until `fg` resumes it.
_WAITS = "stand-in waits for Control-Z"
_HARD_CORE = resource.getrlimit(resource.RLIMIT_CORE)[1]
_RAISE_CORE_LIMIT = "; ulimit -S -c 1" if _HARD_CORE == resource.RLIM_INFINITY else ""


def _waiting_stand_in(path: Path, *command: str) -> None:
    """Write a stand-in that shows _WAITS, ignores Control-Z and waits until `fg` resumes the job
    (at most 10 seconds), then runs `command` with its own arguments and Control-Z at its default.
    It is Python, which starts no other process while it waits. Only the block's shell stops: when
    a zsh 5.9 subshell and its child both stop, `fg` now and then resumes the subshell first, which
    then takes the child for stopped and spins without reaping it, with or without the block's
    traps (a race in zsh; Control-C ends it). It leaves no core file: Control-\\ reaches it too,
    and of two dumps to `core` at once one can fail, which could be the one the test looks for.
    It first records the soft limit for core files that it inherits, in ~/limit."""
    path.write_text(
        f"#!{sys.executable}\nimport os, resource, signal, sys, time\nresumed = []\n"
        "limit = resource.getrlimit(resource.RLIMIT_CORE)[0]\n"
        "open(os.path.expanduser('~/limit'), 'w').write(str(limit))\n"
        "resource.setrlimit(resource.RLIMIT_CORE, (0, 0))\n"
        "signal.signal(signal.SIGTSTP, signal.SIG_IGN)\n"
        "signal.signal(signal.SIGCONT, lambda *_: resumed.append(1))\n"
        f"print({_WAITS!r}, file=sys.stderr, flush=True)\n"
        "deadline = time.monotonic() + 10\n"
        "while not resumed and time.monotonic() < deadline:\n    time.sleep(0.05)\n"
        "signal.signal(signal.SIGTSTP, signal.SIG_DFL)\n"
        f"os.execv({command[0]!r}, [*{list(command)!r}, *sys.argv[1:]])\n",
        encoding="utf-8",
    )
    path.chmod(0o755)


# The setup tests' helpers: a page's prose and setup message, a run of the user's lines
# in a shell, and the line that they write to the key file.
def _prose(text: str) -> str:
    return normalized(_FENCE.sub("", text))


def _setup_message(path) -> list[str]:
    return [
        block
        for block in fenced_blocks(read_text(path), "text")
        if block.startswith("monday.com setup")
    ]


def _run(command: list[str], script: str, token: str, home: str, locale: str = "C"):
    environment = {"HOME": home, "PATH": "/usr/bin:/bin", "LANG": locale, "LC_ALL": locale}
    return subprocess.run(
        [*command, script], input=token + "\n", capture_output=True, text=True,
        env=environment, cwd=home, timeout=30, check=False,
    )


def _header(token: str) -> str:
    return 'header = "Authorization: ' + token + '"\n'
