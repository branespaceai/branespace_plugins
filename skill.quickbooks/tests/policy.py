"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path, the fixed prefix with one of the user's config files
and the Accept header, the form's --url-query pairs with minorversion=75 last, for a write one
--json body, and one URL on the host of the config file's environment with its realm ID; then
the statement, report and body rules (the kick-start's model.py and api.py, narrowed to what a
reviewer can read in the approval dialog). Writes go only to sandbox companies.
"""

from __future__ import annotations

import datetime
import json
import re
from decimal import Decimal

from tests.support import (
    BODY_NAMES,
    CONFIG_INDEX,
    ENTITIES,
    HOSTS,
    ID_PATTERN,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    MAX_BODY_TEXT,
    MAX_DOC_NUMBER,
    MAX_ITEM_IDS,
    MAX_LINES,
    MAX_NAME,
    MAX_REPORT_DAYS,
    MAX_TEXT,
    MINOR,
    PAGE_SIZES,
    PLACEHOLDER_BODIES,
    PREFIX,
    QUERY_ENTITIES,
    REPORTS,
    RID_PATTERN,
    SANDBOX_HOST,
    STATEMENTS,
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
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by a
# config file the helper writes: the environment and the company's realm ID name it.
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-quickbooks/"
    r"(?P<env>sandbox|production)-(?P<realm>" + ID_PATTERN + r")\.curl"
)
# /usr/bin/env would set a leading NAME=value as an environment variable, and curl would take
# one anywhere else, except as an option's value, as one more URL.
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_URL = re.compile(r"https://(?P<host>[^/]*)/v3/company/(?P<realm>[^/]*)/(?P<route>.*)",
                  re.DOTALL)
# Characters a URL never holds: a query, a fragment, an encoding, and curl's globbing brackets.
_URL_FORBIDDEN = frozenset("?#%[]{} \t\r\n")
_ID = re.compile(ID_PATTERN)
_RID = re.compile(RID_PATTERN)
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_SYNC_TOKEN = re.compile(r"0|[1-9][0-9]{0,9}")
_POSITION = re.compile(r"[1-9][0-9]{0,3}")
_NAME = re.compile(r"[A-Za-z0-9.,&-](?:[A-Za-z0-9 .,&-]*[A-Za-z0-9.,&-])?")
_DOC_NUMBER = re.compile(r"[A-Za-z0-9-]{1," + str(MAX_DOC_NUMBER) + "}")
# Amounts and unit prices with exactly two decimals; a quantity whole, or with one or two
# decimals whose last is not 0, so that each value has one spelling.
_MONEY = re.compile(r"(?:0|[1-9][0-9]{0,5})\.[0-9]{2}")
_QUANTITY = re.compile(r"[1-9][0-9]{0,3}|(?:0|[1-9][0-9]{0,3})\.(?:[0-9][1-9]|[1-9])")
_LIMIT = Decimal("100000.00")
# The value names of each tail shape, in order, and the forms that shape can be.
_SHAPES = {
    ("minorversion",): ("COMPANY", "PREFS", "READ"),
    ("query", "minorversion"): ("QUERY",),
    ("start_date", "end_date", "accounting_method", "summarize_column_by", "minorversion"):
        ("PROFIT_LOSS", "BALANCE_SHEET", "TRIAL_BALANCE"),
    ("start_date", "end_date", "summarize_column_by", "minorversion"): ("CASH_FLOW",),
    ("requestid", "minorversion"): ("UPDATE", "CREATE"),
}
_UPDATE_OPTIONAL = ("CustomerMemo", "PrivateNote", "ExpirationDate")
_UPDATE_KEYS = tuple(
    ("Id", "SyncToken", "sparse", *(key for key, keep in zip(_UPDATE_OPTIONAL, mask, strict=True) if keep))
    for mask in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (1, 0, 1), (0, 1, 1), (1, 1, 1))
)
_CREATE_KEYS = tuple(
    ("CustomerRef", "TxnDate", *expiry, "Line", *memo, "PrivateNote")
    for memo in ((), ("CustomerMemo",)) for expiry in ((), ("ExpirationDate",))
)
_LINE_KEYS = (("DetailType", "Amount", "SalesItemLineDetail"),
              ("DetailType", "Amount", "Description", "SalesItemLineDetail"))
_HOLES = {
    "ENTITY": r"(?P<entity>[A-Za-z]+)", "TXN": r"(?P<entity>[A-Za-z]+)",
    "POSITION": r"(?P<position>[0-9A-Z]+)", "NAME": r"(?P<name>[^'%]*)",
    "ITEM_IDS": r"(?P<ids>[^()]*)", "START": r"(?P<start>[^']*)", "END": r"(?P<end>[^']*)",
    "DOC_NUMBER": r"(?P<doc>[^']*)", "CUSTOMER_ID": r"(?P<customer>[^']*)",
    "VENDOR_ID": r"(?P<vendor>[^']*)",
}
_HOLE = re.compile(r"\b(?:" + "|".join(_HOLES) + r")\b")


def _statement_pattern(template: str) -> re.Pattern[str]:
    """A statement as an exact pattern: its text escaped, each placeholder a group, and the
    page size of a paged statement 25 or 5."""
    parts, last = [], 0
    for match in _HOLE.finditer(template):
        parts += [re.escape(template[last : match.start()]), _HOLES[match.group(0)]]
        last = match.end()
    pattern = "".join([*parts, re.escape(template[last:])])
    return re.compile(pattern.replace(re.escape(" MAXRESULTS 25"),
                                      r"\ MAXRESULTS\ (?P<page>[0-9]+)"))


_STATEMENTS = {template: _statement_pattern(template) for template in STATEMENTS}


class PolicyError(AssertionError):
    """A request outside the documented forms."""


class _Number(str):
    """A JSON number, kept as the text it was written with."""


def _fail(message: str) -> None:
    raise PolicyError(message)


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the form of one documented request, or raise AssertionError."""
    arguments = tuple(arguments)
    if len(arguments) > MAX_ARGUMENTS:
        _fail(f"more than {MAX_ARGUMENTS} arguments")
    for index, argument in enumerate(arguments):
        if not isinstance(argument, str):
            _fail(f"an argument is text: {argument!r}")
        if _utf8_size(argument) > MAX_ARGUMENT_BYTES:
            _fail(f"argument over {MAX_ARGUMENT_BYTES} bytes")
        if "qbo_session" in argument.lower():
            _fail(f"the helper never appears in a command: {argument!r}")
        value = index > 0 and arguments[index - 1] in ("--url-query", "--json")
        if not value and "python" in argument.lower():
            _fail(f"python never appears in a command: {argument!r}")
        if not value and _ENV_ASSIGNMENT.match(argument):
            _fail(f"environment assignment {argument!r} in {arguments!r}")
    placeholder = _check_program(arguments)
    if (
        len(arguments) <= len(PREFIX)
        or arguments[1:CONFIG_INDEX] != PREFIX[1:CONFIG_INDEX]
        or arguments[CONFIG_INDEX + 1 : len(PREFIX)] != PREFIX[CONFIG_INDEX + 1 :]
    ):
        _fail(f"request does not carry the exact fixed prefix: {arguments!r}")
    config = _check_config(arguments[CONFIG_INDEX], placeholder)
    return _check_tail(arguments[len(PREFIX) :], config)


def _utf8_size(text: str) -> int:
    """The size of an argument as UTF-8; a lone surrogate cannot be an argument at all."""
    try:
        return len(text.encode("utf-8"))
    except UnicodeEncodeError as error:
        raise PolicyError(f"an argument is valid UTF-8: {text!r}") from error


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


def _check_config(value: str, placeholder: bool) -> tuple[str, str] | None:
    """The config file's environment and realm ID, or None for the documents' placeholder."""
    if value == "CONFIG":
        if not placeholder:
            _fail(f"CONFIG is a placeholder; a real curl path needs the real file: {value!r}")
        return None
    match = _CONFIG.fullmatch(value)
    if not match or _dot_parts(value):
        _fail("-K takes a file the helper wrote in the user's home folder, /Users/NAME or "
              "/home/NAME, then /.config/brane-quickbooks/ENV-REALM.curl: " + repr(value))
        raise AssertionError("unreachable")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {value!r}")
    return match["env"], match["realm"]


def _check_tail(tail: tuple[str, ...], config: tuple[str, str] | None) -> str:
    """The --url-query pairs, for a write one --json body, and the URL: return the form."""
    middle, body = tail[:-1], None
    if len(middle) >= 2 and middle[-2] == "--json":
        middle, body = middle[:-2], middle[-1]
    if not tail or len(middle) % 2 or any(middle[i] != "--url-query"
                                          for i in range(0, len(middle), 2)):
        _fail(f"the tail is --url-query pairs, for a write one --json and its body, then one "
              f"URL: {tail!r}")
    values = middle[1::2]
    names = tuple(value.split("=", 1)[0] for value in values)
    if any("=" not in value for value in values) or names not in _SHAPES:
        _fail(f"the --url-query values are one documented sequence: {values!r}")
    if values[-1] != MINOR:
        _fail(f"the last --url-query value is exactly {MINOR}: {values!r}")
    forms = _SHAPES[names]
    if (body is None) == ("requestid" in names):
        _fail(f"a --json body goes with a write's request ID and with nothing else: {tail!r}")
    form = _write_form(body) if body is not None else forms[0]
    route = _check_url(tail[-1], form in ("UPDATE", "CREATE"), config)
    placeholder = config is None
    if forms == ("COMPANY", "PREFS", "READ"):
        return _read_form(route, placeholder)
    named = dict(value.split("=", 1) for value in values)
    if form == "QUERY":
        if route != "query":
            _fail(f"a query goes to the query route: {route!r}")
        check_statement(named["query"], placeholder)
        return form
    if form in ("UPDATE", "CREATE"):
        if route != "estimate":
            _fail(f"a write goes to the estimate route: {route!r}")
        rid = named["requestid"]
        if not (_RID.fullmatch(rid) or (placeholder and rid == "RID")):
            _fail(f"requestid is a lower-case UUID of version 4: {rid!r}")
        return check_body(form, body, rid, placeholder)
    return _report_form(forms, route, named, placeholder)


def _write_form(body: str) -> str:
    for form, name in BODY_NAMES.items():
        if body == name or body in PLACEHOLDER_BODIES[form]:
            return form
    if body.startswith('{"Id":'):
        return "UPDATE"
    if body.startswith('{"CustomerRef":'):
        return "CREATE"
    _fail(f"a write's body starts with {{\"Id\": or {{\"CustomerRef\": {body[:40]!r}")
    raise AssertionError("unreachable")


def _check_url(url: str, write: bool, config: tuple[str, str] | None) -> str:
    """The URL on the config file's host with its realm ID; return the route after it."""
    match = _URL.fullmatch(url)
    if not match:
        _fail(f"the last argument is https://HOST/v3/company/REALM/ and a route: {url!r}")
        raise AssertionError("unreachable")
    if _URL_FORBIDDEN & set(url):
        _fail(f"a URL never holds ?, #, %, [, ], {{, }} or spaces: {url!r}")
    host, realm, route = match["host"], match["realm"], match["route"]
    if config is None:
        expected = (SANDBOX_HOST if write else "HOST", "REALM")
    else:
        env, expected_realm = config
        if write and env != "sandbox":
            _fail(f"a write goes only to a sandbox company, with a sandbox- config: {url!r}")
        expected = (HOSTS[env], expected_realm)
    if (host, realm) != expected:
        _fail(f"the URL's host and realm ID are {expected!r}, as the config file says: {url!r}")
    return route.replace(realm, "\0") if route.startswith("companyinfo/") else route


def _read_form(route: str, placeholder: bool) -> str:
    if route == "companyinfo/\0":
        return "COMPANY"
    if route == "preferences":
        return "PREFS"
    entity, _, record = route.partition("/")
    if placeholder and (entity, record) == ("ENTITY", "ID"):
        return "READ"
    if entity in ENTITIES and _ID.fullmatch(record):
        return "READ"
    _fail(f"the URL is not one of the documented read routes: {route!r}")
    raise AssertionError("unreachable")


def _report_form(forms: tuple[str, ...], route: str, named: dict[str, str],
                 placeholder: bool) -> str:
    report = route.removeprefix("reports/")
    form = next((form for form in forms if REPORTS[form] == report), None)
    if not route.startswith("reports/") or form is None:
        _fail(f"the URL is not one of the documented reports for these values: {route!r}")
        raise AssertionError("unreachable")
    if named["summarize_column_by"] != "Total":
        _fail(f"a report has one total column: {named['summarize_column_by']!r}")
    method = named.get("accounting_method")
    if method is not None and method not in ("Accrual", "Cash") and not (
            placeholder and method == "METHOD"):
        _fail(f"accounting_method is Accrual or Cash: {method!r}")
    start, end = named["start_date"], named["end_date"]
    if placeholder and (start, end) == ("START", "END"):
        return form
    first, last = check_date(start), check_date(end)
    if last < first or (last - first).days >= MAX_REPORT_DAYS:
        _fail(f"a report covers 1 to {MAX_REPORT_DAYS} days, start not after end: {start} {end}")
    return form


# ---------------------------------------------------------------------------------------------
# Values: dates, statements and texts


def check_date(value: object) -> datetime.date:
    """A real date written YYYY-MM-DD."""
    if type(value) is not str or not _DATE.fullmatch(value):
        _fail(f"a date is written YYYY-MM-DD: {value!r}")
    try:
        return datetime.date.fromisoformat(value)
    except ValueError as error:
        raise PolicyError(f"a date is a real calendar date: {value!r}") from error


def check_statement(statement: str, placeholder: bool) -> str:
    """One documented statement with its placeholders filled in; return its template."""
    if placeholder and statement == "STATEMENT":
        return statement
    for template, pattern in _STATEMENTS.items():
        match = pattern.fullmatch(statement)
        if match:
            _check_holes(template, match.groupdict(), placeholder)
            return template
    _fail(f"the statement is not one of the documented lines: {statement!r}")
    raise AssertionError("unreachable")


def _check_holes(template: str, holes: dict[str, str | None], placeholder: bool) -> None:
    allowed = STATEMENTS[template] or (QUERY_ENTITIES if "ENTITY" in template else ())
    entity = holes.get("entity")
    if entity is not None and entity not in allowed and not (
            placeholder and entity in ("ENTITY", "TXN")):
        _fail(f"this statement takes the entities {', '.join(allowed)}: {entity!r}")
    position = holes.get("position")
    if position is not None and not (_POSITION.fullmatch(position)
                                     or (placeholder and position == "POSITION")):
        _fail(f"a page starts at a whole number from 1 to 9999: {position!r}")
    page = holes.get("page")
    if page is not None and page not in PAGE_SIZES:
        _fail(f"a page holds 25 rows, or 5 after exit code 63: {page!r}")
    name = holes.get("name")
    if name is not None and (not _NAME.fullmatch(name) or len(name) > MAX_NAME
                             or "  " in name):
        _fail(f"a name to look for is 1 to {MAX_NAME} letters, digits, spaces and . , & -: "
              f"{name!r}")
    ids = holes.get("ids")
    if ids is not None and not (placeholder and ids == "ITEM_IDS"):
        listed = ids.split(", ")
        if (not 1 <= len(listed) <= MAX_ITEM_IDS or len(set(listed)) != len(listed)
                or not all(len(i) > 2 and i[0] == i[-1] == "'" and _ID.fullmatch(i[1:-1])
                           for i in listed)):
            _fail(f"ITEM_IDS is 1 to {MAX_ITEM_IDS} quoted IDs joined by ', ': {ids!r}")
    doc = holes.get("doc")
    if doc is not None and not (_DOC_NUMBER.fullmatch(doc)
                                or (placeholder and doc == "DOC_NUMBER")):
        _fail(f"a document number is 1 to {MAX_DOC_NUMBER} letters, digits and -: {doc!r}")
    for key, name in (("customer", "CUSTOMER_ID"), ("vendor", "VENDOR_ID")):
        value = holes.get(key)
        if value is not None and not (_ID.fullmatch(value) or (placeholder and value == name)):
            _fail(f"{name} is an ID: {value!r}")
    start, end = holes.get("start"), holes.get("end")
    placeholders = placeholder and (start, end) == ("START", "END")
    if start is not None and not placeholders and check_date(end) < check_date(start):
        _fail(f"START is not after END: {start} {end}")


def check_text(value: object, limit: int = MAX_TEXT) -> int:
    """Free text of a body: plain ASCII without a double quote or a backslash, line breaks
    allowed, never padded, never a run of three spaces or line breaks; return its length."""
    if type(value) is not str or not value:
        _fail(f"text is 1 to {limit} characters: {value!r}")
        raise AssertionError("unreachable")
    if len(value) > limit:
        _fail(f"text is at most {limit} characters: {value[:40]!r}")
    if any(not (" " <= character <= "~" or character == "\n") for character in value):
        _fail(f"text is plain ASCII and line breaks: {value!r}")
    # Text after a quote could look like the body's own keys and values in the approval dialog.
    if '"' in value or "\\" in value:
        _fail(f"text holds no ASCII double quote and no backslash: {value!r}")
    if value != value.strip(" \n") or any(row.endswith(" ") for row in value.split("\n")):
        _fail(f"text starts or ends with a space or line break, or a line ends in a space: "
              f"{value!r}")
    # The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    # rest of the text out of view.
    if "   " in value or "\n\n\n" in value:
        _fail(f"text holds three spaces or three line breaks in a row: {value!r}")
    if "[brane" in value.lower():
        _fail(f"[brane is reserved for a create's marker: {value!r}")
    return len(value)


# ---------------------------------------------------------------------------------------------
# The bodies of the two writes


def check_body(form: str, body: str, rid: str = "RID", placeholder: bool = True) -> str:
    """Check one --json value for `form` and return the form."""
    if body == BODY_NAMES[form] or body in PLACEHOLDER_BODIES[form]:
        if not placeholder:
            _fail(f"a placeholder body goes only with the placeholder CONFIG: {body[:40]!r}")
        return form
    if body in BODY_NAMES.values() or any(body in lines for lines in PLACEHOLDER_BODIES.values()):
        _fail(f"{body[:40]} does not belong to {form}")
    if not body.startswith("{") or _utf8_size(body) > MAX_BODY_BYTES:
        _fail(f"--json takes one JSON object of at most {MAX_BODY_BYTES} bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict) or body != _canonical(parsed):
        _fail(f"the body is one compact JSON object: {body[:60]!r}")
    if form == "UPDATE":
        check_update(parsed)
    else:
        check_create(parsed, rid)
    return form


def check_update(body: dict) -> None:
    if tuple(body) not in _UPDATE_KEYS:
        _fail(f"an edit has exactly the keys of one documented line, in order: {list(body)}")
    if type(body["Id"]) is not str or not _ID.fullmatch(body["Id"]):
        _fail(f"Id is an estimate's ID: {body['Id']!r}")
    if type(body["SyncToken"]) is not str or not _SYNC_TOKEN.fullmatch(body["SyncToken"]):
        _fail(f"SyncToken is 1 to 10 digits: {body['SyncToken']!r}")
    if body["sparse"] is not True:
        _fail(f"an edit is always sparse: {body['sparse']!r}")
    total = 0
    if "CustomerMemo" in body:
        total += _check_memo(body["CustomerMemo"])
    if "PrivateNote" in body:
        total += check_text(body["PrivateNote"])
    if "ExpirationDate" in body:
        check_date(body["ExpirationDate"])
    if total > MAX_BODY_TEXT:
        _fail(f"the texts of a body hold at most {MAX_BODY_TEXT} characters")


def check_create(body: dict, rid: str) -> None:
    if tuple(body) not in _CREATE_KEYS:
        _fail(f"a create has exactly the keys of one documented line, in order: {list(body)}")
    _check_reference(body["CustomerRef"], "CustomerRef")
    date = check_date(body["TxnDate"])
    if "ExpirationDate" in body and check_date(body["ExpirationDate"]) < date:
        _fail(f"the expiration date is not before the estimate's date: {body['ExpirationDate']}")
    lines = body["Line"]
    if not isinstance(lines, list) or not 1 <= len(lines) <= MAX_LINES:
        _fail(f"a create has 1 to {MAX_LINES} lines")
        raise AssertionError("unreachable")
    amounts, total_text = [], 0
    for item in lines:
        amount, text = _check_line(item)
        amounts.append(amount)
        total_text += text
    if sum(amounts, Decimal(0)) > _LIMIT:
        _fail(f"the lines add up to at most {_LIMIT}")
    if "CustomerMemo" in body:
        total_text += _check_memo(body["CustomerMemo"])
    note, marker = body["PrivateNote"], f"[brane {rid}]"
    if type(note) is not str or not note.startswith(marker) or len(note) > MAX_TEXT:
        _fail(f"the private note starts with the marker {marker} of the request ID: {note!r}")
    rest = note[len(marker) :]
    if rest:
        if not rest.startswith(" "):
            _fail(f"one space separates the marker from the note's text: {note!r}")
        total_text += check_text(rest[1:])
    if total_text > MAX_BODY_TEXT:
        _fail(f"the texts of a body hold at most {MAX_BODY_TEXT} characters")


def _check_line(item: object) -> tuple[Decimal, int]:
    """One sales line: amount, optional description, item, quantity and unit price."""
    if not isinstance(item, dict) or tuple(item) not in _LINE_KEYS:
        _fail(f"a line has exactly the keys of one documented line, in order: {item!r}")
        raise AssertionError("unreachable")
    if item["DetailType"] != "SalesItemLineDetail":
        _fail(f"a line is a SalesItemLineDetail: {item['DetailType']!r}")
    detail = item["SalesItemLineDetail"]
    if not isinstance(detail, dict) or tuple(detail) != ("ItemRef", "Qty", "UnitPrice"):
        _fail(f"a line's detail has exactly ItemRef, Qty and UnitPrice, in order: {detail!r}")
        raise AssertionError("unreachable")
    _check_reference(detail["ItemRef"], "ItemRef")
    amount, quantity, price = item["Amount"], detail["Qty"], detail["UnitPrice"]
    if not (isinstance(amount, _Number) and _MONEY.fullmatch(amount)):
        _fail(f"Amount has exactly two decimals: {amount!r}")
    if not (isinstance(price, _Number) and _MONEY.fullmatch(price)) or Decimal(price) <= 0:
        _fail(f"UnitPrice has exactly two decimals and is at least 0.01: {price!r}")
    if not (isinstance(quantity, _Number) and _QUANTITY.fullmatch(quantity)):
        _fail(f"Qty is a whole number or has one or two decimals, the last not 0: {quantity!r}")
    if Decimal(quantity) * Decimal(price) != Decimal(amount):
        _fail(f"Amount is exactly Qty times UnitPrice, with no fraction of a cent: {item!r}")
    if Decimal(amount) > _LIMIT:
        _fail(f"a line's amount is at most {_LIMIT}: {amount}")
    text = check_text(item["Description"]) if "Description" in item else 0
    return Decimal(amount), text


def _check_reference(value: object, name: str) -> None:
    if not (isinstance(value, dict) and tuple(value) == ("value",)
            and type(value["value"]) is str and _ID.fullmatch(value["value"])):
        _fail(f"{name} is exactly {{\"value\":\"ID\"}}: {value!r}")


def _check_memo(value: object) -> int:
    if not (isinstance(value, dict) and tuple(value) == ("value",)):
        _fail(f"CustomerMemo is exactly {{\"value\":\"TEXT\"}}: {value!r}")
        raise AssertionError("unreachable")
    return check_text(value["value"])


# ---------------------------------------------------------------------------------------------
# Strict, compact JSON with numbers kept as written


def _strict_json(text: str) -> object:
    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
        keys = [key for key, _ in pairs]
        if len(keys) != len(set(keys)):
            _fail(f"JSON repeats a key: {text[:60]!r}")
        return dict(pairs)

    def reject_constant(name: str) -> None:
        _fail(f"JSON holds {name}")

    try:
        return json.loads(text, object_pairs_hook=reject_duplicates, parse_float=_Number,
                          parse_int=_Number, parse_constant=reject_constant)
    except ValueError as error:
        raise PolicyError(f"not JSON: {text[:60]!r}") from error


def _canonical(value: object) -> str:
    """The compact text of a parsed body: numbers as written, strings as JSON writes them."""
    if isinstance(value, _Number):
        return str.__str__(value)
    if isinstance(value, bool) or value is None:
        return json.dumps(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ",".join(_canonical(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(json.dumps(key, ensure_ascii=False) + ":" + _canonical(item)
                              for key, item in value.items()) + "}"
    _fail(f"unexpected JSON value: {value!r}")
    raise AssertionError("unreachable")
