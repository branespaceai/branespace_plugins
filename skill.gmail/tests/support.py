"""Shared facts and parsers for the Gmail skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed commands
has to change this file, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "gmail"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.gmail"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

ALLOWED_COMMANDS = (
    "gmail.search",
    "gmail.messages.search",
    "gmail.thread.get",
    "gmail.get",
    "gmail.labels.list",
    "gmail.drafts.list",
    "gmail.drafts.create",
)
ALLOWLIST_ARGUMENT = "--enable-commands-exact=" + ",".join(ALLOWED_COMMANDS)
READ_PREFIX = (
    "GOG",
    "--account=ACCOUNT",
    "--json",
    "--no-input",
    "--readonly",
    "--gmail-no-send",
    "--wrap-untrusted",
    ALLOWLIST_ARGUMENT,
)
DRAFT_PREFIX = tuple(argument for argument in READ_PREFIX if argument != "--readonly")
VERSION_ARGUMENTS = ("GOG", "--version")

TAILS = {
    "search threads": ("gmail", "search", "QUERY", "--max=10"),
    "search messages": ("gmail", "messages", "search", "QUERY", "--max=10"),
    "read thread": ("gmail", "thread", "get", "THREAD_ID", "--sanitize-content"),
    "read message": ("gmail", "get", "MESSAGE_ID", "--sanitize-content"),
    "list labels": ("gmail", "labels", "list"),
    "list drafts": ("gmail", "drafts", "list", "--max=10"),
    "create draft": (
        "gmail",
        "drafts",
        "create",
        "--to=TO",
        "--cc=CC",
        "--bcc=BCC",
        "--subject=SUBJECT",
        "--body=BODY",
    ),
}
DRAFT_OPTIONS = ("--to=", "--cc=", "--bcc=", "--subject=", "--body=", "--reply-to-message-id=")
# Quotation marks of any kind: Unicode's Quotation_Mark characters and look-alikes such as primes,
# the ditto mark and the ornamental quotes. The approval dialog shows each argument in double
# quotes, one space apart, and shows these marks without a backslash, apart from the ASCII `"`,
# so two of them with only spaces between them can look like the end of one argument and the
# start of another, such as a `--bcc=` in a copied reply subject.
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
_SCOPE = "https://www.googleapis.com/auth/"
SIGN_IN = (
    "gog auth add you@gmail.com --services gmail --readonly --gmail-scope readonly "
    f"--extra-scopes {_SCOPE}gmail.compose"
)
ALL_SKILLS = (
    "gog auth add you@gmail.com --services gmail,people,calendar,drive --readonly "
    f"--gmail-scope readonly --extra-scopes {_SCOPE}gmail.compose,{_SCOPE}contacts.readonly"
)
SIGN_IN_LINES = (SIGN_IN, ALL_SKILLS)
# The canonical sign-in rule block shared byte for byte by every gog skill,
# without its fenced ALL_SKILLS line.
SIGN_IN_RULE = """\
gog keeps one sign-in per account and OAuth client, so a later sign-in for
the same address replaces this one, and this one replaces an earlier one. To
use several gog skills with one account, sign in once with a line built by
this rule instead of each skill's own line:

1. After `--services`, list the service of each gog skill in use, in this
   order and separated by commas: `gmail` for Gmail, `people` for Google
   Contacts, `calendar` for Google Calendar and `drive` for Google Drive.
2. Always add `--readonly`.
3. With `gmail`, add `--gmail-scope readonly`.
4. Add `--extra-scopes` followed by, in this order and separated by commas,
   `https://www.googleapis.com/auth/gmail.compose` with `gmail` and
   `https://www.googleapis.com/auth/contacts.readonly` with `people`. Leave
   `--extra-scopes` out when neither applies.
5. Before signing in, check the line with `--json --dry-run` right after
   `gog`, as shown below.

For all four skills the line is:

Every skill's own line follows the same rule. `gmail.compose`, which the Gmail
skill needs for drafts, also permits sending, so leave `gmail` out unless the
Gmail skill is in use. The Gmail skill's no-send guards are gog
configuration, not part of the sign-in, so they stay in place.
"""
DRY_RUN = (
    "gog --json --dry-run auth add you@gmail.com --services gmail --readonly "
    f"--gmail-scope readonly --extra-scopes {_SCOPE}gmail.compose"
)
USER_TERMINAL_COMMANDS = (
    re.compile(r"gog --version"),
    re.compile(r"gog auth credentials \S+"),
    *(re.compile(re.escape(line)) for line in (SIGN_IN, ALL_SKILLS, DRY_RUN)),
    re.compile(r"gog config no-send set you@gmail\.com"),
    re.compile(r"gog config set gmail_no_send true"),
    re.compile(r"gog auth doctor --check"),
    re.compile(r"gog auth list"),
    re.compile(r"gog --account you@gmail\.com --readonly --gmail-no-send gmail labels list"),
)
ENV_CHECK = "env | grep -oE '^(GOG_[A-Z_]*|XDG_(CONFIG|DATA)_HOME)='"
_BRANESPACE = '"$BRANESPACE_CORE/.venv/bin/branespace" plugins'
_LIFECYCLE = 'ai.branespace.skill.gmail --home "$BRANESPACE_HOME"'
_SOURCE_ROOT = '--plugin-source-root "$BRANESPACE_PLUGINS"'
# The documented user-terminal lines that do not run gog: installing gog, the
# environment check, and the README's Core plugin lifecycle.
OTHER_TERMINAL_LINES = (
    re.compile(re.escape("brew install openclaw/tap/gogcli")),
    re.compile(re.escape("go install github.com/openclaw/gogcli/cmd/gog@latest")),
    re.compile(re.escape(ENV_CHECK)),
    re.compile(r"export BRANESPACE_(CORE|PLUGINS|HOME)=/absolute/path/to/[a-z_-]+"),
    *(
        re.compile(re.escape(line))
        for line in (
            f"{_BRANESPACE} install {_LIFECYCLE} {_SOURCE_ROOT}",
            f"{_BRANESPACE} enable {_LIFECYCLE}",
            f"{_BRANESPACE} activate {_LIFECYCLE} {_SOURCE_ROOT}",
        )
    ),
)
FORBIDDEN_PATHS = frozenset(
    {
        "*",
        "all",
        "send",
        "gmail",
        "gmail.send",
        "gmail.reply",
        "gmail.reply-all",
        "gmail.forward",
        "gmail.autoreply",
        "gmail.autoforward",
        "gmail.drafts",
        "gmail.drafts.send",
        "gmail.drafts.delete",
        "gmail.drafts.update",
        "gmail.drafts.get",
        "gmail.drafts.reply",
        "gmail.drafts.reply-all",
        "gmail.drafts.forward",
        "gmail.trash",
        "gmail.archive",
        "gmail.mark-read",
        "gmail.unread",
        "gmail.batch",
        "gmail.batch.delete",
        "gmail.batch.modify",
        "gmail.labels.create",
        "gmail.labels.modify",
        "gmail.labels.rename",
        "gmail.labels.delete",
        "gmail.labels.style",
        "gmail.messages.modify",
        "gmail.thread.modify",
        "gmail.settings",
        "gmail.filters",
        "gmail.forwarding",
        "gmail.delegates",
        "gmail.sendas",
        "gmail.vacation",
        "gmail.watch",
        "gmail.import",
        "gmail.track",
        "gmail.attachment",
        "gmail.raw",
        "auth",
        "login",
        "config",
        "api",
        "mcp",
    }
)
# Pure groups: gog runs nothing for them alone (no default subcommand in gog
# v0.42.0), so a span naming one alone only names a service or group.
_GROUP_PATHS = frozenset(
    {"gmail", "gmail.drafts", "gmail.batch", "people", "calendar", "drive", "contacts"}
)
FORBIDDEN_ARGUMENTS = frozenset(
    {
        "send",
        "reply",
        "reply-all",
        "forward",
        "autoreply",
        "delete",
        "trash",
        "archive",
        "modify",
        "mark-read",
        "unread",
        "update",
        "settings",
        "auth",
        "config",
        "api",
        "mcp",
        "-y",
    }
)
FORBIDDEN_FLAG_PREFIXES = (
    "--force",
    "--yes",
    "--attach",
    "--download",
    "--body-html",
    "--body-file",
    "--raw-file",
    "--reply-all",
    "--quote",
    "--from",
    "--access-token",
    "--client",
    "--home",
    "--dry-run",
    "--enable-commands=",
    "--disable-commands",
    "--include-body",
    "--full",
    "--thread-id",
)

_FENCE = re.compile(r"^```([a-z]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
# A backticked span; it may wrap onto the next line but not cross a blank line.
_SPAN = re.compile(r"`((?:[^`\n]|\n(?!\n))+)`")
_COMMAND_WORD = re.compile(r"[a-z][a-z-]*")
# Every root command of gog v0.42.0 (internal/cmd/root.go): its name, then its
# aliases. _TOP_LEVEL maps each spelling to the name, so `mail` is `gmail`.
_ROOT_COMMANDS = (
    "send",
    "ls list",
    "search find",
    "open browse",
    "download dl",
    "upload up put",
    "login",
    "logout",
    "status st",
    "me",
    "whoami who-am-i",
    "auth",
    "backup",
    "batch",
    "groups group",
    "admin",
    "drive drv",
    "docs doc",
    "slides slide",
    "calendar cal",
    "maps map",
    "classroom class",
    "time",
    "update",
    "gmail mail email",
    "chat",
    "contacts contact",
    "tasks task",
    "people person",
    "keep",
    "sheets sheet",
    "forms form",
    "sites site",
    "meet meeting",
    "zoom",
    "appscript script apps-script",
    "analytics ga",
    "searchconsole gsc search-console webmasters",
    "adsense",
    "youtube yt",
    "photos photo",
    "api",
    "config",
    "schema help-json helpjson",
    "mcp",
    "version",
    "completion",
    "__complete",
)
_TOP_LEVEL = {
    spelling: names.split()[0] for names in _ROOT_COMMANDS for spelling in names.split()
}
# The skill's own gog service; a `gog <word>` naming any other one is a mention.
_OWN_SERVICE = "gmail"
# Options whose separate value is skipped whatever it looks like.
_ACCOUNT_OPTIONS = frozenset({"-a", "--acct", "--account"})
# The lower-case start of a word, and what may not follow it in a command word:
# a word character, "@", "/", "=", or a colon with more text after it. Anything
# else, such as "." or a trailing colon in "gog gmail send:", is punctuation.
_LEADING_WORD = re.compile(r"[a-z_][a-z_-]*")
_JOINED = re.compile(r"[\w@/=]|:.")
# A prose word that is "gog", possibly after punctuation such as "(" or "**",
# but not part of a path, file name or longer word.
_PROSE_GOG = re.compile(r"[^\w./-]*gog")
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_GOG_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*gog")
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
_ID = re.compile(r"[0-9A-Za-z]+")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def normalized(text: str) -> str:
    return " ".join(text.split())


def _skip_options(words: list[str]) -> list[str]:
    """Drop the options, and each option's separate value, that start the words after "gog".

    A separate value is the word after `-a`, `--acct` or `--account`, or a word
    after any other option that does not start with "-" and contains @, = or /.
    """
    index = 0
    while index < len(words) and words[index].startswith("-"):
        option = words[index]
        index += 1
        value = words[index] if index < len(words) else "-"
        if "=" not in option and not value.startswith("-") and (
            option in _ACCOUNT_OPTIONS or any(mark in value for mark in "@=/")
        ):
            index += 1
    return words[index:]


def _path_words(words: list[str]) -> list[str]:
    """Return the leading command words; trailing punctuation, such as a colon, ends the path."""
    path: list[str] = []
    for word in words:
        match = _LEADING_WORD.match(word)
        if match is None:
            break
        bare, rest = match.group(), word[match.end() :]
        if not (_COMMAND_WORD.fullmatch(bare) or (not path and bare in _TOP_LEVEL)):
            break
        if _JOINED.match(rest):
            break
        path.append(bare)
        if rest:
            break
    return path


def command_path(span: str) -> str:
    """Return the dotted gog command path a span names, or ''.

    After a leading "gog", options and their values are skipped and the next
    word starts the path. Otherwise the path starts at the span's first gog
    root word. A root word is written as its root name, and the path continues
    while the words look like subcommands.
    """
    words = span.split()
    if words[:1] == ["gog"]:
        words = _skip_options(words[1:])
    else:
        start = next((i for i, word in enumerate(words) if word in _TOP_LEVEL), None)
        words = [] if start is None else words[start:]
    path = _path_words(words)
    if path:
        path[0] = _TOP_LEVEL.get(path[0], path[0])
    return ".".join(path)


def names_forbidden_command(span: str) -> bool:
    """True when the span names a gog command that is neither allowed nor a pure group.

    A span that starts with "gog" and names any service other than Gmail always
    counts, including a command that a later gog version adds.
    """
    path = command_path(span)
    if not path:
        return False
    if span.split()[:1] == ["gog"] and path.split(".")[0] != _OWN_SERVICE:
        return True
    return path not in ALLOWED_COMMANDS and path not in _GROUP_PATHS


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden gog commands named outside fenced blocks.

    Backticked spans count with their whitespace normalized. In plain text,
    every "gog" is examined on its own: after any options and their values,
    its first word must be a gog root command for the words to count, as
    "gog" followed by those words.
    """
    prose = _FENCE.sub("", text)
    mentions = Counter(
        normalized(span) for span in _SPAN.findall(prose) if names_forbidden_command(span)
    )
    words = _SPAN.sub(" ` ", prose).split()
    for index, word in enumerate(words):
        if not _PROSE_GOG.fullmatch(word):
            continue
        command = _path_words(_skip_options(words[index + 1 :]))
        if command and command[0] in _TOP_LEVEL:
            phrase = " ".join(("gog", *command))
            if names_forbidden_command(phrase):
                mentions[phrase] += 1
    return mentions


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the allowlist path of one documented request, or raise AssertionError."""
    arguments = gog_placeholder(tuple(arguments))
    if arguments == VERSION_ARGUMENTS:
        return "version"
    for argument in arguments:
        if argument in FORBIDDEN_ARGUMENTS or argument.startswith(FORBIDDEN_FLAG_PREFIXES):
            raise AssertionError(f"forbidden argument {argument!r} in {arguments!r}")
        if _ENV_ASSIGNMENT.match(argument):
            raise AssertionError(f"environment assignment {argument!r} in {arguments!r}")
    if arguments[: len(READ_PREFIX)] == READ_PREFIX:
        readonly, tail = True, arguments[len(READ_PREFIX) :]
    elif arguments[: len(DRAFT_PREFIX)] == DRAFT_PREFIX:
        readonly, tail = False, arguments[len(DRAFT_PREFIX) :]
    else:
        raise AssertionError(f"request does not start with the fixed prefix: {arguments!r}")
    path = _classify_tail(tail)
    if readonly != (path != "gmail.drafts.create"):
        raise AssertionError(
            f"--readonly must be present exactly when not creating a draft: {arguments!r}"
        )
    return path


def gog_placeholder(arguments: tuple[str, ...]) -> tuple[str, ...]:
    """Put the documents' placeholder GOG in place of gog's absolute path.

    The path never lies in a folder that other accounts or removable disks can fill. A first
    argument that is not gog's absolute path, or that has a "." or ".." part, stays as it is,
    and the prefix check refuses it.
    """
    program = arguments[0] if arguments else ""
    if not _GOG_PATH.fullmatch(program) or {".", ".."} & set(program.split("/")):
        return arguments
    if _SHARED_FOLDER.match(program):
        raise AssertionError(
            "gog never runs from a folder that other accounts or removable disks can fill: "
            + repr(program)
        )
    return ("GOG", *arguments[1:])


def _classify_tail(tail: tuple[str, ...]) -> str:
    match tail:
        case ("gmail", "search", query, maximum):
            _check_query(query)
            _check_max(maximum)
            return "gmail.search"
        case ("gmail", "messages", "search", query, maximum):
            _check_query(query)
            _check_max(maximum)
            return "gmail.messages.search"
        case ("gmail", "thread", "get", identifier, "--sanitize-content"):
            _check_id(identifier, "THREAD_ID")
            return "gmail.thread.get"
        case ("gmail", "get", identifier, "--sanitize-content"):
            _check_id(identifier, "MESSAGE_ID")
            return "gmail.get"
        case ("gmail", "labels", "list"):
            return "gmail.labels.list"
        case ("gmail", "drafts", "list", maximum):
            _check_max(maximum)
            return "gmail.drafts.list"
        case ("gmail", "drafts", "create", *options):
            _check_draft_options(options)
            return "gmail.drafts.create"
    raise AssertionError(f"tail is not one of the seven allowed commands: {tail!r}")


def _check_query(query: str) -> None:
    if not query or query.startswith("-"):
        raise AssertionError(
            f"QUERY must be one non-empty argument not starting with '-': {query!r}"
        )


def _check_max(argument: str) -> None:
    match = re.fullmatch(r"--max=([0-9]+)", argument)
    if match is None or not 1 <= int(match.group(1)) <= 25:
        raise AssertionError(f"--max must be attached and between 1 and 25: {argument!r}")


def _check_id(identifier: str, placeholder: str) -> None:
    if identifier != placeholder and not _ID.fullmatch(identifier):
        raise AssertionError(f"unexpected Gmail identifier {identifier!r}")


def _check_draft_options(options: list[str]) -> None:
    seen: list[str] = []
    for option in options:
        prefix = next((p for p in DRAFT_OPTIONS if option.startswith(p)), None)
        if prefix is None or prefix in seen or len(option) == len(prefix):
            raise AssertionError(f"draft option {option!r} is not allowed here")
        pair = quote_pair(option[len(prefix) :])
        if pair is not None:
            raise AssertionError(f"draft option {option!r} holds the quote pair {pair!r}")
        seen.append(prefix)
    if "--subject=" not in seen or "--body=" not in seen:
        raise AssertionError(f"draft create needs --subject= and --body=: {options!r}")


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
