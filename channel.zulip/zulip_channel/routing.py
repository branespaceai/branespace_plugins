"""Pure Zulip evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import ipaddress
import re
import urllib.parse
from dataclasses import dataclass
from datetime import UTC, datetime

REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384
# Zulip's default MAX_MESSAGE_LENGTH, in Unicode code points. Listening refuses a server
# that allows less, so a longer reply is refused here instead of truncated there.
MAX_MESSAGE_CHARACTERS = 10_000
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
MAX_URL_CHARACTERS = 2_048
MAX_EMAIL_CHARACTERS = 254
MAX_LABEL_CHARACTERS = 64
TRANSPORT = "event_queue"
SETTINGS_KEYS = frozenset(("bot_user_id", "server_url", "transport"))
GENERIC_BOT = 1  # bot_type 1; 2, 3 and 4 are incoming webhook, outgoing webhook and embedded.
UPLOAD_PATH = "/user_uploads/"
API_KEY = re.compile(r"[A-Za-z0-9]{32}")
_ID_TEXT = re.compile(r"[1-9][0-9]{0,15}")
_ATOM = r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"
_LOCAL_PART = re.compile(_ATOM + r"(?:\." + _ATOM + r")*")
_DOMAIN_LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_BACKTICKS = re.compile(r"`+")
# A quote block as Zulip's quote and forward actions insert it: the fence and language
# grammar of zerver/lib/markdown/fenced_code.py, with the language quote or quoted.
# Zulip's FENCE_RE starts at a line's first character; an indented fence is refused
# too (fail closed). It is matched on as_zulip_reads(text), which holds no tabs.
_QUOTE_FENCE = re.compile(
    r"^ *(?:`{3,}|~{3,})[ ]*\{?\.?quoted?(?![A-Za-z0-9_+,./#-])", re.IGNORECASE | re.MULTILINE
)
# Present only on a message that was edited or moved; a new message has none of them.
_CHANGED = ("edit_history", "last_edit_timestamp", "last_moved_timestamp")


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def zulip_id(value: object) -> int:
    """A positive Zulip id as the server sends it: an integer, never a boolean or text."""
    if type(value) is not int or not 0 < value < 2**53:
        raise InvalidEvidence("invalid_zulip_id")
    return value


def id_text(value: object) -> int:
    """A Zulip id as Core's route stores it: decimal text without sign, padding or zeros."""
    if type(value) is not str or _ID_TEXT.fullmatch(value) is None:
        raise InvalidEvidence("invalid_zulip_id")
    return zulip_id(int(value))


def require_api_key(value: object) -> str:
    """A well-formed API key: 32 ASCII letters or digits, as Zulip generates them."""
    if type(value) is not str or API_KEY.fullmatch(value) is None:
        raise ValueError("zulip_api_key_invalid")
    return value


def require_email(value: object) -> str:
    """A plain ASCII address, so it can never smuggle a colon into HTTP Basic credentials."""
    if type(value) is not str or not 0 < len(value) <= MAX_EMAIL_CHARACTERS:
        raise ValueError("zulip_email_invalid")
    local, separator, domain = value.rpartition("@")
    if (
        not separator
        or len(local) > 64
        or _LOCAL_PART.fullmatch(local) is None
        or not all(_DOMAIN_LABEL.fullmatch(label) for label in domain.split("."))
    ):
        raise ValueError("zulip_email_invalid")
    return value


def server_url(value: object) -> str:
    """The canonical https origin of one Zulip organization; nothing else is accepted.

    No plain http, userinfo, path, query, fragment or percent-encoding. Port 443 is
    dropped. Zulip builds an organization's URL from scheme and host alone.
    """
    if (
        type(value) is not str
        or not 0 < len(value) <= MAX_URL_CHARACTERS
        or not value.isascii()
        or any(c.isspace() or not c.isprintable() or c in "%\\@?#" for c in value)
    ):
        raise InvalidEvidence("invalid_server_url")
    try:
        parts = urllib.parse.urlsplit(value)
        port = parts.port
    except ValueError:
        raise InvalidEvidence("invalid_server_url") from None
    host = parts.hostname or ""
    if parts.scheme != "https" or not host or port == 0 or parts.path not in ("", "/"):
        raise InvalidEvidence("invalid_server_url")
    # Brackets hold an IP literal; urllib would turn [v1.name] into the name v1.name.
    if "[" in parts.netloc or ":" in host:
        try:
            netloc = "[" + ipaddress.IPv6Address(host).compressed + "]"
        except ValueError:
            raise InvalidEvidence("invalid_server_url") from None
    elif len(host) <= 253 and all(_HOST_LABEL.fullmatch(part) for part in host.split(".")):
        netloc = host
    else:
        raise InvalidEvidence("invalid_server_url")
    if port not in (None, 443):
        netloc += f":{port}"
    return f"https://{netloc}"


@dataclass(frozen=True, repr=False)
class Route:
    """One bot's one-to-one direct messages with one exact person on one server."""

    server: str
    bot_user: int
    user: int

    @property
    def account(self) -> str:
        return str(self.bot_user)

    @property
    def chat(self) -> str:
        return str(self.user)

    @classmethod
    def from_route(cls, value, settings) -> Route:
        if set(settings) != SETTINGS_KEYS or settings["transport"] != TRANSPORT:
            raise InvalidEvidence("invalid_settings")
        server = settings["server_url"]
        if server_url(server) != server:
            raise InvalidEvidence("invalid_settings")
        route = cls(server, zulip_id(settings["bot_user_id"]), id_text(value.get("participant_id")))
        if (
            value.get("account_id") != route.account
            or value.get("chat_id") != route.chat
            or value.get("direction") != "incoming"
            or route.user == route.bot_user
        ):
            raise InvalidEvidence("route_invalid")
        return route


@dataclass(frozen=True, repr=False)
class IncomingText:
    message_id: str
    created_at: datetime
    text: str


def message_time(value: object) -> datetime:
    """A message timestamp: whole UTC seconds since the epoch, as Zulip sends them."""
    if type(value) is not int or not 0 < value < 10**11:
        raise InvalidEvidence("invalid_timestamp")
    return datetime.fromtimestamp(value, UTC)


def as_zulip_reads(text: str) -> str:
    """Text as Zulip's Markdown reads it before it looks for fences and links.

    Zulip first runs Python-Markdown's NormalizeWhitespace, which drops U+0002 and
    U+0003, turns CR into a line break and expands tabs.
    """
    text = text.replace("\x02", "").replace("\x03", "")
    return text.replace("\r\n", "\n").replace("\r", "\n").expandtabs(4)


def _participants(recipients: object) -> list[int]:
    """Every id in a direct message's recipient list, sorted; a group lists more."""
    if type(recipients) is not list or any(type(item) is not dict for item in recipients):
        raise InvalidEvidence("message_route_mismatch")
    return sorted(zulip_id(item.get("id")) for item in recipients)


def admit_event(event: object, *, route: Route, live_at: datetime, now: datetime) -> IncomingText:
    """One fresh original text message from the paired person to the bot alone."""
    if type(event) is not dict or event.get("type") != "message":
        raise InvalidEvidence("not_a_message")
    message = event.get("message")
    if type(message) is not dict or message.get("type") != "private":
        raise InvalidEvidence("not_a_direct_message")
    if (
        _participants(message.get("display_recipient")) != sorted((route.bot_user, route.user))
        or zulip_id(message.get("sender_id")) != route.user
        or message.get("subject") != ""
    ):
        raise InvalidEvidence("message_route_mismatch")
    if (
        message.get("is_me_message") is not False
        or message.get("submessages") != []
        or message.get("content_type") != "text/x-markdown"
        or any(key in message for key in _CHANGED)
    ):
        raise InvalidEvidence("not_original_text")
    message_id = zulip_id(message.get("id"))
    created = message_time(message.get("timestamp"))
    if (
        any(value.utcoffset() is None for value in (live_at, now))
        or created < live_at
        or not -30 <= (now - created).total_seconds() <= MAX_AGE_SECONDS
    ):
        raise InvalidEvidence("message_not_fresh")
    text = message.get("content")
    if type(text) is not str or "\0" in text:
        raise InvalidEvidence("text_required")
    text = text.strip()
    try:
        size = len(text.encode("utf-8"))
    except UnicodeError:
        raise InvalidEvidence("invalid_text") from None
    if not text or size > MAX_TEXT_BYTES:
        raise InvalidEvidence("invalid_text")
    if text.startswith(REPLY_PREFIX):
        raise InvalidEvidence("own_reply")
    shown = as_zulip_reads(text)  # Checked as Zulip shows it; Core still gets the text.
    if UPLOAD_PATH in shown:
        raise InvalidEvidence("not_text")  # An uploaded file or image travels as such a link.
    if _QUOTE_FENCE.search(shown):
        raise InvalidEvidence("not_original_text")  # Another message, quoted or forwarded.
    return IncomingText(str(message_id), created, text)


def outgoing_message(text: object) -> str:
    """Host text as one fenced code block, so Markdown, links, mentions and emoji stay literal.

    The fence is longer than any run of backticks in the text, and Zulip closes a
    block only at a line equal to its opening fence, so no line can close it early.
    The explicit language keeps an organization's default code block language (which
    could name quote, spoiler or math) from changing how the block is shown. A message
    over the limit is refused, never truncated.

    Zulip's Markdown removes U+0002 and U+0003 and turns CR into a line break before
    it looks for fences (Python-Markdown's NormalizeWhitespace), so single backticks
    separated by U+0002 would join into a closing fence. CR LF and CR become LF here,
    as Zulip would show them (Core may split an answer between CR and LF); every other
    control character but tab is refused. Both happen before the fence is chosen and
    the length checked.
    """
    if type(text) is not str or not text:
        raise InvalidEvidence("invalid_text")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if any(c < " " and c not in "\t\n" for c in text):
        raise InvalidEvidence("invalid_text")
    try:
        text.encode("utf-8")
    except UnicodeError:
        raise InvalidEvidence("invalid_text") from None
    longest = max((len(run) for run in _BACKTICKS.findall(text)), default=0)
    fence = "`" * max(3, longest + 1)
    message = f"{fence}text\n{text}\n{fence}"
    if len(message) > MAX_MESSAGE_CHARACTERS:
        raise InvalidEvidence("text_too_large")
    return message


def _display(value: object) -> str:
    if type(value) is not str:
        return ""
    text = "".join(c for c in value if c.isprintable() and c not in "()")
    return " ".join(text.split())[:MAX_LABEL_CHARACTERS]


def owner_label(user: object, user_id: int) -> str:
    """ "Full Name (email) - Zulip" for the bot's owner, an active person, never inferred.

    Anyone can choose any full name, so an identifier unique in the organization
    follows it: the Zulip API email, or the user id when that email is unusable.
    """
    if (
        type(user) is not dict
        or type(user.get("user_id")) is not int
        or user["user_id"] != user_id
        or user.get("is_bot") is not False
        or user.get("is_active") is not True
        or user.get("is_imported_stub", False) is not False
        or user.get("is_deleted", False) is not False
    ):
        raise InvalidEvidence("person_required")
    name = _display(user.get("full_name")) or "Zulip user"
    try:
        unique = require_email(user.get("email"))
    except ValueError:
        unique = f"user {user_id}"
    return f"{name} ({unique}) - Zulip"
