"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's key file in their home folder, one URL that is one of the documented URLs
character for character with only its IDs, page and times filled in, and for the two writes one
`--json` body with the documented keys in order, the fixed values and the text rules (the ClickUp
workbench kick-start's api.py, transport.py and writes.py, simplified to what a reviewer can
read). The documents' placeholders are accepted only together, never mixed with real values.
"""

from __future__ import annotations

import json
import re

from tests.support import (
    API,
    BODY_NAMES,
    COMMENT_KEYS,
    CONFIG_INDEX,
    MARKED_TEXT,
    MARKER_PREFIX,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    MAX_NAME,
    MAX_STATUS,
    MAX_TEXT,
    PREFIX,
    READS,
    ROUTES,
    STATUS_TYPES,
    TASK_KEYS,
    URL_VALUES,
    WRITES,
    compact,
    hidden_characters,
)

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
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by the
# key file of setup step 4; never /Users/Shared, which every account can write to.
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-clickup/clickup\.curl"
)
_MARKER = re.compile(r"\[branespace-clickup:[0-9a-f]{32}\]")
# An at sign may start a mention unless it follows a letter or a digit, as in an e-mail
# address; the full-width and the small at sign never appear.
_AT_SIGNS = frozenset("@\uff20\ufe6b")
# curl expands these into several requests unless -g is given, which the forms never do.
_GLOB = frozenset("[]{}")


def _pattern(route: str) -> re.Pattern[str]:
    """A route as an exact pattern: its text escaped, each placeholder as itself or a value."""
    pattern = re.escape(route)
    for name, value in URL_VALUES.items():
        pattern = pattern.replace(name, f"(?P<{name}>{name}|{value})")
    return re.compile(pattern)


_PATTERNS = {form: _pattern(route) for form, route in ROUTES.items()}


class PolicyError(AssertionError):
    """A request outside the documented forms."""


def _fail(message: str) -> None:
    raise PolicyError(message)


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the form of one documented request, or raise AssertionError."""
    arguments = tuple(arguments)
    if len(arguments) > MAX_ARGUMENTS:
        _fail(f"more than {MAX_ARGUMENTS} arguments")
    for argument in arguments:
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            _fail(f"argument over {MAX_ARGUMENT_BYTES} bytes")
    placeholder = _check_program(arguments)
    if len(arguments) <= len(PREFIX) or arguments[1:CONFIG_INDEX] != PREFIX[1:CONFIG_INDEX]:
        _fail(f"request does not carry the exact fixed prefix: {arguments!r}")
    _check_config(arguments[CONFIG_INDEX], placeholder)
    tail = arguments[len(PREFIX) :]
    if len(tail) == 1:
        return check_url(tail[0], write=False, placeholder=placeholder)
    if len(tail) == 3 and tail[0] == "--json":
        form = check_url(tail[2], write=True, placeholder=placeholder)
        return check_body(form, tail[1], placeholder=placeholder)
    _fail(f"the tail is one URL, or --json, one body and one URL: {tail!r}")
    raise AssertionError("unreachable")


def _check_program(arguments: tuple[str, ...]) -> bool:
    """curl's absolute path, or the documents' placeholder; return whether it is the latter."""
    if arguments[:1] == ("CURL",):
        return True
    if arguments and _CURL_PATH.fullmatch(arguments[0]) and not _dot_parts(arguments[0]):
        if _SHARED_FOLDER.match(arguments[0]):
            _fail("curl never runs from a folder that other accounts or removable disks can "
                  f"fill: {arguments[0]!r}")
        return False
    _fail(f"request does not start with curl's absolute path: {arguments!r}")
    raise AssertionError("unreachable")


def _dot_parts(path: str) -> bool:
    return bool({".", ".."} & set(path.split("/")))


def _check_config(argument: str, placeholder: bool) -> None:
    if argument == "CONFIG":
        if not placeholder:
            _fail(f"CONFIG is a placeholder; a real curl path needs the real file: {argument!r}")
        return
    if _CONFIG.fullmatch(argument) is None or _dot_parts(argument):
        _fail("-K takes the user's file in their home folder, /Users/NAME or /home/NAME, then "
              f"/.config/brane-clickup/clickup.curl: {argument!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {argument!r}")


# ---------------------------------------------------------------------------------------------
# The URL: one documented route, character for character, with only its values filled in


def check_url(url: str, *, write: bool, placeholder: bool = True) -> str:
    """Return the read or write form whose URL this is, or raise AssertionError; a real command
    (placeholder False) carries no placeholder."""
    if not url.startswith(API):
        _fail(f"the last argument must start with {API}: {url!r}")
    if _GLOB & set(url):
        _fail(f"a URL never holds [, ], {{ or }}, which curl expands: {url!r}")
    route = url[len(API) :]
    for form in WRITES if write else READS:
        match = _PATTERNS[form].fullmatch(route)
        if match:
            if not placeholder and any(value == name for name, value in match.groupdict().items()):
                _fail(f"a real command carries no placeholder in its URL: {url!r}")
            _check_window(match, url)
            return form
    kind = "write" if write else "read"
    _fail(f"the URL is not one of the documented {kind} URLs: {url!r}")
    raise AssertionError("unreachable")


def _check_window(match: re.Match[str], url: str) -> None:
    """In a time window the start comes before the end."""
    values = match.groupdict()
    since, until = values.get("SINCE_MS"), values.get("UNTIL_MS")
    if since and until and since.isdigit() and until.isdigit() and int(since) >= int(until):
        _fail(f"SINCE_MS is smaller than UNTIL_MS: {url!r}")


# ---------------------------------------------------------------------------------------------
# The bodies of the two writes


def check_body(form: str, body: str, *, placeholder: bool = True) -> str:
    """Check one --json value for the write's form and return the form; a real command
    (placeholder False) carries no placeholder."""
    if body == BODY_NAMES[form]:
        if not placeholder:
            _fail(f"a placeholder body goes only with the placeholder CONFIG: {body!r}")
        return form
    if body in BODY_NAMES.values():
        _fail(f"{body} does not belong to {form}")
    if not body.startswith("{") or len(body.encode("utf-8")) > MAX_BODY_BYTES:
        _fail(f"--json takes one JSON object of at most {MAX_BODY_BYTES} bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict):
        _fail("the body is a JSON object")
        raise AssertionError("unreachable")
    _compact(body, parsed, "the body")
    if form == "CREATE_TASK":
        _check_task(parsed, placeholder)
    else:
        _check_comment(parsed, placeholder)
    return form


def _check_task(body: dict, placeholder: bool) -> None:
    _keys(body, TASK_KEYS)
    check_name(body["name"], placeholder)
    check_marked_text(body["description"], "a description", placeholder)
    check_status(body["status"], placeholder)
    _fixed(body["assignees"], [], "assignees")
    _fixed(body["notify_all"], False, "notify_all")
    _fixed(body["custom_item_id"], 0, "custom_item_id")
    _fixed(body["check_required_custom_fields"], True, "check_required_custom_fields")


def _check_comment(body: dict, placeholder: bool) -> None:
    _keys(body, COMMENT_KEYS)
    check_marked_text(body["comment_text"], "a comment", placeholder)
    _fixed(body["notify_all"], False, "notify_all")


def _keys(body: dict, expected: tuple[str, ...]) -> None:
    if tuple(body) != expected:
        _fail(f"the body has exactly the keys {expected}, in that order: {list(body)}")


def _same(value: object, expected: object) -> bool:
    # JSON equality that keeps key order and keeps true apart from 1 and false apart from 0.
    return json.dumps(value) == json.dumps(expected)


def _fixed(value: object, expected: object, name: str) -> None:
    if not _same(value, expected):
        _fail(f"{name} must be {json.dumps(expected)}: {json.dumps(value)}")


def check_marked_text(value: object, what: str, placeholder: bool = True) -> None:
    """A description or comment: the agreed text, a blank line and one new marker."""
    if value == MARKED_TEXT:
        _placeholder_allowed(placeholder, value)
        return
    if not isinstance(value, str):
        _fail(f"{what} is a JSON string: {value!r}")
        raise AssertionError("unreachable")
    text, separator, marker = value.rpartition("\n\n")
    if not separator or not _MARKER.fullmatch(marker):
        _fail(f"{what} ends with a blank line and the marker: {value[-80:]!r}")
    check_text(text, what)


def check_text(text: object, what: str = "a text") -> None:
    """The agreed text: 1 to 1,500 visible characters, line breaks allowed."""
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        _fail(f"{what} has 1 to {MAX_TEXT} characters before the marker: {text!r}")
        raise AssertionError("unreachable")
    if "\r" in text or [c for c in hidden_characters(text) if c != "\n"]:
        _fail(f"{what} has no control or invisible characters but line breaks: {text!r}")
    _edges(text, what)
    if any(line.endswith(" ") for line in text.split("\n")):
        _fail(f"{what} has a line that ends in a space: {text!r}")
    _no_quote(text, what)
    _no_padding(text, what)
    _no_mention(text, what)
    _no_marker(text, what)


def check_name(value: object, placeholder: bool = True) -> None:
    """A task name: one line of 1 to 200 visible characters."""
    if value == "NAME":
        _placeholder_allowed(placeholder, value)
        return
    _line(value, MAX_NAME, "a task name")
    _no_quote(value, "a task name")
    _no_padding(value, "a task name")
    _no_mention(value, "a task name")
    _no_marker(value, "a task name")


def check_status(value: object, placeholder: bool = True) -> None:
    """A status name as LIST shows it: one line of 1 to 150 visible characters."""
    if value == "STATUS":
        _placeholder_allowed(placeholder, value)
        return
    _line(value, MAX_STATUS, "a status")
    _no_quote(value, "a status")
    _no_padding(value, "a status")


def _placeholder_allowed(placeholder: bool, value: str) -> None:
    if not placeholder:
        _fail(f"a real command carries no placeholder in its body: {value!r}")


def _no_quote(value: str, what: str) -> None:
    """Text after a quote could look like the body's own keys and values in the approval
    dialog, such as a second status or notify_all."""
    if '"' in value:
        _fail(f"{what} holds no ASCII double quote: {value!r}")


def _no_padding(value: str, what: str) -> None:
    """The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    rest of the text out of view."""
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


def _edges(value: str, what: str) -> None:
    """No space or line break at the start or the end: the review cannot show them."""
    if value != value.strip():
        _fail(f"{what} starts or ends with a space or line break: {value!r}")


def _no_mention(value: str, what: str) -> None:
    """No word starts with an at sign: whether ClickUp makes `@name` a mention is not
    verified, so an `@` may only follow a letter or a digit, as in an e-mail address."""
    for index, character in enumerate(value):
        if character in _AT_SIGNS and (
            character != "@" or index == 0 or not value[index - 1].isalnum()
        ):
            _fail(f"{what} has a word that starts with an at sign: {value!r}")


def _no_marker(value: str, what: str) -> None:
    if MARKER_PREFIX.lower() in value.lower():
        _fail(f"{what} holds no marker of its own: {value!r}")


def check_status_choice(status: str, list_reply: object) -> None:
    """The status a new task starts in, checked against a LIST reply: exactly one of the List's
    statuses, by its exact name, of an active type, on a List that is not archived."""
    check_status(status)
    if not isinstance(list_reply, dict) or list_reply.get("archived") is True:
        _fail(f"the List is readable and not archived: {list_reply!r}")
        raise AssertionError("unreachable")
    statuses = list_reply.get("statuses")
    if not isinstance(statuses, list):
        _fail(f"the List has a list of statuses: {statuses!r}")
        raise AssertionError("unreachable")
    matches = [item for item in statuses if isinstance(item, dict) and item.get("status") == status]
    if len(matches) != 1:
        _fail(f"the status is exactly one of the List's statuses: {status!r}")
    if matches[0].get("type") not in STATUS_TYPES:
        _fail(f"a new task starts in a status of type {STATUS_TYPES}: {matches[0]!r}")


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


def _compact(text: str, parsed: object, what: str) -> None:
    """The text is compact JSON: it re-serializes identically, with or without ASCII escapes."""
    if text not in {compact(parsed), json.dumps(parsed, separators=(",", ":"))}:
        _fail(f"{what} is compact JSON: {text!r}")
