"""Pure Signal evidence checks. Admission here is never an effect grant."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime

COMMAND_PREFIX = "!brane"
REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
_ACI = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_NUMBER = re.compile(r"\+[1-9][0-9]{6,14}")
# signal-cli's sent-transcript fields. A plain original Note to Self text carries only
# these; link previews and text styles are display metadata of the same text.
_TEXT_FIELDS = frozenset(
    (
        "destination",
        "destinationNumber",
        "destinationUuid",
        "timestamp",
        "message",
        "expiresInSeconds",
        "hasProfileKey",
        "previews",
        "textStyles",
    )
)
_FALSE_FLAGS = frozenset(("viewOnce", "isExpirationUpdate", "isEndSession", "isProfileKeyUpdate"))
_EMPTY_LISTS = frozenset(("attachments", "mentions", "contacts"))
# Anything else (quotes, reactions, edits, stickers, polls, payments, deletions, groups,
# stories, pins) makes the message something other than a request.


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def signal_aci(value: object) -> str:
    """A Signal account identifier (ACI) in signal-cli's canonical lowercase UUID form."""
    if type(value) is not str or _ACI.fullmatch(value) is None:
        raise InvalidEvidence("invalid_aci")
    return value


def signal_number(value: object) -> str | None:
    """An E.164 number, or None for an account without one."""
    if value is None:
        return None
    if type(value) is not str or _NUMBER.fullmatch(value) is None:
        raise InvalidEvidence("invalid_number")
    return value


def note_to_self_label(number: str | None) -> str:
    return f"Note to Self ({number})" if number else "Note to Self (Signal)"


@dataclass(frozen=True, repr=False)
class Route:
    """The linked account's own Note to Self, the only pairable route."""

    account: str

    @classmethod
    def from_route(cls, value) -> Route:
        account = signal_aci(value.get("account_id"))
        if (
            value.get("chat_id") != account
            or value.get("participant_id") != account
            or value.get("direction") != "self"
        ):
            raise InvalidEvidence("note_to_self_required")
        return cls(account)


@dataclass(frozen=True, repr=False)
class IncomingText:
    message_id: str
    created_at: datetime
    text: str


def may_be_note_to_self(params: object, account: str) -> bool:
    """Whether a notification could be this account's own Note to Self, checked cheaply on
    the plugin's thread that reads signal-cli's output. Receipts, typing, other people's
    messages and transcripts of messages sent to others are dropped there, so a burst of
    them cannot fill RpcClient's bounded notification queue and end intake.
    `admit_message` still checks everything."""
    result = params.get("result") if type(params) is dict else None
    envelope = result.get("envelope") if type(result) is dict else None
    sync = envelope.get("syncMessage") if type(envelope) is dict else None
    sent = sync.get("sentMessage") if type(sync) is dict else None
    return (
        type(sent) is dict
        and envelope.get("sourceUuid") == account
        and sent.get("destinationUuid") == account
    )


def _sent_message(params: object, *, route: Route, number: str | None) -> dict:
    """The sent transcript of a message this account wrote to itself, or a rejection."""
    if (
        type(params) is not dict
        or set(params) != {"subscription", "result"}
        or type(params["subscription"]) is not int
    ):
        raise InvalidEvidence("unsupported_notification")
    result = params["result"]
    # An "exception" beside the envelope means signal-cli could not read it cleanly.
    if type(result) is not dict or set(result) != {"envelope", "account"}:
        raise InvalidEvidence("unsupported_notification")
    if type(result["account"]) is not str or result["account"] not in (route.account, number):
        raise InvalidEvidence("message_route_mismatch")
    envelope = result["envelope"]
    if type(envelope) is not dict or envelope.get("sourceUuid") != route.account:
        raise InvalidEvidence("message_route_mismatch")
    kinds = ("dataMessage", "editMessage", "storyMessage", "callMessage", "receiptMessage")
    if any(envelope.get(kind) is not None for kind in kinds + ("typingMessage",)):
        raise InvalidEvidence("non_original_message")
    sync = envelope.get("syncMessage")
    if (
        type(sync) is not dict
        or set(sync) != {"sentMessage"}
        or type(sync["sentMessage"]) is not dict
    ):
        raise InvalidEvidence("non_original_message")
    message = sync["sentMessage"]
    if message.get("destinationUuid") != route.account or message.get("destinationNumber") not in (
        None,
        number,
    ):
        raise InvalidEvidence("message_route_mismatch")
    if message.get("destination") not in (None, route.account, number):
        raise InvalidEvidence("message_route_mismatch")
    for key, value in message.items():
        if key in _TEXT_FIELDS:
            continue
        if key in _FALSE_FLAGS and (value is None or value is False):
            continue
        if key in _EMPTY_LISTS and (value is None or value == []):
            continue
        if value is not None:
            raise InvalidEvidence("non_original_message")
    expires = message.get("expiresInSeconds")
    if expires is not None and (type(expires) is not int or expires != 0):
        # Disappearing messages must not become canonical history.
        raise InvalidEvidence("disappearing_message")
    if message.get("hasProfileKey") is not None and type(message["hasProfileKey"]) is not bool:
        raise InvalidEvidence("non_original_message")
    return message


def admit_message(
    params: object, *, route: Route, number: str | None, live_at: datetime, now: datetime
) -> IncomingText:
    """One fresh original Note to Self request; Core separately fences generation/dedup."""
    message = _sent_message(params, route=route, number=number)
    timestamp = message.get("timestamp")
    if type(timestamp) is not int or not 0 < timestamp < 2**53:
        raise InvalidEvidence("message_not_fresh")
    created = datetime.fromtimestamp(timestamp / 1000, UTC)
    if (
        any(value.utcoffset() is None for value in (live_at, now))
        or created < live_at
        or not -30 <= (now - created).total_seconds() <= MAX_AGE_SECONDS
    ):
        raise InvalidEvidence("message_not_fresh")
    text = message.get("message")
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
    return IncomingText(str(timestamp), created, goal)
