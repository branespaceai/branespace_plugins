"""Synthetic doubles and throwaway test keys. Tests never contact Google or use real credentials.

The RSA keys below were generated for these tests alone. They belong to no
Google account and are never valid credentials anywhere.
"""

from __future__ import annotations

import base64
import json
import threading
import time
import urllib.parse
from datetime import UTC, datetime, timedelta

from googlechat_channel.google_api import GoogleIdle

PROJECT = "brane-fixture-123"
EMAIL = f"branespace-google-chat@{PROJECT}.iam.gserviceaccount.com"
KEY_ID = "0123456789abcdef0123456789abcdef01234567"
SPACE = "spaces/AAAAfixture1"
USER = "users/112233445566778899001"
SUBSCRIPTION = f"projects/{PROJECT}/subscriptions/branespace-google-chat"
TOPIC = f"projects/{PROJECT}/topics/branespace-google-chat"
SETTINGS = {
    "project": PROJECT,
    "subscription": "branespace-google-chat",
    "transport": "pubsub_pull",
}
TOKEN_URL = "https://oauth2.googleapis.com/token"
PUBSUB = "https://pubsub.googleapis.com/v1/"
CHAT = "https://chat.googleapis.com/v1/"

KEY_2048 = """\
-----BEGIN PRIVATE KEY-----
MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQDGEQJqsKe9zdxX
KjMqJa5tKxD41qN1hM5Iz2anSentlu/xsH6KGUhx6Mw4r5YE6UpVkO74qUDLH8Xw
RJiFS1HmsSByvvE70Fwj+EnF4BN9UEijT/NKa6bsf377/Sn3h9KBT61c8aLcGeGO
Tv9ocuGUCa8Y0mEPogm3lvRHruOmQq9dsnN7brF7MqEo4Tl3teQjoSdiwHGNlUZD
dGKWVhpV0P6BFbMOBPJLr0Z5ZKhuAnw1FrCf/TFNwiM6BWeOUgsAhV0w0wO7bxoS
dIj0Cw27yWSgt4ANDAEfBiu0w0kZGOiibSMmWDywHxuNrBUdksu1/UhSzY8Ztpj5
jYSBg8FNAgMBAAECggEAeiR9KAwetWbhDYPBn6kzIrFfOwUqMkue5rm35UwojVL6
T0J3FnS2/z//yKlHS2oOZCwHoqLFiT3j0+KJaBHlxOzQRNLJcwhv+eKgo/0mJ649
zTB9qRQwEUIirgUWP0asIwBeuaVtuGvhc9/1k5Tc1W0PZLBAGOLlOSlHJXmNe7Yn
uwswwsxhhJInn1fIa7ihmMrXvXa5OUbIBtz/UngZT4XKewjGs6jNgDMUnaGRmrG5
XXL63njRo1xfN2UyfHxO8GyMa1TSKsTa6sPCaTaePoOiV6m//DpcVUpAhEuzuC1M
YK83NzJvXXpSYYXQjlm/yFvkbQJeyxRBLw/GFVPoZQKBgQDupCl07mKldrnVRn7B
JdCU4LJtpY6HOkE0yX+f0f/S0kLD5agWyPhNt1FiVX+p8SmWsFYX3uF+uhdg47tp
qjM+Pg6l4cMKFZ4nrOWkh2r4imAnH+s68IBPTQh8t9zPKZGvbpg/ywt4uKLPtsjx
Tf/mqcm64KcKd2MGFZIwCIYQEwKBgQDUeUl5s7+lrL5/ZQuvfQGsKecqVdXn0S8o
D3OKUBgNgcZmvTuLwoQBTP6ma7leT5/ulpGH7XgZ83+RfrFa9nP5Z8QyrrIkbptA
zgtQwnyADs7EW6wP947AIbKmHC8WCdjX7u+p68y6IvDQ9i8HyXP1Db++hKkYH/+R
HwyYp3jVHwKBgGLiOxtsvAt8CrzJHTTDio5mHQk6FLkL9oD9DZkX1z1wSqIJw4DN
fbYWQ+7PJrswZt896i6x+BYe3hkTxFCgaeNcq40o4zyGgKZIClAGnNin3ffYTgx6
I3C4ps+nECP3QZrD5OpqJDK9rxkK0HDMtUDLEgARnqXDmpCm15B3t7VpAoGBAJEE
PwvbjQBMyLA2jSU3Ur7o0qfocdiIw4C6GwfZ5rDBVGKm4U9gcaxZmqyHdbtS6Tt0
dNurTn+X3Ae3yuDkuP8OvbBB38BR5ZDzkHGMbGESujj2wJcdRccIuN/6+IA4NFIc
+GKnV9HrKyXUAQF1k7k7qxUjgi2/GTU5VeWS2DvNAoGAOD9coJK6eixGFscp6njp
rMdAkVmQ37ZoDhUbJzC2GVrep2kmeNG0sYii7xukPy3iWYntjrVWZL1QCatUGIks
MPJ7dOux1k2qAKwRij7T74u2Og9oD24XSrSNE3pmFhZ7qYoA1oNuS7L5iPzh8qgY
BfFlQD/JQ9qN9xrmsR68Tzw=
-----END PRIVATE KEY-----
"""

KEY_2048_OTHER = """\
-----BEGIN PRIVATE KEY-----
MIIEvgIBADANBgkqhkiG9w0BAQEFAASCBKgwggSkAgEAAoIBAQDnrciVRR6McSk1
UME02/FY9yAT0IDy/xyUAgDg8zUAFs5MdL4iGcbew4gzl0X1T1bFtuVw/306OyAd
tbnwpixHvPCsJ1ceebaf9N6iAFYX0K7gzb3Y3JVLq0glPvSc9kIPLKluWKPNs0ra
BhD+iYgXlrRVAv5E07O1/Cw8C50E7j36QygOBiU5TZwC2aHYEhT2Br1UGOSn189P
bq8/0JwP1WQgNavnK5zZ9UObguYweUBVvnq/t0uQ+GLTPecXwltpyDnKfe6uWuLF
tUQuVQ0USbMbjrfx6HhmT8NDLWXsJeqSIIwsirmivn4eFW5e4AWZKwGWafYZ3tOj
ozOejT/nAgMBAAECggEBAMHf6NoZVF4cmGp4YKZWZBqZ+yr5sd8nY4fsQUX94F1p
uEu86htpTMXABSt/LNkDAs9Dpa+w7d+b+N1D5Q0gUi/aSeEWrs3e9tfWt7QD6gfV
53JSWcuvk/QVqrMYguUTIubF7idcX/9USZA3wWLwPoXW5KO7dIKuUlY5Z977rPOg
v30ExoJ9+mA4AsUy7de5VP7KPDGxtGGH18EM7FxyFvuPSeM9L/NaGqSrnJtscG3K
XC7qojWjIxmGGm/6VY2ESZ/Uw7uVY9am/8LyIOur8Sp7Fu+l7j32e40AK05nhc3K
8k8VarrZLGptndkQwwmtW/fwF0QkE7w3Ick3CeFuMmkCgYEA88rje9qkP2s8gXtX
Q4ozULnPCzcfOjMmCC9Ek0INWspj5V8SsZj0rhPZ6OC6bSzr1ihe9rrGZ+r5XbRx
tPNv+aFsL4nkShurAbzl5Qic4omEGrFaox3NSqu63k9NNhsRkbNCVR87Fpis2oV2
01mBFfubMKMy/xGijnhQU0znqvMCgYEA80ec3H5FfVivzn0etr0U1MSsHf9Q6tWB
SWNB3eu+HRec6K4RapV+Ibq4gZzhaL7KfnQDSY7A6NE9BgQixeY7BMP0ttACtI9s
ySr4VAPxfjiULLgPOXBroIE89ti5OR0XnTs8s/Qg3ROqd+80qI5F4DguFrcHvtDO
GpGR0AyZbD0CgYAb+zN06blkVgiRy/hOFjShlVIANYluAqTg15wFUtV5kDU7BFh+
7dFXkYu3QOPk1/0RjXyo0PMoxj1s1eMfI7m8axyhsC/1mYtdHbM9QGnRTntNHQIM
KsV/RoqiLXPtO9oeYPbCEl2T0F42jo7+3w0D2ucLBBA8WmfP9lsx1GfapQKBgQDY
w6Q2qqQMDauIFt/4/vzCoAKkL8vPkjFCTJhxvg2FKnb6s659A3qBXzfq9Pe7NtSC
W6haMEIer+DprWG2Z2+KzXcMNMdUTr8ld44Qffr89jjAp7eY/FxJhR3m7DANfah+
xjtONGXb1hv8BT0sOqh0IlqejrLuCGq8LZx4feFuGQKBgGT/JeYzp/uuq/qS5AiK
yw84jKEKndPbDnf6W7I4p/arygV3MfDjTTmNbvnH1tzmcOXL3e19CH/GVWCvluHI
QtPOABka5krONRFv4LRGE4/GzitVBzBrxMPayl8BQ6XW1rO6Mdu3/FM0gpqxIRR7
dAqRcC0dsXDqnyTo1SeSdHOT
-----END PRIVATE KEY-----
"""

KEY_3072 = """\
-----BEGIN PRIVATE KEY-----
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
hWET7qa3AxO22K1NCqeOhurs
-----END PRIVATE KEY-----
"""

KEY_4096 = """\
-----BEGIN PRIVATE KEY-----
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
DrtK+p1h3jIiRQes2qPMBbVXrPPwUg==
-----END PRIVATE KEY-----
"""


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def key_document(pem=KEY_2048, **changes) -> str:
    """A key file shaped like Google's download; a None change removes that field."""
    data = {
        "type": "service_account",
        "project_id": PROJECT,
        "private_key_id": KEY_ID,
        "private_key": pem,
        "client_email": EMAIL,
        "client_id": "100000000000000000001",
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": TOKEN_URL,
        "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
        "client_x509_cert_url": "https://www.googleapis.com/robot/v1/metadata/x509/fixture",
        "universe_domain": "googleapis.com",
    }
    data.update(changes)
    return json.dumps({k: v for k, v in data.items() if v is not None}, indent=2) + "\n"


KEY = key_document().strip()


def route(**changes) -> dict:
    value = {
        "account_id": EMAIL,
        "chat_id": SPACE,
        "participant_id": USER,
        "direction": "incoming",
        "settings_json": canonical(SETTINGS),
    }
    value.update(changes)
    return value


def stamp(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def later(seconds=1.0) -> datetime:
    return datetime.now(UTC) + timedelta(seconds=seconds)


def event(text="Hello", *, when=None, name="spaces/AAAAfixture1/messages/m1.m1", **changes):
    """A classic MESSAGE interaction event in the paired direct message."""
    when = when or later(0.5)
    value = {
        "type": "MESSAGE",
        "eventTime": stamp(when),
        "space": {
            "name": SPACE,
            "type": "DM",
            "spaceType": "DIRECT_MESSAGE",
            "singleUserBotDm": True,
        },
        "user": {
            "name": USER,
            "displayName": "Ivan Fixture",
            "type": "HUMAN",
            "domainId": "fixture",
        },
        "message": {
            "name": name,
            "sender": {"name": USER, "displayName": "Ivan Fixture", "type": "HUMAN"},
            "createTime": stamp(when),
            "text": text,
            "argumentText": text,
            "thread": {"name": SPACE + "/threads/t1"},
            "space": {"name": SPACE, "type": "DM", "spaceType": "DIRECT_MESSAGE"},
        },
        "common": {"hostApp": "CHAT"},
        "configCompleteRedirectUrl": "https://chat.google.com/api/bot_config_complete?token=x",
    }
    value.update(changes)
    return value


def pubsub_message(value, *, published=None, raw=None) -> dict:
    data = raw if raw is not None else json.dumps(value).encode()
    moment = published
    if moment is None:
        moment = datetime.fromisoformat(value["eventTime"]) if isinstance(value, dict) else later()
    return {
        "data": base64.b64encode(data).decode("ascii"),
        "messageId": "1790000000000001",
        "publishTime": stamp(moment + timedelta(milliseconds=200)),
    }


def received(value, ack="ack-1", **options) -> dict:
    return {"ackId": ack, "message": pubsub_message(value, **options), "deliveryAttempt": 1}


def subscription(**changes) -> dict:
    value = {
        "name": SUBSCRIPTION,
        "topic": TOPIC,
        "pushConfig": {},
        "ackDeadlineSeconds": 10,
        "messageRetentionDuration": "600s",
        "expirationPolicy": {},
        "state": "ACTIVE",
    }
    value.update(changes)
    return value


def dm(space=SPACE, **changes) -> dict:
    value = {"name": space, "type": "DM", "spaceType": "DIRECT_MESSAGE", "singleUserBotDm": True}
    value.update(changes)
    return value


def human(user=USER, name="Ivan Fixture", **changes) -> dict:
    member = {"name": user, "displayName": name, "type": "HUMAN", "domainId": "fixture"}
    if name is None:
        del member["displayName"]
    value = {
        "name": "spaces/x/members/1",
        "state": "JOINED",
        "role": "ROLE_MEMBER",
        "member": member,
    }
    value.update(changes)
    return value


class Secret:
    def __init__(self, value):
        self._value = value

    def reveal(self):
        return self._value


class Connection:
    def __init__(self, secrets, log):
        self._secrets, self._log = secrets, log

    def require_secret(self, name):
        self._log.append("reveal")
        if name not in self._secrets:
            raise LookupError("secret unavailable")
        return Secret(self._secrets[name])


class Context:
    """Stands in for Core's provider context: one default connection, or none."""

    def __init__(self, *, secrets=None, receiver=None, connection_type=None, log=None):
        from googlechat_channel.provider import CONNECTION_TYPE

        self._secrets = {"service_account_key": KEY} if secrets is None else secrets
        self._receiver = receiver
        self._type = connection_type or CONNECTION_TYPE
        self.requested = []
        self.log = [] if log is None else log

    def require_default_connection(self, connection_type):
        self.requested.append(connection_type)
        if connection_type != self._type:
            raise LookupError("connection unavailable")
        return Connection(self._secrets, self.log)

    @property
    def channel_receive(self):
        if self._receiver is None:
            raise LookupError("channel receive unavailable")
        return self._receiver


class Receiver:
    context_id = "channel.receive.context.v1"

    def __init__(self, *, stop_after=1, deadline=5.0, errors=()):
        self.offered = []
        self.stop_after = stop_after
        self.errors = list(errors)
        self._deadline = time.monotonic() + deadline

    @property
    def active(self):
        return len(self.offered) < self.stop_after and time.monotonic() < self._deadline

    def offer(self, message):
        if self.errors:
            raise self.errors.pop(0)
        self.offered.append(message)


class Google:
    """A fake https_transport for the three Google hosts; records every request.

    A response is a JSON value, an Exception, a raw (status, body) tuple or a
    list consumed one per call. An exhausted pull list answers like an idle
    long pull that reached the client's read timeout.
    """

    def __init__(self, **responses):
        self.calls = []
        self.events = []  # Shared with a Receiver or Context log to check ordering.
        self._guard = threading.Lock()
        self._minted = 0
        self.responses = {
            "token": None,
            "subscription": subscription(),
            "consume": {"permissions": ["pubsub.subscriptions.consume"]},
            "publish": {},
            "pull": [],
            "acknowledge": {},
            "spaces": {"spaces": [dm()]},
            "members": {"memberships": [human()]},
            "create": None,
        }
        self.responses.update(responses)

    def _route(self, method, url, body):
        if url == TOKEN_URL:
            return "token"
        path = url.split("?")[0]
        if path == PUBSUB + SUBSCRIPTION:
            return "subscription"
        if path == PUBSUB + SUBSCRIPTION + ":testIamPermissions":
            return "consume"
        if path == PUBSUB + TOPIC + ":testIamPermissions":
            return "publish"
        if path == PUBSUB + SUBSCRIPTION + ":pull":
            return "pull"
        if path == PUBSUB + SUBSCRIPTION + ":acknowledge":
            return "acknowledge"
        if path == CHAT + "spaces":
            return "spaces"
        if path.startswith(CHAT + "spaces/") and path.endswith("/members"):
            return "members"
        if path.startswith(CHAT + "spaces/") and path.endswith("/messages") and method == "POST":
            return "create"
        raise AssertionError("unexpected Google request")

    def __call__(self, method, url, headers, body, timeout, limit):
        kind = self._route(method, url, body)
        with self._guard:
            self.calls.append((kind, method, url, dict(headers), body, timeout, limit))
            self.events.append(kind)
            response = self.responses[kind]
            if type(response) is list:
                if response:
                    response = response.pop(0)
                elif kind == "pull":
                    response = "IDLE"
                else:
                    raise AssertionError("unexpected " + kind)
        if response == "IDLE":
            time.sleep(0.01)
            raise GoogleIdle("google_idle")
        if isinstance(response, Exception):
            raise response
        if isinstance(response, tuple):
            return response
        if response is None and kind == "token":
            form = dict(urllib.parse.parse_qsl(body.decode("ascii")))
            claims = json.loads(_segment(form["assertion"].split(".")[1]))
            with self._guard:
                self._minted += 1
                response = {
                    "access_token": f"fixture-{claims['scope'].rsplit('/', 1)[1]}-{self._minted}",
                    "expires_in": 3599,
                    "token_type": "Bearer",
                }
        if response is None and kind == "create":
            sent = json.loads(body)
            response = {
                "name": url.removeprefix(CHAT).removesuffix("/messages") + "/messages/r1",
                "text": sent["text"],
            }
        return 200, json.dumps(response).encode()

    def kinds(self):
        with self._guard:
            return [call[0] for call in self.calls]

    def bodies(self, kind):
        with self._guard:
            return [json.loads(call[4]) for call in self.calls if call[0] == kind]

    def headers(self, kind):
        with self._guard:
            return [call[3] for call in self.calls if call[0] == kind]


def _segment(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))
