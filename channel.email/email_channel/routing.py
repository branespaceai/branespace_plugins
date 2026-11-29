"""Pure email evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import email
import email.header
import email.policy
import email.utils
import hashlib
import re
import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage

from .evidence import sender_authenticated

REPLY_PREFIX = "[Branespace]"
TRANSPORT = "imap_smtp"
MAX_TEXT_BYTES = 16_384
MAX_MESSAGE_BYTES = 262_144
MAX_HEADER_BYTES = 16_384
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
MAX_DATE_LAG_SECONDS = 900  # A Date header at most 15 minutes before arrival,
MAX_DATE_LEAD_SECONDS = 120  # and at most 2 minutes after it.
MAX_REFERENCES = 20
MAX_SUBJECT_CHARS = 200
_MAX_PARTS = 64
_MAX_DEPTH = 8
_MAX_FIELD_CHARS = 8_192
SERVER_KEYS = (
    "address",
    "authserv_id",
    "imap_host",
    "imap_port",
    "mailbox",
    "smtp_host",
    "smtp_port",
    "smtp_security",
    "username",
)
SETTINGS_KEYS = frozenset((*SERVER_KEYS, "transport"))
DEFAULTS = {"imap_port": 993, "mailbox": "INBOX", "smtp_port": 465, "smtp_security": "implicit_tls"}
SMTP_SECURITY = frozenset(("implicit_tls", "starttls"))
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_HOST = re.compile(rf"{_LABEL}(?:\.{_LABEL})+")
_LOCAL = r"[a-z0-9!#$%&'*+/=?^_`{{|}}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{{|}}~-]+)*"
_ADDRESS = re.compile(rf"{_LOCAL}@{_LABEL}(?:\.{_LABEL})+")
_MAILBOX = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9 ._/-]{0,98}[A-Za-z0-9._-])?")
_AUTHSERV = re.compile(r"[a-z0-9](?:[a-z0-9._-]{0,251}[a-z0-9])?")
_LOGIN = re.compile(r"[!#-\[\]-~]{1,254}")  # Printable ASCII without space, quote or backslash.
_MSGID = re.compile(r"<[!-;=?-~]{1,250}@[!-;=?-~]{1,250}>")
_SEPARATOR = re.compile(
    r"-{2,}\s*(?:original message|forwarded message)\s*-{2,}|begin forwarded message:|_{10,}",
    re.IGNORECASE,
)
_CONTROLS = frozenset(("/status", "/cancel", "/new"))
_DECISIONS = frozenset(("/approve", "/deny"))


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def address(value: object) -> str:
    """A plain ASCII mailbox address, lowercased; display names and comments are refused."""
    if type(value) is not str or not 3 <= len(value) <= 254:
        raise InvalidEvidence("invalid_address")
    lowered = value.lower()
    if _ADDRESS.fullmatch(lowered) is None or len(lowered.rpartition("@")[0]) > 64:
        raise InvalidEvidence("invalid_address")
    return lowered


def domain_of(value: str) -> str:
    return address(value).rpartition("@")[2]


def _host(value: object) -> str:
    if type(value) is not str or not 3 <= len(value) <= 253:
        raise InvalidEvidence("invalid_host")
    lowered = value.lower()
    if _HOST.fullmatch(lowered) is None:
        raise InvalidEvidence("invalid_host")
    return lowered


def _port(value: object) -> int:
    if type(value) is not int or not 0 < value < 65_536:
        raise InvalidEvidence("invalid_port")
    return value


def server_settings(value: object) -> dict:
    """Validated, normalized connection settings: never a credential."""
    if not isinstance(value, Mapping) or set(value) - set(SERVER_KEYS):
        raise InvalidEvidence("invalid_settings")
    settings = {**DEFAULTS, **{key: item for key, item in value.items() if item not in (None, "")}}
    mailbox, identity = settings.get("mailbox"), settings.get("authserv_id")
    security, login = settings.get("smtp_security"), settings.get("username")
    account = address(settings.get("address"))
    if type(mailbox) is not str or _MAILBOX.fullmatch(mailbox) is None:
        raise InvalidEvidence("invalid_mailbox")
    if type(identity) is not str or _AUTHSERV.fullmatch(identity.lower()) is None:
        raise InvalidEvidence("invalid_authserv_id")
    if type(security) is not str or security not in SMTP_SECURITY:
        raise InvalidEvidence("invalid_smtp_security")
    login = account if login is None else login
    if type(login) is not str or _LOGIN.fullmatch(login) is None:
        raise InvalidEvidence("invalid_username")
    return {
        "address": account,
        "authserv_id": identity.lower(),
        "imap_host": _host(settings.get("imap_host")),
        "imap_port": _port(settings.get("imap_port")),
        "mailbox": mailbox,
        "smtp_host": _host(settings.get("smtp_host")),
        "smtp_port": _port(settings.get("smtp_port")),
        "smtp_security": security,
        "username": login,
    }


def app_password(value: object) -> str:
    """A printable ASCII password; checked before anything is dispatched."""
    if (
        type(value) is not str
        or not 0 < len(value) <= 256
        or not value.isascii()
        or not value.isprintable()
    ):
        raise ValueError("email_password_invalid")
    return value


@dataclass(frozen=True, repr=False)
class Route:
    """One exact sender address paired with one account's dedicated folder."""

    server: dict
    sender: str

    @property
    def account(self) -> str:
        return self.server["address"]

    @property
    def key(self) -> tuple[str, str, str]:
        return (self.account, self.server["mailbox"], self.sender)

    @classmethod
    def from_route(cls, value, settings) -> Route:
        settings = dict(settings)
        if set(settings) != SETTINGS_KEYS or settings.pop("transport") != TRANSPORT:
            raise InvalidEvidence("invalid_settings")
        server = server_settings(settings)
        if server != settings:
            raise InvalidEvidence("invalid_settings")  # Route settings are stored normalized.
        sender = address(value.get("participant_id"))
        if (
            value.get("participant_id") != sender
            or value.get("chat_id") != sender
            or value.get("account_id") != server["address"]
            or value.get("direction") != "incoming"
            or sender == server["address"]
        ):
            raise InvalidEvidence("route_invalid")
        return cls(server, sender)


@dataclass(frozen=True, repr=False)
class Parent:
    """The latest admitted message: what a reply threads to (RFC 5322 section 3.6.4)."""

    message_id: str
    references: tuple[str, ...]
    subject: str


@dataclass(frozen=True, repr=False)
class IncomingText:
    message_id: str
    created_at: datetime
    text: str
    parent: Parent


def _headers(message) -> list[tuple[str, str]]:
    return [(name.lower(), value) for name, value in message.raw_items()]


def _unfolded(value: object) -> str:
    """One printable ASCII header value with its folding removed."""
    if type(value) is not str or len(value) > _MAX_FIELD_CHARS:
        raise InvalidEvidence("invalid_header")
    text = re.sub(r"\r?\n(?=[ \t])", "", value)
    if not text.isascii() or any(ord(c) < 32 and c != "\t" for c in text) or "\x7f" in text:
        raise InvalidEvidence("invalid_header")
    return text.strip()


def _one(headers, name: str, *, required: bool = True) -> str | None:
    """RFC 5322 section 3.6 allows each of these fields at most once."""
    values = [value for key, value in headers if key == name]
    if len(values) > 1 or (required and not values):
        raise InvalidEvidence("header_count")
    return _unfolded(values[0]) if values else None


def _mailboxes(value: str | None) -> list[tuple[str, str]]:
    """Addresses in a field; strict parsing refuses ambiguous forms (Python 3.13+)."""
    if value is None:
        return []
    pairs = email.utils.getaddresses([value])
    if pairs == [("", "")] and value.strip() not in ("", "undisclosed-recipients:;"):
        raise InvalidEvidence("invalid_address_field")
    return [(name, address(item)) for name, item in pairs if item]


def _only(value: str | None) -> tuple[str, str]:
    pairs = _mailboxes(value)
    if len(pairs) != 1:
        raise InvalidEvidence("one_address_required")
    return pairs[0]


def _display(raw: str) -> str:
    """A display name that can never imitate an address, at most 64 characters."""
    try:
        text = str(email.header.make_header(email.header.decode_header(raw)))
    except Exception:
        return ""
    kept = "".join(c for c in text if c.isprintable() and c not in "@<>|()\",;:[]\\")
    return " ".join(kept.split())[:64]


def _sender(headers, *, server: dict) -> tuple[str, str]:
    """(sender, display name) of an authenticated direct message to the account."""
    name, sender = _only(_one(headers, "from"))
    if sender == server["address"]:
        raise InvalidEvidence("own_account")
    declared = _one(headers, "sender", required=False)
    if declared is not None and _only(declared)[1] != sender:
        raise InvalidEvidence("sent_on_behalf")
    if [item for _, item in _mailboxes(_one(headers, "to"))] != [server["address"]]:
        raise InvalidEvidence("not_addressed_alone")
    for field in ("cc", "bcc"):
        if _mailboxes(_one(headers, field, required=False)):
            raise InvalidEvidence("other_recipients")
    automatic = _one(headers, "auto-submitted", required=False)
    if automatic is not None and automatic.partition(";")[0].split("(")[0].strip().lower() != "no":
        raise InvalidEvidence("auto_submitted")  # RFC 3834: no automatic replies or reports.
    results = [value for key, value in headers if key == "authentication-results"]
    if not sender_authenticated(results, server["authserv_id"], domain_of(sender)):
        raise InvalidEvidence("sender_not_authenticated")
    return sender, name


def destination_of(raw: bytes, *, server: dict) -> tuple[str, str]:
    """(address, label) of a pairable sender from a message's header fields."""
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_HEADER_BYTES:
        raise InvalidEvidence("invalid_headers")
    sender, name = _sender(_headers(email.message_from_bytes(raw)), server=server)
    display = _display(name)
    return sender, f"{sender} | {display} | Email" if display else f"{sender} | Email"


def _message_ids(value: str | None) -> list[str]:
    if value is None:
        return []
    return [item for item in re.findall(r"<[^<>\s]*>", value) if _MSGID.fullmatch(item)]


def _subject(headers) -> str:
    values = [value for key, value in headers if key == "subject"]
    if len(values) != 1 or type(values[0]) is not str:
        return ""
    text = re.sub(r"\r?\n(?=[ \t])", "", values[0])
    try:
        text = str(email.header.make_header(email.header.decode_header(text)))
    except Exception:
        return ""
    return " ".join("".join(c for c in text if c.isprintable()).split())[:MAX_SUBJECT_CHARS]


def _plain_part(message):
    """The one inline text/plain part. HTML, attachments and attached messages are never read."""
    found, seen = [], [0]

    def walk(part, depth):
        seen[0] += 1
        if seen[0] > _MAX_PARTS or depth > _MAX_DEPTH:
            raise InvalidEvidence("mime_too_complex")
        if part.get_content_maintype() == "message":
            return  # RFC 8601 4.1: fields inside attached messages are not evidence either.
        if part.is_multipart():
            children = part.get_payload()
            if type(children) is not list:
                raise InvalidEvidence("invalid_mime")
            for child in children:
                walk(child, depth + 1)
            return
        if part.get_content_type() != "text/plain":
            return
        if part.get_content_disposition() == "attachment" or part.get_filename() is not None:
            return
        found.append(part)

    walk(message, 0)
    if len(found) != 1:
        raise InvalidEvidence("plain_text_required")
    payload = found[0].get_payload(decode=True)
    if type(payload) is not bytes:
        raise InvalidEvidence("plain_text_required")
    try:
        return payload.decode(found[0].get_content_charset() or "us-ascii")
    except LookupError, UnicodeError:
        raise InvalidEvidence("invalid_charset") from None


def authored_text(text: str) -> str:
    """The sender's own words: quoted history, forwards and the signature are cut off."""
    if "\0" in text:
        raise InvalidEvidence("invalid_text")
    kept, quoted = [], False
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = line.rstrip()
        if line == "--" or _SEPARATOR.fullmatch(line.strip()):
            break  # RFC 3676 4.3 "-- " signature, or a quoted or forwarded message.
        if line.lstrip().startswith(">"):
            quoted = True
            break
        kept.append(line)
    while kept and not kept[-1].strip():
        kept.pop()
    if quoted and kept and kept[-1].lower().endswith("wrote:"):
        dropped = kept.pop()  # The attribution line, perhaps wrapped onto two lines.
        if kept and kept[-1].lower().startswith("on ") and not dropped.lower().startswith("on "):
            kept.pop()
    authored = "\n".join(kept).strip()
    if REPLY_PREFIX in authored:
        raise InvalidEvidence("own_reply")  # Quoted host text is never a request or control.
    try:
        size = len(authored.encode("utf-8"))
    except UnicodeError:
        raise InvalidEvidence("invalid_text") from None
    if not authored or size > MAX_TEXT_BYTES:
        raise InvalidEvidence("invalid_text")
    words = authored.partition("\n")[0].split()
    verb = words[0].lower() if words else ""
    if verb in _CONTROLS and len(words) == 1:
        return verb  # Only Core's exact control shapes, on the first line, are rewritten.
    if verb in _DECISIONS and len(words) == 2:
        return verb + " " + words[1].upper()
    return authored


def admit_message(
    raw: object,
    *,
    size: object,
    route: Route,
    received: datetime,
    live_at: datetime,
    now: datetime,
) -> IncomingText:
    """One fresh, authenticated, direct message from the paired sender, and nothing else."""
    if type(raw) is not bytes or size != len(raw) or not 0 < len(raw) <= MAX_MESSAGE_BYTES:
        raise InvalidEvidence("message_too_large")
    message = email.message_from_bytes(raw)
    headers = _headers(message)
    sender, _ = _sender(headers, server=route.server)
    if sender != route.sender:
        raise InvalidEvidence("message_route_mismatch")
    message_id = _one(headers, "message-id")
    if _MSGID.fullmatch(message_id) is None:
        raise InvalidEvidence("invalid_message_id")
    if any(value.utcoffset() is None for value in (received, live_at, now)):
        raise InvalidEvidence("message_not_fresh")
    # INTERNALDATE has whole seconds: the live second itself could predate the receiver.
    if received < live_at or not -30 <= (now - received).total_seconds() <= MAX_AGE_SECONDS:
        raise InvalidEvidence("message_not_fresh")
    try:
        date = email.utils.parsedate_to_datetime(_one(headers, "date"))
    except TypeError, ValueError, IndexError, OverflowError:
        raise InvalidEvidence("invalid_date") from None
    lag = (received - date).total_seconds() if date.utcoffset() is not None else None
    if lag is None or not -MAX_DATE_LEAD_SECONDS <= lag <= MAX_DATE_LAG_SECONDS:
        raise InvalidEvidence("message_not_fresh")  # Bounds replays of old signed mail.
    text = authored_text(_plain_part(message))
    references = _message_ids(_one(headers, "references", required=False))
    if not references:
        replied = _message_ids(_one(headers, "in-reply-to", required=False))
        references = replied if len(replied) == 1 else []
    parent = Parent(message_id, tuple(references[-MAX_REFERENCES:]), _subject(headers))
    external = "mid-" + hashlib.sha256(message_id.encode("ascii")).hexdigest()
    return IncomingText(external, received, text, parent)


def new_message_id(account: str) -> str:
    return "<" + secrets.token_hex(16) + "@" + domain_of(account) + ">"


def outgoing_message(
    text: str, *, route: Route, parent: Parent | None, now: datetime, message_id: str
) -> bytes:
    """One plain-text message to the paired sender, replying in the thread when known."""
    if type(text) is not str or "\0" in text or not text.startswith(REPLY_PREFIX):
        raise InvalidEvidence("invalid_text")
    if now.utcoffset() is None or _MSGID.fullmatch(message_id) is None:
        raise InvalidEvidence("invalid_message")
    message = EmailMessage(policy=email.policy.SMTP)
    message["From"] = route.account
    message["To"] = route.sender
    message["Date"] = email.utils.format_datetime(now)
    message["Message-ID"] = message_id
    if parent is None:
        message["Subject"] = "Branespace"
        message["Auto-Submitted"] = "auto-generated"  # RFC 3834 section 5.
    else:
        subject = parent.subject or "Branespace"
        message["Subject"] = subject if subject.lower().startswith("re:") else "Re: " + subject
        message["In-Reply-To"] = parent.message_id
        message["References"] = " ".join((*parent.references, parent.message_id)[-MAX_REFERENCES:])
        message["Auto-Submitted"] = "auto-replied"
    message.set_content(text, charset="utf-8", cte="quoted-printable")
    return message.as_bytes()
