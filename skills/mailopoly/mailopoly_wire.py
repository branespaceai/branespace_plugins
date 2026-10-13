"""Transport and MCP client of the Branespace mailopoly skill: the public-address check, the
pinned TLS connection, explicit phases, the JSON and SSE readers, JSON-RPC, the session and the
token POST.

mailopoly_read.py loads this module by its explicit path after its self-check. It is the only
code of the skill that resolves names or connects to Mailopoly. Routes are data: a request outside
the caller's table is refused before any socket opens. One connection per request, to the first
checked address while TLS verifies the host name; no proxy, redirect, cookie, retry or sleep; the
socket timeout is set to the time left before every read. Standard library only, Python 3.9 or
later.
"""

import collections
import contextlib
import http.client
import ipaddress
import re
import socket
import ssl
import urllib.parse

VERSION, HOST = "0.1.0", "fastapi.prod.aws.mailopoly.com"
ORIGIN = "https://fastapi.prod.aws.mailopoly.com"
ENDPOINT = "https://fastapi.prod.aws.mailopoly.com/mcp-server/"
RESOURCE = "https://fastapi.prod.aws.mailopoly.com/mcp-server"
ISSUER = "https://fastapi.prod.aws.mailopoly.com"
AUTHORIZE = "https://fastapi.prod.aws.mailopoly.com/mcp/oauth/authorize"
TOKEN = "https://fastapi.prod.aws.mailopoly.com/mcp/oauth/token"
REGISTER = "https://fastapi.prod.aws.mailopoly.com/mcp/oauth/register"
REDIRECT = "http://127.0.0.1:41735/callback"
SCOPES, ALLOWED_SCOPES, EXCESS = "read write", ("read", "write"), ("send", "openid", "email")
USER_AGENT, CLIENT_INFO = (
    "branespace-skill-mailopoly/0.1.0",
    {"name": "branespace-skill-mailopoly", "version": "0.1.0"},
)
OFFERED, ACCEPTED = "2025-11-25", ("2025-11-25", "2025-06-18")
# The fixed routes on ORIGIN (7.1); each script admits only a subset.
ROUTES = {"M1": ("POST", "/mcp-server/"), "M2": ("DELETE", "/mcp-server/")}
ROUTES.update(T1=("POST", "/mcp/oauth/token"), T2=("POST", "/mcp/oauth/token"))
ROUTES.update(D1=("GET", "/.well-known/oauth-protected-resource/mcp-server"))
ROUTES.update(
    D2=("GET", "/.well-known/oauth-authorization-server"), R1=("POST", "/mcp/oauth/register")
)
CAP_SMALL, CAP_MEDIUM, CAP_PAGES, CAP_CALL, CAP_ERROR = 32768, 65536, 1048576, 4194304, 16384
MAX_BODY, READ_CHUNK, MAX_ANSWERS, MAX_PAGES, MAX_TOOLS = 16384, 65536, 32, 5, 128
MAX_CURSOR, MAX_SESSION_ID, MAX_EVENTS, MAX_INSTRUCTIONS = 4096, 4096, 512, 65536
SETUP_TIMEOUT, MIN_REQUEST, MIN_CALL, CALL_PHASE, CALL_MARGIN = 20, 15, 30, 60, 10
DELETE_LEFT, DELETE_TIMEOUT, MAX_SECRET, MAX_SCOPE = 8, 5, 16384, 1024
FORM, JSON_TYPE, EVENTS = (
    "application/x-www-form-urlencoded",
    "application/json",
    "text/event-stream",
)
DROPPED = ("notifications/progress", "notifications/message")
DROPPED += ("notifications/resources/list_changed", "notifications/prompts/list_changed")
CHANGED = "notifications/tools/list_changed"
OAUTH_ERRORS = ("invalid_grant", "invalid_client", "invalid_request", "unauthorized_client")
OAUTH_ERRORS += ("unsupported_grant_type", "invalid_scope")
_LENGTH, _DATE = re.compile("[0-9]{1,16}"), re.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}")
_V4 = (ipaddress.ip_network("192.88.99.0/24"), ipaddress.ip_network("100.64.0.0/10"))
_V6 = (ipaddress.ip_network("64:ff9b::/96"), ipaddress.ip_network("64:ff9b:1::/48"))
_GLOBAL_V6 = ipaddress.ip_network("2000::/3")
Reply = collections.namedtuple("Reply", "status headers body")


class Fault(Exception):
    """A failure with a fixed code; sent is False when the request provably never left."""

    def __init__(self, code, sent=None, **extra):
        super().__init__(code)
        self.code, self.sent, self.extra = code, sent, extra


def table(*names, calls=()):
    """A script's route table: the routes it may send, and the tool-call categories its M1 may
    carry."""
    return {"names": frozenset(names), "calls": tuple(calls)}


def public(text):
    """A public address, by checks that also hold on Python 3.9, where is_global alone admits
    some special ranges."""
    address = ipaddress.ip_address(text)
    flags = (address.is_multicast, address.is_reserved, address.is_private, address.is_loopback)
    if not address.is_global or any(flags) or address.is_link_local or address.is_unspecified:
        return False
    if address.version == 4:
        return not any(address in network for network in _V4)
    if (
        address.ipv4_mapped is not None
        or address.sixtofour is not None
        or address.teredo is not None
    ):
        return False
    return address in _GLOBAL_V6 and not any(address in network for network in _V6)


def resolve(resolver):
    """The first checked address in sorted order; every one of 1 to 32 answers must be public."""
    try:
        answers = resolver(HOST, 443, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError, ValueError):
        raise Fault("network_error", sent=False) from None
    try:
        if not answers or len(answers) > MAX_ANSWERS:
            raise ValueError("answers")
        addresses = sorted({answer[4][0] for answer in answers})
        if not all(public(address) for address in addresses):
            raise ValueError("an address that is not public")
    except (ValueError, TypeError, IndexError):
        raise Fault("address_refused", sent=False) from None
    return addresses[0]


class PinnedHTTPS(http.client.HTTPSConnection):
    """Connect to the checked address while TLS 1.2 or later verifies the host name; http.client
    reads no proxy, follows no redirect and keeps no cookie."""

    def __init__(self, host, timeout, address):
        context = ssl.create_default_context()
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        super().__init__(host, 443, timeout=timeout, context=context)
        self.checked_address, self.raw = address, None

    def connect(self):
        raw = socket.create_connection((self.checked_address, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise
        self.raw = self.sock

    def settimeout(self, seconds):
        if self.raw is not None:
            self.raw.settimeout(max(seconds, 0.001))


def _start(ctx, routes, name, body, headers, call=None, minimum=MIN_REQUEST, timeout=SETUP_TIMEOUT):
    """Check the route, budget, headers and time, then connect: name lookup, address check, TCP
    and TLS. A failure here proves that no request byte left."""
    if name not in routes["names"] or (call is not None and call not in routes["calls"]):
        raise Fault("request_refused", sent=False)
    if len(ctx.calls) >= ctx.max_requests or len(body or b"") > (
        MAX_BODY if name == "M1" else CAP_SMALL
    ):
        raise Fault("request_refused", sent=False)
    if not all(32 <= ord(c) <= 126 for value in headers.values() for c in value):
        raise Fault("request_refused", sent=False)
    left = ctx.deadline - ctx.clock()
    if left < minimum:
        raise Fault("deadline_exceeded", sent=False)
    entry = {"endpoint": " ".join(ROUTES[name]), "status": None}
    ctx.calls.append(entry)
    address = resolve(ctx.resolver or socket.getaddrinfo)
    link = (ctx.connection or PinnedHTTPS)(HOST, min(timeout, left), address=address)
    try:
        link.connect()
    except ssl.SSLError:
        _close(link)
        raise Fault("tls_failed", sent=False) from None
    except (OSError, http.client.HTTPException, ValueError):
        _close(link)
        raise Fault("network_error", sent=False) from None
    return link, entry


def _close(link):
    with contextlib.suppress(Exception):
        link.close()


def _send(ctx, link, name, body, headers, end, lost):
    """request() and getresponse(); a failure here may follow a sent request."""
    method, path = ROUTES[name]
    try:
        link.settimeout(
            min(SETUP_TIMEOUT, end - ctx.clock()) if lost == "network_error" else end - ctx.clock()
        )
        link.request(method, path, body=body, headers=headers)
        link.settimeout(
            min(SETUP_TIMEOUT, end - ctx.clock()) if lost == "network_error" else end - ctx.clock()
        )
        response = link.getresponse()
    except (OSError, http.client.HTTPException, ValueError):
        raise Fault(lost, sent=None) from None
    head = {}
    for key, value in response.headers.items():
        head.setdefault(str(key).lower(), []).append(str(value))
    return response, (response.status if type(response.status) is int else 0), head


def _chunks(ctx, link, response, cap, end, lost):
    """The body in chunks of at most 64 KiB; before every read the socket timeout is the time
    left; more than cap bytes is bad_reply."""
    total = 0
    while True:
        left = end - ctx.clock()
        if left <= 0:
            raise Fault("deadline_exceeded" if lost == "network_error" else lost, sent=None)
        link.settimeout(min(SETUP_TIMEOUT, left) if lost == "network_error" else left)
        try:
            chunk = response.read1(READ_CHUNK)
        except (OSError, http.client.HTTPException, ValueError):
            raise Fault(lost, sent=None) from None
        if not chunk:
            return
        total += len(chunk)
        if total > cap:
            raise Fault("bad_reply", sent=True)
        yield chunk


def _body_head(head, cap):
    """identity encoding, at most one Content-Length, of digits, within the cap."""
    encodings, lengths = head.get("content-encoding", []), head.get("content-length", [])
    bad = any(value.strip().lower() != "identity" for value in encodings) or len(lengths) > 1
    bad = bad or (lengths and not _LENGTH.fullmatch(lengths[0].strip()))
    if bad or (lengths and int(lengths[0]) > cap):
        raise Fault("bad_reply", sent=True)


def media_type(head):
    kinds = head.get("content-type", [])
    if len(kinds) != 1:
        return None
    return kinds[0].split(";", 1)[0].strip().lower()


def drain(ctx, link, response, end, keep, lost):
    """Read an error or notification body of at most 16 KiB and keep it only for the reflection
    check; a failure here changes nothing."""
    data = []
    with contextlib.suppress(Fault):
        for chunk in _chunks(ctx, link, response, CAP_ERROR, end, lost):
            data.append(chunk)
    keep.append(b"".join(data))
    return b"".join(data)


def classify(message, want):
    """answer, changed or drop for one JSON-RPC message; a server request, any other
    notification or a foreign ID is protocol_error. No server request is ever answered."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        raise Fault("protocol_error", sent=True)
    if "method" in message:
        if "id" in message:
            raise Fault("protocol_error", sent=True)
        if message["method"] == CHANGED:
            return "changed"
        if message["method"] in DROPPED:
            return "drop"
        raise Fault("protocol_error", sent=True)
    ident = message.get("id")
    if type(ident) is not int or ident != want or ("result" in message) == ("error" in message):
        raise Fault("protocol_error", sent=True)
    return "answer"


def _parse(ctx, payload):
    try:
        message = ctx.model.strict_json(payload)
    except (ValueError, UnicodeError):
        raise Fault("bad_reply", sent=True) from None
    if not isinstance(message, dict):
        raise Fault("bad_reply", sent=True)
    return message


def events(ctx, chunks, want, keep):
    """The answer with id want from a bounded event stream, and whether a tool-list change was
    announced. Lines end at LF, CR LF or CR; a line, an event's data and the stream may each be as
    long as the reply's cap; a stream that ends first is lost."""
    line, data, held, first, count, changed = bytearray(), [], False, True, 0, False
    whole = bytearray()  # the reply as received, one blob for the reflection check (7.12)
    keep.append(whole)
    for chunk in chunks:
        whole += chunk
        if held and chunk[:1] == b"\n":
            chunk = chunk[1:]
        held = chunk.endswith(b"\r")
        for piece in chunk.splitlines(keepends=True):
            ended = piece.endswith((b"\n", b"\r"))
            line += piece[:-2] if piece.endswith(b"\r\n") else piece[:-1] if ended else piece
            if not ended:
                continue
            try:
                text = bytes(line).decode("utf-8")
            except UnicodeError:
                raise Fault("bad_reply", sent=True) from None
            line.clear()
            text, first = (text[1:] if first and text.startswith("\ufeff") else text), False
            if text:
                field, _, value = text.partition(":")
                value = value[1:] if value.startswith(" ") else value
                if field == "data":
                    data.append(value)
                elif field == "event" and value not in ("", "message"):
                    raise Fault("bad_reply", sent=True)
                continue
            joined, data = "\n".join(data), []
            if not joined:  # no data, or one empty data field (a priming event): nothing (WHATWG)
                continue
            count += 1
            if count > MAX_EVENTS:
                raise Fault("bad_reply", sent=True)
            message = _parse(ctx, joined)
            kind = classify(message, want)
            if kind == "answer":
                return message, changed
            changed = changed or kind == "changed"
    raise Fault("reply_lost", sent=None)


class Session:
    """One MCP session of one command: initialize, initialized, every tools/list page, at most
    one tools/call, then DELETE when a session ID was assigned."""

    def __init__(self, ctx, routes, token, cached):
        self.ctx, self.routes, self.token, self.cached = ctx, routes, token, cached
        self.session_id = self.version = self.server = None
        self.next_id, self.raw, self.changed, self.closed = 1, [], False, "skipped"
        self.capabilities, self.instructions = [], 0

    def headers(self):
        head = {"Authorization": "Bearer " + self.token, "Content-Type": JSON_TYPE}
        head.update(
            {
                "Accept": JSON_TYPE + ", " + EVENTS,
                "Accept-Encoding": "identity",
                "User-Agent": USER_AGENT,
            }
        )
        if self.session_id is not None:
            head["Mcp-Session-Id"] = self.session_id
        if self.version is not None:
            head["MCP-Protocol-Version"] = self.version
        return head

    def post(self, message, rpc, cap, call=None):
        """One M1 request: (status, headers, answer or None). A tools/call has its own phase of at
        most 60 seconds, ending 10 seconds before the deadline."""
        ctx = self.ctx
        body = ctx.model.canonical(message).encode("ascii")
        link, entry = _start(ctx, self.routes, "M1", body, self.headers(), call)
        entry["rpc"] = rpc
        lost = "network_error" if call is None else "reply_lost"
        end = (
            ctx.deadline
            if call is None
            else min(ctx.clock() + CALL_PHASE, ctx.deadline - CALL_MARGIN)
        )
        try:
            response, status, head = _send(ctx, link, "M1", body, self.headers(), end, lost)
            entry["status"] = status
            if status != 200:
                drain(ctx, link, response, end, self.raw, lost)
                return status, head, None
            if "id" not in message:
                drain(ctx, link, response, end, self.raw, lost)
                return status, head, None
            _body_head(head, cap)
            kind, chunks = media_type(head), _chunks(ctx, link, response, cap, end, lost)
            if kind == JSON_TYPE:
                raw = b"".join(chunks)
                self.raw.append(raw)
                answer = _parse(ctx, raw)
                if classify(answer, message["id"]) != "answer":  # a JSON body is one response
                    raise Fault("protocol_error", sent=True)
            elif kind == EVENTS:
                answer, changed = events(ctx, chunks, message["id"], self.raw)
                self.changed = self.changed or changed
            else:
                raise Fault("bad_reply", sent=True)
            return status, head, answer
        finally:
            _close(link)

    def failure(self, status, head, initialize=False):
        ctx = self.ctx
        code, extra = ctx.model.status_failure(
            status, self.session_id is not None, initialize and self.cached, head
        )
        if code == "rate_limited":
            seconds = ctx.model.retry_after(head, ctx.wall())
            extra.update({"retry_after_seconds": seconds} if seconds is not None else {})
        return Fault(code, sent=True, **extra)

    def next(self):
        self.next_id += 1
        return self.next_id

    def initialize(self):
        params = {"capabilities": {}, "clientInfo": CLIENT_INFO, "protocolVersion": OFFERED}
        message = {"id": 1, "jsonrpc": "2.0", "method": "initialize", "params": params}
        status, head, answer = self.post(message, "initialize", CAP_MEDIUM)
        if status != 200:
            raise self.failure(status, head, initialize=True)
        values = head.get("mcp-session-id", [])
        good = len(values) == 1 and 1 <= len(values[0]) <= MAX_SESSION_ID
        if values and not (good and all(0x21 <= ord(c) <= 0x7E for c in values[0])):
            raise Fault("protocol_error", sent=True)
        if values:
            self.session_id = values[0]
            self.ctx.secrets.append(("session_id", values[0]))
        if "error" in answer:
            raise _initialize_error(answer["error"])
        result = answer["result"]
        version = result.get("protocolVersion") if isinstance(result, dict) else None
        if not isinstance(result, dict) or version not in ACCEPTED:
            shown = version if isinstance(version, str) and _DATE.fullmatch(version) else None
            raise Fault("protocol_unsupported", sent=True, version=shown)
        capabilities, server = result.get("capabilities"), result.get("serverInfo")
        good = isinstance(capabilities, dict) and isinstance(capabilities.get("tools"), dict)
        good = good and isinstance(server, dict) and isinstance(server.get("name"), str)
        good = good and isinstance(server.get("version"), str) and len(server["name"]) <= 256
        instructions = result.get("instructions", "")
        good = good and len(server["version"]) <= 64 and isinstance(instructions, str)
        if not good or len(instructions) > MAX_INSTRUCTIONS:
            raise Fault("protocol_error", sent=True)
        self.version, self.server, self.instructions = (
            version,
            (server["name"], server["version"]),
            len(instructions),
        )
        self.capabilities = sorted(capabilities)
        message = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        status, head, _ = self.post(message, "notifications/initialized", CAP_ERROR)
        if status not in (202, 204):
            raise self.failure(status, head)

    def list_tools(self):
        """Every tools/list page: at most 5 pages, 128 tools and 1 MiB; cursors never repeat.
        Returns (raw tool elements, pages)."""
        tools, cursors, cursor, used = [], set(), None, 0
        for page in range(1, MAX_PAGES + 1):
            ident, before = self.next(), sum(map(len, self.raw))
            message = {"id": ident, "jsonrpc": "2.0", "method": "tools/list", "params": {}}
            message["params"].update({"cursor": cursor} if cursor is not None else {})
            status, head, answer = self.post(message, "tools/list", CAP_PAGES)
            if status != 200:
                raise self.failure(status, head)
            if "error" in answer:
                code = answer["error"].get("code") if isinstance(answer["error"], dict) else None
                raise Fault(
                    "protocol_error", sent=True, rpc_code=code if type(code) is int else None
                )
            result, used = answer["result"], used + sum(map(len, self.raw)) - before
            if (
                not isinstance(result, dict)
                or not isinstance(result.get("tools"), list)
                or used > CAP_PAGES
            ):
                raise Fault("catalog_invalid", sent=True)
            tools += result["tools"]
            cursor = result.get("nextCursor")
            if len(tools) > MAX_TOOLS:
                raise Fault("catalog_invalid", sent=True)
            if cursor is None:
                break
            good = (
                isinstance(cursor, str) and 1 <= len(cursor) <= MAX_CURSOR and cursor not in cursors
            )
            if not good or page == MAX_PAGES or not all(33 <= ord(c) <= 126 for c in cursor):
                raise Fault("catalog_invalid", sent=True)
            cursors.add(cursor)
        names = [
            tool["name"]
            for tool in tools
            if isinstance(tool, dict) and isinstance(tool.get("name"), str)
        ]
        if len(names) != len(set(names)):
            raise Fault("catalog_invalid", sent=True)
        if self.changed:
            raise Fault("catalog_changed", sent=True)
        return tools, page

    def call(self, category, name, arguments):
        """The one tools/call: (status, headers, answer or None). A failure before connect() is
        sent=False; any later one may follow a sent request."""
        if self.changed:
            raise Fault("catalog_changed", sent=False)
        if self.ctx.deadline - self.ctx.clock() < MIN_CALL:
            raise Fault("deadline_exceeded", sent=False)
        ident = self.next()
        params = {"arguments": arguments, "name": name}
        message = {"id": ident, "jsonrpc": "2.0", "method": "tools/call", "params": params}
        return self.post(message, "tools/call", CAP_CALL, call=category)

    def delete(self):
        """End the session: yes, not_supported, gone, failed, or skipped without a session ID or
        with less than 8 seconds left. It never changes the command's result."""
        ctx = self.ctx
        if self.session_id is None or self.closed != "skipped":
            return self.closed
        if ctx.deadline - ctx.clock() < DELETE_LEFT or len(ctx.calls) >= ctx.max_requests:
            return self.closed
        headers = dict(self.headers(), **{"MCP-Protocol-Version": self.version or OFFERED})
        try:
            link, entry = _start(
                ctx, self.routes, "M2", None, headers, minimum=DELETE_LEFT, timeout=DELETE_TIMEOUT
            )
        except Fault:
            self.closed = "failed"
            return self.closed
        try:
            end = min(ctx.clock() + DELETE_TIMEOUT, ctx.deadline)
            response, status, _ = _send(ctx, link, "M2", None, headers, end, "network_error")
            entry["status"] = status
            drain(ctx, link, response, end, [], "network_error")
            self.closed = (
                "yes"
                if 200 <= status < 300
                else {405: "not_supported", 404: "gone"}.get(status, "failed")
            )
        except Fault:
            self.closed = "failed"
        finally:
            _close(link)
        return self.closed


def _initialize_error(error):
    """protocol_unsupported when the error's data names supported versions, else protocol_error;
    only the integer code is kept."""
    code = error.get("code") if isinstance(error, dict) else None
    data = error.get("data") if isinstance(error, dict) else None
    named = isinstance(data, dict) and isinstance(data.get("supported"), list)
    extra = {"rpc_code": code if type(code) is int else None}
    return (
        Fault("protocol_unsupported", sent=True, version=None)
        if named
        else Fault("protocol_error", sent=True, **extra)
    )


def exchange(ctx, routes, name, body, headers, cap, grant=None):
    """One request of a T, D or R route: a 200 body within the cap, any other body within 16
    KiB, kept for its error field only."""
    link, entry = _start(ctx, routes, name, body, headers)
    if grant is not None:
        entry["grant"] = grant
    try:
        response, status, head = _send(
            ctx, link, name, body, headers, ctx.deadline, "network_error"
        )
        entry["status"] = status
        if status != 200 and not (name == "R1" and status == 201):
            return Reply(
                status, head, drain(ctx, link, response, ctx.deadline, [], "network_error")
            )
        _body_head(head, cap)
        return Reply(
            status, head, b"".join(_chunks(ctx, link, response, cap, ctx.deadline, "network_error"))
        )
    finally:
        _close(link)


def get_json(ctx, routes, name, cap):
    headers = {"Accept": JSON_TYPE, "Accept-Encoding": "identity", "User-Agent": USER_AGENT}
    return exchange(ctx, routes, name, None, headers, cap)


def token_post(ctx, routes, name, form):
    """T1 or T2: a form body in the given order, no Authorization header (a public client)."""
    headers = {
        "Content-Type": FORM,
        "Accept": JSON_TYPE,
        "Accept-Encoding": "identity",
        "User-Agent": USER_AGENT,
    }
    body = urllib.parse.urlencode(form).encode("ascii")
    return exchange(ctx, routes, name, body, headers, CAP_SMALL, grant=dict(form)["grant_type"])


def reply_object(ctx, reply):
    """The strict JSON object of a 200 or 201 application/json reply; else bad_reply."""
    if media_type(reply.headers) != JSON_TYPE:
        raise Fault("bad_reply", sent=True)
    return _parse(ctx, reply.body)


def oauth_error(ctx, reply, allowed=OAUTH_ERRORS):
    """The OAuth error name of an error reply, only when it is one of the fixed list."""
    try:
        value = ctx.model.strict_json(reply.body)
    except (ValueError, UnicodeError):
        return None
    error = value.get("error") if isinstance(value, dict) else None
    return error if error in allowed else None


def _secret(value):
    return (
        isinstance(value, str)
        and 1 <= len(value) <= MAX_SECRET
        and all(33 <= ord(c) <= 126 for c in value)
    )


def token_reply(ctx, reply, exchange_code):
    """The checked token reply (4.7): bearer; an access token; expires_in absent or 1 to 86,400;
    a refresh token, required in the exchange; scope absent, or within read and write."""
    value = reply_object(ctx, reply)
    kind, lifetime, refresh = (
        value.get("token_type"),
        value.get("expires_in"),
        value.get("refresh_token"),
    )
    good = isinstance(kind, str) and kind.lower() == "bearer" and _secret(value.get("access_token"))
    good = good and (lifetime is None or (type(lifetime) is int and 1 <= lifetime <= 86400))
    good = good and ("expires_in" not in value or lifetime is not None)
    good = (
        good
        and (refresh is None or _secret(refresh))
        and ("refresh_token" not in value or refresh is not None)
    )
    scope = value.get("scope")
    if not good or (scope is not None and not (isinstance(scope, str) and len(scope) <= MAX_SCOPE)):
        raise Fault("bad_reply", sent=True)
    if exchange_code and refresh is None:
        raise Fault("signin_refused", sent=True)
    scopes = None
    if scope is not None:
        parts = scope.split(" ") if scope else []
        if any(not part for part in parts):
            raise Fault("bad_reply", sent=True)
        excess = [part for part in parts if part not in ALLOWED_SCOPES]
        if excess:
            named = sorted({part if part in EXCESS else "other" for part in excess})
            raise Fault("scope_excess", sent=True, scopes=named)
        scopes = sorted(set(parts))
    return {
        "access_token": value["access_token"],
        "expires_in": lifetime,
        "refresh_token": refresh,
        "scopes": scopes,
    }
