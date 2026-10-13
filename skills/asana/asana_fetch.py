"""Credential-free downloader of the Branespace asana skill, used only by attachment-text.

asana_rest.py loads this module by its explicit path, only for attachment-text, and hands it
nothing but the download address Asana returned, the User-Agent and the time left. It fetches
that address once: https on port 443, a host that is exactly one of DOWNLOAD_HOSTS, every DNS
answer public, the socket pinned to a checked address while TLS verifies the host name, no
redirect, no proxy, no cookie, at most 5 MiB. A port of the kick-start's download.py, made
fail-closed on hosts. Standard library only, Python 3.9 or later.
"""

import http.client
import ipaddress
import re
import socket
import ssl
import urllib.parse

# Exact download hosts. Empty in 0.1.0: Asana documents no real host, so every download is
# refused with the host's name until an owner decision adds exact hosts after a live check.
DOWNLOAD_HOSTS = frozenset()
MAX_URL, MAX_FILE, MAX_ANSWERS, READ_CHUNK, TIMEOUT = (16384, 5 * 1024 * 1024, 32, 65536, 25)
_HOST = re.compile(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?")
_LENGTH = re.compile("[0-9]{1,16}")


class Refused(Exception):
    """A refusal or failure with a fixed code; it carries at most a host name and a status."""

    def __init__(self, code, host=None, status=None):
        super().__init__(code)
        self.code, self.host, self.status = code, host, status

    def extra(self):
        """The error extras: the host for a refused or failed download, and a failure's status."""
        named = {"host": self.host} if self.code in ("download_refused", "download_failed") else {}
        failed = self.code == "download_failed" and self.status is not None
        return dict(named, http_status=self.status) if failed else named


def shown(host):
    """A host name only when it has a plain host shape, else None."""
    return host if isinstance(host, str) and _HOST.fullmatch(host) else None


def endpoint(url, hosts, resolver):
    """Return (host, address, target) for an allowed address, or raise Refused before any
    connection is made."""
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
        host = host.encode("idna").decode("ascii")
    except (ValueError, UnicodeError):
        raise Refused("download_refused", shown(host)) from None
    if host not in hosts:
        raise Refused("download_refused", shown(host))
    try:
        answers = resolver(host, 443, type=socket.SOCK_STREAM)
        if not answers or len(answers) > MAX_ANSWERS:
            raise ValueError("answers")
        addresses = sorted({answer[4][0] for answer in answers})
        if any(not ipaddress.ip_address(address).is_global for address in addresses):
            raise ValueError("a private address")
    except (ValueError, OSError, UnicodeError, TypeError, IndexError):
        raise Refused("download_refused", host) from None
    return (host, addresses[0], (parts.path or "/") + ("?" + parts.query if parts.query else ""))


class PinnedHTTPS(http.client.HTTPSConnection):
    """Connect to the checked address while TLS verifies the original host name."""

    def __init__(self, host, address, timeout):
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


def _location(response, url):
    """The host a redirect names, when it parses to a plain host shape; it is never followed."""
    try:
        target = urllib.parse.urljoin(url, response.getheader("Location") or "")
        return shown(urllib.parse.urlsplit(target).hostname)
    except ValueError:
        return None


def fetch(url, agent, remaining, hosts=DOWNLOAD_HOSTS, resolver=None, connection=PinnedHTTPS):
    """Fetch the address once; return (host, body). Raise Refused on any refusal or failure."""
    host, address, target = endpoint(
        url, hosts, socket.getaddrinfo if resolver is None else resolver
    )
    if remaining() <= 0:
        raise Refused("deadline_exceeded")
    link = connection(host, address, min(TIMEOUT, remaining()))
    try:
        link.request("GET", target, headers={"Accept-Encoding": "identity", "User-Agent": agent})
        response = link.getresponse()
        status = response.status
        if type(status) is int and 300 <= status < 400:
            raise Refused("download_refused", _location(response, url))
        if status != 200:
            raise Refused("download_failed", host, status if type(status) is int else None)
        encoding = response.getheader("Content-Encoding")
        if encoding is not None and encoding.strip().lower() != "identity":
            raise Refused("download_refused", host)
        length = response.getheader("Content-Length")
        if length is not None and not _LENGTH.fullmatch(length):
            raise Refused("download_failed", host, status)
        if length is not None and int(length) > MAX_FILE:
            raise Refused("attachment_too_large")
        chunks, total = [], 0
        while True:
            if remaining() <= 0:
                raise Refused("deadline_exceeded")
            chunk = response.read(READ_CHUNK)
            if not chunk:
                return host, b"".join(chunks)
            total += len(chunk)
            if total > MAX_FILE:
                raise Refused("attachment_too_large")
            chunks.append(chunk)
    except (OSError, http.client.HTTPException, ValueError):
        raise Refused("download_failed", host) from None
    finally:
        link.close()
