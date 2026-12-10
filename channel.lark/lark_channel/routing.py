"""Pure Lark and Feishu evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
# The send API refuses a rich-text (post) request body over 30 KB with error 230025;
# a longer reply is refused here instead, with headroom under 30 KiB.
MAX_BODY_BYTES = 30_000
MAX_LABEL_CHARACTERS = 64
TRANSPORT = "long_connection"
EVENT_TYPE = "im.message.receive_v1"
# Each platform's Open Platform origin, and the domain its long-connection host must be under.
ORIGINS = {"feishu": "https://open.feishu.cn", "lark": "https://open.larksuite.com"}
SOCKET_DOMAINS = {"feishu": "feishu.cn", "lark": "larksuite.com"}
NAMES = {"feishu": "Feishu", "lark": "Lark"}
SETTINGS_KEYS = frozenset(("app_id", "bot_open_id", "platform", "transport"))
LOCALE = "en_us"  # One language is enough; Lark shows it to every reader.
_APP_ID = re.compile(r"cli_[A-Za-z0-9]{4,64}")
_OPEN_ID = re.compile(r"ou_[A-Za-z0-9]{4,64}")
_MESSAGE_ID = re.compile(r"om_[A-Za-z0-9_-]{4,128}")
_APP_SECRET = re.compile(r"[A-Za-z0-9_-]{16,128}")
_MILLISECONDS = re.compile(r"[1-9][0-9]{0,14}")
# Present and not empty only on a reply, a thread message or a message in a thread.
# Absent, null and empty all mean none; the pages read do not say which Lark sends.
_THREADED = ("root_id", "parent_id", "thread_id")


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def platform(value: object) -> str:
    """lark (open.larksuite.com) or feishu (open.feishu.cn); nothing else."""
    if type(value) is not str or value not in ORIGINS:
        raise InvalidEvidence("invalid_platform")
    return value


def app_id(value: object) -> str:
    """An app id as the developer console shows it: cli_ and letters or digits."""
    if type(value) is not str or _APP_ID.fullmatch(value) is None:
        raise InvalidEvidence("invalid_app_id")
    return value


def open_id(value: object) -> str:
    """A user's or bot's open_id, which is unique to this app: ou_ and letters or digits."""
    if type(value) is not str or _OPEN_ID.fullmatch(value) is None:
        raise InvalidEvidence("invalid_open_id")
    return value


def message_id(value: object) -> str:
    if type(value) is not str or _MESSAGE_ID.fullmatch(value) is None:
        raise InvalidEvidence("invalid_message_id")
    return value


def require_app_secret(value: object) -> str:
    """A well-formed app secret: letters, digits, - or _, so it needs no JSON escaping."""
    if type(value) is not str or _APP_SECRET.fullmatch(value) is None:
        raise ValueError("lark_app_secret_invalid")
    return value


@dataclass(frozen=True, repr=False)
class Route:
    """One app's bot in one-to-one chats with one exact person, on one platform."""

    platform: str
    app_id: str
    bot: str
    user: str

    @property
    def account(self) -> str:
        return self.app_id

    @property
    def chat(self) -> str:
        return self.user

    @classmethod
    def from_route(cls, value, settings) -> Route:
        if set(settings) != SETTINGS_KEYS or settings["transport"] != TRANSPORT:
            raise InvalidEvidence("invalid_settings")
        route = cls(
            platform(settings["platform"]),
            app_id(settings["app_id"]),
            open_id(settings["bot_open_id"]),
            open_id(value.get("participant_id")),
        )
        if (
            value.get("account_id") != route.account
            or value.get("chat_id") != route.chat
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


def message_time(value: object) -> datetime:
    """A message's create_time: milliseconds since the epoch, as decimal text."""
    if type(value) is not str or _MILLISECONDS.fullmatch(value) is None:
        raise InvalidEvidence("invalid_timestamp")
    milliseconds = int(value)
    if milliseconds >= 10**14:
        raise InvalidEvidence("invalid_timestamp")
    seconds, rest = divmod(milliseconds, 1000)
    return datetime.fromtimestamp(seconds, UTC) + timedelta(milliseconds=rest)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _constant(_):
    raise ValueError


def strict_json(value: object) -> object:
    """JSON text without duplicate keys or NaN; InvalidEvidence otherwise."""
    if type(value) is not str:
        raise InvalidEvidence("invalid_json")
    try:
        return json.loads(value, object_pairs_hook=_pairs, parse_constant=_constant)
    except ValueError, RecursionError:
        raise InvalidEvidence("invalid_json") from None


def admit_event(event: object, *, route: Route, live_at: datetime, now: datetime) -> IncomingText:
    """One fresh original text message from the paired person in their chat with the bot."""
    if type(event) is not dict or event.get("schema") != "2.0":
        raise InvalidEvidence("not_an_event")
    header, body = event.get("header"), event.get("event")
    if type(header) is not dict or type(body) is not dict or header.get("event_type") != EVENT_TYPE:
        raise InvalidEvidence("not_a_message")
    sender, message = body.get("sender"), body.get("message")
    if type(sender) is not dict or type(message) is not dict:
        raise InvalidEvidence("not_a_message")
    sender_id = sender.get("sender_id")
    if (
        header.get("app_id") != route.app_id
        or sender.get("sender_type") != "user"
        or type(sender_id) is not dict
        or sender_id.get("open_id") != route.user
    ):
        raise InvalidEvidence("message_route_mismatch")
    if message.get("chat_type") != "p2p":
        raise InvalidEvidence("not_a_direct_message")
    if (
        message.get("message_type") != "text"
        or message.get("mentions") not in (None, [])
        or any(message.get(key) not in (None, "") for key in _THREADED)
    ):
        raise InvalidEvidence("not_original_text")
    identity = message_id(message.get("message_id"))
    created = message_time(message.get("create_time"))
    if (
        any(value.utcoffset() is None for value in (live_at, now))
        or created < live_at
        or not -30 <= (now - created).total_seconds() <= MAX_AGE_SECONDS
    ):
        raise InvalidEvidence("message_not_fresh")
    content = strict_json(message.get("content"))
    if type(content) is not dict or set(content) != {"text"} or type(content["text"]) is not str:
        raise InvalidEvidence("text_required")
    text = content["text"]
    if "\0" in text:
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
    return IncomingText(identity, created, text)


def _control(character: str) -> bool:
    """C0 controls but tab and line feed, DEL and C1 controls."""
    return (character < " " and character not in "\t\n") or "\x7f" <= character <= "\x9f"


def outgoing_content(text: object) -> str:
    """Host text as one plain-text code block, the only element of a rich-text message.

    A code block without a language should show its text as typed, with no
    Markdown, link, mention, style or emoji parsed (not verified on Lark), so that a
    reply cannot hide where a link points.
    The block is a JSON string, not a fence, so no text can end it early. Every
    control character but tab and line feed is refused rather than passed to a
    renderer whose normalization is not documented.
    """
    if type(text) is not str or not text or any(_control(c) for c in text):
        raise InvalidEvidence("invalid_text")
    try:
        text.encode("utf-8")
    except UnicodeError:
        raise InvalidEvidence("invalid_text") from None
    post = {LOCALE: {"content": [[{"tag": "code_block", "text": text}]]}}
    return json.dumps(post, ensure_ascii=False, separators=(",", ":"))


def message_body(user: object, text: object) -> bytes:
    """The whole send request body for one reply to one person; refused, never truncated."""
    body = {"receive_id": open_id(user), "msg_type": "post", "content": outgoing_content(text)}
    data = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(data) > MAX_BODY_BYTES:
        raise InvalidEvidence("text_too_large")
    return data


def _display(value: object) -> str:
    if type(value) is not str:
        return ""
    text = "".join(c if c.isprintable() else " " for c in value if c not in "()")
    return " ".join(text.split())[:MAX_LABEL_CHARACTERS]


def owner_label(app_name: object, user: object, platform_name: object) -> str:
    """ "Creator of App name (ou_...) - Lark": the app's creator, never inferred.

    Reading the person's name would need a contacts scope, so the label shows the
    app's name, which its creator chose, and the creator's open_id in this app.
    """
    name = _display(app_name) or "this app"
    return f"Creator of {name} ({open_id(user)}) - {NAMES[platform(platform_name)]}"
