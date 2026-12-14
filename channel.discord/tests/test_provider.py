"""Registered handlers over Core's public contracts with a fake Discord."""

from __future__ import annotations

import json
import re
import threading
import time
import tomllib
import unittest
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
    CHANNEL_SEND_CAPABILITY,
    validate_channel_payload,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

from discord_channel import gateway, provider, rest, websocket
from discord_channel.native_setup import SETTINGS_JSON
from discord_channel.rest import DiscordUnavailable
from tests.doubles import (
    APPLICATION,
    BOT,
    CHAT,
    GATEWAY_URL,
    MESSAGES,
    OTHER,
    RESUME_URL,
    SETTINGS,
    TOKEN,
    USER,
    Connector,
    Context,
    DiscordApi,
    FakeSocket,
    Receiver,
    canonical,
    dispatch,
    message,
    owner,
    ready,
    route,
    stamp,
)

ROOT = Path(__file__).parents[1]
_CALL = rest.call
INSPECT = {"schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming"}
APP = {"id": APPLICATION, "name": "Brane", "bot": {"id": BOT}, "owner": owner(), "team": None}
SENT = {"id": "1300000000000000500", "channel_id": CHAT, "author": {"id": BOT, "bot": True}}
DOT = chr(0x00B7)
_SKIPPED = ("__pycache__", ".ruff_cache", ".DS_Store")


def request(payload):
    return SimpleNamespace(payload=payload)


def failed(result):
    return type(result) is CapabilityProviderFailure


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "plugin.json").read_text("utf-8")
        self.manifest = json.loads(self.text)

    def test_registration_is_inert_and_matches_the_manifest(self):
        context = Mock()
        with (
            patch.object(provider.rest, "call", side_effect=AssertionError("network")),
            patch.object(provider.websocket, "connect", side_effect=AssertionError("network")),
        ):
            provider.register(context)
        self.assertEqual(context.provide_capability.call_count, 5)
        self.assertEqual(self.manifest["id"], provider.PLUGIN_ID)
        digests = {**CHANNEL_CONTRACT_DIGESTS, **CHANNEL_SETUP_CONTRACT_DIGESTS}
        self.assertEqual(
            {
                item["name"]: item["contract_references"][0]["contract_digest"]
                for item in self.manifest["capabilities"]["provides"]
            },
            digests,
        )
        for call in context.provide_capability.call_args_list:
            self.assertEqual(
                call.kwargs["risk_class"],
                CHANNEL_SETUP_RISKS.get(call.kwargs["capability_name"], "high"),
            )
        self.assertEqual(
            sorted(
                c.kwargs["contract_digest"] for c in context.declare_provider_contract.mock_calls
            ),
            sorted(digests.values()),
        )
        [connection] = self.manifest["connection_types"]
        self.assertEqual(connection["id"], provider.CONNECTION_TYPE)
        self.assertEqual(
            {name: item["required"] for name, item in connection["secret_requirements"].items()},
            {"bot_token": True},
        )
        self.assertEqual(connection["settings_schema"]["properties"], {})

    def test_manifest_bytes_are_canonical_and_artifacts_exact(self):
        self.assertEqual(json.dumps(self.manifest, indent=2, ensure_ascii=False) + "\n", self.text)
        artifacts = self.manifest["runtime_artifacts"]
        self.assertEqual(artifacts, sorted(set(artifacts)))
        shipped = sorted(
            f"discord_channel/{path.name}"
            for path in (ROOT / "discord_channel").iterdir()
            if path.suffix == ".py"
        )
        self.assertEqual(artifacts, shipped)

    def test_one_version_everywhere(self):
        version = self.manifest["version"]
        self.assertEqual(version, "0.2.0")
        project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
        self.assertEqual(project["version"], version)
        release = ".".join(version.split(".")[:2])
        agent = f"DiscordBot (https://branespace.ai, {release})"
        self.assertEqual((rest._USER_AGENT, websocket._USER_AGENT), (agent, agent))
        readme = (ROOT / "README.md").read_text("utf-8")
        pattern = r"`ai\.branespace\.channel\.discord` " + re.escape(version) + r"\b"
        self.assertIsNotNone(re.search(pattern, readme))
        catalog = json.loads((ROOT / "catalog.json").read_text("utf-8"))
        self.assertEqual(catalog["plugin_id"], provider.PLUGIN_ID)
        self.assertLessEqual(len(catalog["summary"].encode()), 512)
        self.assertLessEqual(len(catalog["description"].encode()), 4096)
        self.assertIn("not made or endorsed by Discord", catalog["description"])

    def test_files_are_printable_ascii_with_lf_and_within_the_size_rules(self):
        for path in sorted([ROOT, *ROOT.rglob("*")]):
            if any(part in _SKIPPED for part in path.relative_to(ROOT).parts):
                continue
            with self.subTest(path=str(path.relative_to(ROOT))):
                if path.is_dir():
                    entries = [item for item in path.iterdir() if item.name not in _SKIPPED]
                    self.assertLessEqual(len(entries), 15)
                    continue
                data = path.read_bytes()
                self.assertTrue(all(byte == 10 or 32 <= byte <= 126 for byte in data))
                self.assertTrue(not data or data.endswith(b"\n"))
                self.assertLessEqual(data.count(b"\n"), 1000)


class ProviderTestCase(unittest.TestCase):
    def setUp(self):
        gateway._identified.clear()
        self.addCleanup(gateway._identified.clear)
        self.holds = rest.Holds()
        replacement = patch.object(rest, "HOLDS", self.holds)
        replacement.start()
        self.addCleanup(replacement.stop)

    def discord(self, responses=None):
        api = DiscordApi(responses)
        replacement = patch.object(
            provider.rest, "call", side_effect=lambda *a, **k: _CALL(*a, transport=api, **k)
        )
        replacement.start()
        self.addCleanup(replacement.stop)
        return api


class InspectionTests(ProviderTestCase):
    def test_inspection_offers_only_the_application_owners_direct_message(self):
        api = self.discord()
        context = Context()
        result = provider.inspect_destinations(request(INSPECT), context)
        validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)
        self.assertEqual(
            result["destinations"],
            [
                {
                    "account_id": BOT,
                    "chat_id": CHAT,
                    "participant_id": USER,
                    "direction": "incoming",
                    "settings_json": canonical(SETTINGS),
                    "label": f"@ivan.fixture {DOT} Ivan Fixture {DOT} Discord",
                }
            ],
        )
        self.assertEqual(context.requested, [provider.CONNECTION_TYPE])
        self.assertEqual(
            api.keys(), ["GET /users/@me", "GET /applications/@me", "POST /users/@me/channels"]
        )
        self.assertEqual(api.calls[2][2], {"recipient_id": USER})
        self.assertEqual(
            {headers["Authorization"] for _, headers, _, _ in api.calls}, {"Bot " + TOKEN}
        )

    def test_a_team_owned_application_offers_nobody(self):
        for application in (
            {**APP, "team": {"id": "1500000000000000001", "members": []}},
            {**APP, "owner": owner(flags=1 << 10)},
        ):
            with self.subTest(application=application):
                api = self.discord({"GET /applications/@me": application})
                result = provider.inspect_destinations(request(INSPECT), Context())
                self.assertEqual(result, {"schema_version": 1, "destinations": []})
                self.assertNotIn("POST /users/@me/channels", api.keys())

    def test_self_direction_and_failures_never_produce_destinations(self):
        api = self.discord()
        empty = provider.inspect_destinations(request({**INSPECT, "direction": "self"}), Context())
        self.assertEqual((empty, api.calls), ({"schema_version": 1, "destinations": []}, []))
        cases = (
            (Context(secrets={}), {}),
            (Context(secrets={"bot_token": "not a token"}), {}),
            (Context(connection_type="ai.example.other"), {}),
            (Context(), {"GET /users/@me": {"id": BOT, "bot": False}}),
            (Context(), {"GET /users/@me": {"id": BOT}}),
            (Context(), {"GET /users/@me": (401, {})}),
            (Context(), {"GET /applications/@me": {**APP, "bot": {"id": OTHER}}}),
            (Context(), {"GET /applications/@me": {**APP, "id": "0"}}),
            (Context(), {"GET /applications/@me": {**APP, "owner": None}}),
            (Context(), {"GET /applications/@me": {**APP, "owner": owner(bot=True)}}),
            (Context(), {"GET /applications/@me": {**APP, "owner": owner(BOT)}}),
            (Context(), {"GET /applications/@me": {**APP, "owner": owner(flags="0")}}),
            (Context(), {"POST /users/@me/channels": {"id": CHAT, "type": 3}}),
            (
                Context(),
                {"POST /users/@me/channels": {"id": CHAT, "type": 1, "recipients": [owner(OTHER)]}},
            ),
            (
                Context(),
                {
                    "POST /users/@me/channels": {
                        "id": CHAT,
                        "type": 1,
                        "recipients": [owner(), owner(OTHER)],
                    }
                },
            ),
            (Context(), {"POST /users/@me/channels": {"id": USER, "type": 1}}),
            (Context(), {"POST /users/@me/channels": (403, {})}),
            (Context(), {"POST /users/@me/channels": DiscordUnavailable("discord_unreachable")}),
        )
        for context, responses in cases:
            with self.subTest(responses=responses):
                self.discord(responses)
                self.assertTrue(failed(provider.inspect_destinations(request(INSPECT), context)))
        changed = provider.inspect_destinations(
            request({**INSPECT, "settings_json": '{"transport":"webhook"}'}), Context()
        )
        self.assertTrue(failed(changed))


class ReceiveTests(ProviderTestCase):
    def receive(self, *sockets, receiver=None, responses=None, connector=None):
        api = self.discord(responses)
        connector = connector or Connector(*sockets)
        receiver = receiver or Receiver(stop_after=1)
        with patch.object(provider.websocket, "connect", connector):
            result = provider.receive_text(
                request({"schema_version": 1, "route": route()}), Context(receiver=receiver)
            )
        return result, receiver, api, connector

    def test_receive_offers_only_the_paired_users_fresh_plain_text(self):
        socket = FakeSocket(
            [
                ready(1),
                dispatch(2, "MESSAGE_CREATE", message("1300000000000000301", user=OTHER)),
                dispatch(
                    3,
                    "MESSAGE_CREATE",
                    message("1300000000000000302", timestamp=stamp(ahead=-600)),
                ),
                dispatch(4, "MESSAGE_CREATE", message("1300000000000000303", "[Branespace] x")),
                dispatch(5, "MESSAGE_CREATE", message("1300000000000000304", attachments=[{}])),
                dispatch(6, "MESSAGE_UPDATE", message("1300000000000000305", "Edited")),
                dispatch(7, "MESSAGE_CREATE", message("1300000000000000306", "  /status  ")),
            ]
        )
        result, receiver, api, connector = self.receive(socket)
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        [offered] = receiver.offered
        self.assertEqual(
            (
                offered.external_id,
                offered.account_id,
                offered.chat_id,
                offered.participant_id,
                offered.direction,
                offered.text,
            ),
            ("1300000000000000306", BOT, CHAT, USER, "incoming", "/status"),
        )
        self.assertEqual(api.keys(), ["GET /users/@me", "GET /gateway/bot"])
        self.assertEqual(connector.opened, [GATEWAY_URL])
        self.assertEqual((socket.sent[0]["op"], socket.sent[0]["d"]["intents"]), (2, 4096))
        self.assertEqual(socket.codes, [1000])
        with gateway.claim(BOT):  # Released for the next listener, as /new requires.
            pass

    def test_receive_fails_closed_before_connecting_on_identity_drift(self):
        for responses in (
            {"GET /users/@me": {"id": OTHER, "bot": True}},
            {"GET /users/@me": (401, {})},
            {
                "GET /gateway/bot": {
                    "url": "wss://evil.test",
                    "session_start_limit": {"remaining": 5},
                }
            },
            {"GET /gateway/bot": {"url": GATEWAY_URL, "session_start_limit": {"remaining": 0}}},
            {"GET /gateway/bot": {"url": GATEWAY_URL}},
        ):
            with self.subTest(responses=responses):
                result, _, _, connector = self.receive(FakeSocket([ready(1)]), responses=responses)
                self.assertTrue(failed(result))
                self.assertEqual(connector.opened, [])
        for script in ([ready(1, user=OTHER)], [ready(1, application=OTHER)]):
            with self.subTest(script=script):
                gateway._identified.clear()
                socket = FakeSocket(script)
                result, _, _, _ = self.receive(socket)
                self.assertTrue(failed(result))
                self.assertEqual(socket.codes, [1000])
        with (
            patch.object(provider.rest, "call") as network,
            patch.object(provider.websocket, "connect") as connect,
        ):
            for context, value in (
                (Context(), route()),
                (Context(receiver=Receiver(stop_after=0)), route()),
                (Context(receiver=Receiver(), secrets={}), route()),
                (Context(receiver=Receiver(), secrets={"bot_token": "not a token"}), route()),
                (Context(receiver=Receiver()), route(account_id=OTHER)),
            ):
                result = provider.receive_text(
                    request({"schema_version": 1, "route": value}), context
                )
                self.assertTrue(failed(result))
        network.assert_not_called()
        connect.assert_not_called()

    def test_a_second_session_for_the_same_bot_is_refused(self):
        with gateway.claim(BOT):
            result, _, api, connector = self.receive(FakeSocket([ready(1)]))
        self.assertTrue(failed(result))
        self.assertEqual((api.calls, connector.opened), ([], []))

    def test_loss_and_invalid_sessions_end_intake_without_restart(self):
        for ending in ("LOSS", {"op": 9, "d": True}, {"op": 9, "d": False}):
            with self.subTest(ending=ending):
                gateway._identified.clear()
                result, receiver, api, connector = self.receive(
                    FakeSocket([ready(1), ending]), FakeSocket([ready(1)])
                )
                self.assertTrue(failed(result))
                self.assertEqual(connector.opened, [GATEWAY_URL])
                self.assertEqual(api.keys(), ["GET /users/@me", "GET /gateway/bot"])

    def test_a_gateway_reconnect_resumes_without_losing_or_repeating_input(self):
        old = FakeSocket([ready(1), {"op": 7, "d": None}])
        new = FakeSocket(
            [
                dispatch(2, "MESSAGE_CREATE", message("1300000000000000401", "Book a table")),
                dispatch(3, "RESUMED"),
            ]
        )
        result, receiver, _, connector = self.receive(old, new)
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        self.assertEqual([item.text for item in receiver.offered], ["Book a table"])
        self.assertEqual(connector.opened, [GATEWAY_URL, RESUME_URL])
        self.assertEqual((old.codes, new.codes, new.sent[0]["op"]), ([4000], [1000], 6))

    def test_revocation_stops_listening_and_starting_promptly(self):
        receiver = Receiver(stop_after=100, deadline=0.3)
        started = time.monotonic()
        result, _, _, _ = self.receive(FakeSocket([ready(1)]), receiver=receiver)
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        self.assertLess(time.monotonic() - started, 2.0)
        release = threading.Event()
        self.addCleanup(release.set)

        def slow(url, *, timeout):
            release.wait(3)
            return FakeSocket([ready(1)])

        started = time.monotonic()
        result, _, _, _ = self.receive(receiver=Receiver(deadline=0.3), connector=slow)
        self.assertTrue(failed(result))
        self.assertLess(time.monotonic() - started, 2.0)

    def test_an_abandoned_start_stops_using_the_token(self):
        release = threading.Event()
        self.addCleanup(release.set)
        api = self.discord()
        identity = provider._identity

        def slow(token):
            release.wait(3)
            return identity(token)

        connector = Connector(FakeSocket([ready(1)]))
        with (
            patch.object(provider, "_identity", slow),
            patch.object(provider.websocket, "connect", connector),
        ):
            result = provider.receive_text(
                request({"schema_version": 1, "route": route()}),
                Context(receiver=Receiver(deadline=0.3)),
            )
            self.assertTrue(failed(result))
            release.set()  # The in-flight Get Current User finishes after revocation...
            until = time.monotonic() + 2
            while not api.calls and time.monotonic() < until:
                time.sleep(0.01)
            time.sleep(0.2)
        # ...and nothing after it: no Get Gateway Bot, no Gateway connection.
        self.assertEqual((api.keys(), connector.opened), (["GET /users/@me"], []))


class SendTests(ProviderTestCase):
    def send(self, text="[Branespace] Done: *bold* <@1> https://example.com", responses=None):
        api = self.discord(responses)
        result = provider.send_text(
            request({"schema_version": 1, "route": route(), "text": text}), Context()
        )
        return result, api

    def test_send_posts_once_as_literal_text_that_mentions_nobody(self):
        result, api = self.send()
        validate_channel_payload(CHANNEL_SEND_CAPABILITY, result, response=True)
        self.assertEqual(result, {"schema_version": 1, "state": "accepted"})
        [(key, headers, body, _)] = api.calls
        self.assertEqual(
            (key, body),
            (
                MESSAGES,
                {
                    "content": "\\[Branespace\\] Done\\: \\*bold\\* \\<\\@1\\> "
                    "https\\://example\\.com",
                    "allowed_mentions": {"parse": []},
                    "flags": 4,
                },
            ),
        )
        self.assertEqual(headers["Authorization"], "Bot " + TOKEN)

    def test_send_outcomes_are_never_retried(self):
        cases = (
            ({MESSAGES: (403, {})}, "failure"),
            ({MESSAGES: (404, {})}, "failure"),
            ({MESSAGES: (400, {})}, "failure"),
            ({MESSAGES: (429, {"retry-after": "2"})}, "failure"),
            ({MESSAGES: DiscordUnavailable("discord_unreachable")}, "outcome_unknown"),
            ({MESSAGES: (502, {})}, "outcome_unknown"),
            ({MESSAGES: (500, {})}, "outcome_unknown"),
            ({MESSAGES: {**SENT, "channel_id": OTHER}}, "outcome_unknown"),
            ({MESSAGES: {**SENT, "author": {"id": OTHER}}}, "outcome_unknown"),
            ({MESSAGES: {**SENT, "author": None}}, "outcome_unknown"),
            ({MESSAGES: {**SENT, "id": "not an id"}}, "outcome_unknown"),
        )
        for responses, expected in cases:
            with self.subTest(responses=responses):
                self.holds._until.clear()
                result, api = self.send(responses=responses)
                self.assertEqual(api.keys(), [MESSAGES])
                if expected == "failure":
                    self.assertTrue(failed(result))
                else:
                    self.assertEqual(result, {"schema_version": 1, "state": expected})

    def test_invalid_sends_dispatch_nothing_and_nothing_is_cut(self):
        # "\[Branespace\] " is 15 units once escaped, so 1,985 more fit in 2,000.
        for text in ("No prefix", "[Branespace] " + "x" * 1_986, "[Branespace] " + "." * 993):
            with self.subTest(size=len(text)):
                result, api = self.send(text)
                self.assertTrue(failed(result))
                self.assertEqual(api.calls, [])
        result, api = self.send("[Branespace] " + "x" * 1_985)
        self.assertEqual(result["state"], "accepted")
        self.assertEqual(len(api.calls[0][2]["content"]), 2_000)
        for secrets in ({}, {"bot_token": "not a token"}):
            api = self.discord()
            result = provider.send_text(
                request({"schema_version": 1, "route": route(), "text": "[Branespace] x"}),
                Context(secrets=secrets),
            )
            self.assertTrue(failed(result))
            self.assertEqual(api.calls, [])

    def test_discords_announced_waits_come_before_the_one_attempt(self):
        exhausted = {"x-ratelimit-remaining": "0", "x-ratelimit-reset-after": "0.3"}
        api = self.discord(
            {
                MESSAGES: [
                    (200, exhausted, json.dumps(SENT).encode()),
                    SENT,
                    (429, {"retry-after": "30"}),
                ]
            }
        )
        payload = {"schema_version": 1, "route": route(), "text": "[Branespace] x"}
        self.assertEqual(provider.send_text(request(payload), Context())["state"], "accepted")
        started = time.monotonic()
        self.assertEqual(provider.send_text(request(payload), Context())["state"], "accepted")
        self.assertGreaterEqual(time.monotonic() - started, 0.25)
        self.assertTrue(failed(provider.send_text(request(payload), Context())))
        # Discord asked for 30 seconds: the next send is refused without being sent.
        self.assertTrue(failed(provider.send_text(request(payload), Context())))
        self.assertEqual(api.keys(), [MESSAGES] * 3)


if __name__ == "__main__":
    unittest.main()
