"""Shared facts and parsers for the Todoist skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed requests
has to change this file, policy.py, the documents and AGENTS.md together.
"""

from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess
import unicodedata
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "todoist"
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

PLUGIN_ID = "ai.branespace.skill.todoist"
SKILL_NAME = "todoist"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, fourteen fixed arguments, then CONFIG. Todoist's API version 1 has
# its version in the path, so nothing follows the key file.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "90", "--max-filesize", "700000", "-K", "CONFIG",
)
CONFIG_INDEX = PREFIX.index("CONFIG")
API = "https://api.todoist.com/api/v1/"

# Each form's route after API, in the documented order. Every list names Todoist's default page
# of 50; a later page appends the previous reply's cursor. Reads are GETs; the two writes post one
# body to their route.
ROUTES = {
    "PROJECTS": "projects?limit=50",
    "PROJECT": "projects/PROJECT_ID",
    "SECTIONS": "sections?project_id=PROJECT_ID&limit=50",
    "LABELS": "labels?limit=50",
    "PROJECT_TASKS": "tasks?project_id=PROJECT_ID&limit=50",
    "SECTION_TASKS": "tasks?section_id=SECTION_ID&limit=50",
    "FILTER_TASKS": "tasks/filter?limit=50",
    "TASK": "tasks/TASK_ID",
    "COMMENTS": "comments?task_id=TASK_ID&limit=50",
    "CREATE_TASK": "tasks",
    "ADD_COMMENT": "comments",
}
FORMS = tuple(ROUTES)
# The forms that change Todoist: an unclear outcome is never repeated.
WRITES = ("CREATE_TASK", "ADD_COMMENT")
READS = tuple(form for form in FORMS if form not in WRITES)
# The lists, read 50 items at a time; each may end in "&cursor=" and the previous reply's cursor.
LISTS = tuple(form for form in READS if "limit=50" in ROUTES[form])
# The filtered list carries one --url-query value before its URL.
FILTER_FORM = "FILTER_TASKS"
FILTER_VALUE = "query=FILTER"
# The name each write's body has in SKILL.md's tails and Request bodies.
BODY_NAMES = {"CREATE_TASK": "TASK_BODY", "ADD_COMMENT": "COMMENT_BODY"}


def _tail(form: str) -> tuple[str, ...]:
    if form in WRITES:
        return ("--json", BODY_NAMES[form], API + ROUTES[form])
    if form == FILTER_FORM:
        return ("--url-query", FILTER_VALUE, API + ROUTES[form])
    return (API + ROUTES[form],)


TAILS = {form: _tail(form) for form in FORMS}

# Each placeholder of a URL and the values that may replace it: every project, section and task
# ID in Todoist's reference has 16 letters and digits, and its reference types a cursor as two
# runs of letters, digits, `_` and `-` joined by one `.`.
ID = "[0-9A-Za-z]{16}"
URL_VALUES = {"PROJECT_ID": ID, "SECTION_ID": ID, "TASK_ID": ID}
CURSOR = "[0-9A-Za-z_-]+[.][0-9A-Za-z_-]+"
MAX_CURSOR = 2048

MARKER_PREFIX = "[branespace-todoist:"
# A description or comment as SKILL.md writes it: the agreed text, a blank line, the marker.
MARKED_TEXT = "TEXT\n\n" + MARKER_PREFIX + "MARKER]"
TASK_KEYS = ("project_id", "content", "description")
COMMENT_KEYS = ("task_id", "content")
# The two bodies with their placeholders, in the documented key order.
BODIES = {
    "TASK_BODY": {"project_id": "PROJECT_ID", "content": "NAME", "description": MARKED_TEXT},
    "COMMENT_BODY": {"task_id": "TASK_ID", "content": MARKED_TEXT},
}

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192
MAX_NAME = 200
MAX_TEXT = 1500
MAX_FILTER = 200
MAX_PAGES = 4
PAGE_SIZE = 50

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup and an unquoted
# `?` as a file pattern.
CONFIG_HOME = "~/.config/brane-todoist"
CONFIG_FILE = CONFIG_HOME + "/todoist.curl"
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 90 --max-filesize 700000 -K {CONFIG_FILE} '{API}projects?limit=50'"
)
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# The token's check, in the loop: it keeps the token only if every character is an ASCII letter or
# digit (a quote, a backslash or a space would break the quoted header line) and the token has the
# 40 characters of every token in Todoist's examples. The letters are listed one by one: under bash
# 3.2 and a UTF-8 locale a range such as A-Z also matches accented letters.
TOKEN_CHARACTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
TOKEN_LENGTH = 40
# What the token lines show when they wait for the token.
TOKEN_PROMPT = "Todoist API token (hidden), then Return: "
TOKEN_CHECK_LINE = (
    f'TD_TOKEN=; while [ -z "$TD_TOKEN" ]; do printf \'{TOKEN_PROMPT}\'; '
    "read -rs TD_TOKEN || { TD_TOKEN=; break; }; printf '\\n'; "
    f'case "$TD_TOKEN" in *[^{TOKEN_CHARACTERS}]*) TD_TOKEN= ;; '
    + "?" * TOKEN_LENGTH + ") ;; *) TD_TOKEN= ;; esac; done"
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
    "set +x +a; unset TD_TOKEN",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    TOKEN_CHECK_LINE,
    "trap - TSTP",
    "[ -n \"$TD_TOKEN\" ] || printf '\\nNothing was saved.\\n'",
    f'[ -z "$TD_TOKEN" ] || {{ command rm -f {CONFIG_FILE} && '
    f'printf \'header = "Authorization: Bearer %s"\\n\' "$TD_TOKEN" >| {CONFIG_FILE} && '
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


def marked(text: str, marker: str) -> str:
    """A description or comment: the agreed text, a blank line and the marker."""
    return text + "\n\n" + MARKER_PREFIX + marker + "]"


def task_body(*, project: str, name: str, text: str, marker: str, **changes: object) -> str:
    body = dict(BODIES["TASK_BODY"], project_id=project, content=name,
                description=marked(text, marker))
    body.update(changes)
    return compact(body)


def comment_body(*, task: str, text: str, marker: str, **changes: object) -> str:
    body = dict(BODIES["COMMENT_BODY"], task_id=task, content=marked(text, marker))
    body.update(changes)
    return compact(body)


def url(form: str, *, cursor: str | None = None, **values: str) -> str:
    """The URL of one form, with the given values replacing its placeholders, and for a list
    optionally the cursor of a later page."""
    route = ROUTES[form]
    for name, value in values.items():
        if name not in URL_VALUES or name not in route:
            raise KeyError(name)
        route = route.replace(name, value)
    if cursor is not None:
        if form not in LISTS:
            raise KeyError("cursor")
        route += "&cursor=" + cursor
    return API + route


def request(
    form: str, *, config: str = "CONFIG", curl: str = "CURL", body: str | None = None,
    query: str | None = None, cursor: str | None = None, **values: str,
) -> tuple[str, ...]:
    """A whole argument list for one form; a write takes its placeholder body and the filtered
    list its placeholder filter by default."""
    head = (curl, *PREFIX[1:CONFIG_INDEX], config)
    target = url(form, cursor=cursor, **values)
    if form in WRITES:
        if query is not None:
            raise ValueError(f"{form} takes no filter")
        text = compact(BODIES[BODY_NAMES[form]]) if body is None else body
        return (*head, "--json", text, target)
    if body is not None:
        raise ValueError(f"{form} takes no body")
    if form == FILTER_FORM:
        return (*head, "--url-query", FILTER_VALUE if query is None else query, target)
    if query is not None:
        raise ValueError(f"{form} takes no filter")
    return (*head, target)


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, routes, hosts, schemes and body keys outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "--json", "--url-query", "--version",
    }
)
# Query and body keys and headers the skill never sends, counted where a document names them as
# code.
FORBIDDEN_KEYS = frozenset(
    {
        "assignee_id", "due_string", "due_date", "due_datetime", "due_lang", "deadline_date",
        "duration_unit", "uids_to_notify", "attachment", "ids", "lang", "omit_personal",
        "X-Request-Id",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
# Other API versions, the user's own record and the sync route, whose replies hold the API token,
# and routes outside the forms that complete, change, share, upload, export or watch data. A
# documentation page of the same name, such as webhooks.md in the README's sources, is no route.
_ROUTE = re.compile(
    r"/api/v(?!1/)[0-9]+\b|/(?:rest|sync)/v[0-9]+\b|/api/v1/(?:user|sync)(?![\w-])"
    r"|/(?:close|reopen|move|quick|archive|unarchive|join|collaborators|reactions"
    r"|access_tokens|revoke|backups|uploads|activities|completed|emails|webhooks|reminders"
    r"|location_reminders|folders|templates|workspaces|filters|id_mappings"
    r"|notification_setting|oauth)(?![\w-]|\.md\b)"
)
_HOST = re.compile(r"\b(?:app|ai|files)\.todoist\.(?:com|net)\b")
_SCHEME = re.compile(r"(?<![\w.+-])(file|ftp|gopher|dict|ldap|telnet|wss?)://|http://api\.todoist")
_AT_FILE = re.compile(
    r"(?:-H|--json|-d|--data[a-z-]*|-T|-F|-K|--variable|--url-query)\s+[A-Za-z_]*@"
)
_KEY_SPAN = re.compile(r'`"?([A-Za-z_][A-Za-z0-9_-]*)"?`')


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, routes, hosts, schemes and body keys outside fences.

    `command -v`, `read -rs`, `rm -f` and `ulimit -c` are shell commands the user runs in their
    own terminal, not curl options.
    """
    prose = without_fences(text)
    for command in ("command -v", "read -rs", "rm -f", "ulimit -c"):
        prose = re.sub(rf"\b{re.escape(command)}\b", command.split()[0], prose)
    counted: Counter = Counter()
    for option in _OPTION.findall(prose):
        if option not in ALLOWED_OPTIONS and not _FILE_MODE.fullmatch(option):
            counted[option] += 1
    for pattern in (_ROUTE, _HOST, _SCHEME):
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
