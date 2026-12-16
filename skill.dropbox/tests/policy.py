"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
of the form with the user's token file in their home folder, then the form's exact tail: its
header, its one JSON argument written exactly as json.dumps() writes it, with only the documented
keys, in order, and only its values filled in, and the form's own URL. The documents'
placeholders are accepted only together, never mixed with real values.
"""

from __future__ import annotations

import json
import re
import unicodedata

from tests.support import (
    ARG_HEADER,
    BODIES,
    CONFIG_INDEX,
    FILESIZE_INDEX,
    JSON_TYPE,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_NAME,
    MAX_TEXT_BYTES,
    MAX_WORDS,
    OCTET_TYPE,
    PLACEHOLDERS,
    PREFIX,
    READ_SIZE,
    ROUTES,
    SAVE_EXTENSIONS,
    TEXT_EXTENSIONS,
    UPLOAD_FORMS,
    VALUE_KEYS,
    canonical,
    hidden_characters,
)

_CURL_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*curl")
# Folders that other accounts, other computers or removable disks can fill, in any case, since
# macOS file systems usually ignore it: macOS's /System/Volumes also reaches /private and
# /Users/Shared through its Data volume, every account can write to its /Library/Caches and
# /Library/AppStore, its automounter puts network shares under /Network and /net, and its
# top-level dot folders such as /.vol, /.nofollow and /.resolve lead into any folder; Linux mounts
# removable disks under /media and /run/media and other disks under /mnt (WSL mounts Windows
# drives there), may share /run/lock and /run/shm, and its /proc leads into any folder
# (/proc/self/root/tmp is /tmp). These rules read only the path's text: setup step 1 has the user
# check where a link leads. CURL_REFUSED_FOLDERS lists the same folders, as the documents name
# them.
_SHARED_FOLDER = re.compile(
    r"/(?:\.[^/]*|tmp|private|var|dev|proc|mnt|volumes|system/volumes|network|net|media"
    r"|run/media|run/lock|run/shm|users/shared|library/caches|library/appstore)/",
    re.IGNORECASE,
)
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by one
# token file of setup step 7; never /Users/Shared, which every account can write to.
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-dropbox/"
    r"(?P<file>read|upload)\.curl"
)
# A new file's name: words of ASCII letters, digits, `-` and `_`, one space between words, then
# `.txt` or `.md`.
_NAME = re.compile(r"[A-Za-z0-9_-]+(?: [A-Za-z0-9_-]+)*\.(?:txt|md)")
# A cursor as Dropbox returns it, copied exactly: printable ASCII but the space, `"` and `\`.
_CURSOR = re.compile(r'[!#-\[\]-~]+')
# Quotation marks of any kind: Unicode's Quotation_Mark characters and look-alikes such as primes,
# the ditto mark and the ornamental quotes. The approval dialog shows each argument in double
# quotes, one space apart, and shows these marks without a backslash, apart from the ASCII `"`,
# so two of them with only spaces between them can look like the end of one argument and the
# start of another.
QUOTE_MARKS = frozenset(
    "\"'\u00ab\u00bb\u2018\u2019\u201a\u201b\u201c\u201d\u201e\u201f\u2039\u203a\u2e42"
    "\u300c\u300d\u300e\u300f\u301d\u301e\u301f\ufe41\ufe42\ufe43\ufe44\uff02\uff07\uff62\uff63"
    "\u02ba\u02bc\u02dd\u02ee\u05f3\u05f4\u2032\u2033\u2035\u2036\u3003\u275b\u275c\u275d\u275e"
    "\U0001f676\U0001f677\U0001f678"
)
# Characters that show as a gap between two quotation marks: any space, including a line or
# paragraph separator, which the dialog does not escape. A line break shows as `\n` and ends the
# gap; an invisible format character neither shows nor ends it.
_GAP_SPACES = frozenset({"Zs", "Zl", "Zp"})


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
    for index, argument in enumerate(arguments):
        # curl sends a header argument's line breaks as they are, so one could add a second
        # header; the approval dialog shows a real line break as \n or \r. Only TEXT, a save's
        # body, holds line breaks, and only \n.
        if "\r" in argument or ("\n" in argument and not _is_text(arguments, index)):
            _fail(f"no argument holds a raw line break, and TEXT only \\n: {argument!r}")
    placeholder = _check_program(arguments)
    if arguments[1:] == ("--version",):
        return "VERSION"
    form = _form(arguments)
    expected = list(PREFIX)
    if form == "READ_FILE":
        expected[FILESIZE_INDEX] = READ_SIZE
    if len(arguments) <= len(PREFIX) or arguments[1:CONFIG_INDEX] != tuple(
        expected[1:CONFIG_INDEX]
    ):
        _fail(f"request does not carry the exact fixed prefix of {form}: {arguments!r}")
    _check_config(arguments[CONFIG_INDEX], form, placeholder)
    _check_tail(form, arguments[len(PREFIX) :], placeholder)
    return form


def _is_text(arguments: tuple[str, ...], index: int) -> bool:
    """Whether this argument is the TEXT of a save: the last but one, after --data-raw, before the
    upload URL."""
    return (2 <= index == len(arguments) - 2 and arguments[-1] == ROUTES["SAVE_FILE"]
            and arguments[index - 1] == "--data-raw")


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


def _check_config(argument: str, form: str, placeholder: bool) -> None:
    wanted = "upload" if form in UPLOAD_FORMS else "read"
    if argument in {"READ_CONFIG", "UPLOAD_CONFIG"}:
        if not placeholder:
            _fail(f"{argument} is a placeholder; a real curl path needs the real file")
        if argument != wanted.upper() + "_CONFIG":
            _fail(f"{form} reads the {wanted} token file, not {argument}")
        return
    match = _CONFIG.fullmatch(argument)
    if match is None or _dot_parts(argument):
        _fail("-K takes the user's token file in their home folder, /Users/NAME or /home/NAME, "
              f"then /.config/brane-dropbox/read.curl or upload.curl: {argument!r}")
    if match.group("file") != wanted:
        _fail(f"{form} reads the {wanted} token file: {argument!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with a placeholder token file: {argument!r}")


def _form(arguments: tuple[str, ...]) -> str:
    """The form whose URL this is; DETAILS and CHECK_NAME differ only in their token file."""
    tail = arguments[len(PREFIX) :]
    if not tail:
        _fail("a request ends with one of the documented tails")
    forms = [form for form, route in ROUTES.items() if route == tail[-1]]
    if not forms:
        _fail(f"the last argument is not one of the documented URLs: {tail[-1]!r}")
    if forms == ["DETAILS", "CHECK_NAME"]:
        config = arguments[CONFIG_INDEX]
        upload = config == "UPLOAD_CONFIG" or config.endswith("/upload.curl")
        return "CHECK_NAME" if upload else "DETAILS"
    return forms[0]


def _check_tail(form: str, tail: tuple[str, ...], placeholder: bool) -> None:
    body = BODIES[form]
    if form == "READ_FILE":
        if len(tail) != 5 or tail[:3] != ("-X", "POST", "-H") or not tail[3].startswith(
            ARG_HEADER
        ):
            _fail(f"READ_FILE is -X POST -H 'Dropbox-API-Arg: ...' and its URL: {tail!r}")
        argument = tail[3][len(ARG_HEADER) :]
    elif form == "SAVE_FILE":
        if (len(tail) != 7 or tail[0] != "-H" or not tail[1].startswith(ARG_HEADER)
                or tail[2:5] != ("-H", OCTET_TYPE, "--data-raw")):
            _fail("SAVE_FILE is -H 'Dropbox-API-Arg: ...', -H with the octet-stream type, "
                  f"--data-raw, TEXT and its URL: {tail!r}")
        argument = tail[1][len(ARG_HEADER) :]
        check_text(tail[5], placeholder)
    else:
        if len(tail) != 5 or tail[:3] != ("-H", JSON_TYPE, "--data-raw"):
            _fail(f"{form} is -H with the JSON type, --data-raw, one JSON argument and its URL: "
                  f"{tail!r}")
        argument = tail[3]
    parsed = _object(argument)
    if list(parsed) != list(body):
        _fail(f"{form} takes exactly the keys {list(body)} in that order: {argument!r}")
    for key, value in body.items():
        if not (isinstance(value, str) and value in VALUE_KEYS):
            if parsed[key] != value or type(parsed[key]) is not type(value):
                _fail(f"{form} sends {key} {value!r} only: {argument!r}")
            continue
        check_value(value, parsed[key], placeholder)
    if canonical(parsed) != argument:
        _fail(f"the argument is not written exactly as json.dumps() writes it: {argument!r}")


def _object(argument: str) -> dict:
    def pairs(items: list[tuple[str, object]]) -> dict:
        keys = [key for key, _ in items]
        if len(keys) != len(set(keys)):
            _fail(f"a key is given twice: {argument!r}")
        return dict(items)

    try:
        parsed = json.loads(argument, object_pairs_hook=pairs)
    except ValueError:
        _fail(f"the argument is not JSON: {argument!r}")
    if not isinstance(parsed, dict):
        _fail(f"the argument is one JSON object: {argument!r}")
    return parsed


# ---------------------------------------------------------------------------------------------
# The values: paths, a cursor, search words and the text of a new file


def check_value(name: str, value: object, placeholder: bool = True) -> None:
    """Check one placeholder's value: FOLDER, CURSOR, WORDS, ITEM, FILE or NEW_FILE."""
    if type(value) is not str:
        _fail(f"{name} is a string: {value!r}")
    if value == name:
        if not placeholder:
            _fail(f"a real command carries no placeholder: {name}")
        return
    if value in PLACEHOLDERS:
        _fail(f"{name} is never another placeholder: {value!r}")
    if name == "CURSOR":
        if _CURSOR.fullmatch(value) is None:
            _fail(f"CURSOR is printable ASCII without spaces, quotes or backslashes: {value!r}")
    elif name == "WORDS":
        check_words(value)
    elif name == "FOLDER":
        if value:
            check_path(value)
    elif name == "FILE":
        check_path(value)
        if not value.lower().endswith(TEXT_EXTENSIONS):
            _fail(f"FILE ends in {', '.join(TEXT_EXTENSIONS)}: {value!r}")
    elif name == "NEW_FILE":
        check_new_file(value)
    else:
        check_path(value)


def check_path(path: str) -> None:
    """A Dropbox path: `/` and then parts joined by single `/`, none empty, `.` or `..`, with no
    control or surrogate character and no space or other blank at its end."""
    if not path.startswith("/"):
        _fail(f"a path starts with /: {path!r}")
    parts = path[1:].split("/")
    if any(part in {"", ".", ".."} for part in parts):
        _fail(f"a path has no empty, . or .. part and no / at its end: {path!r}")
    if path[-1].isspace() or unicodedata.category(path[-1]) == "Cf":
        _fail(f"a path never ends with a blank: {path!r}")
    if any(unicodedata.category(character) in {"Cc", "Cs"} for character in path):
        _fail(f"a path holds no control character: {path!r}")


def check_new_file(path: str) -> None:
    """A new file: the top folder or a folder's path, then `/` and a NAME."""
    folder, _, name = path.rpartition("/")
    if folder:
        check_path(folder)
    if not path.startswith("/") or len(name) > MAX_NAME or _NAME.fullmatch(name) is None:
        _fail(f"a new file is a folder, / and a name of ASCII words ending in "
              f"{' or '.join(SAVE_EXTENSIONS)}: {path!r}")


def check_words(words: str) -> None:
    """Search words: 1 to 100 characters, visible apart from single spaces between words."""
    if not 1 <= len(words) <= MAX_WORDS:
        _fail(f"WORDS is 1 to {MAX_WORDS} characters: {words!r}")
    if words.strip(" ") != words or "  " in words:
        _fail(f"WORDS has single spaces between words only: {words!r}")
    if hidden_characters(words.replace(" ", "")):
        _fail(f"WORDS holds only visible characters: {words!r}")


def check_text(text: str, placeholder: bool = True) -> None:
    """Check one file text against the documented plain-text form."""
    if text == "TEXT":
        if not placeholder:
            _fail("a real command carries no placeholder: TEXT")
        return
    size = len(text.encode("utf-8"))
    if not 1 <= size <= MAX_TEXT_BYTES:
        _fail(f"TEXT must be 1 to {MAX_TEXT_BYTES} bytes, not {size}")
    if not text.strip():
        _fail("TEXT must hold visible text")
    if "\r" in text:
        _fail(f"TEXT must use real newlines only: {text!r}")
    pair = quote_pair(text)
    if pair is not None:
        _fail(f"TEXT holds the quote pair {pair!r}")
    hidden = hidden_characters(text.replace("\n", ""))
    if hidden:
        _fail(f"TEXT contains hidden characters {hidden!r}")
    # The review's fenced block does not wrap, so a run of spaces or of blank lines can push the
    # rest of the text out of view.
    if "   " in text or "\n\n\n" in text:
        _fail(f"three spaces or three line breaks in a row: {text!r}")


def quote_pair(text: str) -> str | None:
    """Return the first two quotation marks with only spaces between them, or None.

    `" "`, `' '` or a typographic pair such as U+201D, a space and U+201C all count; quotes
    around words, an empty `""` and quotes on either side of a line break do not.
    """
    for start, mark in enumerate(text):
        if mark not in QUOTE_MARKS:
            continue
        end, spaced = start + 1, False
        while end < len(text):
            category = unicodedata.category(text[end])
            if category in _GAP_SPACES:
                spaced = True
            elif category != "Cf":
                break
            end += 1
        if spaced and end < len(text) and text[end] in QUOTE_MARKS:
            return text[start : end + 1]
    return None
