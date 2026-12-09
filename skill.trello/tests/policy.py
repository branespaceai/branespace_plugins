"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's key file in their home folder, one URL that is one of the documented URLs
character for character with only its IDs and, for COMMENTS, its page filled in, and for a write
one `--json` body, after `-X PUT` for an update or an archive, with the documented keys in order
and the text rules. The documents' placeholders are accepted only together, never mixed with real
values.
"""

from __future__ import annotations

import json
import re
from datetime import datetime

from tests.support import (
    API,
    BODY_NAMES,
    CARD_KEYS,
    COMMENT_KEYS,
    CONFIG_INDEX,
    HEX_ID,
    MARKED_TEXT,
    MARKER_PREFIX,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    MAX_IDS,
    MAX_NAME,
    MAX_TEXT,
    PAGE,
    POSITIONS,
    PREFIX,
    READS,
    ROUTES,
    SHORT_LINK,
    SHORT_LINK_FORMS,
    UPDATE_KEYS,
    compact,
    hidden_characters,
)

_CURL_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*curl")
# Folders that other accounts, other computers or removable disks can fill, in any case, since
# macOS file systems usually ignore it: macOS's /System/Volumes also reaches /private and
# /Users/Shared through its Data volume, every account can write to its /Library/Caches and
# /Library/AppStore, its automounter puts network shares under /Network and /net, and its top-level
# dot folders such as /.vol, /.nofollow and /.resolve lead into any folder; Linux mounts removable
# disks under /media and /run/media and other disks under /mnt (WSL mounts Windows drives there),
# may share /run/lock and /run/shm, and its /proc leads into any folder (/proc/self/root/tmp is
# /tmp). These rules read only the path's text: setup step 1 has the user check where a link leads.
_SHARED_FOLDER = re.compile(
    r"/(?:\.[^/]*|tmp|private|var|dev|proc|mnt|volumes|system/volumes|network|net|media"
    r"|run/media|run/lock|run/shm|users/shared|library/caches|library/appstore)/",
    re.IGNORECASE,
)
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by the
# key file of setup step 5; never /Users/Shared, which every account can write to.
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-trello/trello\.curl"
)
_MARKER = re.compile(r"\[branespace-trello:[0-9a-f]{32}\]")
# An at sign may start a mention unless it follows a letter or a digit, as in an e-mail address;
# the full-width and the small at sign never appear.
_AT_SIGNS = frozenset("@\uff20\ufe6b")
# curl expands these into several requests unless -g is given, which the forms never do.
_GLOB = frozenset("[]{}")
# A due date: a moment in UTC in whole minutes, as SKILL.md writes it.
_DUE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:00\.000Z")
_ARCHIVE_BODY = '{"closed":true}'
# The writes whose URL names a card, and the two that share it, told apart by their body.
_POST_WRITES = ("CREATE_CARD", "ADD_COMMENT")


def _values(form: str) -> dict[str, str]:
    """Each placeholder of a form's URL and the pattern of the values that may replace it."""
    ids = f"{HEX_ID}|{SHORT_LINK}" if form in SHORT_LINK_FORMS else HEX_ID
    return {"BOARD_ID": ids, "LIST_ID": HEX_ID, "CARD_ID": ids, "PAGE": PAGE}


def _pattern(form: str) -> re.Pattern[str]:
    """A route as an exact pattern: its text escaped and each placeholder as itself or a value."""
    pattern = re.escape(ROUTES[form])
    for name, value in _values(form).items():
        pattern = pattern.replace(name, f"(?P<{name}>{name}|{value})")
    return re.compile(pattern)


_PATTERNS = {form: _pattern(form) for form in ROUTES}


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
        if type(argument) is not str:
            _fail(f"every argument is a string: {argument!r}")
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            _fail(f"argument over {MAX_ARGUMENT_BYTES} bytes")
    placeholder = _check_program(arguments)
    if len(arguments) <= len(PREFIX) or arguments[1:CONFIG_INDEX] != PREFIX[1:CONFIG_INDEX]:
        _fail(f"request does not carry the exact fixed prefix: {arguments!r}")
    _check_config(arguments[CONFIG_INDEX], placeholder)
    tail = arguments[len(PREFIX) :]
    if len(tail) == 1:
        return check_url(tail[0], forms=READS, placeholder=placeholder)
    if len(tail) == 3 and tail[0] == "--json":
        form = check_url(tail[2], forms=_POST_WRITES, placeholder=placeholder)
        return check_body(form, tail[1], placeholder=placeholder)
    if len(tail) == 5 and tail[:3] == ("-X", "PUT", "--json"):
        check_url(tail[4], forms=("UPDATE_CARD",), placeholder=placeholder)
        return check_put_body(tail[3], placeholder=placeholder)
    _fail("the tail is one URL, --json, one body and one URL, or -X PUT --json, one body and one "
          f"URL: {tail!r}")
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
              f"/.config/brane-trello/trello.curl: {argument!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {argument!r}")


# ---------------------------------------------------------------------------------------------
# The URL: one documented route, character for character, with only its values filled in


def check_url(url: str, *, forms: tuple[str, ...], placeholder: bool = True) -> str:
    """Return the form among `forms` whose URL this is, or raise AssertionError; a real command
    (placeholder False) carries no placeholder."""
    if not url.startswith(API):
        _fail(f"the last argument must start with {API}: {url!r}")
    if _GLOB & set(url):
        _fail(f"a URL never holds [, ], {{ or }}, which curl expands: {url!r}")
    route = url[len(API) :]
    for form in forms:
        match = _PATTERNS[form].fullmatch(route)
        if match:
            if not placeholder and any(value == name for name, value in match.groupdict().items()):
                _fail(f"a real command carries no placeholder in its URL: {url!r}")
            return form
    _fail(f"the URL is not one of the documented URLs of {forms}: {url!r}")
    raise AssertionError("unreachable")


# ---------------------------------------------------------------------------------------------
# The bodies of the four writes


def check_body(form: str, body: str, *, placeholder: bool = True) -> str:
    """Check the --json value of a new card or a comment and return the form."""
    if body == BODY_NAMES[form]:
        _placeholder_allowed(placeholder, body)
        return form
    parsed = _object(body)
    if form == "CREATE_CARD":
        _keys(parsed, CARD_KEYS)
        check_id(parsed["idList"], "LIST_ID", placeholder)
        check_name(parsed["name"], placeholder)
        check_marked_text(parsed["desc"], "a new card's description", placeholder,
                          marker_alone=True)
    elif form == "ADD_COMMENT":
        _keys(parsed, COMMENT_KEYS)
        check_marked_text(parsed["text"], "a comment", placeholder)
    else:
        _fail(f"{form} takes no body after --json alone")
    return form


def check_put_body(body: str, *, placeholder: bool = True) -> str:
    """Check the --json value after -X PUT: exactly the archive body, or an update body; return
    the form."""
    if body in ("UPDATE_BODY", "ARCHIVE_BODY"):
        _placeholder_allowed(placeholder, body)
        return "UPDATE_CARD" if body == "UPDATE_BODY" else "ARCHIVE_CARD"
    if body == _ARCHIVE_BODY:
        return "ARCHIVE_CARD"
    parsed = _object(body)
    keys = tuple(parsed)
    if not keys or keys != tuple(key for key in UPDATE_KEYS if key in parsed):
        _fail(f"an update has some of the keys {UPDATE_KEYS}, at least one, in that order and no "
              f"other: {list(parsed)}")
    for key, value in parsed.items():
        if key == "name":
            check_name(value, placeholder)
        elif key == "desc":
            if value == "TEXT":
                _placeholder_allowed(placeholder, value)
            elif value != "":
                check_text(value, "a new description")
        elif key == "due":
            check_due(value, placeholder)
        elif key == "idList":
            check_id(value, "LIST_ID", placeholder)
        elif key == "pos":
            if value == "POS":
                _placeholder_allowed(placeholder, value)
            elif type(value) is not str or value not in POSITIONS:
                _fail(f"pos is top or bottom: {value!r}")
        else:
            check_ids(value, "LABEL_IDS" if key == "idLabels" else "MEMBER_IDS", placeholder)
    return "UPDATE_CARD"


def _object(body: str) -> dict:
    """One compact JSON object of at most 8,192 bytes, each key once, every character as it is."""
    if not body.startswith("{") or len(body.encode("utf-8")) > MAX_BODY_BYTES:
        _fail(f"--json takes one JSON object of at most {MAX_BODY_BYTES} bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict):
        _fail("the body is a JSON object")
        raise AssertionError("unreachable")
    if body != compact(parsed):
        _fail(f"the body is compact JSON with every character as it is, no \\u escapes: {body!r}")
    return parsed


def _keys(body: dict, expected: tuple[str, ...]) -> None:
    if tuple(body) != expected:
        _fail(f"the body has exactly the keys {expected}, in that order: {list(body)}")


def _placeholder_allowed(placeholder: bool, value: str) -> None:
    if not placeholder:
        _fail(f"a real command carries no placeholder in its body: {value!r}")


def check_id(value: object, name: str, placeholder: bool = True) -> None:
    """A list ID in a body: 24 hexadecimal characters, or the documents' placeholder."""
    if value == name:
        _placeholder_allowed(placeholder, value)
        return
    if type(value) is not str or not re.fullmatch(HEX_ID, value):
        _fail(f"an ID is 24 hexadecimal characters: {value!r}")


def check_ids(value: object, name: str, placeholder: bool = True) -> None:
    """A card's whole new set of labels or members: up to 10 IDs joined by commas, each once, or
    empty to remove them all."""
    if value == name:
        _placeholder_allowed(placeholder, value)
        return
    if type(value) is not str:
        _fail(f"{name} is a string: {value!r}")
        raise AssertionError("unreachable")
    if value == "":
        return
    ids = value.split(",")
    if len(ids) > MAX_IDS or len({item.lower() for item in ids}) != len(ids):
        _fail(f"{name} holds at most {MAX_IDS} IDs, each once: {value!r}")
    for item in ids:
        if not re.fullmatch(HEX_ID, item):
            _fail(f"{name} holds 24-character IDs joined by commas without spaces: {value!r}")


def check_due(value: object, placeholder: bool = True) -> None:
    """A due date: null to remove it, or a moment in UTC in whole minutes."""
    if value is None:
        return
    if value == "DUE":
        _placeholder_allowed(placeholder, value)
        return
    if type(value) is not str or not _DUE.fullmatch(value):
        _fail(f"due is null or YYYY-MM-DDTHH:MM:00.000Z: {value!r}")
        raise AssertionError("unreachable")
    try:
        datetime.strptime(value, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError as error:
        raise PolicyError(f"due is a real date and time: {value!r}") from error


def check_marked_text(value: object, what: str, placeholder: bool = True, *,
                      marker_alone: bool = False) -> None:
    """A new card's description or a comment: the agreed text, a blank line and one marker; a new
    card's description may be the marker alone."""
    if value == MARKED_TEXT:
        _placeholder_allowed(placeholder, value)
        return
    if type(value) is not str:
        _fail(f"{what} is a JSON string: {value!r}")
        raise AssertionError("unreachable")
    if marker_alone and _MARKER.fullmatch(value):
        return
    text, separator, marker = value.rpartition("\n\n")
    if not separator or not _MARKER.fullmatch(marker):
        _fail(f"{what} ends with a blank line and the marker: {value[-80:]!r}")
    check_text(text, what)


def check_text(text: object, what: str = "a text") -> None:
    """The agreed text: 1 to 1,500 visible characters, line breaks allowed."""
    if type(text) is not str or not text.strip() or len(text) > MAX_TEXT:
        _fail(f"{what} has 1 to {MAX_TEXT} characters: {text!r}")
        raise AssertionError("unreachable")
    if [character for character in hidden_characters(text) if character != "\n"]:
        _fail(f"{what} has no control or invisible characters but line breaks: {text!r}")
    _edges(text, what)
    if any(line.endswith(" ") for line in text.split("\n")):
        _fail(f"{what} has a line that ends in a space: {text!r}")
    _no_quote(text, what)
    _no_padding(text, what)
    _no_mention(text, what)
    _no_marker(text, what)


def check_name(value: object, placeholder: bool = True) -> None:
    """A card name: one line of 1 to 200 visible characters."""
    if value == "NAME":
        _placeholder_allowed(placeholder, value)
        return
    if type(value) is not str or not value.strip() or len(value) > MAX_NAME:
        _fail(f"a card name is one line of 1 to {MAX_NAME} characters: {value!r}")
        raise AssertionError("unreachable")
    if hidden_characters(value):
        _fail(f"a card name has no control or invisible characters: {value!r}")
    _edges(value, "a card name")
    _no_quote(value, "a card name")
    _no_padding(value, "a card name")
    _no_mention(value, "a card name")
    _no_marker(value, "a card name")


def _edges(value: str, what: str) -> None:
    """No space or line break at the start or the end: the review cannot show them."""
    if value != value.strip():
        _fail(f"{what} starts or ends with a space or line break: {value!r}")


def _no_quote(value: str, what: str) -> None:
    """Text after a quote could look like the body's own keys and values in the approval dialog,
    such as a second idList."""
    if '"' in value:
        _fail(f"{what} holds no ASCII double quote: {value!r}")


def _no_padding(value: str, what: str) -> None:
    """The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    rest of the text out of view."""
    if "   " in value or "\n\n\n" in value:
        _fail(f"{what} holds three spaces or three line breaks in a row: {value!r}")


def _no_mention(value: str, what: str) -> None:
    """No word starts with an at sign: Trello may notify a member named after one (not verified),
    so an `@` may only follow a letter or a digit, as in an e-mail address."""
    for index, character in enumerate(value):
        if character in _AT_SIGNS and (
            character != "@" or index == 0 or not value[index - 1].isalnum()
        ):
            _fail(f"{what} has a word that starts with an at sign: {value!r}")


def _no_marker(value: str, what: str) -> None:
    if MARKER_PREFIX.lower() in value.lower():
        _fail(f"{what} holds no marker of its own: {value!r}")


# ---------------------------------------------------------------------------------------------
# Strict JSON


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
