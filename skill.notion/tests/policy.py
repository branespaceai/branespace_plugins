"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's key file in their home folder and the version header, one URL on a documented
route, the paging options of the two GET lists, and for a POST or the PATCH one body with the
documented keys, fixed values and text rules (the Notion workbench kick-start's api.py and
writes.py, simplified to what a reviewer can read). The documents' placeholders are accepted only
together, never mixed with real values.
"""

from __future__ import annotations

import json
import re
from urllib.parse import unquote

from tests.support import (
    API,
    BODY_FORMS,
    CONFIG_INDEX,
    MARKER_PREFIX,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    MAX_CURSOR,
    MAX_NOTE,
    MAX_PROPERTY_ID,
    MAX_SEGMENT,
    MAX_SEGMENTS,
    MAX_TEXT,
    MAX_TITLE,
    PREFIX,
    SORT,
    compact,
    hidden_characters,
)

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
# A route's ID, or the documents' placeholder; the group is named after the placeholder.
_ID = rf"(?P<ID>{UUID}|ID)"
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
# key file of setup step 5; never /Users/Shared, which every account can write to.
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-notion/notion\.curl"
)
# Notion URL-encodes property IDs in its replies (encodeURIComponent's unreserved set).
_PROPERTY_ID = re.compile(r"[A-Za-z0-9%._~!*'()-]+")
_BAD_PERCENT = re.compile(r"%(?![0-9A-Fa-f]{2})")
_CURSOR = re.compile(r"[!#-\[\]-~]+")  # printable ASCII without space, '"' and '\'
_MARKER = re.compile(r"\[branespace-notion:[0-9a-f]{32}\]")
_ROUTES = (
    (re.compile(r"users/me"), "get", "whoami"),
    (re.compile(r"search"), "post", "search"),
    (re.compile(rf"pages/{_ID}"), "get", "read page"),
    (re.compile(rf"pages/{_ID}/markdown"), "get", "read markdown"),
    (re.compile(rf"databases/{_ID}"), "get", "read database"),
    (re.compile(rf"data_sources/{_ID}"), "get", "read data source"),
    (re.compile(rf"blocks/{_ID}"), "get", "read block"),
    (re.compile(rf"blocks/{_ID}/children"), "children", "read children"),
    (re.compile(rf"pages/{_ID}/properties/(?P<PROPERTY_ID>{_PROPERTY_ID.pattern})"), "list",
     "read property"),
    (re.compile(rf"data_sources/{_ID}/query"), "post", "query rows"),
    (re.compile(r"pages"), "post", "create child page"),
)


class PolicyError(AssertionError):
    """A request outside the documented forms."""


def _fail(message: str) -> None:
    raise PolicyError(message)


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the label of one documented request, or raise AssertionError."""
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
    *options, url = arguments[len(PREFIX) :]
    kind, name = _route(url, placeholder)
    options = tuple(options)
    if kind == "get" and options == ():
        return name
    if kind in {"children", "list"} and _paging(options, placeholder):
        return name
    if kind == "children" and len(options) == 4 and options[:3] == ("-X", "PATCH", "--json"):
        return check_body("append note", options[3], placeholder=placeholder)
    if kind == "post" and len(options) == 2 and options[0] == "--json":
        return check_body(name, options[1], placeholder=placeholder)
    _fail(f"tail is not one of the allowed forms for {url!r}: {options!r}")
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
              f"/.config/brane-notion/notion.curl: {argument!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {argument!r}")


def _route(url: str, placeholder: bool = True) -> tuple[str, str]:
    if not url.startswith(API):
        _fail(f"the last argument must start with {API}: {url!r}")
    route = url[len(API) :]
    if not re.fullmatch(r"[A-Za-z0-9/_%.~!*'()-]+", route):
        _fail(f"route has characters outside the documented forms: {url!r}")
    for pattern, kind, name in _ROUTES:
        match = pattern.fullmatch(route)
        if match:
            if "PROPERTY_ID" in pattern.groupindex:
                check_property_id(match["PROPERTY_ID"])
            if not placeholder and any(value == key for key, value in match.groupdict().items()):
                _fail(f"a real command carries no placeholder in its URL: {url!r}")
            return kind, name
    _fail(f"route is not one of the allowed routes: {url!r}")
    raise AssertionError("unreachable")


def _paging(options: tuple[str, ...], placeholder: bool = True) -> bool:
    if options == ("--url-query", "page_size=50"):
        return True
    if len(options) == 4 and options[:3] == ("--url-query", "page_size=50", "--url-query"):
        value = options[3]
        if not value.startswith("start_cursor="):
            _fail(f"the second --url-query is start_cursor=CURSOR: {value!r}")
        check_cursor(value.removeprefix("start_cursor="), placeholder)
        return True
    return False


def check_cursor(cursor: object, placeholder: bool = True) -> None:
    """next_cursor verbatim: opaque printable ASCII without spaces, quotes or backslashes."""
    if cursor == "CURSOR":
        _placeholder_allowed(placeholder, cursor)
        return
    if not isinstance(cursor, str) or not 1 <= len(cursor) <= MAX_CURSOR:
        _fail(f"a cursor has 1 to {MAX_CURSOR} characters: {cursor!r}")
        raise AssertionError("unreachable")
    if not _CURSOR.fullmatch(cursor):
        _fail(f"a cursor is printable ASCII without spaces, quotes or backslashes: {cursor!r}")


def check_property_id(value: str) -> None:
    """A property ID as Notion returns it, already URL-encoded, never encoded again."""
    if value == "PROPERTY_ID":
        return
    if not 1 <= len(value) <= MAX_PROPERTY_ID or not _PROPERTY_ID.fullmatch(value):
        _fail(f"a property ID has 1 to {MAX_PROPERTY_ID} URL-encoded characters: {value!r}")
    if _BAD_PERCENT.search(value):
        _fail(f"every % in a property ID starts a two-digit hex code: {value!r}")
    decoded = unquote(value)
    if decoded in {".", ".."} or "/" in decoded or any(ord(c) < 0x20 or ord(c) == 0x7F for c in decoded):
        _fail(f"a property ID never decodes to a path part or a control character: {value!r}")


def check_id(value: object, placeholder: bool = True) -> None:
    if not isinstance(value, str) or not re.fullmatch(_ID, value):
        _fail(f"an ID is a lower-case hyphenated UUID: {value!r}")
    if value == "ID":
        _placeholder_allowed(placeholder, value)


def _placeholder_allowed(placeholder: bool, value: str) -> None:
    if not placeholder:
        _fail(f"a real command carries no placeholder in its URL or body: {value!r}")


def _no_quote(value: str, what: str) -> None:
    """Text after a quote could look like the body's own keys and values in the approval
    dialog, such as a second filter or position."""
    if '"' in value:
        _fail(f"{what} holds no ASCII double quote: {value!r}")


def _no_padding(value: str, what: str) -> None:
    """The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    rest of the text out of view."""
    if "   " in value or "\n\n\n" in value:
        _fail(f"{what} holds three spaces or three line breaks in a row: {value!r}")


# ---------------------------------------------------------------------------------------------
# Bodies


def check_body(form: str, body: str, *, placeholder: bool = True) -> str:
    """Check one --json value for the route's form and return the form's label; a real command
    (placeholder False) carries no placeholder."""
    if body in BODY_FORMS:
        if BODY_FORMS[body] != form:
            _fail(f"{body} does not belong to {form}")
        if not placeholder:
            _fail(f"a placeholder body goes only with the placeholder CONFIG: {body!r}")
        return form
    if not body.startswith("{") or len(body.encode("utf-8")) > MAX_BODY_BYTES:
        _fail(f"--json takes one JSON object of at most {MAX_BODY_BYTES} bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict):
        _fail("the body is a JSON object")
    if body not in {compact(parsed), json.dumps(parsed, separators=(",", ":"))}:
        _fail(f"the body is compact JSON: {body!r}")
    checks = {
        "search": _check_search, "query rows": _check_query, "append note": _check_note_body,
        "create child page": _check_child_page,
    }
    checks[form](parsed, placeholder)
    return form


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


def _same(value: object, expected: object) -> bool:
    # JSON equality that keeps key order and keeps true apart from 1 and false apart from 0.
    return json.dumps(value) == json.dumps(expected)


def _keys(body: dict, expected: tuple[str, ...]) -> None:
    if tuple(body) != expected:
        _fail(f"the body has exactly the keys {expected}, in that order: {list(body)}")


def _fixed(value: object, expected: object, name: str) -> None:
    if not _same(value, expected):
        _fail(f"{name} must be {json.dumps(expected)}: {json.dumps(value)}")


def check_text(value: object, limit: int, name: str, placeholder: bool = True) -> None:
    """A search or filter text: one line of visible characters, not blank, without a quote."""
    if value == "TEXT":
        _placeholder_allowed(placeholder, value)
        return
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        _fail(f"{name} is text of 1 to {limit} characters: {value!r}")
        raise AssertionError("unreachable")
    if hidden_characters(value):
        _fail(f"{name} contains control or invisible characters: {value!r}")
    _no_quote(value, name)


def _check_search(body: dict, placeholder: bool) -> None:
    keys = ("filter", "sort", "page_size")
    expected = (("query",) if "query" in body else ()) + keys
    expected += ("start_cursor",) if "start_cursor" in body else ()
    _keys(body, expected)
    if "query" in body:
        check_text(body["query"], MAX_TEXT, "the search text", placeholder)
    if not any(
        _same(body["filter"], {"property": "object", "value": value})
        for value in ("page", "data_source")
    ):
        _fail(f"the search filter is the object page or data_source: {body['filter']!r}")
    _fixed(body["sort"], SORT, "sort")
    _fixed(body["page_size"], 20, "page_size")
    if "start_cursor" in body:
        check_cursor(body["start_cursor"], placeholder)


def _check_query(body: dict, placeholder: bool) -> None:
    expected = (("filter",) if "filter" in body else ()) + ("sorts", "page_size")
    expected += ("start_cursor",) if "start_cursor" in body else ()
    _keys(body, expected)
    if "filter" in body:
        query_filter = body["filter"]
        if not isinstance(query_filter, dict) or tuple(query_filter) != ("property", "title"):
            _fail(f"a query filter is the title filter only: {query_filter!r}")
        _fixed(query_filter["property"], "title", "the filter's property")
        condition = query_filter["title"]
        if not isinstance(condition, dict) or tuple(condition) != ("contains",):
            _fail(f"the title filter is contains only: {condition!r}")
        check_text(condition["contains"], MAX_TEXT, "the filter text", placeholder)
    _fixed(body["sorts"], [SORT], "sorts")
    _fixed(body["page_size"], 20, "page_size")
    if "start_cursor" in body:
        check_cursor(body["start_cursor"], placeholder)


def _segments(items: object, limit: int) -> list[str]:
    """The text of plain rich-text items: type text with content only, no link or annotations."""
    if not isinstance(items, list) or not 1 <= len(items) <= limit:
        _fail(f"rich text holds 1 to {limit} items: {items!r}")
        raise AssertionError("unreachable")
    texts = []
    for item in items:
        if not isinstance(item, dict) or tuple(item) != ("type", "text") or item["type"] != "text":
            _fail(f"a rich-text item is type and text only: {item!r}")
        text = item["text"]
        if not isinstance(text, dict) or tuple(text) != ("content",):
            _fail(f"a text object has content only, no link: {text!r}")
        if not isinstance(text["content"], str) or not text["content"]:
            _fail(f"content is non-empty text: {text!r}")
        texts.append(text["content"])
    return texts


def _check_paragraph(children: object, placeholder: bool = True) -> None:
    if not isinstance(children, list) or len(children) != 1:
        _fail(f"children holds exactly one paragraph: {children!r}")
        raise AssertionError("unreachable")
    block = children[0]
    if not isinstance(block, dict) or tuple(block) != ("object", "type", "paragraph"):
        _fail(f"the paragraph block has object, type and paragraph only: {block!r}")
    _fixed(block["object"], "block", "object")
    _fixed(block["type"], "paragraph", "type")
    paragraph = block["paragraph"]
    if not isinstance(paragraph, dict) or tuple(paragraph) != ("rich_text",):
        _fail(f"the paragraph has rich_text only, no colour or children: {paragraph!r}")
    segments = _segments(paragraph["rich_text"], MAX_SEGMENTS)
    if segments == ["NOTE"]:
        _placeholder_allowed(placeholder, "NOTE")
        return
    for segment in segments:
        if len(segment) > MAX_SEGMENT or _utf16_units(segment) > 2000:
            _fail(f"a rich-text item holds at most {MAX_SEGMENT} characters: {len(segment)}")
    check_note("".join(segments))


def _utf16_units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def check_note(text: str) -> None:
    """The kick-start's paragraph: the agreed text, a blank line and one new marker."""
    body, separator, marker = text.rpartition("\n\n")
    if not separator or not _MARKER.fullmatch(marker):
        _fail(f"the paragraph ends with a blank line and the marker: {text[-80:]!r}")
    if not body.strip() or len(body) > MAX_NOTE:
        _fail(f"the note text has 1 to {MAX_NOTE} characters: {len(body)}")
    if MARKER_PREFIX.lower() in body.lower():
        _fail("the note text holds no other marker")
    if "\r" in body or [c for c in hidden_characters(body) if c != "\n"]:
        _fail(f"the note text has no control or invisible characters but line breaks: {body!r}")
    _no_quote(body, "the note text")
    # The whole paragraph, so that a line break at the end of the text, before the blank line
    # and the marker, counts too.
    _no_padding(text, "the paragraph")


def check_title(value: object, placeholder: bool = True) -> None:
    if value == "TITLE":
        _placeholder_allowed(placeholder, value)
        return
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TITLE:
        _fail(f"a title is one line of 1 to {MAX_TITLE} characters: {value!r}")
        raise AssertionError("unreachable")
    if hidden_characters(value) or MARKER_PREFIX.lower() in value.lower():
        _fail(f"a title is one line of visible characters without a marker: {value!r}")
    _no_quote(value, "a title")
    _no_padding(value, "a title")


def _check_note_body(body: dict, placeholder: bool) -> None:
    _keys(body, ("children", "position"))
    _check_paragraph(body["children"], placeholder)
    _fixed(body["position"], {"type": "end"}, "position")


def _check_child_page(body: dict, placeholder: bool) -> None:
    _keys(body, ("parent", "properties", "children"))
    parent = body["parent"]
    if not isinstance(parent, dict) or tuple(parent) != ("page_id",):
        _fail(f"the parent is a page_id only: {parent!r}")
    check_id(parent["page_id"], placeholder)
    properties = body["properties"]
    if not isinstance(properties, dict) or tuple(properties) != ("title",):
        _fail(f"a child page has the title property only: {properties!r}")
    title = properties["title"]
    if not isinstance(title, dict) or tuple(title) != ("title",):
        _fail(f"the title property is the title list only: {title!r}")
    (text,) = _segments(title["title"], 1)
    check_title(text, placeholder)
    _check_paragraph(body["children"], placeholder)
