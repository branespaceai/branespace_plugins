"""Pure Telegram evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384
MAX_TELEGRAM_UNITS = 4_096  # sendMessage's limit, counted in UTF-16 code units.
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
TRANSPORT = "long_polling"
SETTINGS_KEYS = frozenset(("bot_id", "transport"))
_ID = re.compile(r"[1-9][0-9]{0,15}")
_USERNAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{3,31}")
# Present on anything other than an original, top-level private text message.
_NOT_ORIGINAL = (
    "forward_origin",
    "forward_from",
    "forward_from_chat",
    "forward_from_message_id",
    "forward_signature",
    "forward_sender_name",
    "forward_date",
    "is_automatic_forward",
    "reply_to_message",
    "external_reply",
    "quote",
    "reply_to_story",
    "via_bot",
    "edit_date",
    "message_thread_id",
    "is_topic_message",
    "sender_chat",
    "sender_business_bot",
    "business_connection_id",
    "media_group_id",
    "caption",
)


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def telegram_id(value: object) -> str:
    """A positive bot or user id (a private chat's id is its user's) as a decimal string."""
    if type(value) is int and 0 < value < 2**53:
        return str(value)
    if type(value) is str and _ID.fullmatch(value) and int(value) < 2**53:
        return value
    raise InvalidEvidence("invalid_telegram_id")


def bot_username(value: object) -> str:
    if type(value) is not str or _USERNAME.fullmatch(value) is None:
        raise InvalidEvidence("invalid_username")
    return value


@dataclass(frozen=True, repr=False)
class Route:
    """One bot's private chat with one exact Telegram user."""

    bot: str
    user: str

    @classmethod
    def from_route(cls, value, settings) -> Route:
        if set(settings) != SETTINGS_KEYS or settings["transport"] != TRANSPORT:
            raise InvalidEvidence("invalid_settings")
        route = cls(telegram_id(settings["bot_id"]), telegram_id(value.get("participant_id")))
        if (
            value.get("account_id") != route.bot
            or value.get("chat_id") != route.user
            or value.get("direction") != "incoming"
            or route.user == route.bot
        ):
            raise InvalidEvidence("route_invalid")
        return route


@dataclass(frozen=True, repr=False)
class IncomingText:
    message_id: str
    created_at: datetime
    text: str


def private_sender(message: object) -> tuple[str, dict]:
    """The person behind a private message: (user id, sender)."""
    if type(message) is not dict:
        raise InvalidEvidence("invalid_message")
    chat, sender = message.get("chat"), message.get("from")
    if (
        type(chat) is not dict
        or type(sender) is not dict
        or chat.get("type") != "private"
        or sender.get("is_bot") is not False
    ):
        raise InvalidEvidence("private_person_required")
    user = telegram_id(sender.get("id"))
    if telegram_id(chat.get("id")) != user:
        raise InvalidEvidence("private_person_required")
    return user, sender


def _unaddressed(text: str, username: str) -> str:
    """ "/status@ThisBot" becomes "/status"; a command for another bot is rejected."""
    head, separator, rest = text.partition(" ")
    if not head.startswith("/") or "@" not in head:
        return text
    command, _, target = head.partition("@")
    if target.lower() != username.lower():
        raise InvalidEvidence("command_for_other_bot")
    return command + separator + rest


def admit_message(
    update: object, *, route: Route, username: str, live_at: datetime, now: datetime
) -> IncomingText:
    """One fresh original text message from the paired user, and nothing else."""
    if (
        type(update) is not dict
        or set(update) != {"update_id", "message"}
        or type(update["update_id"]) is not int
    ):
        raise InvalidEvidence("unsupported_update")
    message = update["message"]
    user, _ = private_sender(message)
    if user != route.user:
        raise InvalidEvidence("message_route_mismatch")
    if any(key in message for key in _NOT_ORIGINAL):
        raise InvalidEvidence("non_original_message")
    message_id, date = message.get("message_id"), message.get("date")
    if type(message_id) is not int or message_id <= 0 or type(date) is not int or date <= 0:
        raise InvalidEvidence("invalid_message")
    created = datetime.fromtimestamp(date, UTC)
    # Whole-second dates: a message stamped in the live second could predate Core's
    # receiver, so only later seconds are admissible.
    if (
        any(value.utcoffset() is None for value in (live_at, now))
        or created < live_at
        or not -30 <= (now - created).total_seconds() <= MAX_AGE_SECONDS
    ):
        raise InvalidEvidence("message_not_fresh")
    text = message.get("text")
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
    return IncomingText(str(message_id), created, _unaddressed(text, username))


def outgoing_text(text: str) -> str:
    """Plain text within Telegram's limit; a longer message is refused, never truncated."""
    try:
        units = len(text.encode("utf-16-le")) // 2
    except UnicodeError:
        raise InvalidEvidence("invalid_text") from None
    if units > MAX_TELEGRAM_UNITS:
        raise InvalidEvidence("text_too_large")
    return text


def chat_label(sender: object) -> str:
    """ "@username · First Last · Telegram", or "First Last · id N · Telegram".

    Anyone can message a bot and choose any display name, so the unique handle
    leads, and a display name can never imitate one.
    """
    if type(sender) is not dict:
        raise InvalidEvidence("invalid_user")
    names = [
        value for value in (sender.get("first_name"), sender.get("last_name")) if type(value) is str
    ]
    text = "".join(c for c in " ".join(names) if c.isprintable() and c not in "@·()")
    display = " ".join(text.split())[:64]
    if not display:
        raise InvalidEvidence("invalid_user")
    handle = sender.get("username")
    if type(handle) is str and _USERNAME.fullmatch(handle):
        return f"@{handle} · {display} · Telegram"
    return f"{display} · id {telegram_id(sender.get('id'))} · Telegram"
