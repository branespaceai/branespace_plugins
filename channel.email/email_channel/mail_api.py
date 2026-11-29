"""Strict stdlib IMAP and SMTP clients: verified TLS only, bounded responses, no retries.

imaplib and smtplib fall back to an unverified TLS context when none is given, so
every connection passes tls_context(): certificate and host name verification,
TLS 1.2 or later. IMAP uses implicit TLS only (RFC 8314 section 3.2, port 993).
SMTP submission (RFC 6409) uses implicit TLS (RFC 8314 section 3.3, port 465) or
a required STARTTLS; a server without STARTTLS gets no password and no message.
No password, server text or raw exception leaves this module.
"""

from __future__ import annotations

import imaplib
import re
import smtplib
import socket
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone

from .routing import MAX_HEADER_BYTES, MAX_MESSAGE_BYTES

IMAP_TIMEOUT = 30.0
SMTP_TIMEOUT = 30.0
MAX_BATCH = 20
EHLO_NAME = "[127.0.0.1]"  # The computer's own host name is never announced.
HEADER_FIELDS = "FROM SENDER TO CC BCC AUTO-SUBMITTED AUTHENTICATION-RESULTS"
_MONTHS = {
    name: index
    for index, name in enumerate(
        ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1
    )
}
_INTERNALDATE = re.compile(
    rb'INTERNALDATE "([ 0-9][0-9])-([A-Za-z]{3})-([0-9]{4}) '
    rb'([0-9]{2}):([0-9]{2}):([0-9]{2}) ([+-])([0-9]{2})([0-9]{2})"'
)
_UID = re.compile(rb"(?<![A-Za-z0-9.])UID ([0-9]{1,10})(?![0-9])")
_SIZE = re.compile(rb"(?<![A-Za-z0-9.])RFC822\.SIZE ([0-9]{1,10})(?![0-9])")
_NUMBER = re.compile(rb"[0-9]{1,10}")


class MailUnavailable(RuntimeError):
    """Content-free transport failure; a send may or may not have been accepted."""


class MailRefused(RuntimeError):
    """Nothing was accepted for delivery: refused, or never handed to the server."""


def tls_context() -> ssl.SSLContext:
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def tcp_connect(host: str, port: int, timeout: float):
    return socket.create_connection((host, port), timeout)


class _IMAP(imaplib.IMAP4_SSL):
    """IMAP over implicit TLS whose literals are bounded to what this client requests."""

    def __init__(self, host, port, *, ssl_context, timeout, connect):
        self._open_tcp = connect
        super().__init__(host, port, ssl_context=ssl_context, timeout=timeout)

    def _create_socket(self, timeout):
        sock = self._open_tcp(self.host, self.port, timeout)
        try:
            return self.ssl_context.wrap_socket(sock, server_hostname=self.host)
        except BaseException:
            sock.close()
            raise

    def read(self, size):
        if size > MAX_MESSAGE_BYTES + 1:
            raise self.abort("imap_literal_too_large")
        return super().read(size)


@dataclass(frozen=True, repr=False)
class Fetched:
    uid: int
    received: datetime
    size: int | None
    raw: bytes


def _quoted(value: str) -> str:
    """An IMAP quoted string of text already free of quotes, backslashes and controls."""
    return '"' + value + '"'


def _number(values) -> int | None:
    value = values[-1] if type(values) is list and values else None
    if type(value) is not bytes or _NUMBER.fullmatch(value) is None:
        return None
    return int(value)


def internaldate(meta: bytes) -> datetime:
    """The server's delivery time (RFC 3501 2.3.3), parsed without the locale."""
    match = _INTERNALDATE.search(meta)
    if match is None:
        raise MailUnavailable("imap_response_invalid")
    day, month, year, hour, minute, second, sign, zone_hours, zone_minutes = match.groups()
    month_number = _MONTHS.get(month.decode("ascii").lower())
    if month_number is None:
        raise MailUnavailable("imap_response_invalid")
    offset = timedelta(hours=int(zone_hours), minutes=int(zone_minutes))
    try:
        value = datetime(
            int(year),
            month_number,
            int(day),
            int(hour),
            int(minute),
            int(second),
            tzinfo=timezone(-offset if sign == b"-" else offset),
        )
    except ValueError:
        raise MailUnavailable("imap_response_invalid") from None
    return value.astimezone(UTC)


def _items(data, section: bytes):
    """(metadata, literal) of each FETCH response carrying ``section``.

    imaplib returns a literal as (prefix, bytes) followed by the response's tail,
    so data items listed after the literal are read from that tail.
    """
    items = []
    for index, entry in enumerate(data):
        if type(entry) is not tuple:
            continue
        if len(entry) != 2 or type(entry[0]) is not bytes or type(entry[1]) is not bytes:
            raise MailUnavailable("imap_response_invalid")
        tail = data[index + 1] if index + 1 < len(data) else b""
        meta = entry[0] + b" " + (tail if type(tail) is bytes else b"")
        if section in entry[0]:
            items.append((meta, entry[1]))
    return items


def _uid(meta: bytes) -> int:
    found = _UID.findall(meta)
    if len(found) != 1:
        raise MailUnavailable("imap_response_invalid")
    return int(found[0])


class Mailbox:
    """One read-only IMAP session on one folder: EXAMINE and BODY.PEEK only.

    EXAMINE permits no change to the folder, including per-user state such as
    flags (RFC 3501 6.3.2), and BODY.PEEK never sets \\Seen (6.4.5).
    """

    def __init__(self, server: dict, password: str, *, timeout: float = IMAP_TIMEOUT):
        self._imap = None
        try:
            self._imap = _IMAP(
                server["imap_host"],
                server["imap_port"],
                ssl_context=tls_context(),
                timeout=timeout,
                connect=tcp_connect,
            )
            imap = self._imap
            if "IMAP4REV1" not in imap.capabilities or "LOGINDISABLED" in imap.capabilities:
                raise MailUnavailable("imap_unsupported")
            imap.login(_quoted(server["username"]), password)
            typ, _ = imap.select(_quoted(server["mailbox"]), readonly=True)
            responses = imap.untagged_responses
            self.uidvalidity = _number(responses.get("UIDVALIDITY"))
            self.next_uid = _number(responses.get("UIDNEXT"))
            self.exists = _number(responses.get("EXISTS"))
            if typ != "OK" or not self.uidvalidity or not self.next_uid or self.exists is None:
                raise MailUnavailable("imap_mailbox_unavailable")  # RFC 3501 6.3.1 requires them.
            responses.clear()
        except BaseException as error:
            self.close()
            if isinstance(error, MailUnavailable):
                raise
            if isinstance(error, Exception):
                raise MailUnavailable("imap_unavailable") from None
            raise

    def _command(self, run):
        imap = self._imap
        if imap is None:
            raise MailUnavailable("imap_closed")
        try:
            imap.untagged_responses.clear()
            typ, data = run(imap)
            validity = imap.untagged_responses.get("UIDVALIDITY")
            if validity is not None and _number(validity) != self.uidvalidity:
                raise MailUnavailable("imap_uidvalidity_changed")
            if typ != "OK" or type(data) is not list:
                raise MailUnavailable("imap_refused")
            return data
        except MailUnavailable:
            raise
        except Exception:
            raise MailUnavailable("imap_unavailable") from None
        finally:
            if self._imap is imap:
                imap.untagged_responses.clear()

    def poll(self) -> list[int]:
        """New UIDs at or above the cursor, oldest first. NOOP is the RFC's poll (6.1.2)."""
        self._command(lambda imap: imap.noop())
        data = self._command(lambda imap: imap.uid("SEARCH", "UID", f"{self.next_uid}:*"))
        found = set()
        for entry in data:
            if entry is None:
                continue
            if type(entry) is not bytes:
                raise MailUnavailable("imap_response_invalid")
            for value in entry.split():
                if _NUMBER.fullmatch(value) is None:
                    raise MailUnavailable("imap_response_invalid")
                found.add(int(value))
        # "n:*" always includes the last message, even below n (RFC 3501 6.4.8).
        return sorted(uid for uid in found if uid >= self.next_uid)[:MAX_BATCH]

    def fetch(self, uid: int) -> Fetched | None:
        """One whole message, bounded; None when it was expunged meanwhile."""
        if type(uid) is not int or uid < self.next_uid:
            raise MailUnavailable("imap_cursor_invalid")
        data = self._command(
            lambda imap: imap.uid(
                "FETCH",
                str(uid),
                f"(UID INTERNALDATE RFC822.SIZE BODY.PEEK[]<0.{MAX_MESSAGE_BYTES + 1}>)",
            )
        )
        self.next_uid = uid + 1
        items = [item for item in _items(data, b"BODY[]") if _uid(item[0]) == uid]
        if not items:
            return None
        if len(items) > 1:
            raise MailUnavailable("imap_response_invalid")
        meta, literal = items[0]
        size = _SIZE.findall(meta)
        if len(size) != 1:
            raise MailUnavailable("imap_response_invalid")
        return Fetched(uid, internaldate(meta), int(size[0]), literal)

    def recent_headers(self, count: int) -> list[Fetched]:
        """Pairing metadata of the newest messages: only the evidence fields, never a body."""
        if not self.exists:
            return []
        first = max(1, self.exists - count + 1)
        data = self._command(
            lambda imap: imap.fetch(
                f"{first}:{self.exists}",
                f"(UID INTERNALDATE BODY.PEEK[HEADER.FIELDS ({HEADER_FIELDS})]"
                f"<0.{MAX_HEADER_BYTES + 1}>)",
            )
        )
        return [
            Fetched(_uid(meta), internaldate(meta), None, literal)
            for meta, literal in _items(data, b"BODY[HEADER.FIELDS")
        ]

    def close(self) -> None:
        """Log out; never raises. A session already lost is just closed."""
        imap, self._imap = self._imap, None
        if imap is None:
            return
        try:
            imap.logout()
        except Exception:
            try:
                imap.shutdown()
            except Exception:
                pass


class _SMTPS(smtplib.SMTP_SSL):
    def __init__(self, *, context, timeout, connect):
        self._open_tcp = connect
        super().__init__(local_hostname=EHLO_NAME, timeout=timeout, context=context)

    def _get_socket(self, host, port, timeout):
        sock = self._open_tcp(host, port, timeout)
        try:
            return self.context.wrap_socket(sock, server_hostname=self._host)
        except BaseException:
            sock.close()
            raise


class _SMTP(smtplib.SMTP):
    def __init__(self, *, timeout, connect):
        self._open_tcp = connect
        super().__init__(local_hostname=EHLO_NAME, timeout=timeout)

    def _get_socket(self, host, port, timeout):
        return self._open_tcp(host, port, timeout)


def _session(server: dict, password: str, timeout: float):
    context = tls_context()
    if server["smtp_security"] == "implicit_tls":
        smtp = _SMTPS(context=context, timeout=timeout, connect=tcp_connect)
    else:
        smtp = _SMTP(timeout=timeout, connect=tcp_connect)
    try:
        code, _ = smtp.connect(server["smtp_host"], server["smtp_port"])
        if code != 220:
            raise MailRefused("smtp_refused")
        if server["smtp_security"] == "starttls":
            smtp.starttls(context=context)  # Refused when the server does not offer it.
        code, _ = smtp.ehlo()
        if not 200 <= code <= 299:
            raise MailRefused("smtp_refused")
        smtp.login(server["username"], password)
        return smtp
    except BaseException:
        smtp.close()
        raise


def _close(smtp) -> None:
    try:
        smtp.quit()
    except Exception:
        try:
            smtp.close()
        except Exception:
            pass


def submit(
    server: dict,
    password: str,
    sender: str,
    recipient: str,
    payload: bytes,
    *,
    timeout: float = SMTP_TIMEOUT,
) -> None:
    """One submission of one message to one recipient.

    MailRefused: nothing was accepted (refused, or failed before any message data
    was sent). MailUnavailable: the message may have been accepted, for example
    when the connection was lost after the data (RFC 5321 sections 4.2.5, 6.1).
    """
    if type(payload) is not bytes or not payload:
        raise MailRefused("smtp_not_sent")
    try:
        smtp = _session(server, password, timeout)
    except Exception:
        raise MailRefused("smtp_not_sent") from None
    try:
        try:
            code, _ = smtp.mail(sender)
            if code != 250:
                raise MailRefused("smtp_refused")
            code, _ = smtp.rcpt(recipient)
            if code not in (250, 251):
                raise MailRefused("smtp_refused")
        except MailRefused:
            raise
        except Exception:
            raise MailRefused("smtp_not_sent") from None
        try:
            code, _ = smtp.data(payload)
        except smtplib.SMTPDataError:
            raise MailRefused("smtp_refused") from None  # DATA itself refused: no data was sent.
        except Exception:
            raise MailUnavailable("smtp_outcome_unknown") from None
        if 400 <= code <= 599:
            raise MailRefused("smtp_refused")
        if not 200 <= code <= 299:
            raise MailUnavailable("smtp_outcome_unknown")
    finally:
        _close(smtp)
