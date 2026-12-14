"""Pure WhatsApp evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

COMMAND_PREFIX = "!brane"
REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
_JID = re.compile(
    r"([1-9][0-9]{4,19})(?:_[0-9]{1,5})?(?::[0-9]{1,5})?@(s\.whatsapp\.net|c\.us|lid)"
)
_MESSAGE_ID = re.compile(r"[A-Za-z0-9]{8,64}")
_MESSAGE_FIELDS = frozenset(("id", "chat", "chat_alt", "from_me", "timestamp", "text"))


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def normalize_jid(value: object, *, server: str | None = None) -> str:
    """One exact direct-user JID without agent or device suffix."""
    if type(value) is not str or len(value) > 64:
        raise InvalidEvidence("invalid_jid")
    match = _JID.fullmatch(value)
    if match is None:
        raise InvalidEvidence("invalid_jid")
    normalized = match[1] + "@" + ("s.whatsapp.net" if match[2] == "c.us" else match[2])
    if server is not None and not normalized.endswith("@" + server):
        raise InvalidEvidence("invalid_jid")
    return normalized


def phone_label(account: str) -> str:
    return "+" + normalize_jid(account, server="s.whatsapp.net").partition("@")[0]


@dataclass(frozen=True, repr=False)
class Route:
    """The account's own "Message yourself" chat, the only pairable route."""

    account: str
    lid: str

    @classmethod
    def from_route(cls, value, *, lid: str) -> Route:
        account = normalize_jid(value.get("account_id"), server="s.whatsapp.net")
        if (
            value["account_id"] != account
            or value.get("chat_id") != account
            or value.get("participant_id") != account
            or value.get("direction") != "self"
        ):
            raise InvalidEvidence("self_chat_required")
        if lid != "" and normalize_jid(lid, server="lid") != lid:
            raise InvalidEvidence("invalid_jid")
        return cls(account, lid)

    @property
    def chats(self) -> tuple[str, ...]:
        return tuple(sorted({self.account, self.lid} - {""}))


@dataclass(frozen=True, repr=False)
class IncomingText:
    message_id: str
    created_at: datetime
    text: str


def admit_text(message: object, *, route: Route, live_at: datetime, now: datetime) -> IncomingText:
    """Validate one fresh self-chat request; Core separately fences generation/dedup."""
    if type(message) is not dict or set(message) != _MESSAGE_FIELDS:
        raise InvalidEvidence("invalid_message")
    message_id = message["id"]
    if type(message_id) is not str or _MESSAGE_ID.fullmatch(message_id) is None:
        raise InvalidEvidence("invalid_message")
    chat, alias = message["chat"], message["chat_alt"]
    if chat != normalize_jid(chat) or (alias != "" and alias != normalize_jid(alias)):
        raise InvalidEvidence("invalid_message")
    # Exact own-account identities only; a contradictory alias is not self-chat.
    if not ({chat, alias} - {""}) <= set(route.chats):
        raise InvalidEvidence("message_route_mismatch")
    if message["from_me"] is not True:
        raise InvalidEvidence("message_direction_mismatch")
    timestamp = message["timestamp"]
    if type(timestamp) is not int or not 0 < timestamp < 2**40:
        raise InvalidEvidence("message_not_fresh")
    created = datetime.fromtimestamp(timestamp, UTC)
    if any(value.utcoffset() is None for value in (live_at, now)):
        raise InvalidEvidence("message_not_fresh")
    # WhatsApp timestamps have whole-second resolution. A message stamped within the
    # second the session went live is dropped: Core's receiver started earlier still
    # and must never see evidence older than its own start.
    if created < live_at or not -30 <= (now - created).total_seconds() <= MAX_AGE_SECONDS:
        raise InvalidEvidence("message_not_fresh")
    text = message["text"]
    if type(text) is not str or "\0" in text:
        raise InvalidEvidence("invalid_text")
    try:
        if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
            raise InvalidEvidence("text_too_large")
    except UnicodeError:
        raise InvalidEvidence("invalid_text") from None
    text = text.strip()
    if text.startswith(REPLY_PREFIX):
        raise InvalidEvidence("own_reply")
    if not text.startswith(COMMAND_PREFIX + " "):
        raise InvalidEvidence("command_prefix_required")
    goal = text[len(COMMAND_PREFIX) + 1 :].strip()
    if not goal:
        raise InvalidEvidence("empty_goal")
    return IncomingText(message_id, created, goal)
