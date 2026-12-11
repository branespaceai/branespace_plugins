"""Shared facts and parsers for the ActiveCampaign skill tests.

The constants here are the single test-side statement of the command policy. Every document is
checked against them, so a change to the allowed forms has to change this file, policy.py, the
documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "activecampaign"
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

PLUGIN_ID = "ai.branespace.skill.activecampaign"
SKILL_NAME = "activecampaign"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, fourteen fixed arguments, then CONFIG.
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "90", "--max-filesize", "700000", "-K", "CONFIG",
)
CONFIG_INDEX = PREFIX.index("CONFIG")

# The account's API address: exactly https://, one lower-case ASCII label of 1 to 63 letters,
# digits and hyphens that starts and ends with a letter or a digit and has no two hyphens in a
# row, and .api-us1.com. API is the documents' placeholder for it.
API = "API"
API_HOST = ".api-us1.com"
ACCOUNT = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
VERSION_PATH = "/api/3/"

# Each form's route after API and /api/3/, in the documented order. Reads are GETs; the creates
# and notes post one body, and the two updates send one body with -X PUT.
ROUTES = {
    "ME": "users/me",
    "USERS": "users?limit=100",
    "PIPELINES": "dealGroups?limit=100",
    "SEARCH_CONTACTS": "contacts?limit=20",
    "CONTACT": "contacts/CONTACT_ID",
    "CONTACT_NOTES": "contacts/CONTACT_ID/notes",
    "SEARCH_DEALS": "deals?filters%5Bsearch_field%5D=all&limit=20",
    "DEAL": "deals/DEAL_ID",
    "DEAL_NOTES": "deals/DEAL_ID/notes",
    "CREATE_CONTACT": "contacts",
    "UPDATE_CONTACT": "contacts/CONTACT_ID",
    "CREATE_DEAL": "deals",
    "UPDATE_DEAL": "deals/DEAL_ID",
    "ADD_CONTACT_NOTE": "contacts/CONTACT_ID/notes",
    "ADD_DEAL_NOTE": "deals/DEAL_ID/notes",
}
FORMS = tuple(ROUTES)
SEARCHES = ("SEARCH_CONTACTS", "SEARCH_DEALS")
UPDATES = ("UPDATE_CONTACT", "UPDATE_DEAL")
# The writes whose refusal ActiveCampaign's reference ties to an error before any change.
CREATES = ("CREATE_CONTACT", "CREATE_DEAL", "ADD_CONTACT_NOTE", "ADD_DEAL_NOTE")
WRITES = ("CREATE_CONTACT", "UPDATE_CONTACT", "CREATE_DEAL", "UPDATE_DEAL", "ADD_CONTACT_NOTE",
          "ADD_DEAL_NOTE")
READS = tuple(form for form in FORMS if form not in WRITES)
# The lists that a later page reads with &offset=N appended to the same URL; at most 4 pages.
OFFSETS = {
    "USERS": ("100", "200", "300"),
    "SEARCH_CONTACTS": ("20", "40", "60"),
    "SEARCH_DEALS": ("20", "40", "60"),
}
MAX_PAGES = 4
# The one --url-query value of a search: its fixed name, then TEXT.
QUERY_NAMES = {"SEARCH_CONTACTS": "search=", "SEARCH_DEALS": "filters%5Bsearch%5D="}
# The name each write's body has in SKILL.md's tails and Request bodies.
BODY_NAMES = {
    "CREATE_CONTACT": "CONTACT_BODY",
    "UPDATE_CONTACT": "CONTACT_UPDATE_BODY",
    "CREATE_DEAL": "DEAL_BODY",
    "UPDATE_DEAL": "DEAL_UPDATE_BODY",
    "ADD_CONTACT_NOTE": "NOTE_BODY",
    "ADD_DEAL_NOTE": "NOTE_BODY",
}


def _tail(form: str) -> tuple[str, ...]:
    url = API + VERSION_PATH + ROUTES[form]
    if form in SEARCHES:
        return ("--url-query", QUERY_NAMES[form] + "TEXT", url)
    if form in UPDATES:
        return ("-X", "PUT", "--json", BODY_NAMES[form], url)
    if form in WRITES:
        return ("--json", BODY_NAMES[form], url)
    return (url,)


TAILS = {form: _tail(form) for form in FORMS}

# IDs are 1 to 10 ASCII digits that do not start with 0.
ID = "[1-9][0-9]{0,9}"
URL_IDS = ("CONTACT_ID", "DEAL_ID")

MARKER_PREFIX = "[branespace-activecampaign:"
MARKER = MARKER_PREFIX + "MARKER]"
MARKER_PATTERN = re.compile(re.escape(MARKER_PREFIX) + "[0-9a-f]{32}]")
# The documents' examples carry the placeholder MARKER, never a marker that could be copied: the
# check of an unclear write matches the marker's 32 hexadecimal characters, so a copied marker
# would match an earlier write. The tests fill in this one before checking an example.
EXAMPLE_MARKER = MARKER_PREFIX + "0123456789abcdef" * 2 + "]"


def with_example_marker(arguments: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """A documented example with the placeholder marker filled in, as the Agent would."""
    return tuple(argument.replace(MARKER, EXAMPLE_MARKER) for argument in arguments)
# A new deal's description and a note as SKILL.md writes them: the agreed text, a blank line and
# the marker.
MARKED_TEXT = "TEXT\n\n" + MARKER
CONTACT_KEYS = ("email", "firstName", "lastName", "phone")
CONTACT_UPDATE_KEYS = ("firstName", "lastName", "phone")
DEAL_KEYS = ("title", "description", "contact", "value", "currency", "group", "stage", "owner")
DEAL_UPDATE_KEYS = ("title", "value", "stage", "owner")
NOTE_KEYS = ("note",)
# The five bodies with their placeholders, in the documented key order.
BODIES = {
    "CONTACT_BODY": {"contact": {"email": "EMAIL", "firstName": "FIRST_NAME",
                                 "lastName": "LAST_NAME", "phone": "PHONE"}},
    "CONTACT_UPDATE_BODY": {"contact": {"firstName": "FIRST_NAME", "lastName": "LAST_NAME",
                                        "phone": "PHONE"}},
    "DEAL_BODY": {"deal": {"title": "TITLE", "description": MARKED_TEXT, "contact": "CONTACT_ID",
                           "value": 0, "currency": "CURRENCY", "group": "PIPELINE_ID",
                           "stage": "STAGE_ID", "owner": "USER_ID"}},
    "DEAL_UPDATE_BODY": {"deal": {"title": "TITLE", "value": 0, "stage": "STAGE_ID",
                                  "owner": "USER_ID"}},
    "NOTE_BODY": {"note": {"note": MARKED_TEXT}},
}

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192
MAX_SEARCH = 100
MAX_EMAIL = 254
MAX_NAME = 100
MAX_PHONE = 40
MAX_TITLE = 200
MAX_NOTE = 1500
MAX_DESCRIPTION = 900
MAX_VALUE = 2147483647

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup, and in an
# interactive terminal it reads `!` as a history reference, so the lines hold none.
CONFIG_HOME = "~/.config/brane-activecampaign"
CONFIG_FILE = CONFIG_HOME + "/activecampaign.curl"
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 90 --max-filesize 700000 -K {CONFIG_FILE} "
    "https://ACCOUNT.api-us1.com/api/3/users/me"
)
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# The letters are listed one by one: under bash 3.2 and a UTF-8 locale a range such as A-Z also
# matches accented letters.
KEY_CHARACTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-"
# What the key lines show when they wait for the key.
KEY_PROMPT = "ActiveCampaign API key (hidden), then Return: "
# Written in one block, in this order, inside `(` and `)`: the shell reads the whole pasted block
# before it runs any line, so `read -rs` waits for the key even in a shell that runs pasted lines
# one at a time (macOS's bash 3.2). The block is a subshell, so the key and the umask end with it
# however it ends, Control-C included (zsh skips the rest of a brace group then), and its first
# line turns off tracing and exporting and drops variables of the same names. Its second line turns
# off job control, makes Control-Z do nothing, drops an inherited DEBUG trap and turns off core
# files, in the block only: stopped at the prompt and resumed with `fg`, the block would wait with
# the terminal showing what is pasted; with zsh's POSIX_JOBS, zsh refuses the trap and ends the
# block before its prompt (and `read` would fail there); a DEBUG trap inherited through `set -T` or
# extdebug gives the terminal back to the user's shell after `mkdir` and `chmod` in bash 5.1 and
# 5.2, which stops the block at its prompt, and in any bash it would get the key from `$_` before
# the save line's `chmod`; and where the user's shell allows core files, Control-\ after the read
# would leave one that holds the key. The key is read in a loop that shows its prompt and asks again
# until it has read at least 20 of the listed characters and nothing else (bash with nocasematch
# also lets through a few letters whose lowercase form is listed, such as the Kelvin sign): after an
# empty line, so the Return that the user presses after pasting the block is harmless whether or not
# the shell is already running it, and after `fg`, typed when Control-Z seemed to do nothing, or a
# line of the block pasted a second time, which would otherwise end the block and leave the key
# pasted next, or the rest of the block, to the user's shell. When `read` fails (Control-D), the
# loop clears what it read, which zsh keeps from a line ended by Control-D, and ends. After the
# loop, `trap - TSTP` lets Control-Z stop the block again: zsh lets `rm` and `chmod` stop at
# Control-Z while the block ignores it, which leaves the block spinning. The key is read without
# echo, checked and written by the shell's own printf, so it is in no command line, no history and
# no other process's argv. `command rm -f` removes an old file or a link in its place first, past
# any `rm` alias or function of the user's shell, `>|` writes even when the shell's noclobber option
# is set, and a failed step clears the name, so the last printf reports that no key was saved.
KEY_LINES = (
    "(",
    "set +x +a; unset AC_KEY AC_FILE",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    f'AC_KEY=; while [ -z "$AC_KEY" ]; do printf \'{KEY_PROMPT}\'; '
    "read -rs AC_KEY || { AC_KEY=; break; }; printf '\\n'; "
    f'case "$AC_KEY" in *[^{KEY_CHARACTERS}]*) AC_KEY= ;; esac; '
    "[ ${#AC_KEY} -ge 20 ] || AC_KEY=; done",
    "trap - TSTP",
    '[ -n "$AC_KEY" ] && AC_FILE=activecampaign.curl || AC_FILE=',
    f'[ -n "$AC_FILE" ] && command rm -f {CONFIG_HOME}/"$AC_FILE" && printf \'header = "Api-Token: '
    f'%s"\\n\' "$AC_KEY" >| {CONFIG_HOME}/"$AC_FILE" && chmod 600 {CONFIG_HOME}/"$AC_FILE" || '
    "AC_FILE=",
    "printf 'ActiveCampaign key file: %s\\n' \"${AC_FILE:-none; this key was not saved}\"",
    ")",
)
# The check of step 5 lists the two folders and the file themselves, so that a link shows.
LIST_LINE = f"ls -ld ~/.config {CONFIG_HOME} {CONFIG_FILE}"
REMOVE_LINE = f"rm -f {CONFIG_FILE}"
USER_TERMINAL_LINES = frozenset(
    {
        "curl --version",
        "command -v curl",
        ENV_LINE,
        *KEY_LINES,
        LIST_LINE,
        CHECK_LINE,
        REMOVE_LINE,
    }
)
# The folders that CURL is never under, in the order the documents name them: other accounts,
# other computers or removable disks can fill them, or they lead into such folders.
CURL_REFUSED_FOLDERS = (
    "/tmp", "/private", "/var", "/dev", "/proc", "/mnt", "/Volumes", "/System/Volumes",
    "/Network", "/net", "/media", "/run/media", "/run/lock", "/run/shm", "/Users/Shared",
    "/Library/Caches", "/Library/AppStore",
)
# README.md's local install lines, from Core's plugin workspace guide; not part of the setup.
_ROOTS = ' --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"'
INSTALL_LINES = frozenset(
    f'branespace plugins {verb} {PLUGIN_ID} --home "$BRANESPACE_DEV_HOME"{roots}'
    for verb, roots in (("install", _ROOTS), ("enable", ""), ("activate", _ROOTS))
)

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
# Letters that Unicode classes as Lo but that show nothing: the Hangul fillers.
_INVISIBLE_LETTERS = frozenset(
    {"\N{HANGUL CHOSEONG FILLER}", "\N{HANGUL JUNGSEONG FILLER}", "\N{HANGUL FILLER}",
     "\N{HALFWIDTH HANGUL FILLER}"}
)
# Marks and symbols that show nothing: the combining grapheme joiner, the Khmer inherent vowels,
# the Mongolian free variation selectors, every variation selector, the blank Braille pattern,
# the Khitan small script filler and the musical null notehead. The list is best-effort: the
# Agent's rule to point out every character that is not plain ASCII stays the backstop.
_INVISIBLE_MARKS = frozenset(
    {
        "\N{COMBINING GRAPHEME JOINER}", "\U000017b4", "\U000017b5",
        "\N{BRAILLE PATTERN BLANK}", "\U00016fe4", "\U0001d159",
        *map(chr, range(0x180B, 0x1810)),
        *map(chr, range(0xFE00, 0xFE10)),
        *map(chr, range(0xE0100, 0xE01F0)),
    }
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
    """The items of a numbered list, each joined into one normalized line."""
    items: dict[int, str] = {}
    current = None
    for line in text.splitlines():
        match = re.match(r"([0-9]+)\. (.*)", line)
        if match:
            current = int(match[1])
            items[current] = match[2]
        elif line.startswith("   ") and current is not None:
            items[current] += " " + line.strip()
        elif line.strip():
            current = None
    return {number: normalized(item) for number, item in items.items()}


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def hidden_characters(text: str) -> list[str]:
    """Control, format, private-use, surrogate, unassigned and separator characters apart from
    the ASCII space, the invisible Hangul fillers and the invisible marks above, every variation
    selector included. Line breaks count too: the callers allow them where SKILL.md does."""
    return [
        character
        for character in text
        if (character != " " and unicodedata.category(character)[0] in {"C", "Z"})
        or character in _INVISIBLE_LETTERS
        or character in _INVISIBLE_MARKS
    ]


def compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def marked(text: str, marker: str) -> str:
    """A new deal's description or a note: the agreed text, a blank line and the marker."""
    return text + "\n\n" + MARKER_PREFIX + marker + "]"


def url(form: str, api: str = API, *, offset: str | None = None, **ids: str) -> str:
    """The URL of one form at the given address, with its IDs and a later page's offset."""
    route = ROUTES[form]
    for name, value in ids.items():
        if name not in URL_IDS or name not in route:
            raise KeyError(name)
        route = route.replace(name, value)
    if offset is not None:
        route += "&offset=" + offset
    return api + VERSION_PATH + route


def request(
    form: str, *, curl: str = "CURL", config: str = "CONFIG", api: str = API,
    value: str | None = None, offset: str | None = None, **ids: str,
) -> tuple[str, ...]:
    """A whole argument list for one form; value is a search's --url-query value or a write's
    body, by default the placeholder of the form."""
    head = (curl, *PREFIX[1:CONFIG_INDEX], config)
    target = url(form, api, offset=offset, **ids)
    if form in SEARCHES:
        return (*head, "--url-query", QUERY_NAMES[form] + "TEXT" if value is None else value,
                target)
    body = BODY_NAMES.get(form) if value is None else value
    if form in UPDATES:
        return (*head, "-X", "PUT", "--json", body, target)
    if form in WRITES:
        return (*head, "--json", body, target)
    if value is not None:
        raise ValueError(f"{form} takes no value")
    return (*head, target)


_CLAUSE_START = re.compile(r'[.;:]"?\s')
_NEGATION = re.compile(r"\b(?:never|not|no|none|nor|neither|without|cannot)\b|n't", re.I)


def clause_before(text: str, word: str, start: int = 0) -> str:
    """The clause that ends with the first `word` at or after start, from the last '.', ';' or
    ':' before it."""
    end = text.index(word, start) + len(word)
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
        "--max-time", "--max-filesize", "-K", "--json", "--url-query", "--version",
    }
)
# Query and body keys the skill never sends, counted where a document names them as code.
FORBIDDEN_KEYS = frozenset(
    {
        "fields", "tags", "lists", "form", "orgid", "organization", "allowNullEmail", "ip4",
        "whatsapp_id", "channelIdentities", "percent", "mentionStrings", "listId", "include",
        "exclude", "ids", "email_like", "orders", "id_greater",
    }
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
# The one method change the forms use, written as one argument pair or as a list of arguments.
_PUT = re.compile(r"-X`?,? `?PUT\b")
# Older API versions, the developer settings, whose reply holds the key and whose POST replaces
# it, the upsert route, and routes outside the forms that change lists, tags, consent, custom
# fields or automations, or reach other features. Documentation pages are no routes.
_ROUTE = re.compile(
    r"/admin/api\.php|/api/[0-9]+/(?<!/api/3/)|/settings/developer|/contact/sync|/import/"
    r"|/(?:contactTags|contactLists|contactAutomations|campaigns|messages|automations|lists"
    r"|tags|fieldValues|fields|dealCustomFieldMeta|accounts|accountContacts|dealTasks"
    r"|dealStages|webhooks|groups)(?![\w-])|(?<![\w}])/notes\b|/api/3/notes\b"
)
_DOC_URL = re.compile(r"https://(?:developers|www)\.activecampaign\.com/\S*")
_HOST = re.compile(r"\b(?:[a-z0-9-]+\.)?activehosted\.com\b|\bapi-(?!us1\b)[a-z]{2}[0-9]+\.com\b")
_SCHEME = re.compile(r"(?<![\w.+-])(?:file|ftp|gopher|dict|ldap|telnet|wss?)://|http://")
_AT_FILE = re.compile(
    r"(?:-H|--json|-d|--data[a-z-]*|-T|-F|-K|--variable|--url-query)\s+[A-Za-z_]*@"
)
_KEY_SPAN = re.compile(r'`"?([A-Za-z_][A-Za-z0-9_-]*)"?`')


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, routes, hosts, schemes and body keys outside fences.

    `command -v`, `read -rs`, `ls -ld`, `rm -f` and `mkdir -p` are commands the user runs in
    their own terminal, `[ -n` is the shell's test, `set -T` a shell option and `ulimit -c` a
    shell limit that the setup names, not curl options. `-X PUT` is the one method change of the
    two updates; any other `-X` counts.
    """
    text = prose(text)
    for command, plain in (
        ("command -v", "command"), ("read -rs", "read"), ("ls -ld", "ls"), ("rm -f", "rm"),
        ("mkdir -p", "mkdir"), ("[ -n", "["), ("set -T", "set"), ("ulimit -c", "ulimit"),
    ):
        text = text.replace(command, plain)
    text = _PUT.sub("PUT", text)
    routes = _DOC_URL.sub("", text)
    counted: Counter = Counter()
    for option in _OPTION.findall(text):
        if option not in ALLOWED_OPTIONS and not _FILE_MODE.fullmatch(option):
            counted[option] += 1
    for pattern, source in ((_ROUTE, routes), (_HOST, text), (_SCHEME, text)):
        for match in pattern.finditer(source):
            counted[match.group(0)] += 1
    for _ in _AT_FILE.findall(text):
        counted["@file"] += 1
    for key in _KEY_SPAN.findall(text):
        if key in FORBIDDEN_KEYS:
            counted["`" + key + "`"] += 1
    return counted
