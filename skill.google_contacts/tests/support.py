"""Shared facts and parsers for the Google Contacts skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed commands
has to change this file, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "google-contacts"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.google_contacts"
SKILL_NAME = "google-contacts"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

ALLOWED_COMMANDS = ("contacts.search", "contacts.list", "contacts.get")
ALLOWLIST_ARGUMENT = "--enable-commands-exact=" + ",".join(ALLOWED_COMMANDS)
PREFIX = (
    "GOG",
    "--account=ACCOUNT",
    "--json",
    "--no-input",
    "--readonly",
    "--wrap-untrusted",
    ALLOWLIST_ARGUMENT,
)
VERSION_ARGUMENTS = ("GOG", "--version")

TAILS = {
    "search contacts": ("contacts", "search", "QUERY", "--max=10"),
    "list contacts": ("contacts", "list", "--max=10"),
    "read contact": ("contacts", "get", "RESOURCE_NAME"),
}
_SCOPE = "https://www.googleapis.com/auth/"
SIGN_IN = (
    "gog auth add you@gmail.com --services people --readonly "
    f"--extra-scopes {_SCOPE}contacts.readonly"
)
ALL_SKILLS = (
    "gog auth add you@gmail.com --services gmail,people,calendar,drive --readonly "
    f"--gmail-scope readonly --extra-scopes {_SCOPE}gmail.compose,{_SCOPE}contacts.readonly"
)
SIGN_IN_LINES = (SIGN_IN, ALL_SKILLS)
# The canonical sign-in rule block that every gog skill copies byte for byte, without its
# fenced ALL_SKILLS line, which follows "For all four skills the line is:".
SIGN_IN_RULE = (
    "gog keeps one sign-in per account and OAuth client, so a later sign-in for\n"
    "the same address replaces this one, and this one replaces an earlier one. To\n"
    "use several gog skills with one account, sign in once with a line built by\n"
    "this rule instead of each skill's own line:\n"
    "\n"
    "1. After `--services`, list the service of each gog skill in use, in this\n"
    "   order and separated by commas: `gmail` for Gmail, `people` for Google\n"
    "   Contacts, `calendar` for Google Calendar and `drive` for Google Drive.\n"
    "2. Always add `--readonly`.\n"
    "3. With `gmail`, add `--gmail-scope readonly`.\n"
    "4. Add `--extra-scopes` followed by, in this order and separated by commas,\n"
    "   `https://www.googleapis.com/auth/gmail.compose` with `gmail` and\n"
    "   `https://www.googleapis.com/auth/contacts.readonly` with `people`. Leave\n"
    "   `--extra-scopes` out when neither applies.\n"
    "5. Before signing in, check the line with `--json --dry-run` right after\n"
    "   `gog`, as shown below.\n"
    "\n"
    "For all four skills the line is:\n"
    "\n"
    "Every skill's own line follows the same rule. `gmail.compose`, which the Gmail\n"
    "skill needs for drafts, also permits sending, so leave `gmail` out unless the\n"
    "Gmail skill is in use. The Gmail skill's no-send guards are gog\n"
    "configuration, not part of the sign-in, so they stay in place.\n"
)
DRY_RUN = (
    "gog --json --dry-run auth add you@gmail.com --services people --readonly "
    f"--extra-scopes {_SCOPE}contacts.readonly"
)
USER_TERMINAL_COMMANDS = (
    re.compile(r"gog --version"),
    re.compile(r"gog auth credentials \S+"),
    *(re.compile(re.escape(line)) for line in (*SIGN_IN_LINES, DRY_RUN)),
    re.compile(r"gog auth doctor --check"),
    re.compile(r"gog auth list"),
    re.compile(r"gog --account you@gmail\.com --readonly contacts list --max=1"),
)
# The documented terminal lines that do not run gog: installing gog, the
# names-only environment check and the README's Core lifecycle commands.
_CORE_CLI = '"$BRANESPACE_CORE/.venv/bin/branespace" plugins'
_CORE_HOME = '--home "$BRANESPACE_HOME"'
_SOURCE_ROOT = '--plugin-source-root "$BRANESPACE_PLUGINS"'
OTHER_TERMINAL_COMMANDS = (
    re.compile(re.escape("brew install openclaw/tap/gogcli")),
    re.compile(re.escape("go install github.com/openclaw/gogcli/cmd/gog@latest")),
    re.compile(re.escape("env | grep -oE '^(GOG_[A-Z_]*|XDG_(CONFIG|DATA)_HOME)='")),
    re.compile(r"export BRANESPACE_(CORE|PLUGINS|HOME)=/absolute/path/to/[a-z_-]+"),
    *(
        re.compile(re.escape(f"{_CORE_CLI} {verb} {PLUGIN_ID} {options}"))
        for verb, options in (
            ("install", f"{_CORE_HOME} {_SOURCE_ROOT}"),
            ("enable", _CORE_HOME),
            ("activate", f"{_CORE_HOME} {_SOURCE_ROOT}"),
        )
    ),
)
# A terminal line that runs gog, by bare name or by path.
RUNS_GOG = re.compile(r"(?:\A|[\s/\\])gog(?:\.exe)?(?=\s|\Z)")
FORBIDDEN_PATHS = frozenset(
    {
        "*",
        "all",
        "contacts",
        "contacts.create",
        "contacts.update",
        "contacts.delete",
        "contacts.batch",
        "contacts.dedupe",
        "contacts.export",
        "contacts.raw",
        "contacts.other",
        "contacts.directory",
        "people",
        "gmail",
        "auth",
        "config",
        "api",
        "mcp",
    }
)
FORBIDDEN_ARGUMENTS = frozenset(
    {
        "create",
        "add",
        "new",
        "update",
        "edit",
        "set",
        "delete",
        "rm",
        "del",
        "remove",
        "batch",
        "dedupe",
        "export",
        "raw",
        "other",
        "directory",
        "people",
        "ls",
        "info",
        "show",
        "gmail",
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
    "--limit",
    "--all",
    "--email",
    "--phone",
    "--note",
    "--access-token",
    "--client",
    "--home",
    "--dry-run",
    "--enable-commands=",
    "--disable-commands",
)
# Pure groups: gog runs nothing for them alone (no default subcommand in gog
# v0.42.0), so a span naming one alone only names a service, as in
# `--services contacts` or the sign-in rule's `people` for Google Contacts.
_GROUP_PATHS = frozenset({"contacts", "people", "gmail", "calendar", "drive"})
# The skill's own gog service; `gog WORD` naming any other one is a mention.
_OWN_SERVICE = "contacts"

_FENCE = re.compile(r"^```([a-z]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
# A backticked span; it may wrap onto the next line but not cross a blank line.
_SPAN = re.compile(r"`((?:[^`\n]|\n(?!\n))+)`")
_COMMAND_WORD = re.compile(r"_*[a-z][a-z-]*")
# Punctuation after a word, such as the colon in "gog gmail send:", ends it.
_TRAILING = ".,;:!?)"
# Every root command of gog v0.42.0 (internal/cmd/root.go:66-114): its name,
# then its aliases. GOG_TOP_LEVEL maps each spelling to the name, so `mail` is
# `gmail`.
GOG_ROOT_COMMANDS = (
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
GOG_TOP_LEVEL = {
    spelling: names.split()[0] for names in GOG_ROOT_COMMANDS for spelling in names.split()
}
# Each plain-text "gog" followed by a space starts its own scan, so the second
# "gog" in "ask gog to gog gmail send" is examined too.
_PROSE_GOG = re.compile(r"(?<![\w./-])gog(?=\s)")
_BLANK_LINE = re.compile(r"\n[ \t]*\n")
# The account option in each spelling, including a short cluster ending in "a"
# such as -ja: the next word is always its value.
_ACCOUNT_OPTION = re.compile(r"--account|--acct|-[a-z]*a")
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
_RESOURCE = re.compile(r"people/c[0-9]+")
_PAGE = re.compile(r"--page=(PAGE_TOKEN|[0-9A-Za-z_.~+/=][0-9A-Za-z_.~+/=-]*)")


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


def normalized(text: str) -> str:
    return " ".join(text.split())


def prose(text: str) -> str:
    """Return the text with every fenced code block removed."""
    return _FENCE.sub("", text)


def sh_lines(path: Path) -> list[str]:
    """Return every line of every `sh` block: the commands the user types."""
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def _command_words(words: list[str]) -> list[str]:
    """Return the leading words that look like command words, without trailing punctuation."""
    path = []
    for word in words:
        bare = word.rstrip(_TRAILING)
        if not _COMMAND_WORD.fullmatch(bare):
            break
        path.append(bare)
        if bare != word:
            break
    return path


def _dotted(words: list[str]) -> str:
    return ".".join([GOG_TOP_LEVEL.get(words[0], words[0]), *words[1:]]) if words else ""


def _after_gog(words: list[str]) -> tuple[list[str], list[str]]:
    """Split the words after "gog" into its options, with their values, and the command words.

    An option's separate value is the next word when it does not start with "-"
    and the option names the account, or the word contains "@", "=" or "/".
    """
    options: list[str] = []
    index = 0
    while index < len(words) and words[index].startswith("-"):
        option = words[index]
        options.append(option)
        index += 1
        if "=" in option or index == len(words) or words[index].startswith("-"):
            continue
        if _ACCOUNT_OPTION.fullmatch(option) or any(char in words[index] for char in "@=/"):
            options.append(words[index])
            index += 1
    return options, _command_words(words[index:])


def _is_forbidden(path: str, *, after_gog: bool) -> bool:
    """True for a path that is neither allowed nor a pure group.

    Right after "gog", a word naming another service counts even alone, so
    `gog people` and a command that a later gog adds are mentions.
    """
    if not path:
        return False
    if after_gog and path.split(".")[0] != _OWN_SERVICE:
        return True
    return path not in ALLOWED_COMMANDS and path not in _GROUP_PATHS


def command_path(span: str) -> str:
    """Return the dotted gog command path a span names, or ''.

    The path starts at the span's first gog root word, written as its root
    name, and continues while the words look like subcommands.
    """
    words = span.split()
    start = next(
        (i for i, word in enumerate(words) if word.rstrip(_TRAILING) in GOG_TOP_LEVEL), None
    )
    return "" if start is None else _dotted(_command_words(words[start:]))


def names_forbidden_command(span: str) -> bool:
    """True when the span names a gog command that is neither allowed nor a pure group."""
    words = span.split()
    if words[:1] == ["gog"]:
        _, command = _after_gog(words[1:])
        if command:
            return _is_forbidden(_dotted(command), after_gog=True)
    return _is_forbidden(command_path(span), after_gog=False)


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden gog commands named outside fenced blocks.

    Backticked spans count with their whitespace normalized. In plain text,
    each "gog" counts when the first word after its options is a gog root
    command and the command it names is forbidden.
    """
    outside = prose(text)
    mentions = Counter(
        normalized(span) for span in _SPAN.findall(outside) if names_forbidden_command(span)
    )
    plain = _SPAN.sub("`", outside)
    for match in _PROSE_GOG.finditer(plain):
        rest = _BLANK_LINE.split(plain[match.end() : match.end() + 2000], maxsplit=1)[0]
        options, command = _after_gog(rest.split())
        if command[:1] and command[0] in GOG_TOP_LEVEL and _is_forbidden(
            _dotted(command), after_gog=True
        ):
            mentions[" ".join(["gog", *options, *command])] += 1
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
    if arguments[: len(PREFIX)] != PREFIX:
        raise AssertionError(f"request does not start with the fixed prefix: {arguments!r}")
    return _classify_tail(arguments[len(PREFIX) :])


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
        case ("contacts", "search", query, maximum):
            _check_query(query)
            _check_max(maximum)
            return "contacts.search"
        case ("contacts", "list", maximum):
            _check_max(maximum)
            return "contacts.list"
        case ("contacts", "list", maximum, page):
            _check_max(maximum)
            _check_page(page)
            return "contacts.list"
        case ("contacts", "get", resource):
            _check_resource(resource)
            return "contacts.get"
    raise AssertionError(f"tail is not one of the three allowed commands: {tail!r}")


def _check_query(query: str) -> None:
    if not query or query.startswith("-"):
        raise AssertionError(
            f"QUERY must be one non-empty argument not starting with '-': {query!r}"
        )


def _check_max(argument: str) -> None:
    match = re.fullmatch(r"--max=([0-9]+)", argument)
    if match is None or not 1 <= int(match.group(1)) <= 25:
        raise AssertionError(f"--max must be attached and between 1 and 25: {argument!r}")


def _check_page(argument: str) -> None:
    if not _PAGE.fullmatch(argument):
        raise AssertionError(f"--page must carry one attached page token: {argument!r}")


def _check_resource(resource: str) -> None:
    if resource != "RESOURCE_NAME" and not _RESOURCE.fullmatch(resource):
        raise AssertionError(f"contacts get takes only a people/c resource name: {resource!r}")
