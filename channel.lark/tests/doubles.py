"""Synthetic doubles. Tests never contact Lark or Feishu or read real credentials."""

from __future__ import annotations

import json
import time
import urllib.parse
from datetime import UTC, datetime

APP_ID = "cli_a1b2c3d4e5f6a7b8"
APP_SECRET = "secretfixture" + "0" * 18 + "s"
BOT = "ou_b07b07b07b07b07b07b07b07b07b07b0"
USER = "ou_7dede290d6a27698b969a7fd70ca53da"
OTHER = "ou_84aad35d084aa403a838cf73ee18467"
TOKEN = "t-g1044ghJRUIJJ5ELPPTATLMLGBX5GQXXOP3KNKQ"
MESSAGE = "om_5ce6d572455d361153b7cb51da133945"
SETTINGS = {
    "app_id": APP_ID,
    "bot_open_id": BOT,
    "platform": "lark",
    "transport": "long_connection",
}
SOCKET_URL = (
    "wss://msg-frontier.larksuite.com/ws/v2?fpid=493&aid=552564&device_id=7008"
    "&access_key=accessfixture&service_id=33554678&ticket=ticket-fixture"
)
SERVICE = 33554678


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def route(**changes) -> dict:
    value = {
        "account_id": APP_ID,
        "chat_id": USER,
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
        from lark_channel.provider import CONNECTION_TYPE

        self._settings = {"platform": "lark", "app_id": APP_ID} if settings is None else settings
        self._secrets = {"app_secret": APP_SECRET} if secrets is None else secrets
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


def milliseconds(moment: datetime | None = None) -> str:
    moment = moment or datetime.now(UTC)
    return str(int(moment.timestamp() * 1000))


def message(text="Hello", **changes) -> dict:
    value = {
        "message_id": MESSAGE,
        "create_time": milliseconds(),
        "update_time": milliseconds(),
        "chat_id": "oc_5ce6d572455d361153b7xx51da133945",
        "chat_type": "p2p",
        "message_type": "text",
        "content": json.dumps({"text": text}),
    }
    value.update(changes)
    return value


def event(text="Hello", *, header=None, sender=None, **changes) -> dict:
    """An im.message.receive_v1 event shaped like Lark's documented example."""
    return {
        "schema": "2.0",
        "header": {
            "event_id": "5e3702a84e847582be8db7fb73283c02",
            "event_type": "im.message.receive_v1",
            "create_time": milliseconds(),
            "token": "",
            "app_id": APP_ID,
            "tenant_key": "2ca1d211f64f6438",
            **(header or {}),
        },
        "event": {
            "sender": {
                "sender_id": {"union_id": "on_8ed6aa67826108097d9ee143816345", "open_id": USER},
                "sender_type": "user",
                "tenant_key": "2ca1d211f64f6438",
                **(sender or {}),
            },
            "message": message(text, **changes),
        },
    }


def answer(**fields) -> bytes:
    return json.dumps({"code": 0, "msg": "success", **fields}).encode()


def bot_info(**changes) -> bytes:
    bot = {"activate_status": 2, "app_name": "Branespace", "open_id": BOT, **changes}
    return answer(bot=bot)


def app_info(**changes) -> bytes:
    app = {
        "app_id": APP_ID,
        "creator_id": USER,
        "status": 1,
        "scene_type": 0,
        "app_name": "Branespace",
        **changes,
    }
    return answer(data={"app": app})


def endpoint_info(url=SOCKET_URL, config=None) -> bytes:
    if config is None:
        config = {
            "ReconnectCount": -1, "ReconnectInterval": 120,
            "ReconnectNonce": 30, "PingInterval": 120,
        }  # fmt: skip
    return json.dumps(
        {"code": 0, "msg": "ok", "data": {"URL": url, "ClientConfig": config}}
    ).encode()


PATHS = {
    "/open-apis/auth/v3/tenant_access_token/internal": "tenant_token",
    "/open-apis/bot/v3/info": "bot_info",
    "/open-apis/application/v6/applications/me?lang=en_us": "app_info",
    "/callback/ws/endpoint": "endpoint",
    "/open-apis/im/v1/messages?receive_id_type=open_id": "send",
}


class LarkServer:
    """A transport double: (status, body) per call name; records every request."""

    def __init__(self, **responses):
        self.responses = {
            "tenant_token": (
                200,
                json.dumps(
                    {"code": 0, "msg": "ok", "tenant_access_token": TOKEN, "expire": 7200}
                ).encode(),
            ),
            "bot_info": (200, bot_info()),
            "app_info": (200, app_info()),
            "endpoint": (200, endpoint_info()),
            "send": (200, answer(data={"message_id": "om_dc13264520392913993dd051dba21dcf"})),
        }
        self.responses.update(responses)
        self.requests = []

    def __call__(self, method, url, headers, body, timeout):
        parts = urllib.parse.urlsplit(url)
        name = PATHS[parts.path + ("?" + parts.query if parts.query else "")]
        self.requests.append((name, method, url, dict(headers), body, timeout))
        response = self.responses[name]
        if isinstance(response, BaseException):
            raise response
        return response

    def names(self) -> list[str]:
        return [request[0] for request in self.requests]
