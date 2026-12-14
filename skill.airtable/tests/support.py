"""Shared facts and parsers for the Airtable skill tests.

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
SKILL_DIR = ROOT / "skills" / "airtable"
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

PLUGIN_ID = "ai.branespace.skill.airtable"
SKILL_NAME = "airtable"
# The display name leaves the Airtable mark out (AGENTS.md, Open owner decisions).
DISPLAY_NAME = "Base Records"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, fourteen fixed arguments, then the token file. Reads name
# READ_FILE; CREATE and UPDATE name WRITE_FILE in its place; WHOAMI takes either.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "READ_FILE",
)
TOKEN_INDEX = PREFIX.index("READ_FILE")
API = "https://api.airtable.com/v0/"
# The folders that CURL is never under, in the order every document lists them, before the
# top-level folders whose name starts with a dot; policy.py refuses each of them in any case.
CURL_REFUSED_FOLDERS = (
    "/tmp", "/private", "/var", "/dev", "/proc", "/mnt", "/Volumes", "/System/Volumes",
    "/Network", "/net", "/media", "/run/media", "/run/lock", "/run/shm", "/Users/Shared",
    "/Library/Caches", "/Library/AppStore",
)

# Each form's route after API. Reads are GETs; the writes send one body.
ROUTES = {
    "WHOAMI": "meta/whoami",
    "BASES": "meta/bases",
    "SCHEMA": "meta/bases/BASE_ID/tables",
    "RECORDS": "BASE_ID/TABLE_ID?pageSize=25&returnFieldsByFieldId=true",
    "RECORD": "BASE_ID/TABLE_ID/RECORD_ID?returnFieldsByFieldId=true",
    "CREATE": "BASE_ID/TABLE_ID",
    "UPDATE": "BASE_ID/TABLE_ID/RECORD_ID",
}
FORMS = tuple(ROUTES)
# The forms that change Airtable: an unclear outcome is never repeated.
WRITES = ("CREATE", "UPDATE")
READS = tuple(form for form in FORMS if form not in WRITES)
# The token file each form names: READ_FILE, WRITE_FILE or either.
TOKEN_FILES = {
    "WHOAMI": ("READ_FILE", "WRITE_FILE"),
    "BASES": ("READ_FILE",),
    "SCHEMA": ("READ_FILE",),
    "RECORDS": ("READ_FILE",),
    "RECORD": ("READ_FILE",),
    "CREATE": ("WRITE_FILE",),
    "UPDATE": ("WRITE_FILE",),
}
# The `--url-query` values each read may send, in this order, each optional; the names are
# written as curl sends them (`fields%5B%5D` is `fields[]` percent-encoded).
QUERIES = {
    "BASES": ("offset=OFFSET",),
    "RECORDS": (
        "view=VIEW_ID", "filterByFormula=FORMULA", "fields%5B%5D=FIELD_ID", "offset=OFFSET",
    ),
}
QUERY_NAMES = ("view", "filterByFormula", "fields%5B%5D", "offset")
MAX_FIELD_QUERIES = 20
PAGE_SIZE = 25
MAX_PAGES = 4


def _tail(form: str) -> tuple[str, ...]:
    """The tail as SKILL.md's Allowed requests shows it, with every optional query pair."""
    if form == "CREATE":
        return ("--json", "FIELDS_BODY", API + ROUTES[form])
    if form == "UPDATE":
        return ("-X", "PATCH", "--json", "FIELDS_BODY", API + ROUTES[form])
    pairs = [item for value in QUERIES.get(form, ()) for item in ("--url-query", value)]
    return (*pairs, API + ROUTES[form])


TAILS = {form: _tail(form) for form in FORMS}

# Every ID in the Airtable documentation's examples: three lower-case letters and 14 ASCII
# letters and digits (not a stated rule).
ID_PREFIXES = {
    "BASE_ID": "app", "TABLE_ID": "tbl", "VIEW_ID": "viw", "FIELD_ID": "fld", "RECORD_ID": "rec",
}
ID_TAIL = "[A-Za-z0-9]{14}"
USER_ID = "usr" + ID_TAIL
OFFSET = "[A-Za-z0-9/]{1,100}"

# Filter formulas (SKILL.md, Query values).
FUNCTIONS = (
    "AND", "OR", "NOT", "FIND", "SEARCH", "LOWER", "LEN", "BLANK", "IS_BEFORE", "IS_AFTER",
    "IS_SAME", "DATETIME_PARSE", "ARRAYJOIN", "RECORD_ID", "TRUE", "FALSE",
)
OPERATORS = ("=", "!=", "<", ">", "<=", ">=", "&")
MAX_FORMULA = 1000
MAX_LITERAL = 200
# Characters a string literal never holds, besides control and invisible characters: the
# quote that would end it, the backslash whose escaping is undocumented, the braces of field
# references, and the typographic double quotes.
LITERAL_FORBIDDEN = frozenset('"\\{}\u201c\u201d\u201e\u201f\u2033\uff02')

# The body of both writes, with its placeholders (SKILL.md, Request bodies).
FIELDS_BODY = {"fields": {"FIELD_ID": "VALUE"}, "returnFieldsByFieldId": True}
BODY_KEYS = ("fields", "returnFieldsByFieldId")
MAX_BODY_FIELDS = 10
MAX_LINE = 200
MAX_LONG_TEXT = 2000
MAX_CHOICES = 20
MAX_DIGITS = 15

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default shell
# on macOS, reads an unquoted word that starts with `=` as a command lookup and an unquoted `?` as
# a file pattern, and in an interactive terminal it reads `!` as a history reference.
TOKEN_HOME = "~/.config/brane-airtable"
READ_TOKEN_FILE = TOKEN_HOME + "/read.curl"
WRITE_TOKEN_FILE = TOKEN_HOME + "/write.curl"
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 60 --max-filesize 700000 -K {READ_TOKEN_FILE} '{API}{ROUTES['WHOAMI']}'"
)
CURL_CHECK_LINE = 'ls -lL "$(command -v curl)"'
FOLDER_CHECK_LINE = f"ls -ld ~/.config {TOKEN_HOME} {READ_TOKEN_FILE}"
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# The header line a token file holds, as printf writes it.
HEADER_FORMAT = 'header = "Authorization: Bearer %s"'
# The characters a bearer token may hold (RFC 6750 b64token), spelled out one by one: in a UTF-8
# locale, macOS's bash 3.2 lets a range such as A-Z match accented and full-width letters too.
# `-` comes last so that it stands for itself.
TOKEN_CHARACTERS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz._~+/=-"
REPORT_PREFIX = "Airtable token file: "


def token_lines(account: str, name: str) -> tuple[str, ...]:
    """One token-file block, in this order, inside `(` and `)`: the shell reads the whole block
    before it runs any line and runs it in a subshell, so its variables and `umask 077` end with
    it however it ends, Control-C included, where zsh would skip the rest of a brace group and
    its `unset`. `set +e +x +a` keeps the user's shell options from ending the block at the
    first failing command, before its report, and closing the shell (`set -e`), or from printing
    (tracing) or exporting (allexport) the token, and `unset` drops a variable of the same name
    that the shell exports. Right after `umask 077`, `rm -f` removes the old token file, so a run
    that fails leaves none and the report's "none" is true. The token passes only through the
    shell's own variables and printf, so it is in no other process's argv or environment, no
    history and nothing printed. Before writing, `rm -f` again removes an old file, or a link in
    its place, so that the new file is a regular file that `umask 077` creates readable only by
    the user, which the shell's noclobber option allows; had something put a file there again in
    between, noclobber would make the write fail instead. If Ortie, the check, removing, writing
    or `chmod` fails, the name is cleared, so the report says that nothing was saved."""
    return (
        "(",
        "set +e +x +a",
        "unset AIRTABLE_TOKEN AIRTABLE_FILE",
        f"mkdir -p -m 700 {TOKEN_HOME}",
        f"chmod 700 {TOKEN_HOME}",
        "umask 077",
        f"rm -f {TOKEN_HOME}/{name}",
        f"AIRTABLE_FILE={name}; AIRTABLE_TOKEN=",
        f"ortie -a {account} token refresh && "
        f"AIRTABLE_TOKEN=$(ortie -a {account} token show) || AIRTABLE_FILE=",
        f'case "$AIRTABLE_TOKEN" in *[^{TOKEN_CHARACTERS}]*) AIRTABLE_FILE= ;; esac',
        "[ ${#AIRTABLE_TOKEN} -ge 20 ] || AIRTABLE_FILE=",
        f'[ -n "$AIRTABLE_FILE" ] && rm -f {TOKEN_HOME}/"$AIRTABLE_FILE" && printf \''
        + HEADER_FORMAT
        + '\\n\' "$AIRTABLE_TOKEN" > '
        f'{TOKEN_HOME}/"$AIRTABLE_FILE" && chmod 600 {TOKEN_HOME}/"$AIRTABLE_FILE" '
        "|| AIRTABLE_FILE=",
        f"printf '{REPORT_PREFIX}%s\\n' \"${{AIRTABLE_FILE:-none; nothing was saved}}\"",
        ")",
    )


READ_TOKEN_LINES = token_lines("airtable-read", "read.curl")
WRITE_TOKEN_LINES = token_lines("airtable-write", "write.curl")
ORTIE_LINES = (
    "brew install pimalaya/tap/ortie",
    "ortie --version",
    "ortie -a airtable-read auth get",
    "ortie -a airtable-read token inspect",
    "ortie -a airtable-write auth get",
    "ortie -a airtable-write token inspect",
)
REMOVE_WRITE_LINE = f"rm -f {WRITE_TOKEN_FILE}"
REMOVAL_LINES = (
    "security delete-generic-password -s ortie -a airtable-read",
    "security delete-generic-password -s ortie -a airtable-write",
    "secret-tool clear service ortie account airtable-read",
    "secret-tool clear service ortie account airtable-write",
    f"rm -f {READ_TOKEN_FILE} {WRITE_TOKEN_FILE}",
)
USER_TERMINAL_LINES = frozenset(
    {
        "curl --version",
        "command -v curl",
        CURL_CHECK_LINE,
        ENV_LINE,
        *ORTIE_LINES,
        *READ_TOKEN_LINES,
        *WRITE_TOKEN_LINES,
        REMOVE_WRITE_LINE,
        FOLDER_CHECK_LINE,
        CHECK_LINE,
        *REMOVAL_LINES,
    }
)
# The redirect address registered at Airtable and configured in Ortie (setup steps 4 and 5).
REDIRECT = "http://127.0.0.1:8766/callback"
AUTHORIZE = "https://airtable.com/oauth2/v1/authorize"
TOKEN_ENDPOINT = "https://airtable.com/oauth2/v1/token"
READ_SCOPES = ["data.records:read", "schema.bases:read"]
WRITE_SCOPES = ["data.records:write"]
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


def compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def body(fields: dict) -> str:
    """A write's body for the given fields, as SKILL.md writes it."""
    return compact({"fields": fields, "returnFieldsByFieldId": True})


def url(form: str, **values: str) -> str:
    """The URL of one form, with the given values replacing its placeholders."""
    route = ROUTES[form]
    for name, value in values.items():
        if name not in route:
            raise KeyError(name)
        route = route.replace(name, value)
    return API + route


def request(form: str, *, token: str | None = None, curl: str = "CURL",
            queries: tuple[str, ...] = (), payload: str | None = None,
            **values: str) -> tuple[str, ...]:
    """A whole argument list for one form; a write takes the placeholder body by default."""
    file = token if token is not None else TOKEN_FILES[form][0]
    head = (curl, *PREFIX[1:TOKEN_INDEX], file)
    target = url(form, **values)
    if form in WRITES:
        if queries:
            raise ValueError("a write takes no query")
        text = "FIELDS_BODY" if payload is None else payload
        method = ("-X", "PATCH") if form == "UPDATE" else ()
        return (*head, *method, "--json", text, target)
    if payload is not None:
        raise ValueError(f"{form} takes no body")
    pairs = [item for value in queries for item in ("--url-query", value)]
    return (*head, *pairs, target)


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, routes, hosts and queries outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "--json", "--url-query", "--version",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
# `-X PATCH`, in UPDATE, is the only method option; any other `-X` is counted. A list of the
# options may break the line between `-X`, and `PATCH`.
_PATCH = re.compile(r"-X PATCH\b|`-X`,\s+`PATCH`")
# Routes of the Airtable Web API that the forms never use, written as code or as a path, and
# Airtable hosts other than the API.
_ROUTE = re.compile(
    r"(?<![\w-])(?:meta/workspaces|meta/enterpriseAccounts|/webhooks|listRecords"
    r"|uploadAttachment|/comments|/collaborators)(?![\w-])|`(?:webhooks|comments|sync)`"
)
_HOST = re.compile(r"(?<![\w.-])(?:content\.airtable\.com|airtable\.com/v0)(?![\w-])")
_SCHEME = re.compile(r"(?<![\w.+-])(?:file|ftp|gopher|dict|ldap|telnet|wss?)://|http://(?!127\.)")
# Query keys and body keys that the forms never send, counted where a document names them as
# code, and `api_key=` anywhere.
_QUERY = re.compile(
    r"(?<![\w.])api_key=|`(?:cellFormat|timeZone|userLocale|sort|maxRecords|recordMetadata"
    r"|include|typecast|performUpsert|fieldsToMergeOn|records)`"
)
_AT_FILE = re.compile(
    r"(?:-H|--json|-d|--data[a-z-]*|-T|-F|-K|--variable|--url-query)\s+[A-Za-z_%0-9]*@"
)
# User terminal commands whose options are not curl's.
_TERMINAL = (
    ("command -v", "command"), ("ls -lL", "ls"), ("ls -ld", "ls"), ("rm -f", "rm"),
    ("[ -n", "["), ("mkdir -p -m", "mkdir"), ("grep -oiE", "grep"), ("ortie -a", "ortie"),
    ("[ ${#AIRTABLE_TOKEN} -ge", "["), ("set -e", "set"),
)


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, routes, hosts, queries and schemes outside fences."""
    text = _PATCH.sub("PATCH", prose(text))
    for command, plain in _TERMINAL:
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
