"""Synthetic doubles. Tests never contact Discord or read real credentials."""

from __future__ import annotations

import json
import threading
import time
from datetime import UTC, datetime, timedelta

APPLICATION, BOT = "1100000000000000001", "1100000000000000002"
USER, CHAT, OTHER = "900000000000000003", "1200000000000000004", "900000000000000009"
TOKEN = "MTEwMDAwMDAwMDAwMDAwMDAwMg.Fixture.fixture-FIXTURE_fixture-0123456789"
SETTINGS = {"application_id": APPLICATION, "bot_id": BOT, "transport": "gateway"}
API = "https://discord.com/api/v10"
GATEWAY_URL = "wss://gateway.discord.gg"
RESUME_URL = "wss://gateway-us-east1-b.discord.gg"
MESSAGES = f"POST /channels/{CHAT}/messages"


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def route(**changes) -> dict:
    value = {
        "account_id": BOT,
        "chat_id": CHAT,
        "participant_id": USER,
        "direction": "incoming",
        "settings_json": canonical(SETTINGS),
    }
    value.update(changes)
    return value


def stamp(moment=None, *, ahead=2.0) -> str:
    """Discord's ISO 8601 timestamp, by default just after any listener went live."""
    moment = moment or datetime.now(UTC) + timedelta(seconds=ahead)
    return moment.isoformat(timespec="microseconds")


def owner(user=USER, **changes) -> dict:
    value = {
        "id": user,
        "username": "ivan.fixture",
        "global_name": "Ivan Fixture",
        "discriminator": "0",
        "flags": 0,
    }
    value.update(changes)
    return value


def message(message_id="1300000000000000100", text="Hello", *, user=USER, **changes) -> dict:
    """A plain direct message, shaped like a Gateway MESSAGE_CREATE payload."""
    value = {
        "id": message_id,
        "channel_id": CHAT,
        "channel_type": 1,
        "author": {"id": user, "username": "ivan.fixture", "discriminator": "0"},
        "content": text,
        "timestamp": stamp(),
        "edited_timestamp": None,
        "tts": False,
        "mention_everyone": False,
        "mentions": [],
        "mention_roles": [],
        "attachments": [],
        "embeds": [],
        "components": [],
        "referenced_message": None,
        "pinned": False,
        "type": 0,
        "flags": 0,
        "nonce": "1300000000000000099",
    }
    value.update(changes)
    return value


class Secret:
    def __init__(self, value):
        self._value = value

    def reveal(self):
        return self._value


class Connection:
    def __init__(self, secrets):
        self._secrets = secrets

    def require_secret(self, name):
        if name not in self._secrets:
            raise LookupError("secret unavailable")
        return Secret(self._secrets[name])


class Context:
    """Stands in for Core's provider context: one default connection, or none."""

    def __init__(self, *, secrets=None, receiver=None, connection_type=None):
        from discord_channel.provider import CONNECTION_TYPE

        self._secrets = {"bot_token": TOKEN} if secrets is None else secrets
        self._receiver = receiver
        self._type = connection_type or CONNECTION_TYPE
        self.requested = []

    def require_default_connection(self, connection_type):
        self.requested.append(connection_type)
        if connection_type != self._type:
            raise LookupError("connection unavailable")
        return Connection(self._secrets)

    @property
    def channel_receive(self):
        if self._receiver is None:
            raise LookupError("channel receive unavailable")
        return self._receiver


def _defaults():
    return {
        "GET /users/@me": {
            "id": BOT,
            "username": "brane_fixture",
            "discriminator": "0",
            "bot": True,
        },
        "GET /applications/@me": {
            "id": APPLICATION,
            "name": "Brane",
            "bot_public": False,
            "bot": {"id": BOT, "username": "brane_fixture"},
            "owner": owner(),
            "team": None,
        },
        "GET /gateway/bot": {
            "url": GATEWAY_URL,
            "shards": 1,
            "session_start_limit": {
                "total": 1000,
                "remaining": 999,
                "reset_after": 14_400_000,
                "max_concurrency": 1,
            },
        },
        "POST /users/@me/channels": {
            "id": CHAT,
            "type": 1,
            "last_message_id": None,
            "recipients": [owner()],
        },
        MESSAGES: {
            "id": "1300000000000000500",
            "channel_id": CHAT,
            "author": {"id": BOT, "bot": True},
            "content": "x",
            "type": 0,
        },
    }


class DiscordApi:
    """A fake HTTP transport routed by "METHOD /path"; records every request.

    A response is a JSON object, an Exception, a raw (status, headers[, body]) tuple
    or a list consumed one per call.
    """

    def __init__(self, responses=None):
        self.calls = []
        self.responses = _defaults()
        self.responses.update(responses or {})
        self._guard = threading.Lock()

    def __call__(self, method, url, headers, body, timeout):
        key = method + " " + url.removeprefix(API)
        with self._guard:
            self.calls.append(
                (key, dict(headers), None if body is None else json.loads(body), timeout)
            )
            response = self.responses[key]
            if type(response) is list:
                if not response:
                    raise AssertionError("unexpected " + key)
                response = response.pop(0)
        if isinstance(response, Exception):
            raise response
        if isinstance(response, tuple):
            return response if len(response) == 3 else (*response, b"")
        return 200, {}, json.dumps(response).encode()

    def keys(self):
        with self._guard:
            return [key for key, _, _, _ in self.calls]


def ready(seq=1, *, user=BOT, application=APPLICATION, **changes) -> dict:
    data = {
        "v": 10,
        "user": {"id": user, "bot": True, "username": "brane_fixture"},
        "guilds": [],
        "session_id": "0123456789abcdef0123456789abcdef",
        "resume_gateway_url": RESUME_URL,
        "application": {"id": application, "flags": 0},
    }
    data.update(changes)
    return {"op": 0, "s": seq, "t": "READY", "d": data}


def dispatch(seq, kind, data=None) -> dict:
    return {"op": 0, "s": seq, "t": kind, "d": data}


class FakeSocket:
    """An in-memory Gateway connection: scripted inbound payloads, recorded sends.

    "LOSS" in the script drops the connection; every close is logged with its code.
    """

    def __init__(self, inbound=(), *, interval=41_250, hello=True, log=None):
        from discord_channel.websocket import WebSocketClosed

        self._closed_error = WebSocketClosed
        self.inbound = [json.dumps({"op": 10, "d": {"heartbeat_interval": interval}})]
        if not hello:
            self.inbound = []
        self.inbound += [item if isinstance(item, str) else json.dumps(item) for item in inbound]
        self.sent, self.codes, self.closed = [], [], False
        self.log = log if log is not None else []
        self._guard = threading.Lock()

    def receive(self, *, timeout):
        with self._guard:
            if self.closed:
                raise self._closed_error("socket_closed")
            if self.inbound:
                item = self.inbound.pop(0)
                if item == "LOSS":
                    self.closed = True
                    raise self._closed_error("socket_lost")
                return item
        time.sleep(min(timeout, 0.01))
        return None

    def send_text(self, text):
        with self._guard:
            if self.closed:
                raise self._closed_error("socket_closed")
            self.sent.append(json.loads(text))

    def close(self, code=1000):
        with self._guard:
            self.codes.append(code)
            self.log.append(("close", code))
            self.closed = True


class Connector:
    """Hands out scripted sockets in order and records every opened URL."""

    def __init__(self, *sockets, log=None):
        self.sockets, self.opened = list(sockets), []
        self.log = log if log is not None else []

    def __call__(self, url, *, timeout):
        from discord_channel.websocket import WebSocketClosed

        self.opened.append(url)
        self.log.append(("open", url))
        if not self.sockets:
            raise WebSocketClosed("socket_unreachable")
        return self.sockets.pop(0)


class Clock:
    """A monotonic clock the test advances by hand."""

    def __init__(self, now=1_000.0):
        self.now = now

    def __call__(self):
        return self.now


class Receiver:
    context_id = "channel.receive.context.v1"

    def __init__(self, *, stop_after=1, deadline=5.0):
        self.offered = []
        self.stop_after = stop_after
        self._deadline = time.monotonic() + deadline

    @property
    def active(self):
        return len(self.offered) < self.stop_after and time.monotonic() < self._deadline

    def offer(self, message):
        self.offered.append(message)
