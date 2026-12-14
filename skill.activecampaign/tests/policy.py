"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's key file in their home folder, one URL at the account's address on api-us1.com
that is one of the documented routes character for character with only its IDs and a list's
offset filled in, for a search one --url-query value with its fixed name and the search rules,
and for a write one compact body with the documented keys in order and the text rules, sent with
-X PUT for an update. The documents' placeholders are accepted only together, never mixed with
real values. write_outcome() states SKILL.md's reading of a write's result, with every result
that it does not name as an unknown outcome.
"""

from __future__ import annotations

import json
import re

from tests.support import (
    ACCOUNT,
    API,
    API_HOST,
    BODY_NAMES,
    CONFIG_INDEX,
    CONTACT_KEYS,
    CONTACT_UPDATE_KEYS,
    CREATES,
    DEAL_KEYS,
    DEAL_UPDATE_KEYS,
    ID,
    MARKED_TEXT,
    MARKER,
    MARKER_PATTERN,
    MARKER_PREFIX,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    MAX_DESCRIPTION,
    MAX_EMAIL,
    MAX_NAME,
    MAX_NOTE,
    MAX_PHONE,
    MAX_SEARCH,
    MAX_TITLE,
    MAX_VALUE,
    NOTE_KEYS,
    OFFSETS,
    PREFIX,
    QUERY_NAMES,
    ROUTES,
    SEARCHES,
    UPDATES,
    URL_IDS,
    VERSION_PATH,
    WRITES,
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
# /tmp).
_SHARED_FOLDER = re.compile(
    r"/(?:\.[^/]*|tmp|private|var|dev|proc|mnt|volumes|system/volumes|network|net|media"
    r"|run/media|run/lock|run/shm|users/shared|library/caches|library/appstore)/",
    re.IGNORECASE,
)
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by the
# key file of setup step 4; never /Users/Shared, which every account can write to.
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-activecampaign"
    r"/activecampaign\.curl"
)
# An at sign may start a mention unless it follows a letter or a digit, as in an email address;
# the full-width and the small at sign never appear.
_AT_SIGNS = frozenset("@\N{FULLWIDTH COMMERCIAL AT}\N{SMALL COMMERCIAL AT}")
# curl expands these into several requests unless -g is given, which the forms never do.
_GLOB = frozenset("[]{}")
_EMAIL = re.compile(
    r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?)+"
)
_PHONE = re.compile(r"[0-9 +().-]+")
_CURRENCY = re.compile(r"[a-z]{3}")
# The placeholders that the documents' bodies may hold for each key; a new deal without a
# description carries the marker alone.
_PLACEHOLDER_OF = {
    "email": ("EMAIL",), "firstName": ("FIRST_NAME",), "lastName": ("LAST_NAME",),
    "phone": ("PHONE",), "title": ("TITLE",), "description": (MARKED_TEXT, MARKER),
    "contact": ("CONTACT_ID",), "currency": ("CURRENCY",), "group": ("PIPELINE_ID",),
    "stage": ("STAGE_ID",), "owner": ("USER_ID",), "note": (MARKED_TEXT,),
}
_PLACEHOLDERS = frozenset(name for names in _PLACEHOLDER_OF.values() for name in names)


def _route_pattern(form: str) -> re.Pattern[str]:
    """A route as an exact pattern: its text escaped, each ID as itself or a value, and for a
    paged list an optional offset of a later page at its end."""
    pattern = re.escape(ROUTES[form])
    for name in URL_IDS:
        pattern = pattern.replace(name, f"(?P<{name}>{name}|{ID})")
    if form in OFFSETS:
        pattern += "(?:&offset=(?:" + "|".join(OFFSETS[form]) + "))?"
    return re.compile(pattern)


_ROUTE_PATTERNS = {form: _route_pattern(form) for form in ROUTES}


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
        return check_url(tail[0], kind="read", placeholder=placeholder)
    if len(tail) == 3 and tail[0] == "--url-query":
        form = check_url(tail[2], kind="search", placeholder=placeholder)
        check_query(form, tail[1], placeholder=placeholder)
        return form
    if len(tail) == 3 and tail[0] == "--json":
        form = check_url(tail[2], kind="create", placeholder=placeholder)
        return check_body(form, tail[1], placeholder=placeholder)
    if len(tail) == 5 and tail[:3] == ("-X", "PUT", "--json"):
        form = check_url(tail[4], kind="update", placeholder=placeholder)
        return check_body(form, tail[3], placeholder=placeholder)
    _fail("the tail is one URL, --url-query, one value and one URL, --json, one body and one "
          f"URL, or -X PUT --json, one body and one URL: {tail!r}")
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
              f"/.config/brane-activecampaign/activecampaign.curl: {argument!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {argument!r}")


# ---------------------------------------------------------------------------------------------
# The address and the URL


def check_api(address: str) -> str:
    """The account's API address from the user's setup message: exactly https://, one account
    label and .api-us1.com, and nothing else; return the account name."""
    if not address.startswith("https://") or not address.endswith(API_HOST):
        _fail(f"the address is https://, an account name and {API_HOST}: {address!r}")
    account = address[len("https://") : -len(API_HOST)]
    if not ACCOUNT.fullmatch(account) or "--" in account:
        _fail("the account name is 1 to 63 lower-case ASCII letters, digits and hyphens, starts "
              f"and ends with a letter or a digit, and has no two hyphens in a row: {address!r}")
    return account


def check_url(url: str, *, kind: str, placeholder: bool = True) -> str:
    """Return the form whose URL this is, of the given kind (a read, a search, a create or note,
    or an update), or raise AssertionError; a real command (placeholder False) carries no
    placeholder."""
    api, separator, route = url.partition(VERSION_PATH)
    if not separator:
        _fail(f"the URL is the address, then {VERSION_PATH} and a route: {url!r}")
    if api == API:
        if not placeholder:
            _fail(f"API is a placeholder; a real command carries the user's address: {url!r}")
    else:
        check_api(api)
        if placeholder:
            _fail(f"the placeholders go only with the placeholder API: {url!r}")
    if _GLOB & set(route):
        _fail(f"a URL never holds [, ], {{ or }}, which curl expands: {url!r}")
    forms = {
        "read": tuple(form for form in ROUTES if form not in SEARCHES and form not in WRITES),
        "search": SEARCHES,
        "create": tuple(form for form in WRITES if form not in UPDATES),
        "update": UPDATES,
    }[kind]
    for form in forms:
        match = _ROUTE_PATTERNS[form].fullmatch(route)
        if match:
            if not placeholder and any(value == name for name, value in match.groupdict().items()):
                _fail(f"a real command carries no placeholder in its URL: {url!r}")
            return form
    _fail(f"the URL is not one of the documented {kind} URLs: {url!r}")
    raise AssertionError("unreachable")


# ---------------------------------------------------------------------------------------------
# The search


def check_query(form: str, value: str, *, placeholder: bool = True) -> None:
    """The one --url-query value of a search: its fixed name, then TEXT. curl URL-encodes
    everything after the first `=`, so the fixed name keeps an `@` or a `+` from changing what
    curl sends."""
    name = QUERY_NAMES[form]
    if not value.startswith(name):
        _fail(f"the --url-query value of {form} starts with {name}: {value!r}")
    text = value.removeprefix(name)
    if text == "TEXT":
        if not placeholder:
            _fail("TEXT is a placeholder; a real command carries the user's search")
        return
    check_search(text)


def check_search(text: object) -> None:
    """A search: one line of 1 to 100 characters, no control or invisible characters, no space
    at its start or end and no ASCII double quote."""
    _line(text, MAX_SEARCH, "a search")
    _no_quote(text, "a search")


# ---------------------------------------------------------------------------------------------
# The bodies of the writes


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
    if body != compact(parsed):
        _fail(f"the body is compact JSON with every character as it is, no \\u escapes: {body!r}")
    outer = {"CREATE_CONTACT": "contact", "UPDATE_CONTACT": "contact", "CREATE_DEAL": "deal",
             "UPDATE_DEAL": "deal", "ADD_CONTACT_NOTE": "note", "ADD_DEAL_NOTE": "note"}[form]
    if not isinstance(parsed, dict) or list(parsed) != [outer] or not isinstance(
        parsed[outer], dict
    ):
        _fail(f"the body is one object under {outer!r}: {body!r}")
        raise AssertionError("unreachable")
    fields = parsed[outer]
    if form == "CREATE_CONTACT":
        _keys(fields, CONTACT_KEYS, required=("email",))
    elif form == "UPDATE_CONTACT":
        _keys(fields, CONTACT_UPDATE_KEYS, required=())
    elif form == "CREATE_DEAL":
        _keys(fields, DEAL_KEYS, required=DEAL_KEYS)
    elif form == "UPDATE_DEAL":
        _keys(fields, DEAL_UPDATE_KEYS, required=())
    else:
        _keys(fields, NOTE_KEYS, required=NOTE_KEYS)
    for key, value in fields.items():
        if isinstance(value, str) and value in _PLACEHOLDERS:
            if not placeholder:
                _fail(f"a real command carries no placeholder in its body: {value!r}")
            if value not in _PLACEHOLDER_OF[key]:
                _fail(f"{value!r} is not a placeholder of {key}")
            continue
        _VALUE_CHECKS[key](value)
    return form


def _keys(fields: dict, order: tuple[str, ...], *, required: tuple[str, ...]) -> None:
    """The keys of the form, in its order, each once, the required ones included and at least
    one."""
    keys = tuple(fields)
    if keys != tuple(key for key in order if key in fields) or not keys:
        _fail(f"the body's keys are some of {order}, in that order, and no other: {list(keys)}")
    missing = [key for key in required if key not in fields]
    if missing:
        _fail(f"the body lacks {missing}")


def check_id(value: object, what: str = "an ID") -> None:
    """An ID in a body: a JSON string of 1 to 10 ASCII digits that does not start with 0."""
    if not isinstance(value, str) or not re.fullmatch(ID, value):
        _fail(f"{what} is a string of 1 to 10 digits that does not start with 0: {value!r}")


def check_email(value: object) -> None:
    if not isinstance(value, str) or len(value) > MAX_EMAIL or not _EMAIL.fullmatch(value):
        _fail(f"an email address is one plain ASCII address of at most {MAX_EMAIL} characters: "
              f"{value!r}")


def check_phone(value: object) -> None:
    if (not isinstance(value, str) or not 1 <= len(value) <= MAX_PHONE
            or not _PHONE.fullmatch(value) or not any(c.isdigit() for c in value)):
        _fail(f"a phone is 1 to {MAX_PHONE} digits, spaces, + - ( ) and ., with a digit, as a "
              f"JSON string: {value!r}")
        raise AssertionError("unreachable")
    _edges(value, "a phone")


def check_value(value: object) -> None:
    """The deal's value in cents: a JSON number without quotes, from 0 to 2147483647."""
    if type(value) is not int or not 0 <= value <= MAX_VALUE:
        _fail(f"value is a whole number of cents from 0 to {MAX_VALUE}: {value!r}")


def check_currency(value: object) -> None:
    if not isinstance(value, str) or not _CURRENCY.fullmatch(value):
        _fail(f"currency is a three-letter ISO code in lower case: {value!r}")


def check_name(value: object, limit: int = MAX_NAME, what: str = "a name") -> None:
    """A first or last name, or a deal title: one line of visible characters."""
    _line(value, limit, what)
    _written(value, what)


def check_title(value: object) -> None:
    check_name(value, MAX_TITLE, "a title")


def check_description(value: object) -> None:
    """A new deal's description: the agreed text of at most 900 characters, a blank line and
    the marker, or the marker alone."""
    if isinstance(value, str) and MARKER_PATTERN.fullmatch(value):
        return
    _check_marked(value, MAX_DESCRIPTION, "a description")


def check_note(value: object) -> None:
    _check_marked(value, MAX_NOTE, "a note")


def _check_marked(value: object, limit: int, what: str) -> None:
    if not isinstance(value, str):
        _fail(f"{what} is a JSON string: {value!r}")
        raise AssertionError("unreachable")
    text, separator, marker = value.rpartition("\n\n")
    if not separator or not MARKER_PATTERN.fullmatch(marker):
        _fail(f"{what} ends with a blank line and the marker: {value[-80:]!r}")
    check_text(text, limit, what)


def check_text(text: object, limit: int = MAX_NOTE, what: str = "a text") -> None:
    """The agreed text of a note or a description: visible characters, line breaks allowed."""
    if not isinstance(text, str) or not text.strip() or len(text) > limit:
        _fail(f"{what} has 1 to {limit} characters before the marker: {text!r}")
        raise AssertionError("unreachable")
    if [character for character in hidden_characters(text) if character != "\n"]:
        _fail(f"{what} has no control or invisible characters but line breaks: {text!r}")
    _edges(text, what)
    if any(line.endswith(" ") for line in text.split("\n")):
        _fail(f"{what} has a line that ends in a space: {text!r}")
    _written(text, what)


_VALUE_CHECKS = {
    "email": check_email,
    "firstName": check_name,
    "lastName": check_name,
    "phone": check_phone,
    "title": check_title,
    "description": check_description,
    "contact": check_id,
    "value": check_value,
    "currency": check_currency,
    "group": check_id,
    "stage": check_id,
    "owner": check_id,
    "note": check_note,
}


def _line(value: object, limit: int, what: str) -> None:
    """One line of 1 to `limit` visible characters that is not blank."""
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        _fail(f"{what} is one line of 1 to {limit} characters: {value!r}")
        raise AssertionError("unreachable")
    if hidden_characters(value):
        _fail(f"{what} contains control or invisible characters: {value!r}")
    _edges(value, what)


def _edges(value: str, what: str) -> None:
    """No space or line break at the start or the end: the preview cannot show them."""
    if value != value.strip():
        _fail(f"{what} starts or ends with a space or line break: {value!r}")


def _no_quote(value: str, what: str) -> None:
    """Text after a quote could look like the body's own keys and values in the approval
    dialog."""
    if '"' in value:
        _fail(f"{what} holds no ASCII double quote: {value!r}")


def _written(value: str, what: str) -> None:
    """The rules of every name, title and text that the Agent writes."""
    _no_quote(value, what)
    if "<" in value or ">" in value:
        _fail(f"{what} holds no < or >, since ActiveCampaign may show it as HTML: {value!r}")
    if any(ord(character) > 0xFFFF for character in value):
        _fail(f"{what} holds no character above U+FFFF, such as most emoji: {value!r}")
    if "   " in value or "\n\n\n" in value:
        # The preview's fenced blocks do not wrap, so such a run can push the rest out of view.
        _fail(f"{what} holds three spaces or three line breaks in a row: {value!r}")
    for index, character in enumerate(value):
        if character in _AT_SIGNS and (
            character != "@" or index == 0 or not value[index - 1].isalnum()
        ):
            _fail(f"{what} has a word that starts with an at sign: {value!r}")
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


# ---------------------------------------------------------------------------------------------
# The account check and the outcome of a write

NOTHING_SENT_EXITS = frozenset({2, 6, 7, 26, 35, 60, 126, 127})
UNKNOWN_EXITS = frozenset({16, 18, 28, 52, 55, 56, 63, 92})
REFUSED_STATUSES = frozenset({400, 401, 402, 403, 422})
UNKNOWN_STATUSES = frozenset({404, 409, 429, *range(500, 600)})
# Results that Branespace reports instead of an exit code.
LAUNCH_FAILED = "launch failed"
DEADLINE = "deadline exceeded"
OUTPUT_LIMIT = "output limit exceeded"


def check_account(reply: object) -> tuple[str, str]:
    """ME's reply: a user with an ID of digits and a username; return both."""
    user = reply.get("user") if isinstance(reply, dict) else None
    if not isinstance(user, dict):
        _fail(f"ME's reply holds a user: {reply!r}")
        raise AssertionError("unreachable")
    user_id, username = user.get("id"), user.get("username")
    if not isinstance(user_id, str) or not re.fullmatch(ID, user_id):
        _fail(f"the user has an ID of digits: {user_id!r}")
    if not isinstance(username, str) or not username.strip():
        _fail(f"the user has a username: {username!r}")
    return user_id, username


def write_outcome(
    form: str, result: int | str, *, status: int | None = None, error_body: bool = False,
    expected_reply: bool = False,
) -> str:
    """How SKILL.md reads a write's result: "success", "nothing sent", "refused" or "unknown".

    result is curl's exit code or one of Branespace's results without one. Every result that no
    rule names as success, refused or nothing sent is an unknown outcome: the write may have
    been saved, is never resent and is checked by reading only.
    """
    if form not in WRITES:
        raise KeyError(form)
    if result == LAUNCH_FAILED or result in NOTHING_SENT_EXITS:
        return "nothing sent"
    if result == 0:
        return "success" if expected_reply else "unknown"
    if (result == 22 and form in CREATES and status in REFUSED_STATUSES and error_body):
        return "refused"
    return "unknown"
