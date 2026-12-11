"""Shared facts and parsers for the DuckDB skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed commands
has to change this file, the documents and AGENTS.md together.

Non-ASCII characters are built with chr(), so that this file stays printable ASCII.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "duckdb"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"
DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)

PLUGIN_ID = "ai.branespace.skill.duckdb"
SKILL_NAME = "duckdb"
DISPLAY_NAME = "DuckDB (local data files)"
PLUGIN_VERSION = "0.1.0"
DUCKDB_VERSION = "2.0.1"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# Core's computer execution limits under ADR-122 (resource_primitives.py) and the default
# computer allowance of a Run (computer_delegation_policy.py).
MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_TOTAL_ARGUMENT_BYTES = 65_536
MAX_STREAM_BYTES = 786_432
DEADLINE_SECONDS = 120
DEFAULT_ALLOWANCE = 16

LS = "/bin/ls"
LIST_OPTION = "-ln"
MAX_LIST_PATHS = 4
MAX_FILES = 8
MAX_LIMIT = 1_000_000
MAX_QUERY_BYTES = 8000

# The fixed arguments of "query", in their order; commands.md explains each one. The settings
# come first, the loads in the middle, and the lock and safe mode right before QUERY.
SETTINGS = (
    "SET temp_directory=''; SET autoinstall_known_extensions=false; "
    "SET autoload_known_extensions=false; SET memory_limit='4GB'; SET max_execution_time=60000;"
)
MAXROWS = ".maxrows 40"
MAXWIDTH = ".maxwidth 200"
HIGHLIGHT = ".highlight off"
LOCK = "SET enable_external_access=false; SET disabled_filesystems='LocalFileSystem';"
SAFE_MODE = ".safe_mode"
QUERY_HEAD = ("-no-init", "-no-agent", "-bail", "-cmd", SETTINGS, "-cmd", MAXROWS, "-cmd", MAXWIDTH,
              "-cmd", HIGHLIGHT)
QUERY_TAIL = ("-cmd", LOCK, "-cmd", SAFE_MODE, "-c")
LOAD_PLACEHOLDER = "CREATE TABLE TABLE_NAME AS SELECT * FROM READER('FILE');"
VERSION_ARGUMENTS = ("-no-init", "-version")

# The forms of SKILL.md's Allowed commands, as arguments after /usr/bin/env.
FORMS = {
    "check version": ("DUCKDB", *VERSION_ARGUMENTS),
    "list": (LS, LIST_OPTION, "FOLDER"),
    "query": ("DUCKDB", *QUERY_HEAD, "-cmd", LOAD_PLACEHOLDER, *QUERY_TAIL, "QUERY"),
}

# The reader for each file name ending, and whether its .gz version uses the same reader.
READERS = {
    "read_csv": ((".csv", ".tsv", ".txt"), True),
    "read_parquet": ((".parquet",), False),
    "read_json": ((".json", ".jsonl", ".ndjson"), True),
}
# Words a table name must not be: DuckDB's reserved keywords and the ones that cannot name a table
# without quotes (its parser follows PostgreSQL's keyword classes).
SQL_KEYWORDS = frozenset(
    (
        "all", "analyse", "analyze", "and", "any", "array", "as", "asc", "asymmetric", "both", "case",
        "cast", "check", "collate", "column", "constraint", "create", "default", "deferrable", "desc",
        "describe", "distinct", "do", "else", "end", "except", "false", "fetch", "for", "foreign",
        "from", "grant", "group", "having", "in", "initially", "intersect", "into", "lateral",
        "leading", "limit", "not", "null", "offset", "on", "only", "or", "order", "pivot",
        "pivot_longer", "pivot_wider", "placing", "primary", "qualify", "references", "returning",
        "select", "show", "some", "summarize", "symmetric", "table", "then", "to", "trailing", "true",
        "union", "unique", "unpivot", "using", "variadic", "when", "where", "window", "with", "anti",
        "asof", "authorization", "binary", "collation", "concurrently", "cross", "freeze", "full",
        "glob", "ilike", "inner", "is", "isnull", "join", "left", "like", "map", "natural", "notnull",
        "outer", "overlaps", "positional", "right", "semi", "similar", "struct", "tablesample",
        "try_cast", "verbose",
    )
)

# Folders that other accounts or removable disks can fill, in any case, since macOS file systems
# usually ignore it, as in the curl skills, plus Linux's /mnt, /proc and /sys. macOS's
# /System/Volumes also reaches /private and /Users/Shared through its Data volume, every account
# can write to its /Library/Caches and /Library/AppStore, and its top-level dot folders such as
# /.vol lead into any folder. Network shares, which other computers fill, are mounted under
# /Network on macOS, under /net where an automounter is set up for it, and under
# /run/user/<uid>/gvfs by Linux's GVFS.
SHARED_FOLDERS = (
    "/tmp", "/private", "/var", "/dev", "/Volumes", "/System/Volumes", "/Network", "/net",
    "/media", "/run/media", "/run/user", "/run/lock", "/run/shm", "/Users/Shared",
    "/Library/Caches", "/Library/AppStore", "/mnt", "/proc", "/sys",
)
_SHARED_FOLDER = re.compile(
    r"/(?:\.[^/]*|"
    + "|".join(re.escape(folder[1:].lower()) for folder in SHARED_FOLDERS)
    + r")(?:/|\Z)",
    re.IGNORECASE,
)
SHARED = "other accounts, removable disks or other computers"

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_PROGRAM = re.compile(r"/(?:[A-Za-z0-9._-]+/)*duckdb")
_LOAD = re.compile(
    r"CREATE TABLE ([a-z][a-z0-9_]{0,31}) AS SELECT \* FROM (read_csv|read_parquet|read_json)"
    r"\('([^']*)'\)(?: LIMIT ([0-9]+))?;"
)
# Characters DuckDB reads as patterns or that would end the path's SQL string: a path never holds
# them, so a load reads exactly one file and stays one statement.
PATH_FORBIDDEN = ("'", '"', "\\", "*", "?", "[", "]", "{", "}")
# Control (line breaks and tabs included), format, private-use, surrogate, unassigned and line or
# paragraph separator characters: the approval dialog does not reveal them.
_HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp"})
# Quotation marks of any kind: Unicode's Quotation_Mark characters and look-alikes such as primes,
# the ditto mark and the ornamental quotes. The approval dialog shows each argument in double
# quotes, one space apart, and shows these marks without a backslash, apart from the ASCII `"`,
# so two of them with only spaces between them can look like the end of one argument and the
# start of another.
QUOTE_MARKS = frozenset(
    chr(code)
    for code in (
        0x22, 0x27, 0xAB, 0xBB, 0x2018, 0x2019, 0x201A, 0x201B, 0x201C, 0x201D, 0x201E, 0x201F,
        0x2039, 0x203A, 0x2E42, 0x300C, 0x300D, 0x300E, 0x300F, 0x301D, 0x301E, 0x301F, 0xFE41,
        0xFE42, 0xFE43, 0xFE44, 0xFF02, 0xFF07, 0xFF62, 0xFF63, 0x02BA, 0x02BC, 0x02DD, 0x02EE,
        0x05F3, 0x05F4, 0x2032, 0x2033, 0x2035, 0x2036, 0x3003, 0x275B, 0x275C, 0x275D, 0x275E,
        0x1F676, 0x1F677, 0x1F678,
    )
)
# Characters that show as a gap between two quotation marks: any space, including a line or
# paragraph separator. An invisible format character neither shows nor ends the gap.
_GAP_SPACES = frozenset({"Zs", "Zl", "Zp"})

# The only lines the user runs during setup, in setup.md and README.md.
_SAMPLE = "$HOME/Data/sample.csv"
TRY_LINE = (
    "duckdb -no-init -no-agent -bail -cmd \"CREATE TABLE sample AS SELECT * FROM "
    f"read_csv('{_SAMPLE}');\" -c \"DESCRIBE sample; SELECT * FROM sample LIMIT 5\""
)
LOCK_TEST_LINE = (
    f'duckdb -no-init -no-agent -bail -cmd "{SETTINGS}" -cmd "CREATE TABLE sample AS SELECT * '
    f"FROM read_csv('{_SAMPLE}');\" -cmd \"{LOCK}\" -cmd \"{SAFE_MODE}\" -c \"COPY sample TO "
    "'$HOME/duckdb-lock-test.csv'\""
)
ARCHIVE = "duckdb-cli-osx-universal.tar.gz"
USER_TERMINAL_LINES = frozenset(
    {
        "brew install duckdb",
        "mkdir -p ~/duckdb-2.0.1",
        "cd ~/duckdb-2.0.1",
        "curl --proto =https --proto-redir =https -L --fail -O "
        f"https://install.duckdb.org/v{DUCKDB_VERSION}/{ARCHIVE}",
        f"shasum -a 256 {ARCHIVE}",
        f"tar -xzf {ARCHIVE}",
        "duckdb -no-init -version",
        TRY_LINE,
        LOCK_TEST_LINE,
        "ls -l ~/duckdb-lock-test.csv",
        "command -v duckdb",
    }
)
SETUP_ONLY_LINES = frozenset({LOCK_TEST_LINE, "ls -l ~/duckdb-lock-test.csv"})


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_languages(text: str) -> list[str]:
    """The language tag of every opening fence, in order."""
    tags, inside = [], False
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("```"):
            if not inside:
                tags.append(stripped[3:])
            inside = not inside
    if inside:
        raise AssertionError("a fenced block is not closed")
    return tags


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def sh_lines(path: Path) -> list[str]:
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    level = heading.split()[0] + " "
    end = text.find("\n" + level, start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def quote_pair(text: str) -> str | None:
    """Return the first two quotation marks with only spaces between them, or None."""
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


def _hidden_characters(value: str) -> list[str]:
    return [c for c in value if unicodedata.category(c) in _HIDDEN_CATEGORIES]


def _parts(path: str) -> list[str]:
    return path.split("/")[1:]


def _check_not_shared(value: str) -> None:
    if _SHARED_FOLDER.match(value):
        raise AssertionError(f"no path lies in a folder that {SHARED} can fill: {value!r}")


def check_program(value: str) -> None:
    """DUCKDB: the program's absolute path, or the documents' placeholder."""
    if value == "DUCKDB":
        return
    if not _PROGRAM.fullmatch(value) or {".", ".."} & set(_parts(value)):
        raise AssertionError(f"DUCKDB must be the absolute path of a program named duckdb: {value!r}")
    _check_not_shared(value)


def check_path(value: str, placeholder: str) -> None:
    """FILE or FOLDER: absolute, plain, visible, one file, outside shared and hidden folders."""
    if value == placeholder:
        return
    if not value.startswith("/") or value == "/" or value.endswith("/") or "//" in value:
        raise AssertionError(f"{placeholder} must be an absolute path without '//': {value!r}")
    if any(part.startswith(".") for part in _parts(value)):
        raise AssertionError(f"{placeholder} has no '.', '..' or hidden part: {value!r}")
    found = [character for character in PATH_FORBIDDEN if character in value]
    if found or "://" in value:
        raise AssertionError(f"{placeholder} holds {found or ['://']}: {value!r}")
    hidden = _hidden_characters(value)
    if hidden:
        raise AssertionError(f"{placeholder} holds hidden characters {hidden!r}")
    pair = quote_pair(value)
    if pair is not None:
        raise AssertionError(f"{placeholder} holds the quote pair {pair!r}")
    _check_not_shared(value)


def check_reader(reader: str, path: str) -> None:
    if path == "FILE":
        return
    endings, compressed = READERS[reader]
    name = path.rsplit("/", 1)[-1].lower()
    if compressed and name.endswith(".gz"):
        name = name[: -len(".gz")]
    if not name.endswith(endings) or name in endings:
        raise AssertionError(f"{reader} reads files ending in {endings}: {path!r}")


def check_load(load: str) -> str:
    """One load: a fixed statement around a table name, a reader, one path and a row limit."""
    if load == LOAD_PLACEHOLDER:
        return "TABLE_NAME"
    match = _LOAD.fullmatch(load)
    if match is None:
        raise AssertionError(f"a load is exactly the documented CREATE TABLE statement: {load!r}")
    name, reader, path, limit = match.groups()
    if name in SQL_KEYWORDS:
        raise AssertionError(f"TABLE_NAME is not an SQL keyword: {name!r}")
    check_path(path, "FILE")
    check_reader(reader, path)
    if limit is not None and (str(int(limit)) != limit or not 1 <= int(limit) <= MAX_LIMIT):
        raise AssertionError(f"LIMIT is a whole number from 1 to {MAX_LIMIT}: {limit!r}")
    return name


def check_query(query: str) -> None:
    """QUERY: SQL that is not a dot command, within the size, character and quote rules."""
    if query == "QUERY":
        return
    if not query.strip() or query[0] == ".":
        raise AssertionError(f"QUERY is SQL and never starts with '.': {query!r}")
    if len(query.encode("utf-8")) > MAX_QUERY_BYTES:
        raise AssertionError(f"QUERY is at most {MAX_QUERY_BYTES} bytes")
    hidden = [c for c in _hidden_characters(query) if c not in "\n\t"]
    if hidden:
        raise AssertionError(f"QUERY holds hidden characters {hidden!r}")
    marks = sorted({c for c in query if c in QUOTE_MARKS} - {"'", '"'})
    if marks:
        raise AssertionError(f"QUERY holds quotation marks other than ' and \": {marks!r}")


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the label of one documented request, or raise AssertionError."""
    arguments = tuple(arguments)
    if not 1 <= len(arguments) <= MAX_ARGUMENTS:
        raise AssertionError(f"a request has 1 to {MAX_ARGUMENTS} arguments")
    for argument in arguments:
        if not isinstance(argument, str):
            raise AssertionError(f"argument is not a string: {argument!r}")
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            raise AssertionError(f"argument over {MAX_ARGUMENT_BYTES} bytes in {arguments!r}")
    if sum(len(argument.encode("utf-8")) for argument in arguments) > MAX_TOTAL_ARGUMENT_BYTES:
        raise AssertionError(f"arguments over {MAX_TOTAL_ARGUMENT_BYTES} bytes together")
    program, rest = arguments[0], arguments[1:]
    if _ENV_ASSIGNMENT.match(program):
        raise AssertionError(f"environment assignment {program!r} in {arguments!r}")
    if program == LS:
        return _classify_list(rest)
    if program == "DUCKDB" or program.endswith("/duckdb"):
        check_program(program)
        if rest == VERSION_ARGUMENTS:
            return "check version"
        return _classify_query(rest)
    raise AssertionError(f"request does not start with DUCKDB or {LS}: {arguments!r}")


def _classify_list(rest: tuple[str, ...]) -> str:
    if rest[:1] != (LIST_OPTION,):
        raise AssertionError(f"{LS} takes exactly {LIST_OPTION} first: {rest!r}")
    paths = rest[1:]
    if not 1 <= len(paths) <= MAX_LIST_PATHS or len(set(paths)) != len(paths):
        raise AssertionError(f"{LS} lists 1 to {MAX_LIST_PATHS} different paths: {rest!r}")
    for path in paths:
        check_path(path, "FOLDER")
    return "list"


def _classify_query(rest: tuple[str, ...]) -> str:
    head, tail = len(QUERY_HEAD), len(QUERY_TAIL)
    if (
        len(rest) < head + 2 + tail + 1
        or rest[:head] != QUERY_HEAD
        or rest[-tail - 1 : -1] != QUERY_TAIL
    ):
        raise AssertionError(f"query keeps the fixed arguments around the loads: {rest!r}")
    loads = rest[head : -tail - 1]
    if len(loads) % 2 or not 1 <= len(loads) // 2 <= MAX_FILES:
        raise AssertionError(f"query loads 1 to {MAX_FILES} files: {rest!r}")
    names = []
    for flag, load in zip(loads[::2], loads[1::2], strict=True):
        if flag != "-cmd":
            raise AssertionError(f"each load is one -cmd argument: {flag!r}")
        names.append(check_load(load))
    if len(set(names)) != len(names):
        raise AssertionError(f"each file gets its own TABLE_NAME: {names!r}")
    check_query(rest[-1])
    return "query"
