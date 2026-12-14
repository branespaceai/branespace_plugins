"""Pure Slack evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

SLASH_COMMAND = "/brane"
REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384
MAX_SLACK_TEXT_CHARACTERS = 40_000
TRANSPORT = "socket_mode"
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
SETTINGS_KEYS = frozenset(("app_id", "bot_id", "bot_user_id", "team_id", "transport"))
_ID = re.compile(r"[A-Z][A-Z0-9]{2,31}")
_TS = re.compile(r"([0-9]{9,11})\.([0-9]{6})")
_TRIGGER = re.compile(r"[0-9A-Za-z._-]{8,128}")
# Fields that make a DM event something other than an original top-level text.
_NON_TEXT = (
    "subtype",
    "bot_id",
    "bot_profile",
    "app_id",
    "thread_ts",
    "files",
    "attachments",
    "hidden",
    "edited",
)


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def slack_id(value: object, prefixes: str) -> str:
    if type(value) is not str or _ID.fullmatch(value) is None or value[0] not in prefixes:
        raise InvalidEvidence("invalid_slack_id")
    return value


def account_id(team: str, bot_user: str) -> str:
    return f"{slack_id(team, 'T')}:{slack_id(bot_user, 'UW')}"


@dataclass(frozen=True, repr=False)
class Route:
    """One workspace bot's direct-message channel with one exact human user."""

    team: str
    bot_user: str
    bot: str
    app: str
    chat: str
    user: str

    @property
    def account(self) -> str:
        return account_id(self.team, self.bot_user)

    @classmethod
    def from_route(cls, value, settings) -> Route:
        if set(settings) != SETTINGS_KEYS or settings["transport"] != TRANSPORT:
            raise InvalidEvidence("invalid_settings")
        route = cls(
            slack_id(settings["team_id"], "T"),
            slack_id(settings["bot_user_id"], "UW"),
            slack_id(settings["bot_id"], "B"),
            slack_id(settings["app_id"], "A"),
            slack_id(value.get("chat_id"), "D"),
            slack_id(value.get("participant_id"), "UW"),
        )
        if (
            value.get("account_id") != route.account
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


def slack_time(value: object) -> datetime:
    match = _TS.fullmatch(value) if type(value) is str else None
    if match is None:
        raise InvalidEvidence("invalid_timestamp")
    return datetime.fromtimestamp(int(match[1]), UTC) + timedelta(microseconds=int(match[2]))


def _text(value: object) -> str:
    if type(value) is not str or "\0" in value:
        raise InvalidEvidence("invalid_text")
    # Slack escapes these three characters in message text; nothing else is decoded.
    text = value.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").strip()
    if not text:
        raise InvalidEvidence("empty_text")
    if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
        raise InvalidEvidence("text_too_large")
    if text.startswith(REPLY_PREFIX):
        raise InvalidEvidence("own_reply")
    return text


def admit_event(payload: object, *, route: Route, live_at: datetime, now: datetime) -> IncomingText:
    """One fresh original text message from the paired user in the paired DM."""
    if (
        type(payload) is not dict
        or payload.get("type") != "event_callback"
        or payload.get("team_id") != route.team
        or payload.get("api_app_id") != route.app
    ):
        raise InvalidEvidence("event_route_mismatch")
    event = payload.get("event")
    if (
        type(event) is not dict
        or event.get("type") != "message"
        or event.get("channel_type") != "im"
        or event.get("channel") != route.chat
        or event.get("user") != route.user
        or event.get("team", route.team) != route.team
    ):
        raise InvalidEvidence("event_route_mismatch")
    if any(key in event for key in _NON_TEXT):
        raise InvalidEvidence("non_text_event")
    created = slack_time(event.get("ts"))
    if (
        any(value.utcoffset() is None for value in (live_at, now))
        or created < live_at
        or not -30 <= (now - created).total_seconds() <= MAX_AGE_SECONDS
    ):
        raise InvalidEvidence("message_not_fresh")
    return IncomingText(event["ts"], created, _text(event.get("text")))


def admit_command(payload: object, *, route: Route, now: datetime) -> IncomingText:
    """A /brane command from the paired user in the paired DM, received now.

    Slack sends any message beginning with "/" as a command, so Core's controls
    arrive here: "/brane approve CODE" becomes "/approve CODE". Other text is a
    request. Only Core's exact control shapes are rewritten.
    """
    if type(payload) is not dict or payload.get("command") != SLASH_COMMAND:
        raise InvalidEvidence("unknown_command")
    if (
        payload.get("team_id"),
        payload.get("api_app_id"),
        payload.get("channel_id"),
        payload.get("user_id"),
    ) != (route.team, route.app, route.chat, route.user):
        raise InvalidEvidence("command_route_mismatch")
    if payload.get("is_enterprise_install") not in (None, False, "false"):
        raise InvalidEvidence("command_route_mismatch")
    trigger = payload.get("trigger_id")
    if type(trigger) is not str or _TRIGGER.fullmatch(trigger) is None or now.utcoffset() is None:
        raise InvalidEvidence("invalid_command")
    text = _text(payload.get("text"))
    words = text.removeprefix("/").split()
    verb = words[0].lower() if words else ""
    if (verb in ("status", "cancel", "new") and len(words) == 1) or (
        verb in ("approve", "deny") and len(words) == 2
    ):
        text = "/" + verb + ("" if len(words) == 1 else " " + words[1])
    return IncomingText("slash:" + trigger, now, text)


def outgoing_text(text: str) -> str:
    """Host text displayed literally: Slack mentions, links and entities stay inert."""
    escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if len(escaped) > MAX_SLACK_TEXT_CHARACTERS:
        # Slack would truncate; a partial review or answer must never be sent.
        raise InvalidEvidence("text_too_large")
    return escaped


def user_label(user: object) -> str:
    """A display label from users.info, never inferred when fields are missing."""
    if type(user) is not dict:
        raise InvalidEvidence("invalid_user")
    profile = user.get("profile") if type(user.get("profile")) is dict else {}
    for candidate in (
        profile.get("display_name"),
        profile.get("real_name"),
        user.get("real_name"),
        user.get("name"),
    ):
        if type(candidate) is str:
            name = "".join(c for c in candidate if c.isprintable()).strip()[:80]
            if name:
                return f"{name} · Slack direct message"
    raise InvalidEvidence("invalid_user")
