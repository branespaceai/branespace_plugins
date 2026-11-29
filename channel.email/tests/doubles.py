"""Synthetic doubles. Tests never contact a mail server or read real credentials."""

from __future__ import annotations

import email.utils
import json
import time
from datetime import UTC, datetime, timedelta

ACCOUNT, SENDER, AUTHSERV = "brane@example.net", "ivan@example.org", "mx.example.net"
PASSWORD = "fixture-app-password 1234"
SETTINGS = {
    "address": ACCOUNT,
    "authserv_id": AUTHSERV,
    "imap_host": "imap.example.net",
    "imap_port": 993,
    "mailbox": "INBOX",
    "smtp_host": "smtp.example.net",
    "smtp_port": 465,
    "smtp_security": "implicit_tls",
    "username": ACCOUNT,
}
# What a user types: optional values left to their defaults.
TYPED = {
    "address": ACCOUNT,
    "authserv_id": AUTHSERV,
    "imap_host": "imap.example.net",
    "smtp_host": "smtp.example.net",
}
PASS = (
    f"{AUTHSERV};\r\n dkim=pass header.i=@example.org header.s=s1 header.b=AbC/+0=;\r\n"
    " spf=pass (domain of ivan@example.org designates 192.0.2.1) smtp.mailfrom=ivan@example.org;"
    "\r\n dmarc=pass (p=REJECT sp=REJECT dis=NONE) header.from=example.org"
)


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def route_settings(**changes) -> dict:
    return {**SETTINGS, "transport": "imap_smtp", **changes}


def route(**changes) -> dict:
    value = {
        "account_id": ACCOUNT,
        "chat_id": SENDER,
        "participant_id": SENDER,
        "direction": "incoming",
        "settings_json": canonical(route_settings()),
    }
    value.update(changes)
    return value


def mail_date(moment=None) -> str:
    return email.utils.format_datetime(moment or datetime.now(UTC))


def message(
    body="Plan my afternoon",
    *,
    auth=(PASS,),
    sender=f"Ivan Fixture <{SENDER}>",
    to=ACCOUNT,
    date=None,
    message_id="<m1.fixture@mail.example.org>",
    extra=(),
    content_type="text/plain; charset=utf-8",
    mime=None,
) -> bytes:
    """A delivered message: the receiving server's fields first, then the sender's.

    ``mime`` replaces the Content-Type line and body with a raw MIME tail.
    """
    lines = [f"Authentication-Results: {value}" for value in auth]
    lines += ["Received: from mail.example.org by mx.example.net; " + mail_date()]
    if sender is not None:
        lines.append(f"From: {sender}")
    if to is not None:
        lines.append(f"To: {to}")
    lines += [f"Date: {date or mail_date()}", "Subject: Plan"]
    if message_id is not None:
        lines.append(f"Message-ID: {message_id}")
    lines += list(extra) + ["MIME-Version: 1.0"]
    head = "\r\n".join(lines).encode("utf-8")
    if mime is not None:
        return head + b"\r\n" + mime
    text = body if type(body) is bytes else body.replace("\n", "\r\n").encode("utf-8")
    return head + f"\r\nContent-Type: {content_type}\r\n\r\n".encode() + text + b"\r\n"


def soon(seconds=2) -> datetime:
    """A delivery time just after now, so it is never in the listener's live second."""
    return datetime.now(UTC).replace(microsecond=0) + timedelta(seconds=seconds)


class Secret:
    def __init__(self, value):
        self._value = value

    def reveal(self):
        return self._value


class Connection:
    def __init__(self, settings, secrets):
        self.settings = settings
        self._secrets = secrets

    def require_secret(self, name):
        if name not in self._secrets:
            raise LookupError("secret unavailable")
        return Secret(self._secrets[name])


class Context:
    """Stands in for Core's provider context: one default connection, or none."""

    def __init__(self, *, settings=None, secrets=None, receiver=None, connection_type=None):
        from email_channel.provider import CONNECTION_TYPE

        self._settings = dict(TYPED) if settings is None else settings
        self._secrets = {"app_password": PASSWORD} if secrets is None else secrets
        self._receiver = receiver
        self._type = connection_type or CONNECTION_TYPE
        self.requested = []

    def require_default_connection(self, connection_type):
        self.requested.append(connection_type)
        if connection_type != self._type:
            raise LookupError("connection unavailable")
        return Connection(self._settings, self._secrets)

    @property
    def channel_receive(self):
        if self._receiver is None:
            raise LookupError("channel receive unavailable")
        return self._receiver


class Receiver:
    context_id = "channel.receive.context.v1"

    def __init__(self, *, stop_after=1, deadline=5.0):
        self.offered = []
        self.stop_after = stop_after
        self._deadline = time.monotonic() + deadline

    @property
    def active(self):
        return len(self.offered) < self.stop_after and time.monotonic() < self._deadline

    def offer(self, message):
        self.offered.append(message)
