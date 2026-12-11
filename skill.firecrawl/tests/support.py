"""Shared facts and parsers for the Firecrawl skill tests.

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
SKILL_DIR = ROOT / "skills" / "firecrawl"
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

PLUGIN_ID = "ai.branespace.skill.firecrawl"
SKILL_NAME = "firecrawl"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, then fourteen fixed arguments, then CONFIG.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "CONFIG",
)
API = "https://api.firecrawl.dev/v2/"

TAILS = {
    "check credits": (API + "team/credit-usage",),
    "map": ("--json", "MAP_BODY", API + "map"),
    "search": ("--json", "SEARCH_BODY", API + "search"),
    "scrape": ("--json", "SCRAPE_BODY", API + "scrape"),
    "extract": ("--json", "EXTRACT_BODY", API + "scrape"),
    "start crawl": ("--json", "CRAWL_BODY", API + "crawl"),
    "start batch": ("--json", "BATCH_BODY", API + "batch/scrape"),
    "crawl status": (API + "crawl/JOB_ID?skip=N&limit=5",),
    "batch status": (API + "batch/scrape/JOB_ID?skip=N&limit=5",),
    "crawl errors": (API + "crawl/JOB_ID/errors",),
    "batch errors": (API + "batch/scrape/JOB_ID/errors",),
    "cancel crawl": ("-X", "DELETE", API + "crawl/JOB_ID"),
    "cancel batch": ("-X", "DELETE", API + "batch/scrape/JOB_ID"),
    "crawl activity": (API + "team/activity?endpoint=crawl&limit=20",),
    "batch activity": (API + "team/activity?endpoint=batch_scrape&limit=20",),
}
FORMS = tuple(TAILS)
# The forms that send a body: they spend credits, and an unclear outcome is never repeated.
BILLABLE = ("map", "search", "scrape", "extract", "start crawl", "start batch")

DEFAULT_SCHEMA = {
    "type": "object",
    "properties": {"title": {"type": "string"}, "summary": {"type": "string"}},
    "required": ["title", "summary"],
    "additionalProperties": False,
}
DEFAULT_PROMPT = "Extract only information supported by this page. Do not invent missing facts."
SCRAPE_OPTIONS = {
    "formats": ["markdown", "links"], "onlyMainContent": True, "maxAge": 0, "storeInCache": False,
    "timeout": 45000, "proxy": "basic", "skipTlsVerification": False, "parsers": [],
}
# The six bodies with their defaults, in the documented key order.
BODIES = {
    "MAP_BODY": {
        "url": "URL", "limit": 25, "includeSubdomains": False, "ignoreQueryParameters": True,
        "sitemap": "include", "timeout": 45000,
    },
    "SEARCH_BODY": {"query": "QUERY", "limit": 5, "sources": ["web"], "safe": True, "timeout": 45000},
    "SCRAPE_BODY": {"url": "URL", **SCRAPE_OPTIONS},
    "EXTRACT_BODY": {
        "url": "URL",
        **SCRAPE_OPTIONS,
        "formats": ["markdown", {"type": "json", "schema": DEFAULT_SCHEMA, "prompt": DEFAULT_PROMPT}],
    },
    "CRAWL_BODY": {
        "url": "URL", "limit": 5, "maxDiscoveryDepth": 1, "crawlEntireDomain": False,
        "allowExternalLinks": False, "allowSubdomains": False, "ignoreRobotsTxt": False,
        "sitemap": "skip", "ignoreQueryParameters": True, "maxConcurrency": 1, "delay": 1,
        "scrapeOptions": dict(SCRAPE_OPTIONS),
    },
    "BATCH_BODY": {"urls": ["URL"], "ignoreInvalidURLs": False, "maxConcurrency": 1, **SCRAPE_OPTIONS},
}
BODY_FORMS = {
    "MAP_BODY": "map", "SEARCH_BODY": "search", "SCRAPE_BODY": "scrape",
    "EXTRACT_BODY": "extract", "CRAWL_BODY": "start crawl", "BATCH_BODY": "start batch",
}

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup.
CONFIG_HOME = "~/.config/brane-firecrawl"
CONFIG_FILE = CONFIG_HOME + "/firecrawl.curl"
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 60 --max-filesize 700000 -K {CONFIG_FILE} {API}team/credit-usage"
)
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# What the key lines show when they wait for the key.
KEY_PROMPT = "Firecrawl API key (hidden), then Return: "
# Characters that a key never has but a shell command does: the loop empties a value with any of
# them, with a space, a tab or another control character, or with fewer than 16 characters, such as
# `fg`, and asks again. A quote or a backslash would also break the quoted header line.
REFUSED_CHARACTERS = "'\"();$|&<>\\`"
KEY_MIN_LENGTH = 16
KEY_CHECK_LINE = (
    f'FC_KEY=; while [ -z "$FC_KEY" ]; do printf \'{KEY_PROMPT}\'; '
    "read -rs FC_KEY || { FC_KEY=; break; }; printf '\\n'; "
    'case "$FC_KEY" in *[[:space:][:cntrl:]' + "".join("\\" + c for c in REFUSED_CHARACTERS)
    + "]*) FC_KEY= ;; " + "?" * KEY_MIN_LENGTH + "*) ;; *) FC_KEY= ;; esac; done"
)
# Written in one block, in this order. The parentheses make the shell read the whole pasted block
# before it runs any line, so `read -rs` waits for the key even in a shell that runs pasted lines
# one at a time (macOS's bash 3.2), and make the block a subshell, so the key and the umask end with
# it however it ends. Its first line turns off tracing and exporting and drops the name, for the
# block only. Its second turns off job control in the block and makes it ignore Control-Z: stopped
# at the prompt and resumed with `fg`, it would show the key as it is pasted, and with job control
# on, as zsh with POSIX_JOBS leaves it, zsh would refuse the trap. It also drops a DEBUG trap
# inherited from a bash with functrace or extdebug, which in bash 5.1 and 5.2 gives the terminal
# back to the user's shell after `mkdir` and `chmod`, so the block still asks but stops in
# `read -rs`, and a key pasted then goes to the user's shell. Its `ulimit -c 0` keeps the block and
# its commands from leaving a core file, which would hold the key. The key is read in a loop that
# shows its prompt and asks again after an empty line, so the Return that the user presses after
# pasting the block is harmless whether or not the shell is already running it, and after anything
# that cannot be the key, such as `fg` typed after Control-Z or a line of the block pasted a second
# time, after which the key pasted next would run as a command. `trap - TSTP` after the loop lets
# Control-Z stop the block again (under the trap, zsh hung after Control-Z during `rm`), the next
# line says that nothing was saved if the loop ended without a key, and the last line writes the
# file only when a key was entered and otherwise ends with status 0, which keeps a shell with
# errexit open; `command` skips an alias or a function named rm. The key is read without echo and
# written by the shell's own printf, so it is in no command line, no history and no other process's
# argv.
KEY_LINES = (
    "(",
    "set +x +a; unset FC_KEY",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    KEY_CHECK_LINE,
    "trap - TSTP",
    "[ -n \"$FC_KEY\" ] || printf '\\nNothing was saved.\\n'",
    '[ -z "$FC_KEY" ] || { '
    f"command rm -f {CONFIG_FILE} && "
    f"printf 'header = \"Authorization: Bearer %s\"\\n' \"$FC_KEY\" >| {CONFIG_FILE} && "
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
            f'"$BRANESPACE_CORE/.venv/bin/branespace" plugins {verb} ai.branespace.skill.firecrawl '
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


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, methods, routes, schemes and body keys outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "--json", "-X", "--version",
    }
)
# Body keys and formats the skill never sends, counted where a document names them as code.
FORBIDDEN_KEYS = frozenset(
    {
        "webhook", "headers", "actions", "profile", "includePaths", "excludePaths", "location",
        "waitFor", "zeroDataRetention", "lockdown", "enterprise", "rawHtml", "rawBase64",
        "screenshot", "summary", "images", "changeTracking", "branding", "audio", "video",
        "redactPII", "checkPromptInjection", "mobile", "highlights", "x-idempotency-key",
        "x-request-id",
    }
)
_ALLOWED_TEAM_ROUTES = frozenset({"credit-usage", "activity"})
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
_METHOD = re.compile(r"-X`?\s+`?([A-Z]+)")
_ROUTE = re.compile(
    r"/(v0|v1)/|/v2/(agent|extract|parse|monitor[\w-]*|scrape/[\w-]+/interact"
    r"|crawl/params-preview|crawl/ongoing|crawl/active)(?![\w-])"
)
_TEAM_ROUTE = re.compile(r"/v2/team/([\w-]*)")
_SCHEME = re.compile(r"(?<![\w.+-])(file|ftp|gopher|dict|ldap|telnet)://|http://api\.firecrawl")
_AT_FILE = re.compile(r"(?:-H|--json|--url-query|-d|--data[a-z-]*|-T|-F)\s+[A-Za-z_]*@")
_KEY_SPAN = re.compile(r'`"?([A-Za-z][A-Za-z0-9-]*)"?`')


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
        if method != "DELETE":
            counted["-X " + method] += 1
    for old, route in _ROUTE.findall(prose):
        counted[f"/{old}/" if old else "/v2/" + route] += 1
    for route in _TEAM_ROUTE.findall(prose):
        if route not in _ALLOWED_TEAM_ROUTES:
            counted["/v2/team/" + route] += 1
    for match in _SCHEME.finditer(prose):
        counted[match.group(0)] += 1
    for _ in _AT_FILE.findall(prose):
        counted["@file"] += 1
    for key in _KEY_SPAN.findall(prose):
        if key in FORBIDDEN_KEYS:
            counted["`" + key + "`"] += 1
    return counted
