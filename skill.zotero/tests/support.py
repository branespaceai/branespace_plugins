"""Shared facts and parsers for the Zotero skill tests.

The constants here are the single test-side statement of the command policy. Every document is
checked against them, and test_command_policy.py pins each form's whole argument list as a
literal, so a change to the allowed forms has to change this file, policy.py, the literal lists,
the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "zotero"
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

PLUGIN_ID = "ai.branespace.skill.zotero"
SKILL_NAME = "zotero"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The two byte-exact prefixes. LOCAL: CURL and thirteen fixed arguments, plain HTTP and no key
# file. WEB: CURL, fourteen fixed arguments with HTTPS, then CONFIG.
LOCAL_PREFIX = (
    "CURL", "-q", "--proto", "=http", "--proto-redir", "=http", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "60", "--max-filesize", "700000",
)
WEB_PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "CONFIG",
)
PREFIXES = {"LOCAL": LOCAL_PREFIX, "WEB": WEB_PREFIX}
CONFIG_INDEX = WEB_PREFIX.index("CONFIG")
LOCAL_API = "http://127.0.0.1:23119/api/"
WEB_API = "https://api.zotero.org/"
BASES = {"LOCAL": LOCAL_API, "WEB": WEB_API}
# The user's own library on each route: Zotero's local API takes 0 for the logged-in user.
USER_LIBRARY = {"LOCAL": "users/0", "WEB": "users/USER_ID"}

# Each form's route after the base, in the documented order. USER is the user's own library of
# the route; LIBRARY is that or a group library. Every form is a GET.
ROUTES = {
    "GROUPS": "USER/groups?v=3&format=json&limit=100",
    "SEARCH": (
        "LIBRARY/items/top?v=3&format=json&itemType=-note&q=QUERY&qmode=QMODE&limit=25"
        "&start=START"
    ),
    "ITEM": "LIBRARY/items/ITEM_KEY?v=3&format=json",
    "COLLECTIONS": "LIBRARY/collections/top?v=3&format=json&limit=100&start=START",
    "SUBCOLLECTIONS": (
        "LIBRARY/collections/COLLECTION_KEY/collections?v=3&format=json&limit=100&start=START"
    ),
    "COLLECTION_ITEMS": (
        "LIBRARY/collections/COLLECTION_KEY/items/top?v=3&format=json&itemType=-note&limit=25"
        "&start=START"
    ),
    "CITE": (
        "LIBRARY/items?v=3&format=json&include=citation&itemKey=ITEM_KEYS&style=STYLE"
        "&locale=LOCALE"
    ),
    "BIB": "LIBRARY/items?v=3&format=bib&itemKey=ITEM_KEYS&style=STYLE&locale=LOCALE",
    "EXPORT": "LIBRARY/items?v=3&format=EXPORT_FORMAT&itemKey=ITEM_KEYS",
}
FORMS = tuple(ROUTES)
ROUTE_NAMES = ("LOCAL", "WEB")
# The page size of each paged form, and the largest START.
PAGE_SIZES = {"SEARCH": 25, "COLLECTIONS": 100, "SUBCOLLECTIONS": 100, "COLLECTION_ITEMS": 25}
MAX_START = {25: 9975, 100: 9900}
# The forms that format with a style; on the local route Zotero may install a missing one.
STYLED = ("CITE", "BIB")


def form_url(route: str, form: str) -> str:
    """The URL of one form on one route, with its placeholders."""
    return BASES[route] + ROUTES[form].replace("USER", USER_LIBRARY[route], 1)


URLS = {route: {form: form_url(route, form) for form in FORMS} for route in ROUTE_NAMES}

# Zotero_ID::isValidKey in Zotero's server: 8 of these characters, digits 2 to 9 and capital
# letters but O.
KEY_ALPHABET = "23456789ABCDEFGHIJKLMNPQRSTUVWXYZ"
OBJECT_KEY = f"[{KEY_ALPHABET}]{{8}}"
NUMBER_ID = "[1-9][0-9]{0,9}"
MAX_KEYS = 25
MAX_QUERY = 100
MAX_STYLE = 100
QMODES = ("titleCreatorYear", "everything")
EXPORT_FORMATS = ("bibtex", "biblatex", "ris", "csljson")
STYLE = "[a-z0-9]+(?:-[a-z0-9]+)*"
LOCALE = "[a-z]{2}-[A-Z]{2}"

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default shell
# on macOS, reads an unquoted word that starts with `=` as a command lookup and an unquoted `?` as
# a file pattern, and in an interactive terminal it reads `!` as a history reference.
CONFIG_HOME = "~/.config/brane-zotero"
CONFIG_FILE = CONFIG_HOME + "/zotero.curl"
_CHECK_OPTIONS = "--max-redirs 0 -sS --fail-with-body --max-time 60 --max-filesize 700000"
LOCAL_CHECK_LINE = (
    f"curl -q --proto '=http' --proto-redir '=http' {_CHECK_OPTIONS} "
    f"'{URLS['LOCAL']['GROUPS']}'"
)
# The key-information route answers with the key itself on a line of its own (the server's
# formatJSON indents its JSON), so the user's own check drops that line; the Agent never uses it.
KEY_CHECK_URL = WEB_API + "keys/current?v=3"
WEB_CHECK_LINE = (
    f"curl -q --proto '=https' --proto-redir '=https' {_CHECK_OPTIONS} -K {CONFIG_FILE} "
    f"'{KEY_CHECK_URL}' | sed '/\"key\"/d'"
)
CURL_CHECK_LINE = 'ls -lL "$(command -v curl)"'
FOLDER_CHECK_LINE = f"ls -ld ~/.config {CONFIG_HOME} {CONFIG_FILE}"
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# The header line that the key file holds, as printf writes it.
HEADER_FORMAT = 'header = "Zotero-API-Key: %s"'
# Zotero's server makes every key with randomString(24, 'mixed'): ASCII letters and digits. They
# are spelled out one by one: in a UTF-8 locale, macOS's bash 3.2 lets a range such as A-Z match
# accented and full-width letters too.
KEY_CHARACTERS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
KEY_LENGTH = 24
# The visible prompt of the key line.
KEY_PROMPT = "Zotero API key (hidden), then Return: "
# Written in one block, in this order, inside `(` and `)`: the shell reads the whole block before it
# runs any line, so no line of the block is taken as the key. Some shells run a pasted block at once
# (macOS's bash 3.2, which has no bracketed paste), others wait for Return (zsh with bracketed
# paste, the macOS default), so the user pastes the block and presses Return, and the `while` loop
# asks for the key with a visible prompt and asks again after an empty line: that Return is never
# taken as the key, and the key is never pasted at the shell's own prompt, where the shell would
# show it and keep it in its history. The loop also asks again after any line that is not 24 ASCII
# letters and digits (but for two characters that bash's nocasematch lets through as k and i; see
# AGENTS.md), so a `fg` typed at the prompt out of habit, or the block pasted again, is never taken
# as the key and never runs in the shell; Control-D ends the loop and drops what was pasted, so
# nothing is saved, and both names start empty before it, so the lines after it run under `set -u`
# too, where an unset ZOTERO_FILE stopped the block before its report. The key is read without echo,
# checked, and written by the shell's own printf, so it is in no command line, no history and no
# other process's argv. `command rm -f` first removes an old key file, or a link in its place, so
# that the new file is a regular file that `umask 077` creates readable only by the user, and
# `command` skips an `rm` alias or function of the user's, such as a trash wrapper that would keep
# the old key file; `>|` writes it even when the shell's noclobber option is set. If removing,
# writing or `chmod` fails, the name is cleared, so the last line reports that nothing was saved.
# The block is a subshell, so the key and the umask end with it however it ends, Control-C included
# (zsh skips the rest of a brace group then), and its first line turns off tracing and exporting and
# drops variables of the same names. Its second line turns off job control in the block, makes
# Control-Z do nothing at the prompt (stopped there and resumed with `fg`, the block went on waiting
# with the terminal's echo on), drops a DEBUG trap the block inherited, and turns off core files for
# the block and the commands it runs. With zsh's POSIX_JOBS, the block showed its prompt and ended
# at once, as `read` failed; with a DEBUG trap and the `set -T` or `extdebug` of bash 5.1 or 5.2,
# the trap handed the terminal back to the shell after `mkdir` and `chmod`, and the block stopped in
# `read -rs`; with core files on in the user's shell, Control-\ after the read ended the block with
# a core file in the current folder that held the key. `trap - TSTP` gives Control-Z back once the
# key is read: zsh runs `rm` and `chmod` with Control-Z at its default, so with it ignored in the
# block, a stopped command left the block waiting without end.
KEY_LINES = (
    "(",
    "set +x +a; unset ZOTERO_KEY ZOTERO_FILE",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    "ZOTERO_KEY= ZOTERO_FILE=",
    'while [ -z "$ZOTERO_KEY" ]; do',
    f"  printf '{KEY_PROMPT}'",
    "  read -rs ZOTERO_KEY || { ZOTERO_KEY=; break; }",
    "  printf '\\n'",
    f'  case "$ZOTERO_KEY" in *[^{KEY_CHARACTERS}]*) ZOTERO_KEY= ;; esac',
    f"  [ ${{#ZOTERO_KEY}} -eq {KEY_LENGTH} ] || ZOTERO_KEY=",
    "done",
    "trap - TSTP",
    '[ -n "$ZOTERO_KEY" ] && ZOTERO_FILE=zotero.curl',
    f'[ -n "$ZOTERO_FILE" ] && command rm -f {CONFIG_HOME}/"$ZOTERO_FILE" && printf \''
    + HEADER_FORMAT
    + '\\n\' "$ZOTERO_KEY" >| '
    f'{CONFIG_HOME}/"$ZOTERO_FILE" && chmod 600 {CONFIG_HOME}/"$ZOTERO_FILE" || ZOTERO_FILE=',
    "printf 'Zotero key file: %s\\n' \"${ZOTERO_FILE:-none; nothing was saved}\"",
    ")",
)
REMOVE_LINE = f"rm -f {CONFIG_FILE}"
USER_TERMINAL_LINES = frozenset(
    {
        "curl --version",
        "command -v curl",
        CURL_CHECK_LINE,
        LOCAL_CHECK_LINE,
        ENV_LINE,
        *(line.strip() for line in KEY_LINES),
        FOLDER_CHECK_LINE,
        WEB_CHECK_LINE,
        REMOVE_LINE,
    }
)
# README.md's local install lines, from Core's plugin workspace guide; not part of the setup.
_ROOTS = ' --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"'
INSTALL_LINES = frozenset(
    f'branespace plugins {verb} {PLUGIN_ID} --home "$BRANESPACE_DEV_HOME"{roots}'
    for verb, roots in (("install", _ROOTS), ("enable", ""), ("activate", _ROOTS))
)

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
# Letters that Unicode classes as Lo but that show nothing: the Hangul fillers.
_INVISIBLE_LETTERS = frozenset({"\u115f", "\u1160", "\u3164", "\uffa0"})
# Marks that show nothing (the combining grapheme joiner, the Khmer inherent vowels, the Mongolian
# free variation selectors, the variation selectors VS1 to VS256 and the Khitan small script
# filler), and two symbols of category So that show nothing: the blank Braille pattern and the
# musical null notehead. The list is best-effort.
_INVISIBLE_MARKS = frozenset(
    {
        "\u034f", "\u17b4", "\u17b5", "\u2800", "\U00016fe4", "\U0001d159",
        *map(chr, range(0x180B, 0x1810)),
        *map(chr, range(0xFE00, 0xFE10)),
        *map(chr, range(0xE0100, 0xE01F0)),
    }
)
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


def prose(text: str) -> str:
    """The text outside fenced blocks."""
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


def numbered(text: str) -> dict[int, str]:
    """The items of a numbered list, each joined into one normalized line, by number."""
    items: dict[int, str] = {}
    current = None
    for line in text.splitlines():
        match = re.match(r"([0-9]+)\. (.*)", line)
        if match:
            current = int(match.group(1))
            items[current] = match.group(2)
        elif current is not None and line.startswith("   "):
            items[current] += " " + line.strip()
        elif current is not None and line.strip() and not line.startswith(" "):
            current = None
    return {number: normalized(item) for number, item in items.items()}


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
    symbol (So)."""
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


_CLAUSE_START = re.compile(r'[.;:]"?\s')
_NEGATION = re.compile(r"\b(?:never|not|no|none|nor|neither|without|cannot)\b|n't", re.I)


def clause_before(text: str, word: str) -> str:
    """The clause that ends with the first `word`, from the last '.', ';' or ':' before it."""
    end = text.index(word) + len(word)
    starts = [match.end() for match in _CLAUSE_START.finditer(text, 0, end)]
    return text[starts[-1] if starts else 0 : end]


def negations(text: str) -> list[str]:
    """The words that would turn a statement into its opposite, such as never or not."""
    return [match.group(0) for match in _NEGATION.finditer(text)]


def url(route: str, form: str, **values: str) -> str:
    """The URL of one form on one route, with the given values replacing its placeholders."""
    text = URLS[route][form]
    for name, value in values.items():
        if name not in text:
            raise KeyError(name)
        text = text.replace(name, value)
    return text


def request(route: str, form: str, *, config: str = "CONFIG", curl: str = "CURL",
            **values: str) -> tuple[str, ...]:
    """A whole argument list for one form on one route."""
    prefix = PREFIXES[route]
    head = (curl, *prefix[1:])
    if route == "WEB":
        head = (*head[:CONFIG_INDEX], config)
    return (*head, url(route, form, **values))


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, routes, hosts, queries and schemes outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "--version",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[dlr-][r-][w-][x-][r-][w-][x-][r-][w-][x-]|-[r-][w-][x-][r-][w-][x-]"
                        r"[r-][w-][x-]")
# API routes that the forms never use, on either host.
_ROUTE = re.compile(
    r"/(?:keys|file|fulltext|children|trash|searches|tags|settings|deleted|publications"
    r"|local/authorize|schema|itemTypes|itemFields|creatorFields|uploads)(?![\w-])"
)
# Other hosts and schemes: the local API under any other name or port, the Web API over HTTP, and
# schemes curl could read files or other services with.
_HOST = re.compile(
    r"(?<![\w.-])(?:localhost|\[::1\]|0\.0\.0\.0)(?::[0-9]+)?/api"
    r"|127\.0\.0\.1:(?!23119\b)[0-9]+|https://127\.0\.0\.1|http://api\.zotero\.org"
)
_SCHEME = re.compile(r"(?<![\w.+-])(?:file|ftp|gopher|dict|ldap|telnet|wss?)://")
# Query keys that no form sends, with or without a value after them, and values of the forms'
# own keys that no form uses.
_QUERY = re.compile(
    r"(?<![\w.])(?:(?:key|since|includeTrashed|sort|direction|tag|content|linkwrap)="
    r"|(?:format=(?:atom|keys|versions)|include=(?:data|bib))(?![\w-]))"
)
_AT_FILE = re.compile(r"(?:-H|--json|-d|--data[a-z-]*|-T|-F|-K|--variable|--url-query)\s+[A-Za-z_]*@")


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, routes, hosts, queries and schemes outside fences.

    `command -v`, `read -rs`, `ls -lL`, `ls -ld`, `rm -f`, `[ -n`, `mkdir -p -m` and `grep -oiE`
    are commands the user runs in their own terminal, `read -s` is the ksh93 read that the setup
    warns of, and `set -T`, `set -u`, `set -e` and `ulimit -c` are shell settings that the setup
    names; none of them are curl options.
    """
    text = prose(text)
    # zotero.org's key page, where the user creates and deletes the key: no API route.
    text = text.replace("https://www.zotero.org/settings/keys", "the key page")
    for command, plain in (
        ("command -v", "command"), ("read -rs", "read"), ("ls -lL", "ls"), ("ls -ld", "ls"),
        ("rm -f", "rm"), ("[ -n", "["), ("mkdir -p -m", "mkdir"), ("grep -oiE", "grep"),
        ("set -T", "set"), ("set -u", "set"), ("set -e", "set"), ("ulimit -c", "ulimit"),
        ("read -s", "read"),
    ):
        text = text.replace(command, plain)
    counted: Counter = Counter()
    for option in _OPTION.findall(text):
        if option not in ALLOWED_OPTIONS and not _FILE_MODE.fullmatch(option):
            counted[option] += 1
    for pattern in (_ROUTE, _HOST, _SCHEME, _QUERY):
        for match in pattern.finditer(text):
            counted[match.group(0)] += 1
    for _ in _AT_FILE.findall(text):
        counted["@file"] += 1
    return counted
