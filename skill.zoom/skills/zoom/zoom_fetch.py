"""Transcript downloader of the Branespace zoom skill, used only by transcript.

zoom_rest.py loads this module by its explicit path, only for transcript. transcript_file checks
the file's fresh metadata; fetch then gets its bytes with the command's access token. The first
request goes only to a single-label *.zoom.us host with a /rec/ path; a redirect is followed only
to the same host, a cluster web host <2 letters><2 digits>web.zoom.us or a host of
REDIRECT_HOSTS, at most three times. Every other host is refused before any connection and named.
Every DNS answer must be public by explicit checks that hold on Python 3.9; the socket is pinned
to the checked address while TLS verifies the host name; no proxy, cookie or referer; at most
5 MiB. The Bearer token goes only to the hops that pass these rules. This is the only code of the
skill that resolves names or connects to a host other than zoom.us and api.zoom.us. Standard
library only, Python 3.9 or later.
"""

import contextlib
import http.client
import ipaddress
import re
import socket
import ssl
import urllib.parse

# Redirect targets besides the same host and the cluster web hosts. Inferred from thin evidence:
# the first live run is likely to name a refused host, which an owner decision then adds.
REDIRECT_HOSTS, VERSION = frozenset(("ssrweb.zoom.us",)), "0.2.0"
MAX_URL, MAX_FILE, MAX_ANSWERS, MAX_REQUESTS, MAX_DRAIN = 16384, 5 * 1024 * 1024, 32, 4, 65536
READ_CHUNK, TIMEOUT, MIN_SECONDS = 65536, 25, 20
REDIRECTS, SECRET_KEYS = (301, 302, 303, 307, 308), ("access_token", "zak", "token")
_FIRST = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.zoom\.us")
_CLUSTER = re.compile(r"[a-z]{2}[0-9]{2}web\.zoom\.us")
_HOST, _LENGTH = re.compile("[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?"), re.compile("[0-9]{1,16}")
_V4 = (ipaddress.ip_network("192.88.99.0/24"), ipaddress.ip_network("100.64.0.0/10"))
_V6 = (ipaddress.ip_network("64:ff9b::/96"), ipaddress.ip_network("64:ff9b:1::/48"))
_GLOBAL_V6 = ipaddress.ip_network("2000::/3")


class Refused(Exception):
    """A refusal or failure with a fixed code; it carries at most a host name and a status."""

    def __init__(self, code, host=None, status=None):
        super().__init__(code)
        self.code, self.host, self.status = code, host, status

    def extra(self):
        named = {"host": self.host} if self.code.startswith("download_") else {}
        failed = self.code == "download_failed" and self.status is not None
        return dict(named, http_status=self.status) if failed else named


def transcript_file(raw, identifier):
    """The one file with this ID in the fresh A6 reply, checked before any download: a completed
    VTT transcript with a download address, at most 5 MiB by its metadata. Returns the entry and
    its metadata size or None."""
    found = [item for item in raw.get("recording_files") or [] if isinstance(item, dict)]
    found = [item for item in found if item.get("id") == identifier]
    if len(found) != 1:
        raise Refused("file_not_found")
    entry, size = found[0], found[0].get("file_size")
    if entry.get("file_type") != "TRANSCRIPT" or entry.get("file_extension") != "VTT":
        raise Refused("file_not_transcript")
    if entry.get("status") != "completed":
        raise Refused("file_not_ready")
    if not isinstance(entry.get("download_url"), str) or not entry["download_url"]:
        raise Refused("file_unavailable")
    size = int(size) if type(size) is float and size.is_integer() else size
    if size is not None and (type(size) is not int or size < 0):
        raise Refused("bad_response")
    if size is not None and size > MAX_FILE:
        raise Refused("file_too_large")
    return entry, size


def shown(host):
    """A host name only when it has a plain host shape, else None."""
    return host if isinstance(host, str) and _HOST.fullmatch(host) else None


def allowed(host, previous):
    """Hop 0: one DNS label plus .zoom.us. A redirect: the same host, a cluster web host or one
    of REDIRECT_HOSTS."""
    if previous is None:
        return _FIRST.fullmatch(host) is not None
    return host == previous or _CLUSTER.fullmatch(host) is not None or host in REDIRECT_HOSTS


def check_url(url, previous):
    """Return (host, target) of an allowed hop, or raise Refused before any connection."""
    host = None
    try:
        if not isinstance(url, str) or len(url) > MAX_URL or "\\" in url:
            raise ValueError("address")
        if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url):
            raise ValueError("address")
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname
        bad = parts.scheme != "https" or not host or parts.port not in (None, 443)
        if bad or parts.username is not None or parts.password is not None or parts.fragment:
            raise ValueError("address")
        host = host.encode("idna").decode("ascii").lower()
        keys = {
            key.lower() for key, _ in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        }
        if keys & set(SECRET_KEYS) or (previous is None and not parts.path.startswith("/rec/")):
            raise ValueError("address")
    except (ValueError, UnicodeError):
        raise Refused("download_refused", shown(host)) from None
    if not allowed(host, previous):
        raise Refused("download_refused", shown(host))
    return host, (parts.path or "/") + ("?" + parts.query if parts.query else "")


def public(text):
    """A public address, by checks that also hold on Python 3.9, where is_global admits
    multicast, 6to4 and NAT64 addresses."""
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


def resolve(host, resolver):
    """The first checked address in sorted order; every answer must be public."""
    try:
        answers = resolver(host, 443, type=socket.SOCK_STREAM)
        if not answers or len(answers) > MAX_ANSWERS:
            raise ValueError("answers")
        addresses = sorted({answer[4][0] for answer in answers})
        if not all(public(address) for address in addresses):
            raise ValueError("an address that is not public")
    except (ValueError, OSError, UnicodeError, TypeError, IndexError):
        raise Refused("download_refused", host) from None
    return addresses[0]


class PinnedHTTPS(http.client.HTTPSConnection):
    """Connect to the checked address while TLS verifies the original host name."""

    def __init__(self, host, timeout, address):
        context = ssl.create_default_context()
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        super().__init__(host, 443, timeout=timeout, context=context)
        self.checked_address = address

    def connect(self):
        raw = socket.create_connection((self.checked_address, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def _body(response, host, remaining):
    """The final 200: identity encoding, no web page, at most 5 MiB and the stated length."""
    encodings = response.headers.get_all("Content-Encoding") or []
    if any(value.strip().lower() != "identity" for value in encodings):
        raise Refused("download_failed", host, 200)
    kinds = response.headers.get_all("Content-Type") or []
    if any(value.split(";", 1)[0].strip().lower() == "text/html" for value in kinds):
        raise Refused("download_html", host)
    lengths = response.headers.get_all("Content-Length") or []
    if len(lengths) > 1 or (lengths and not _LENGTH.fullmatch(lengths[0].strip())):
        raise Refused("download_failed", host, 200)
    if lengths and int(lengths[0].strip()) > MAX_FILE:
        raise Refused("file_too_large")
    chunks, total = [], 0
    while True:
        if remaining() <= 0:
            raise Refused("deadline_exceeded")
        chunk = response.read(READ_CHUNK)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_FILE:
            raise Refused("download_failed", host, 200)
        chunks.append(chunk)
    if lengths and total != int(lengths[0].strip()):
        raise Refused("download_failed", host, 200)
    return b"".join(chunks)


def fetch(url, token, agent, remaining, resolver=None, connection=None, hops=None):
    """The transcript's bytes; hops collects (host, status) of every request made."""
    resolver, connection = resolver or socket.getaddrinfo, connection or PinnedHTTPS
    hops, host = [] if hops is None else hops, None
    for _ in range(MAX_REQUESTS):
        host, target = check_url(url, host)
        if remaining() < MIN_SECONDS:
            raise Refused("deadline_exceeded")
        link = connection(host, min(TIMEOUT, remaining()), address=resolve(host, resolver))
        hops.append((host, None))
        try:
            link.connect()
            headers = {"Accept-Encoding": "identity", "User-Agent": agent}
            link.request("GET", target, headers=dict(headers, Authorization="Bearer " + token))
            response = link.getresponse()
            status = response.status if type(response.status) is int else None
            hops[-1] = (host, status)
            if status not in REDIRECTS:
                if status != 200:
                    raise Refused("download_failed", host, status)
                return _body(response, host, remaining)
            response.read(MAX_DRAIN)
            locations = response.headers.get_all("Location") or []
            if len(locations) != 1:
                raise Refused("download_failed", host, status)
            url = urllib.parse.urljoin(url, locations[0].strip())
        except ssl.SSLCertVerificationError:
            raise Refused("tls_failed") from None
        except (OSError, http.client.HTTPException, ValueError):
            raise Refused("download_failed", host) from None
        finally:
            with contextlib.suppress(Exception):
                link.close()
    raise Refused("download_failed", host)
