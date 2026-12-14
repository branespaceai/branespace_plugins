"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: mcporter's absolute path (or node's and mcporter's `dist/cli.js`) outside
folders that others can fill, then `--config` and the user's config file, then the check or one
call of an allowed tool with one compact JSON object holding only that tool's documented keys,
and for the one write the two exact draft forms with the text rules (the Superhuman Mail
workbench kick-start's policy.py and schema.py, narrowed to what a reviewer can read in the
approval dialog).
"""

from __future__ import annotations

import datetime
import json
import re

from tests.support import (
    CALL_LABEL,
    CALL_TAIL,
    CHECK_LABEL,
    CHECK_TAIL,
    DRAFT_ARGS,
    DRAFT_KEYS,
    MAX_ADDRESS,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY,
    MAX_CURSOR,
    MAX_DURATION,
    MAX_ID,
    MAX_LIMIT,
    MAX_PARTICIPANTS,
    MAX_QUESTION,
    MAX_RECIPIENTS,
    MAX_SUBJECT,
    MAX_WINDOW_DAYS,
    MIN_DURATION,
    OPTIONAL_KEYS,
    REQUIRED_KEYS,
    SERVER,
    TOOL_NAMES,
    WRITE_TOOL,
    compact,
    hidden_characters,
)

_MCPORTER_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*mcporter")
_NODE_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*node")
# npm, pnpm and Homebrew installs resolve to .../mcporter/dist/cli.js; another package's CLI or
# a dist/cli.js anywhere else is not mcporter.
_CLI_JS = re.compile(r"/(?:[A-Za-z0-9._@+-]+/)*mcporter/dist/cli\.js")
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
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by the
# skill's config file; never /Users/Shared, which every account can write to (in any case,
# since macOS file systems usually ignore it).
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-superhuman/mcporter\.json"
)
# Characters and path parts that would turn an opaque ID into part of a link or a path.
_ID_PATH_CHARACTERS = frozenset("?#%&")
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_ID = re.compile(r"[!#-\[\]-~]+")  # printable ASCII without space, '"' and '\'
_ADDRESS = re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})+")
_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:Z|[+-][0-9]{2}:[0-9]{2})")


class PolicyError(AssertionError):
    """A request outside the documented forms."""


def _fail(message: str) -> None:
    raise PolicyError(message)


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the label of one documented request, or raise AssertionError.

    The label is "check", "call" for SKILL.md's generic tail, or the Superhuman tool's name.
    """
    arguments = tuple(arguments)
    if len(arguments) > MAX_ARGUMENTS:
        _fail(f"more than {MAX_ARGUMENTS} arguments")
    for argument in arguments:
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            _fail(f"argument over {MAX_ARGUMENT_BYTES} bytes")
        # /usr/bin/env would set a leading NAME=value as an environment variable, which could
        # move mcporter's vault or turn on recording; anywhere else it would become a tool
        # argument. No documented argument starts that way.
        if _ENV_ASSIGNMENT.match(argument):
            _fail(f"environment assignment {argument!r} in {arguments!r}")
    rest, placeholder = _program(arguments)
    if len(rest) < 2 or rest[0] != "--config":
        _fail(f"--config CONFIG must follow mcporter's path: {arguments!r}")
    _check_config(rest[1], placeholder)
    return _classify_tail(rest[2:])


def _absolute(value: str, pattern: re.Pattern[str]) -> bool:
    return bool(pattern.fullmatch(value)) and not {".", ".."} & set(value.split("/"))


def _program(arguments: tuple[str, ...]) -> tuple[tuple[str, ...], bool]:
    """mcporter's path, or node's path followed by mcporter's dist/cli.js, with nothing between.

    Also return whether the program is the documents' placeholder. Placeholders come together:
    NODE only with CLI_JS, and a real node never with CLI_JS, which node would resolve against
    the working folder.
    """
    if arguments[:1] == ("MCPORTER",):
        return arguments[1:], True
    if arguments and _absolute(arguments[0], _MCPORTER_PATH):
        _check_folders(arguments[:1])
        return arguments[1:], False
    if arguments[:2] == ("NODE", "CLI_JS"):
        return arguments[2:], True
    if (
        len(arguments) >= 2
        and _absolute(arguments[0], _NODE_PATH)
        and _absolute(arguments[1], _CLI_JS)
    ):
        _check_folders(arguments[:2])
        return arguments[2:], False
    _fail(f"request does not start with mcporter's absolute path: {arguments!r}")
    raise AssertionError("unreachable")


def _check_folders(paths: tuple[str, ...]) -> None:
    for path in paths:
        if _SHARED_FOLDER.match(path):
            _fail("mcporter, node and mcporter's dist/cli.js never come from a folder that other "
                  f"accounts or removable disks can fill: {path!r}")


def _check_config(value: str, placeholder: bool) -> None:
    # With an explicit --config, mcporter loads exactly that file, which could define a stdio
    # server or import other programs' servers, so only the user's file for this skill passes.
    # A real program with the placeholder would load a file named CONFIG from the working folder.
    if value == "CONFIG":
        if not placeholder:
            _fail(f"CONFIG is a placeholder; a real program path needs the real file: {value!r}")
        return
    if not _absolute(value, _CONFIG):
        _fail("--config takes the user's file in their home folder, /Users/NAME or /home/NAME, "
              f"then /.config/brane-superhuman/mcporter.json: {value!r}")


def _classify_tail(tail: tuple[str, ...]) -> str:
    if tail == CHECK_TAIL:
        return CHECK_LABEL
    if tail == CALL_TAIL:
        return CALL_LABEL
    match tail:
        case ("call", selector, "--args", raw, "--output", "json", "--no-oauth"):
            server, separator, tool = selector.partition(".")
            if server != SERVER or not separator or tool not in TOOL_NAMES:
                _fail(f"only {SERVER} and the allowed tools: {selector!r}")
            check_arguments(tool, raw)
            return tool
    _fail(f"tail is not one of the allowed command forms: {tail!r}")
    raise AssertionError("unreachable")


# ---------------------------------------------------------------------------------------------
# The --args object of one call


def check_arguments(tool: str, raw: str) -> None:
    """Check the --args JSON object of one call against the documented keys and values."""
    if tool == WRITE_TOOL and raw == DRAFT_ARGS:
        return
    if not raw.startswith("{") or len(raw.encode("utf-8")) > MAX_ARGUMENT_BYTES:
        _fail(f"--args takes one JSON object of at most {MAX_ARGUMENT_BYTES} bytes")
    parsed = _strict_json(raw)
    if not isinstance(parsed, dict):
        _fail(f"--args must be one JSON object: {raw!r}")
        raise AssertionError("unreachable")
    _compact(raw, parsed)
    if tool == WRITE_TOOL:
        check_draft(parsed)
        return
    keys = set(parsed)
    required, optional = REQUIRED_KEYS[tool], OPTIONAL_KEYS[tool]
    if not required <= keys or not keys <= required | optional:
        _fail(f"{tool} takes {sorted(required)} plus {sorted(optional)}: {raw!r}")
    for key, value in parsed.items():
        _READ_CHECKS[key](value)
    if tool == "get_availability":
        _check_window(parsed["start_date"], parsed["end_date"])


def check_draft(value: dict) -> None:
    """One of the two draft forms, with exactly its keys in their order."""
    form = value.get("type")
    if form not in DRAFT_KEYS:
        _fail(f"a draft's type is new or reply: {form!r}")
    if tuple(value) != DRAFT_KEYS[form]:
        _fail(f"a {form} draft has exactly the keys {DRAFT_KEYS[form]}, in that order: "
              f"{list(value)}")
    if form == "new":
        check_recipients(value["to"])
        check_subject(value["subject"])
    else:
        check_id(value["thread_id"], "THREAD_ID")
    check_body(value["body"])


def _check_whole_number(value: object, low: int, high: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        _fail(f"{name} is an unquoted whole number from {low} to {high}: {value!r}")


def _check_true(value: object, name: str) -> None:
    if value is not True:
        _fail(f"{name} is always true: {value!r}")


def _check_boolean(value: object, name: str) -> None:
    if not isinstance(value, bool):
        _fail(f"{name} is true or false: {value!r}")


def _check_labels(value: object) -> None:
    if json.dumps(value) != json.dumps(["INBOX"]):
        _fail(f'labels is always ["INBOX"]: {value!r}')


def check_id(value: object, placeholder: str) -> None:
    """A thread, message or draft ID from Superhuman's output, never a link or part of one."""
    _check_token(value, placeholder, MAX_ID, "an ID")
    if value == placeholder:
        return
    if _ID_PATH_CHARACTERS & set(value) or {".", ".."} & set(value.split("/")):
        _fail(f"an ID holds no '?', '#', '%' or '&' and no '.' or '..' part: {value!r}")


def check_cursor(value: object) -> None:
    """The cursor of the previous list_threads output, verbatim."""
    _check_token(value, "CURSOR", MAX_CURSOR, "a cursor")


def _check_token(value: object, placeholder: str, limit: int, what: str) -> None:
    if value == placeholder:
        return
    if not isinstance(value, str) or not 1 <= len(value) <= limit or not _ID.fullmatch(value):
        _fail(f"{what} has 1 to {limit} printable ASCII characters without space, quote or "
              f"backslash: {value!r}")
        raise AssertionError("unreachable")
    if "://" in value or value.startswith("@"):
        _fail(f"{what} is never a link or a file reference: {value!r}")


def check_address(value: object) -> None:
    """One plain ASCII e-mail address, with no name and no angle brackets."""
    if value == "ADDRESS":
        return
    if not isinstance(value, str) or len(value) > MAX_ADDRESS or not _ADDRESS.fullmatch(value):
        _fail(f"an address is one plain ASCII e-mail address of at most {MAX_ADDRESS}: {value!r}")


def _check_addresses(value: object, limit: int, what: str) -> None:
    if not isinstance(value, list) or not 1 <= len(value) <= limit:
        _fail(f"{what} holds 1 to {limit} addresses: {value!r}")
        raise AssertionError("unreachable")
    for item in value:
        check_address(item)
    if len({item.lower() for item in value}) != len(value):
        _fail(f"{what} repeats an address: {value!r}")


def check_recipients(value: object) -> None:
    _check_addresses(value, MAX_RECIPIENTS, "to")


def check_participants(value: object) -> None:
    _check_addresses(value, MAX_PARTICIPANTS, "participants")


def check_time(value: object, placeholder: str) -> datetime.datetime | None:
    """An RFC 3339 time with seconds and a time-zone offset."""
    if value == placeholder:
        return None
    if not isinstance(value, str) or not _TIME.fullmatch(value):
        _fail(f"a time is YYYY-MM-DDTHH:MM:SS with Z or an offset: {value!r}")
        raise AssertionError("unreachable")
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise PolicyError(f"a time is a real date and time: {value!r}") from error


def _check_window(start: object, end: object) -> None:
    first, last = check_time(start, "START"), check_time(end, "END")
    if first is None or last is None:
        return
    if not first < last <= first + datetime.timedelta(days=MAX_WINDOW_DAYS):
        _fail(f"END is after START and at most {MAX_WINDOW_DAYS} days later: {start!r} {end!r}")


def check_question(value: object) -> None:
    """The user's question: one line of 1 to 500 characters, never a link and never three spaces
    in a row."""
    if value == "QUESTION":
        return
    _line(value, MAX_QUESTION, "a question")
    if "://" in value:
        _fail(f"a question holds no link: {value!r}")
    _no_runs(value, "a question")


def check_subject(value: object) -> None:
    """A new draft's subject: one line of 1 to 200 characters, never three spaces in a row and
    never the ASCII double quote, so that it ends at the first quote after its key: text after a
    quote inside it could look like the draft's own body in the approval dialog."""
    if value == "SUBJECT":
        return
    _line(value, MAX_SUBJECT, "a subject")
    _no_runs(value, "a subject")
    if '"' in value:
        _fail(f"a subject holds no ASCII double quote: {value!r}")


def check_body(value: object) -> None:
    """A draft's body: 1 to 5,000 characters of plain text, line breaks allowed, no `<`, never
    three spaces or three line breaks in a row. It is the last key, so a quote inside it could
    only look like a key that the draft does not have."""
    if value == "BODY":
        return
    _lines(value, MAX_BODY, "a body")
    if "<" in value:
        _fail(f"a body holds no '<': {value!r}")
    _no_runs(value, "a body")


def _no_runs(value: str, what: str) -> None:
    """The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    rest of a text out of view."""
    if "   " in value or "\n\n\n" in value:
        _fail(f"{what} holds three spaces or three line breaks in a row: {value!r}")


def _line(value: object, limit: int, what: str) -> None:
    """One line of 1 to `limit` visible characters that is not blank."""
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        _fail(f"{what} is one line of 1 to {limit} characters: {value!r}")
        raise AssertionError("unreachable")
    if hidden_characters(value):
        _fail(f"{what} contains control or invisible characters: {value!r}")
    _edges(value, what)


def _lines(value: object, limit: int, what: str) -> None:
    """1 to `limit` visible characters that are not blank, line breaks allowed."""
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        _fail(f"{what} is text of 1 to {limit} characters: {value!r}")
        raise AssertionError("unreachable")
    if "\r" in value or [c for c in hidden_characters(value) if c != "\n"]:
        _fail(f"{what} has no control or invisible characters but line breaks: {value!r}")
    _edges(value, what)
    if any(line.endswith(" ") for line in value.split("\n")):
        _fail(f"{what} has a line that ends in a space: {value!r}")


def _edges(value: str, what: str) -> None:
    """No space or line break at the start or the end, which the review cannot show, and no
    leading `@`, which SKILL.md keeps out of every string."""
    if value != value.strip():
        _fail(f"{what} starts or ends with a space or line break: {value!r}")
    if value.startswith("@"):
        _fail(f"{what} starts with @: {value!r}")


_READ_CHECKS = {
    "labels": _check_labels,
    "limit": lambda value: _check_whole_number(value, 1, MAX_LIMIT, "limit"),
    "from": check_address,
    "to": check_address,
    "is_unread": lambda value: _check_true(value, "is_unread"),
    "is_starred": lambda value: _check_true(value, "is_starred"),
    "cursor": check_cursor,
    "thread_id": lambda value: check_id(value, "THREAD_ID"),
    "message_id": lambda value: check_id(value, "MESSAGE_ID"),
    "draft_id": lambda value: check_id(value, "DRAFT_ID"),
    "participants": check_participants,
    "start_date": lambda value: check_time(value, "START"),
    "end_date": lambda value: check_time(value, "END"),
    "duration_minutes": lambda value: _check_whole_number(
        value, MIN_DURATION, MAX_DURATION, "duration_minutes"
    ),
    "working_hours_only": lambda value: _check_boolean(value, "working_hours_only"),
    "query": check_question,
}


# ---------------------------------------------------------------------------------------------
# Strict, compact JSON


def _strict_json(text: str) -> object:
    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
        keys = [key for key, _ in pairs]
        if len(keys) != len(set(keys)):
            _fail(f"JSON repeats a key: {text!r}")
        return dict(pairs)

    def reject_constant(name: str) -> None:
        _fail(f"JSON holds {name}")

    try:
        return json.loads(text, object_pairs_hook=reject_duplicates, parse_constant=reject_constant)
    except ValueError as error:
        raise PolicyError(f"not JSON: {text!r}") from error


def _compact(text: str, parsed: object) -> None:
    """The text is compact JSON: it re-serializes identically, with or without ASCII escapes."""
    if text not in {compact(parsed), json.dumps(parsed, separators=(",", ":"))}:
        _fail(f"--args is compact JSON: {text!r}")
