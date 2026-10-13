"""Pure Google Chat evidence checks. Admission here is never an effect grant.

Pub/Sub carries no signature from Google Chat: anyone who can publish to the
topic can shape an event. Admission therefore trusts nothing but exact route
matching, and everything it refuses is dropped, never fatal.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime

REPLY_PREFIX = "[Branespace]"
MAX_TEXT_BYTES = 16_384
MAX_CHAT_BYTES = 32_000  # Chat's limit for one message.
MAX_AGE_SECONDS = 100  # Inside Core's 120-second window, which it rechecks slightly later.
MAX_SKEW_SECONDS = 30
MAX_PUBLISH_GAP_SECONDS = 10
TRANSPORT = "pubsub_pull"
SUBSCRIPTION = "branespace-google-chat"  # The fixed topic and subscription name.
SETTINGS_KEYS = frozenset(("project", "subscription", "transport"))
PROJECT = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")
_ACCOUNT_NAME = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")
SPACE = re.compile(r"spaces/[A-Za-z0-9_-]{1,128}")
USER = re.compile(r"users/[0-9]{1,40}")
MESSAGE = re.compile(r"spaces/[A-Za-z0-9_-]{1,128}/messages/[A-Za-z0-9_.-]{1,200}")
THREAD = re.compile(r"spaces/[A-Za-z0-9_-]{1,128}/threads/[A-Za-z0-9_.-]{1,200}")
# Present on anything other than an original plain-text message from a person.
_NOT_PLAIN = (
    "attachment",
    "attachedGifs",
    "slashCommand",
    "cards",
    "cardsV2",
    "quotedMessageMetadata",
    "deletionMetadata",
    "privateMessageViewer",
)
_NOT_PLAIN_EVENT = ("action", "appCommandMetadata", "dialogEventType")
_JOIN = "\u2060"  # WORD JOINER: zero width, and adds no line-break opportunity.
_JOINS = re.compile(_JOIN + "{2,}")
_INLINE_MARKUP = frozenset("*_~`")
# Every character that some renderer treats as ending a line, not only a newline.
_BREAKS = r"\n\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029"
_LINE_MARKUP = re.compile(rf"(?:\A|(?<=[{_BREAKS}]))([^\S{_BREAKS}]*)(>|[*-](?=\s))")
_DOTS = frozenset(".\u3002\uff0e\uff61")  # IDNA separates domain labels with all four.


class InvalidEvidence(ValueError):
    """A fixed content-free rejection; do not include external values."""


def identity(value: object, pattern: re.Pattern) -> str:
    if type(value) is not str or pattern.fullmatch(value) is None:
        raise InvalidEvidence("invalid_google_identity")
    return value


def service_account_email(value: object, project: str) -> str:
    """name@P.iam.gserviceaccount.com for exactly this project."""
    if type(value) is not str:
        raise InvalidEvidence("invalid_google_identity")
    name, separator, domain = value.partition("@")
    if (
        not separator
        or _ACCOUNT_NAME.fullmatch(name) is None
        or domain != project + ".iam.gserviceaccount.com"
    ):
        raise InvalidEvidence("invalid_google_identity")
    return value


def subscription_path(project: str) -> str:
    return f"projects/{project}/subscriptions/{SUBSCRIPTION}"


def topic_path(project: str) -> str:
    return f"projects/{project}/topics/{SUBSCRIPTION}"


@dataclass(frozen=True, repr=False)
class Route:
    """One Chat app's direct message with one exact Workspace user."""

    account: str  # The service account's email.
    project: str
    chat: str  # spaces/...
    user: str  # users/...

    @property
    def subscription(self) -> str:
        return subscription_path(self.project)

    @classmethod
    def from_route(cls, value, settings) -> Route:
        if (
            set(settings) != SETTINGS_KEYS
            or settings["transport"] != TRANSPORT
            or settings["subscription"] != SUBSCRIPTION
            or type(settings["project"]) is not str
            or PROJECT.fullmatch(settings["project"]) is None
        ):
            raise InvalidEvidence("invalid_settings")
        project = settings["project"]
        route = cls(
            service_account_email(value.get("account_id"), project),
            project,
            identity(value.get("chat_id"), SPACE),
            identity(value.get("participant_id"), USER),
        )
        if value.get("direction") != "incoming":
            raise InvalidEvidence("route_invalid")
        return route


@dataclass(frozen=True, repr=False)
class IncomingText:
    message_id: str
    created_at: datetime
    text: str


def _present(value: object) -> bool:
    return value not in (None, False, "", [], {})


def direct_space(space: object) -> str:
    """A direct message's name; any conflicting space indication is refused.

    Absent fields are never required: only the name must match the route.
    """
    if type(space) is not dict:
        raise InvalidEvidence("direct_message_required")
    modern, legacy = space.get("spaceType"), space.get("type")
    single = space.get("singleUserBotDm")
    if (
        (modern is not None and modern != "DIRECT_MESSAGE")
        or (legacy is not None and legacy != "DM")
        or (single is not None and single is not True)
    ):
        raise InvalidEvidence("direct_message_required")
    return identity(space.get("name"), SPACE)


def timestamp(value: object) -> datetime:
    try:
        if type(value) is not str or not 0 < len(value) <= 64:
            raise ValueError
        created = datetime.fromisoformat(value)
    except ValueError:
        raise InvalidEvidence("message_not_fresh") from None
    if created.utcoffset() is None:
        raise InvalidEvidence("message_not_fresh")
    return created


def _fresh(event: dict, *, published: datetime, live_at: datetime, now: datetime) -> datetime:
    """eventTime, when it and the server-set publishTime are both current and close."""
    created = timestamp(event.get("eventTime"))
    if any(value.utcoffset() is None for value in (published, live_at, now)):
        raise InvalidEvidence("message_not_fresh")
    for stamp in (created, published):
        if (
            stamp < live_at
            or not -MAX_SKEW_SECONDS <= (now - stamp).total_seconds() <= MAX_AGE_SECONDS
        ):
            raise InvalidEvidence("message_not_fresh")
    if abs((created - published).total_seconds()) > MAX_PUBLISH_GAP_SECONDS:
        raise InvalidEvidence("message_not_fresh")
    return created


def _human(user: object, route: Route) -> None:
    if (
        type(user) is not dict
        or user.get("name") != route.user
        or user.get("type") != "HUMAN"
        or user.get("isAnonymous") is True
    ):
        raise InvalidEvidence("message_route_mismatch")


def removed_from(
    event: object, *, route: Route, published: datetime, live_at: datetime, now: datetime
) -> bool:
    """Whether this is a fresh REMOVED_FROM_SPACE for the route's own direct message."""
    if type(event) is not dict or event.get("type") != "REMOVED_FROM_SPACE":
        return False
    if direct_space(event.get("space")) != route.chat:
        raise InvalidEvidence("message_route_mismatch")
    _fresh(event, published=published, live_at=live_at, now=now)
    return True


def admit_event(
    event: object, *, route: Route, published: datetime, live_at: datetime, now: datetime
) -> IncomingText:
    """One fresh classic MESSAGE of plain text from the paired person, and nothing else."""
    if type(event) is not dict or event.get("type") != "MESSAGE":
        raise InvalidEvidence("unsupported_event")  # Add-on envelopes have no top-level type.
    if event.get("isDialogEvent") is True or any(
        _present(event.get(key)) for key in _NOT_PLAIN_EVENT
    ):
        raise InvalidEvidence("unsupported_event")
    if direct_space(event.get("space")) != route.chat:
        raise InvalidEvidence("message_route_mismatch")
    _human(event.get("user"), route)
    message = event.get("message")
    if type(message) is not dict:
        raise InvalidEvidence("invalid_message")
    name = message.get("name")
    if (
        type(name) is not str
        or MESSAGE.fullmatch(name) is None
        or not name.startswith(route.chat + "/messages/")
    ):
        raise InvalidEvidence("message_route_mismatch")
    if "sender" in message:
        sender = message["sender"]
        if (
            type(sender) is not dict
            or sender.get("name") != route.user
            or sender.get("type", "HUMAN") != "HUMAN"
        ):
            raise InvalidEvidence("message_route_mismatch")
    if "space" in message and (
        type(message["space"]) is not dict or message["space"].get("name") != route.chat
    ):
        raise InvalidEvidence("message_route_mismatch")
    if "thread" in message:
        thread = message["thread"].get("name") if type(message["thread"]) is dict else None
        if thread is not None and (
            type(thread) is not str
            or THREAD.fullmatch(thread) is None
            or not thread.startswith(route.chat + "/threads/")
        ):
            raise InvalidEvidence("message_route_mismatch")
    if any(_present(message.get(key)) for key in _NOT_PLAIN):
        raise InvalidEvidence("non_plain_message")  # Files, cards, quotes and commands.
    created = _fresh(event, published=published, live_at=live_at, now=now)
    text = message.get("text")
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
    return IncomingText(name, created, text)


def _label_part(c: str) -> str:
    category = unicodedata.category(c)
    if category[0] in "LN":
        return c
    if category in ("Mn", "Mc") and unicodedata.combining(c) != 1:
        return c  # An accent, but never an overlay such as a combining solidus.
    if category[0] in "PSZ":
        return " "  # Punctuation, symbols and separators of every script.
    return ""  # Controls, format characters (bidi included) and enclosing marks.


def display_name(value: object) -> str:
    """A display name that can never imitate a separator, a handle or a users/ id.

    After NFKC folding only letters, digits, accents and single spaces remain, so
    no dot, slash, at sign or parenthesis look-alike from any script survives.
    Look-alike letters do; the full users/ id beside the name is the only anchor.
    """
    if type(value) is not str:
        return ""
    kept = "".join(_label_part(c) for c in unicodedata.normalize("NFKC", value))
    return " ".join(kept.split())[:64].strip()


def chat_label(name: str, user: str) -> str:
    """ "Name · users/N · Google Chat"; the full users/ id is always shown."""
    identity(user, USER)
    return f"{name} · {user} · Google Chat" if name else f"{user} · Google Chat"


def _break_links(text: str) -> str:
    """No auto-link, so no preview chip: '://' and every dot-like character inside a word."""
    out = []
    for index, c in enumerate(text):
        out.append(c)
        before = text[index - 1] if index else " "
        after = text[index + 1] if index + 1 < len(text) else " "
        if c == ":" and text.startswith("//", index + 1):
            out.append(_JOIN)
        elif c in _DOTS and not before.isspace() and not after.isspace():
            out.append(_JOIN)
    return "".join(out)


def outgoing_text(text: str) -> str:
    """Plain text that Chat renders literally, glyph for glyph; never truncated.

    Chat has no escape syntax, so a zero-width WORD JOINER breaks every markup
    trigger: around each '*', '_', '~' and '`' (which also breaks ``` fences),
    after each '<' (mentions, <url|text> links, custom emoji), inside '](' and
    before a line-leading '>', '*' or '-' (after any line break, and '*' or '-'
    followed by any space). Links are broken the same way. Adjacent joiners are
    merged into one, so a run of markup costs one joiner per character, plus one.
    That this renders literally without a preview has to be verified live.
    """
    try:
        text.encode("utf-8")
    except UnicodeError:
        raise InvalidEvidence("invalid_text") from None
    text = _LINE_MARKUP.sub(lambda match: match.group(1) + _JOIN + match.group(2), text)
    out = []
    for c in _break_links(text):
        if c in _INLINE_MARKUP:
            out.append(_JOIN + c + _JOIN)
        elif c == "<":
            out.append(c + _JOIN)
        else:
            out.append(c)
    result = _JOINS.sub(_JOIN, "".join(out).replace("](", "]" + _JOIN + "("))
    if len(result.encode("utf-8")) > MAX_CHAT_BYTES:
        raise InvalidEvidence("text_too_large")
    return result
