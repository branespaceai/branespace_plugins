"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's key file in their home folder and the version header, one `--json` body and the
one URL. The body is compact JSON with `query` and `variables`; the query is one of the thirteen
documents byte for byte, and each variable is checked against the type the query declares and
the rule for its name (the monday.com workbench kick-start's queries.py, model.py and
edits.py, simplified to what a reviewer can read). The documents' placeholders are accepted
only together, never mixed with real values.
"""

from __future__ import annotations

import datetime
import json
import re

from tests.support import (
    API,
    CONFIG_INDEX,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    MAX_CURSOR,
    MAX_DECIMALS,
    MAX_ID_DIGITS,
    MAX_KEY_ID,
    MAX_LABEL_ID,
    MAX_LONG_TEXT,
    MAX_NAME,
    MAX_NUMBER_DIGITS,
    MAX_PAGE,
    MAX_REVIEW_TEXT,
    MAX_TEXT,
    MAX_UPDATE,
    MAX_VALUES,
    PREFIX,
    QUERIES,
    VARIABLES,
    compact,
    hidden_characters,
    update_html,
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
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-monday/monday\.curl"
)
_ID = re.compile(rf"[1-9][0-9]{{0,{MAX_ID_DIGITS - 1}}}")
_KEY_ID = re.compile(rf"[A-Za-z0-9_-]{{1,{MAX_KEY_ID}}}")
_CURSOR = re.compile(r"[!#-\[\]-~]+")  # printable ASCII without space, '"' and '\'
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_NUMBER = re.compile(rf"-?[0-9]{{1,{MAX_NUMBER_DIGITS}}}(?:\.[0-9]{{1,{MAX_DECIMALS}}})?")
_HEADER = re.compile(r"(query|mutation) (Brane[A-Za-z]+)(?:\((?P<definitions>[^)]*)\))? \{")
_ENTITIES = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#x27;": "'"}
_PLACEHOLDER_IDS = {"board": "BOARD_ID", "item": "ITEM_ID"}
_FORM_BY_QUERY = {query: form for form, query in QUERIES.items()}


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
    if (
        len(arguments) <= len(PREFIX)
        or arguments[1:CONFIG_INDEX] != PREFIX[1:CONFIG_INDEX]
        or arguments[CONFIG_INDEX + 1 : len(PREFIX)] != PREFIX[CONFIG_INDEX + 1 :]
    ):
        _fail(f"request does not carry the exact fixed prefix: {arguments!r}")
    _check_config(arguments[CONFIG_INDEX], placeholder)
    tail = arguments[len(PREFIX) :]
    if len(tail) != 3 or tail[0] != "--json" or tail[2] != API:
        _fail(f"the tail is exactly --json, one body and {API}: {tail!r}")
    return check_body(tail[1], placeholder=placeholder)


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
              f"/.config/brane-monday/monday.curl: {argument!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {argument!r}")


# ---------------------------------------------------------------------------------------------
# The body: one of the thirteen documents and its typed variables


def check_body(body: str, *, placeholder: bool = True) -> str:
    """Check one --json value and return the form of its document; a real command (placeholder
    False) carries no placeholder."""
    if not body.startswith("{") or len(body.encode("utf-8")) > MAX_BODY_BYTES:
        _fail(f"--json takes one JSON object of at most {MAX_BODY_BYTES} bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict):
        _fail("the body is a JSON object")
    _compact(body, parsed, "the body")
    if tuple(parsed) != ("query", "variables"):
        _fail(f"the body has exactly the keys query and variables, in that order: {list(parsed)}")
    form = _FORM_BY_QUERY.get(parsed["query"])
    if form is None:
        _fail(f"the query is not one of the documents, byte for byte: {parsed['query']!r}")
        raise AssertionError("unreachable")
    variables = parsed["variables"]
    if not isinstance(variables, dict) or tuple(variables) != tuple(VARIABLES[form]):
        _fail(f"{form} takes exactly the variables {tuple(VARIABLES[form])}: {variables!r}")
        raise AssertionError("unreachable")
    for name, kind in definitions(QUERIES[form]).items():
        _check_variable(form, name, kind, variables[name], placeholder)
    _check_review_text(variables)
    return form


def definitions(query: str) -> dict[str, str]:
    """The variable definitions a document declares, as name to GraphQL type, in order."""
    header = _HEADER.match(query)
    if header is None:
        _fail(f"a document starts with a named query or mutation: {query[:40]!r}")
        raise AssertionError("unreachable")
    found: dict[str, str] = {}
    text = header["definitions"]
    for definition in text.split(", ") if text else ():
        name, separator, kind = definition.partition(": ")
        if not separator or not name.startswith("$") or name[1:] in found:
            _fail(f"a variable definition is `$name: Type`: {definition!r}")
        found[name[1:]] = kind
    return found


def _check_variable(form: str, name: str, kind: str, value: object,
                    placeholder: bool = True) -> None:
    if kind == "[ID!]!" and name in _PLACEHOLDER_IDS:
        if not isinstance(value, list) or len(value) != 1:
            _fail(f"{name} in {form} is a list of exactly one ID: {value!r}")
            raise AssertionError("unreachable")
        check_id(value[0], _PLACEHOLDER_IDS[name], placeholder)
    elif kind == "ID!" and name in _PLACEHOLDER_IDS:
        check_id(value, _PLACEHOLDER_IDS[name], placeholder)
    elif kind == "Int!" and name == "page":
        check_page(value)
    elif kind == "String!" and name == "cursor":
        check_cursor(value, placeholder)
    elif kind == "String!" and name == "group":
        check_key_id(value, "GROUP_ID", placeholder)
    elif kind == "String!" and name == "name":
        check_name(value, placeholder)
    elif kind == "String!" and name == "body":
        check_update_body(value, placeholder)
    elif kind == "JSON!" and name == "values":
        check_values(value, create=form == "CREATE", placeholder=placeholder)
    else:
        _fail(f"no rule for the variable {name}: {kind}")


def _placeholder_allowed(placeholder: bool, value: object) -> None:
    if not placeholder:
        _fail(f"a real command carries no placeholder in its body: {value!r}")


def check_id(value: object, name: str, placeholder: bool = True) -> None:
    """A monday.com ID: a string of 1 to 20 digits that does not start with 0."""
    if value == name:
        _placeholder_allowed(placeholder, value)
        return
    if not isinstance(value, str) or not _ID.fullmatch(value):
        _fail(f"an ID is a string of 1 to {MAX_ID_DIGITS} digits, not starting with 0: {value!r}")


def check_page(value: object) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= MAX_PAGE:
        _fail(f"a page is a whole number from 1 to {MAX_PAGE}: {value!r}")


def check_cursor(cursor: object, placeholder: bool = True) -> None:
    """A cursor verbatim: opaque printable ASCII without spaces, quotes or backslashes."""
    if cursor == "CURSOR":
        _placeholder_allowed(placeholder, cursor)
        return
    if not isinstance(cursor, str) or not 1 <= len(cursor) <= MAX_CURSOR:
        _fail(f"a cursor has 1 to {MAX_CURSOR} characters: {cursor!r}")
        raise AssertionError("unreachable")
    if not _CURSOR.fullmatch(cursor):
        _fail(f"a cursor is printable ASCII without spaces, quotes or backslashes: {cursor!r}")


def check_key_id(value: object, name: str | None = None, placeholder: bool = True) -> None:
    """A group or column ID from BOARD: 1 to 128 letters, digits, `_` or `-`."""
    if name is not None and value == name:
        _placeholder_allowed(placeholder, value)
        return
    if not isinstance(value, str) or not _KEY_ID.fullmatch(value):
        _fail(f"a group or column ID has 1 to {MAX_KEY_ID} letters, digits, _ or -: {value!r}")


def _line(value: object, limit: int, what: str) -> None:
    """One line of 1 to `limit` visible characters that is not blank."""
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        _fail(f"{what} is one line of 1 to {limit} characters: {value!r}")
        raise AssertionError("unreachable")
    if hidden_characters(value):
        _fail(f"{what} contains control or invisible characters: {value!r}")
    _edges(value, what)
    _no_padding(value, what)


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
    _no_padding(value, what)


def _edges(value: str, what: str) -> None:
    """No space or line break at the start or the end: the review cannot show them, and
    whether monday.com keeps them is not verified (SKILL.md, Column values)."""
    if value != value.strip():
        _fail(f"{what} starts or ends with a space or line break: {value!r}")


def _no_padding(value: str, what: str) -> None:
    """The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    rest of the text out of view."""
    if "   " in value or "\n\n\n" in value:
        _fail(f"{what} holds three spaces or three line breaks in a row: {value!r}")


def _no_quote(value: str, what: str) -> None:
    """Text after a quote could look like the body's own keys and values in the approval
    dialog, such as a second `values` or another column's `index`."""
    if '"' in value:
        _fail(f"{what} holds no ASCII double quote: {value!r}")


def _no_backslash(value: str, what: str) -> None:
    """VALUES is JSON inside a JSON string: without a backslash in its names and texts, every
    `\\"` in it is a quote of the documented shapes."""
    if "\\" in value:
        _fail(f"{what} in values holds no backslash: {value!r}")


def check_name(value: object, placeholder: bool = True) -> None:
    """An item name: one line of 1 to 255 characters."""
    if value == "NAME":
        _placeholder_allowed(placeholder, value)
        return
    _line(value, MAX_NAME, "an item name")
    _no_quote(value, "an item name")


# ---------------------------------------------------------------------------------------------
# Column values and the update body


def check_values(value: object, *, create: bool, placeholder: bool = True) -> None:
    """VALUES: a JSON string holding a compact object of 1 to 12 column IDs and their values."""
    if value == "VALUES":
        _placeholder_allowed(placeholder, value)
        return
    if not isinstance(value, str):
        _fail(f"values is one JSON string, not an object: {value!r}")
        raise AssertionError("unreachable")
    parsed = _strict_json(value)
    if not isinstance(parsed, dict) or not 1 <= len(parsed) <= MAX_VALUES:
        _fail(f"values holds an object of 1 to {MAX_VALUES} column IDs: {value!r}")
        raise AssertionError("unreachable")
    _compact(value, parsed, "values")
    for key, column_value in parsed.items():
        check_key_id(key)
        if create and (key == "name" or column_value is None):
            _fail(f"values of a new item hold no name and no null: {key!r}")
        if key == "name":
            check_name(column_value, placeholder)
            _no_backslash(column_value, "an item name")
        else:
            check_column_value(column_value)


def check_column_value(value: object) -> None:
    """One value of a text, long_text, status, date, numbers or checkbox column, or null."""
    if value is None:
        return
    if isinstance(value, str):
        # A text value or a numbers value; never "", which sets a numbers column to 0.
        _line(value, MAX_TEXT, "a text or numbers value")
        _no_quote(value, "a text or numbers value")
        _no_backslash(value, "a text or numbers value")
        return
    if not isinstance(value, dict) or len(value) != 1:
        _fail(f"a column value is a string, null or one of the four objects: {value!r}")
        raise AssertionError("unreachable")
    ((key, inner),) = value.items()
    if key == "text":
        _lines(inner, MAX_LONG_TEXT, "a long text value")
        _no_quote(inner, "a long text value")
        _no_backslash(inner, "a long text value")
    elif key == "index":
        if isinstance(inner, bool) or not isinstance(inner, int) or not 0 <= inner <= MAX_LABEL_ID:
            _fail(f"a status label ID is a whole number from 0 to {MAX_LABEL_ID}: {inner!r}")
    elif key == "date":
        check_date(inner)
    elif key == "checked":
        if inner != "true":
            _fail(f"a checkbox is checked with \"true\" and cleared with null: {inner!r}")
    else:
        _fail(f"a column value object is text, index, date or checked only: {value!r}")


def check_date(value: object) -> None:
    """A real calendar date as YYYY-MM-DD, with no time."""
    if not isinstance(value, str) or not _DATE.fullmatch(value):
        _fail(f"a date is YYYY-MM-DD: {value!r}")
        raise AssertionError("unreachable")
    try:
        datetime.date.fromisoformat(value)
    except ValueError as error:
        raise PolicyError(f"a date is a real calendar date: {value!r}") from error


def check_number(value: object) -> None:
    """The numbers rule the Agent follows for a numbers column (SKILL.md, Column values)."""
    if not isinstance(value, str) or not _NUMBER.fullmatch(value):
        _fail(f"a number is a decimal string of up to {MAX_NUMBER_DIGITS} digits: {value!r}")


def check_update_body(value: object, placeholder: bool = True) -> None:
    """The kick-start's safe_update_body: `<p>`, escaped plain text with `<br>`, `</p>`. Its
    quotes are written as `&quot;`, so it holds no ASCII double quote either."""
    if value == "<p>TEXT</p>":
        _placeholder_allowed(placeholder, value)
        return
    if not isinstance(value, str) or not value.startswith("<p>") or not value.endswith("</p>"):
        _fail(f"an update body is one <p> element: {value!r}")
        raise AssertionError("unreachable")
    lines = []
    for line in value[3:-4].split("<br>"):
        if any(character in line for character in "<>\"'"):
            _fail(f"an update body holds no markup but <p> and <br>: {value!r}")
        if re.search(r"&(?!amp;|lt;|gt;|quot;|#x27;)", line):
            _fail(f"every & in an update body starts one of the five escapes: {value!r}")
        for entity, character in _ENTITIES.items():
            if entity != "&amp;":
                line = line.replace(entity, character)
        lines.append(line.replace("&amp;", "&"))
    text = "\n".join(lines)
    check_update_text(text)
    if update_html(text) != value:
        _fail(f"an update body is the exact escaped form of its text: {value!r}")


def check_update_text(text: object) -> None:
    """The text of an update: 1 to 1,000 characters of plain text, line breaks allowed."""
    _lines(text, MAX_UPDATE, "an update text")


def _check_review_text(variables: dict) -> None:
    """The names and texts of one change hold at most 3,000 characters together, so that its
    review fits what Branespace passes on to later turns. The values before, which the review
    adds, are not in the body, so this checks the agreed ones alone; a string that looks like a
    number may be a numbers value, so it does not count."""
    texts = []
    if variables.get("name") not in (None, "NAME"):
        texts.append(variables["name"])
    if variables.get("values") not in (None, "VALUES"):
        for value in json.loads(variables["values"]).values():
            if isinstance(value, dict) and "text" in value:
                texts.append(value["text"])
            elif isinstance(value, str) and not _NUMBER.fullmatch(value):
                texts.append(value)
    if sum(map(len, texts)) > MAX_REVIEW_TEXT:
        _fail(f"the names and texts of one change hold at most {MAX_REVIEW_TEXT} characters "
              "together")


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
