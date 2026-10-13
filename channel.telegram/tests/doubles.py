"""Synthetic doubles. Tests never contact Telegram or read real credentials."""

from __future__ import annotations

import json
import threading
import time

BOT, USER, USERNAME = "7000000001", "5000000002", "BraneFixtureBot"
TOKEN = BOT + ":AAFixtureFixtureFixtureFixture_-1234"
SETTINGS = {"bot_id": BOT, "transport": "long_polling"}
API = "https://api.telegram.org/bot"


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def route(**changes) -> dict:
    value = {
        "account_id": BOT,
        "chat_id": USER,
        "participant_id": USER,
        "direction": "incoming",
        "settings_json": canonical(SETTINGS),
    }
    value.update(changes)
    return value


def sender(user=USER, **changes) -> dict:
    value = {
        "id": int(user),
        "is_bot": False,
        "first_name": "Ivan",
        "last_name": "Fixture",
        "username": "ivanfixture",
    }
    value.update(changes)
    return value


def update(update_id, text="Hello", *, date=None, user=USER, **changes) -> dict:
    """A private text message; `changes` replace or add message fields."""
    message = {
        "message_id": update_id + 100,
        "from": sender(user),
        "chat": {"id": int(user), "type": "private", "first_name": "Ivan"},
        "date": int(time.time()) + 2 if date is None else date,
        "text": text,
    }
    message.update(changes)
    return {"update_id": update_id, "message": message}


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
        from telegram_channel.provider import CONNECTION_TYPE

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


class BotApi:
    """A fake Bot API transport routed by method; records every request.

    A response is a result value, an Exception, a raw (status, body) tuple or a
    list consumed one per call. An exhausted getUpdates list answers like an idle
    long poll.
    """

    def __init__(self, **responses):
        self.calls = []
        self._guard = threading.Lock()
        self.responses = {
            "getMe": {"id": int(BOT), "is_bot": True, "first_name": "Brane", "username": USERNAME},
            "getWebhookInfo": {
                "url": "",
                "has_custom_certificate": False,
                "pending_update_count": 0,
            },
            "getUpdates": [],
            "sendMessage": {
                "message_id": 900,
                "date": int(time.time()),
                "chat": {"id": int(USER), "type": "private"},
                "text": "x",
            },
        }
        self.responses.update(responses)

    def __call__(self, url, body, timeout):
        self.tokens = {url.removeprefix(API).partition("/")[0]}
        method = url.rpartition("/")[2]
        params = json.loads(body)
        with self._guard:
            self.calls.append((method, params, timeout))
            response = self.responses[method]
            if type(response) is list:
                if not response:
                    if method != "getUpdates":
                        raise AssertionError("unexpected " + method)
                    response = None
                else:
                    response = response.pop(0)
        if response is None:
            time.sleep(0.01)  # An idle long poll that found nothing.
            response = []
        if isinstance(response, Exception):
            raise response
        if isinstance(response, tuple):
            return response
        return 200, json.dumps({"ok": True, "result": response}).encode()

    def methods(self):
        with self._guard:
            return [method for method, _, _ in self.calls]

    def params(self, method):
        with self._guard:
            return [params for name, params, _ in self.calls if name == method]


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
