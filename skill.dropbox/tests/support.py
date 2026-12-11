"""Shared facts and parsers for the Dropbox skill tests.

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
SKILL_DIR = ROOT / "skills" / "dropbox"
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

PLUGIN_ID = "ai.branespace.skill.dropbox"
SKILL_NAME = "dropbox"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, fourteen fixed arguments, then a token file. READ_FILE uses 65536
# in place of 700000; CHECK_NAME and SAVE_FILE use UPLOAD_CONFIG in place of READ_CONFIG.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "READ_CONFIG",
)
CONFIG_INDEX = PREFIX.index("READ_CONFIG")
FILESIZE_INDEX = PREFIX.index("700000")
READ_SIZE = "65536"
MAX_READ_BYTES = 65536
RPC = "https://api.dropboxapi.com/2/files/"
CONTENT = "https://content.dropboxapi.com/2/files/"
JSON_TYPE = "Content-Type: application/json"
OCTET_TYPE = "Content-Type: application/octet-stream"
ARG_HEADER = "Dropbox-API-Arg: "

# Each form's JSON argument, with its placeholder, in the documented key order. Every JSON
# argument is written exactly as json.dumps() writes it: ", " and ": " between items, a quotation
# mark and a backslash escaped, and every character outside printable ASCII escaped (\b, \t, \n,
# \f and \r for five control characters, \u escapes for the rest), so the approval dialog shows
# plain ASCII.
BODIES = {
    "LIST_FOLDER": {"path": "FOLDER", "limit": 25},
    "LIST_MORE": {"cursor": "CURSOR"},
    "SEARCH": {"query": "WORDS", "options": {"max_results": 25}},
    "DETAILS": {"path": "ITEM"},
    "READ_FILE": {"path": "FILE"},
    "CHECK_NAME": {"path": "NEW_FILE"},
    "SAVE_FILE": {"path": "NEW_FILE", "mode": "add", "autorename": False, "strict_conflict": True},
}
ROUTES = {
    "LIST_FOLDER": RPC + "list_folder",
    "LIST_MORE": RPC + "list_folder/continue",
    "SEARCH": RPC + "search_v2",
    "DETAILS": RPC + "get_metadata",
    "READ_FILE": CONTENT + "download",
    "CHECK_NAME": RPC + "get_metadata",
    "SAVE_FILE": CONTENT + "upload",
}
FORMS = tuple(ROUTES)
# The one form that changes Dropbox; CHECK_NAME reads with the upload token file.
WRITES = ("SAVE_FILE",)
UPLOAD_FORMS = ("CHECK_NAME", "SAVE_FILE")
READS = tuple(form for form in FORMS if form not in WRITES)
# The placeholder each value has in the documents, and the key that holds it.
VALUE_KEYS = {"FOLDER": "path", "CURSOR": "cursor", "WORDS": "query", "ITEM": "path",
              "FILE": "path", "NEW_FILE": "path"}
PLACEHOLDERS = frozenset({"CURL", "READ_CONFIG", "UPLOAD_CONFIG", "WORK_DIR", "TEXT",
                          *VALUE_KEYS})


def canonical(value: object) -> str:
    """A JSON argument as the skill writes it."""
    return json.dumps(value, ensure_ascii=True)


def _tail(form: str) -> tuple[str, ...]:
    body = canonical(BODIES[form])
    if form == "READ_FILE":
        return ("-X", "POST", "-H", ARG_HEADER + body, ROUTES[form])
    if form == "SAVE_FILE":
        return ("-H", ARG_HEADER + body, "-H", OCTET_TYPE, "--data-raw", "TEXT", ROUTES[form])
    return ("-H", JSON_TYPE, "--data-raw", body, ROUTES[form])


TAILS = {form: _tail(form) for form in FORMS}


def prefix(form: str) -> tuple[str, ...]:
    """The fixed prefix of one form, with its placeholders."""
    head = list(PREFIX)
    if form == "READ_FILE":
        head[FILESIZE_INDEX] = READ_SIZE
    if form in UPLOAD_FORMS:
        head[CONFIG_INDEX] = "UPLOAD_CONFIG"
    return tuple(head)


def request(form: str, *, curl: str = "CURL", config: str | None = None, text: str = "TEXT",
            **values: str) -> tuple[str, ...]:
    """A whole argument list for one form, with the given values replacing its placeholders."""
    head = list(prefix(form))
    head[0] = curl
    if config is not None:
        head[CONFIG_INDEX] = config
    body = dict(BODIES[form])
    for name, value in values.items():
        if VALUE_KEYS.get(name) not in body or body[VALUE_KEYS[name]] != name:
            raise KeyError(name)
        body[VALUE_KEYS[name]] = value
    argument = canonical(body)
    tail = list(TAILS[form])
    if form == "READ_FILE":
        tail[3] = ARG_HEADER + argument
    elif form == "SAVE_FILE":
        tail[1] = ARG_HEADER + argument
        tail[5] = text
    else:
        tail[3] = argument
    return (*head, *tail)


MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
PAGE_SIZE = 25
MAX_WORDS = 100
MAX_NAME = 100
MAX_TEXT_BYTES = 4000
TEXT_EXTENSIONS = (".txt", ".md", ".csv", ".json")
SAVE_EXTENSIONS = (".txt", ".md")
# The folders that CURL is never under, in the order the documents list them; the top-level
# folders whose name starts with a dot follow them.
CURL_REFUSED_FOLDERS = (
    "/tmp", "/private", "/var", "/dev", "/proc", "/mnt", "/Volumes", "/System/Volumes",
    "/Network", "/net", "/media", "/run/media", "/run/lock", "/run/shm", "/Users/Shared",
    "/Library/Caches", "/Library/AppStore",
)

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default shell
# on macOS, reads an unquoted word that starts with `=` as a command lookup, and in an interactive
# terminal it reads `!` as a history reference.
CONFIG_HOME = "~/.config/brane-dropbox"
READ_FILE_NAME = "read.curl"
UPLOAD_FILE_NAME = "upload.curl"
READ_ACCOUNT = "dropbox-read"
UPLOAD_ACCOUNT = "dropbox-upload"
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 60 --max-filesize 700000 -K {CONFIG_HOME}/{READ_FILE_NAME} "
    f"-H '{JSON_TYPE}' --data-raw '{canonical({'path': '', 'limit': 25})}' "
    f"{ROUTES['LIST_FOLDER']}"
)
CURL_CHECK_LINE = 'ls -lL "$(command -v curl)"'
FOLDER_CHECK_LINE = f"ls -ld ~/.config {CONFIG_HOME} {CONFIG_HOME}/{READ_FILE_NAME}"
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# The characters an access token may hold, spelled out one by one: the b64token of RFC 6750,
# which an Authorization header carries. In a UTF-8 locale, macOS's bash 3.2 lets a range such as
# A-Z match accented and full-width letters too.
TOKEN_CHARACTERS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._~+/=-"
HEADER_FORMAT = 'header = "Authorization: Bearer %s"'
# What the last line adds to the file name when `chmod 600` fails after the write.
CHMOD_FAILED = "was written, but chmod 600 failed; remove it with: rm -f "


def token_lines(account: str, file_name: str, label: str) -> tuple[str, ...]:
    """One token file's block, in this order, inside `(` and `)`: the shell reads the whole block
    before it runs any line, so no command can take a later pasted line as its input, and runs it
    in a subshell, so the token, its variables and `umask 077` end with the block, even after
    Control-C. `set +e +x +a` turns off exiting at the first failing command, tracing and
    exporting every variable, in case the user set them: with `set -e`, a failed `token refresh`
    would end the block before its last line and close the user's shell. `unset` drops any
    DROPBOX_TOKEN or DROPBOX_FILE the terminal already had, so that no program the block starts
    gets the token in its environment. The first `rm -f` removes the old token file, so a run
    that fails leaves none and the last line's "none" is true. Ortie prints the token into a shell
    variable, never onto a command line; the `case` line and the length line clear the file name
    unless the token is at least 20 characters of the b64token characters; the second `rm -f`
    removes the file, or a link in its place, right before the write, so that the new file is a
    regular file that `umask 077` creates readable only by the user; `>|` writes it even when
    the shell's noclobber option is set; if removing or writing fails, the name is cleared, so
    the last line reports that nothing was saved; if `chmod 600` fails after the write, the last
    line says that the file was written and how to remove it."""
    target = f'{CONFIG_HOME}/"$DROPBOX_FILE"'
    return (
        "(",
        "set +e +x +a",
        "unset DROPBOX_TOKEN DROPBOX_FILE",
        f"mkdir -p -m 700 {CONFIG_HOME}",
        f"chmod 700 {CONFIG_HOME}",
        "umask 077",
        f"rm -f {CONFIG_HOME}/{file_name}",
        f"ortie -a {account} token refresh",
        f"DROPBOX_TOKEN=$(ortie -a {account} token show) && DROPBOX_FILE={file_name} || "
        "DROPBOX_FILE=",
        f'case "$DROPBOX_TOKEN" in *[^{TOKEN_CHARACTERS}]*) DROPBOX_FILE= ;; esac',
        "[ ${#DROPBOX_TOKEN} -ge 20 ] || DROPBOX_FILE=",
        f'[ -n "$DROPBOX_FILE" ] && rm -f {target} && printf \'{HEADER_FORMAT}\\n\' '
        f'"$DROPBOX_TOKEN" >| {target} || DROPBOX_FILE=',
        f'[ -z "$DROPBOX_FILE" ] || chmod 600 {target} || '
        f'DROPBOX_FILE="$DROPBOX_FILE {CHMOD_FAILED}{CONFIG_HOME}/$DROPBOX_FILE"',
        f"printf 'Dropbox {label} token file: %s\\n' "
        '"${DROPBOX_FILE:-none; nothing was saved}"',
        ")",
    )


READ_LINES = token_lines(READ_ACCOUNT, READ_FILE_NAME, "read")
UPLOAD_LINES = token_lines(UPLOAD_ACCOUNT, UPLOAD_FILE_NAME, "upload")
REMOVE_UPLOAD_LINE = f"rm -f {CONFIG_HOME}/{UPLOAD_FILE_NAME}"
SIGN_IN_LINES = tuple(
    f"ortie -a {account} {command}"
    for account in (READ_ACCOUNT, UPLOAD_ACCOUNT)
    for command in ("auth get", "token inspect")
)
REMOVE_LINES = (
    f"security delete-generic-password -s ortie -a {READ_ACCOUNT}",
    f"security delete-generic-password -s ortie -a {UPLOAD_ACCOUNT}",
    f"secret-tool clear service ortie account {READ_ACCOUNT}",
    f"secret-tool clear service ortie account {UPLOAD_ACCOUNT}",
    f"rm -f {CONFIG_HOME}/{READ_FILE_NAME} {CONFIG_HOME}/{UPLOAD_FILE_NAME}",
)
USER_TERMINAL_LINES = frozenset(
    {
        "curl --version",
        "command -v curl",
        CURL_CHECK_LINE,
        "brew install pimalaya/tap/ortie",
        "ortie --version",
        ENV_LINE,
        *SIGN_IN_LINES,
        *READ_LINES,
        *UPLOAD_LINES,
        REMOVE_UPLOAD_LINE,
        FOLDER_CHECK_LINE,
        CHECK_LINE,
        *REMOVE_LINES,
    }
)
# README.md's local install lines, from Core's plugin workspace guide; not part of the setup.
_ROOTS = ' --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"'
INSTALL_LINES = frozenset(
    f'branespace plugins {verb} {PLUGIN_ID} --home "$BRANESPACE_DEV_HOME"{roots}'
    for verb, roots in (("install", _ROOTS), ("enable", ""), ("activate", _ROOTS))
)

# The Ortie accounts of setup step 5, as tomllib reads them.
AUTHORIZE = "https://www.dropbox.com/oauth2/authorize"
TOKEN = "https://api.dropboxapi.com/oauth2/token"
REDIRECT = "http://localhost:8765/"
READ_SCOPES = ["files.metadata.read", "files.content.read"]
UPLOAD_SCOPES = ["files.metadata.read", "files.content.write"]

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
# Letters that Unicode classes as Lo but that show nothing: the Hangul fillers.
_INVISIBLE_LETTERS = frozenset({"\u115f", "\u1160", "\u3164", "\uffa0"})
# Marks that show nothing (the combining grapheme joiner, the Khmer inherent vowels, the Mongolian
# free variation selectors, the variation selectors VS1 to VS256 and the Khitan small script
# filler), and two symbols of category So that show nothing: the blank Braille pattern and the
# musical null notehead. The list is best-effort: the Agent's rule to point out every character
# that is not plain ASCII stays the backstop.
_INVISIBLE_MARKS = frozenset(
    {
        "\u034f", "\u17b4", "\u17b5", "\u2800", "\U00016fe4", "\U0001d159",
        *map(chr, range(0x180B, 0x1810)),
        *map(chr, range(0xFE00, 0xFE10)),
        *map(chr, range(0xE0100, 0xE01F0)),
    }
)
# VS16 asks for the emoji form of the character before it, so it shows only right after an emoji
# or symbol (So), as in U+2764 U+FE0F; anywhere else it shows nothing.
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
    level = heading.split(" ", 1)[0]
    end = text.find("\n" + level + " ", start + len(heading))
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
    symbol (So). The line break is a control character too: callers that allow it drop it."""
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


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, routes, hosts, schemes and argument keys outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "-H", "--data-raw", "--version",
    }
)
# Argument keys and headers the skill never sends, counted where a document names them as code.
# Reply fields that are also upload arguments, `client_modified` and `content_hash`, are left out:
# the documents name them as fields of a reply.
FORBIDDEN_KEYS = frozenset(
    {
        "recursive", "include_deleted", "shared_link", "include_media_info",
        "include_property_groups", "property_groups", "mute", "Dropbox-API-Path-Root",
        "Dropbox-API-Select-User", "Dropbox-API-Select-Admin", "Authorization",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
# `-X POST`, in READ_FILE, is the only method: it is dropped before counting, so any other `-X`
# is counted. A list of the options may break the line between `-X`, and `POST`.
_POST = re.compile(r"-X POST\b|`-X`,\s+`POST`")
# Any API route but the six of the forms; `/2/files/` alone, as in a base URL, is no route.
_ROUTE = re.compile(
    r"/2/(?!files/(?:list_folder(?:/continue)?|search_v2|get_metadata|download|upload)?"
    r"(?![a-z_/]))[a-z_]+(?:/[a-z_0-9:]+)*"
)
_SCHEME = re.compile(r"(?<![\w.+-])(?:file|ftp|gopher|dict|ldap|telnet|wss?)://|http://")
_AT_FILE = re.compile(r"(?:-H|--json|-d|--data[a-z-]*|-T|-F|-K|--variable)\s+[A-Za-z_]*@")
_KEY_SPAN = re.compile(r'`"?([A-Za-z][A-Za-z0-9_-]*)"?:?`')
# The user's own terminal commands, which are not curl options.
_TERMINAL = (
    ("command -v", "command"), ("ls -lL", "ls"), ("ls -ld", "ls"), ("rm -f", "rm"),
    ("[ -n", "["), ("mkdir -p -m", "mkdir"), ("ortie -a", "ortie"), ("security -s", "security"),
    ("set -x", "set"), ("set -a", "set"), ("set -e", "set"),
)


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, routes, schemes and argument keys outside fences.

    `command -v`, `ls -lL`, `ls -ld`, `rm -f`, `[ -n`, `mkdir -p -m`, `ortie -a`, `set -x`,
    `set -a` and `set -e` are commands the user runs in their own terminal, not curl options; the
    redirect address `http://localhost:8765/` of the user's Dropbox app is counted like any other
    http:// URL.
    """
    text = _POST.sub("POST", prose(text))
    for command, plain in _TERMINAL:
        text = text.replace(command, plain)
    counted: Counter = Counter()
    for option in _OPTION.findall(text):
        if option not in ALLOWED_OPTIONS and not _FILE_MODE.fullmatch(option):
            counted[option] += 1
    for pattern in (_ROUTE, _SCHEME):
        for match in pattern.finditer(text):
            counted[match.group(0)] += 1
    for _ in _AT_FILE.findall(text):
        counted["@file"] += 1
    for key in _KEY_SPAN.findall(text):
        if key in FORBIDDEN_KEYS:
            counted["`" + key + "`"] += 1
    return counted
