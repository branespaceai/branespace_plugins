"""Synthetic doubles. Tests never contact a Mattermost server or read real credentials."""

from __future__ import annotations

import json
import threading
import time

SERVER = "https://chat.example.test"
BOT_USER = "b0tuserfixture00000000000a"
USER = "humanfixture00000000000001"
OTHER = "otherfixture00000000000002"
CHAT = "dmchannelfixture0000000003"
TOKEN = "tokenfixture0000000000000t"
SETTINGS = {"bot_user_id": BOT_USER, "server_url": SERVER, "transport": "websocket"}


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def dm_name(first, second) -> str:
    return "__".join(sorted((first, second)))


def route(**changes) -> dict:
    value = {
        "account_id": BOT_USER,
        "chat_id": CHAT,
        "participant_id": USER,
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
        from mattermost_channel.provider import CONNECTION_TYPE

        self._settings = {"server_url": SERVER} if settings is None else settings
        self._secrets = {"bot_token": TOKEN} if secrets is None else secrets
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


def person(user=USER, **changes) -> dict:
    value = {
        "id": user,
        "username": "ivan.fixture",
        "nickname": "Ivan",
        "first_name": "Ivan",
        "last_name": "Fixture",
        "delete_at": 0,
        "roles": "system_user",
    }
    value.update(changes)
    return value


def direct(chat=CHAT, user=USER, **changes) -> dict:
    value = {
        "id": chat,
        "type": "D",
        "name": dm_name(BOT_USER, user),
        "team_id": "",
        "delete_at": 0,
        "last_post_at": 1_790_000_000_000,
    }
    value.update(changes)
    return value


class MattermostApi:
    """A fake REST transport routed by (method, path); records every request.

    A response is a JSON value, an Exception, a raw (status, body) tuple, or a list
    consumed one per call.
    """

    def __init__(self, **responses):
        self.calls = []
        self._guard = threading.Lock()
        self.responses = {
            "GET users/me": {"id": BOT_USER, "username": "branespace", "is_bot": True,
                             "delete_at": 0},
            "GET users/me/channels": [direct()],
            "POST users/ids": [person()],
            "POST posts": (201, {"id": "postfixture000000000000001", "channel_id": CHAT,
                                 "user_id": BOT_USER, "message": "x"}),
        }
        self.responses.update(responses)

    def __call__(self, method, url, headers, body, timeout):
        path = url.removeprefix(SERVER + "/api/v4/")
        key = f"{method} {path}"
        with self._guard:
            self.calls.append((key, headers, None if body is None else json.loads(body), timeout))
            response = self.responses[key]
            if type(response) is list and response and type(response[0]) is _Each:
                response = response.pop(0).value
        if isinstance(response, Exception):
            raise response
        if isinstance(response, tuple):
            status, value = response
            return status, value if type(value) is bytes else json.dumps(value).encode()
        return 200, json.dumps(response).encode()

    def keys(self):
        with self._guard:
            return [key for key, _, _, _ in self.calls]

    def bodies(self, key):
        with self._guard:
            return [body for name, _, body, _ in self.calls if name == key]


class _Each:
    def __init__(self, value):
        self.value = value


def each(*values) -> list:
    """Responses consumed one per call."""
    return [_Each(value) for value in values]


def post(text="Hello", *, post_id="postfixture000000000000002", created=None, **changes) -> dict:
    value = {
        "id": post_id,
        "create_at": int(time.time() * 1000) + 2_000 if created is None else created,
        "update_at": 0,
        "edit_at": 0,
        "delete_at": 0,
        "is_pinned": False,
        "user_id": USER,
        "channel_id": CHAT,
        "root_id": "",
        "original_id": "",
        "message": text,
        "type": "",
        "props": {},
        "hashtags": "",
        "file_ids": [],
        "pending_post_id": USER + ":1790000000000",
        "reply_count": 0,
        "last_reply_at": 0,
        "participants": None,
        "metadata": {},
    }
    value.update(changes)
    return value


def posted(seq, text="Hello", *, data=None, broadcast=None, **post_changes) -> dict:
    """A posted event in the paired direct channel; `data` and `broadcast` add or replace."""
    event_data = {
        "channel_display_name": "@ivan.fixture",
        "channel_name": dm_name(BOT_USER, USER),
        "channel_type": "D",
        "sender_name": "@ivan.fixture",
        "set_online": True,
        "team_id": "",
        "post": json.dumps(post(text, **post_changes)),
    }
    event_data.update(data or {})
    event_broadcast = {"omit_users": None, "user_id": "", "channel_id": CHAT, "team_id": "",
                       "connection_id": "", "omit_connection_id": ""}
    event_broadcast.update(broadcast or {})
    return {"event": "posted", "data": event_data, "broadcast": event_broadcast, "seq": seq}


def hello(user=BOT_USER, seq=0) -> dict:
    return {
        "event": "hello",
        "data": {"server_version": "12.1.0.0.fixture.false", "connection_id": "c" * 26},
        "broadcast": {"omit_users": None, "user_id": user, "channel_id": "", "team_id": ""},
        "seq": seq,
    }


class FakeSocket:
    """An in-memory event socket: scripted inbound texts after a hello; records pings."""

    def __init__(self, messages=(), *, user=BOT_USER, pong=True, greeting=True):
        self.inbound = [json.dumps(hello(user))] if greeting else []
        self.inbound += [item if isinstance(item, str) else json.dumps(item) for item in messages]
        self.closed, self.pings = False, 0
        self.last_pong = time.monotonic()
        self._pong = pong
        self._guard = threading.Lock()

    def receive(self, *, timeout):
        from mattermost_channel.websocket import WebSocketClosed

        with self._guard:
            if self.closed:
                raise WebSocketClosed("socket_closed")
            if self.inbound:
                item = self.inbound.pop(0)
                if item == "LOSS":
                    self.closed = True
                    raise WebSocketClosed("socket_lost")
                return item
        time.sleep(min(timeout, 0.01))
        return None

    def ping(self):
        self.pings += 1
        if self._pong:
            self.last_pong = time.monotonic()

    def close(self):
        self.closed = True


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
