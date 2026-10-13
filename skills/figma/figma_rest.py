"""Read-only Figma REST client of the Branespace figma skill, 0.1.0. Standard library only.

Run only as `PYTHON -I -S -B figma_rest.py COMMAND --name=value ...` with Python 3.9 or later.
It reads one fixed token file, contacts only https://api.figma.com and exact render hosts, prints
one JSON object, never changes Figma, writes a render PNG only into the turn's outputs folder and
never retries.
"""

import contextlib
import json
import math
import os
import re
import stat
import struct
import sys
import time
import urllib.error
import urllib.parse
import zlib

VERSION = "0.1.0"
SCHEMA = "branespace.skill.figma.result.v1"
API = "https://api.figma.com"
USER_AGENT = "BranespaceFigmaSkill/" + VERSION
RENDER_HOSTS = frozenset(
    ("figma-alpha-api.s3.us-west-2.amazonaws.com", "figma-alpha-api.s3-us-west-2.amazonaws.com")
    + ("figma-alpha-api.s3.amazonaws.com", "s3-alpha-sig.figma.com", "s3-alpha.figma.com")
)
LINK_HOSTS = frozenset(("figma.com", "www.figma.com"))
TOKEN_FOLDER = (".config", "branespace-figma")
TOKEN_FILE = "read-token"
MAX_TOKEN_FILE_BYTES, MAX_TOKEN_CHARS, MAX_OPTION_CHARS = 8192, 4096, 2048
MAX_RESPONSE_BYTES, MAX_RENDER_BYTES, MAX_PIXELS = 8 * 1024 * 1024, 786432, 16000000
MAX_NODES, MAX_DEPTH, MAX_TEXT, MAX_FILLS, MAX_STYLES = 500, 6, 6000, 8, 20
MAX_LIBRARY, MAX_BRANCHES, MAX_VERSIONS, DEFAULT_PAGE_SIZE = 50, 30, 50, "20"
MAX_COMMENTS, MAX_MESSAGE, MAX_PNG_CHUNKS = 200, 2000, 20000
STDOUT_BUDGET, READ_CHUNK = 65536, 65536
SOCKET_TIMEOUT, COMMAND_DEADLINE, MIN_SECONDS_FOR_REQUEST = 20, 80, 25
MAX_OUTPUT_FILES, MAX_OUTPUT_BYTES = 4, 2 * 1024 * 1024
ALLOWED_METHODS = frozenset(("GET",))
_FOLDER_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
# OpenSSL reads these despite -I, OPENSSL_CONF already when ssl loads; a run refuses if any is set.
_OPENSSL_ENV = ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF")
_OPENSSL_ENV += ("OPENSSL_MODULES", "OPENSSL_ENGINES")
PLAN_TIERS = frozenset(("enterprise", "org", "pro", "starter", "student"))
RATE_LIMIT_TYPES = frozenset(("low", "high"))

# Each error code has one exit code and one fixed message.
ERRORS = {
    "bad_prefix": (2, "Run the script only as PYTHON -I -S -B SCRIPT, with Python 3.9 or later."),
    "bad_arguments": (2, "Not a documented command form; give each option once as --name=value."),
    "bad_link": (2, "Use an exact https Figma design, file or board link or a file key."),
    "not_turn_folder": (2, "The working folder is not this turn's work folder next to the script."),
    "version_mismatch": (2, "Figma returned a different version than requested; nothing was kept."),
    "figma_bad_request": (2, "Figma rejected the parameters or found the request too large."),
    "response_too_large": (2, "Figma's answer exceeds 8 MiB; read one page or frame with node."),
    "token_missing": (3, "No token file; the user saves it in their own terminal (setup.md)."),
    "token_unsafe": (3, "The token folder or file is a link, not private or not a regular file."),
    "token_invalid": (3, "The token file does not hold one token of printable ASCII characters."),
    "figma_forbidden": (4, "Figma refused: token invalid or expired, scope missing or no access."),
    "figma_not_found": (5, "Figma found no such file, node or version for this account."),
    "node_unavailable": (5, "The requested node is not in this file version."),
    "render_failed": (6, "Figma did not render this node; nothing was saved."),
    "render_host_refused": (6, "The render is on a host outside the allowed list; not fetched."),
    "render_invalid": (6, "The render is not a valid PNG of at most 16 megapixels; not saved."),
    "render_too_large": (6, "The PNG exceeds 786,432 bytes; not saved. Try scale 1."),
    "rate_limited": (7, "Figma rate limit reached; no retry was made."),
    "network_error": (8, "The network request failed; no retry was made."),
    "deadline_exceeded": (8, "The command ran out of time; no retry was made."),
    "figma_unavailable": (8, "Figma answered with a server error or unexpected status; no retry."),
    "outputs_unavailable": (10, "The turn's outputs folder is full, unsafe or over 2 MiB."),
    "output_exists": (10, "This render is already in the turn's outputs folder; not saved."),
    "bad_response": (1, "Figma returned a response this script does not accept."),
    "request_refused": (1, "The script refused a request outside its fixed set."),
    "output_too_large": (1, "The result does not fit the output limit."),
    "internal_error": (1, "Unexpected internal error."),
}

# Command word: (required options, optional options). The tests import this table.
COMMANDS = {
    "check": ((), ()),
    "whoami": ((), ()),
    "meta": (("file",), ()),
    "tree": (("file", "version"), ()),
    "node": (("file", "version", "node"), ()),
    "versions": (("file",), ("page-size", "before", "after")),
    "comments": (("file",), ()),
    "render": (("file", "version", "node", "scale"), ()),
}

_KEY = r"[A-Za-z0-9_-]{1,128}"
_IDENTIFIER = re.compile(_KEY)
_NODE_ID = re.compile(r"I?[0-9]+:[0-9]+(?:;[0-9]+:[0-9]+)*")
_NODE_DASH = re.compile(r"(?<=[0-9])-(?=[0-9])")
_PAGE_SIZE = re.compile(r"[1-9]|[1-4][0-9]|50")
_FORMS = {"page-size": _PAGE_SIZE, "scale": re.compile(r"[12]")}
_OPTION = re.compile(r"--([a-z][a-z-]*)=(.*)", re.DOTALL)
_DIGITS = re.compile(r"[0-9]{1,10}")
_HOST_SHAPE = re.compile(r"[a-z0-9.-]{1,253}")
_FILES = r"/v1/files/" + _KEY
_RENDER_QUERY = ("ids", "version", "format", "scale", "svg_outline_text")
_LIMIT_HEADERS = ("Retry-After", "X-Figma-Plan-Tier", "X-Figma-Rate-Limit-Type")

# Endpoint: (path pattern, allowed query keys, rate-limit tier).
ROUTES = {
    "me": (re.compile(r"/v1/me"), (), 3),
    "meta": (re.compile(_FILES + r"/meta"), (), 3),
    "file": (re.compile(_FILES), ("version", "depth", "branch_data"), 1),
    "nodes": (re.compile(_FILES + r"/nodes"), ("ids", "version", "depth"), 1),
    "versions": (re.compile(_FILES + r"/versions"), ("page_size", "before", "after"), 2),
    "comments": (re.compile(_FILES + r"/comments"), (), 2),
    "images": (re.compile(r"/v1/images/" + _KEY), _RENDER_QUERY, 1),
}


class Failure(Exception):
    """A refusal or error with a fixed code; never carries a token, URL or path."""

    def __init__(self, code, data=None, **extra):
        super().__init__(code)
        self.code, self.data, self.extra = code, data, extra


class _Context:
    def __init__(self, opener, clock, home, cwd, script):
        self.opener, self.clock, self.home, self.cwd, self.script = opener, clock, home, cwd, script
        self.deadline, self.calls, self.token = clock() + COMMAND_DEADLINE, [], None


# Envelope and budgeted JSON writer.
def _dump(envelope):
    return json.dumps(envelope, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def _envelope(command, calls, status, **fields):
    return dict(schema=SCHEMA, command=command, status=status, calls=calls, **fields)


def _fit(envelope, keys):
    """Fit the stdout budget: drop rows from the end of the named lists, then cut node text."""
    data, node = envelope["data"], envelope["data"].get("node")
    owners = [(data, key) for key in keys] + ([(node, "text")] if isinstance(node, dict) else [])
    for owner, key in owners:
        items = owner.get(key)
        if len(_dump(envelope)) < STDOUT_BUDGET or not isinstance(items, (list, str)) or not items:
            continue
        envelope["truncated"], omitted = True, data.setdefault("omitted", {})
        if owner is node:
            node["text_truncated"] = True
        low, high = 0, len(items)
        while low < high:
            middle = (low + high + 1) // 2
            owner[key], omitted[key] = items[:middle], len(items) - middle
            fits = len(_dump(envelope)) < STDOUT_BUDGET
            low, high = (middle, high) if fits else (low, middle - 1)
        owner[key], omitted[key] = items[:low], len(items) - low
    text = _dump(envelope)
    if len(text) >= STDOUT_BUDGET:
        raise Failure("output_too_large")
    return text


def _error_envelope(command, calls, failure):
    exit_code, message = ERRORS[failure.code]
    error = dict(code=failure.code, message=message, **failure.extra)
    envelope = _envelope(command, calls, "error", untrusted=False, error=error, truncated=False)
    if failure.data is not None:
        envelope["data"] = failure.data
    return exit_code, envelope


# Strict parser: one command word, then each option once as --name=value.
def _printable(value):
    return all(33 <= ord(character) <= 126 for character in value)


def _identifier(value):
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise ValueError("identifier")
    return value


def _node_id(value):
    if not isinstance(value, str) or len(value) > 300:
        raise ValueError("node id")
    value = _NODE_DASH.sub(":", value)
    if not _NODE_ID.fullmatch(value):
        raise ValueError("node id")
    return value


def parse_reference(value):
    """Return the key, main key and link node of a file key or exact Figma link."""
    if "://" not in value:
        return {"key": _identifier(value), "branch_of": None, "link_node": None}
    parts = urllib.parse.urlsplit(value)
    if parts.scheme != "https" or parts.hostname not in LINK_HOSTS or parts.port not in (None, 443):
        raise ValueError("link")
    if parts.username or parts.password:
        raise ValueError("link")
    path = urllib.parse.unquote(parts.path).strip("/").split("/")
    if len(path) < 2 or path[0] not in ("design", "file", "board"):
        raise ValueError("link")
    key, branch_of = _identifier(path[1]), None
    if len(path) > 3 and path[2] == "branch":
        branch_of, key = key, _identifier(path[3])
    elif len(path) > 3:
        raise ValueError("link")
    nodes = urllib.parse.parse_qs(parts.query, keep_blank_values=True).get("node-id", [])
    if len(nodes) > 1:
        raise ValueError("link")
    return {"key": key, "branch_of": branch_of, "link_node": _node_id(nodes[0]) if nodes else None}


def parse(argv):
    """Return (command, options) or raise Failure before any file or network access."""
    if not argv or argv[0] not in COMMANDS:
        raise Failure("bad_arguments")
    command, (required, optional) = argv[0], COMMANDS[argv[0]]
    raw = {}
    for argument in argv[1:]:
        match = _OPTION.fullmatch(argument)
        if match is None or match.group(1) not in required + optional or match.group(1) in raw:
            raise Failure("bad_arguments")
        raw[match.group(1)] = match.group(2)
    if any(name not in raw for name in required) or ("before" in raw and "after" in raw):
        raise Failure("bad_arguments")
    options = {}
    for name, value in raw.items():
        link = command == "meta" and name == "file"
        try:
            if not 0 < len(value) <= MAX_OPTION_CHARS or not _printable(value):
                raise ValueError(name)
            if link:
                options["reference"] = parse_reference(value)
            elif name == "node":
                value = _node_id(value)
            elif not _FORMS.get(name, _IDENTIFIER).fullmatch(value):
                raise ValueError(name)
        except ValueError:
            raise Failure("bad_link" if link else "bad_arguments", option=name) from None
        options[name] = value
    return command, options


def prefix_ok(flags, dont_write_bytecode, version_info):
    """The interpreter must run isolated, without site and without bytecode, 3.9 or later."""
    isolated = getattr(flags, "isolated", 0) == 1 and getattr(flags, "no_site", 0) == 1
    return bool(isolated and dont_write_bytecode is True and tuple(version_info[:2]) >= (3, 9))


def sealed_prefix():
    """The prefix check of a real run: the interpreter flags, and no OpenSSL variable set."""
    prefix = prefix_ok(sys.flags, sys.dont_write_bytecode, sys.version_info)
    return prefix and not any(name in os.environ for name in _OPENSSL_ENV)


def run(argv, out=None, opener=None, clock=None, home=None, cwd=None, script=None, prefix=True):
    """Run one command and write one JSON object; return the exit code."""
    argv, ctx = list(argv), None
    command = argv[0] if argv and argv[0] in COMMANDS else None
    try:
        if not prefix:
            raise Failure("bad_prefix")
        command, options = parse(argv)
        ctx = _Context(
            opener if opener is not None else build_opener(),
            clock if clock is not None else time.monotonic,
            home if home is not None else os.environ.get("HOME"),
            cwd if cwd is not None else os.getcwd(),
            script if script is not None else os.path.abspath(__file__),
        )
        data, coverage, keys = HANDLERS[command](ctx, options)
        envelope = _envelope(command, ctx.calls, "ok", untrusted=command != "check", data=data)
        envelope.update(coverage=coverage, truncated=False)
        code, text = 0, _fit(envelope, keys)
    except Exception as exc:
        failure = exc if isinstance(exc, Failure) else Failure("internal_error")
        if not isinstance(exc, Failure):
            failure.extra["type"] = type(exc).__name__
        code, envelope = _error_envelope(command, ctx.calls if ctx else [], failure)
        text = _dump(envelope)
    out = sys.stdout if out is None else out
    out.write(text + "\n")
    out.flush()
    return code


# A run as a program refuses here, before any import below can load OpenSSL. Every import above
# this line is of a module that never loads it.
if __name__ == "__main__" and not sealed_prefix():
    sys.exit(run(sys.argv[1:], prefix=False))

import hashlib  # noqa: E402
import http.client  # noqa: E402
import ssl  # noqa: E402
import urllib.request  # noqa: E402


# Private files and folders, checked on the open descriptor.
def _open_private(path, flags, kind, missing, unsafe, folder=None):
    try:
        descriptor = os.open(path, flags, dir_fd=folder)
    except FileNotFoundError:
        raise Failure(missing) from None
    except OSError:
        raise Failure(unsafe) from None
    info = os.fstat(descriptor)
    if not kind(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        os.close(descriptor)
        raise Failure(unsafe)
    return descriptor, info


def load_token(home):
    """Read $HOME/.config/branespace-figma/read-token; the value is never printed."""
    if not isinstance(home, str) or not home.startswith("/"):
        raise Failure("token_missing")
    missing, unsafe = "token_missing", "token_unsafe"
    path = os.path.join(home, *TOKEN_FOLDER)
    folder, _ = _open_private(path, _FOLDER_FLAGS, stat.S_ISDIR, missing, unsafe)
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        handle, info = _open_private(TOKEN_FILE, flags, stat.S_ISREG, missing, unsafe, folder)
    finally:
        os.close(folder)
    try:
        raw = os.read(handle, MAX_TOKEN_FILE_BYTES + 1)
    except OSError:
        raise Failure(unsafe) from None
    finally:
        os.close(handle)
    # A file too large to hold one token, or one that changed while it was read, holds no token.
    if info.st_size > MAX_TOKEN_FILE_BYTES or len(raw) != info.st_size:
        raise Failure("token_invalid")
    raw = raw[:-2] if raw.endswith(b"\r\n") else raw[:-1] if raw.endswith(b"\n") else raw
    if not 1 <= len(raw) <= MAX_TOKEN_CHARS or any(not 33 <= byte <= 126 for byte in raw):
        raise Failure("token_invalid")
    return raw.decode("ascii")


# Transport: fixed requests, no proxy, no redirect, chunked reads under a deadline.
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def build_opener():
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        NoRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()),
    )


def _header(headers, name):
    value = headers.get(name) if headers is not None else None
    return value if isinstance(value, str) else ""


_STATUS = {400: "figma_bad_request", 401: "figma_forbidden", 403: "figma_forbidden"}
_STATUS[404] = "figma_not_found"


def _http_failure(error, endpoint):
    status = error.code if isinstance(error.code, int) else 0
    retry, tier, kind = (_header(error.headers, name) for name in _LIMIT_HEADERS)
    with contextlib.suppress(Exception):
        error.close()
    if endpoint == "render_host" or (endpoint == "images" and 500 <= status < 600):
        return Failure("render_failed", http_status=status)
    if status != 429:
        return Failure(_STATUS.get(status, "figma_unavailable"), http_status=status)
    limits = {"retry_after_seconds": int(retry) if _DIGITS.fullmatch(retry) else None}
    limits["plan_tier"] = tier if tier in PLAN_TIERS else None
    limits["rate_limit_type"] = kind if kind in RATE_LIMIT_TYPES else None
    return Failure("rate_limited", http_status=status, **limits)


def _fetch(ctx, request, limit, too_large, call):
    remaining = ctx.deadline - ctx.clock()
    if remaining < MIN_SECONDS_FOR_REQUEST:
        raise Failure("deadline_exceeded")
    ctx.calls.append(call)
    try:
        response = ctx.opener.open(request, timeout=min(SOCKET_TIMEOUT, remaining))
    except urllib.error.HTTPError as error:
        raise _http_failure(error, call["endpoint"]) from None
    except (OSError, http.client.HTTPException, ValueError):
        raise Failure("network_error") from None
    try:
        length = _header(response.headers, "Content-Length")
        if _DIGITS.fullmatch(length) and int(length) > limit:
            raise Failure(too_large)
        chunks, total = [], 0
        while True:
            if ctx.clock() > ctx.deadline:
                raise Failure("deadline_exceeded")
            chunk = response.read1(READ_CHUNK)
            if not chunk:
                return b"".join(chunks)
            total += len(chunk)
            if total > limit:
                raise Failure(too_large)
            chunks.append(chunk)
    except (OSError, http.client.HTTPException, ValueError):
        raise Failure("network_error") from None
    finally:
        with contextlib.suppress(Exception):
            response.close()


def _finite(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("number")
    return value


def api_request(ctx, endpoint, path, params=None, method="GET"):
    """Send one request from the fixed set and return its JSON object."""
    params = dict(params or {})
    route = ROUTES.get(endpoint)
    bad = route is None or method not in ALLOWED_METHODS or not isinstance(ctx.token, str)
    bad = bad or not route[0].fullmatch(path) or set(params) - set(route[1])
    if bad or (endpoint == "images" and params.get("format") != "png"):
        raise Failure("request_refused")
    query = "?" + urllib.parse.urlencode(params) if params else ""
    headers = {"Accept": "application/json", "User-Agent": USER_AGENT, "X-Figma-Token": ctx.token}
    request = urllib.request.Request(API + path + query, headers=headers, method=method)
    call = {"endpoint": endpoint, "tier": route[2]}
    raw = _fetch(ctx, request, MAX_RESPONSE_BYTES, "response_too_large", call)
    try:
        value = json.loads(raw.decode("utf-8"), parse_constant=_finite, parse_float=_finite)
    except (ValueError, UnicodeError, RecursionError):
        raise Failure("bad_response") from None
    if not isinstance(value, dict):
        raise Failure("bad_response")
    return value


def render_url(url):
    """Accept a render URL only on an exact allowed host; never print the URL."""
    host = None
    try:
        if not isinstance(url, str) or len(url) > 8192 or not _printable(url):
            raise ValueError("url")
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname
        bad = parts.scheme != "https" or host not in RENDER_HOSTS or parts.port not in (None, 443)
        bad = bad or parts.username or parts.password or parts.fragment
        if bad or not parts.path.startswith("/") or ".." in parts.path:
            raise ValueError("url")
    except ValueError:
        shown = host if isinstance(host, str) and _HOST_SHAPE.fullmatch(host) else None
        raise Failure("render_host_refused", host=shown) from None
    return url


def download_render(ctx, url):
    """Fetch render bytes with a fresh request that never passes through api_request."""
    headers = {"Accept": "application/octet-stream", "User-Agent": USER_AGENT}
    request = urllib.request.Request(render_url(url), headers=headers, method="GET")
    call = {"endpoint": "render_host", "tier": None}
    return _fetch(ctx, request, MAX_RENDER_BYTES, "render_too_large", call)


# Projections of untrusted Figma data, each field bounded.
def bounded(value, maximum):
    return str(value or "").replace("\0", "")[:maximum]


def _number(value):
    if type(value) in (float, int) and math.isfinite(value) and abs(value) < 1e12:
        return value
    return None


def _scalar(value, maximum):
    if isinstance(value, bool):
        return value
    return bounded(value, maximum) if isinstance(value, str) else _number(value)


def _mapping(value):
    return value if isinstance(value, dict) else {}


_LAYOUT = ("layoutMode", "primaryAxisAlignItems", "counterAxisAlignItems", "itemSpacing")
_PADDING = ("paddingLeft", "paddingRight", "paddingTop", "paddingBottom")
_TYPE = ("fontFamily", "fontSize", "fontWeight", "lineHeightPx", "textAlignHorizontal")
_TYPE += ("letterSpacing",)


def project_node(raw):
    if not isinstance(raw, dict) or not isinstance(raw.get("children", []), list):
        raise ValueError("node")
    kind, children = raw.get("type"), raw.get("children", [])
    if not isinstance(kind, str) or not kind.strip() or len(kind) > 80 or "\0" in kind:
        raise ValueError("node")
    box, style = _mapping(raw.get("absoluteBoundingBox")), _mapping(raw.get("style"))
    text, fills = str(raw.get("characters") or ""), raw.get("fills", [])
    return {
        "id": _node_id(raw.get("id")),
        "name": bounded(raw.get("name"), 500),
        "type": kind,
        "visible": raw.get("visible", True) is not False,
        "bounds": {k: _number(box.get(k)) for k in ("x", "y", "width", "height")},
        "text": bounded(text, MAX_TEXT),
        "text_truncated": len(text) > MAX_TEXT,
        "component_id": bounded(raw.get("componentId"), 300),
        "layout": {k: _scalar(raw[k], 40) for k in _LAYOUT + _PADDING if k in raw},
        "typography": {k: _scalar(style[k], 100) for k in _TYPE if k in style},
        "fills": [
            {
                "type": bounded(fill.get("type"), 40),
                "visible": fill.get("visible", True) is not False,
                "color": {k: _number(_mapping(fill.get("color")).get(k)) for k in "rgba"},
            }
            for fill in (fills[:MAX_FILLS] if isinstance(fills, list) else [])
            if isinstance(fill, dict)
        ],
        "style_ids": {
            bounded(k, 50): bounded(v, 100)
            for k, v in list(_mapping(raw.get("styles")).items())[:MAX_STYLES]
        },
        "children": sum(1 for child in children if isinstance(child, dict)),
    }


def compact(rows):
    keys = ("id", "name", "type", "parent", "depth", "visible", "children")
    return [{key: row[key] for key in keys} for row in rows]


def flatten(document, limit=MAX_NODES):
    """Breadth-first projection up to the node budget; returns (rows, capped)."""
    queue, result, seen = [(document, "", 0)], [], set()
    while queue and len(result) < limit:
        raw, parent, depth = queue.pop(0)
        if depth > MAX_DEPTH:
            continue
        value = project_node(raw)
        if value["id"] in seen:
            continue
        seen.add(value["id"])
        value["parent"], value["depth"] = parent, depth
        result.append(value)
        children = raw.get("children", [])
        if len(queue) + len(children) > 2 * limit:
            children = children[: max(0, 2 * limit - len(queue))]
        queue.extend((c, value["id"], depth + 1) for c in children if isinstance(c, dict))
    return result, bool(queue)


_LIBRARY = {"components": "components", "componentSets": "component_sets", "styles": "styles"}


def library(raw):
    result = {}
    for source, target in _LIBRARY.items():
        result[target] = [
            {
                "id": bounded(key, 300),
                "name": bounded(value.get("name"), 300),
                "description": bounded(value.get("description"), 1200),
                "key": bounded(value.get("key"), 150),
                "remote": value.get("remote") is True,
                "type": bounded(value.get("styleType"), 50),
            }
            for key, value in list(_mapping(raw.get(source)).items())[:MAX_LIBRARY]
            if isinstance(value, dict)
        ]
    return result


def project_meta(raw):
    value = raw.get("file")
    if not isinstance(value, dict):
        raise ValueError("file")
    return {
        "name": bounded(value.get("name"), 500),
        "version": _identifier(value.get("version")),
        "role": bounded(value.get("role"), 40),
        "link_access": bounded(value.get("link_access"), 40),
        "editor_type": bounded(value.get("editorType"), 50),
        "folder_name": bounded(value.get("folder_name"), 300),
        "last_touched_at": bounded(value.get("last_touched_at"), 80),
    }


def project_version(raw):
    return {
        "id": _identifier(raw.get("id")),
        "created_at": bounded(raw.get("created_at"), 80),
        "label": bounded(raw.get("label"), 300),
        "description": bounded(raw.get("description"), 1500),
        "author": bounded(_mapping(raw.get("user")).get("handle"), 200),
    }


def continuation(pagination, path):
    """Return ({"before"|"after": id} or None, status) from a validated next_page URL."""
    url = _mapping(pagination).get("next_page")
    if url is None or url == "":
        return None, "none"
    try:
        if not isinstance(url, str) or len(url) > 4096:
            raise ValueError("next")
        parts = urllib.parse.urlsplit(url)
        query = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
        bad = parts.scheme != "https" or parts.netloc != "api.figma.com" or parts.path != path
        bad = bad or parts.fragment or set(query) - {"before", "after", "page_size"}
        bad = bad or any(len(values) != 1 for values in query.values())
        bad = bad or ("before" in query) == ("after" in query)
        if bad or not _PAGE_SIZE.fullmatch(query.get("page_size", ["1"])[0]):
            raise ValueError("next")
        name = "before" if "before" in query else "after"
        return {name: _identifier(query[name][0])}, "ok"
    except ValueError:
        return None, "refused"


def _client_meta(raw):
    result = {key: _number(raw.get(key)) for key in ("x", "y") if key in raw}
    if "node_id" in raw:
        result["node_id"] = bounded(raw.get("node_id"), 300)
    if "node_offset" in raw:
        offset = _mapping(raw.get("node_offset"))
        result["node_offset"] = {"x": _number(offset.get("x")), "y": _number(offset.get("y"))}
    return result


def project_comment(raw, key):
    if not isinstance(raw, dict) or raw.get("file_key") not in (None, key):
        raise ValueError("comment")
    parent = raw.get("parent_id") or ""
    if parent:
        _identifier(parent)
    meta, owner = _mapping(raw.get("client_meta")), _mapping(raw.get("user"))
    message = str(raw.get("message") or "")
    return {
        "id": _identifier(raw.get("id")),
        "parent_id": parent,
        "author": bounded(owner.get("handle"), 200),
        "user_id": _identifier(owner.get("id")),
        "created_at": bounded(raw.get("created_at"), 80),
        "resolved_at": bounded(raw.get("resolved_at"), 80),
        "node_id": bounded(meta.get("node_id"), 300),
        "client_meta": _client_meta(meta),
        "message": bounded(message, MAX_MESSAGE),
        "message_truncated": len(message) > MAX_MESSAGE,
        "message_sha256": hashlib.sha256(message.encode("utf-8", "surrogatepass")).hexdigest(),
    }


def inspect_png(raw):
    """Return (width, height) of a structurally valid PNG, or raise Failure."""
    if not isinstance(raw, bytes) or not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise Failure("render_invalid")
    offset, size, chunks = 8, None, 0
    while offset + 12 <= len(raw) and chunks < MAX_PNG_CHUNKS:
        (length,) = struct.unpack(">I", raw[offset : offset + 4])
        kind, finish = raw[offset + 4 : offset + 8], offset + 12 + length
        if finish > len(raw):
            raise Failure("render_invalid")
        data = raw[offset + 8 : offset + 8 + length]
        (crc,) = struct.unpack(">I", raw[offset + 8 + length : finish])
        if zlib.crc32(kind + data) & 0xFFFFFFFF != crc:
            raise Failure("render_invalid")
        if chunks == 0:
            if kind != b"IHDR" or length != 13:
                raise Failure("render_invalid")
            width, height = struct.unpack(">II", data[:8])
            if not width or not height or width * height > MAX_PIXELS:
                raise Failure("render_invalid")
            size = (width, height)
        if kind == b"IEND":
            if length or finish != len(raw):
                raise Failure("render_invalid")
            return size
        offset, chunks = finish, chunks + 1
    raise Failure("render_invalid")


# Turn outputs: checked before any network use and again before writing.
def open_outputs(cwd, script):
    """Open <turn>/outputs when cwd is <turn>/work and the script lies under <turn>/inputs."""
    work = os.path.realpath(cwd)
    turn, inputs = os.path.dirname(work), os.path.join(os.path.dirname(work), "inputs")
    try:
        layout = os.path.basename(work) == "work" and stat.S_ISDIR(os.lstat(inputs).st_mode)
        layout = layout and os.path.lexists(os.path.join(turn, "outputs"))
    except OSError:
        layout = False
    if not layout or not os.path.realpath(script).startswith(inputs + os.sep):
        raise Failure("not_turn_folder")
    outputs, unsafe = os.path.join(turn, "outputs"), "outputs_unavailable"
    return _open_private(outputs, _FOLDER_FLAGS, stat.S_ISDIR, unsafe, unsafe)[0]


def check_outputs(folder, name, size):
    try:
        names = os.listdir(folder)
        infos = [os.stat(entry, dir_fd=folder, follow_symlinks=False) for entry in names]
    except OSError:
        raise Failure("outputs_unavailable") from None
    if name in names:
        raise Failure("output_exists")
    if len(names) >= MAX_OUTPUT_FILES or any(not stat.S_ISREG(i.st_mode) for i in infos):
        raise Failure("outputs_unavailable")
    if sum(info.st_size for info in infos) + size > MAX_OUTPUT_BYTES:
        raise Failure("outputs_unavailable")


def write_output(folder, name, content):
    check_outputs(folder, name, len(content))
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    try:
        handle = os.open(name, flags, 0o600, dir_fd=folder)
    except FileExistsError:
        raise Failure("output_exists") from None
    except OSError:
        raise Failure("outputs_unavailable") from None
    complete = False
    try:
        if os.write(handle, content) != len(content):
            raise OSError("short write")
        os.fsync(handle)
        complete = True
    except OSError:
        raise Failure("outputs_unavailable") from None
    finally:
        os.close(handle)
        if not complete:
            with contextlib.suppress(OSError):
                os.unlink(name, dir_fd=folder)


def artifact_name(key, node, version, scale):
    """An ASCII name without the file key: the node id plus 12 hex of a digest."""
    stem = node.replace(":", "-").replace(";", "_")[:48]
    source = json.dumps([key, node, version], separators=(",", ":")).encode("ascii")
    return f"figma-{stem}-{hashlib.sha256(source).hexdigest()[:12]}-{scale}x.png"


# Commands. Each returns (data, coverage, list keys whose rows may be dropped).
def _projected(function, *arguments):
    try:
        return function(*arguments)
    except (ValueError, TypeError, AttributeError):
        raise Failure("bad_response") from None


def command_check(ctx, options):
    in_turn = False
    with contextlib.suppress(Failure):
        os.close(open_outputs(ctx.cwd, ctx.script))
        in_turn = True
    authorities = 0
    with contextlib.suppress(ssl.SSLError, OSError, ValueError):
        authorities = ssl.create_default_context().cert_store_stats().get("x509_ca", 0)
    data = {
        "python": ".".join(str(part) for part in sys.version_info[:3]),
        "isolated": sys.flags.isolated == 1,
        "no_site": sys.flags.no_site == 1,
        "dont_write_bytecode": sys.dont_write_bytecode is True,
        "utf8_mode": sys.flags.utf8_mode == 1,
        "ca_certificates": authorities,
        "token": "ok",
        "turn_folder": in_turn,
    }
    try:
        load_token(ctx.home)
    except Failure as failure:
        data["token"] = failure.code[len("token_") :]
        raise Failure(failure.code, data=data) from None
    return data, None, ()


def command_whoami(ctx, options):
    ctx.token = load_token(ctx.home)
    raw = api_request(ctx, "me", "/v1/me")
    user = {"id": _projected(_identifier, raw.get("id")), "handle": bounded(raw.get("handle"), 200)}
    return {"user": user}, None, ()


def command_meta(ctx, options):
    reference = options["reference"]
    ctx.token = load_token(ctx.home)
    raw = api_request(ctx, "meta", f"/v1/files/{reference['key']}/meta")
    return dict(reference, **_projected(project_meta, raw)), None, ()


def command_tree(ctx, options):
    key, version = options["file"], options["version"]
    ctx.token = load_token(ctx.home)
    params = {"depth": "2", "version": version, "branch_data": "true"}
    raw = api_request(ctx, "file", "/v1/files/" + key, params)
    if raw.get("version") != version:
        raise Failure("version_mismatch")
    rows, capped = _projected(flatten, raw.get("document"))
    data = {"file": key, "version": version, "rows": compact(rows)}
    data.update(_projected(library, raw))
    branches = raw.get("branches") if isinstance(raw.get("branches"), list) else []
    branches = [item for item in branches[:MAX_BRANCHES] if isinstance(item, dict)]
    data["branches"] = [
        {"key": _projected(_identifier, item["key"]), "name": bounded(item.get("name"), 300)}
        for item in branches
        if item.get("key")
    ]
    data["capped"] = capped
    cap = "; node cap reached" if capped else ""
    coverage = f"{len(rows)} nodes observed; depth-2 file structure only{cap}; not a complete file"
    return data, coverage, ("styles", "component_sets", "components", "rows", "branches")


def command_node(ctx, options):
    key, version, node = options["file"], options["version"], options["node"]
    ctx.token = load_token(ctx.home)
    params = {"ids": node, "version": version, "depth": "2"}
    raw = api_request(ctx, "nodes", f"/v1/files/{key}/nodes", params)
    if raw.get("version") != version:
        raise Failure("version_mismatch")
    item = _mapping(_mapping(raw.get("nodes")).get(node))
    if _mapping(item.get("document")).get("id") != node:
        raise Failure("node_unavailable")
    rows, capped = _projected(flatten, item["document"])
    selected = {k: v for k, v in rows[0].items() if k not in ("parent", "depth")}
    data = {"file": key, "version": version, "node": selected, "rows": compact(rows[1:])}
    data["capped"] = capped
    cap = "; node cap reached" if capped else ""
    return data, f"selected node plus a depth-2 subtree{cap}; not all descendants", ("rows",)


def command_versions(ctx, options):
    key = options["file"]
    params = {"page_size": options.get("page-size", DEFAULT_PAGE_SIZE)}
    params.update((cursor, options[cursor]) for cursor in ("before", "after") if cursor in options)
    ctx.token = load_token(ctx.home)
    path = f"/v1/files/{key}/versions"
    raw = api_request(ctx, "versions", path, params)
    values = raw.get("versions")
    if not isinstance(values, list) or len(values) > MAX_VERSIONS:
        raise Failure("bad_response")
    rows = [_projected(project_version, value) for value in values if isinstance(value, dict)]
    following, status = continuation(raw.get("pagination"), path)
    data = {"file": key, "versions": rows, "next": following, "next_status": status}
    more = "; more pages exist" if following else ""
    coverage = f"{len(rows)} versions on this page{more}; not every edit is its own entry"
    return data, coverage, ("versions",)


def command_comments(ctx, options):
    key = options["file"]
    ctx.token = load_token(ctx.home)
    raw = api_request(ctx, "comments", f"/v1/files/{key}/comments")
    values = raw.get("comments")
    if not isinstance(values, list):
        raise Failure("bad_response")
    rows = [_projected(project_comment, value, key) for value in values[:MAX_COMMENTS]]
    capped = len(values) > MAX_COMMENTS
    scope = "cap reached, more may exist" if capped else "complete returned collection"
    coverage = f"{len(rows)} comments loaded; {scope}; current discussion, not version-specific"
    return {"file": key, "comments": rows, "capped": capped}, coverage, ("comments",)


def command_render(ctx, options):
    key, version, node, scale = (options[name] for name in ("file", "version", "node", "scale"))
    name = artifact_name(key, node, version, scale)
    folder = open_outputs(ctx.cwd, ctx.script)
    try:
        check_outputs(folder, name, 0)
        ctx.token = load_token(ctx.home)
        meta_path = f"/v1/files/{key}/meta"
        _projected(project_meta, api_request(ctx, "meta", meta_path))
        params = dict(ids=node, version=version, format="png", scale=scale, svg_outline_text="true")
        raw = api_request(ctx, "images", "/v1/images/" + key, params)
        images = raw.get("images")
        if raw.get("err") or not isinstance(images, dict) or not images.get(node):
            raise Failure("render_failed")
        content = download_render(ctx, images[node])
        width, height = inspect_png(content)
        # Access is checked again before the bytes are kept; a failure discards them.
        _projected(project_meta, api_request(ctx, "meta", meta_path))
        write_output(folder, name, content)
    finally:
        os.close(folder)
    data = {"file": key, "node": node, "version": version, "scale": int(scale)}
    data.update(width=width, height=height, bytes=len(content), artifact=name)
    data["sha256"] = hashlib.sha256(content).hexdigest()
    return {"render": data}, None, ()


HANDLERS = {name: globals()["command_" + name] for name in COMMANDS}

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], prefix=sealed_prefix()))
