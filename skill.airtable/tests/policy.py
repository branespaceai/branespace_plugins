"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's token file in their home folder, the read token file for reads and the write
token file for writes, `--url-query` values with the documented names in the documented order,
one URL that is one of the documented URLs character for character with only its IDs filled in,
filter formulas built only from the documented parts, and for a write one `--json` body, after
`-X PATCH` for an update, with the documented keys and value rules. The documents' placeholders
are accepted only together, never mixed with real values.

The policy checks shapes. Which field types a value suits, and which IDs belong together, comes
from the base's schema at run time; SKILL.md tells the Agent to check those.
"""

from __future__ import annotations

import json
import re

from tests.support import (
    API,
    BODY_KEYS,
    FUNCTIONS,
    ID_PREFIXES,
    ID_TAIL,
    LITERAL_FORBIDDEN,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    MAX_BODY_FIELDS,
    MAX_CHOICES,
    MAX_DIGITS,
    MAX_FIELD_QUERIES,
    MAX_FORMULA,
    MAX_LINE,
    MAX_LITERAL,
    MAX_LONG_TEXT,
    OFFSET,
    PREFIX,
    QUERIES,
    ROUTES,
    TOKEN_FILES,
    TOKEN_INDEX,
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
# /tmp). These rules read only the path's text: setup step 1 has the user check where a link leads.
_SHARED_FOLDER = re.compile(
    r"/(?:\.[^/]*|tmp|private|var|dev|proc|mnt|volumes|system/volumes|network|net|media"
    r"|run/media|run/lock|run/shm|users/shared|library/caches|library/appstore)/",
    re.IGNORECASE,
)
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by a
# token file of setup step 7; never /Users/Shared, which every account can write to.
_TOKEN_FILE = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-airtable/"
    r"(?P<name>read|write)\.curl"
)
# curl expands these into several requests unless -g is given, which the forms never do.
_GLOB = frozenset("[]{}")
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?")


def _id(name: str) -> str:
    return ID_PREFIXES[name] + ID_TAIL


def _pattern(form: str) -> re.Pattern[str]:
    """A route as an exact pattern: its text escaped and each placeholder as itself or an ID."""
    pattern = re.escape(ROUTES[form])
    for name in ID_PREFIXES:
        pattern = pattern.replace(name, f"(?P<{name}>{name}|{_id(name)})")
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
    if len(arguments) <= len(PREFIX) or arguments[1:TOKEN_INDEX] != PREFIX[1:TOKEN_INDEX]:
        _fail(f"request does not carry the exact fixed prefix: {arguments!r}")
    token = _check_token_file(arguments[TOKEN_INDEX], placeholder)
    tail = arguments[len(PREFIX) :]
    if tail[:1] == ("--json",):
        if len(tail) != 3:
            _fail(f"CREATE is --json, one body and one URL: {tail!r}")
        form = check_url(tail[2], forms=("CREATE",), placeholder=placeholder)
        check_body(tail[1], form, placeholder=placeholder)
    elif tail[:2] == ("-X", "PATCH"):
        if len(tail) != 5 or tail[2] != "--json":
            _fail(f"UPDATE is -X PATCH --json, one body and one URL: {tail!r}")
        form = check_url(tail[4], forms=("UPDATE",), placeholder=placeholder)
        check_body(tail[3], form, placeholder=placeholder)
    else:
        form = check_url(tail[-1], forms=tuple(f for f in ROUTES if f not in WRITES),
                         placeholder=placeholder)
        check_queries(form, tail[:-1], placeholder=placeholder)
    if token not in TOKEN_FILES[form]:
        _fail(f"{form} names {' or '.join(TOKEN_FILES[form])}, not {token}")
    return form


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


def _check_token_file(argument: str, placeholder: bool) -> str:
    """The token file after -K; return READ_FILE or WRITE_FILE."""
    if argument in ("READ_FILE", "WRITE_FILE"):
        if not placeholder:
            _fail(f"{argument} is a placeholder; a real curl path needs a real file")
        return argument
    match = _TOKEN_FILE.fullmatch(argument)
    if match is None or _dot_parts(argument):
        _fail("-K takes the user's token file in their home folder, /Users/NAME or /home/NAME, "
              f"then /.config/brane-airtable/read.curl or write.curl: {argument!r}")
        raise AssertionError("unreachable")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with a placeholder token file: {argument!r}")
    return "READ_FILE" if match.group("name") == "read" else "WRITE_FILE"


def _placeholder_allowed(placeholder: bool, value: str) -> None:
    if not placeholder:
        _fail(f"a real command carries no placeholder: {value!r}")


# ---------------------------------------------------------------------------------------------
# The URL: one documented route, character for character, with only its IDs filled in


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
            if any(value == name for name, value in match.groupdict().items()):
                _placeholder_allowed(placeholder, url)
            return form
    _fail(f"the URL is not one of the documented URLs of {forms}: {url!r}")
    raise AssertionError("unreachable")


# ---------------------------------------------------------------------------------------------
# The --url-query pairs of BASES and RECORDS


def check_queries(form: str, pairs: tuple[str, ...], *, placeholder: bool = True) -> None:
    """Zero or more `--url-query` pairs, each value with a documented name, in the documented
    order; `fields%5B%5D` up to 20 times, each field once, every other name at most once."""
    if len(pairs) % 2 or any(option != "--url-query" for option in pairs[::2]):
        _fail(f"between the prefix and the URL a read has only --url-query pairs: {pairs!r}")
    names = [template.split("=", 1)[0] for template in QUERIES.get(form, ())]
    # The names still allowed start at `position`: each name moves it past itself, so it comes
    # at most once and nothing before it follows, except that the fields pair may repeat.
    position = 0
    fields: list[str] = []
    for value in pairs[1::2]:
        name, separator, content = value.partition("=")
        if not separator or name not in names[position:]:
            _fail(f"{form} takes only the query values {QUERIES.get(form, ())}, each at most "
                  f"once and in that order: {value!r}")
        index = names.index(name, position)
        if name == "fields%5B%5D":
            position = index
            fields.append(content)
        else:
            position = index + 1
        _check_query_value(name, content, placeholder)
    if len(fields) > MAX_FIELD_QUERIES or len(set(fields)) != len(fields):
        _fail(f"at most {MAX_FIELD_QUERIES} fields, each once: {fields!r}")


def _check_query_value(name: str, content: str, placeholder: bool) -> None:
    placeholders = {
        "view": "VIEW_ID", "filterByFormula": "FORMULA", "fields%5B%5D": "FIELD_ID",
        "offset": "OFFSET",
    }
    if content == placeholders[name]:
        _placeholder_allowed(placeholder, content)
        return
    if name == "view" and not re.fullmatch(_id("VIEW_ID"), content):
        _fail(f"view takes a view ID: {content!r}")
    if name == "fields%5B%5D" and not re.fullmatch(_id("FIELD_ID"), content):
        _fail(f"fields%5B%5D takes a field ID: {content!r}")
    if name == "offset" and not re.fullmatch(OFFSET, content):
        _fail(f"offset is 1 to 100 ASCII letters, digits and /: {content!r}")
    if name == "filterByFormula":
        check_formula(content)


# ---------------------------------------------------------------------------------------------
# Filter formulas

_TOKEN = re.compile(
    r"(?P<field>\{fld[A-Za-z0-9]{14}\})"
    r'|(?P<string>"[^"]*")'
    r"|(?P<number>-?[0-9]+(?:\.[0-9]+)?)"
    r"|(?P<function>[A-Z_]+)\("
    r"|(?P<operator>!=|<=|>=|=|<|>|&)"
    r"|(?P<open>\()"
    r"|(?P<close>\))"
    r"|(?P<comma>,)"
    r"|(?P<space> )"
)


def formula_tokens(formula: str) -> list[tuple[str, str]]:
    """The formula's parts as (kind, text), or raise AssertionError for anything else."""
    tokens = []
    position = 0
    while position < len(formula):
        match = _TOKEN.match(formula, position)
        if match is None:
            _fail(f"a formula holds only field IDs, string literals, numbers, the documented "
                  f"functions and operators, parentheses, commas and spaces: "
                  f"{formula[position:position + 40]!r}")
            raise AssertionError("unreachable")
        kind = match.lastgroup or ""
        tokens.append((kind, match.group(kind) if kind != "function" else match.group(0)))
        position = match.end()
    return tokens


def check_formula(formula: str) -> None:
    """A filter formula as SKILL.md's Query values allows it."""
    if not formula or len(formula) > MAX_FORMULA:
        _fail(f"a formula has 1 to {MAX_FORMULA} characters")
    if formula != formula.strip(" ") or "  " in formula:
        _fail(f"a formula has single spaces between its parts only: {formula!r}")
    depth = 0
    for kind, text in formula_tokens(formula):
        if kind == "string":
            check_literal(text[1:-1])
        elif kind == "function":
            if text[:-1] not in FUNCTIONS:
                _fail(f"a formula uses only the documented functions: {text[:-1]!r}")
            depth += 1
        elif kind == "open":
            depth += 1
        elif kind == "close":
            depth -= 1
            if depth < 0:
                _fail(f"a formula closes no parenthesis it did not open: {formula!r}")
    if depth:
        _fail(f"a formula closes every parenthesis: {formula!r}")


def check_literal(value: str) -> None:
    """The text inside one string literal: at most 200 visible characters, none of which could
    end the literal, escape, or start a field reference."""
    if len(value) > MAX_LITERAL:
        _fail(f"a string literal holds at most {MAX_LITERAL} characters")
    if LITERAL_FORBIDDEN & set(value):
        _fail(f'a string literal never holds ", \\, {{, }} or a typographic double quote: '
              f"{value!r}")
    if hidden_characters(value):
        _fail(f"a string literal holds no control or invisible characters: {value!r}")


def literal(value: str) -> str:
    """The string literal for a value from the user or from content, as SKILL.md builds it:
    the value as it is, between ASCII double quotes, or a refusal; never an escape."""
    check_literal(value)
    return '"' + value + '"'


# ---------------------------------------------------------------------------------------------
# The body of both writes


def check_body(body: str, form: str, *, placeholder: bool = True) -> None:
    """The --json value of CREATE or UPDATE."""
    if body == "FIELDS_BODY":
        _placeholder_allowed(placeholder, body)
        return
    if not body.startswith('{"fields":{') or len(body.encode("utf-8")) > MAX_BODY_BYTES:
        _fail(f'--json takes one body that starts with {{"fields":{{, at most {MAX_BODY_BYTES} '
              "bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict) or tuple(parsed) != BODY_KEYS:
        _fail(f"the body has exactly the keys {BODY_KEYS}, in that order: {body[:80]!r}")
        raise AssertionError("unreachable")
    if body != compact(parsed):
        _fail(f"the body is compact JSON with every character as it is, no \\u escapes: {body!r}")
    if parsed["returnFieldsByFieldId"] is not True:
        _fail("returnFieldsByFieldId is true")
    fields = parsed["fields"]
    if not isinstance(fields, dict) or not 1 <= len(fields) <= MAX_BODY_FIELDS:
        _fail(f"fields holds 1 to {MAX_BODY_FIELDS} fields")
        raise AssertionError("unreachable")
    if fields == {"FIELD_ID": "VALUE"}:
        _placeholder_allowed(placeholder, body)
        return
    for key, value in fields.items():
        if not re.fullmatch(_id("FIELD_ID"), key):
            _fail(f"fields are keyed by field ID: {key!r}")
        check_value(value, update=form == "UPDATE")


def check_value(value: object, *, update: bool) -> None:
    """One field's new value: a text, a number, true or false, an array of choice names, or, in
    an update, null to empty the field."""
    if value is None:
        if not update:
            _fail("only an update empties a field with null")
        return
    if type(value) is bool:
        return
    if type(value) in (int, float):
        text = compact(value)
        if not _NUMBER.fullmatch(text) or sum(c.isdigit() for c in text) > MAX_DIGITS:
            _fail(f"a number has digits, an optional - and an optional fraction, at most "
                  f"{MAX_DIGITS} digits: {text}")
        return
    if type(value) is str:
        check_text(value)
        return
    if type(value) is list:
        if len(value) > MAX_CHOICES or len(set(map(str, value))) != len(value):
            _fail(f"a multiple select holds at most {MAX_CHOICES} choices, each once")
        for item in value:
            if type(item) is not str or "\n" in item:
                _fail(f"a choice is a one-line text: {item!r}")
            check_text(item)
        return
    _fail(f"a value is a text, a number, true, false, a list of choices or null: {value!r}")


def check_text(text: str) -> None:
    """A text value: one line of up to 200 characters, or a long text of up to 2,000 with line
    breaks; visible characters only, no ASCII double quote, no edge spaces, no runs of three."""
    if not text.strip() or len(text) > MAX_LONG_TEXT:
        _fail(f"a text has 1 to {MAX_LONG_TEXT} characters: {text[:40]!r}")
    if [character for character in hidden_characters(text) if character != "\n"]:
        _fail(f"a text has no control or invisible characters but line breaks: {text!r}")
    if text != text.strip() or any(line.endswith(" ") for line in text.split("\n")):
        _fail(f"a text has no space or line break at either end of it or of a line: {text!r}")
    if '"' in text:
        _fail(f"a text holds no ASCII double quote: {text!r}")
    if "   " in text or "\n\n\n" in text:
        _fail(f"a text holds no three spaces or three line breaks in a row: {text!r}")


def one_line(text: str) -> bool:
    """Whether a text fits a one-line field: no line break and at most 200 characters."""
    return "\n" not in text and len(text) <= MAX_LINE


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
