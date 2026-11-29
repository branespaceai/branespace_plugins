"""Pure Mattermost evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import ipaddress
import json
import re
import urllib.parse
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384
# Mattermost's documented message limit, counted in Unicode code points.
MAX_POST_CHARACTERS = 16_383
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
MAX_URL_CHARACTERS = 2_048
MAX_POST_JSON_CHARACTERS = 1_048_576
TRANSPORT = "websocket"
SETTINGS_KEYS = frozenset(("bot_user_id", "server_url", "transport"))
DIRECT_CHANNEL = "D"
_ID = re.compile(r"[a-z0-9]{26}")
TOKEN = re.compile(r"[a-z0-9]{26}")
_USERNAME = re.compile(r"[a-z0-9._-]{1,64}")
_HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_PATH_SEGMENT = re.compile(r"[A-Za-z0-9._~-]+")
_BACKTICKS = re.compile(r"`+")
# Post properties that mark integration, bot, plugin, attached or forwarded content.
_NOT_AUTHORED = frozenset(
    (
        "attachments",
        "card",
        "from_bot",
        "from_oauth_app",
        "from_plugin",
        "from_webhook",
        "override_icon_emoji",
        "override_icon_url",
        "override_username",
        "previewed_post",
        "webhook_display_name",
    )
)
_NOT_AUTHORED_PREFIXES = ("from_", "override_")
# Link previews the server adds to ordinary text; attachments and permalinks are refused.
_TEXT_EMBEDS = frozenset(("image", "link", "opengraph"))


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def _zero(value: object) -> bool:
    return type(value) is int and value == 0


def mattermost_id(value: object) -> str:
    """A 26-character Mattermost id, as the server generates them."""
    if type(value) is not str or _ID.fullmatch(value) is None:
        raise InvalidEvidence("invalid_mattermost_id")
    return value


def require_token(value: object) -> str:
    """A well-formed access token; checked before anything is sent."""
    if type(value) is not str or TOKEN.fullmatch(value) is None:
        raise ValueError("mattermost_token_invalid")
    return value


def server_url(value: object) -> str:
    """The canonical https base URL of one Mattermost server; nothing else is accepted.

    No plain http, userinfo, query, fragment, percent-encoding or relative segment.
    A subpath such as https://example.com/mattermost is kept; port 443 is dropped.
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
    if parts.scheme != "https" or not host or port == 0:
        raise InvalidEvidence("invalid_server_url")
    if ":" in host:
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
    path = parts.path.rstrip("/")
    if path and (
        not path.startswith("/")
        or any(
            segment in (".", "..") or _PATH_SEGMENT.fullmatch(segment) is None
            for segment in path[1:].split("/")
        )
    ):
        raise InvalidEvidence("invalid_server_url")
    return f"https://{netloc}{path}"


def dm_name(first: str, second: str) -> str:
    """A direct channel's name: both user ids in sorted order, joined by two underscores."""
    return "__".join(sorted((first, second)))


@dataclass(frozen=True, repr=False)
class Route:
    """One bot's direct-message channel with one exact person on one server."""

    server: str
    bot_user: str
    chat: str
    user: str

    @classmethod
    def from_route(cls, value, settings) -> Route:
        if set(settings) != SETTINGS_KEYS or settings["transport"] != TRANSPORT:
            raise InvalidEvidence("invalid_settings")
        server = settings["server_url"]
        if server_url(server) != server:
            raise InvalidEvidence("invalid_settings")
        route = cls(
            server,
            mattermost_id(settings["bot_user_id"]),
            mattermost_id(value.get("chat_id")),
            mattermost_id(value.get("participant_id")),
        )
        if (
            value.get("account_id") != route.bot_user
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


def post_time(value: object) -> datetime:
    """A post timestamp: milliseconds since the epoch, kept exactly."""
    if type(value) is not int or not 0 < value < 2**53:
        raise InvalidEvidence("invalid_timestamp")
    return datetime.fromtimestamp(value // 1000, UTC) + timedelta(milliseconds=value % 1000)


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError
        result[key] = value
    return result


def _constant(_):
    raise ValueError


def json_object(value: object) -> dict:
    """The JSON object a WebSocket event carries as a string; duplicates are refused."""
    if type(value) is not str or len(value) > MAX_POST_JSON_CHARACTERS:
        raise InvalidEvidence("invalid_post")
    try:
        decoded = json.loads(value, object_pairs_hook=_pairs, parse_constant=_constant)
    except ValueError, RecursionError:
        raise InvalidEvidence("invalid_post") from None
    if type(decoded) is not dict:
        raise InvalidEvidence("invalid_post")
    return decoded


def _authored(post: dict) -> bool:
    """Whether a post is an original top-level text, without integration or file content."""
    props, metadata = post.get("props"), post.get("metadata")
    if (
        post.get("type") != ""
        or post.get("root_id") != ""
        or not _zero(post.get("edit_at"))
        or not _zero(post.get("delete_at"))
        or post.get("file_ids") not in (None, [])
        or post.get("remote_id") not in (None, "")
        or (props is not None and type(props) is not dict)
        or (metadata is not None and type(metadata) is not dict)
    ):
        return False
    for key in props or ():
        if type(key) is not str or key in _NOT_AUTHORED or key.startswith(_NOT_AUTHORED_PREFIXES):
            return False
    if metadata:
        embeds = metadata.get("embeds")
        if metadata.get("files") or (
            embeds is not None
            and (
                type(embeds) is not list
                or any(type(item) is not dict or item.get("type") not in _TEXT_EMBEDS for item in embeds)
            )
        ):
            return False
    return True


def admit_event(event: object, *, route: Route, live_at: datetime, now: datetime) -> IncomingText:
    """One fresh original text post by the paired person in the paired direct channel."""
    if type(event) is not dict or event.get("event") != "posted":
        raise InvalidEvidence("not_a_post")
    data, broadcast = event.get("data"), event.get("broadcast")
    if (
        type(data) is not dict
        or type(broadcast) is not dict
        or broadcast.get("channel_id") != route.chat
        or data.get("channel_type") != DIRECT_CHANNEL
        or data.get("channel_name") != dm_name(route.bot_user, route.user)
    ):
        raise InvalidEvidence("post_route_mismatch")
    if "otherFile" in data or "image" in data:
        raise InvalidEvidence("not_text")
    post = json_object(data.get("post"))
    if post.get("channel_id") != route.chat or post.get("user_id") != route.user:
        raise InvalidEvidence("post_route_mismatch")
    if not _authored(post):
        raise InvalidEvidence("not_original_text")
    message_id = mattermost_id(post.get("id"))
    created = post_time(post.get("create_at"))
    if (
        any(value.utcoffset() is None for value in (live_at, now))
        or created < live_at
        or not -30 <= (now - created).total_seconds() <= MAX_AGE_SECONDS
    ):
        raise InvalidEvidence("post_not_fresh")
    text = post.get("message")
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


def outgoing_message(text: object) -> str:
    """Host text as one fenced code block, so Markdown, links, mentions and emoji stay literal.

    The fence is longer than any run of backticks in the text, so no line can close
    it early. A message over Mattermost's limit is refused, never truncated.
    """
    if type(text) is not str or not text or "\0" in text:
        raise InvalidEvidence("invalid_text")
    try:
        text.encode("utf-8")
    except UnicodeError:
        raise InvalidEvidence("invalid_text") from None
    longest = max((len(run) for run in _BACKTICKS.findall(text)), default=0)
    fence = "`" * max(3, longest + 1)
    message = f"{fence}\n{text}\n{fence}"
    if len(message) > MAX_POST_CHARACTERS:
        raise InvalidEvidence("text_too_large")
    return message


def direct_peer(channel: object, bot_user: str) -> tuple[str, str, int]:
    """(channel id, other user id, last post time) of the bot's direct channel with someone."""
    if (
        type(channel) is not dict
        or channel.get("type") != DIRECT_CHANNEL
        or not _zero(channel.get("delete_at"))
    ):
        raise InvalidEvidence("direct_channel_required")
    chat, name = mattermost_id(channel.get("id")), channel.get("name")
    if type(name) is not str:
        raise InvalidEvidence("direct_channel_required")
    first, _, second = name.partition("__")
    first, second = mattermost_id(first), mattermost_id(second)
    if first == second or bot_user not in (first, second) or name != dm_name(first, second):
        raise InvalidEvidence("direct_channel_required")
    last = channel.get("last_post_at")
    return chat, second if first == bot_user else first, last if type(last) is int else 0


def _display(value: object) -> str:
    if type(value) is not str:
        return ""
    text = "".join(c for c in value if c.isprintable() and c not in "@()")
    return " ".join(text.split())[:64]


def person_label(user: object, user_id: str) -> str:
    """ "@username (Nickname) - Mattermost" for one active local person, never inferred.

    Anyone on the server can message the bot under any nickname, so the unique
    username leads and a nickname can never imitate one.
    """
    if (
        type(user) is not dict
        or user.get("id") != user_id
        or not _zero(user.get("delete_at"))
        or user.get("is_bot", False) is not False
        or user.get("remote_id") not in (None, "")
    ):
        raise InvalidEvidence("person_required")
    username = user.get("username")
    if type(username) is not str or _USERNAME.fullmatch(username) is None:
        raise InvalidEvidence("person_required")
    names = [value for value in (user.get("first_name"), user.get("last_name")) if type(value) is str]
    display = _display(user.get("nickname")) or _display(" ".join(names))
    return f"@{username} ({display}) - Mattermost" if display else f"@{username} - Mattermost"
