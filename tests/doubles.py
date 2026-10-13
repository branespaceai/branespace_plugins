"""Synthetic doubles. Tests never contact Slack or read real credentials."""

from __future__ import annotations

import json
import threading
import time
import urllib.parse

TEAM, BOT_USER, BOT, APP = "T0FIXTURE", "U0BOTUSER", "B0FIXTURE", "A0FIXTURE"
CHAT, USER = "D0FIXTURE", "U0HUMAN01"
BOT_TOKEN = "xoxb-fixture-bot-token"
APP_TOKEN = "xapp-fixture-app-token"
SETTINGS = {"app_id": APP, "bot_id": BOT, "bot_user_id": BOT_USER, "team_id": TEAM,
            "transport": "socket_mode"}


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def route(**changes) -> dict:
    value = {"account_id": f"{TEAM}:{BOT_USER}", "chat_id": CHAT, "participant_id": USER,
             "direction": "incoming", "settings_json": canonical(SETTINGS)}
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
        from slack_channel.provider import CONNECTION_TYPE

        self._secrets = {"bot_token": BOT_TOKEN, "app_token": APP_TOKEN} if secrets is None else secrets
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


class SlackApi:
    """A fake Web API transport routed by method name; records every request."""

    def __init__(self, **responses):
        self.calls = []
        self.responses = {
            "auth.test": {"ok": True, "team_id": TEAM, "user_id": BOT_USER, "bot_id": BOT,
                          "is_enterprise_install": False},
            "bots.info": {"ok": True, "bot": {"id": BOT, "app_id": APP}},
            "conversations.list": {"ok": True, "channels": [
                {"id": CHAT, "is_im": True, "user": USER, "is_user_deleted": False},
            ]},
            "users.info": {"ok": True, "user": {
                "id": USER, "team_id": TEAM, "deleted": False, "is_bot": False,
                "profile": {"display_name": "Ivan", "real_name": "Ivan Fixture"},
            }},
            "apps.connections.open": {"ok": True, "url": "wss://wss-primary.slack.com/link/?ticket=t"},
            "chat.postMessage": {"ok": True, "channel": CHAT, "ts": "1790000000.000100"},
        }
        self.responses.update(responses)

    def __call__(self, url, headers, body, timeout):
        method = url.removeprefix("https://slack.com/api/")
        if headers.get("Content-Type", "").startswith("application/json"):
            params = json.loads(body)
        else:
            params = dict(urllib.parse.parse_qsl(body.decode()))
        self.calls.append((method, headers["Authorization"], params))
        response = self.responses[method]
        if isinstance(response, Exception):
            raise response
        if isinstance(response, tuple):
            return response
        return 200, json.dumps(response).encode()

    def methods(self):
        return [method for method, _, _ in self.calls]


class FakeSocket:
    """An in-memory Socket Mode connection: scripted inbound texts, recorded acks."""

    def __init__(self, messages=(), *, app_id=APP, pong=True):
        self.inbound = [json.dumps({"type": "hello", "connection_info": {"app_id": app_id}})]
        self.inbound += [item if isinstance(item, str) else json.dumps(item) for item in messages]
        self.sent, self.closed, self.pings = [], False, 0
        self.last_pong = time.monotonic()
        self._pong = pong
        self._guard = threading.Lock()

    def receive(self, *, timeout):
        from slack_channel.websocket import WebSocketClosed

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

    def send_text(self, text):
        self.sent.append(json.loads(text))

    def ping(self):
        self.pings += 1
        if self._pong:
            self.last_pong = time.monotonic()

    def close(self):
        self.closed = True


def envelope(kind, payload, envelope_id="env-1"):
    return {"envelope_id": envelope_id, "type": kind, "payload": payload}


def dm_event(ts, text="Hello", **changes):
    event = {"type": "message", "channel_type": "im", "channel": CHAT, "user": USER, "ts": ts,
             "text": text, "team": TEAM}
    event.update(changes)
    return {"type": "event_callback", "team_id": TEAM, "api_app_id": APP, "event": event}


def slash(text, **changes):
    payload = {"command": "/brane", "text": text, "team_id": TEAM, "api_app_id": APP,
               "channel_id": CHAT, "user_id": USER, "trigger_id": "123.456.abcdefgh",
               "is_enterprise_install": "false"}
    payload.update(changes)
    return payload


class Receiver:
    context_id = "channel.receive.context.v1"

    def __init__(self, *, stop_after=1):
        self.offered = []
        self.stop_after = stop_after

    @property
    def active(self):
        return len(self.offered) < self.stop_after

    def offer(self, message):
        self.offered.append(message)
