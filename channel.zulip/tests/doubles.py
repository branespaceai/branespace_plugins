"""Synthetic doubles. Tests never contact a Zulip server or read real credentials."""

from __future__ import annotations

import json
import threading
import time
import urllib.parse

SERVER = "https://zulip.example.test"
BOT_USER = 42
USER = 8
OTHER = 9
EMAIL = "branespace-bot@zulip.example.test"
API_KEY = "keyfixture" + "0" * 21 + "k"
QUEUE = "fb67bf8a-c031-47cc-84cf-ed80accacda8"
SETTINGS = {"bot_user_id": BOT_USER, "server_url": SERVER, "transport": "event_queue"}


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def route(**changes) -> dict:
    value = {
        "account_id": str(BOT_USER),
        "chat_id": str(USER),
        "participant_id": str(USER),
        "direction": "incoming",
        "settings_json": canonical(SETTINGS),
    }
    value.update(changes)
    return value


class Secret:
    def __init__(self, value):
        self._value = value

    def reveal(self):
        return self._value


class Connection:
    def __init__(self, settings, secrets):
        self.settings = settings
        self._secrets = secrets

    def require_secret(self, name):
        if name not in self._secrets:
            raise LookupError("secret unavailable")
        return Secret(self._secrets[name])


class Context:
    """Stands in for Core's provider context: one default connection, or none."""

    def __init__(self, *, settings=None, secrets=None, receiver=None, connection_type=None):
        from zulip_channel.provider import CONNECTION_TYPE

        self._settings = {"server_url": SERVER, "bot_email": EMAIL} if settings is None else settings
        self._secrets = {"api_key": API_KEY} if secrets is None else secrets
        self._receiver = receiver
        self._type = connection_type or CONNECTION_TYPE
        self.requested = []

    def require_default_connection(self, connection_type):
        self.requested.append(connection_type)
        if connection_type != self._type:
            raise LookupError("connection unavailable")
        return Connection(self._settings, self._secrets)

    @property
    def channel_receive(self):
        if self._receiver is None:
            raise LookupError("channel receive unavailable")
        return self._receiver


def me(**changes) -> dict:
    value = {
        "result": "success",
        "msg": "",
        "user_id": BOT_USER,
        "email": EMAIL,
        "delivery_email": EMAIL,
        "full_name": "Branespace",
        "is_bot": True,
        "is_active": True,
        "is_admin": False,
        "is_owner": False,
        "is_guest": False,
        "role": 400,
        "avatar_version": 1,
        "timezone": "",
        "date_joined": "2026-12-01T10:00:00+00:00",
    }
    value.update(changes)
    return value


def user(user_id=USER, **changes) -> dict:
    """A user object as GET users/{user_id} returns it under "user"."""
    value = {
        "user_id": user_id,
        "email": "ivan@zulip.example.test",
        "delivery_email": None,
        "full_name": "Ivan Fixture",
        "date_joined": "2026-01-01T10:00:00+00:00",
        "is_active": True,
        "is_owner": False,
        "is_admin": False,
        "is_guest": False,
        "is_bot": False,
        "bot_type": None,
        "bot_owner_id": None,
        "role": 400,
        "timezone": "Europe/Warsaw",
        "avatar_url": None,
        "avatar_version": 1,
        "is_imported_stub": False,
    }
    value.update(changes)
    return value


def bot(**changes) -> dict:
    value = user(
        BOT_USER,
        email=EMAIL,
        delivery_email=EMAIL,
        full_name="Branespace",
        is_bot=True,
        bot_type=1,
        bot_owner_id=USER,
        timezone="",
    )
    value.update(changes)
    return value


def registered(**changes) -> dict:
    value = {
        "result": "success",
        "msg": "",
        "queue_id": QUEUE,
        "idle_queue_timeout_secs": 600,
        "last_event_id": -1,
        "zulip_feature_level": 527,
        "zulip_version": "14.0-dev-fixture",
        "zulip_merge_base": "14.0-dev-fixture",
        "max_message_length": 10_000,
        "event_queue_longpoll_timeout_seconds": 90,
        "realm_name": "Fixture",
    }
    value.update(changes)
    return value


def message(text="Hello", *, message_id=101, timestamp=None, **changes) -> dict:
    """A one-to-one direct message from the paired person to the bot, as events carry it."""
    value = {
        "id": message_id,
        "sender_id": USER,
        "content": text,
        "recipient_id": 77,
        "timestamp": int(time.time()) + 2 if timestamp is None else timestamp,
        "client": "website",
        "subject": "",
        "topic_links": [],
        "is_me_message": False,
        "reactions": [],
        "submessages": [],
        "sender_full_name": "Ivan Fixture",
        "sender_email": "ivan@zulip.example.test",
        "sender_realm_str": "fixture",
        "display_recipient": [
            {"id": BOT_USER, "email": EMAIL, "full_name": "Branespace", "is_mirror_dummy": False},
            {
                "id": USER,
                "email": "ivan@zulip.example.test",
                "full_name": "Ivan Fixture",
                "is_mirror_dummy": False,
            },
        ],
        "type": "private",
        "avatar_url": None,
        "content_type": "text/x-markdown",
    }
    value.update(changes)
    return value


def event(event_id, text="Hello", **changes) -> dict:
    return {"type": "message", "id": event_id, "message": message(text, **changes), "flags": []}


def heartbeat(event_id) -> dict:
    return {"type": "heartbeat", "id": event_id}


class _Each:
    def __init__(self, value):
        self.value = value


def each(*values) -> list:
    """Responses consumed one per call."""
    return [_Each(value) for value in values]


def _fields(url, body):
    query = urllib.parse.urlsplit(url).query
    data = body.decode("ascii") if body is not None else query
    return dict(urllib.parse.parse_qsl(data, keep_blank_values=True, strict_parsing=bool(data)))


class ZulipServer:
    """A fake REST transport routed by "METHOD path"; records every request.

    A response is a JSON value (a dict without "result" gains result success), an
    Exception, a raw (status, body) tuple, or each(...) consumed one per call.
    GET events serves `batches` in order (lists of events, exceptions or raw tuples),
    then a heartbeat after the acknowledged id for every further read.
    """

    def __init__(self, batches=(), **responses):
        self.calls = []
        self._guard = threading.Lock()
        self.batches = list(batches)
        self.responses = {
            "GET users/me": me(),
            f"GET users/{BOT_USER}": {"user": bot()},
            f"GET users/{USER}": {"user": user()},
            "POST register": registered(),
            "DELETE events": {},
            "POST messages": {"id": 501},
        }
        self.responses.update(responses)

    def __call__(self, method, url, headers, body, timeout):
        path = urllib.parse.urlsplit(url).path.removeprefix("/api/v1/")
        key = f"{method} {path}"
        fields = _fields(url, body)
        with self._guard:
            self.calls.append((key, headers, fields, timeout, url))
            if key == "GET events":
                response = self.batches.pop(0) if self.batches else None
            else:
                response = self.responses[key]
                if type(response) is list and response and type(response[0]) is _Each:
                    response = response.pop(0).value
        if key == "GET events":
            response = self._events(response, fields)
        if isinstance(response, Exception):
            raise response
        if isinstance(response, tuple):
            status, value = response
            return status, value if type(value) is bytes else json.dumps(value).encode()
        if type(response) is dict and "result" not in response:
            response = {"result": "success", "msg": "", **response}
        return 200, json.dumps(response).encode()

    @staticmethod
    def _events(item, fields):
        if item is not None:
            return item if isinstance(item, Exception | tuple) else {"events": item}
        time.sleep(0.01)  # A long poll that ends with the server's heartbeat.
        return {"events": [heartbeat(int(fields["last_event_id"]) + 1)]}

    def keys(self):
        with self._guard:
            return [key for key, *_ in self.calls]

    def fields(self, key):
        with self._guard:
            return [fields for name, _, fields, _, _ in self.calls if name == key]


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
