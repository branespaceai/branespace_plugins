"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's key file in their home folder, one URL that is one of the documented URLs
character for character with only its mailbox ID, folder, UID and page filled in, and for the
search and the two sends one `--json` body with the documented keys in order and the date,
term, address, text and size rules (the Hostinger Mail kick-start's transport.py, api.py and
model.py, narrowed to what a reviewer can read in the approval dialog). The documents'
placeholders are accepted only together, never mixed with real values.
"""

from __future__ import annotations

import datetime
import json
import re

from tests.support import (
    API,
    BODY_NAMES,
    CONFIG_INDEX,
    FOLDER_PATTERN,
    MAX_ADDRESS,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    MAX_FOLDER,
    MAX_LOCAL_PART,
    MAX_RECIPIENTS,
    MAX_SUBJECT,
    MAX_TERMS,
    MAX_TEXT,
    MAX_UID,
    PLACEHOLDER_BODIES,
    PREFIX,
    REFERENCE_KEYS,
    REPLY_KEYS,
    ROUTES,
    SEARCH_KEYS,
    SEND_KEYS,
    URL_READS,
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
# skill's key file; never /Users/Shared, which every account can write to (in any case, since
# macOS file systems usually ignore it).
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-hostinger/hostinger\.curl"
)
# /usr/bin/env would set a leading NAME=value as an environment variable, such as CURL_HOME or
# a proxy, and curl would take one anywhere else as one more URL.
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# curl expands these into several requests unless -g is given, which the forms never do.
_GLOB = frozenset("[]{}")
_FOLDER = re.compile(FOLDER_PATTERN)
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# A plain ASCII address: a dot-atom of letters, digits, `_`, `%`, `+` and `-` before the `@`,
# and a domain of at least two labels that do not start or end with `-`, the last one starting
# with a letter.
_LOCAL = re.compile(r"[A-Za-z0-9_%+-]+(?:[.][A-Za-z0-9_%+-]+)*")
_LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
_LAST_LABEL = re.compile(r"[A-Za-z](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
# The routes that carry a body: the search, and the send route, which SEND and REPLY share.
_BODY_ROUTES = ("SEARCH", "SEND")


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
        if _ENV_ASSIGNMENT.match(argument):
            _fail(f"environment assignment {argument!r} in {arguments!r}")
    placeholder = _check_program(arguments)
    if len(arguments) <= len(PREFIX) or arguments[1:CONFIG_INDEX] != PREFIX[1:CONFIG_INDEX]:
        _fail(f"request does not carry the exact fixed prefix: {arguments!r}")
    _check_config(arguments[CONFIG_INDEX], placeholder)
    tail = arguments[len(PREFIX) :]
    if len(tail) == 1:
        return check_url(tail[0], body=False, placeholder=placeholder)
    if len(tail) == 3 and tail[0] == "--json":
        route = check_url(tail[2], body=True, placeholder=placeholder)
        return check_body(route, tail[1], placeholder=placeholder)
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


def _check_config(value: str, placeholder: bool) -> None:
    # A real curl with the placeholder would read a file named CONFIG in the working folder.
    if value == "CONFIG":
        if not placeholder:
            _fail(f"CONFIG is a placeholder; a real curl path needs the real file: {value!r}")
        return
    if not _CONFIG.fullmatch(value) or _dot_parts(value):
        _fail("-K takes the user's file in their home folder, /Users/NAME or /home/NAME, then "
              f"/.config/brane-hostinger/hostinger.curl: {value!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {value!r}")


# ---------------------------------------------------------------------------------------------
# The URL: one documented route, character for character, with only its values filled in


def check_url(url: str, *, body: bool, placeholder: bool = True) -> str:
    """Return the form whose URL this is: a read without a body, or the search or send route
    with one. The send route returns "SEND"; its body decides between SEND and REPLY. A real
    command (placeholder False) carries no placeholder."""
    if not url.startswith(API):
        _fail(f"the last argument must start with {API}: {url!r}")
    if _GLOB & set(url):
        _fail(f"a URL never holds [, ], {{ or }}, which curl expands: {url!r}")
    route = url[len(API) :]
    for form in _BODY_ROUTES if body else URL_READS:
        match = _PATTERNS[form].fullmatch(route)
        if match:
            if not placeholder and any(value == name for name, value in match.groupdict().items()):
                _fail(f"a real command carries no placeholder in its URL: {url!r}")
            _check_values(match, url)
            return form
    kind = "search or send" if body else "read"
    _fail(f"the URL is not one of the documented {kind} URLs: {url!r}")
    raise AssertionError("unreachable")


def _check_values(match: re.Match[str], url: str) -> None:
    """A folder path of at most 200 characters and a UID that fits 32 bits."""
    values = match.groupdict()
    folder, uid = values.get("FOLDER"), values.get("UID")
    if folder and folder != "FOLDER" and len(folder) > MAX_FOLDER:
        _fail(f"a folder path has at most {MAX_FOLDER} characters: {url!r}")
    if uid and uid != "UID" and int(uid) > MAX_UID:
        _fail(f"a UID is at most {MAX_UID}: {url!r}")


# ---------------------------------------------------------------------------------------------
# The bodies of the search and the two sends


def check_body(route: str, body: str, *, placeholder: bool = True) -> str:
    """Check one --json value for the search or send route and return the form; a real command
    (placeholder False) carries no placeholder."""
    names = ("SEARCH",) if route == "SEARCH" else WRITES
    for name in names:
        if body == BODY_NAMES[name] or body in PLACEHOLDER_BODIES[name]:
            if not placeholder:
                _fail(f"a placeholder body goes only with the placeholder CONFIG: {body!r}")
            return name
    if body in BODY_NAMES.values() or any(body in bodies for bodies in PLACEHOLDER_BODIES.values()):
        _fail(f"{body} does not belong to the {route} route")
    if not body.startswith("{") or len(body.encode("utf-8")) > MAX_BODY_BYTES:
        _fail(f"--json takes one JSON object of at most {MAX_BODY_BYTES} bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict):
        _fail("the body is a JSON object")
        raise AssertionError("unreachable")
    _compact(body, parsed)
    if route == "SEARCH":
        check_search(parsed)
        return "SEARCH"
    return check_send(parsed)


def check_search(body: dict) -> None:
    """`since`, alone or with exactly one of before, from, to, subject or text."""
    keys = tuple(body)
    if keys not in SEARCH_KEYS:
        _fail(f"a search has the keys of one of the six forms, in order: {list(body)}")
    since = check_date(body["since"])
    if len(keys) == 1:
        return
    key = keys[1]
    if key == "before":
        if check_date(body["before"]) <= since:
            _fail(f"before is later than since: {body!r}")
    else:
        check_term(body[key], key)


def check_date(value: object) -> datetime.date:
    """A day written YYYY-MM-DD that exists."""
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        _fail(f"a date is written YYYY-MM-DD: {value!r}")
        raise AssertionError("unreachable")
    try:
        return datetime.date.fromisoformat(value)
    except ValueError as error:
        raise PolicyError(f"a date is a real day: {value!r}") from error


def check_term(value: object, key: str) -> None:
    """A search term: one line of 1 to 320 characters for from and to, 1,024 otherwise."""
    _line(value, MAX_TERMS[key], f"a {key} term")


def check_send(body: dict) -> str:
    """A new email or a reply: recipients, subject and text, and for a reply the original."""
    keys = tuple(body)
    if keys in SEND_KEYS:
        form = "SEND"
    elif keys in REPLY_KEYS:
        form = "REPLY"
    else:
        _fail(f"a send has exactly the keys to, cc (if any), subject and text, and a reply "
              f"then inReplyTo, in that order: {list(body)}")
        raise AssertionError("unreachable")
    # A `cc` key that is present must hold addresses: `null` or `[]` never stands for none.
    check_recipients(body["to"], *([body["cc"]] if "cc" in body else []))
    check_subject(body["subject"])
    check_text(body["text"])
    if form == "REPLY":
        check_reference(body["inReplyTo"])
    return form


def check_recipients(to: object, *cc: object) -> None:
    """1 to 20 plain addresses in all, in `to` and an optional `cc`, none of them twice."""
    lists = [("to", to)] + [("cc", value) for value in cc]
    everyone: list[str] = []
    for name, value in lists:
        if not isinstance(value, list) or not 1 <= len(value) <= MAX_RECIPIENTS:
            _fail(f"{name} holds 1 to {MAX_RECIPIENTS} addresses: {value!r}")
            raise AssertionError("unreachable")
        for item in value:
            check_address(item)
        everyone += value
    if len(everyone) > MAX_RECIPIENTS:
        _fail(f"at most {MAX_RECIPIENTS} recipients in all: {everyone!r}")
    if len({item.lower() for item in everyone}) != len(everyone):
        _fail(f"the recipients repeat an address: {everyone!r}")


def check_address(value: object) -> None:
    """One plain ASCII e-mail address, with no name and no angle brackets."""
    if not isinstance(value, str) or len(value) > MAX_ADDRESS or value.count("@") != 1:
        _fail(f"an address is one plain ASCII e-mail address of at most {MAX_ADDRESS}: {value!r}")
        raise AssertionError("unreachable")
    local, domain = value.split("@")
    labels = domain.split(".")
    if (
        len(local) > MAX_LOCAL_PART
        or not _LOCAL.fullmatch(local)
        or len(labels) < 2
        or not all(_LABEL.fullmatch(label) for label in labels[:-1])
        or not _LAST_LABEL.fullmatch(labels[-1])
    ):
        _fail(f"an address is one plain ASCII e-mail address of at most {MAX_ADDRESS}: {value!r}")


def check_subject(value: object) -> None:
    """A subject: one line of 1 to 200 characters, never an ASCII double quote or three spaces
    in a row."""
    _line(value, MAX_SUBJECT, "a subject")
    _no_quote(value, "a subject")
    _no_runs(value, "a subject")


def check_text(value: object) -> None:
    """The email's plain text: 1 to 3,000 characters, line breaks allowed, never an ASCII double
    quote or three spaces or three line breaks in a row."""
    _lines(value, MAX_TEXT, "a text")
    _no_quote(value, "a text")
    _no_runs(value, "a text")


def _no_quote(value: str, what: str) -> None:
    """The subject comes before `text` and the text before a reply's `inReplyTo`: text after a
    quote could look like the body's own keys and values in the approval dialog."""
    if '"' in value:
        _fail(f"{what} holds no ASCII double quote: {value!r}")


def _no_runs(value: str, what: str) -> None:
    """The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    rest of a subject or text out of view."""
    if "   " in value or "\n\n\n" in value:
        _fail(f"{what} holds three spaces or three line breaks in a row: {value!r}")


def check_folder(value: object) -> None:
    """A folder path as FOLDERS shows it, in the documented characters."""
    if not isinstance(value, str) or len(value) > MAX_FOLDER or not _FOLDER.fullmatch(value):
        _fail(f"a folder path is 1 to {MAX_FOLDER} letters, digits, _ and - in parts joined "
              f"by single dots: {value!r}")


def check_reference(value: object) -> None:
    """The original of a reply: exactly its UID, a JSON number, and its folder, in that order."""
    if not isinstance(value, dict) or tuple(value) != REFERENCE_KEYS:
        _fail(f"inReplyTo has exactly the keys uid and folder, in that order: {value!r}")
        raise AssertionError("unreachable")
    uid = value["uid"]
    if isinstance(uid, bool) or not isinstance(uid, int) or not 1 <= uid <= MAX_UID:
        _fail(f"a UID is an unquoted whole number from 1 to {MAX_UID}: {uid!r}")
    check_folder(value["folder"])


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
    """No space or line break at the start or the end: the review cannot show them."""
    if value != value.strip():
        _fail(f"{what} starts or ends with a space or line break: {value!r}")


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
        _fail(f"the body is compact JSON: {text!r}")
