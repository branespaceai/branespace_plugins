"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, then exactly one
of the two prefixes, and one URL that is one of that route's documented URLs character for
character, with only its placeholders filled in. The LOCAL prefix has no key file and goes only
with http://127.0.0.1:23119/api/; the WEB prefix carries the user's key file and goes only with
https://api.zotero.org/. The documents' placeholders are accepted only together, never mixed with
real values.
"""

from __future__ import annotations

import re
from urllib.parse import quote, unquote_to_bytes

from tests.support import (
    BASES,
    CONFIG_INDEX,
    EXPORT_FORMATS,
    FORMS,
    LOCAL_PREFIX,
    LOCALE,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_KEYS,
    MAX_QUERY,
    MAX_START,
    MAX_STYLE,
    NUMBER_ID,
    OBJECT_KEY,
    PAGE_SIZES,
    QMODES,
    STYLE,
    URLS,
    WEB_PREFIX,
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
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-zotero/zotero\.curl"
)
# curl expands these into several requests unless -g is given, which the forms never do; `#`
# would end the query.
_NEVER_IN_URL = frozenset("[]{}#")
_QUERY_TEXT = r"(?:[A-Za-z0-9._~-]|%[0-9A-F]{2})+"


def _values(route: str) -> dict[str, str]:
    """Each placeholder and the pattern of the values that may replace it on one route."""
    user = "users/0" if route == "LOCAL" else rf"users/(?:USER_ID|{NUMBER_ID})"
    return {
        "LIBRARY": rf"{user}|groups/(?:GROUP_ID|{NUMBER_ID})",
        "USER_ID": NUMBER_ID,
        "ITEM_KEYS": rf"{OBJECT_KEY}(?:,{OBJECT_KEY})*",
        "ITEM_KEY": OBJECT_KEY,
        "COLLECTION_KEY": OBJECT_KEY,
        "QUERY": _QUERY_TEXT,
        "QMODE": "|".join(QMODES),
        "START": "0|[1-9][0-9]{1,3}",
        "STYLE": STYLE,
        "LOCALE": LOCALE,
        "EXPORT_FORMAT": "|".join(EXPORT_FORMATS),
    }


def _pattern(route: str, form: str) -> re.Pattern[str]:
    """A URL as an exact pattern: its text escaped and each placeholder as itself or a value."""
    values = _values(route)
    # ITEM_KEYS comes before ITEM_KEY in the alternation, so that the longer name matches whole.
    names = re.compile("|".join(values))
    parts = []
    position = 0
    text = URLS[route][form]
    for match in names.finditer(text):
        name = match.group(0)
        parts.append(re.escape(text[position : match.start()]))
        parts.append(f"(?P<{name}>{name}|{values[name]})")
        position = match.end()
    parts.append(re.escape(text[position:]))
    return re.compile("".join(parts))


_PATTERNS = {route: {form: _pattern(route, form) for form in FORMS} for route in BASES}
# The placeholders that may appear inside a filled LIBRARY: a real command carries none of them.
_LIBRARY_PLACEHOLDERS = ("LIBRARY", "users/USER_ID", "groups/GROUP_ID")


class PolicyError(AssertionError):
    """A request outside the documented forms."""


def _fail(message: str) -> None:
    raise PolicyError(message)


def classify(arguments: list[str] | tuple[str, ...]) -> tuple[str, str]:
    """Return the route and the form of one documented request, or raise AssertionError."""
    arguments = tuple(arguments)
    if len(arguments) > MAX_ARGUMENTS:
        _fail(f"more than {MAX_ARGUMENTS} arguments")
    for argument in arguments:
        if type(argument) is not str:
            _fail(f"every argument is a string: {argument!r}")
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            _fail(f"argument over {MAX_ARGUMENT_BYTES} bytes")
    placeholder = _check_program(arguments)
    if arguments[1 : len(LOCAL_PREFIX)] == LOCAL_PREFIX[1:]:
        route, tail = "LOCAL", arguments[len(LOCAL_PREFIX) :]
    elif arguments[1:CONFIG_INDEX] == WEB_PREFIX[1:CONFIG_INDEX] and len(arguments) > CONFIG_INDEX:
        route, tail = "WEB", arguments[len(WEB_PREFIX) :]
        _check_config(arguments[CONFIG_INDEX], placeholder)
    else:
        _fail(f"request does not carry one of the exact prefixes: {arguments!r}")
        raise AssertionError("unreachable")
    if len(tail) != 1:
        _fail(f"the prefix is followed by exactly one URL: {tail!r}")
    return route, check_url(route, tail[0], placeholder=placeholder)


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
              f"/.config/brane-zotero/zotero.curl: {argument!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {argument!r}")


# ---------------------------------------------------------------------------------------------
# The URL: one documented route, character for character, with only its values filled in


def check_url(route: str, url: str, *, placeholder: bool = True) -> str:
    """Return the form whose URL this is on `route`, or raise AssertionError; a real command
    (placeholder False) carries no placeholder."""
    if not url.startswith(BASES[route]):
        _fail(f"after the {route} prefix the URL starts with {BASES[route]}: {url!r}")
    if _NEVER_IN_URL & set(url):
        _fail(f"a URL never holds [, ], {{, }} or #: {url!r}")
    for form in FORMS:
        match = _PATTERNS[route][form].fullmatch(url)
        if match:
            _check_values(form, match.groupdict(), placeholder, url)
            return form
    _fail(f"the URL is not one of the documented {route} URLs: {url!r}")
    raise AssertionError("unreachable")


def _check_values(form: str, values: dict[str, str | None], placeholder: bool, url: str) -> None:
    for name, value in values.items():
        if value is None:
            continue
        if value == name or (name == "LIBRARY" and value in _LIBRARY_PLACEHOLDERS):
            if not placeholder:
                _fail(f"a real command carries no placeholder in its URL: {url!r}")
            continue
        if name == "START":
            _check_start(form, value)
        elif name == "ITEM_KEYS":
            keys = value.split(",")
            if len(keys) > MAX_KEYS or len(set(keys)) != len(keys):
                _fail(f"ITEM_KEYS holds 1 to {MAX_KEYS} keys, each once: {value!r}")
        elif name == "QUERY":
            check_query(value)
        elif name == "STYLE" and len(value) > MAX_STYLE:
            _fail(f"a style ID has at most {MAX_STYLE} characters: {value!r}")


def _check_start(form: str, value: str) -> None:
    size = PAGE_SIZES[form]
    start = int(value)
    if start % size or start > MAX_START[size]:
        _fail(f"START in {form} is a multiple of {size} up to {MAX_START[size]}: {value!r}")


def check_query(value: str) -> str:
    """The user's search words, percent-encoded the one canonical way; return them decoded."""
    if not re.fullmatch(_QUERY_TEXT, value):
        _fail(f"QUERY is percent-encoded: {value!r}")
    try:
        words = unquote_to_bytes(value).decode("utf-8")
    except UnicodeDecodeError as error:
        raise PolicyError(f"QUERY encodes UTF-8 text: {value!r}") from error
    if quote(words, safe="") != value:
        _fail("QUERY leaves only ASCII letters, digits, -, ., _ and ~ as they are and writes "
              f"every other byte as % and two upper-case hexadecimal digits: {value!r}")
    if not 1 <= len(words) <= MAX_QUERY:
        _fail(f"QUERY holds 1 to {MAX_QUERY} characters: {words!r}")
    if hidden_characters(words):
        _fail(f"QUERY holds no control or invisible characters: {words!r}")
    if words != words.strip():
        _fail(f"QUERY neither starts nor ends with a space: {words!r}")
    return words
