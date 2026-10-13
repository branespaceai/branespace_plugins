"""Pure transport evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

COMMAND_PREFIX = "!brane"
REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def _identity(value: object, *, maximum: int = 512) -> str:
    if type(value) is not str or not value or len(value) > maximum:
        raise InvalidEvidence("invalid_identity")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise InvalidEvidence("invalid_identity")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise InvalidEvidence("invalid_identity") from None
    return value


def normalize_handle(value: object) -> str:
    text = _identity(value).strip()
    if re.fullmatch(r"[^\s@]+@[^\s@]+", text):
        return text.casefold()
    phone = re.sub(r"[ ().-]", "", text)
    if re.fullmatch(r"\+[1-9][0-9]{5,14}", phone):
        return phone
    raise InvalidEvidence("invalid_participant")


@dataclass(frozen=True, repr=False)
class Route:
    chat_id: int
    chat_guid: str
    participant: str
    account_id: str
    account_login: str
    mode: str

    @classmethod
    def from_chat(cls, chat: object, *, mode: str) -> Route:
        if type(chat) is not dict or mode not in ("self", "incoming"):
            raise InvalidEvidence("invalid_route")
        chat_id = chat.get("id")
        if type(chat_id) is not int or not 0 < chat_id < 2**63:
            raise InvalidEvidence("invalid_chat_id")
        guid = _identity(chat.get("guid"))
        # imsg supports neutral native GUIDs for direct iMessage chats too.
        # Keep the original GUID as authority; never rewrite it for sending.
        parts = guid.split(";")
        if (
            len(parts) != 3 or parts[0] not in ("iMessage", "any") or parts[1] != "-"
            or chat.get("service") != "iMessage"
            or chat.get("is_group") is not False
        ):
            raise InvalidEvidence("direct_imessage_required")
        people = chat.get("participants")
        if type(people) is not list or len(people) != 1:
            raise InvalidEvidence("single_participant_required")
        participant = normalize_handle(people[0])
        if normalize_handle(parts[2]) != participant:
            raise InvalidEvidence("route_participant_mismatch")
        if normalize_handle(chat.get("identifier")) != participant:
            raise InvalidEvidence("route_participant_mismatch")
        return cls(
            chat_id,
            guid,
            participant,
            _identity(chat.get("account_id")),
            _identity(chat.get("account_login")),
            mode,
        )

    def require_current(self, chat: object) -> None:
        if Route.from_chat(chat, mode=self.mode) != self:
            raise InvalidEvidence("route_changed")


@dataclass(frozen=True, repr=False)
class IncomingText:
    message_guid: str
    created_at: datetime
    text: str


def admit_text(
    message: object,
    *,
    route: Route,
    observed_chat: object,
    enabled_at: datetime,
    now: datetime,
) -> IncomingText:
    """Validate a fresh observation; the host separately fences generation/dedup."""
    route.require_current(observed_chat)
    if type(message) is not dict:
        raise InvalidEvidence("invalid_message")
    if (
        type(message.get("chat_id")) is not int
        or message["chat_id"] != route.chat_id
        or message.get("chat_guid") != route.chat_guid
        or message.get("is_group") is not False
    ):
        raise InvalidEvidence("message_route_mismatch")
    people = message.get("participants")
    if (
        type(people) is not list
        or len(people) != 1
        or normalize_handle(people[0]) != route.participant
    ):
        raise InvalidEvidence("message_participant_mismatch")
    direction = message.get("is_from_me")
    if type(direction) is not bool or direction != (route.mode == "self"):
        raise InvalidEvidence("message_direction_mismatch")
    if route.mode == "incoming" and normalize_handle(message.get("sender")) != route.participant:
        raise InvalidEvidence("message_sender_mismatch")
    guid = _identity(message.get("guid"))
    reaction = message.get("is_reaction")
    if (reaction is not None and reaction is not False) or "poll" in message:
        raise InvalidEvidence("non_text_event")
    if any(message.get(key) is not None for key in (
        "reply_to_guid", "thread_originator_guid", "reply_to_text", "reply_to_sender",
    )) or message.get("is_forwarded", False) is not False:
        raise InvalidEvidence("quoted_or_forwarded_event")
    if message.get("attachments") != []:
        raise InvalidEvidence("attachments_unavailable")
    try:
        created = datetime.fromisoformat(_identity(message.get("created_at"), maximum=64))
        if any(item.utcoffset() is None for item in (created, enabled_at, now)):
            raise ValueError
        age = (now - created).total_seconds()
        if created < enabled_at or not -30 <= age <= 120:
            raise ValueError
    except TypeError, ValueError, OverflowError:
        raise InvalidEvidence("message_not_fresh") from None
    text = message.get("text")
    if type(text) is not str or not text.strip() or "\x00" in text:
        raise InvalidEvidence("invalid_text")
    try:
        if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
            raise InvalidEvidence("text_too_large")
    except UnicodeError:
        raise InvalidEvidence("invalid_text") from None
    text = text.strip()
    if text.startswith(REPLY_PREFIX):
        raise InvalidEvidence("own_reply")
    if route.mode == "self":
        if not text.startswith(COMMAND_PREFIX + " "):
            raise InvalidEvidence("command_prefix_required")
    return IncomingText(guid, created, text)


@dataclass(frozen=True)
class ParsedInput:
    kind: str
    value: str = field(default="", repr=False)


def parse_input(text: str) -> ParsedInput:
    """Parse control syntax only. No consent is validated or consumed here."""
    command = text
    if text.startswith(COMMAND_PREFIX + " "):
        command = text[len(COMMAND_PREFIX) + 1 :].strip()
    if not command.startswith("/"):
        if not command:
            raise InvalidEvidence("empty_goal")
        return ParsedInput("message", command)
    command = command[1:]
    verb, _, rest = command.partition(" ")
    if verb in ("approve", "deny"):
        if not re.fullmatch(r"[A-HJ-NP-Z2-9]{8}", rest):
            raise InvalidEvidence("invalid_approval_code")
        return ParsedInput(verb, rest)
    if verb in ("status", "cancel", "new"):
        if rest:
            raise InvalidEvidence("invalid_control")
        return ParsedInput(verb)
    if not command:
        raise InvalidEvidence("empty_goal")
    raise InvalidEvidence("unknown_control")
