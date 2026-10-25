"""Shared facts and parsers for the Supabase skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed forms has
to change this file, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "supabase"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

# Every document the tests read for command forms, fences, terminal lines and SQL.
DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)

PLUGIN_ID = "ai.branespace.skill.supabase"
SKILL_NAME = "supabase"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, then fourteen fixed arguments, then CONFIG.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "CONFIG",
)
PREFER = "Prefer: handling=strict,max-affected=1,return=representation"
BASE_URL = "https://REF.supabase.co/"
TABLE_URL = BASE_URL + "rest/v1/TABLE"
OBJECT_URL = BASE_URL + "storage/v1/object/authenticated/BUCKET/PATH"
SORT_BY = {"column": "name", "order": "asc"}
LIST_BODY = '{"prefix":"PREFIX","limit":51,"offset":0,"sortBy":{"column":"name","order":"asc"}}'

TAILS = {
    "read rows": (
        "-G", "--url-query", "select=COLUMNS", "--url-query", "order=KEY.asc", "--url-query",
        "limit=51", "--url-query", "offset=0", TABLE_URL,
    ),
    "read row": (
        "-G", "--url-query", "select=COLUMNS", "--url-query", "KEY=eq.VALUE", "--url-query",
        "limit=2", TABLE_URL,
    ),
    "list folder": (
        "-X", "POST", "--json", LIST_BODY, BASE_URL + "storage/v1/object/list/BUCKET",
    ),
    "check file": ("-I", OBJECT_URL),
    "read file": (OBJECT_URL,),
    "update row": (
        "-X", "PATCH", "-H", PREFER, "--json", "BODY", "--url-query", "select=COLUMNS",
        "--url-query", "KEY=eq.VALUE", "--url-query", "REVISION_COLUMN=eq.N", TABLE_URL,
    ),
}
UPDATE = "update row"
FORMS = tuple(TAILS)

PAGE = 50
MAX_OFFSET = 5000
MAX_FILTERS = 4
MAX_KEY_COLUMNS = 4
# Down from 8,000 on 2026-10-16, so that the review of an update's values fits in one reply:
# Branespace passes on at most 10 earlier turns within 12,000 characters.
MAX_BODY_BYTES = 3000
MAX_BODY_COLUMNS = 20
MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup.
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    "--max-time 60 --max-filesize 700000 -K ~/.config/brane-supabase/REF.curl -G "
    "--url-query select=KEY --url-query limit=1 https://REF.supabase.co/rest/v1/TABLE"
)
USER_TERMINAL_LINES = frozenset(
    {
        "curl --version",
        "command -v curl",
        "python3 --version",
        "command -v secret-tool",
        "mkdir -p -m 700 ~/.config/brane-supabase",
        "python3 ~/.config/brane-supabase/session.py sign-in REF PUBLISHABLE_KEY AGENT_EMAIL",
        "python3 ~/.config/brane-supabase/session.py refresh REF PUBLISHABLE_KEY",
        "ls -ld ~/.config/brane-supabase ~/.config/brane-supabase/REF.curl",
        CHECK_LINE,
        "security delete-generic-password -s brane-supabase -a REF",
        "secret-tool clear service brane-supabase account REF",
        "rm ~/.config/brane-supabase/REF.curl",
    }
)
# README.md's local install lines, which are not part of the skill's setup.
INSTALL_LINES = frozenset(
    {
        "export BRANESPACE_CORE=/absolute/path/to/branespace",
        "export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins",
        "export BRANESPACE_HOME=/absolute/path/to/existing-home",
        *(
            f'"$BRANESPACE_CORE/.venv/bin/branespace" plugins {verb} ai.branespace.skill.supabase '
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
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,62}")
# Query parameter names PostgREST reserves, and route words that are not tables.
_RESERVED = frozenset(
    {"select", "order", "limit", "offset", "and", "or", "not", "on_conflict", "columns", "rpc"}
)
# Schemas the Data API must never be switched to; `public` needs no header at all.
_NO_PROFILE = frozenset(
    {
        "public", "auth", "storage", "extensions", "graphql", "graphql_public", "realtime",
        "vault", "net", "pgsodium", "pgsodium_masks", "supabase_functions",
        "supabase_migrations", "cron", "pgbouncer", "pg_catalog", "information_schema",
    }
)
_CURL_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*curl")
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
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by the
# file the session routine of setup step 5 writes, named after the project's ref; never
# /Users/Shared, which every account can write to.
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-supabase/"
    r"(?P<ref>[a-z0-9]{20})\.curl"
)
# The documents' placeholders for names; a real command carries none of them.
_NAME_PLACEHOLDERS = frozenset({"TABLE", "COLUMNS", "KEY", "COLUMN", "REVISION_COLUMN"})
_URL = re.compile(r"https://(?P<ref>[a-z0-9]{20}|REF)\.supabase\.co/(?P<route>.*)", re.DOTALL)
_BUCKET = re.compile(r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,99}")
_PATH = re.compile(r"[A-Za-z0-9._~%-]+(/[A-Za-z0-9._~%-]+)*")
_PERCENT = re.compile(r"%(?![0-9A-F]{2})")
_ENCODED_SEPARATOR = re.compile(r"%2[EeFf]")
_QUERY = re.compile(r"(?P<name>[A-Za-z_][A-Za-z0-9_]{0,62})=(?P<value>.*)", re.DOTALL)
_SCHEMA_HEADERS = ("Accept-Profile: ", "Content-Profile: ")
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


def hidden_characters(text: str, *, allow_newline: bool = False) -> list[str]:
    return [
        character
        for character in text
        if not (allow_newline and character == "\n")
        and unicodedata.category(character) in _HIDDEN_CATEGORIES
    ]


# ---------------------------------------------------------------------------------------------
# The command policy


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the label of one documented request, or raise AssertionError.

    The documents' placeholders are accepted only together, never mixed with real values: CURL
    only with CONFIG, and a real command, with curl's path and the user's file, carries none.
    """
    arguments = tuple(arguments)
    if len(arguments) > MAX_ARGUMENTS:
        raise AssertionError(f"more than {MAX_ARGUMENTS} arguments")
    for argument in arguments:
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            raise AssertionError(f"argument over {MAX_ARGUMENT_BYTES} bytes in {arguments!r}")
    placeholder = _check_program(arguments)
    if arguments[1 : len(PREFIX) - 1] != PREFIX[1:-1] or len(arguments) <= len(PREFIX):
        raise AssertionError(f"request does not carry the exact fixed prefix: {arguments!r}")
    ref = _config_ref(arguments[len(PREFIX) - 1], placeholder)
    *options, url = arguments[len(PREFIX) :]
    kind, name = _route(url, ref, placeholder)
    return _classify_tail(tuple(options), kind, name, placeholder)


def _check_program(arguments: tuple[str, ...]) -> bool:
    """curl's absolute path, or the documents' placeholder; return whether it is the latter."""
    if arguments[:1] == ("CURL",):
        return True
    if arguments and _CURL_PATH.fullmatch(arguments[0]) and not _dot_parts(arguments[0]):
        if _SHARED_FOLDER.match(arguments[0]):
            raise AssertionError("curl never runs from a folder that other accounts or removable "
                                 f"disks can fill: {arguments[0]!r}")
        return False
    raise AssertionError(f"request does not start with curl's absolute path: {arguments!r}")


def _dot_parts(path: str) -> bool:
    return bool({".", ".."} & set(path.split("/")))


def _config_ref(argument: str, placeholder: bool) -> str:
    """The project ref that names the user's file, or REF for the documents' placeholder."""
    if argument == "CONFIG":
        if not placeholder:
            raise AssertionError("CONFIG is a placeholder; a real curl path needs the real file: "
                                 f"{argument!r}")
        return "REF"
    match = _CONFIG.fullmatch(argument)
    if match is None or _dot_parts(argument):
        raise AssertionError("-K takes the user's .curl file in their home folder, /Users/NAME or "
                             f"/home/NAME, then /.config/brane-supabase/REF.curl: {argument!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        raise AssertionError("CURL is a placeholder; it goes only with the placeholder CONFIG: "
                             f"{argument!r}")
    return match["ref"]


def _placeholder(value: str, name: str, placeholder: bool) -> bool:
    """Whether value is the documents' placeholder name, which a real command never carries."""
    if value != name:
        return False
    if not placeholder:
        raise AssertionError(f"a real command carries no placeholder: {name}")
    return True


def _route(url: str, ref: str, placeholder: bool) -> tuple[str, str]:
    match = _URL.fullmatch(url)
    if match is None:
        raise AssertionError(f"the last argument must be https://REF.supabase.co/...: {url!r}")
    if match["ref"] != ref:
        raise AssertionError(f"the URL names another project than CONFIG: {url!r}")
    route = match["route"]
    for forbidden in ("?", "#", "[", "]", "{", "}", " ", "//", "\\", "@"):
        if forbidden in route:
            raise AssertionError(f"route contains {forbidden!r}: {url!r}")
    if table := re.fullmatch(r"rest/v1/([^/]+)", route):
        _check_name(table[1], "TABLE", placeholder)
        return "table", table[1]
    if bucket := re.fullmatch(r"storage/v1/object/list/([^/]+)", route):
        _check_bucket(bucket[1], placeholder)
        return "list", bucket[1]
    if obj := re.fullmatch(r"storage/v1/object/authenticated/([^/]+)/(.+)", route):
        _check_bucket(obj[1], placeholder)
        _check_object_path(obj[2], placeholder)
        return "object", obj[1]
    raise AssertionError(f"route is not one of the allowed routes: {url!r}")


def _classify_tail(options: tuple[str, ...], kind: str, name: str, placeholder: bool) -> str:
    header = None
    if len(options) >= 2 and options[-2] == "-H" and options[-1].startswith(_SCHEMA_HEADERS):
        options, header = options[:-2], options[-1]
    match options:
        case ("-G", *pairs) if kind == "table":
            label = _classify_read(_queries(pairs), placeholder)
            _check_profile(header, "Accept-Profile: ", placeholder)
            return label
        case ("-X", "PATCH", "-H", prefer, "--json", body, *pairs) if kind == "table":
            if prefer != PREFER:
                raise AssertionError(f"an update carries exactly the one Prefer header: {prefer!r}")
            _check_update(body, _queries(pairs), placeholder)
            _check_profile(header, "Content-Profile: ", placeholder)
            return UPDATE
        case ("-X", "POST", "--json", body) if kind == "list" and header is None:
            _check_list_body(body, placeholder)
            return "list folder"
        case ("-I",) if kind == "object" and header is None:
            return "check file"
        case () if kind == "object" and header is None:
            return "read file"
    raise AssertionError(f"tail is not one of the allowed forms for {kind} {name!r}: {options!r}")


def _queries(pairs: list[str]) -> list[tuple[str, str]]:
    if len(pairs) % 2 or any(option != "--url-query" for option in pairs[::2]):
        raise AssertionError(f"only --url-query NAME=value pairs may follow: {pairs!r}")
    queries = []
    for value in pairs[1::2]:
        match = _QUERY.fullmatch(value)
        if match is None or not match["value"]:
            raise AssertionError(f"--url-query takes NAME=value, never @file or +raw: {value!r}")
        if hidden_characters(value):
            raise AssertionError(f"--url-query value contains hidden characters: {value!r}")
        queries.append((match["name"], match["value"]))
    return queries


def _classify_read(queries: list[tuple[str, str]], placeholder: bool) -> str:
    if not queries or queries[0][0] != "select":
        raise AssertionError(f"a read starts with select=: {queries!r}")
    _check_select(queries[0][1], placeholder)
    names = [name for name, _ in queries]
    if len(queries) >= 4 and names[1:4] == ["order", "limit", "offset"]:
        _check_order(queries[1][1], placeholder)
        if queries[2][1] != "51":
            raise AssertionError(f"a page asks for limit=51: {queries!r}")
        _check_offset(queries[3][1], placeholder)
        filters = queries[4:]
        if len(filters) > MAX_FILTERS:
            raise AssertionError(f"at most {MAX_FILTERS} filters: {queries!r}")
        _check_filters(filters, placeholder)
        return "read rows"
    if queries[-1] == ("limit", "2") and 1 <= len(queries) - 2 <= MAX_KEY_COLUMNS:
        _check_filters(queries[1:-1], placeholder)
        return "read row"
    raise AssertionError(f"query is not one of the read forms: {queries!r}")


def _check_name(value: str, what: str, placeholder: bool) -> None:
    if not _IDENT.fullmatch(value) or value in _RESERVED:
        raise AssertionError(f"{what} must be a plain identifier: {value!r}")
    if value in _NAME_PLACEHOLDERS:
        _placeholder(value, value, placeholder)


def _check_select(value: str, placeholder: bool) -> None:
    columns = value.split(",")
    for column in columns:
        _check_name(column, "a selected column", placeholder)
    if len(columns) != len(set(columns)):
        raise AssertionError(f"select= repeats a column: {value!r}")


def _check_order(value: str, placeholder: bool) -> None:
    parts = value.split(",")
    for part in parts:
        column, dot, direction = part.partition(".")
        if dot != "." or direction != "asc":
            raise AssertionError(f"order= is the key columns, each .asc: {value!r}")
        _check_name(column, "an order column", placeholder)
    if len(parts) != len(set(parts)) or len(parts) > MAX_KEY_COLUMNS:
        raise AssertionError(f"order= names each key column once: {value!r}")


def _check_offset(value: str, placeholder: bool) -> None:
    if _placeholder(value, "OFFSET", placeholder):
        return
    if not re.fullmatch(r"0|[1-9][0-9]*", value) or int(value) % PAGE or int(value) > MAX_OFFSET:
        raise AssertionError(f"offset is a multiple of {PAGE} up to {MAX_OFFSET}: {value!r}")


def _check_filters(filters: list[tuple[str, str]], placeholder: bool) -> None:
    columns = [name for name, _ in filters]
    if len(columns) != len(set(columns)):
        raise AssertionError(f"each filter names a different column: {filters!r}")
    for name, value in filters:
        _check_name(name, "a filter column", placeholder)
        if not value.startswith("eq.") or value == "eq.":
            raise AssertionError(f"filters use only eq. with a value: {name}={value}")
        _placeholder(value.removeprefix("eq."), "VALUE", placeholder)


def _check_profile(header: str | None, expected: str, placeholder: bool) -> None:
    if header is None:
        return
    schema = header.removeprefix(expected)
    if schema == header:
        raise AssertionError(f"wrong schema header for this form: {header!r}")
    if not _placeholder(schema, "SCHEMA", placeholder) and (
        not _IDENT.fullmatch(schema) or schema in _NO_PROFILE
    ):
        raise AssertionError(f"the schema header names an allowlisted non-public schema: {header!r}")


def _check_bucket(value: str, placeholder: bool) -> None:
    if not _placeholder(value, "BUCKET", placeholder) and not _BUCKET.fullmatch(value):
        raise AssertionError(f"BUCKET is a plain bucket name: {value!r}")


def _check_object_path(value: str, placeholder: bool) -> None:
    if _placeholder(value, "PATH", placeholder):
        return
    if not _PATH.fullmatch(value) or _PERCENT.search(value) or _ENCODED_SEPARATOR.search(value):
        raise AssertionError(f"PATH is percent-encoded parts joined by '/': {value!r}")
    if any(part in {".", ".."} for part in value.split("/")):
        raise AssertionError(f"PATH must not contain '.' or '..' parts: {value!r}")


def _check_prefix(value: str, placeholder: bool) -> None:
    """A folder of the list body. Its quotes come only from the body's fixed shape: a quote or
    a backslash inside it could make text look like the body's other keys in the approval
    dialog, such as a second limit."""
    if value == "" or _placeholder(value, "PREFIX", placeholder):
        return
    parts = value.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise AssertionError(f"PREFIX has no empty, '.' or '..' part and no outer '/': {value!r}")
    if '"' in value or "\\" in value or hidden_characters(value):
        raise AssertionError(f"PREFIX has no quote, backslash or hidden character: {value!r}")


def _strict_json(text: str) -> object:
    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
        keys = [key for key, _ in pairs]
        if len(keys) != len(set(keys)):
            raise AssertionError(f"JSON repeats a key: {text!r}")
        return dict(pairs)

    try:
        return json.loads(text, object_pairs_hook=reject_duplicates)
    except ValueError as error:
        raise AssertionError(f"not JSON: {text!r}") from error


def _compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _check_list_body(body: str, placeholder: bool) -> None:
    if not body.startswith("{"):
        raise AssertionError(f"--json takes literal JSON starting with {{: {body!r}")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict) or list(parsed) != ["prefix", "limit", "offset", "sortBy"]:
        raise AssertionError(f"the list body is prefix, limit, offset and sortBy: {body!r}")
    if not isinstance(parsed["prefix"], str) or parsed["limit"] != 51 or parsed["sortBy"] != SORT_BY:
        raise AssertionError(f"the list body asks for 51 entries sorted by name: {body!r}")
    offset = parsed["offset"]
    if type(offset) is not int or offset < 0 or offset % PAGE or offset > MAX_OFFSET:
        raise AssertionError(f"offset is a multiple of {PAGE} up to {MAX_OFFSET}: {body!r}")
    _check_prefix(parsed["prefix"], placeholder)
    if body != _compact(parsed):
        raise AssertionError(f"the list body is compact JSON: {body!r}")


def _check_update(body: str, queries: list[tuple[str, str]], placeholder: bool) -> None:
    if not queries or queries[0][0] != "select":
        raise AssertionError(f"an update returns select=COLUMNS: {queries!r}")
    _check_select(queries[0][1], placeholder)
    filters = queries[1:]
    if not 2 <= len(filters) <= MAX_KEY_COLUMNS + 1:
        raise AssertionError(f"an update filters on every key column and the revision: {queries!r}")
    _check_filters(filters, placeholder)
    revision = filters[-1][1].removeprefix("eq.")
    if not _placeholder(revision, "N", placeholder) and not re.fullmatch(
        r"[1-9][0-9]{0,18}", revision
    ):
        raise AssertionError(f"the last filter is the revision, a positive integer: {filters!r}")
    _check_body(body, {name for name, _ in filters}, placeholder)


def _check_body(body: str, filtered: set[str], placeholder: bool) -> None:
    if _placeholder(body, "BODY", placeholder):
        return
    if not body.startswith("{"):
        raise AssertionError(f"--json takes literal JSON starting with {{: {body!r}")
    if len(body.encode("utf-8")) > MAX_BODY_BYTES:
        raise AssertionError(f"body over {MAX_BODY_BYTES} bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict) or not 1 <= len(parsed) <= MAX_BODY_COLUMNS:
        raise AssertionError(f"BODY is an object with 1 to {MAX_BODY_COLUMNS} columns: {body!r}")
    for column in parsed:
        _check_name(column, "an edited column", placeholder)
    if set(parsed) & filtered:
        raise AssertionError(f"BODY never changes a key or the revision column: {body!r}")
    _check_values(parsed)
    if body != _compact(parsed):
        raise AssertionError(f"BODY is compact JSON: {body!r}")


def _check_values(value: object) -> None:
    """Every key and value of BODY, at any depth, so also inside a json or jsonb value."""
    if isinstance(value, float):
        raise AssertionError(f"BODY holds no floating-point numbers: {value!r}")
    if isinstance(value, str):
        check_text(value)
    if isinstance(value, dict):
        for key, item in value.items():
            check_text(key)
            _check_values(item)
    if isinstance(value, list):
        for item in value:
            _check_values(item)


def check_text(text: str) -> None:
    """A string in BODY: visible characters and line breaks only, no ASCII double quote, so that
    every quote in BODY starts or ends one of its own keys or strings and no text can look like
    other columns and values in the approval dialog, and no three spaces or three line breaks in
    a row, which could push the rest of a value out of the review's fenced blocks, since those do
    not wrap."""
    if hidden_characters(text, allow_newline=True):
        raise AssertionError(f"BODY text contains hidden characters: {text!r}")
    if '"' in text:
        raise AssertionError(f"BODY text holds no ASCII double quote: {text!r}")
    if "   " in text or "\n\n\n" in text:
        raise AssertionError("BODY text holds three spaces or three line breaks in a row: "
                             f"{text!r}")


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, methods, routes and schemes outside fenced blocks

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "-G", "--url-query", "-X", "-H", "--json", "-I",
        "--version",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
_METHOD = re.compile(r"-X`?\s+`?([A-Z]+)")
_ROUTE = re.compile(
    r"/(auth/v1|rest/v1/rpc|graphql/v1|realtime/v1|functions/v1|storage/v1/bucket"
    r"|storage/v1/object/public|storage/v1/object/sign|admin)(?![\w-])"
)
_SCHEME = re.compile(r"(?<![\w.+-])(file|http)://")
_AT_FILE = re.compile(r"(?:-H|--json|--url-query|-d|--data[a-z-]*|-T|-F)\s+[A-Za-z_]*@")


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, methods, routes, schemes and @file forms outside fences.

    `command -v` is the shell's lookup the user runs in their own terminal, not curl's `-v`.
    """
    prose = _FENCE.sub("", text).replace("command -v", "command")
    counted: Counter = Counter()
    for option in _OPTION.findall(prose):
        if option not in ALLOWED_OPTIONS and not _FILE_MODE.fullmatch(option):
            counted[option] += 1
    for method in _METHOD.findall(prose):
        if method not in {"POST", "PATCH"}:
            counted["-X " + method] += 1
    for route in _ROUTE.findall(prose):
        counted["/" + route] += 1
    for scheme in _SCHEME.findall(prose):
        counted[scheme + "://"] += 1
    for _ in _AT_FILE.findall(prose):
        counted["@file"] += 1
    return counted
