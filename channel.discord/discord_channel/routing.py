"""Pure Discord evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384
# Create Message's content limit is 2,000 characters. UTF-16 code units are never fewer
# than characters, however Discord counts them, so this bound cannot be too generous.
MAX_DISCORD_UNITS = 2_000
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
TRANSPORT = "gateway"
SETTINGS_KEYS = frozenset(("application_id", "bot_id", "transport"))
DM_CHANNEL = 1
DEFAULT_MESSAGE = 0
SUPPRESS_EMBEDS = 1 << 2
SUPPRESS_NOTIFICATIONS = 1 << 12
TEAM_PSEUDO_USER = 1 << 10
_SNOWFLAKE = re.compile(r"[1-9][0-9]{0,19}")
_USERNAME = re.compile(r"[a-z0-9_.]{2,32}")
_DOT = chr(0x00B7)
# What Discord's Markdown, mentions, emoji, timestamps and links act on. Each one is sent
# behind a backslash, so a reply or an approval review shows exactly as Core wrote it.
_MARKUP = frozenset("\\*_~|`#-.+[]()<>@:")
# Present with a value on anything other than a person's own plain direct message.
_NOT_PLAIN = (
    "guild_id",
    "member",
    "webhook_id",
    "application_id",
    "application",
    "activity",
    "interaction",
    "interaction_metadata",
    "message_reference",
    "message_snapshots",
    "referenced_message",
    "thread",
    "poll",
    "call",
    "role_subscription_data",
    "resolved",
    "components",
    "sticker_items",
    "stickers",
)


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def snowflake(value: object) -> str:
    """A Discord id: a positive decimal string below 2**64, as the API always sends it."""
    if type(value) is str and _SNOWFLAKE.fullmatch(value) and int(value) < 2**64:
        return value
    raise InvalidEvidence("invalid_discord_id")


@dataclass(frozen=True, repr=False)
class Route:
    """One bot's direct-message channel with one exact Discord user."""

    application: str
    bot: str
    chat: str
    user: str

    @classmethod
    def from_route(cls, value, settings) -> Route:
        if set(settings) != SETTINGS_KEYS or settings["transport"] != TRANSPORT:
            raise InvalidEvidence("invalid_settings")
        route = cls(
            snowflake(settings["application_id"]),
            snowflake(settings["bot_id"]),
            snowflake(value.get("chat_id")),
            snowflake(value.get("participant_id")),
        )
        if (
            value.get("account_id") != route.bot
            or value.get("direction") != "incoming"
            or route.user == route.bot
            or route.chat in (route.bot, route.user)
        ):
            raise InvalidEvidence("route_invalid")
        return route


@dataclass(frozen=True, repr=False)
class IncomingText:
    message_id: str
    created_at: datetime
    text: str


def _timestamp(value: object) -> datetime:
    if type(value) is not str or len(value) > 40:
        raise InvalidEvidence("invalid_timestamp")
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        raise InvalidEvidence("invalid_timestamp") from None
    if moment.utcoffset() is None:
        raise InvalidEvidence("invalid_timestamp")
    return moment.astimezone(UTC)


def _integer(value: object) -> bool:
    return type(value) is int


def admit_message(
    message: object, *, route: Route, live_at: datetime, now: datetime
) -> IncomingText:
    """One fresh original plain-text message from the paired user, and nothing else."""
    if type(message) is not dict:
        raise InvalidEvidence("invalid_message")
    author = message.get("author")
    channel_type = message.get("channel_type", DM_CHANNEL)
    if (
        message.get("channel_id") != route.chat
        or not _integer(channel_type)
        or channel_type != DM_CHANNEL
        or type(author) is not dict
        or author.get("id") != route.user
        or author.get("bot", False) is not False
        or author.get("system", False) is not False
    ):
        raise InvalidEvidence("message_route_mismatch")
    kind, flags = message.get("type"), message.get("flags", 0)
    if (
        not _integer(kind)
        or kind != DEFAULT_MESSAGE
        or any(message.get(key) for key in _NOT_PLAIN)
        or message.get("attachments") != []
        or message.get("edited_timestamp") is not None
        or not _integer(flags)
        or flags & ~(SUPPRESS_EMBEDS | SUPPRESS_NOTIFICATIONS)
    ):
        raise InvalidEvidence("non_plain_message")
    message_id = snowflake(message.get("id"))
    created = _timestamp(message.get("timestamp"))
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
    return IncomingText(message_id, created, text)


def outgoing_text(text: str) -> str:
    """Literal text within Discord's limit once escaped; longer text is refused, never cut."""
    escaped = "".join("\\" + c if c in _MARKUP else c for c in text)
    try:
        units = len(escaped.encode("utf-16-le")) // 2
    except UnicodeError:
        raise InvalidEvidence("invalid_text") from None
    if units > MAX_DISCORD_UNITS:
        raise InvalidEvidence("text_too_large")
    return escaped


def user_label(user: object) -> str:
    """ "@handle . Display Name . Discord", or "Display Name . id N . Discord" (middle dots).

    The unique handle leads, and a display name can never imitate one.
    """
    if type(user) is not dict:
        raise InvalidEvidence("invalid_user")
    identity = snowflake(user.get("id"))
    name, text = user.get("global_name"), ""
    if type(name) is str:
        text = "".join(c for c in name if c.isprintable() and c not in "@()" + _DOT)
    display = " ".join(text.split())[:64]
    handle = user.get("username")
    parts = [display] if display else []
    if (
        type(handle) is str
        and _USERNAME.fullmatch(handle)
        and user.get("discriminator", "0") == "0"
    ):
        return f" {_DOT} ".join(["@" + handle, *parts, "Discord"])
    return f" {_DOT} ".join([*parts, "id " + identity, "Discord"])
