"""Shared facts and parsers for the Hostinger Email skill tests.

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
SKILL_DIR = ROOT / "skills" / "hostinger-mail"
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

PLUGIN_ID = "ai.branespace.skill.hostinger_mail"
SKILL_NAME = "hostinger-mail"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, fourteen fixed arguments, then CONFIG. Hostinger's Mail API takes
# no version header, and the forms add no Accept header, so nothing follows the key file.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "90", "--max-filesize", "700000", "-K", "CONFIG",
)
CONFIG_INDEX = PREFIX.index("CONFIG")
API = "https://api.mail.hostinger.com/api/v1/"

# Message lists and searches: 25 messages a page, newest UID first, as the kick-start read them.
_LIST_QUERY = "?page=PAGE&perPage=25&sort=-uid"
# Each form's route after API, in the documented order. The reads are GETs of the URL alone,
# except SEARCH, which posts one body; SEND and REPLY post one body to the same route, and the
# body tells them apart.
ROUTES = {
    "ME": "me",
    "FOLDERS": "mailboxes/MAILBOX_ID/folders?page=PAGE&perPage=100",
    "QUOTA": "mailboxes/MAILBOX_ID/quota",
    "MESSAGES": "mailboxes/MAILBOX_ID/folders/FOLDER/messages" + _LIST_QUERY,
    "SEARCH": "mailboxes/MAILBOX_ID/folders/FOLDER/messages/search" + _LIST_QUERY,
    "MESSAGE": "mailboxes/MAILBOX_ID/folders/FOLDER/messages/UID",
    "SOURCE": "mailboxes/MAILBOX_ID/folders/FOLDER/messages/UID/source",
    "TEXT": "mailboxes/MAILBOX_ID/folders/FOLDER/messages/UID/text",
    "SEND": "mailboxes/MAILBOX_ID/send",
    "REPLY": "mailboxes/MAILBOX_ID/send",
}
FORMS = tuple(ROUTES)
# The forms that send an email: an unclear outcome is never repeated.
WRITES = ("SEND", "REPLY")
READS = tuple(form for form in FORMS if form not in WRITES)
# The forms whose tail carries `--json` and one body.
BODY_NAMES = {"SEARCH": "SEARCH_BODY", "SEND": "SEND_BODY", "REPLY": "REPLY_BODY"}
# The reads whose tail is the URL alone.
URL_READS = tuple(form for form in READS if form not in BODY_NAMES)
TAILS = {
    form: (("--json", BODY_NAMES[form]) if form in BODY_NAMES else ()) + (API + route,)
    for form, route in ROUTES.items()
}

# Each placeholder of a URL and the values that may replace it. A mailbox's resource ID is `AC`
# and letters and digits (the SDKs' pattern ^AC[A-Za-z0-9]+$); 62 is this skill's own bound. A
# folder path is the one FOLDERS shows, in parts of ASCII letters, digits, `_` and `-` joined by
# Hostinger's `.` delimiter; the SDKs would percent-encode any other character, which this
# skill never does. UIDs are IMAP UIDs (32 bits), and pages count from 1.
MAILBOX_PATTERN = "AC[A-Za-z0-9]{1,62}"
FOLDER_PATTERN = "[A-Za-z0-9_-]+(?:[.][A-Za-z0-9_-]+)*"
UID_PATTERN = "[1-9][0-9]{0,9}"
PAGE_PATTERN = "[1-9][0-9]{0,3}"
URL_VALUES = {
    "MAILBOX_ID": MAILBOX_PATTERN, "FOLDER": FOLDER_PATTERN, "UID": UID_PATTERN,
    "PAGE": PAGE_PATTERN,
}
MAX_FOLDER = 200
MAX_UID = 4294967295
MAX_PAGE = 9999

# The six search bodies, by their keys in order: `since` always, to keep the server's work
# within --max-time, and at most one more criterion, so that Hostinger's OR rule for
# subject/from/to never applies.
SEARCH_KEYS = (
    ("since",), ("since", "before"), ("since", "from"), ("since", "to"), ("since", "subject"),
    ("since", "text"),
)
SEARCH_PLACEHOLDERS = (
    '{"since":"DATE"}',
    '{"since":"DATE","before":"DATE"}',
    '{"since":"DATE","from":"TERM"}',
    '{"since":"DATE","to":"TERM"}',
    '{"since":"DATE","subject":"TERM"}',
    '{"since":"DATE","text":"TERM"}',
)
# The longest search term per key, from Hostinger's schema (maxLength).
MAX_TERMS = {"from": 320, "to": 320, "subject": 1024, "text": 1024}
# The send bodies: cc only when the user agreed to copies, and for a reply the original by its
# UID (a JSON number) and folder.
SEND_KEYS = (("to", "subject", "text"), ("to", "cc", "subject", "text"))
REPLY_KEYS = tuple((*keys, "inReplyTo") for keys in SEND_KEYS)
REFERENCE_KEYS = ("uid", "folder")
SEND_PLACEHOLDERS = (
    '{"to":["ADDRESS"],"subject":"SUBJECT","text":"BODY"}',
    '{"to":["ADDRESS"],"cc":["ADDRESS"],"subject":"SUBJECT","text":"BODY"}',
)
_REFERENCE = ',"inReplyTo":{"uid":UID,"folder":"FOLDER"}}'
REPLY_PLACEHOLDERS = tuple(body[:-1] + _REFERENCE for body in SEND_PLACEHOLDERS)
# The body lines SKILL.md shows for each form; a request may carry one of them as it is.
PLACEHOLDER_BODIES = {
    "SEARCH": SEARCH_PLACEHOLDERS, "SEND": SEND_PLACEHOLDERS, "REPLY": REPLY_PLACEHOLDERS,
}

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192
MAX_SUBJECT = 200
MAX_TEXT = 3000
MAX_RECIPIENTS = 20
MAX_ADDRESS = 254
MAX_LOCAL_PART = 64
# A message's source is read only when its `size` is at most this, below curl's cut.
MAX_SOURCE_SIZE = 600000
MAX_FILESIZE = 700000

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup.
CONFIG_HOME = "~/.config/brane-hostinger"
CONFIG_FILE = CONFIG_HOME + "/hostinger.curl"
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 90 --max-filesize 700000 -K {CONFIG_FILE} {API}me"
)
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# The token's check, in the loop: it keeps the token only if every character is an ASCII letter, a
# digit or one of `._~+/=|-` (the characters of an OAuth bearer token, and `|`), listed one by one
# so that no locale's collation widens a range; a quote, a backslash or a space would break the
# quoted header line. Hostinger does not publish the token's format, so the check has no prefix.
TOKEN_ALPHABET = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._~+/=|-"
)
# What the token lines show when they wait for the token.
TOKEN_PROMPT = "Hostinger Mail API token (hidden), then Return: "
# The shortest value that the loop keeps: a shorter word, such as `fg`, is no token.
TOKEN_MIN_LENGTH = 16
TOKEN_CHECK_LINE = (
    f'HM_TOKEN=; while [ -z "$HM_TOKEN" ]; do printf \'{TOKEN_PROMPT}\'; '
    "read -rs HM_TOKEN || { HM_TOKEN=; break; }; printf '\\n'; "
    'case "$HM_TOKEN" in *[^ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    "._~+/=\\|-]*) HM_TOKEN= ;; " + "?" * TOKEN_MIN_LENGTH + "*) ;; *) HM_TOKEN= ;; esac; done"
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
    "set +x +a; unset HM_TOKEN",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    TOKEN_CHECK_LINE,
    "trap - TSTP",
    "[ -n \"$HM_TOKEN\" ] || printf '\\nNothing was saved.\\n'",
    f'[ -z "$HM_TOKEN" ] || {{ command rm -f {CONFIG_FILE} && '
    f'printf \'header = "Authorization: Bearer %s"\\n\' "$HM_TOKEN" >| {CONFIG_FILE} && '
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
# AGENTS.md's verification commands, its only fenced lines.
VERIFICATION_LINES = (
    'PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover'
    " -s tests -t .",
    '"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .',
)
# The folders where the skill refuses a curl, as every document names them, and why.
CURL_FOLDERS = (
    "`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`, "
    "`/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a "
    "top-level folder whose name starts with a dot"
)
SHARED_REASON = "which other accounts or removable disks can fill or which lead into such folders"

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
# emoji or symbol that has one, as in U+2764 U+FE0F. Anywhere else it shows nothing; after a
# symbol of another category, such as U+2194 (Sm), it is refused too, which is the safe side.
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


def search_body(**fields: str) -> str:
    """A search body with its keys in the given order."""
    return compact(fields)


def send_body(
    *, to: list[str], subject: str, text: str, cc: list[str] | None = None,
    reply: tuple[int, str] | None = None, **changes: object,
) -> str:
    """A send body in the documented key order; `reply` adds the original's UID and folder."""
    body: dict[str, object] = {"to": to}
    if cc is not None:
        body["cc"] = cc
    body.update(subject=subject, text=text)
    if reply is not None:
        body["inReplyTo"] = {"uid": reply[0], "folder": reply[1]}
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
    """A whole argument list for one form; a form with a body takes its placeholder name by
    default."""
    head = (curl, *PREFIX[1:CONFIG_INDEX], config)
    if form in BODY_NAMES:
        return (*head, "--json", BODY_NAMES[form] if body is None else body, url(form, **values))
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
# Body keys the skill never sends, counted where a document names them as code. Some of them
# are also fields of Hostinger's replies, which the documents describe.
FORBIDDEN_KEYS = frozenset(
    {
        "bcc", "html", "attachments", "displayName", "forwardOf", "addFlags", "removeFlags",
        "targetFolder", "uids", "flags", "header", "body", "larger", "smaller",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
# Other API versions, the hosting API's mail routes, and the routes of the Mail API that flag,
# move or delete mail, download attachments, manage webhooks or send feedback.
_ROUTE = re.compile(
    r"/api/(?:v(?!1/)[0-9]+|mail/)|/core/v[0-9]"
    r"|/(?:flags|move|delete|attachments|webhooks|feedback|regenerate-secret)(?![\w-])"
)
_HOST = re.compile(
    r"(?<![\w.-])(?:developers|mcp\.mail|hpanel|webmail|mail)\.hostinger\.com\b"
)
_SCHEME = re.compile(
    r"(?<![\w.+-])(?:file|ftp|gopher|dict|ldap|telnet|imaps?|smtps?|pop3s?)://"
    r"|http://api\.mail\.hostinger"
)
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
