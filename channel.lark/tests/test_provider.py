"""Registered handlers over Core's public contracts with a fake Open Platform and socket."""

from __future__ import annotations

import json
import threading
import time
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_CONTRACT_DIGESTS,
    CHANNEL_SETUP_RISKS,
)
from branespace.plugin_api.contracts.channels.text_v1 import (
    CHANNEL_CONTRACT_DIGESTS,
    CHANNEL_INSPECT_CAPABILITY,
    validate_channel_payload,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

from lark_channel import api, events, frames, provider, websocket
from lark_channel.frames import DATA, Frame
from lark_channel.native_setup import SETTINGS_JSON
from lark_channel.routing import message_body
from lark_channel.websocket import WebSocketClosed
from tests.doubles import (
    APP_ID,
    APP_SECRET,
    BOT,
    MESSAGE,
    OTHER,
    SERVICE,
    SETTINGS,
    TOKEN,
    USER,
    Context,
    LarkServer,
    Receiver,
    answer,
    app_info,
    bot_info,
    canonical,
    endpoint_info,
    event,
    milliseconds,
    route,
)

ROOT = Path(__file__).parents[1]
INSPECT = {"schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming"}
STOPPED = {"schema_version": 1, "state": "stopped"}
UNKNOWN = {"schema_version": 1, "state": "outcome_unknown"}
ACCEPTED = {"schema_version": 1, "state": "accepted"}


def request(payload):
    return SimpleNamespace(payload=payload)


def soon() -> str:
    """A create_time just after listening starts, as a message sent then would carry."""
    return milliseconds(datetime.now(UTC) + timedelta(seconds=1))


def frame(value: dict, *, key="m-1") -> bytes:
    headers = (("type", "event"), ("message_id", key), ("sum", "1"), ("seq", "0"))
    return frames.encode(Frame(3, 4, SERVICE, DATA, headers, payload=json.dumps(value).encode()))


class Socket:
    """A long-connection socket double: queued inbound messages, recorded outbound ones."""

    def __init__(self, *messages):
        self.incoming, self.sent, self.closed = list(messages), [], False
        self.opened = []

    def connect(self, host, target):
        self.opened.append((host, target))
        return self

    def receive(self, *, timeout):
        if self.incoming:
            item = self.incoming.pop(0)
            if isinstance(item, BaseException):
                raise item
            return item
        time.sleep(min(timeout, 0.01))
        return None

    def send_binary(self, payload):
        if self.closed:
            raise WebSocketClosed("socket_closed")
        self.sent.append(payload)

    def close(self):
        self.closed = True

    def acks(self) -> list[Frame]:
        decoded = [frames.decode(item) for item in self.sent]
        return [item for item in decoded if item.method == DATA]


class Recording(Receiver):
    """Records how many acknowledgements had left when each message was offered."""

    def __init__(self, socket, **kwargs):
        super().__init__(**kwargs)
        self.socket, self.acks_at_offer = socket, []

    def offer(self, message):
        self.acks_at_offer.append(len(self.socket.acks()))
        super().offer(message)


class RegistrationTests(unittest.TestCase):
    def test_registration_is_inert_and_matches_the_manifest(self):
        context = Mock()
        with patch.object(api, "https_transport", side_effect=AssertionError("network")):
            provider.register(context)
        self.assertEqual(context.provide_capability.call_count, 5)
        manifest = json.loads((ROOT / "plugin.json").read_text())
        self.assertEqual(manifest["id"], provider.PLUGIN_ID)
        self.assertEqual(
            {
                item["name"]: item["contract_references"][0]["contract_digest"]
                for item in manifest["capabilities"]["provides"]
            },
            {**CHANNEL_CONTRACT_DIGESTS, **CHANNEL_SETUP_CONTRACT_DIGESTS},
        )
        for call in context.provide_capability.call_args_list:
            self.assertEqual(
                call.kwargs["risk_class"],
                CHANNEL_SETUP_RISKS.get(call.kwargs["capability_name"], "high"),
            )
        [connection] = manifest["connection_types"]
        self.assertEqual(connection["id"], provider.CONNECTION_TYPE)
        self.assertEqual(connection["settings_schema"]["required"], ["platform", "app_id"])
        self.assertEqual(connection["settings_schema"]["properties"]["platform"]["enum"],
                         ["lark", "feishu"])  # fmt: skip
        self.assertEqual(
            {name: item["required"] for name, item in connection["secret_requirements"].items()},
            {"app_secret": True},
        )


class InspectTests(unittest.TestCase):
    def inspect(self, payload=None, context=None, **responses):
        server = LarkServer(**responses)
        with patch.object(api, "https_transport", server):
            result = provider.inspect_destinations(
                request(payload or INSPECT), context or Context()
            )
        return result, server

    def test_inspection_offers_only_the_apps_creator(self):
        result, server = self.inspect()
        [destination] = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)[
            "destinations"
        ]
        self.assertEqual(
            dict(destination),
            {
                "account_id": APP_ID,
                "chat_id": USER,
                "participant_id": USER,
                "direction": "incoming",
                "settings_json": canonical(SETTINGS),
                "label": f"Creator of Branespace ({USER}) - Lark",
            },
        )
        self.assertEqual(server.names(), ["tenant_token", "bot_info", "app_info"])

    def test_inspection_lists_no_one_when_the_creator_is_the_bot(self):
        result, _ = self.inspect(app_info=(200, app_info(creator_id=BOT)))
        self.assertEqual(result, {"schema_version": 1, "destinations": []})

    def test_self_direction_lists_no_one_without_any_request(self):
        result, server = self.inspect({**INSPECT, "direction": "self"})
        self.assertEqual(result, {"schema_version": 1, "destinations": []})
        self.assertEqual(server.requests, [])

    def test_failures_never_produce_destinations(self):
        for name, options in {
            "changed setup": {"payload": {**INSPECT, "settings_json": '{"transport":"webhook"}'}},
            "no connection": {"context": Context(connection_type="other")},
            "no secret": {"context": Context(secrets={})},
            "bad platform": {"context": Context(settings={"platform": "slack", "app_id": APP_ID})},
            "bad secret": {"tenant_token": (400, b'{"code":10014,"msg":"app secret invalid"}')},
            "bot disabled": {"bot_info": (200, bot_info(activate_status=1))},
            "status as text": {"bot_info": (200, bot_info(activate_status="2"))},
            "status as float": {"bot_info": (200, bot_info(activate_status=2.0))},
            "scene as boolean": {"app_info": (200, app_info(scene_type=False))},
            "bot id invalid": {"bot_info": (200, bot_info(open_id="on_123456"))},
            "store app": {"app_info": (200, app_info(scene_type=1))},
            "another app": {"app_info": (200, app_info(app_id="cli_other0001"))},
            "creator invalid": {"app_info": (200, app_info(creator_id=""))},
            "scope missing": {"app_info": (400, b'{"code":99991672,"msg":"scope"}')},
        }.items():
            with self.subTest(case=name):
                result, _ = self.inspect(**options)
                self.assertIs(type(result), CapabilityProviderFailure)


class ReceiveTests(unittest.TestCase):
    def receive(self, *messages, receiver=None, context=None, value=None, **responses):
        server, socket_ = LarkServer(**responses), Socket(*messages)
        receiver = receiver or Recording(socket_, stop_after=1, deadline=1.0)
        payload = {"schema_version": 1, "route": value or route()}
        with (
            patch.object(api, "https_transport", server),
            patch.object(websocket, "connect", socket_.connect),
        ):
            result = provider.receive_text(request(payload), context or Context(receiver=receiver))
        return result, receiver, server, socket_

    def test_a_fresh_message_from_the_paired_person_is_offered_then_acknowledged(self):
        result, receiver, server, socket_ = self.receive(
            frame(event("  Hello bot ", create_time=soon()))
        )
        self.assertEqual(result, STOPPED)
        [offered] = receiver.offered
        self.assertEqual(
            (offered.external_id, offered.account_id, offered.chat_id, offered.participant_id),
            (MESSAGE, APP_ID, USER, USER),
        )
        self.assertEqual((offered.direction, offered.text), ("incoming", "Hello bot"))
        self.assertEqual(receiver.acks_at_offer, [0])
        [ack] = socket_.acks()
        self.assertEqual(ack.payload, events.ACK)
        self.assertEqual(server.names(), ["tenant_token", "bot_info", "app_info", "endpoint"])
        self.assertEqual(socket_.opened[0][0], "msg-frontier.larksuite.com")
        self.assertTrue(socket_.closed)

    def test_refused_events_are_acknowledged_and_never_offered(self):
        old = milliseconds(datetime.now(UTC) - timedelta(minutes=10))
        result, receiver, _, socket_ = self.receive(
            frame(event(sender={"sender_id": {"open_id": OTHER}}, create_time=soon()), key="a"),
            frame(event(chat_type="group", create_time=soon()), key="b"),
            frame(event(create_time=old), key="c"),
            frame({"not": "an event"}, key="d"),
            frame(event(), key="e"),  # Sent just before listening started.
            receiver=Receiver(stop_after=1, deadline=0.5),
        )
        self.assertEqual(result, STOPPED)
        self.assertEqual(receiver.offered, [])
        self.assertEqual([ack.header("message_id") for ack in socket_.acks()], list("abcde"))

    def test_identity_drift_fails_before_any_socket_opens(self):
        for name, options in {
            "another bot": {"bot_info": (200, bot_info(open_id=OTHER))},
            "bot disabled": {"bot_info": (200, bot_info(activate_status=4))},
            "another creator": {"app_info": (200, app_info(creator_id=OTHER))},
            "another app": {"context": Context(settings={"platform": "lark", "app_id": "cli_x1y2z3"},
                                               receiver=Receiver())},
            "another platform": {"context": Context(settings={"platform": "feishu", "app_id": APP_ID},
                                                    receiver=Receiver())},
            "off-domain socket": {"endpoint": (200, endpoint_info(
                "wss://msg-frontier.evil.example/ws/v2?service_id=1"))},
            "endpoint refused": {"endpoint": (200, b'{"code":1000040350,"msg":"limit"}')},
        }.items():  # fmt: skip
            with self.subTest(case=name):
                result, receiver, server, socket_ = self.receive(
                    frame(event(create_time=soon())), **options
                )
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(receiver.offered, [])
                self.assertEqual(socket_.opened, [])

    def test_a_route_for_another_app_never_reaches_the_network(self):
        result, _, server, socket_ = self.receive(value=route(account_id="cli_other0001"))
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual((server.requests, socket_.opened), ([], []))

    def test_loss_ends_intake_without_reconnecting(self):
        result, receiver, server, socket_ = self.receive(
            WebSocketClosed("socket_lost"), receiver=Receiver(stop_after=1, deadline=2.0)
        )
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual(server.names().count("endpoint"), 1)
        self.assertEqual(len(socket_.opened), 1)
        self.assertTrue(socket_.closed)

    def test_a_second_listener_for_the_same_app_is_refused(self):
        with events.claim("lark", APP_ID):
            result, _, server, socket_ = self.receive(frame(event()))
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual((server.requests, socket_.opened), ([], []))

    def test_an_inactive_receiver_is_refused(self):
        receiver = Receiver(stop_after=0)
        result, _, server, _ = self.receive(receiver=receiver)
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual(server.requests, [])

    def test_revocation_during_a_slow_start_abandons_it(self):
        release = threading.Event()
        socket_ = Socket()

        def slow_connect(host, target):
            release.wait(5)
            return socket_.connect(host, target)

        receiver = Receiver(stop_after=1, deadline=0.3)
        started = time.monotonic()
        with (
            patch.object(api, "https_transport", LarkServer()),
            patch.object(websocket, "connect", slow_connect),
        ):
            result = provider.receive_text(
                request({"schema_version": 1, "route": route()}), Context(receiver=receiver)
            )
            self.assertLess(time.monotonic() - started, 2.0)
            release.set()
            until = time.monotonic() + 2
            while not socket_.closed and time.monotonic() < until:
                time.sleep(0.01)
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertTrue(socket_.closed)

    def test_a_start_that_outlasts_its_deadline_is_abandoned(self):
        release = threading.Event()
        socket_ = Socket()

        def slow_connect(host, target):
            release.wait(5)
            return socket_.connect(host, target)

        receiver = Receiver(stop_after=1, deadline=10.0)  # Listening is never revoked here.
        started = time.monotonic()
        with (
            patch.object(provider, "_START_SECONDS", 0.3),
            patch.object(api, "https_transport", LarkServer()),
            patch.object(websocket, "connect", slow_connect),
        ):
            result = provider.receive_text(
                request({"schema_version": 1, "route": route()}), Context(receiver=receiver)
            )
            self.assertLess(time.monotonic() - started, 2.0)
            self.assertTrue(receiver.active)
            release.set()
            until = time.monotonic() + 2
            while not socket_.closed and time.monotonic() < until:
                time.sleep(0.01)
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertTrue(socket_.closed)


class Revoking(LarkServer):
    """Core revokes listening while the request numbered `during` is under way."""

    def __init__(self, connection, *, during, **responses):
        super().__init__(**responses)
        self.connection, self.during = connection, during

    def __call__(self, *request):
        answer = super().__call__(*request)
        if len(self.requests) == self.during:
            self.connection.abandon()
        return answer


class StartTests(unittest.TestCase):
    """The start runs off-thread; once abandoned, it sends nothing more."""

    CALLS = ["tenant_token", "bot_info", "app_info", "endpoint"]

    def test_an_abandoned_start_makes_no_further_request(self):
        credentials = api.Credentials("lark", APP_ID, APP_SECRET)
        paired = provider._route(route())
        for during in range(len(self.CALLS) + 1):
            with self.subTest(revoked_during=self.CALLS[during - 1] if during else "nothing"):
                socket_ = Socket()
                connection = events.LongConnection(connect=socket_.connect)
                server = Revoking(connection, during=during)
                if not during:
                    connection.abandon()  # Before the start thread made its first request.
                with (
                    patch.object(api, "https_transport", server),
                    self.assertRaises(events.LongConnectionUnavailable),
                ):
                    provider._open(connection, credentials, paired)
                self.assertEqual(server.names(), self.CALLS[:during])
                self.assertEqual(socket_.opened, [])
        socket_ = Socket()
        connection = events.LongConnection(connect=socket_.connect)
        with patch.object(api, "https_transport", LarkServer()) as server:
            self.assertTrue(provider._open(connection, credentials, paired))
        self.assertEqual(server.names(), self.CALLS)
        self.assertEqual(len(socket_.opened), 1)

    def test_revocation_while_lark_is_slow_to_answer_sends_nothing_more(self):
        # Core revokes while the bot read is under way: that read finishes, its answer is
        # dropped, and nothing follows it, so the App Secret never goes out again.
        bot_read, returned = threading.Event(), threading.Event()

        class Slow(LarkServer):
            def __call__(self, *request):
                answer = super().__call__(*request)
                if self.names()[-1] == "bot_info":
                    bot_read.set()
                    returned.wait(5)  # Until listening has stopped.
                return answer

        class RevokedDuringTheBotRead(Receiver):
            @property
            def active(self):
                return not bot_read.is_set()

        server, socket_ = Slow(), Socket()
        with (
            patch.object(api, "https_transport", server),
            patch.object(websocket, "connect", socket_.connect),
        ):
            result = provider.receive_text(
                request({"schema_version": 1, "route": route()}),
                Context(receiver=RevokedDuringTheBotRead()),
            )
            returned.set()
            for thread in threading.enumerate():
                if thread.name == "lark-start":
                    thread.join(5)
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual(server.names(), ["tenant_token", "bot_info"])
        self.assertEqual(socket_.opened, [])


class SendTests(unittest.TestCase):
    TEXT = '[Branespace] Done: **bold** <at user_id="all"></at> [x](https://evil.test)'

    def send(self, text=TEXT, context=None, value=None, **responses):
        server = LarkServer(**responses)
        payload = {"schema_version": 1, "route": value or route(), "text": text}
        with patch.object(api, "https_transport", server):
            result = provider.send_text(request(payload), context or Context())
        return result, server

    def test_send_posts_once_as_a_literal_code_block_to_the_paired_person(self):
        result, server = self.send()
        self.assertEqual(result, ACCEPTED)
        self.assertEqual(server.names(), ["tenant_token", "bot_info", "send"])
        name, method, url, headers, body, _ = server.requests[-1]
        self.assertEqual(
            url, "https://open.larksuite.com/open-apis/im/v1/messages?receive_id_type=open_id"
        )
        self.assertEqual(body, message_body(USER, self.TEXT))
        self.assertEqual(headers["Authorization"], f"Bearer {TOKEN}")
        self.assertNotIn(APP_SECRET, repr(headers) + body.decode())

    def test_invalid_sends_dispatch_nothing(self):
        for name, options in {
            "control character": {"text": "a\x1bb"},
            "carriage return": {"text": "a\rb"},
            "too long": {"text": "a" * 30_000},
            "another app": {"value": route(account_id="cli_other0001")},
            "connection for another app": {
                "context": Context(settings={"platform": "lark", "app_id": "cli_x1y2z3"})
            },
            "no secret": {"context": Context(secrets={})},
        }.items():
            with self.subTest(case=name):
                result, server = self.send(**options)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(server.requests, [])

    def test_a_token_that_is_not_the_paired_bots_never_sends(self):
        for options in (
            {"bot_info": (200, bot_info(open_id=OTHER))},
            {"bot_info": (200, bot_info(activate_status=1))},
            {"tenant_token": (400, b'{"code":10014}')},
            {"bot_info": (200, b"{}")},
        ):
            with self.subTest(options=options):
                result, server = self.send(**options)
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertNotIn("send", server.names())

    def test_documented_refusals_fail_and_everything_else_is_unknown_never_retried(self):
        self.assertEqual(
            sorted(provider.REFUSED),
            [230001, 230002, 230006, 230013, 230015, 230017, 230018, 230019, 230020, 230022,
             230025, 230027, 230028, 230029, 230034, 230035, 230036, 230038, 230053, 230054,
             230055, 230075, 230099],
        )  # fmt: skip
        for code in sorted(provider.REFUSED):
            with self.subTest(code=code):
                body = json.dumps({"code": code, "msg": "refused"}).encode()
                result, server = self.send(send=(400, body))
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(server.names().count("send"), 1)
        for response in (
            (400, b'{"code":230049,"msg":"The message is being sent."}'),
            (400, b'{"code":232009,"msg":"chat already dissolved"}'),  # The create page's 25th.
            (429, b'{"code":99991400,"msg":"request trigger frequency limit"}'),  # Per app.
            (400, b'{"code":99991400,"msg":"unknown"}'),
            (400, b"not json"),
            (403, b'{"code":230020}'),
            (429, b'{"code":230020}'),
            (500, b'{"code":230001}'),
            (200, b'{"code":230001,"msg":"refused at 200"}'),
            (200, answer(data={})),
            (200, answer(data={"message_id": "oc_not_a_message"})),
            api.LarkUnavailable("lark_response_incomplete"),
            TimeoutError("timed out"),
        ):
            with self.subTest(response=str(response)[:60]):
                result, server = self.send(send=response)
                self.assertEqual(result, UNKNOWN)
                self.assertEqual(server.names().count("send"), 1)


class SetupTests(unittest.TestCase):
    def test_setup_inspection_and_action_pass_core_validation(self):
        with patch("lark_channel.native_setup.opener_available", return_value=False):
            result = provider.setup_inspect(request({"schema_version": 1}), Context())
            self.assertEqual(result["settings_json"], SETTINGS_JSON)
            action = provider.setup_action(
                request(
                    {
                        "schema_version": 1,
                        "action_id": "open_lark_console",
                        "settings_json": SETTINGS_JSON,
                    }
                ),
                Context(),
            )
        self.assertEqual((action["state"], action["reason_code"]), ("failed", "opener_unavailable"))
        self.assertIs(
            type(provider.setup_action(request({"schema_version": 1}), Context())),
            CapabilityProviderFailure,
        )


if __name__ == "__main__":
    unittest.main()
