"""Transport of the Branespace higgsfield skill: the API exchange with explicit phases and the
reflection check of every reply, and the download of outputs with URL rules, explicit
public-address checks, the system's address order with a fallback after a connect failure, and
a socket pinned to the checked address while TLS verifies the host name.

hf_rest.py loads this module by its explicit path after its self-check. It is the only code of
the skill that resolves names or connects. API requests go only to api.higgsfield.ai on the four
routes of ROUTES; anything else is a programming error, refused before any connection. No proxy,
no cookie, no retry; an API reply is never redirected. Standard library only, Python 3.9 or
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

VERSION, API_HOST = "0.1.0", "api.higgsfield.ai"
API_ORIGIN, USER_AGENT = "https://" + API_HOST, "branespace-skill-higgsfield/" + VERSION
JSON_TYPE, MAX_REQUESTS, MAX_RESPONSE, MAX_ERROR_BODY = "application/json", 17, 1048576, 16384
SOCKET_TIMEOUT, CONNECT_TIMEOUT, MIN_SECONDS, READ_CHUNK = 15, 5, 15, 65536
MAX_URL, MAX_REDIRECTS, REDIRECT_DRAIN, MAX_ANSWERS, MAX_CONNECT_ADDRESSES = 16384, 3, 65536, 32, 4
MAX_IMAGE_BYTES, MAX_VIDEO_BYTES, SNIFF = 25165824, 83886080, 32
REDIRECTS = (301, 302, 303, 307, 308)
ACCEPT_MEDIA = "image/jpeg,image/png,image/webp,video/mp4,video/quicktime,application/octet-stream"
# The only API targets: E estimate, G generation, S status read, C cancel.
ROUTES = {"E": ("POST", "/estimate/"), "G": ("POST", "/"), "S": ("GET", "/requests/")}
ROUTES["C"] = ("POST", "/requests/")
_UUID = re.compile("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_UUID4 = re.compile("[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
_DIGITS = re.compile("[0-9]{1,16}")
_HOST = re.compile(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
V4_DENY = ("0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16")
V4_DENY += ("172.16.0.0/12", "192.0.0.0/24", "192.0.2.0/24", "192.88.99.0/24", "192.168.0.0/16")
V4_DENY += ("198.18.0.0/15", "198.51.100.0/24", "203.0.113.0/24", "224.0.0.0/4", "240.0.0.0/4")
V6_DENY = ("64:ff9b::/96", "64:ff9b:1::/48", "2001::/23", "2001:db8::/32", "2002::/16")
V6_DENY += ("3fff::/20", "3ffe::/16")
_V4 = tuple(ipaddress.ip_network(network) for network in V4_DENY)
_V6 = tuple(ipaddress.ip_network(network) for network in V6_DENY)
_V6_ALLOW = ipaddress.ip_network("2000::/3")
Reply = collections.namedtuple("Reply", "status headers body correlation reflected")


class RouteRefused(Exception):
    """A request outside the route table: a programming error, raised before any connection."""


class Fault(Exception):
    """A transport failure with a fixed code; sent is False when the request provably never left
    (tls tells a TLS failure from a TCP one), None when the outcome is open."""

    def __init__(self, code, sent=None, status=None, tls=False, reflected=None):
        super().__init__(code)
        self.code, self.sent, self.status, self.tls, self.reflected = (
            code,
            sent,
            status,
            tls,
            reflected,
        )


class Refused(Exception):
    """A download refusal or failure; it carries at most a host name and an HTTP status."""

    def __init__(self, code, host=None, status=None):
        super().__init__(code)
        self.code, self.host, self.status = code, host, status


class ConnectFailed(Exception):
    """The TCP connection to one checked address failed: the next address may be tried."""


def tls_context():
    """Verified TLS 1.2 or later, the system's trust store, never a variable's."""
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def tls_report():
    """check's view: the TLS library, the minimum version and the count of CA certificates."""
    context, count = tls_context(), 0
    with contextlib.suppress(ssl.SSLError, OSError, ValueError):
        count = context.cert_store_stats().get("x509_ca", 0)
    return {
        "ssl_library": ssl.OPENSSL_VERSION[:80],
        "tls_minimum": context.minimum_version.name,
        "ca_certificates": count,
    }


def open_connection(host, timeout):
    """http.client reads no proxy variable, follows no redirect and keeps no cookie."""
    return http.client.HTTPSConnection(host, 443, timeout=timeout, context=tls_context())


def _target(name, route, request_id, body, idempotency, routes):
    """(method, path, endpoint) of one route of the table; RouteRefused for anything else."""
    method, prefix = ROUTES.get(name, (None, None))
    if name in ("E", "G") and route in routes and isinstance(body, bytes):
        path = prefix + route
        good = (name == "G") == (idempotency is not None)
        good = good and (idempotency is None or _UUID4.fullmatch(idempotency) is not None)
        return (method, path, method + " " + path) if good else None
    good = isinstance(request_id, str) and _UUID.fullmatch(request_id) is not None
    if name in ("S", "C") and good and body is None and idempotency is None:
        tail = "/status" if name == "S" else "/cancel"
        return method, prefix + request_id + tail, method + " /requests/{id}" + tail
    return None


def _headers(name, authorization, body, idempotency):
    headers = {"Authorization": authorization, "Accept": JSON_TYPE, "Accept-Encoding": "identity"}
    headers["User-Agent"] = USER_AGENT
    if body is not None:
        headers["Content-Type"] = JSON_TYPE
    if idempotency is not None:
        headers["Idempotency-Key"] = idempotency
    if name == "C":
        headers["Content-Length"] = "0"
    return headers


def _body(ctx, response, head, limit, strict):
    """(bytes read, fault code or None): a strict body is refused for a bad encoding or length,
    a read failure or more than limit bytes; any other body is read up to limit and kept."""
    encodings, lengths = head.get("content-encoding", []), head.get("content-length", [])
    bad = any(value.strip().lower() != "identity" for value in encodings) or len(lengths) > 1
    bad = bad or bool(lengths and not _DIGITS.fullmatch(lengths[0].strip()))
    if strict and (bad or (lengths and int(lengths[0].strip()) > limit)):
        return b"", "bad_response"
    chunks, size = [], 0
    while True:
        if ctx.clock() > ctx.deadline:
            return b"".join(chunks), ("deadline_exceeded" if strict else None)
        try:
            chunk = response.read1(READ_CHUNK)
        except (OSError, http.client.HTTPException, ValueError):
            return b"".join(chunks), ("network_error" if strict else None)
        if not chunk:
            return b"".join(chunks), None
        chunks.append(chunk)
        size += len(chunk)
        if size > limit:
            return b"".join(chunks)[: limit + 1], ("bad_response" if strict else None)


def exchange(ctx, key, name, route=None, request_id=None, body=None, idempotency=None,
             prompt=None, success=(200,)):  # fmt: skip
    """One request of the route table with the Authorization header built here, in memory, from
    key; every body and the raw X-Correlation-ID are searched for the key. Returns a Reply."""
    target = _target(name, route, request_id, body, idempotency, ctx.routes)
    authorization = ctx.model.header(*key)
    headers = _headers(name, authorization, body, idempotency)
    if target is None or not all(32 <= ord(c) <= 126 for v in headers.values() for c in v):
        raise RouteRefused(name)
    if len(ctx.calls) >= MAX_REQUESTS:
        raise RouteRefused("too many requests")
    remaining = ctx.deadline - ctx.clock()
    if remaining < MIN_SECONDS:
        raise Fault("deadline_exceeded", sent=False)
    method, path, endpoint = target
    call = {"endpoint": endpoint, "status": None, "prompt": prompt}
    ctx.calls.append(call)
    link = ctx.connection(API_HOST, min(SOCKET_TIMEOUT, remaining))
    try:
        try:
            link.connect()
        except ssl.SSLError:
            raise Fault("tls_failed", sent=False, tls=True) from None
        except (OSError, http.client.HTTPException, ValueError):
            raise Fault("network_error", sent=False) from None
        try:
            link.request(method, path, body=body, headers=headers)
            response = link.getresponse()
        except (OSError, http.client.HTTPException, ValueError):
            raise Fault("network_error", sent=None) from None
        status, head = response.status if type(response.status) is int else 0, {}
        for header, value in response.headers.items():
            head.setdefault(str(header).lower(), []).append(str(value))
        call["status"] = status or None
        good = status in success
        data, fault = _body(ctx, response, head, MAX_RESPONSE if good else MAX_ERROR_BODY, good)
        raw = head.get("x-correlation-id", [])
        found = ctx.model.reflected([data] + raw, ctx.secrets) or ctx.model.windowed(
            raw, ctx.secrets
        )
        correlation = None if found else ctx.model.correlation(raw)
        if fault is not None:
            raise Fault(
                fault,
                sent=True if fault == "bad_response" else None,
                status=status,
                reflected=found,
            )
        return Reply(status, head, data, correlation, found)
    finally:
        with contextlib.suppress(Exception):
            link.close()


# Downloads (8.4): credential-free GETs of a completed request's outputs.
def shown_host(host):
    """A host name only when it has a plain host shape, else None."""
    return host if isinstance(host, str) and _HOST.fullmatch(host) else None


def check_url(url):
    """(host, target) of one hop: https, a DNS host name, port 443, no user information, no
    fragment, a path; download_refused (with the host's shape only) before any connection."""
    host = None
    try:
        if not isinstance(url, str) or len(url) > MAX_URL:
            raise ValueError("address")
        if any(not 33 <= ord(character) <= 126 or character == "\\" for character in url):
            raise ValueError("address")
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname
        bad = parts.scheme != "https" or not host or parts.port not in (None, 443)
        if bad or parts.username is not None or parts.password is not None or parts.fragment:
            raise ValueError("address")
        host = host.encode("idna").decode("ascii").lower()
        if not _HOST.fullmatch(host) or not parts.path:
            raise ValueError("address")
    except (ValueError, UnicodeError):
        raise Refused("download_refused", shown_host(host)) from None
    return host, parts.path + ("?" + parts.query if parts.query else "")


def public(text):
    """A public address by explicit checks that hold on Python 3.9 and 3.14 alike."""
    address = ipaddress.ip_address(text)
    if address.version == 4:
        return address.is_global and not any(address in network for network in _V4)
    if (
        address.ipv4_mapped is not None
        or address.sixtofour is not None
        or address.teredo is not None
    ):
        return False
    if address not in _V6_ALLOW or any(address in network for network in _V6):
        return False
    if (int(address) & 0xFFFFFFFFFFFFFFFF) >> 32 & 0xFDFFFFFF == 0x00005EFE:  # ISATAP
        return False
    return address.is_global and not (address.is_multicast or address.is_reserved)


def addresses(host, resolver):
    """The checked addresses in getaddrinfo's order, duplicates removed, at most four; every one
    of 1 to 32 answers must be public, or the name is refused."""
    try:
        answers = resolver(host, 443, type=socket.SOCK_STREAM)
        if not answers or len(answers) > MAX_ANSWERS:
            raise ValueError("answers")
        found = []
        for answer in answers:
            text = answer[4][0]
            if not public(text):
                raise ValueError("an address that is not public")
            if text not in found:
                found.append(text)
    except (ValueError, OSError, UnicodeError, TypeError, IndexError):
        raise Refused("download_refused", host) from None
    return found[:MAX_CONNECT_ADDRESSES]


class PinnedHTTPS(http.client.HTTPSConnection):
    """Connect to the checked address while TLS 1.2 or later verifies the original host name."""

    def __init__(self, host, address, connect_timeout, timeout):
        super().__init__(host, 443, timeout=timeout, context=tls_context())
        self.checked_address, self.connect_timeout = address, connect_timeout

    def connect(self):
        try:
            raw = socket.create_connection((self.checked_address, 443), self.connect_timeout)
        except OSError:
            raise ConnectFailed() from None
        try:
            raw.settimeout(self.timeout)
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise

    def settimeout(self, seconds):
        if self.sock is not None:
            self.sock.settimeout(max(seconds, 0.001))


def _connect(host, found, left, connection):
    """The first checked address that accepts a TCP connection, then TLS; a TLS failure is never
    retried on another address."""
    for address in found:
        if left() < MIN_SECONDS:
            break
        link = connection(host, address, min(CONNECT_TIMEOUT, left()), min(SOCKET_TIMEOUT, left()))
        try:
            link.connect()
            return link
        except ConnectFailed:
            with contextlib.suppress(Exception):
                link.close()
            continue
        except ssl.SSLError:
            with contextlib.suppress(Exception):
                link.close()
            raise Refused("tls_failed", host) from None
        except (OSError, http.client.HTTPException, ValueError):
            with contextlib.suppress(Exception):
                link.close()
            raise Refused("download_failed", host) from None
    raise Refused("download_failed", host)


def _declared(head):
    kinds = head.get("content-type", [])
    if not kinds:
        return None
    return kinds[0].split(";", 1)[0].strip().lower() if len(kinds) == 1 else "multiple"


def fetch(url, kind, left, sink, sniff, resolver=None, connection=None, hops=None):
    """Download one output into sink, chunk by chunk, with sniff(first bytes, declared type)
    called once the first 32 bytes are in. At most MAX_REDIRECTS redirects, each hop checked as
    the first. Returns the byte count."""
    resolver, connection = resolver or socket.getaddrinfo, connection or PinnedHTTPS
    hops, cap = (
        [] if hops is None else hops,
        MAX_IMAGE_BYTES if kind == "image" else MAX_VIDEO_BYTES,
    )
    for _ in range(MAX_REDIRECTS + 1):
        host, target = check_url(url)
        if left() < MIN_SECONDS:
            raise Refused("deadline_exceeded")
        link = _connect(host, addresses(host, resolver), left, connection)
        hops.append([host, None])
        try:
            headers = {
                "Accept": ACCEPT_MEDIA,
                "Accept-Encoding": "identity",
                "User-Agent": USER_AGENT,
            }
            link.request("GET", target, headers=headers)
            response = link.getresponse()
            status = response.status if type(response.status) is int else None
            hops[-1][1] = status
            head = {}
            for header, value in response.headers.items():
                head.setdefault(str(header).lower(), []).append(str(value))
            if status not in REDIRECTS:
                if status != 200:
                    raise Refused("download_failed", host, status)
                return _media(link, response, head, host, cap, left, sink, sniff)
            response.read(REDIRECT_DRAIN)
            locations = head.get("location", [])
            if len(locations) != 1:
                raise Refused("download_failed", host, status)
            url = urllib.parse.urljoin(url, locations[0].strip())
        except ssl.SSLError:
            raise Refused("tls_failed", host) from None
        except (OSError, http.client.HTTPException, ValueError):
            raise Refused("download_failed", host) from None
        finally:
            with contextlib.suppress(Exception):
                link.close()
    raise Refused("download_failed", host)


def _media(link, response, head, host, cap, left, sink, sniff):
    """The final 200: identity encoding, no web page, a length within the cap, every byte read
    under the deadline, the first 32 sniffed."""
    encodings, lengths = head.get("content-encoding", []), head.get("content-length", [])
    if any(value.strip().lower() != "identity" for value in encodings):
        raise Refused("download_failed", host, 200)
    declared = _declared(head)
    if declared == "text/html":
        raise Refused("unexpected_content", host)
    if len(lengths) > 1 or (lengths and not _DIGITS.fullmatch(lengths[0].strip())):
        raise Refused("download_failed", host, 200)
    if lengths and int(lengths[0].strip()) > cap:
        raise Refused("download_too_large", host)
    total, head_bytes, sniffed = 0, b"", False
    while True:
        if left() <= 0:
            raise Refused("deadline_exceeded")
        link.settimeout(min(SOCKET_TIMEOUT, left()))
        chunk = response.read1(READ_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > cap:
            raise Refused("download_too_large", host)
        if not sniffed:
            head_bytes += chunk[: SNIFF - len(head_bytes)]
            if len(head_bytes) >= SNIFF:
                sniffed = _sniff(sniff, head_bytes, declared, host)
        sink(chunk)
    if not sniffed:
        _sniff(sniff, head_bytes, declared, host)
    if lengths and total != int(lengths[0].strip()):
        raise Refused("download_failed", host, 200)
    return total


def _sniff(sniff, head, declared, host):
    try:
        sniff(head, declared)
    except ValueError:
        raise Refused("unexpected_content", host) from None
    return True


if __name__ == "__main__":
    raise SystemExit(2)
