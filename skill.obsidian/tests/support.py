"""Shared facts and parsers for the Obsidian vault skill tests.

The constants here are the single test-side statement of the command policy. Every document is
checked against them, so a change to the allowed commands has to change this file, the documents
and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "obsidian"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.obsidian"
SKILL_NAME = "obsidian"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

FIND, GREP, WC, HEAD = "/usr/bin/find", "/usr/bin/grep", "/usr/bin/wc", "/usr/bin/head"
PROGRAMS = (FIND, GREP, WC, HEAD)
READ_BYTES = 65536
MAX_LINES = 20
MAX_NAME = 100
MAX_TEXT = 200
MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192

# find skips, without looking inside, every name that starts with a dot and every name that holds
# a control character: a line break in a name prints as two lines and could fake a path.
SKIP = ("-name", ".*", "-prune", "-o", "-name", "*[[:cntrl:]]*", "-prune", "-o")
# grep skips the same names. --devices=skip keeps grep on macOS from waiting on a named pipe, and
# the last of --include and --exclude that matches a name decides on both systems.
SEARCH = (
    "--recursive",
    "--files-with-matches",
    "--ignore-case",
    "--fixed-strings",
    "--binary-files=without-match",
    "--devices=skip",
    "--include=*.md",
    "--exclude=.*",
    "--exclude=*[[:cntrl:]]*",
    "--exclude-dir=.*",
    "--exclude-dir=*[[:cntrl:]]*",
)
LINES = ("--line-number", "--ignore-case", "--fixed-strings", f"--max-count={MAX_LINES}")
# Wikilinks and embeds, [[...]], and Markdown link targets, ](...). No "\]" outside a bracket
# expression, which newer GNU grep warns about as a stray backslash.
LINK_PATTERN = r"\[\[[^]]*]]|]\([^)]*\)"
LINKS = ("--line-number", "--only-matching", "--extended-regexp", "--regexp=" + LINK_PATTERN)
FORMS = {
    "check vault": (FIND, "VAULT", "-maxdepth", "1", "-name", ".obsidian", "-print"),
    "list folders": (FIND, "FOLDER", *SKIP, "-type", "d", "-print"),
    "list notes": (
        FIND, "FOLDER", "-maxdepth", "1", *SKIP, "-type", "f", "-name", "*.md", "-print",
    ),
    "list all notes": (FIND, "FOLDER", *SKIP, "-type", "f", "-name", "*.md", "-print"),
    # -name keeps the lower-case .md of every other listing; -iname then ignores case for NAME.
    "find notes by name": (
        FIND, "FOLDER", *SKIP, "-type", "f", "-name", "*.md", "-iname", "*NAME*.md", "-print",
    ),
    "find notes by text": (GREP, *SEARCH, "--regexp=TEXT", "FOLDER"),
    "find lines in a note": (GREP, *LINES, "--regexp=TEXT", "NOTE"),
    "list links": (GREP, *LINKS, "NOTE"),
    "note size": (WC, "-c", "NOTE"),
    "read note": (HEAD, f"--bytes={READ_BYTES}", "NOTE"),
}
# The listings whose lines may be used as a NOTE, and the one whose lines may be used as a FOLDER.
NOTE_SOURCES = ("list notes", "list all notes", "find notes by name", "find notes by text")
FOLDER_SOURCE = "list folders"

# The only lines the user runs in setup, in README.md and setup.md.
USER_TERMINAL_COMMANDS = (
    "ls -l /usr/bin/find /usr/bin/grep /usr/bin/wc /usr/bin/head",
    'cd "$HOME/Documents/My Vault"',
    "pwd -P",
    "ls -d .obsidian",
)

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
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
# The user's home folder, /Users/ACCOUNT on macOS or /home/ACCOUNT on Linux, then the rest.
_HOME = re.compile(r"/(?:Users|home)/(?P<account>[A-Za-z0-9._-]+)(?P<rest>(?:/[^/]+)*)")
# Control, format, private-use, surrogate, unassigned and line or paragraph separator characters:
# the approval dialog shows them as they are, or not at all.
_HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp"})
_GLOB_CHARACTERS = frozenset("*?[]\\/")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_languages(text: str) -> list[str]:
    return [lang for lang, _ in _FENCE.findall(text)]


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    level = heading.split(" ", 1)[0]
    end = text.find("\n" + level + " ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def hidden_characters(text: str) -> list[str]:
    """Characters that are not ordinary visible text, including the replacement character."""
    return [
        character
        for character in text
        if character == "\ufffd" or unicodedata.category(character) in _HIDDEN_CATEGORIES
    ]


def classify(arguments: list[str] | tuple[str, ...], vault: str | None = None) -> str:
    """Return the label of one documented request, or raise AssertionError.

    The arguments follow /usr/bin/env. With `vault`, every path must also be that vault folder
    or lie inside it, and "check vault" must name exactly it.
    """
    arguments = tuple(arguments)
    if len(arguments) > MAX_ARGUMENTS:
        raise AssertionError(f"more than {MAX_ARGUMENTS} arguments")
    for argument in arguments:
        if type(argument) is not str:
            raise AssertionError(f"argument is not a string: {argument!r}")
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            raise AssertionError(f"argument over {MAX_ARGUMENT_BYTES} bytes in {arguments!r}")
    if not arguments or arguments[0] not in PROGRAMS:
        raise AssertionError(f"request does not start with an allowed program: {arguments!r}")
    for label, form in FORMS.items():
        if _same_shape(form, arguments):
            for expected, value in zip(form, arguments, strict=True):
                _check_value(expected, value, vault)
            return label
    raise AssertionError(f"arguments are not one of the allowed forms: {arguments!r}")


def _same_shape(form: tuple[str, ...], arguments: tuple[str, ...]) -> bool:
    if len(form) != len(arguments):
        return False
    for expected, value in zip(form, arguments, strict=True):
        if expected in {"VAULT", "FOLDER", "NOTE"}:
            continue
        if expected == "--regexp=TEXT":
            if not value.startswith("--regexp="):
                return False
        elif expected == "*NAME*.md":
            if not (value.startswith("*") and value.endswith("*.md") and len(value) > 5):
                return False
        elif value != expected:
            return False
    return True


def _check_value(expected: str, value: str, vault: str | None) -> None:
    if expected == "VAULT":
        check_vault(value)
        if vault is not None and value != vault:
            raise AssertionError(f"check vault names exactly the user's vault: {value!r}")
    elif expected == "FOLDER":
        if value != "FOLDER":
            check_path(value, "FOLDER", 1)
            _check_inside(value, vault, allow_equal=True)
    elif expected == "NOTE":
        if value != "NOTE":
            check_path(value, "NOTE", 2)
            if not value.endswith(".md"):
                raise AssertionError(f"NOTE ends in .md: {value!r}")
            _check_inside(value, vault, allow_equal=False)
    elif expected == "--regexp=TEXT":
        check_text(value.removeprefix("--regexp="))
    elif expected == "*NAME*.md":
        check_name(value[1:-4])


def _check_inside(value: str, vault: str | None, *, allow_equal: bool) -> None:
    if vault is None:
        return
    if (allow_equal and value == vault) or value.startswith(vault + "/"):
        return
    raise AssertionError(f"path lies outside the vault {vault!r}: {value!r}")


def check_vault(value: str) -> None:
    if value != "VAULT":
        check_path(value, "VAULT", 1)


def check_path(value: str, what: str, minimum: int) -> None:
    """A vault, folder or note path: inside the home folder, below it by `minimum` parts."""
    if _SHARED_FOLDER.match(value + "/"):
        raise AssertionError(
            f"{what} never lies in a folder that other accounts or removable disks can fill: "
            + repr(value)
        )
    parts = value.split("/")
    if parts[0] != "" or any(part in {"", ".", ".."} or part.startswith(".") for part in parts[1:]):
        raise AssertionError(
            f"{what} is absolute, with no empty, '.' or '..' part and no part that starts with a"
            f" dot: {value!r}"
        )
    match = _HOME.fullmatch(value)
    if match is None or match["account"].lower() == "shared":
        raise AssertionError(f"{what} lies in the home folder, /Users/ACCOUNT or /home/ACCOUNT: "
                             + repr(value))
    if match["rest"].count("/") < minimum:
        raise AssertionError(f"{what} lies in a folder inside the home folder: {value!r}")
    hidden = hidden_characters(value)
    if hidden:
        raise AssertionError(f"{what} holds characters that are not ordinary text {hidden!r}")


def check_text(value: str) -> None:
    if value == "TEXT":
        return
    if not value.strip() or len(value) > MAX_TEXT:
        raise AssertionError(f"TEXT is 1 to {MAX_TEXT} characters, not only spaces: {value!r}")
    hidden = hidden_characters(value)
    if hidden:
        raise AssertionError(f"TEXT holds characters that are not ordinary text {hidden!r}")


def check_name(value: str) -> None:
    if value == "NAME":
        return
    if not value.strip() or len(value) > MAX_NAME:
        raise AssertionError(f"NAME is 1 to {MAX_NAME} characters, not only spaces: {value!r}")
    if set(value) & _GLOB_CHARACTERS:
        raise AssertionError(f"NAME holds no pattern characters or '/': {value!r}")
    hidden = hidden_characters(value)
    if hidden:
        raise AssertionError(f"NAME holds characters that are not ordinary text {hidden!r}")


# Options the documented forms use, with the values a document may give them; "" is the bare
# option and "=" an option named with its "=" but no value.
_ALLOWED_OPTIONS = {
    "-maxdepth": {""},
    "-name": {""},
    "-prune": {""},
    "-o": {""},
    "-type": {""},
    "-iname": {""},
    "-print": {""},
    "-c": {""},
    "--recursive": {""},
    "--files-with-matches": {""},
    "--ignore-case": {""},
    "--fixed-strings": {""},
    "--binary-files": {"", "=", "=without-match"},
    "--devices": {"", "=", "=skip"},
    "--include": {"", "=", "=*.md"},
    "--exclude": {"", "=", "=.*", "=*[[:cntrl:]]*"},
    "--exclude-dir": {"", "=", "=.*", "=*[[:cntrl:]]*"},
    "--regexp": None,
    "--line-number": {""},
    "--max-count": {"", "=", f"={MAX_LINES}"},
    "--only-matching": {""},
    "--extended-regexp": {""},
    "--bytes": {"", "=", f"={READ_BYTES}"},
}
# Programs a document may name only to forbid them or to explain a rule, or as a line the user
# runs in their own terminal.
FORBIDDEN_PROGRAMS = frozenset(
    {
        "sh", "/bin/sh", "bash", "zsh", "python", "python3", "perl", "ruby", "node", "osascript",
        "sed", "awk", "ed", "ex", "vi", "vim", "cat", "tail", "ls", "tee", "dd", "cp", "mv", "rm",
        "ln", "touch", "mkdir", "xargs", "obsidian", "open", "curl", "printf", "echo", "script",
    }
)
_TOOL_WORDS = frozenset({"find", "grep", "wc", "head", *PROGRAMS})
_SPAN = re.compile(r"`([^`]+)`")
_OPTION_MENTION = re.compile(r"(?<![\w-])(--?[A-Za-z][A-Za-z-]*)(=[^\s`]*)?")


def _forbidden_options(text: str) -> list[str]:
    found = []
    for name, value in _OPTION_MENTION.findall(text):
        if name + value == "--name=value":
            continue  # how the documents describe the option form, not an option
        allowed = _ALLOWED_OPTIONS.get(name, set())
        if allowed is not None and value not in allowed:
            found.append(name + value if name in _ALLOWED_OPTIONS else name)
    return found


def forbidden_mentions(text: str) -> Counter:
    """Count the forbidden programs and options named outside fenced blocks.

    A program counts when a backticked span starts with it. An option counts in a span about the
    four tools (one that starts with a tool or an option) and anywhere in plain text.
    """
    prose = _FENCE.sub("", text)
    spans = [normalized(span) for span in _SPAN.findall(prose)]
    plain = _SPAN.sub(" ~ ", prose)
    counted: Counter = Counter()
    for span in spans:
        first = span.split()[0]
        if first in FORBIDDEN_PROGRAMS:
            counted[first] += 1
        elif first in _TOOL_WORDS or first.startswith("-"):
            counted.update(_forbidden_options(span))
    counted.update(_forbidden_options(plain))
    return counted
