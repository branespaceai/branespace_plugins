"""Read-only Shopify Admin GraphQL client of the Branespace shopify skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B shopify_admin.py COMMAND --shop=SHOP ... on Python 3.9 or
later (commands.md). It reads one private credential file for the shop, contacts only
https://SHOP on two fixed paths with the fixed GraphQL documents of shopify_model.py, changes
nothing in Shopify, stores nothing, prints JSON lines and never retries.
"""

import collections
import contextlib
import json
import os
import re
import stat
import sys
import time
import unicodedata

try:
    import pwd
except ImportError:  # not POSIX: the self-check refuses with unsupported_platform
    pwd = None

VERSION, SCHEMA = "0.1.0", "branespace.skill.shopify.result.v1"
USER_AGENT, API_VERSION = "BranespaceShopifySkill/" + VERSION, "2026-10"
TOKEN_PATH, GRAPHQL_PATH = "/admin/oauth/access_token", "/admin/api/2026-10/graphql.json"
FORM_TYPE, JSON_TYPE = "application/x-www-form-urlencoded", "application/json"
CREDENTIAL_FOLDER, MODEL_FILE = (".config", "branespace-shopify"), "shopify_model.py"
MAX_CREDENTIAL_BYTES, MAX_CLIENT_ID, MAX_SECRET = 16384, 256, 4096
MAX_REQUEST_BYTES, MAX_RESPONSE_BYTES, MAX_ERROR_BYTES = 100000, 4 * 1024 * 1024, 16384
READ_CHUNK, SOCKET_TIMEOUT, COMMAND_DEADLINE, MIN_SECONDS_FOR_REQUEST = 65536, 25, 80, 20
MAX_REQUESTS, STDOUT_BUDGET, BUDGET_MARGIN, MAX_SEARCH, MAX_PAGE = 7, 65536, 16, 150, 5
NEXT_LIFETIME, NEXT_SKEW, MAX_NEXT_ARGUMENT, ORDER_WINDOW_DAYS = 900, 60, 7700, 60
MIN_TOKEN_SECONDS, MAX_TOKEN_SECONDS, MAX_EXCESS_SCOPES, MAX_CODES = 60, 86400, 50, 5
ALLOWED_SCOPES = ("read_products", "read_inventory", "read_locations", "read_orders")
# OpenSSL and the dynamic loader read these despite -I; a run refuses when any is set.
REFUSED_NAMES = ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_CONF_INCLUDE")
REFUSED_NAMES += ("OPENSSL_MODULES", "OPENSSL_ENGINES", "DEVELOPER_DIR")
REFUSED_PREFIXES = ("LD_", "DYLD_")
OAUTH_ERRORS = ("invalid_client", "invalid_request", "unauthorized_client", "invalid_scope")
OAUTH_ERRORS += ("unsupported_grant_type", "shop_not_permitted", "access_denied")

# Each error code has one exit code and one fixed message.
ERRORS = {
    "bad_prefix": (2, "Run the script only as /usr/bin/python3 -I -S -B SCRIPT, Python 3.9+."),
    "unexpected_environment": (2, "A refused variable is set, or HOME is not the account home."),
    "unsupported_platform": (2, "This script runs only on a POSIX system, such as macOS or Linux."),
    "bad_arguments": (2, "Not a documented command form; give each option once as --name=value."),
    "bad_shop": (2, "Give the shop as its canonical name.myshopify.com domain."),
    "next_invalid": (2, "The --next value does not fit this command, shop or app; start again."),
    "next_expired": (2, "The --next value has expired; start the listing again from page 1."),
    "source_changed": (2, "The object changed between pages; start again from page 1."),
    "version_mismatch": (2, "Shopify did not confirm API version 2026-10; nothing was kept."),
    "credential_missing": (3, "No credential file for this shop; the user saves it (setup.md)."),
    "credential_unsafe": (3, "The credential folder or file is a link, not private or not a file."),
    "credential_invalid": (3, "The credential file does not hold exactly one accepted credential."),
    "credential_shop_mismatch": (3, "The credential file names another shop; nothing was sent."),
    "credentials_refused": (4, "Shopify refused the client credentials for this shop."),
    "unauthorized": (4, "Shopify refused the access token as invalid or expired."),
    "scope_missing": (4, "The app lacks a scope this command needs."),
    "scope_excess": (4, "The app holds scopes beyond the four read scopes; remove them first."),
    "access_denied": (4, "Shopify denied access to this data."),
    "order_data_refused": (4, "Shopify refused order data; its message was withheld."),
    "route_not_found": (4, "Shopify has no Admin API route for this shop name."),
    "shop_inactive": (4, "Shopify reports this shop as inactive."),
    "shop_frozen": (4, "Shopify reports this shop as frozen."),
    "shop_forbidden": (4, "Shopify forbids access to this shop."),
    "shop_locked": (4, "Shopify reports this shop as locked."),
    "security_rejected": (4, "Shopify's security checks rejected the request."),
    "not_found": (6, "Shopify returned no object with this id."),
    "throttled": (7, "Shopify throttled the query cost; no retry was made."),
    "rate_limited": (7, "Shopify's rate limit was reached; no retry was made."),
    "network_error": (8, "The network request failed; no retry was made."),
    "tls_failed": (8, "The certificate check of the connection failed; no retry was made."),
    "deadline_exceeded": (8, "The command ran out of time; no retry was made."),
    "shopify_unavailable": (8, "Shopify sent a redirect or server error; no retry was made."),
    "bad_response": (1, "Shopify returned a response this script does not accept; nothing kept."),
    "graphql_error": (1, "Shopify returned GraphQL errors; all data was discarded."),
    "request_too_costly": (1, "Shopify refused the query as too costly; nothing was kept."),
    "request_refused": (1, "The script refused a request outside its fixed set."),
    "outside_window": (1, "An order older than the 60-day window came back; nothing was kept."),
    "output_too_large": (1, "The result does not fit the output limit."),
    "internal_error": (1, "Unexpected internal error."),
}

# Command word: its documented option sequences, in order. Every command except check and whoami
# may also end with --pages=N. The tests import this table.
FORMS = {
    "check": (("shop",),),
    "whoami": (("shop",),),
    "products": (("shop",), ("shop", "search"), ("shop", "next")),
    "product": (("shop", "product"), ("shop", "next")),
    "collections": (("shop",), ("shop", "next")),
    "collection": (("shop", "collection"), ("shop", "next")),
    "inventory": (("shop", "variant"), ("shop", "next")),
    "orders": (("shop",), ("shop", "next")),
    "order": (("shop", "order"), ("shop", "next")),
}
PAGING = tuple(word for word in FORMS if word not in ("check", "whoami"))
ID_KINDS = {"product": "Product", "collection": "Collection", "variant": "ProductVariant"}
ID_KINDS["order"] = "Order"
REQUIRED = {word: ("read_products",) for word in PAGING}
REQUIRED.update(inventory=("read_products", "read_inventory"), orders=("read_orders",))
# A line item's variant and product ids need read_products as well.
REQUIRED["order"] = ("read_products", "read_orders")

_OPTION, _SPLIT = re.compile(r"--([a-z]{1,16})=(.*)", re.DOTALL), re.compile(r"--([a-z]{1,16})")
_SHOP = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.myshopify\.com")
_NEXT = re.compile(
    r"(products|product|collections|collection|inventory|orders|order)-([2-5])"
    r"\.([A-Za-z0-9_-]{1,7600})\.([A-Za-z0-9_-]{22})"
)
_PAGES, _RETRY = re.compile("[2-5]"), re.compile("[0-9]{1,10}")
_VARIABLE = re.compile("[A-Za-z0-9_]{1,64}")
_REFUSED_CATEGORIES = frozenset(("Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp"))


class Failure(Exception):
    """A refusal or error with a fixed code; never carries a secret, URL, path or server text."""

    def __init__(self, code, data=None, **extra):
        super().__init__(code)
        self.code, self.data, self.extra = code, data, extra


def _dump(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def _envelope(command, calls, status, code, **fields):
    return dict(schema=SCHEMA, command=command, status=status, exit=code, calls=calls, **fields)


def _error_envelope(command, calls, failure):
    exit_code, message = ERRORS[failure.code]
    error = dict(code=failure.code, message=message, **failure.extra)
    envelope = _envelope(command, calls, "error", exit_code, untrusted=False, error=error)
    envelope["truncated"] = False
    if failure.data is not None:
        envelope["data"] = failure.data
    return exit_code, envelope


# Strict parser: one command word, then each option once, in its documented order.
def search_ok(value):
    """Title search text: 1 to 150 characters in NFC, no invisible or special characters."""
    if not 1 <= len(value) <= MAX_SEARCH or not value.strip(" "):
        return False
    for character in value:
        category = unicodedata.category(character)
        if category in _REFUSED_CATEGORIES or (category == "Zs" and character != " "):
            return False
    return unicodedata.normalize("NFC", value) == value


def _misplaced(shape, forms):
    """Name the first option that departs from the closest documented form."""
    best = (-1, None)
    for form in forms:
        index = 0
        while index < len(shape) and index < len(form) and shape[index] == form[index]:
            index += 1
        if index > best[0]:
            best = (index, shape[index] if index < len(shape) else form[index])
    return best[1]


def _check_value(command, name, value):
    if name == "shop":
        if not _SHOP.fullmatch(value):
            raise Failure("bad_shop")
        return
    if name == "search":
        ok = search_ok(value)
    elif name == "next":
        match = _NEXT.fullmatch(value)
        ok = match is not None and match.group(1) == command
    elif name == "pages":
        ok = _PAGES.fullmatch(value) is not None
    else:
        try:
            ok = bool(MODEL.gid(value, ID_KINDS[name]))
        except ValueError:
            ok = False
    if not ok:
        raise Failure("bad_arguments", option=name)


def parse(argv):
    """Return (command, options) or raise Failure before any file or network access."""
    if not argv or argv[0] not in FORMS:
        raise Failure("bad_arguments")
    command, names, options = argv[0], [], {}
    for argument in argv[1:]:
        match = _OPTION.fullmatch(argument)
        split = None if match else _SPLIT.fullmatch(argument)
        name = match.group(1) if match else split.group(1) if split else None
        if match is None or name in options:
            raise Failure("bad_arguments", **({"option": name} if name else {}))
        names.append(name)
        options[name] = match.group(2)
    paged = command in PAGING and names[-1:] == ["pages"]
    shape = tuple(names[:-1] if paged else names)
    if shape not in FORMS[command]:
        raise Failure("bad_arguments", option=_misplaced(shape, FORMS[command]))
    for name, value in options.items():
        _check_value(command, name, value)
    return command, options


# The self-check of a real run, before any OpenSSL, file or network use.
def prefix_ok(flags, dont_write_bytecode, version_info):
    """The interpreter must run isolated, without site and without bytecode, 3.9 or later."""
    isolated = getattr(flags, "isolated", 0) == 1 and getattr(flags, "no_site", 0) == 1
    return bool(isolated and dont_write_bytecode is True and tuple(version_info[:2]) >= (3, 9))


def refused_variable(names):
    """The first refused environment variable name, or None; no value is ever read."""
    for name in sorted(names):
        if name in REFUSED_NAMES or name.startswith(REFUSED_PREFIXES):
            return name
    return None


def self_check():
    """Return the Failure a real run must stop with, or None."""
    if not prefix_ok(sys.flags, sys.dont_write_bytecode, sys.version_info):
        return Failure("bad_prefix")
    name = refused_variable(os.environ.keys())
    if name is not None:
        shown = name if _VARIABLE.fullmatch(name) else None
        return Failure("unexpected_environment", variable=shown)
    if os.name != "posix" or pwd is None:
        return Failure("unsupported_platform")
    try:
        account = pwd.getpwuid(os.getuid()).pw_dir
    except KeyError:
        account = None
    if not isinstance(account, str) or not account.startswith("/"):
        account = None
    if account is None or os.environ.get("HOME") != account:
        return Failure("unexpected_environment", variable="HOME")
    return None


class _Context:
    def __init__(self, opener, clock, wall, home, shop, command, budget):
        self.opener, self.clock, self.wall, self.home, self.shop = opener, clock, wall, home, shop
        self.command, self.budget, self.calls, self.token = command, budget, [], None
        self.deadline = clock() + COMMAND_DEADLINE


def run(argv, out=None, opener=None, clock=None, wall=None, home=None, refusal=None):
    """Run one command and print its JSON lines; return the exit code."""
    argv, out, ctx, budget = list(argv), sys.stdout if out is None else out, None, STDOUT_BUDGET - 2
    command = argv[0] if argv and argv[0] in FORMS else None
    try:
        if refusal is not None:
            raise refusal
        event = {"event": "script", "version": VERSION, "sha256": SCRIPT_SHA256}
        event = _dump(dict(event, model_sha256=MODEL_SHA256))
        out.write(event + "\n")
        budget -= len(event) + 1
        if MODEL is None:
            raise Failure("internal_error", type=MODEL_ERROR)
        command, options = parse(argv)
        clock = clock if clock is not None else time.monotonic
        wall = wall if wall is not None else time.time
        opener = opener if opener is not None else build_opener()
        ctx = _Context(opener, clock, wall, home, options["shop"], command, budget)
        code, text = 0, _dump(HANDLERS[command](ctx, command, options))
        if len(text) > budget:
            raise Failure("output_too_large")
    except Exception as exc:
        failure = exc if isinstance(exc, Failure) else Failure("internal_error")
        if not isinstance(exc, Failure):
            failure.extra["type"] = type(exc).__name__
        code, envelope = _error_envelope(command, ctx.calls if ctx else [], failure)
        text = _dump(envelope)
    out.write(text + "\n")
    out.flush()
    return code


# A run as a program refuses here, before any import below can load OpenSSL. No import above
# this line loads it.
if __name__ == "__main__":
    _REFUSAL = self_check()
    if _REFUSAL is not None:
        sys.exit(run(sys.argv[1:], refusal=_REFUSAL))

import base64  # noqa: E402
import hashlib  # noqa: E402
import hmac  # noqa: E402
import http.client  # noqa: E402
import importlib.util  # noqa: E402
import ssl  # noqa: E402
import urllib.error  # noqa: E402
import urllib.parse  # noqa: E402
import urllib.request  # noqa: E402


def _load_model(folder):
    """Load shopify_model.py from this script's own folder, never through the import path.

    Returns the module and the SHA-256 digests of both files."""
    spec = importlib.util.spec_from_file_location("shopify_model", os.path.join(folder, MODEL_FILE))
    digests = [
        hashlib.sha256(spec.loader.get_data(path)).hexdigest()
        for path in (os.path.abspath(__file__), spec.origin)
    ]
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, digests


try:
    MODEL, (SCRIPT_SHA256, MODEL_SHA256) = _load_model(os.path.dirname(os.path.abspath(__file__)))
    MODEL_ERROR = None
except Exception as _error:
    MODEL, SCRIPT_SHA256, MODEL_SHA256, MODEL_ERROR = None, None, None, type(_error).__name__


def _printable(value):
    return all(33 <= ord(character) <= 126 for character in value)


def _ascii_value(value, maximum):
    return isinstance(value, str) and 1 <= len(value) <= maximum and _printable(value)


# The credential file, checked on open descriptors; its values are never printed.
Credential = collections.namedtuple("Credential", "kind client_id secret")


def _open_private(path, flags, kind, folder=None):
    try:
        descriptor = os.open(path, flags, dir_fd=folder)
    except FileNotFoundError:
        raise Failure("credential_missing") from None
    except OSError:
        raise Failure("credential_unsafe") from None
    info = os.fstat(descriptor)
    if not kind(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        os.close(descriptor)
        raise Failure("credential_unsafe")
    return descriptor, info


def _read_credential(handle):
    try:
        return os.read(handle, MAX_CREDENTIAL_BYTES + 1)
    except OSError:
        raise Failure("credential_unsafe") from None
    finally:
        os.close(handle)


def load_credential(home, shop):
    """Read $HOME/.config/branespace-shopify/<shop>.json: client credentials or a token."""
    if not isinstance(home, str) or not home.startswith("/"):
        raise Failure("credential_missing")
    folder_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    folder, _ = _open_private(os.path.join(home, *CREDENTIAL_FOLDER), folder_flags, stat.S_ISDIR)
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        handle, info = _open_private(shop + ".json", flags, stat.S_ISREG, folder)
    finally:
        os.close(folder)
    raw = _read_credential(handle)
    # A file too large to hold one credential, or one that changed while it was read, holds none.
    if info.st_size > MAX_CREDENTIAL_BYTES or len(raw) != info.st_size:
        raise Failure("credential_invalid")
    try:
        value = MODEL.strict_json(raw)
    except ValueError:
        raise Failure("credential_invalid") from None
    keys = sorted(value) if isinstance(value, dict) else None
    if keys == ["client_id", "client_secret", "shop"]:
        kind, client_id, secret = "client_credentials", value["client_id"], value["client_secret"]
        ok = _ascii_value(client_id, MAX_CLIENT_ID) and _ascii_value(secret, MAX_SECRET)
    elif keys == ["access_token", "shop"]:
        kind, client_id, secret = "access_token", None, value["access_token"]
        ok = _ascii_value(secret, MAX_SECRET)
    else:
        ok = False
    if not ok or not _ascii_value(value["shop"], 255):
        raise Failure("credential_invalid")
    if value["shop"] != shop:
        raise Failure("credential_shop_mismatch")
    return Credential(kind, client_id, secret)


# Transport: two fixed POST paths on the shop host, no proxy, no redirect, one attempt each.
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def tls_context():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def build_opener():
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        NoRedirect(),
        urllib.request.HTTPSHandler(context=tls_context()),
    )


def _header(headers, name):
    """A header's only value; a repeated or missing header counts as absent."""
    values = headers.get_all(name) if headers is not None else None
    value = values[0] if values and len(values) == 1 else None
    return value if isinstance(value, str) else ""


def _read(ctx, response, limit):
    """Read a body in bounded chunks under the command deadline."""
    length = _header(response.headers, "Content-Length")
    if _RETRY.fullmatch(length) and int(length) > limit:
        raise Failure("bad_response")
    chunks, total = [], 0
    try:
        while True:
            if ctx.clock() > ctx.deadline:
                raise Failure("deadline_exceeded")
            chunk = response.read1(READ_CHUNK)
            if not chunk:
                return b"".join(chunks)
            total += len(chunk)
            if total > limit:
                raise Failure("bad_response")
            chunks.append(chunk)
    except (OSError, http.client.HTTPException, ValueError):
        raise Failure("network_error") from None


def _oauth_error(ctx, error):
    """A known OAuth error name, if the token endpoint's body states one (which it sends is
    unverified)."""
    with contextlib.suppress(Exception):
        value = MODEL.strict_json(_read(ctx, error, MAX_ERROR_BYTES))
        if isinstance(value, dict) and value.get("error") in OAUTH_ERRORS:
            return value["error"]
    return None


_SHOP_STATUS = {402: "shop_frozen", 423: "shop_locked", 430: "security_rejected"}
_GRAPHQL_STATUS = {401: "unauthorized", 403: "shop_forbidden", 404: "route_not_found"}


def _http_failure(ctx, error, graphql):
    status = error.code if type(error.code) is int else 0
    extra = {"http_status": status}
    try:
        if status == 429:
            retry = _header(error.headers, "Retry-After")
            if _RETRY.fullmatch(retry):
                extra["retry_after_seconds"] = int(retry)
            return Failure("rate_limited", **extra)
        if status in _SHOP_STATUS:
            return Failure(_SHOP_STATUS[status], **extra)
        if 400 <= status < 500 and graphql:
            return Failure(_GRAPHQL_STATUS.get(status, "graphql_error"), **extra)
        if 400 <= status < 500:
            oauth = _oauth_error(ctx, error)
            if oauth is not None:
                extra["oauth_error"] = oauth
            return Failure("credentials_refused", **extra)
        return Failure("shopify_unavailable", **extra)
    finally:
        with contextlib.suppress(Exception):
            error.close()


def _network_failure(error):
    verification = ssl.SSLCertVerificationError
    if isinstance(error, verification) or isinstance(getattr(error, "reason", None), verification):
        return Failure("tls_failed")
    return Failure("network_error")


def _post(ctx, call, path, body, content_type):
    """Send one POST from the fixed set and return the body of its 200 reply."""
    graphql = path == GRAPHQL_PATH
    headers = {"Accept": JSON_TYPE, "Content-Type": content_type, "User-Agent": USER_AGENT}
    if graphql:
        headers["X-Shopify-Access-Token"] = ctx.token
    bad = path not in (TOKEN_PATH, GRAPHQL_PATH) or not isinstance(body, bytes)
    bad = bad or len(body) > MAX_REQUEST_BYTES or len(ctx.calls) >= MAX_REQUESTS
    if bad or not all(isinstance(value, str) and _printable(value) for value in headers.values()):
        raise Failure("request_refused")
    url = "https://" + ctx.shop + path
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    remaining = ctx.deadline - ctx.clock()
    if remaining < MIN_SECONDS_FOR_REQUEST:
        raise Failure("deadline_exceeded")
    ctx.calls.append(call)
    try:
        response = ctx.opener.open(request, timeout=min(SOCKET_TIMEOUT, remaining))
    except urllib.error.HTTPError as error:
        raise _http_failure(ctx, error, graphql) from None
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise _network_failure(error) from None
    try:
        status = getattr(response, "status", None)
        if status != 200:
            raise Failure("shopify_unavailable", http_status=status if type(status) is int else 0)
        if graphql and _header(response.headers, "X-Shopify-API-Version") != API_VERSION:
            raise Failure("version_mismatch")
        return _read(ctx, response, MAX_RESPONSE_BYTES)
    finally:
        with contextlib.suppress(Exception):
            response.close()


def _reply_object(raw):
    try:
        value = MODEL.strict_json(raw)
    except ValueError:
        raise Failure("bad_response") from None
    if not isinstance(value, dict):
        raise Failure("bad_response")
    return value


def authorize(ctx, credential):
    """Set ctx.token: one fresh client-credentials token, or the saved access token."""
    if credential.kind == "access_token":
        ctx.token = credential.secret
        return None
    form = (("grant_type", "client_credentials"), ("client_id", credential.client_id))
    body = urllib.parse.urlencode(form + (("client_secret", credential.secret),)).encode("ascii")
    call = {"endpoint": "token", "cost": None}
    value = _reply_object(_post(ctx, call, TOKEN_PATH, body, FORM_TYPE))
    token, lifetime = value.get("access_token"), value.get("expires_in")
    ok = _ascii_value(token, MAX_SECRET) and type(lifetime) is int
    ok = ok and MIN_TOKEN_SECONDS < lifetime <= MAX_TOKEN_SECONDS
    if not ok or not isinstance(value.get("scope", ""), str):
        raise Failure("bad_response")
    ctx.token = token
    return lifetime


# GraphQL replies: a 200 is not success, and any error discards all data.
_CODE_FAILURES = (("ACCESS_DENIED", "access_denied"), ("SHOP_INACTIVE", "shop_inactive"))
_CODE_FAILURES += (("MAX_COST_EXCEEDED", "request_too_costly"),)
_CODE_FAILURES += (("INTERNAL_SERVER_ERROR", "shopify_unavailable"),)


def _graphql_failure(command, errors, cost):
    codes = [MODEL.error_code(error) for error in errors]
    if all(code == "THROTTLED" for code in codes):
        extra = {"retry_after_seconds": MODEL.wait(cost)}
        if (cost or {}).get("throttleStatus"):
            extra["throttle"] = cost["throttleStatus"]
        return Failure("throttled", **extra)
    # Shopify's documented refusal of protected customer data carries no code at all.
    if command in ("orders", "order") and any(code in ("ACCESS_DENIED", None) for code in codes):
        return Failure("order_data_refused")
    for code, failure in _CODE_FAILURES:
        if code in codes:
            return Failure(failure)
    return Failure("graphql_error", codes=list(dict.fromkeys(c for c in codes if c))[:MAX_CODES])


def graphql(ctx, operation, variables):
    """Send one fixed document with its exact variables; return its data object."""
    document = MODEL.DOCUMENTS.get(operation)
    if document is None or sorted(variables) != sorted(MODEL.VARIABLES[operation]):
        raise Failure("request_refused")
    payload = {"query": document, "operationName": operation, "variables": variables}
    call = {"endpoint": operation, "cost": None}
    value = _reply_object(_post(ctx, call, GRAPHQL_PATH, _dump(payload).encode("ascii"), JSON_TYPE))
    if "extensions" in value:
        call["cost"] = _projected(MODEL.cost, value["extensions"])
    errors = value.get("errors")
    if "errors" in value and not isinstance(errors, list):
        raise Failure("bad_response")
    if errors and not all(isinstance(error, dict) for error in errors):
        raise Failure("bad_response")
    if errors:
        raise _graphql_failure(ctx.command, errors, call["cost"])
    if not isinstance(value.get("data"), dict):
        raise Failure("bad_response")
    return value["data"]


def _projected(function, *arguments):
    try:
        return function(*arguments)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        raise Failure("bad_response") from None


# Identity and scopes: every network command reads them before anything else.
def has_scope(scopes, needed):
    """A write scope implies its read scope, never the reverse."""
    if needed in scopes:
        return True
    return needed.startswith("read_") and "write_" + needed[len("read_") :] in scopes


def identify(ctx, needed):
    identity = _projected(MODEL.identity, graphql(ctx, "Identity", {}), ctx.shop)
    excess = sorted(set(identity["scopes"]) - set(ALLOWED_SCOPES))
    if excess:
        raise Failure("scope_excess", scopes=excess[:MAX_EXCESS_SCOPES])
    for scope in needed:
        if not has_scope(identity["scopes"], scope):
            raise Failure("scope_missing", scope=scope)
    return identity


# The signed continuation: kind, page, shop, app, object, search, cutoff, cursor and signature.
NEXT_CONTEXT = b"branespace-shopify-next-v1\0"
NEXT_KEYS = ("a", "c", "i", "k", "o", "p", "q", "s", "t", "u", "v")
_CUTOFF = re.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_SIGNATURE = re.compile("[0-9a-f]{64}")


def next_key(secret, shop):
    """K = HMAC-SHA256(secret, context + NUL + shop); never printed."""
    return hmac.new(secret.encode("ascii"), NEXT_CONTEXT + shop.encode("ascii"), "sha256").digest()


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _tag(key, head, payload):
    return _b64(hmac.new(key, (head + "." + payload).encode("ascii"), "sha256").digest()[:16])


def issue_next(key, state, page, after, now):
    body = json.dumps(
        dict(state, p=page, a=after, t=int(now)), sort_keys=True, separators=(",", ":")
    )
    payload, head = _b64(body.encode("ascii")), state["k"] + "-" + str(page)
    return head + "." + payload + "." + _tag(key, head, payload)


def _optional(value, check):
    return value is None or (isinstance(value, str) and bool(check(value)))


def verify_next(value, command, shop, key, now):
    """Return the signed state of a --next value, or raise before any network use."""
    match = _NEXT.fullmatch(value)
    if match is None or match.group(1) != command:
        raise Failure("next_invalid")
    head, payload = match.group(1) + "-" + match.group(2), match.group(3)
    if not hmac.compare_digest(_tag(key, head, payload), match.group(4)):
        raise Failure("next_invalid")
    try:
        state = MODEL.strict_json(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except ValueError:
        raise Failure("next_invalid") from None
    ok = isinstance(state, dict) and sorted(state) == list(NEXT_KEYS) and state["v"] == 1
    ok = ok and state["k"] == command and state["s"] == shop and state["p"] == int(match.group(2))
    ok = ok and type(state["p"]) is int and type(state["t"]) is int
    ok = ok and isinstance(state["a"], str) and isinstance(state["i"], str)
    ok = ok and (state["o"] is None) == (command in ("products", "collections", "orders"))
    ok = ok and _optional(state["o"], _printable) and _optional(state["q"], search_ok)
    ok = ok and _optional(state["c"], _CUTOFF.fullmatch)
    if not ok or not _optional(state["u"], _SIGNATURE.fullmatch):
        raise Failure("next_invalid")
    if now - state["t"] > NEXT_LIFETIME or state["t"] - now > NEXT_SKEW:
        raise Failure("next_expired")
    return state


def _fresh(command, options, now):
    state = dict.fromkeys(NEXT_KEYS)
    state.update(v=1, k=command, s=options["shop"], p=1, q=options.get("search"))
    if command in ("orders", "order"):
        cutoff = time.gmtime(int(now) - ORDER_WINDOW_DAYS * 86400)
        state["c"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", cutoff)
    for name in ID_KINDS:
        state["o"] = options.get(name, state["o"])
    return state


# Commands. Each returns its ok envelope.
COVERAGE = {
    "products": "At most 20 products per page, by title, pages 1 to 5 only. Not a complete"
    " catalog: absence here is not absence from the store.",
    "product": "One product with at most 20 variants per page, pages 1 to 5 only. Pages are not"
    " a snapshot: variants changed between pages may be missing or repeated.",
    "collections": "At most 20 collections per page, by title, pages 1 to 5 only. Not a complete"
    " list: absence here is not absence from the store.",
    "collection": "One collection with at most 20 of its products per page, pages 1 to 5 only."
    " Not a complete membership list.",
    "inventory": "Quantities by location for one variant, at most 20 locations per page, pages 1"
    " to 5 only. Not a stock snapshot; a missing quantity is unknown, not zero.",
    "orders": "Orders created in the last 60 days only, newest first, at most 20 per page, pages"
    " 1 to 5 only, without customer fields. Not a complete order history.",
    "order": "One order created in the last 60 days, at most 20 line items per page, pages 1 to"
    " 5 only. Titles and SKUs of line items without a variant are withheld.",
}
# Command: (GraphQL operation, header key or None, list key).
LAYOUT = {"products": ("Products", None, "rows"), "product": ("Product", "product", "variants")}
LAYOUT.update(collections=("Collections", None, "rows"), orders=("Orders", None, "rows"))
LAYOUT.update(
    collection=("Collection", "collection", "products"), order=("Order", "order", "lines")
)
LAYOUT["inventory"] = ("Inventory", None, "levels")


def _ok(ctx, command, data, coverage, token, status, untrusted=True):
    envelope = _envelope(command, ctx.calls, "ok", 0, untrusted=untrusted, data=data)
    envelope.update(coverage=coverage, next=token, next_status=status, truncated=False)
    return envelope


def command_check(ctx, command, options):
    context, authorities = tls_context(), 0
    with contextlib.suppress(ssl.SSLError, OSError, ValueError):
        authorities = context.cert_store_stats().get("x509_ca", 0)
    data = {"python": ".".join(str(part) for part in sys.version_info[:3])}
    data.update(isolated=sys.flags.isolated == 1, no_site=sys.flags.no_site == 1)
    data.update(dont_write_bytecode=sys.dont_write_bytecode is True)
    data.update(utf8_mode=sys.flags.utf8_mode == 1, ssl_library=ssl.OPENSSL_VERSION[:80])
    data.update(ca_certificates=authorities, tls_minimum=context.minimum_version.name)
    data.update(credential="ok", credential_kind=None)
    try:
        data["credential_kind"] = load_credential(ctx.home, ctx.shop).kind
    except Failure as failure:
        data["credential"] = failure.code[len("credential_") :]
        raise Failure(failure.code, data=data) from None
    return _ok(ctx, command, data, None, None, "none", untrusted=False)


def command_whoami(ctx, command, options):
    credential = load_credential(ctx.home, ctx.shop)
    lifetime = authorize(ctx, credential)
    identity = identify(ctx, ())
    scopes = identity["scopes"]
    allowed = {word: all(has_scope(scopes, s) for s in REQUIRED[word]) for word in PAGING}
    data = {"shop": identity["shop"], "installation": identity["installation"], "scopes": scopes}
    data.update(commands=allowed, credential_kind=credential.kind)
    data.update(token_lifetime_seconds=lifetime, api_version=API_VERSION)
    return _ok(ctx, command, data, None, None, "none")


def _variables(command, state, after):
    if command == "products":
        search = state["q"]
        quoted = None if search is None else search.replace("\\", "\\\\").replace('"', '\\"')
        return {"after": after, "query": None if quoted is None else 'title:"' + quoted + '"'}
    if command == "orders":
        return {"after": after, "query": "created_at:>='" + state["c"] + "'"}
    if command == "collections":
        return {"after": after}
    return {"id": state["o"], "after": after}


def _listing_envelope(ctx, command, state, pages, token, status):
    _, header_key, list_key = LAYOUT[command]
    data, header = {}, pages[0][0]
    if command == "products":
        data["search"] = state["q"]
    if command in ("orders", "order"):
        data["cutoff"] = state["c"]
    if command == "inventory":
        data.update(header)
    elif header_key is not None:
        shown = {k: v for k, v in header.items() if k != "description" or state["p"] == 1}
        data[header_key] = shown
    data[list_key] = [row for _, rows in pages for row in rows]
    data.update(page=state["p"], pages_fetched=len(pages))
    return _ok(ctx, command, data, COVERAGE[command], token, status)


def _fit(envelope, command, budget):
    """Drop rows from the end of one page that alone exceeds the budget, then shorten the
    description; truncated and data.omitted say so."""
    _, header_key, list_key = LAYOUT[command]
    data = envelope["data"]
    header = data.get(header_key) if header_key else None
    owners = [(data, list_key)]
    if isinstance(header, dict) and "description" in header:
        owners.append((header, "description"))
    for owner, key in owners:
        items = owner[key]
        if len(_dump(envelope)) <= budget or not items:
            continue
        envelope["truncated"], omitted = True, data.setdefault("omitted", {})
        if owner is header:
            header["description_truncated"] = True
        low, high = 0, len(items)
        while low < high:
            middle = (low + high + 1) // 2
            owner[key], omitted[key] = items[:middle], len(items) - middle
            fits = len(_dump(envelope)) <= budget
            low, high = (middle, high) if fits else (low, middle - 1)
        owner[key], omitted[key] = items[:low], len(items) - low
    return envelope


def command_listing(ctx, command, options):
    credential = load_credential(ctx.home, ctx.shop)
    key, now = next_key(credential.secret, ctx.shop), ctx.wall()
    if "next" in options:
        state = verify_next(options["next"], command, ctx.shop, key, now)
    else:
        state = _fresh(command, options, now)
    cutoff = None if state["c"] is None else MODEL.epoch(state["c"])
    authorize(ctx, credential)
    identity = identify(ctx, REQUIRED[command])
    if state["i"] is not None and state["i"] != identity["installation"]:
        raise Failure("next_invalid")
    state["i"], currency = identity["installation"], identity["shop"]["currency"]
    after, used, expected = state["a"], {state["a"]}, state["u"]
    planned = min(int(options.get("pages", "1")), MAX_PAGE + 1 - state["p"])
    pages, envelope = [], None
    for index in range(planned):
        if index and ctx.deadline - ctx.clock() < MIN_SECONDS_FOR_REQUEST:
            envelope["next_status"] = "deadline"
            return envelope
        number = state["p"] + index
        data = graphql(ctx, LAYOUT[command][0], _variables(command, state, after))
        result = _projected(MODEL.extract, command, data, state["o"], currency)
        if result is None:
            raise Failure("not_found")
        header, rows, more, end, source, created = result
        if expected is not None and source != expected:
            raise Failure("source_changed")
        if cutoff is not None and any(moment < cutoff for moment in created):
            raise Failure("outside_window")
        expected = state["u"] = source
        pages.append((header, rows))
        token, status = None, "none"
        if more and end in used:
            status = "repeated"
        elif more and number >= MAX_PAGE:
            status = "window_end"
        elif more:
            token, status = issue_next(key, state, number + 1, end, ctx.wall()), "more"
            if len("--next=" + token) > MAX_NEXT_ARGUMENT or not _NEXT.fullmatch(token):
                token, status = None, "too_long"
        candidate = _listing_envelope(ctx, command, state, pages, token, status)
        if len(_dump(candidate)) + BUDGET_MARGIN > ctx.budget:
            if index == 0:
                candidate = _listing_envelope(ctx, command, state, pages, None, "truncated")
                return _fit(candidate, command, ctx.budget)
            envelope["next_status"] = "budget"
            return envelope
        envelope = candidate
        if token is None:
            return envelope
        used.add(end)
        after = end
    return envelope


HANDLERS = {"check": command_check, "whoami": command_whoami}
HANDLERS.update(dict.fromkeys(PAGING, command_listing))

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME")))
