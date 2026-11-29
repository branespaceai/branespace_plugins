"""Shared facts and parsers for the OneDrive and SharePoint skill tests.

The constants here are the single test-side statement of the request policy.
Every document is checked against them, so a change to the allowed requests
has to change this file, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "onedrive"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"
DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)

PLUGIN_ID = "ai.branespace.skill.onedrive"
SKILL_NAME = "onedrive"
DISPLAY_NAME = "OneDrive and SharePoint files"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

GRAPH = "https://graph.microsoft.com/v1.0/"
SELECT = "$select=id,name,size,lastModifiedDateTime,file,folder,package,parentReference"
DRIVE_SELECT = "$select=id,name,driveType"
TOP = "$top=25"
CONFLICT = "@microsoft.graph.conflictBehavior=fail"
CONTENT_TYPE = "Content-Type: text/plain"
READ_LIMIT_BYTES = 65536
REPLY_LIMIT_BYTES = 700000
MAX_TEXT_BYTES = 4000
MAX_ARGUMENT_BYTES = 8192
MAX_ARGUMENTS = 128
MAX_WORDS = 100
MAX_NAME = 100
TEXT_MIME_TYPES = ("text/plain", "text/markdown", "text/csv", "application/json")


def _prefix(config: str, *, content: bool = False) -> tuple[str, ...]:
    redirects = ("-L", "--max-redirs", "1") if content else ("--max-redirs", "0")
    size = str(READ_LIMIT_BYTES) if content else str(REPLY_LIMIT_BYTES)
    return (
        "CURL",
        "-q",
        "--proto",
        "=https",
        "--proto-redir",
        "=https",
        *redirects,
        "-sS",
        "--fail-with-body",
        "--max-time",
        "90",
        "--max-filesize",
        size,
        "-K",
        config,
    )


READ_PREFIX = _prefix("READ_CONFIG")
CONTENT_PREFIX = _prefix("READ_CONFIG", content=True)
UPLOAD_PREFIX = _prefix("UPLOAD_CONFIG")
PREFIXES = (READ_PREFIX, CONTENT_PREFIX, UPLOAD_PREFIX)
VERSION_ARGUMENTS = ("CURL", "--version")

TAILS = {
    "my drive": ("--url-query", DRIVE_SELECT, GRAPH + "me/drive"),
    "find site": (GRAPH + "sites/HOST:/SITE_PATH",),
    "list libraries": ("--url-query", DRIVE_SELECT, GRAPH + "sites/SITE_ID/drives"),
    "list top folder": (
        "--url-query",
        SELECT,
        "--url-query",
        TOP,
        GRAPH + "drives/DRIVE_ID/root/children",
    ),
    "list folder": (
        "--url-query",
        SELECT,
        "--url-query",
        TOP,
        GRAPH + "drives/DRIVE_ID/items/ITEM_ID/children",
    ),
    "search drive": (
        "--url-query",
        SELECT,
        "--url-query",
        TOP,
        GRAPH + "drives/DRIVE_ID/root/search(q='WORDS')",
    ),
    "read details": ("--url-query", SELECT, GRAPH + "drives/DRIVE_ID/items/ITEM_ID"),
    "read text file": (GRAPH + "drives/DRIVE_ID/items/ITEM_ID/content",),
    "check name": ("--url-query", SELECT, GRAPH + "me/drive/items/FOLDER_ID:/NAME"),
    "upload text file": (
        "-X",
        "PUT",
        "-H",
        CONTENT_TYPE,
        "--url-query",
        CONFLICT,
        "--data-raw",
        "TEXT",
        GRAPH + "me/drive/items/FOLDER_ID:/NAME:/content",
    ),
}
TAIL_PREFIXES = {"read text file": CONTENT_PREFIX, "upload text file": UPLOAD_PREFIX}
WRITE_TAILS = frozenset({"upload text file"})


def prefix_for(label: str) -> tuple[str, ...]:
    return TAIL_PREFIXES.get(label, READ_PREFIX)


# The terminal lines the user runs, in this order, in README.md and setup.md alike.
ENV_CHECK = (
    "env | grep -oiE '^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir"
    "|curl_ca_bundle)='"
)
_RENEW = (
    "(umask 077 && set -o pipefail && ortie -a {account} token show | sed -n"
    " '1s/.*/header = \"Authorization: Bearer &\"/p' > ~/.config/brane-onedrive/{file})"
)
READ_RENEW = _RENEW.format(account="onedrive-read", file="read.curl")
UPLOAD_RENEW = _RENEW.format(account="onedrive-upload", file="upload.curl")
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body"
    " --max-time 90 --max-filesize 700000 -K ~/.config/brane-onedrive/read.curl --url-query"
    " '$select=id,name,driveType' https://graph.microsoft.com/v1.0/me/drive"
)
USER_TERMINAL_LINES = (
    "curl --version",
    "command -v curl",
    "brew install pimalaya/tap/ortie",
    "ortie --version",
    ENV_CHECK,
    "ortie -a onedrive-read auth get",
    "ortie -a onedrive-read token inspect",
    "ortie -a onedrive-upload auth get",
    "ortie -a onedrive-upload token inspect",
    "mkdir -p -m 700 ~/.config/brane-onedrive",
    "chmod 700 ~/.config/brane-onedrive",
    "ortie -a onedrive-read token refresh",
    READ_RENEW,
    "ortie -a onedrive-upload token refresh",
    UPLOAD_RENEW,
    "rm ~/.config/brane-onedrive/upload.curl",
    "ls -ld ~/.config/brane-onedrive ~/.config/brane-onedrive/read.curl",
    CHECK_LINE,
    "security delete-generic-password -s ortie -a onedrive-read",
    "security delete-generic-password -s ortie -a onedrive-upload",
    "secret-tool clear service ortie account onedrive-read",
    "secret-tool clear service ortie account onedrive-upload",
    "rm -f ~/.config/brane-onedrive/read.curl ~/.config/brane-onedrive/upload.curl",
)
CORE_LIFECYCLE_LINES = (
    re.compile(r"export BRANESPACE_(CORE|PLUGINS|HOME)=/absolute/path/to/[a-z_-]+"),
    re.compile(
        r'"\$BRANESPACE_CORE/\.venv/bin/branespace" plugins (install|enable|activate) '
        + re.escape(PLUGIN_ID)
        + r' --home "\$BRANESPACE_HOME"( --plugin-source-root "\$BRANESPACE_PLUGINS")?'
    ),
)
SETUP_MESSAGE = (
    "curl: /usr/bin/curl\n"
    "read token file: /Users/alice/.config/brane-onedrive/read.curl\n"
    "upload token file: /Users/alice/.config/brane-onedrive/upload.curl\n"
)
_SCOPE = "https://graph.microsoft.com/"
ACCOUNT_NAMES = ("onedrive-read", "onedrive-upload")
SCOPES = {
    "onedrive-read": [
        _SCOPE + "User.Read",
        _SCOPE + "Files.Read.All",
        _SCOPE + "Sites.Read.All",
        "offline_access",
    ],
    "onedrive-upload": [_SCOPE + "User.Read", _SCOPE + "Files.ReadWrite", "offline_access"],
}
CLIENT_IDS = {"onedrive-read": "READ-APP-CLIENT-ID", "onedrive-upload": "UPLOAD-APP-CLIENT-ID"}

_FENCE = re.compile(r"^```([a-z]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
_SPAN = re.compile(r"`([^`\n]+)`")
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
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
# /Users/Shared, the folder every account can write to, in any letter case, as above.
_CONFIG_PATH = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)(?!\.\.?/)[A-Za-z0-9._-]+/\.config/brane-onedrive/"
    r"(read|upload)\.curl"
)
_ID = r"[A-Za-z0-9][A-Za-z0-9!_-]{0,199}"
_GUID = r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}"
_HOST = r"[a-z0-9][a-z0-9-]{0,62}\.sharepoint\.com"
_PLACEHOLDERS = {
    "SITE_PATH": r"(?:sites|teams)/[A-Za-z0-9_-](?:[A-Za-z0-9._-]{0,98}[A-Za-z0-9_-])?",
    "SITE_ID": rf"{_HOST},{_GUID},{_GUID}",
    "DRIVE_ID": _ID,
    "ITEM_ID": _ID,
    "FOLDER_ID": _ID,
    "HOST": _HOST,
    "WORDS": r"[A-Za-z0-9._-]+(?:%20[A-Za-z0-9._-]+)*",
    "NAME": r"[A-Za-z0-9_-]+(?:%20[A-Za-z0-9_-]+)*\.(?:txt|md)",
    "TEXT": r".*",
}
_PLACEHOLDER = re.compile("(" + "|".join(sorted(_PLACEHOLDERS, key=len, reverse=True)) + ")")
_TOP = re.compile(r"\$top=(?:[1-9]|1[0-9]|2[0-5])")
_CONFIG_PLACEHOLDERS = ("READ_CONFIG", "UPLOAD_CONFIG")
# Unicode major classes C and Z: control (apart from the newline), format, private-use,
# surrogate and unassigned characters, and separators (apart from the ASCII space).
_HIDDEN_MAJOR_CATEGORIES = "CZ"
_VISIBLE_SPACING = "\n "
# Quotation marks of any kind: Unicode's Quotation_Mark characters and look-alikes such as primes,
# the ditto mark and the ornamental quotes. The approval dialog shows each argument in double
# quotes, one space apart, and shows these marks without a backslash, apart from the ASCII `"`,
# so two of them with only spaces between them can look like the end of one argument and the
# start of another.
QUOTE_MARKS = frozenset(
    "\"'\u00ab\u00bb\u2018\u2019\u201a\u201b\u201c\u201d\u201e\u201f\u2039\u203a\u2e42"
    "\u300c\u300d\u300e\u300f\u301d\u301e\u301f\ufe41\ufe42\ufe43\ufe44\uff02\uff07\uff62\uff63"
    "\u02ba\u02bc\u02dd\u02ee\u05f3\u05f4\u2032\u2033\u2035\u2036\u3003\u275b\u275c\u275d\u275e"
    "\U0001f676\U0001f677\U0001f678"
)
# Characters that show as a gap between two quotation marks: any space, including a line or
# paragraph separator, which the dialog does not escape. A line break shows as `\n` and ends the
# gap; an invisible format character neither shows nor ends it.
_GAP_SPACES = frozenset({"Zs", "Zl", "Zp"})


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_tags(text: str) -> list[str]:
    return [lang for lang, _ in _FENCE.findall(text)]


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def prose(text: str) -> str:
    """Return the text with every fenced block removed."""
    return _FENCE.sub("", text)


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def sh_lines(path: Path) -> list[str]:
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


# --- Forbidden-mention inventory -------------------------------------------------------------

# curl options that no request form uses. `-L` is allowed in one form, so only its long
# spelling is listed.
FORBIDDEN_OPTIONS = frozenset(
    {
        *("-o", "-O", "--output", "-T", "--upload-file", "-d", "--data", "--data-binary"),
        *("--data-urlencode", "--json", "-F", "--form", "-v", "--verbose", "--trace"),
        *("--trace-ascii", "-D", "--dump-header", "-i", "--include", "-w", "--write-out"),
        *("--libcurl", "-c", "--cookie-jar", "-b", "--cookie", "-k", "--insecure", "--cacert"),
        *("--capath", "-x", "--proxy", "--noproxy", "--resolve", "--connect-to", "-:", "--next"),
        *("-Z", "--parallel", "--retry", "--location-trusted", "--location", "--variable", "-G"),
        *("--get", "-r", "--range", "--url", "-u", "--user", "--oauth2-bearer"),
    }
)
# Graph routes that no request form uses.
FORBIDDEN_ROUTES = frozenset(
    {
        *("/me/drive/recent", "/me/drive/sharedWithMe", "/shares/", "/permissions", "/invite"),
        *("/createLink", "/copy", "/restore", "/versions", "/delta", "/createUploadSession"),
        *("/thumbnails", "/preview", "/lists", "/users", "/me/messages", "/beta/"),
        "/me/drive/search",
    }
)
# Ortie v3.0.0's command words (src/cli.rs) that can sign in or print a token. In prose, "Ortie
# account" names an account, not the `account` command, so that word is left out here.
ORTIE_COMMAND_WORDS = frozenset({"auth", "token", "repl", "mcp"})
# Programs the Agent never runs; a span naming one with words after it is a command.
_TOOLS = ("ortie", "security", "secret-tool", "sed")
_METHOD = re.compile(r"-X [A-Z]+")
_PROSE_ORTIE = re.compile(r"(?<![\w./-])[Oo]rtie\s+(?:-a\s+\S+\s+)?([a-z][a-z-]*)")


def names_forbidden(span: str) -> bool:
    """True when a backticked span names a forbidden option, method, route or tool command."""
    span = normalized(span)
    words = span.split()
    if words[0] in _TOOLS:
        return len(words) > 1
    if span in FORBIDDEN_OPTIONS or span in FORBIDDEN_ROUTES:
        return True
    return bool(_METHOD.fullmatch(span)) and span != "-X PUT"


def forbidden_mentions(text: str) -> Counter:
    """Count the mentions outside fenced blocks that name something the Agent never runs.

    A mention is a backticked span, or plain text where "ortie" is followed by a command word
    that signs in or prints a token.
    """
    plain = prose(text)
    found = Counter(normalized(span) for span in _SPAN.findall(plain) if names_forbidden(span))
    for match in _PROSE_ORTIE.finditer(_SPAN.sub(" ~ ", plain)):
        if match.group(1) in ORTIE_COMMAND_WORDS:
            found["ortie " + match.group(1)] += 1
    return found


# --- Request classification ------------------------------------------------------------------


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the label of one documented request, or raise AssertionError."""
    given = tuple(arguments)
    arguments = config_placeholders(curl_placeholder(given))
    if arguments == VERSION_ARGUMENTS:
        return "version"
    if arguments and _ENV_ASSIGNMENT.match(arguments[0]):
        raise AssertionError(f"environment assignment {arguments[0]!r} in {arguments!r}")
    if not arguments or arguments[0] != "CURL":
        raise AssertionError(f"request does not start with curl's path: {arguments!r}")
    if len(arguments) > MAX_ARGUMENTS:
        raise AssertionError(f"more than {MAX_ARGUMENTS} arguments: {arguments!r}")
    for argument in arguments:
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            raise AssertionError(f"argument over {MAX_ARGUMENT_BYTES} bytes in {arguments!r}")
    for prefix in PREFIXES:
        if arguments[: len(prefix)] == prefix:
            label, values = _classify_tail(arguments[len(prefix) :])
            if prefix != prefix_for(label):
                raise AssertionError(f"{label} must start with {prefix_for(label)!r}")
            # Each prefix ends with -K and its token file.
            _check_placeholders(given[0], given[len(prefix) - 1], values)
            return label
    raise AssertionError(f"request does not start with a fixed prefix: {arguments!r}")


def curl_placeholder(arguments: tuple[str, ...]) -> tuple[str, ...]:
    """Put the documents' placeholder CURL in place of curl's absolute path.

    The path never lies in a folder that other accounts or removable disks can fill. A first
    argument that is not curl's absolute path, or that has a "." or ".." part, stays as it is,
    and classify() refuses it.
    """
    program = arguments[0] if arguments else ""
    if not _CURL_PATH.fullmatch(program) or {".", ".."} & set(program.split("/")):
        return arguments
    if _SHARED_FOLDER.match(program):
        raise AssertionError(
            "curl never runs from a folder that other accounts or removable disks can fill: "
            + repr(program)
        )
    return ("CURL", *arguments[1:])


def config_placeholders(arguments: tuple[str, ...]) -> tuple[str, ...]:
    """Put READ_CONFIG or UPLOAD_CONFIG in place of a token file's path right after -K."""
    result = list(arguments)
    for index in range(1, len(result)):
        if result[index - 1] != "-K":
            continue
        match = _CONFIG_PATH.fullmatch(result[index])
        if match is not None:
            result[index] = "READ_CONFIG" if match.group(1) == "read" else "UPLOAD_CONFIG"
    return tuple(result)


def _pattern(template: str) -> re.Pattern[str]:
    parts = _PLACEHOLDER.split(template)
    regex = "".join(
        f"(?P<{part}>{part}|{_PLACEHOLDERS[part]})" if part in _PLACEHOLDERS else re.escape(part)
        for part in parts
    )
    return re.compile(regex, re.DOTALL)


def _check_placeholders(program: str, config: str, values: dict[str, str]) -> None:
    """The documents' placeholders never mix with real values.

    On a disk that ignores case, /usr/bin/env runs the system's curl for CURL, and a real curl
    reads a file named READ_CONFIG in the working folder as its options. So a command is either
    the documents' shape, with CURL and READ_CONFIG or UPLOAD_CONFIG, or a real command with
    curl's path, a token file's path and no placeholder left in its URL or body.
    """
    if program == "CURL":
        if config not in _CONFIG_PLACEHOLDERS:
            raise AssertionError(
                f"CURL is a placeholder; it goes only with a placeholder token file: {config!r}"
            )
        return
    if config in _CONFIG_PLACEHOLDERS:
        raise AssertionError(f"{config} is a placeholder; a real curl path needs the real file")
    left = sorted(name for name, value in values.items() if value == name)
    if left:
        raise AssertionError(f"a real command carries no placeholder: {left!r}")


def _classify_tail(tail: tuple[str, ...]) -> tuple[str, dict[str, str]]:
    for label, template in TAILS.items():
        if len(tail) != len(template):
            continue
        values: dict[str, str] = {}
        for argument, expected in zip(tail, template, strict=True):
            if expected == TOP:
                if not _TOP.fullmatch(argument):
                    break
                continue
            match = _pattern(expected).fullmatch(argument)
            if match is None:
                break
            values.update({key: value for key, value in match.groupdict().items() if value})
        else:
            _check_values(values)
            return label, values
    raise AssertionError(f"tail is not one of the allowed request forms: {tail!r}")


def _check_values(values: dict[str, str]) -> None:
    words = values.get("WORDS")
    if words not in (None, "WORDS") and len(words.replace("%20", " ")) > MAX_WORDS:
        raise AssertionError(f"WORDS must be 1 to {MAX_WORDS} characters: {words!r}")
    name = values.get("NAME")
    if name not in (None, "NAME") and len(name) > MAX_NAME:
        raise AssertionError(f"NAME must be at most {MAX_NAME} characters: {name!r}")
    site_path = values.get("SITE_PATH")
    if site_path not in (None, "SITE_PATH") and ".." in site_path:
        raise AssertionError(f"SITE_PATH never holds '..': {site_path!r}")
    if "TEXT" in values:
        check_text(values["TEXT"])


def check_text(text: str) -> None:
    """Check one file text against the documented plain-text form."""
    if text == "TEXT":
        return
    size = len(text.encode("utf-8"))
    if not 1 <= size <= MAX_TEXT_BYTES:
        raise AssertionError(f"TEXT must be 1 to {MAX_TEXT_BYTES} bytes, not {size}")
    if not text.strip():
        raise AssertionError("TEXT must hold visible text")
    if "\r" in text:
        raise AssertionError(f"TEXT must use real newlines only: {text!r}")
    pair = quote_pair(text)
    if pair is not None:
        raise AssertionError(f"TEXT holds the quote pair {pair!r}")
    hidden = [
        char
        for char in text
        if char not in _VISIBLE_SPACING
        and unicodedata.category(char)[0] in _HIDDEN_MAJOR_CATEGORIES
    ]
    if hidden:
        raise AssertionError(f"TEXT contains hidden characters {hidden!r}")
    # The review's fenced block does not wrap, so a run of spaces or of blank lines can push the
    # rest of the text out of view.
    if "   " in text or "\n\n\n" in text:
        raise AssertionError(f"three spaces or three line breaks in a row: {text!r}")


def quote_pair(text: str) -> str | None:
    """Return the first two quotation marks with only spaces between them, or None.

    `" "`, `' '` or a typographic pair such as U+201D, a space and U+201C all count; quotes
    around words, an empty `""` and quotes on either side of a line break do not.
    """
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
