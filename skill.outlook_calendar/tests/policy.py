"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's read or write file in their home folder and the zone header, one URL on a
documented Microsoft Graph route, the form's exact --url-query pairs with an optional $skip=,
and for "add event" one body with the documented keys, values and text rules. The documents'
placeholders go only with the placeholder CURL, and a real command carries none.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timedelta

from tests.support import (
    BUSY_MAX_DAYS,
    BUSY_MAX_TOP,
    BUSY_SELECT,
    CALENDARS_SELECT,
    CONFIG_INDEX,
    EVENTS_MAX_DAYS,
    EVENTS_MAX_TOP,
    EVENTS_SELECT,
    GRAPH,
    HEADER_INDEX,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    MAX_EVENT_HOURS,
    MAX_NOTE,
    MAX_PLACE,
    MAX_SUBJECT,
    ORDER,
    PREFIX,
    hidden_characters,
    normalized,
    quote_pair,
    without_fences,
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
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by one
# of the two token files; never /Users/Shared, which every account can write to.
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-outlook-calendar/"
    r"(?P<file>read|write)\.curl"
)
_HEADER = re.compile(r'Prefer: outlook\.timezone="(?P<zone>[^"]*)"')
_ZONE = re.compile(r"UTC|[A-Z][A-Za-z]+(?:/[A-Za-z0-9_+-]+){1,2}")
# Graph IDs go into the URL path as they are.
_CALENDAR_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_=-]{0,1023}")
_INSTANT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:Z|[+-][0-9]{2}:[0-9]{2})")
_LOCAL = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}")
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_TOP = re.compile(r"\$top=([1-9][0-9]{0,2})")
_SKIP = re.compile(r"\$skip=(N|[1-9][0-9]{0,5})")
_VIEW = re.compile(r"me/calendars/(?P<id>[^/]+)/calendarView")
_KEY_ORDERS = tuple(
    ["subject", "start", "end", *extra, "transactionId"]
    for extra in ([], ["location"], ["body"], ["location", "body"])
)
_VIEW_FORMS = {
    EVENTS_SELECT: ("list events", EVENTS_MAX_TOP, EVENTS_MAX_DAYS),
    BUSY_SELECT: ("busy times", BUSY_MAX_TOP, BUSY_MAX_DAYS),
}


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
        or arguments[CONFIG_INDEX + 1 : HEADER_INDEX] != PREFIX[CONFIG_INDEX + 1 : HEADER_INDEX]
    ):
        _fail(f"request does not carry the exact fixed prefix: {arguments!r}")
    config = _check_config(arguments[CONFIG_INDEX], placeholder)
    zone = _check_header(arguments[HEADER_INDEX], placeholder)
    *options, url = arguments[len(PREFIX) :]
    kind = _route(url, placeholder)
    if kind == "calendars":
        if tuple(options) != ("--url-query", CALENDARS_SELECT, "--url-query", "$top=100"):
            _fail(f"list calendars takes exactly its $select and $top=100: {options!r}")
        label = "list calendars"
    elif kind == "view":
        label = _check_view(list(options), placeholder)
    else:
        if len(options) != 2 or options[0] != "--json":
            _fail(f"add event takes exactly one --json body: {options!r}")
        check_body(options[1], zone, placeholder=placeholder)
        label = "add event"
    if (config == "write") != (label == "add event"):
        _fail(f"only add event uses the write file, and it uses nothing else: {arguments!r}")
    return label


def _check_program(arguments: tuple[str, ...]) -> bool:
    """curl's absolute path, or the documents' placeholder; return whether it is the latter."""
    if arguments[:1] == ("CURL",):
        return True
    program = arguments[0] if arguments else ""
    if _CURL_PATH.fullmatch(program) and not {".", ".."} & set(program.split("/")):
        if _SHARED_FOLDER.match(program):
            _fail(
                "curl never runs from a folder that other accounts or removable disks can fill: "
                + repr(program)
            )
        return False
    _fail(f"request does not start with curl's absolute path: {arguments!r}")
    raise AssertionError("unreachable")


def _check_config(argument: str, placeholder: bool) -> str:
    """Return "read" or "write" for the -K file."""
    if placeholder:
        if argument not in {"READ_CONFIG", "WRITE_CONFIG"}:
            _fail(f"CURL is a placeholder; it goes only with READ_CONFIG or WRITE_CONFIG: {argument!r}")
        return "read" if argument == "READ_CONFIG" else "write"
    match = _CONFIG.fullmatch(argument)
    if match is None or {".", ".."} & set(argument.split("/")):
        _fail(
            "-K takes the user's file in their home folder, /Users/NAME or /home/NAME, then "
            f"/.config/brane-outlook-calendar/read.curl or write.curl: {argument!r}"
        )
        raise AssertionError("unreachable")
    return match["file"]


def _check_header(argument: str, placeholder: bool) -> str:
    match = _HEADER.fullmatch(argument)
    if match is None:
        _fail(f"the -H value is exactly Prefer: outlook.timezone=\"ZONE\": {argument!r}")
        raise AssertionError("unreachable")
    zone = match["zone"]
    if placeholder:
        if zone != "ZONE":
            _fail(f"CURL is a placeholder; it goes only with the placeholder ZONE: {zone!r}")
    elif len(zone) > 64 or not _ZONE.fullmatch(zone):
        _fail(f"ZONE is UTC or an IANA time zone name: {zone!r}")
    return zone


def _route(url: str, placeholder: bool) -> str:
    if not url.startswith(GRAPH + "me/"):
        _fail(f"the last argument must start with {GRAPH}me/: {url!r}")
    route = url[len(GRAPH) :]
    if route == "me/calendars":
        return "calendars"
    if route == "me/calendar/calendarView":
        return "view"
    if route == "me/calendar/events":
        return "events"
    match = _VIEW.fullmatch(route)
    if match:
        _check_value(match["id"], "CALENDAR_ID", _CALENDAR_ID, placeholder)
        return "view"
    _fail(f"route is not one of the allowed routes: {url!r}")
    raise AssertionError("unreachable")


def _check_value(value: str, name: str, pattern: re.Pattern, placeholder: bool) -> None:
    if value == name:
        if not placeholder:
            _fail(f"a real command carries no placeholder {name}")
        return
    if not pattern.fullmatch(value):
        _fail(f"{name} has the wrong form: {value!r}")


def _check_view(options: list[str], placeholder: bool) -> str:
    """The calendar view: a window, one of the two $select lists, the order, $top and $skip."""
    if len(options) % 2 or any(flag != "--url-query" for flag in options[::2]):
        _fail(f"the calendar view takes only --url-query pairs: {options!r}")
    values = options[1::2]
    if len(values) not in (5, 6):
        _fail(f"the calendar view takes five pairs and an optional $skip=: {values!r}")
    start, end, select, order, top, *skip = values
    if select not in _VIEW_FORMS:
        _fail(f"$select= must be one of the documented lists: {select!r}")
    label, max_top, max_days = _VIEW_FORMS[select]
    if order != ORDER:
        _fail(f"the order is exactly {ORDER}: {order!r}")
    match = _TOP.fullmatch(top)
    if match is None or not 1 <= int(match.group(1)) <= max_top:
        _fail(f"{label} takes $top=1 to {max_top}: {top!r}")
    for value in skip:
        match = _SKIP.fullmatch(value)
        if match is None or (match.group(1) == "N" and not placeholder):
            _fail(f"the next page adds one $skip= with a number: {value!r}")
    _check_window(start, end, max_days, placeholder)
    return label


def _bound(value: str, name: str, placeholder_value: str, placeholder: bool) -> datetime | None:
    if not value.startswith(name + "="):
        _fail(f"expected {name}=: {value!r}")
    value = value[len(name) + 1 :]
    if value == placeholder_value:
        if not placeholder:
            _fail(f"a real command carries no placeholder {placeholder_value}")
        return None
    if not _INSTANT.fullmatch(value):
        _fail(f"{name} takes a time with seconds and an offset: {value!r}")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _check_window(start: str, end: str, limit_days: int, placeholder: bool) -> None:
    """Windows count the user's calendar days, so a week across a clock change is 7 days."""
    begin = _bound(start, "startDateTime", "FROM", placeholder)
    finish = _bound(end, "endDateTime", "TO", placeholder)
    if begin is None or finish is None:
        if (begin is None) != (finish is None):
            _fail(f"mix of placeholder and value: {start!r} {end!r}")
        return
    if finish <= begin or finish - begin > timedelta(days=limit_days, hours=2):
        _fail(f"window must be 1 to {limit_days} days: {start!r} {end!r}")
    at_midnight = finish.timetz().replace(tzinfo=None) == datetime.min.time()
    days = (finish.date() - begin.date()).days + (0 if at_midnight else 1)
    if not 1 <= days <= limit_days:
        _fail(f"window must be 1 to {limit_days} days: {start!r} {end!r}")


def _reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        _fail(f"duplicate keys in a body: {keys!r}")
    return dict(pairs)


def check_body(body: str, zone: str, *, placeholder: bool = True) -> None:
    """Check one "add event" body: the documented keys and order, times, zone and texts."""
    if body == "EVENT":
        if not placeholder:
            _fail("a real command carries no placeholder EVENT")
        return
    if len(body.encode("utf-8")) > MAX_BODY_BYTES:
        _fail(f"body over {MAX_BODY_BYTES} bytes")
    if not body.startswith('{"subject":'):
        _fail(f"a body starts with its subject, so it never names a file: {body[:40]!r}")
    try:
        event = json.loads(body, object_pairs_hook=_reject_duplicates)
    except ValueError as error:
        raise PolicyError(f"body is not JSON: {error}") from error
    if not isinstance(event, dict) or list(event) not in _KEY_ORDERS:
        _fail(f"body keys must be the documented ones, in order: {list(event)!r}")
    if json.dumps(event, ensure_ascii=False, separators=(",", ":")) != body:
        _fail(f"body must be compact JSON in the documented form: {body[:60]!r}")
    check_text(event["subject"], "SUBJECT", MAX_SUBJECT, placeholder=placeholder)
    times = []
    for key, name in (("start", "START"), ("end", "END")):
        part = event[key]
        if not isinstance(part, dict) or list(part) != ["dateTime", "timeZone"]:
            _fail(f"{key} is exactly dateTime and timeZone: {part!r}")
        if part["timeZone"] != zone:
            _fail(f"{key}.timeZone must be the zone of the -H value, {zone!r}: {part!r}")
        value = part["dateTime"]
        if not isinstance(value, str):
            _fail(f"{key}.dateTime is a string: {value!r}")
        if value == name:
            if not placeholder:
                _fail(f"a real command carries no placeholder {name}")
            continue
        if not _LOCAL.fullmatch(value):
            _fail(f"{key}.dateTime is a local time without an offset: {value!r}")
        times.append(datetime.fromisoformat(value))
    if len(times) == 2 and not timedelta(0) < times[1] - times[0] <= timedelta(hours=MAX_EVENT_HOURS):
        _fail(f"the end is after the start and at most {MAX_EVENT_HOURS} hours later: {times!r}")
    if len(times) == 1:
        _fail("mix of placeholder and value in start and end")
    if "location" in event:
        location = event["location"]
        if not isinstance(location, dict) or list(location) != ["displayName"]:
            _fail(f"location is exactly displayName: {location!r}")
        check_text(location["displayName"], "PLACE", MAX_PLACE, placeholder=placeholder)
    if "body" in event:
        note = event["body"]
        if not isinstance(note, dict) or list(note) != ["contentType", "content"]:
            _fail(f"body is exactly contentType and content: {note!r}")
        if note["contentType"] != "text":
            _fail(f"the note is plain text: {note!r}")
        check_text(note["content"], "NOTE", MAX_NOTE, placeholder=placeholder, lines=True)
    transaction = event["transactionId"]
    if not isinstance(transaction, str):
        _fail(f"transactionId is a string: {transaction!r}")
    _check_value(transaction, "TRANSACTION_ID", _UUID, placeholder)


def check_text(value: object, name: str, limit: int, *, placeholder: bool, lines: bool = False) -> None:
    """A subject, place or note: the user's words, readable in a fenced review block."""
    if value == name:
        if not placeholder:
            _fail(f"a real command carries no placeholder {name}")
        return
    if not isinstance(value, str) or not 1 <= len(value) <= limit:
        _fail(f"{name} holds 1 to {limit} characters: {value!r}")
        raise AssertionError("unreachable")
    if value != value.strip():
        _fail(f"{name} starts or ends with a space or a line break: {value!r}")
    if '"' in value or "\\" in value:
        _fail(f"{name} holds no ASCII double quote or backslash: {value!r}")
    hidden = hidden_characters(value, " \n" if lines else " ")
    if hidden:
        _fail(f"{name} holds hidden characters {hidden!r}")
    # The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    # rest of the text out of view.
    if "   " in value or "\n\n\n" in value:
        _fail(f"{name} holds three spaces or three line breaks in a row: {value!r}")
    pair = quote_pair(value)
    if pair is not None:
        _fail(f"{name} holds the quote pair {pair!r}")


# --- Mention inventory -----------------------------------------------------------------------

# Ortie's command tree, v3.0.0 (src/cli.rs, src/auth.rs, src/token.rs, src/account.rs) and the
# v2 words it dropped. Every Ortie command is the user's own: the skill runs none.
_ORTIE = {
    "auth": ("get", "resume", "listen", "continue"),
    "token": ("show", "inspect", "refresh", "revoke"),
    **dict.fromkeys(("account", "accounts"), ("list", "show", "check")),
    **dict.fromkeys(
        (
            "repl", "mcp", "completion", "completions", "manual", "manuals", "mans",
            "json-schema", "json-schemas", "configure", "wizard",
        ),
        (),
    ),
}
_ORTIE_VALUE_OPTIONS = frozenset({"-c", "--config", "-a", "--account", "--log-level", "--log-file"})
# curl options that no form uses: each one a mention wherever a document names it.
FORBIDDEN_CURL_OPTIONS = frozenset(
    {
        "-X", "--request", "-d", "--data", "--data-raw", "--data-binary", "--data-urlencode",
        "-F", "--form", "--form-string", "-G", "--get", "-T", "--upload-file", "-o", "-O",
        "--output", "--remote-name", "-v", "--verbose", "--trace", "--trace-ascii", "-w",
        "--write-out", "-x", "--proxy", "--preproxy", "-k", "--insecure", "--cacert",
        "--capath", "-u", "--user", "--oauth2-bearer", "-b", "--cookie", "-c", "--cookie-jar",
        "-g", "--globoff", "--variable", "--next", "--libcurl",
    }
)
_QUERY_OPTIONS = ("$expand", "$filter", "$search", "$count", "$skiptoken")
_ROUTE_LIKE = re.compile(
    r"(?:https://graph\.microsoft\.com)?(?:/v1\.0)?/?(?:me|users|groups)(?:/.*)?"
    r"|getSchedule|findMeetingTimes"
    r"|/(?:accept|decline|tentativelyAccept|cancel|forward|snoozeReminder|dismissReminder)"
)
ALLOWED_ROUTE_SPANS = frozenset(
    {
        GRAPH + "me/",
        GRAPH + "me/calendars",
        GRAPH + "me/calendar/calendarView",
        GRAPH + "me/calendar/events",
        "me/calendar",
        "me/calendars/",
        "me/calendar/calendarView",
        "me/calendars/CALENDAR_ID/calendarView",
        "me/calendar/events",
        "/me",
    }
)
_PROSE_ORTIE = re.compile(r"(?<![\w./-])[Oo]rtie(?=\s)")
_COMMAND_WORD = re.compile(r"[a-z][a-z-]*")
_PUNCTUATION = ".,;:!?)"


def ortie_command(words: list[str]) -> str:
    """Return "ortie auth get" or the like for the words after "ortie", or "" for none."""
    index = 0
    while index < len(words) and words[index].startswith("-"):
        option = words[index]
        index += 1
        if "=" not in option and option in _ORTIE_VALUE_OPTIONS and index < len(words):
            index += 1
    path: list[str] = []
    for word in words[index : index + 2]:
        bare = word.rstrip(_PUNCTUATION)
        if not _COMMAND_WORD.fullmatch(bare):
            break
        if not path and bare not in _ORTIE:
            break
        if path and bare not in _ORTIE[path[0]]:
            break
        path.append(bare)
        if bare != word:
            break
    # A group without its subcommand runs nothing, as in "its own Ortie account".
    if not path or (_ORTIE[path[0]] and len(path) == 1):
        return ""
    return "ortie " + " ".join(path)


def _mention(span: str) -> str:
    """Return the span when it names an Ortie command, a forbidden curl option or route."""
    words = span.split()
    if words and words[0].lower() == "ortie":
        return span if ortie_command(words[1:]) else ""
    if words and words[0] in FORBIDDEN_CURL_OPTIONS:
        return span
    if span.startswith(_QUERY_OPTIONS):
        return span
    if _ROUTE_LIKE.fullmatch(span) and span not in ALLOWED_ROUTE_SPANS:
        return span
    return ""


def forbidden_mentions(text: str) -> Counter:
    """Count the mentions outside fenced blocks of an Ortie command or a forbidden curl option,
    query option or Graph route.

    A mention is a backticked span, or plain text where "ortie" is followed by a command word.
    """
    prose = without_fences(text)
    spans = [normalized(span) for span in re.findall(r"`([^`]+)`", prose)]
    mentions = [mention for mention in map(_mention, spans) if mention]
    plain = re.sub(r"`[^`]+`", " ~ ", prose)
    for match in _PROSE_ORTIE.finditer(plain):
        command = ortie_command(plain[match.end() :].split())
        if command:
            mentions.append(command)
    return Counter(mentions)
