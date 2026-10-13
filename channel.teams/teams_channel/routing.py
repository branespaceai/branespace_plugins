"""Pure Teams evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from datetime import datetime

REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
TRANSPORT = "bot_framework"
SETTINGS_KEYS = frozenset(("client_id", "tenant_id", "service_url", "transport"))
SERVICE_HOSTS = frozenset(("smba.trafficmanager.net",))
_GUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_CONVERSATION = re.compile(r"a:[\x21-\x7e]{8,500}")  # A personal chat; groups use 19:
_TEAMS_USER = re.compile(r"29:[\x21-\x7e]{8,500}")
_ACTIVITY_ID = re.compile(r"[A-Za-z0-9:._@;=|-]{1,256}")
_PATH = re.compile(r"/[A-Za-z0-9._~/-]{0,256}")
# Present on anything other than an original personal-chat text message.
_NOT_ORIGINAL = ("replyToId", "value", "valueType", "code", "action", "relatesTo", "speak")


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def guid(value: object) -> str:
    if type(value) is not str or _GUID.fullmatch(value) is None:
        raise InvalidEvidence("invalid_guid")
    return value


def service_url(value: object) -> str:
    """An allowlisted commercial Bot Connector base URL, exactly as Teams gave it."""
    if type(value) is not str or len(value) > 512:
        raise InvalidEvidence("invalid_service_url")
    parts = urllib.parse.urlsplit(value)
    if (
        parts.scheme != "https"
        or parts.hostname not in SERVICE_HOSTS
        or parts.netloc != parts.hostname
        or parts.query
        or parts.fragment
        or _PATH.fullmatch(parts.path) is None
        or not parts.path.endswith("/")
        or ".." in parts.path
    ):
        raise InvalidEvidence("invalid_service_url")
    return value


@dataclass(frozen=True, repr=False)
class Route:
    """One personal chat between this tenant's bot and one exact Entra user."""

    tenant: str
    client: str
    chat: str
    user: str
    service_url: str

    @property
    def account(self) -> str:
        return f"{self.tenant}:{self.client}"

    @classmethod
    def from_route(cls, value, settings) -> Route:
        if set(settings) != SETTINGS_KEYS or settings["transport"] != TRANSPORT:
            raise InvalidEvidence("invalid_settings")
        chat = value.get("chat_id")
        if type(chat) is not str or _CONVERSATION.fullmatch(chat) is None:
            raise InvalidEvidence("route_invalid")
        route = cls(
            guid(settings["tenant_id"]),
            guid(settings["client_id"]),
            chat,
            guid(value.get("participant_id")),
            service_url(settings["service_url"]),
        )
        if value.get("account_id") != route.account or value.get("direction") != "incoming":
            raise InvalidEvidence("route_invalid")
        return route


@dataclass(frozen=True, repr=False)
class IncomingText:
    message_id: str
    created_at: datetime
    text: str


def _personal(activity: object, *, tenant: str, client: str) -> dict:
    """A message to this bot in a personal chat of this tenant; anything else is refused."""
    if type(activity) is not dict or activity.get("type") != "message":
        raise InvalidEvidence("unsupported_activity")
    conversation, sender = activity.get("conversation"), activity.get("from")
    recipient, data = activity.get("recipient"), activity.get("channelData")
    if (
        activity.get("channelId") != "msteams"
        or type(conversation) is not dict
        or conversation.get("conversationType") != "personal"
        or conversation.get("tenantId") != tenant
        or type(conversation.get("id")) is not str
        or _CONVERSATION.fullmatch(conversation["id"]) is None
        or type(recipient) is not dict
        or recipient.get("id") != "28:" + client
        or type(data) is not dict
        or data.get("tenant") != {"id": tenant}
        or type(sender) is not dict
        or type(sender.get("id")) is not str
        or _TEAMS_USER.fullmatch(sender["id"]) is None
    ):
        raise InvalidEvidence("unsupported_activity")
    guid(sender.get("aadObjectId"))
    service_url(activity.get("serviceUrl"))
    return activity


def _label(sender: dict) -> str:
    name = sender.get("name") if type(sender.get("name")) is str else ""
    name = " ".join("".join(c for c in name if c.isprintable() and c not in "·").split())[:64]
    return f"{name or 'Teams user'} · Teams"


def pairable(activity: object, *, tenant: str, client: str) -> dict:
    """The personal chat a verified message came from, as destination facts."""
    activity = _personal(activity, tenant=tenant, client=client)
    sender = activity["from"]
    return {
        "chat": activity["conversation"]["id"],
        "user": sender["aadObjectId"],
        "service_url": activity["serviceUrl"],
        "label": _label(sender),
    }


def admit_activity(
    activity: object, *, route: Route, live_at: datetime, now: datetime
) -> IncomingText:
    """One fresh original text message from the paired user, and nothing else."""
    activity = _personal(activity, tenant=route.tenant, client=route.client)
    if (
        activity["conversation"]["id"] != route.chat
        or activity["from"]["aadObjectId"] != route.user
        or activity["serviceUrl"] != route.service_url
    ):
        raise InvalidEvidence("message_route_mismatch")
    if any(activity.get(key) is not None for key in _NOT_ORIGINAL) or set(
        activity["channelData"]
    ) - {"tenant"}:
        raise InvalidEvidence("non_original_message")
    attachments, entities = activity.get("attachments") or [], activity.get("entities") or []
    if type(attachments) is not list or any(
        type(item) is not dict or item.get("contentType") != "text/html" for item in attachments
    ):
        raise InvalidEvidence("non_original_message")  # Files, cards and quotes are not text.
    if type(entities) is not list or any(
        type(item) is not dict or item.get("type") != "clientInfo" for item in entities
    ):
        raise InvalidEvidence("non_original_message")
    if activity.get("textFormat") not in (None, "plain"):
        raise InvalidEvidence("non_original_message")
    message_id, stamp = activity.get("id"), activity.get("timestamp")
    if type(message_id) is not str or _ACTIVITY_ID.fullmatch(message_id) is None:
        raise InvalidEvidence("invalid_message")
    try:
        if type(stamp) is not str or len(stamp) > 40:
            raise ValueError
        created = datetime.fromisoformat(stamp)
    except ValueError:
        raise InvalidEvidence("message_not_fresh") from None
    if (
        any(value.utcoffset() is None for value in (created, live_at, now))
        or created < live_at
        or not -30 <= (now - created).total_seconds() <= MAX_AGE_SECONDS
    ):
        raise InvalidEvidence("message_not_fresh")
    text = activity.get("text")
    if type(text) is not str or "\0" in text:
        raise InvalidEvidence("invalid_text")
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
