"""Shared facts and parsers for the ClickUp skill tests.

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
SKILL_DIR = ROOT / "skills" / "clickup"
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

PLUGIN_ID = "ai.branespace.skill.clickup"
SKILL_NAME = "clickup"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, fourteen fixed arguments, then CONFIG. ClickUp's API version 2
# takes no version header, so nothing follows the key file.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "90", "--max-filesize", "700000", "-K", "CONFIG",
)
CONFIG_INDEX = PREFIX.index("CONFIG")
API = "https://api.clickup.com/api/v2/"

# The kick-start's query strings, verbatim, and the skill's additions: the open-only variant of
# a List's tasks and the creation-time windows, which on a List keep include_timl=true (the
# kick-start's own created-after read left out tasks that live in another List) and on a
# Workspace carry none, like the Workspace's tasks read.
_LIST_QUERY = (
    "page=PAGE&include_closed=true&subtasks=true&order_by=id&reverse=false&archived=false"
    "&include_timl=true"
)
_WORKSPACE_QUERY = "page=PAGE&include_closed=true&subtasks=true&order_by=id&reverse=false"
_SINCE = "&date_created_gt=SINCE_MS"
_BETWEEN = _SINCE + "&date_created_lt=UNTIL_MS"
# Each form's route after API, in the documented order. Reads are GETs of the URL alone; the
# two writes post one body to their route.
ROUTES = {
    "USER": "user",
    "WORKSPACES": "team",
    "SPACES": "team/TEAM_ID/space?archived=false",
    "SPACE": "space/SPACE_ID",
    "FOLDERS": "space/SPACE_ID/folder?archived=false",
    "FOLDER": "folder/FOLDER_ID",
    "FOLDER_LISTS": "folder/FOLDER_ID/list?archived=false",
    "FOLDERLESS_LISTS": "space/SPACE_ID/list?archived=false",
    "LIST": "list/LIST_ID",
    "LIST_TASKS": "list/LIST_ID/task?" + _LIST_QUERY,
    "LIST_OPEN_TASKS": "list/LIST_ID/task?"
    + _LIST_QUERY.replace("include_closed=true", "include_closed=false"),
    "LIST_TASKS_SINCE": "list/LIST_ID/task?" + _LIST_QUERY + _SINCE,
    "LIST_TASKS_BETWEEN": "list/LIST_ID/task?" + _LIST_QUERY + _BETWEEN,
    "WORKSPACE_TASKS": "team/TEAM_ID/task?" + _WORKSPACE_QUERY,
    "WORKSPACE_TASKS_SINCE": "team/TEAM_ID/task?" + _WORKSPACE_QUERY + _SINCE,
    "WORKSPACE_TASKS_BETWEEN": "team/TEAM_ID/task?" + _WORKSPACE_QUERY + _BETWEEN,
    "TASK": "task/TASK_ID?include_subtasks=true",
    "COMMENTS": "task/TASK_ID/comment",
    "OLDER_COMMENTS": "task/TASK_ID/comment?start=START_MS&start_id=COMMENT_ID",
    "CREATE_TASK": "list/LIST_ID/task",
    "POST_COMMENT": "task/TASK_ID/comment",
}
FORMS = tuple(ROUTES)
# The forms that change ClickUp: an unclear outcome is never repeated.
WRITES = ("CREATE_TASK", "POST_COMMENT")
READS = tuple(form for form in FORMS if form not in WRITES)
# The task lists, whose pages hold up to 100 tasks each.
TASK_LISTS = tuple(form for form in READS if "TASKS" in form)
# The name each write's body has in SKILL.md's tails and Request bodies.
BODY_NAMES = {"CREATE_TASK": "TASK_BODY", "POST_COMMENT": "COMMENT_BODY"}
TAILS = {
    form: (("--json", BODY_NAMES[form]) if form in WRITES else ()) + (API + route,)
    for form, route in ROUTES.items()
}

# Each placeholder of a URL and the values that may replace it.
NUMERIC_ID = "[1-9][0-9]{0,18}"
TASK_ID = "[0-9a-z]{1,32}"
PAGE = "0|[1-9][0-9]{0,2}"
MILLISECONDS = "[1-9][0-9]{12}"
URL_VALUES = {
    "TEAM_ID": NUMERIC_ID, "SPACE_ID": NUMERIC_ID, "FOLDER_ID": NUMERIC_ID,
    "LIST_ID": NUMERIC_ID, "COMMENT_ID": NUMERIC_ID, "TASK_ID": TASK_ID, "PAGE": PAGE,
    "SINCE_MS": MILLISECONDS, "UNTIL_MS": MILLISECONDS, "START_MS": MILLISECONDS,
}

MARKER_PREFIX = "[branespace-clickup:"
# A description or comment as SKILL.md writes it: the agreed text, a blank line, the marker.
MARKED_TEXT = "TEXT\n\n" + MARKER_PREFIX + "MARKER]"
TASK_KEYS = (
    "name", "description", "status", "assignees", "notify_all", "custom_item_id",
    "check_required_custom_fields",
)
COMMENT_KEYS = ("comment_text", "notify_all")
# The two bodies with their placeholders, in the documented key order.
BODIES = {
    "TASK_BODY": {
        "name": "NAME", "description": MARKED_TEXT, "status": "STATUS", "assignees": [],
        "notify_all": False, "custom_item_id": 0, "check_required_custom_fields": True,
    },
    "COMMENT_BODY": {"comment_text": MARKED_TEXT, "notify_all": False},
}
# The status types ClickUp's reference examples show for active statuses; a new task never
# starts in a status of another type, such as closed or done.
STATUS_TYPES = ("open", "custom")

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192
MAX_NAME = 200
MAX_TEXT = 1500
MAX_STATUS = 150
MAX_PAGE = 999

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup.
CONFIG_HOME = "~/.config/brane-clickup"
CONFIG_FILE = CONFIG_HOME + "/clickup.curl"
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 90 --max-filesize 700000 -K {CONFIG_FILE} {API}user"
)
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# The token's check, in the loop: it keeps the token only if every character is an ASCII letter, a
# digit or `_` (a quote, a backslash or a space would break the quoted header line) and the token
# starts with `pk_`, the prefix of a personal API token. The letters are listed one by one: under
# bash 3.2 and a UTF-8 locale a range such as A-Z also matches accented letters.
TOKEN_CHARACTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_"
# What the token lines show when they wait for the token.
TOKEN_PROMPT = "ClickUp personal API token (hidden), then Return: "
TOKEN_CHECK_LINE = (
    f'CU_TOKEN=; while [ -z "$CU_TOKEN" ]; do printf \'{TOKEN_PROMPT}\'; '
    "read -rs CU_TOKEN || { CU_TOKEN=; break; }; printf '\\n'; "
    f'case "$CU_TOKEN" in *[^{TOKEN_CHARACTERS}]*) CU_TOKEN= ;; pk_?*) ;; *) CU_TOKEN= ;; '
    "esac; done"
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
    "set +x +a; unset CU_TOKEN",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    TOKEN_CHECK_LINE,
    "trap - TSTP",
    "[ -n \"$CU_TOKEN\" ] || printf '\\nNothing was saved.\\n'",
    f'[ -z "$CU_TOKEN" ] || {{ command rm -f {CONFIG_FILE} && '
    f'printf \'header = "Authorization: %s"\\n\' "$CU_TOKEN" >| {CONFIG_FILE} && '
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


def task_body(*, name: str, text: str, marker: str, status: str, **changes: object) -> str:
    body = dict(BODIES["TASK_BODY"], name=name, description=marked(text, marker), status=status)
    body.update(changes)
    return compact(body)


def comment_body(*, text: str, marker: str, **changes: object) -> str:
    body = dict(BODIES["COMMENT_BODY"], comment_text=marked(text, marker))
    body.update(changes)
    return compact(body)


def url(form: str, **values: str) -> str:
    """The URL of one form, with the given values replacing its placeholders."""
    route = ROUTES[form]
    for name, value in values.items():
        if name not in URL_VALUES or name not in route:
            raise KeyError(name)
        route = route.replace(name, value)
    return API + route


def request(
    form: str, *, config: str = "CONFIG", curl: str = "CURL", body: str | None = None,
    **values: str,
) -> tuple[str, ...]:
    """A whole argument list for one form; a write takes its placeholder body by default."""
    head = (curl, *PREFIX[1:CONFIG_INDEX], config)
    if form in WRITES:
        text = compact(BODIES[BODY_NAMES[form]]) if body is None else body
        return (*head, "--json", text, url(form, **values))
    if body is not None:
        raise ValueError(f"{form} takes no body")
    return (*head, url(form, **values))


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, routes, hosts, schemes and body keys outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "--json", "--version",
    }
)
# Query and body keys the skill never sends, counted where a document names them as code.
FORBIDDEN_KEYS = frozenset(
    {
        "custom_task_ids", "markdown_content", "markdown_description",
        "include_markdown_description", "include_subfolders", "group_assignee",
        "group_assignees", "links_to", "assignee",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
# Other API versions and v2 routes outside the forms that change, upload, share or watch data.
_ROUTE = re.compile(
    r"/api/v[013-9]\b|/(?:webhook|attachment|field|tag|time_entries|time|goal|guest|member"
    r"|view|reply|oauth|checklist|dependency|link|merge|template|group)s?(?![\w-])"
)
_HOST = re.compile(
    r"\b(?:app|mcp)\.clickup\.com\b|clickup-attachments\.com|attachments-public\.clickup\.com"
)
_SCHEME = re.compile(r"(?<![\w.+-])(file|ftp|gopher|dict|ldap|telnet)://|http://api\.clickup")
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
