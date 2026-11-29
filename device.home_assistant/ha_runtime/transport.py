"""One-origin Home Assistant HTTP transport (design section 10).

GET only, one pinned origin, no proxies, cookies, redirects or retries. Plain
``http`` is admitted only after resolving the host and proving that every
address is loopback, RFC 1918, unique-local or link-local and none is a cloud
metadata address; the connection then goes to that address with the original
``Host`` header. ``https`` uses system trust, a TLS 1.2 floor and hostname
verification, so the bearer token is written only after the certificate
verifies. Every failure is a fixed, content-free code: no Home Assistant text,
URL or credential ever enters an exception.
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import re
import socket
import ssl
import time
import urllib.parse
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

USER_AGENT = "branespace-device-home-assistant/0.1.0"
CONNECT_TIMEOUT_SECONDS = 8.0
READ_TIMEOUT_SECONDS = 8.0
MAX_REQUESTS_PER_CALL = 7
DEFAULT_BODY_BYTES = 1_024 * 1_024
STATES_BODY_BYTES = 4 * 1_024 * 1_024
REGISTRY_FRAME_BYTES = 8 * 1_024 * 1_024
_READ_CHUNK_BYTES = 64 * 1_024
_MAX_URL_LENGTH = 2_048
_MAX_TOKEN_BYTES = 4_096
_TOKEN = re.compile(r"[\x21-\x7e]+")
_DNS_NAME = re.compile(
    r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)*[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
)
_METADATA_ADDRESSES = frozenset(
    (ipaddress.ip_address("169.254.169.254"), ipaddress.ip_address("fd00:ec2::254"))
)
_PRIVATE_NETWORKS = tuple(
    ipaddress.ip_network(value)
    for value in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "169.254.0.0/16",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
    )
)

Resolver = Callable[..., Sequence[tuple[Any, ...]]]


class HomeAssistantError(RuntimeError):
    """Base failure. ``code`` is a Core provider-failure code; ``reason`` is fixed text."""

    code = "provider_unavailable"

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class SettingsRejected(HomeAssistantError):
    code = "request_rejected"


class AuthenticationRejected(HomeAssistantError):
    code = "authentication_failed"


class ResourceMissing(HomeAssistantError):
    code = "resource_unavailable"


class ResponseRejected(HomeAssistantError):
    code = "provider_failed"


class DeadlineExceeded(HomeAssistantError):
    code = "timeout"


class TransportUnavailable(HomeAssistantError):
    code = "transport_failed"


@dataclass(frozen=True, slots=True)
class Origin:
    """The one configured origin. ``identity`` keys record ids; it never enters a record."""

    scheme: str
    host: str
    port: int

    @property
    def host_header(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        default = 443 if self.scheme == "https" else 80
        return host if self.port == default else f"{host}:{self.port}"

    @property
    def identity(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        return f"{host}:{self.port}"


class Deadline:
    """One absolute deadline per authority call; each socket wait is at most 8 seconds."""

    def __init__(self, seconds: float, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._end = clock() + seconds

    def remaining(self) -> float:
        return self._end - self._clock()

    def timeout(self, ceiling: float = READ_TIMEOUT_SECONDS) -> float:
        remaining = self.remaining()
        if remaining <= 0:
            raise DeadlineExceeded("deadline_exceeded")
        return min(ceiling, remaining)


def parse_base_url(value: Any) -> Origin:
    """http or https; optional port; empty or "/" path; no userinfo, query, fragment or IDNA."""
    if (
        type(value) is not str
        or not 1 <= len(value) <= _MAX_URL_LENGTH
        or any(not 0x21 <= ord(character) <= 0x7E for character in value)
        or "?" in value
        or "#" in value
    ):
        raise SettingsRejected("base_url_invalid")
    try:
        parsed = urllib.parse.urlsplit(value)
        port = parsed.port
    except ValueError:
        raise SettingsRejected("base_url_invalid") from None
    if (
        parsed.scheme not in ("http", "https")
        or "@" in parsed.netloc
        or parsed.path not in ("", "/")
        or not parsed.hostname
    ):
        raise SettingsRejected("base_url_invalid")
    host = parsed.hostname.lower()
    if port is not None and not 1 <= port <= 65_535:
        raise SettingsRejected("base_url_invalid")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is None:
        if (
            _DNS_NAME.fullmatch(host) is None
            or any(label.startswith("xn--") for label in host.split("."))
            or host.replace(".", "").isdigit()
        ):
            raise SettingsRejected("base_url_invalid")
    elif literal.version == 6 and "[" not in parsed.netloc:
        raise SettingsRejected("base_url_invalid")
    effective_port = port if port is not None else (443 if parsed.scheme == "https" else 80)
    return Origin(scheme=parsed.scheme, host=host, port=effective_port)


def plain_address_admitted(address: str) -> bool:
    """Loopback, RFC 1918, unique-local or link-local, and never a metadata address."""
    try:
        ip = ipaddress.ip_address(address.partition("%")[0])
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if ip in _METADATA_ADDRESSES:
        return False
    return any(ip in network for network in _PRIVATE_NETWORKS if network.version == ip.version)


def validate_token(value: Any) -> str:
    if (
        type(value) is not str
        or not value
        or len(value.encode("utf-8", errors="replace")) > _MAX_TOKEN_BYTES
        or _TOKEN.fullmatch(value) is None
    ):
        raise SettingsRejected("access_token_invalid")
    return value


class HomeAssistantTransport:
    """At most seven requests per authority call; nothing is kept between calls."""

    def __init__(
        self,
        *,
        origin: Origin,
        token: str,
        deadline: Deadline,
        resolver: Resolver = socket.getaddrinfo,
        tls_context: ssl.SSLContext | None = None,
    ) -> None:
        if type(origin) is not Origin or not isinstance(deadline, Deadline):
            raise SettingsRejected("transport_invalid")
        self.origin = origin
        self.deadline = deadline
        self._token = validate_token(token)
        self._resolver = resolver
        self._tls_context = tls_context
        self.requests_made = 0

    @property
    def token(self) -> str:
        return self._token

    def connect(self) -> socket.socket:
        """A connected stream to the pinned origin; TLS is verified before any byte is sent."""
        if self.requests_made >= MAX_REQUESTS_PER_CALL:
            raise SettingsRejected("request_budget_exhausted")
        self.requests_made += 1
        if self.origin.scheme == "https":
            return self._connect_tls()
        return self._connect_plain()

    def get_json(
        self,
        path: str,
        *,
        query: Mapping[str, str] | None = None,
        maximum_bytes: int = DEFAULT_BODY_BYTES,
    ) -> Any:
        if not path.startswith("/api/") or any(character in path for character in "?#\r\n "):
            raise SettingsRejected("path_invalid")
        target = path
        if query:
            target += "?" + urllib.parse.urlencode(sorted(query.items()))
        sock = self.connect()
        connection = http.client.HTTPConnection(
            self.origin.host, self.origin.port, timeout=self.deadline.timeout()
        )
        connection.sock = sock
        try:
            try:
                connection.putrequest("GET", target, skip_host=True, skip_accept_encoding=True)
                for name, header in (
                    ("Host", self.origin.host_header),
                    ("Authorization", "Bearer " + self._token),
                    ("Accept", "application/json"),
                    ("Accept-Encoding", "identity"),
                    ("User-Agent", USER_AGENT),
                    ("Connection", "close"),
                ):
                    connection.putheader(name, header)
                connection.endheaders()
                sock.settimeout(self.deadline.timeout())
                response = connection.getresponse()
            except HomeAssistantError:
                raise
            except TimeoutError:
                raise DeadlineExceeded("response_timeout") from None
            except OSError, http.client.HTTPException, ValueError:
                raise TransportUnavailable("request_failed") from None
            with response:
                status = response.status
                if 300 <= status < 400:
                    raise ResponseRejected("redirect_refused")
                if status in (401, 403):
                    raise AuthenticationRejected("authentication_rejected")
                if status == 404:
                    raise ResourceMissing("resource_missing")
                if status != 200:
                    raise TransportUnavailable("status_unavailable")
                content_type = (response.getheader("Content-Type") or "").lower()
                encoding = (response.getheader("Content-Encoding") or "identity").lower()
                if not content_type.startswith("application/json") or encoding != "identity":
                    raise ResponseRejected("content_type_refused")
                body = self._read_body(response, sock, maximum_bytes)
        finally:
            connection.close()
        return decode_json(body)

    def _read_body(
        self, response: http.client.HTTPResponse, sock: socket.socket, maximum_bytes: int
    ) -> bytes:
        declared = response.getheader("Content-Length")
        if declared is not None:
            try:
                if int(declared) > maximum_bytes:
                    raise ResponseRejected("body_too_large")
            except ValueError:
                raise ResponseRejected("body_invalid") from None
        chunks: list[bytes] = []
        total = 0
        while True:
            # http.client releases the socket as soon as the body is complete.
            if response.isclosed():
                return b"".join(chunks)
            try:
                sock.settimeout(self.deadline.timeout())
                chunk = response.read(min(_READ_CHUNK_BYTES, maximum_bytes + 1 - total))
            except HomeAssistantError:
                raise
            except TimeoutError:
                raise DeadlineExceeded("body_timeout") from None
            except OSError, http.client.HTTPException, ValueError:
                raise TransportUnavailable("body_failed") from None
            if not chunk:
                return b"".join(chunks)
            total += len(chunk)
            if total > maximum_bytes:
                raise ResponseRejected("body_too_large")
            chunks.append(chunk)

    def _connect_plain(self) -> socket.socket:
        try:
            answers = self._resolver(self.origin.host, self.origin.port, type=socket.SOCK_STREAM)
        except OSError, UnicodeError:
            raise TransportUnavailable("name_unresolved") from None
        candidates: list[tuple[int, tuple[Any, ...]]] = []
        for family, _type, _proto, _canonical, address in answers:
            if family not in (socket.AF_INET, socket.AF_INET6):
                continue
            if not plain_address_admitted(str(address[0])):
                raise SettingsRejected("address_not_private")
            if (family, address) not in candidates:
                candidates.append((family, address))
        if not candidates:
            raise TransportUnavailable("name_unresolved")
        for family, address in candidates:
            sock = socket.socket(family, socket.SOCK_STREAM)
            try:
                sock.settimeout(self.deadline.timeout(CONNECT_TIMEOUT_SECONDS))
                sock.connect(address)
                return sock
            except HomeAssistantError:
                sock.close()
                raise
            except OSError:
                sock.close()
        raise TransportUnavailable("connect_failed")

    def _connect_tls(self) -> socket.socket:
        context = self._tls_context or ssl.create_default_context()
        if context.minimum_version < ssl.TLSVersion.TLSv1_2:
            context.minimum_version = ssl.TLSVersion.TLSv1_2
        if not context.check_hostname or context.verify_mode != ssl.CERT_REQUIRED:
            raise SettingsRejected("tls_context_invalid")
        try:
            raw = socket.create_connection(
                (self.origin.host, self.origin.port),
                timeout=self.deadline.timeout(CONNECT_TIMEOUT_SECONDS),
            )
        except HomeAssistantError:
            raise
        except TimeoutError:
            raise DeadlineExceeded("connect_timeout") from None
        except OSError, UnicodeError:
            raise TransportUnavailable("connect_failed") from None
        try:
            raw.settimeout(self.deadline.timeout(CONNECT_TIMEOUT_SECONDS))
            return context.wrap_socket(raw, server_hostname=self.origin.host)
        except HomeAssistantError:
            raw.close()
            raise
        except ssl.SSLCertVerificationError:
            raw.close()
            raise TransportUnavailable("certificate_rejected") from None
        except TimeoutError:
            raw.close()
            raise DeadlineExceeded("tls_timeout") from None
        except OSError, ssl.SSLError:
            raw.close()
            raise TransportUnavailable("tls_failed") from None


def decode_json(body: bytes) -> Any:
    """Strict UTF-8 JSON: no duplicate members, no NaN or Infinity."""
    try:
        return json.loads(
            body.decode("utf-8", errors="strict"),
            object_pairs_hook=_reject_duplicates,
            parse_constant=_reject_constant,
        )
    except UnicodeDecodeError, ValueError, RecursionError:
        raise ResponseRejected("json_invalid") from None


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate member")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError("non-finite number")


__all__ = (
    "DEFAULT_BODY_BYTES",
    "MAX_REQUESTS_PER_CALL",
    "REGISTRY_FRAME_BYTES",
    "STATES_BODY_BYTES",
    "USER_AGENT",
    "AuthenticationRejected",
    "Deadline",
    "DeadlineExceeded",
    "HomeAssistantError",
    "HomeAssistantTransport",
    "Origin",
    "ResourceMissing",
    "ResponseRejected",
    "SettingsRejected",
    "TransportUnavailable",
    "decode_json",
    "parse_base_url",
    "plain_address_admitted",
    "validate_token",
)
