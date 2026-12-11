"""Shared facts, parsers and shell runners for the Trello skill tests.

The constants here are the single test-side statement of the command policy. Every document is
checked against them, and test_command_policy.py pins each form's whole argument list as a
literal, so a change to the allowed forms has to change this file, policy.py, the literal lists,
the documents and AGENTS.md together.
"""

from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "trello"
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

PLUGIN_ID = "ai.branespace.skill.trello"
SKILL_NAME = "trello"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, fourteen fixed arguments, then CONFIG.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "CONFIG",
)
CONFIG_INDEX = PREFIX.index("CONFIG")
API = "https://api.trello.com/1/"

_CARD_FIELDS = (
    "name,desc,closed,due,dueComplete,idBoard,idList,labels,idMembers,pos,shortLink,"
    "dateLastActivity"
)
# Each form's route after API, in the documented order. Reads are GETs; the writes send one body.
ROUTES = {
    "ME": "members/me?fields=username,fullName",
    "BOARDS": "members/me/boards?filter=open&fields=name,shortLink,dateLastActivity",
    # Trello's OpenAPI description defaults this route to actions=all and lists=open; the
    # nested resources guide allows actions_limit from 0 to 1000 and lists=none.
    "BOARD": (
        "boards/BOARD_ID?fields=name,desc,closed,shortLink,dateLastActivity&actions_limit=0"
        "&lists=none"
    ),
    "LISTS": "boards/BOARD_ID/lists?filter=open&fields=name,closed,pos",
    "LABELS": "boards/BOARD_ID/labels?fields=name,color&limit=1000",
    "MEMBERS": "boards/BOARD_ID/members?fields=username,fullName",
    "LIST": "lists/LIST_ID?fields=name,closed,idBoard,pos",
    "LIST_CARDS": "lists/LIST_ID/cards?fields=" + _CARD_FIELDS,
    "CARD": "cards/CARD_ID?fields=" + _CARD_FIELDS + "&board=true&board_fields=name,closed&list=true",
    "CHECKLISTS": (
        "cards/CARD_ID/checklists?fields=name,pos&checkItems=all"
        "&checkItem_fields=name,state,pos,due,idMember"
    ),
    "COMMENTS": (
        "cards/CARD_ID/actions?filter=commentCard&fields=data,date,idMemberCreator"
        "&memberCreator_fields=username,fullName&page=PAGE"
    ),
    "CREATE_CARD": "cards",
    "UPDATE_CARD": "cards/CARD_ID",
    "ARCHIVE_CARD": "cards/CARD_ID",
    "ADD_COMMENT": "cards/CARD_ID/actions/comments",
}
FORMS = tuple(ROUTES)
# The forms that change Trello: an unclear outcome is never repeated.
WRITES = ("CREATE_CARD", "UPDATE_CARD", "ARCHIVE_CARD", "ADD_COMMENT")
READS = tuple(form for form in FORMS if form not in WRITES)
# The writes that curl sends as a PUT, after `-X PUT`; the other two are POSTs.
PUT_FORMS = ("UPDATE_CARD", "ARCHIVE_CARD")
# The name each write's body has in SKILL.md's tails and Request bodies.
BODY_NAMES = {
    "CREATE_CARD": "CARD_BODY",
    "UPDATE_CARD": "UPDATE_BODY",
    "ARCHIVE_CARD": "ARCHIVE_BODY",
    "ADD_COMMENT": "COMMENT_BODY",
}


def _tail(form: str) -> tuple[str, ...]:
    if form in WRITES:
        method = ("-X", "PUT") if form in PUT_FORMS else ()
        return (*method, "--json", BODY_NAMES[form], API + ROUTES[form])
    return (API + ROUTES[form],)


TAILS = {form: _tail(form) for form in FORMS}

# Every ID in Trello's OpenAPI description has 24 hexadecimal characters; a board's or a card's
# shortLink, which Trello's examples use in place of the ID, has 8 letters and digits (not
# verified). Reads of a board or a card take either; lists and every write take only the ID.
HEX_ID = "[0-9a-fA-F]{24}"
SHORT_LINK = "[0-9A-Za-z]{8}"
SHORT_LINK_FORMS = frozenset({"BOARD", "LISTS", "LABELS", "MEMBERS", "CARD", "CHECKLISTS",
                              "COMMENTS"})
# A page of comments: 0 to 19, the range in Trello's reference, without leading zeros.
PAGE = "1[0-9]|[0-9]"
MAX_PAGE = 19

MARKER_PREFIX = "[branespace-trello:"
# A new card's description or a comment as SKILL.md writes it: the agreed text, a blank line and
# the marker.
MARKED_TEXT = "TEXT\n\n" + MARKER_PREFIX + "MARKER]"
# The four bodies with their placeholders, in the documented key order.
BODIES = {
    "CARD_BODY": {"idList": "LIST_ID", "name": "NAME", "desc": MARKED_TEXT},
    "UPDATE_BODY": {
        "name": "NAME", "desc": "TEXT", "due": "DUE", "idList": "LIST_ID", "pos": "POS",
        "idLabels": "LABEL_IDS", "idMembers": "MEMBER_IDS",
    },
    "ARCHIVE_BODY": {"closed": True},
    "COMMENT_BODY": {"text": MARKED_TEXT},
}
CARD_KEYS = tuple(BODIES["CARD_BODY"])
UPDATE_KEYS = tuple(BODIES["UPDATE_BODY"])
COMMENT_KEYS = tuple(BODIES["COMMENT_BODY"])
POSITIONS = ("top", "bottom")

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192
MAX_NAME = 200
MAX_TEXT = 1500
MAX_IDS = 10
PAGE_SIZE = 50
MAX_CHECK_PAGES = 4

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default shell
# on macOS, reads an unquoted word that starts with `=` as a command lookup and an unquoted `?` as
# a file pattern, and in an interactive terminal it reads `!` as a history reference.
CONFIG_HOME = "~/.config/brane-trello"
CONFIG_FILE = CONFIG_HOME + "/trello.curl"
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 60 --max-filesize 700000 -K {CONFIG_FILE} '{API}{ROUTES['ME']}'"
)
CURL_CHECK_LINE = 'ls -lL "$(command -v curl)"'
FOLDER_CHECK_LINE = f"ls -ld ~/.config {CONFIG_HOME} {CONFIG_FILE}"
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# The header line that the key file holds, as printf writes it.
HEADER_FORMAT = 'header = "Authorization: OAuth oauth_consumer_key=\\"%s\\", oauth_token=\\"%s\\""'
# The characters a key or a token may hold, spelled out one by one: in a UTF-8 locale, macOS's
# bash 3.2 lets a range such as A-Z match accented and full-width letters too.
KEY_CHARACTERS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
# What the key lines show when they wait for each value.
KEY_PROMPT = "Trello API key (hidden), then Return: "
TOKEN_PROMPT = "Trello token (hidden), then Return: "
# Written in one block, in this order, inside `(` and `)`: the shell reads the whole block before
# it runs any line, so `read` waits for the key even in a shell that runs pasted lines one at a
# time, such as macOS's bash 3.2 without bracketed paste. The block is a subshell, so the values
# and the umask end with it however it ends, Control-C included (zsh skips the rest of a brace
# group then), and its first line turns off tracing and exporting and drops variables of the same
# names. Its second line turns off job control, makes Control-Z do nothing, drops an inherited
# DEBUG trap and turns off core files, in the block only: stopped at a prompt and resumed with
# `fg`, the block would wait with the terminal showing what is pasted; with zsh's POSIX_JOBS,
# zsh refuses the trap and ends the block before its first prompt (and `read` would fail there); a
# DEBUG trap inherited through `set -T` or extdebug gives the terminal back to the user's shell
# after `mkdir` and `chmod` in bash 5.1 and 5.2, which stops the block at its first prompt, and in
# any bash it would get the token from `$_` before the save line's `chmod`; and where the user's
# shell allows core files, Control-\ after the reads would leave one that holds the values. One loop
# reads one value per pass, after its prompt: the key while it is shorter than 20 characters, else
# the token, until the token has at least 20. After each value, `case` checks both against the
# listed characters (bash with nocasematch also lets through a few letters whose lowercase form is
# listed, such as the Kelvin sign) and clears the token if there is one, else the key, so the loop
# asks again only for the value it turned down and keeps a key it took. An empty line or `fg` brings
# the same prompt back: the Return that the user presses after pasting a block that the shell is
# already running, or after a key pasted with its line break, and `fg` typed when Control-Z seemed
# to do nothing. Until 2026-12-11 a refused token line cleared the key too, so the user who then
# pasted the token at both prompts saved it twice. A line of the block pasted a second time is read
# as such a value, never run. When `read` fails (Control-D), the loop ends without a token, clearing
# what zsh keeps from a line ended by Control-D, so nothing is saved; `TRELLO_KEY= TRELLO_TOKEN=`
# before the loop keeps a shell with `set -u` from failing on the unset names. After the loop,
# `trap - TSTP` lets Control-Z stop the block again: zsh lets `rm` and `chmod` stop at Control-Z
# while the block ignores it, which leaves the block spinning. The key and the token are read
# without echo, checked, and written by the shell's own printf, so they are in no command line, no
# history and no other process's argv. `command rm -f` first removes an old key file, or a link in
# its place, past any `rm` alias or function of the user's shell, so that the new file is a regular
# file that `umask 077` creates readable only by the user; `>|` writes it even when the shell's
# noclobber option is set. The save line ends by naming the file, or by saying that nothing was
# saved, also when removing, writing or `chmod` fails. The block is at most 1024 bytes (see
# test_setup.py).
KEY_LINES = (
    "(",
    "set +x +a; unset TRELLO_KEY TRELLO_TOKEN",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    "TRELLO_KEY= TRELLO_TOKEN=; while [ ${#TRELLO_TOKEN} -lt 20 ]; do "
    f"if [ ${{#TRELLO_KEY}} -lt 20 ]; then printf '{KEY_PROMPT}'; read -rs TRELLO_KEY || break; "
    f"else printf '{TOKEN_PROMPT}'; read -rs TRELLO_TOKEN || {{ TRELLO_TOKEN=; break; }}; fi; "
    f"printf '\\n'; case \"$TRELLO_KEY$TRELLO_TOKEN\" in *[^{KEY_CHARACTERS}]*) "
    '[ -n "$TRELLO_TOKEN" ] && TRELLO_TOKEN= || TRELLO_KEY= ;; esac; done',
    "trap - TSTP",
    f'[ -n "$TRELLO_TOKEN" ] && command rm -f {CONFIG_FILE} && printf \''
    + HEADER_FORMAT.replace("\\", "\\\\")
    + f'\\n\' "$TRELLO_KEY" "$TRELLO_TOKEN" >| {CONFIG_FILE} && chmod 600 {CONFIG_FILE} && '
    "printf 'Trello key file: trello.curl\\n' || printf 'Nothing was saved.\\n'",
    ")",
)
REMOVE_LINE = f"rm -f {CONFIG_FILE}"
USER_TERMINAL_LINES = frozenset(
    {
        "curl --version",
        "command -v curl",
        CURL_CHECK_LINE,
        ENV_LINE,
        *KEY_LINES,
        FOLDER_CHECK_LINE,
        CHECK_LINE,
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


def marked(text: str, marker: str) -> str:
    """A new card's description or a comment: the agreed text, a blank line and the marker, or
    the marker alone for a new card without a description."""
    return (text + "\n\n" if text else "") + MARKER_PREFIX + marker + "]"


def url(form: str, **values: str) -> str:
    """The URL of one form, with the given values replacing its placeholders."""
    route = ROUTES[form]
    for name, value in values.items():
        if name not in route:
            raise KeyError(name)
        route = route.replace(name, value)
    return API + route


def request(form: str, *, config: str = "CONFIG", curl: str = "CURL", body: str | None = None,
            **values: str) -> tuple[str, ...]:
    """A whole argument list for one form; a write takes its placeholder body by default."""
    head = (curl, *PREFIX[1:CONFIG_INDEX], config)
    target = url(form, **values)
    if form in WRITES:
        text = BODY_NAMES[form] if body is None else body
        method = ("-X", "PUT") if form in PUT_FORMS else ()
        return (*head, *method, "--json", text, target)
    if body is not None:
        raise ValueError(f"{form} takes no body")
    return (*head, target)


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, routes, queries, schemes and body keys outside fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "--json", "--version",
    }
)
# Body keys the skill never sends, counted where a document names them as code. `idBoard`,
# `closed` and `dueComplete` are also fields of Trello's replies, so they are left out here and
# checked by the policy instead.
FORBIDDEN_KEYS = frozenset(
    {
        "start", "dueReminder", "idAttachmentCover", "cover", "subscribed", "address",
        "locationName", "coordinates", "idCardSource", "keepFromSource", "urlSource",
        "fileSource", "mimeType", "cardRole", "idChecklistSource", "idOrganization",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
# `-X PUT`, in the two PUT forms, is the only method option; any other `-X` is counted. A list
# of the options may break the line between `-X`, and `PUT`.
_PUT = re.compile(r"-X PUT\b|`-X`,\s+`PUT`")
# Any API route but the four resources of the forms, and sub-routes that the forms never use.
_ROUTE = re.compile(
    r"/1/(?!(?:members|boards|lists|cards)\b)[A-Za-z]\w*"
    r"|/(?:attachments|stickers|checkItems?|membersVoted|customFields?|customFieldItems"
    r"|pluginData|boardPlugins|markAssociatedNotificationsRead|moveAllCards|archiveAllCards"
    r"|idLabels|idMembers|emailKey|calendarKey)(?![\w-])"
)
# The API on Trello's web host, other schemes, and the query keys that the forms never send.
_HOST = re.compile(r"(?<![\w.-])trello\.com/1/")
_SCHEME = re.compile(r"(?<![\w.+-])(?:file|ftp|gopher|dict|ldap|telnet|wss?)://|http://")
# `key=` and `token=` count with or without a value after them; the `=all` and `=closed` values
# only as whole words.
_QUERY = re.compile(
    r"(?<![\w.])(?:key=|token=|(?:fields=all|filter=all|filter=closed)(?![\w]))"
)
_AT_FILE = re.compile(
    r"(?:-H|--json|-d|--data[a-z-]*|-T|-F|-K|--variable|--url-query)\s+[A-Za-z_]*@"
)
_KEY_SPAN = re.compile(r'`"?([A-Za-z][A-Za-z0-9_-]*)"?`')


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, routes, hosts, queries, schemes and body keys outside fences.

    `command -v`, `read -rs`, `ls -lL`, `ls -ld`, `rm -f` and `[ -n` are commands the user runs
    in their own terminal, `set -T` a shell option and `ulimit -c` a shell limit that the
    setup names, not curl options.
    """
    text = _PUT.sub("PUT", prose(text))
    for command, plain in (
        ("command -v", "command"), ("read -rs", "read"), ("ls -lL", "ls"), ("ls -ld", "ls"),
        ("rm -f", "rm"), ("[ -n", "["), ("set -T", "set"), ("ulimit -c", "ulimit"),
    ):
        text = text.replace(command, plain)
    counted: Counter = Counter()
    for option in _OPTION.findall(text):
        if option not in ALLOWED_OPTIONS and not _FILE_MODE.fullmatch(option):
            counted[option] += 1
    for pattern in (_ROUTE, _HOST, _SCHEME):
        for match in pattern.finditer(text):
            counted[match.group(0)] += 1
    for match in _QUERY.finditer(text):
        counted[match.group(0)] += 1
    for _ in _AT_FILE.findall(text):
        counted["@file"] += 1
    for key in _KEY_SPAN.findall(text):
        if key in FORBIDDEN_KEYS:
            counted["`" + key + "`"] += 1
    return counted


# Running the key lines without a terminal, for test_setup.py: kept here since 2026-12-11, when the
# tests of the one-value-per-pass loop would have taken that file past 900 lines.


def header_line(key: str, token: str) -> str:
    """The file's one line: curl reads the escaped quotes inside the quoted header value."""
    return HEADER_FORMAT % (key, token) + "\n"


def shell_commands() -> dict[str, list[str]]:
    """bash, and zsh where it is installed, each without the user's startup files."""
    shells = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        program = shutil.which(name)
        if program:
            shells[name] = [program, *options]
    return shells


@functools.cache
def checked_locales() -> tuple[str, ...]:
    """C and a UTF-8 locale that bash accepts here: en_US.UTF-8, as on macOS, or else C.UTF-8,
    as in a python:3.14-slim container, which has no en_US.UTF-8."""
    for name in ("en_US.UTF-8", "C.UTF-8"):
        probe = subprocess.run(
            [shutil.which("bash") or "bash", "--noprofile", "--norc", "-c", ":"],
            env={"PATH": "/usr/bin:/bin", "LANG": name, "LC_ALL": name},
            capture_output=True, text=True, timeout=30, check=False,
        )
        if probe.returncode == 0 and not probe.stderr:
            return ("C", name)
    return ("C",)


def run_key_lines(command: list[str], script: str, home: str, *typed: str, locale: str = "C"):
    """Run `script` with `command` in the temporary `home`, `typed` as its lines of input."""
    return subprocess.run(
        [*command, script], input="".join(f"{line}\n" for line in typed), capture_output=True,
        text=True, encoding="utf-8",
        env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": locale, "LC_ALL": locale}, cwd=home,
        timeout=30, check=False,
    )


def old_key_file(home: str, text: str) -> Path:
    """A key file that an earlier run left, readable only by the user."""
    target = Path(home, ".config", "brane-trello", "trello.curl")
    target.parent.mkdir(parents=True, mode=0o700)
    target.write_text(text, encoding="utf-8")
    target.chmod(0o600)
    return target


def last_report(stdout: str) -> str:
    """What the key lines print after their last prompt: the file written, or nothing saved."""
    ends = [stdout.rfind(prompt) + len(prompt) for prompt in (KEY_PROMPT, TOKEN_PROMPT)
            if prompt in stdout]
    return stdout[max(ends):].removeprefix("\n") if ends else stdout
