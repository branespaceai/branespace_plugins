"""Synthetic doubles. Tests never contact Microsoft or use real credentials.

TEST_N/TEST_D form an RSA key generated only for these tests; it signs nothing real.
"""

from __future__ import annotations

import base64
import hashlib
import http.client
import json
import socket
import time
from datetime import UTC, datetime, timedelta

TENANT = "11111111-2222-4333-8444-555555555555"
CLIENT = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
USER = "99999999-8888-4777-8666-555555555555"
CHAT = "a:1FixturePersonalConversationIdentifier_Branespace"
SERVICE_URL = "https://smba.trafficmanager.net/emea/"
SECRET = "fixture~client~secret~value"
KID = "fixture-key-1"
TEST_N = int(
    "0xe0ca3f4414ca2551774fc1b0aa09628a4da57a531759048ed6c3c0e34fe539eedf272ca6f426af15e9e911"
    "d8907819f0275aa60a999604f51b8caa74664890868bf20ed65534548f2913eb12acc4548fd7339ffc227d78"
    "6c96b37c9e808ce4d16753f608d558b239eb0522110dc86523c0203b59e5209237bc3d76092445b498d634bd"
    "19439b2856740d6fa9a0d3e32b048a12f3c8475920ebbe201af993141856a624cb02c80f866f83e71f37665d"
    "daf5e79aead6d904c9ca2a66e0e596c66dae010d7bf775bb4978d449bba60a5f1708c742589a361f38a6fc86"
    "4cf8f739a414a7a5ffb8c1bb3a32aef90d5f1e962cdf74a4fbb863333dbe568173d99beebb",
    16,
)
TEST_D = int(
    "0x57c5e10a3e6be842752a096168239dfc8ef10c60a17f3ace6381b0319222d98a324c639d153c7da53adeac"
    "ff38fa0c76bf871fca87ca12497ae664306b37ee66fb021b55099413688b0ba2007ac1769b6bd656a3e6fbc3"
    "27f3784632c5d33e0d9e2124b2b24b9ddc0baec76c8d4b3062d34442a889553c82d2d7d4dd20f2aedf3b7677"
    "96dd3ab063d7515a67acb9c379a9cfa5524a460f6677ffe6db240a8b040c419644c92eaae1f7188a98754617"
    "2c8eb5a01cd4ff2283d0188046f5569f79032d9115f9f0f62b3dc1ef2a43f5862ee7d585937d561b511bc723"
    "c141a03b6420a96c198f46274a622dece4679c366780945db132e0552e7dc35d3cc4230881",
    16,
)
TEST_E = 65537
SETTINGS = {
    "client_id": CLIENT,
    "service_url": SERVICE_URL,
    "tenant_id": TENANT,
    "transport": "bot_framework",
}


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def jwks(*, kid=KID, endorsements=("msteams",), n=TEST_N) -> dict:
    size = (n.bit_length() + 7) // 8
    return {
        "keys": [
            {
                "kty": "RSA",
                "use": "sig",
                "kid": kid,
                "n": b64url(n.to_bytes(size, "big")),
                "e": "AQAB",
                "endorsements": list(endorsements),
            }
        ]
    }


def sign(message: bytes, *, n=TEST_N, d=TEST_D) -> bytes:
    size = (n.bit_length() + 7) // 8
    digest = (
        bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(message).digest()
    )
    encoded = b"\x00\x01" + b"\xff" * (size - len(digest) - 3) + b"\x00" + digest
    return pow(int.from_bytes(encoded, "big"), d, n).to_bytes(size, "big")


def token(*, header=None, **claims) -> str:
    now = int(time.time())
    body = {
        "iss": "https://api.botframework.com",
        "aud": CLIENT,
        "nbf": now - 60,
        "exp": now + 3600,
        "serviceUrl": SERVICE_URL,
    }
    body.update(claims)
    head = {"alg": "RS256", "typ": "JWT", "kid": KID, **(header or {})}
    signing = b64url(json.dumps(head).encode()) + "." + b64url(json.dumps(body).encode())
    return signing + "." + b64url(sign(signing.encode("ascii")))


def activity(text="Plan my afternoon", *, activity_id="1790000000001", at=None, **changes) -> dict:
    stamp = (at or datetime.now(UTC) + timedelta(seconds=2)).isoformat().replace("+00:00", "Z")
    value = {
        "type": "message",
        "id": activity_id,
        "timestamp": stamp,
        "localTimestamp": stamp,
        "serviceUrl": SERVICE_URL,
        "channelId": "msteams",
        "from": {
            "id": "29:1FixtureTeamsUserIdentifier",
            "name": "Ivan Fixture",
            "aadObjectId": USER,
        },
        "conversation": {"conversationType": "personal", "tenantId": TENANT, "id": CHAT},
        "recipient": {"id": "28:" + CLIENT, "name": "Branespace"},
        "textFormat": "plain",
        "text": text,
        "attachments": [{"contentType": "text/html", "content": "<p>" + text + "</p>"}],
        "entities": [{"type": "clientInfo", "locale": "en-GB", "platform": "Mac"}],
        "channelData": {"tenant": {"id": TENANT}},
    }
    value.update(changes)
    return value


def route(**changes) -> dict:
    value = {
        "account_id": f"{TENANT}:{CLIENT}",
        "chat_id": CHAT,
        "participant_id": USER,
        "direction": "incoming",
        "settings_json": canonical(SETTINGS),
    }
    value.update(changes)
    return value


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def post(
    port, body, *, authorization=None, path="/api/messages", method="POST", headers=None, wait=5.0
):
    """One request to the listener, retrying the connection until it is up."""
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    deadline = time.monotonic() + wait
    while True:
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        try:
            sent = {"Content-Type": "application/json", **(headers or {})}
            if authorization is not None:
                sent["Authorization"] = authorization
            connection.request(method, path, body=raw, headers=sent)
            response = connection.getresponse()
            response.read()
            return response.status
        except ConnectionRefusedError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.05)
        finally:
            connection.close()


class Secret:
    def __init__(self, value):
        self._value = value

    def reveal(self):
        return self._value


class Connection:
    def __init__(self, settings, secrets):
        self.settings, self._secrets = settings, secrets

    def require_secret(self, name):
        if name not in self._secrets:
            raise LookupError("secret unavailable")
        return Secret(self._secrets[name])


class Context:
    """Stands in for Core's provider context: one default connection, or none."""

    def __init__(self, *, settings=None, secrets=None, receiver=None, connection_type=None):
        from teams_channel.provider import CONNECTION_TYPE

        self._settings = (
            {"tenant_id": TENANT, "client_id": CLIENT} if settings is None else settings
        )
        self._secrets = {"client_secret": SECRET} if secrets is None else secrets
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

    def __init__(self, *, stop_after=1, deadline=10.0):
        self.offered = []
        self.stop_after = stop_after
        self._deadline = time.monotonic() + deadline

    @property
    def active(self):
        return len(self.offered) < self.stop_after and time.monotonic() < self._deadline

    def offer(self, message):
        self.offered.append(message)
