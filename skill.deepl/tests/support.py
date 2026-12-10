"""Shared facts and parsers for the DeepL skill tests.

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
SKILL_DIR = ROOT / "skills" / "deepl"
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

PLUGIN_ID = "ai.branespace.skill.deepl"
SKILL_NAME = "deepl"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, then fourteen fixed arguments, then CONFIG.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "CONFIG",
)
# The key file's name decides the host: the user's setup writes a key that ends in ":fx" only
# to free.curl and any other key only to pro.curl.
HOSTS = {"free.curl": "https://api-free.deepl.com/", "pro.curl": "https://api.deepl.com/"}
ROUTES = {
    "check usage": ("v2/usage",),
    "list languages": ("v3/languages?resource=translate_text",),
    "translate": ("--json", "TRANSLATE_BODY", "v2/translate"),
}
FORMS = tuple(ROUTES)
TAILS = {
    key_file: {name: (*route[:-1], host + route[-1]) for name, route in ROUTES.items()}
    for key_file, host in HOSTS.items()
}
# The documented body with its placeholders, in the documented key order.
TRANSLATE_BODY = {"text": ["TEXT"], "target_lang": "TARGET", "show_billed_characters": True}
BODY_KEYS = ("text", "source_lang", "target_lang", "formality", "show_billed_characters")
FORMALITY = ("prefer_more", "prefer_less")
MAX_TEXTS = 10
MAX_CHARACTERS = 2000

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup, and in an
# interactive terminal it reads `!` as a history reference, so the lines hold none.
CONFIG_HOME = "~/.config/brane-deepl"
CHECK_LINES = {
    key_file: (
        "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
        f"--max-time 60 --max-filesize 700000 -K {CONFIG_HOME}/{key_file} {host}v2/usage"
    )
    for key_file, host in HOSTS.items()
}
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# Written in one block, in this order: the key is read without echo, routed by its suffix and
# written by the shell's own printf, so it is in no command line, no history and no other
# process's argv, and a free key can only reach free.curl. `rm -f` first removes an old key file,
# or a link in its place, so the key is never written through a link; `>|` writes even when the
# shell's noclobber option is set; and a failed removal, write or chmod clears the name, so the
# last line reports that no key was saved. The parentheses make the shell read the whole pasted block
# before `read -rs` runs; without them a shell that runs pasted lines one at a time (bash 3.2, or
# any shell without bracketed paste) gives `read` the next pasted line, and the key pasted after
# it runs as a command and lands in the history. They also make the block a subshell, so the key
# and the umask end with it however it ends, Control-C included (zsh skips the rest of a brace
# group then), and its first line turns off tracing and exporting and drops variables of the same
# names. The allowed characters are listed one by one: in a
# UTF-8 locale, macOS's bash 3.2 lets a range such as A-Z match accented and full-width letters.
# The prompt the read loop prints; the loop asks again after an empty line, so an extra Return
# (needed where a pasted block waits for one) does no harm.
KEY_PROMPT = "DeepL API key (hidden), then Return: "
KEY_LINES = (
    "(",
    "set +x +a; unset DEEPL_KEY DEEPL_FILE",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    "DEEPL_KEY=; while [ -z \"$DEEPL_KEY\" ]; do printf 'DeepL API key (hidden), then Return: '; "
    "read -rs DEEPL_KEY || break; printf '\\n'; done",
    'case "$DEEPL_KEY" in '
    "*[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789:-]*"
    "|''|*:*:*) DEEPL_FILE= ;; *:fx) DEEPL_FILE=free.curl ;; "
    "*:*) DEEPL_FILE= ;; *) DEEPL_FILE=pro.curl ;; esac",
    f'[ -n "$DEEPL_FILE" ] && rm -f {CONFIG_HOME}/"$DEEPL_FILE" && printf '
    '\'header = "Authorization: DeepL-Auth-Key %s"\\n\' '
    f'"$DEEPL_KEY" >| {CONFIG_HOME}/"$DEEPL_FILE" && chmod 600 {CONFIG_HOME}/"$DEEPL_FILE" '
    "|| DEEPL_FILE=",
    "printf 'DeepL key file: %s\\n' \"${DEEPL_FILE:-none; this key was not saved}\"",
    ")",
)
REMOVE_LINE = f"rm -f {CONFIG_HOME}/free.curl {CONFIG_HOME}/pro.curl"
USER_TERMINAL_LINES = frozenset(
    {
        "curl --version",
        "command -v curl",
        ENV_LINE,
        *KEY_LINES,
        f"ls -la {CONFIG_HOME}",
        *CHECK_LINES.values(),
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
# Control, format, private-use, surrogate and unassigned characters, and the line and paragraph
# separators; the zero-width non-joiner and joiner are allowed, since scripts and emoji need them.
_HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp"})
_JOINERS = frozenset({"\u200c", "\u200d"})


# The folders that CURL is never under, in the order the documents name them: other accounts,
# other computers or removable disks can fill them, or they lead into such folders.
CURL_REFUSED_FOLDERS = (
    "/tmp", "/private", "/var", "/dev", "/proc", "/mnt", "/Volumes", "/System/Volumes",
    "/Network", "/net", "/media", "/run/media", "/run/lock", "/run/shm", "/Users/Shared",
    "/Library/Caches", "/Library/AppStore",
)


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


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def hidden_characters(text: str) -> list[str]:
    """Characters a text may not hold, apart from the line break, which texts may hold."""
    return [
        character
        for character in text
        if character != "\n"
        and character not in _JOINERS
        and unicodedata.category(character) in _HIDDEN_CATEGORIES
    ]


def compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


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


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, routes, hosts, schemes and body keys outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "--json", "--version",
    }
)
# Body keys the skill never sends, counted where a document names them as code.
FORBIDDEN_KEYS = frozenset(
    {
        "auth_key", "context", "glossary_id", "glossary_ids", "style_id", "style_profile_id",
        "custom_instructions", "tag_handling", "model_type", "split_sentences",
        "preserve_formatting", "translation_memory_id", "ignore_tags", "outline_detection",
        "X-DeepL-Reporting-Tag",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
_ROUTE = re.compile(
    r"/v1/|/v2/(document|glossar[\w-]*|write/\w+|languages|admin)(?![\w-])"
    r"|/v3/(glossaries|languages/resources|example_documents|style[\w-]*)(?![\w-])"
)
_HOST = re.compile(r"\b(api-us|api-jp|mcp-api)\.deepl\.com\b")
_SCHEME = re.compile(r"(?<![\w.+-])(file|ftp|gopher|dict|ldap|telnet)://|http://")
_AT_FILE = re.compile(r"(?:-H|--json|--url-query|-d|--data[a-z-]*|-T|-F)\s+[A-Za-z_]*@")
_KEY_SPAN = re.compile(r'`"?([A-Za-z][A-Za-z0-9_-]*)"?`')


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, routes, hosts, schemes and body keys outside fences.

    `command -v`, `read -rs`, `ls -la` and `rm -f` are commands the user runs in their own
    terminal, and `[ -n` is the shell's test, not curl options.
    """
    text = prose(text)
    for command, plain in (
        ("command -v", "command"), ("read -rs", "read"), ("ls -la", "ls"), ("rm -f", "rm"),
        ("[ -n", "["),
    ):
        text = text.replace(command, plain)
    counted: Counter = Counter()
    for option in _OPTION.findall(text):
        if option not in ALLOWED_OPTIONS and not _FILE_MODE.fullmatch(option):
            counted[option] += 1
    for match in _ROUTE.finditer(text):
        counted[match.group(0)] += 1
    for match in _HOST.finditer(text):
        counted[match.group(0)] += 1
    for match in _SCHEME.finditer(text):
        counted[match.group(0)] += 1
    for _ in _AT_FILE.findall(text):
        counted["@file"] += 1
    for key in _KEY_SPAN.findall(text):
        if key in FORBIDDEN_KEYS:
            counted["`" + key + "`"] += 1
    return counted
