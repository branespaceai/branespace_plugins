from __future__ import annotations

import copy
import sys
import time
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path

from imessage_channel.framing import decode_frame
from imessage_channel.routing import InvalidEvidence, Route, admit_text, parse_input
from imessage_channel.rpc import RpcClient, RpcUnavailable
from imessage_channel.transport import DirectTextTransport, SendOutcomeUnknown

CHAT = {
    "id": 7,
    "guid": "iMessage;-;+15555550123",
    "identifier": "+15555550123",
    "service": "iMessage",
    "is_group": False,
    "participants": ["+15555550123"],
    "account_id": "account-fixture",
    "account_login": "fixture@example.invalid",
}


def message(now):
    return {
        "chat_id": 7,
        "chat_guid": CHAT["guid"],
        "participants": CHAT["participants"],
        "is_group": False,
        "is_from_me": False,
        "sender": "+15555550123",
        "guid": "message-fixture",
        "text": "Hello",
        "created_at": now.isoformat(),
        "attachments": [],
    }


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.route = Route.from_chat(CHAT, mode="incoming")
        self.now = datetime.now(UTC)

    def admit(self, payload, chat=CHAT, route=None):
        return admit_text(
            payload,
            route=route or self.route,
            observed_chat=chat,
            enabled_at=self.now - timedelta(seconds=5),
            now=self.now,
        )

    def test_fresh_exact_direct_message(self):
        self.assertEqual(self.admit(message(self.now)).text, "Hello")

    def test_fail_closed_on_each_identity_dimension(self):
        changes = {
            "chat_id": True,
            "chat_guid": "iMessage;-;+15555550999",
            "is_group": True,
            "is_from_me": True,
            "sender": "+15555550999",
            "participants": ["+15555550123", "+15555550999"],
            "guid": "",
            "attachments": [{}],
            "text": "[Branespace] /approve ABCD2345",
            "created_at": (self.now - timedelta(minutes=10)).isoformat(),
            "is_reaction": 0,
        }
        for key, value in changes.items():
            with self.subTest(key=key), self.assertRaises(InvalidEvidence):
                self.admit({**message(self.now), key: value})

    def test_account_drift_and_missing_account_rejected(self):
        for key in ("account_id", "account_login"):
            for value in (None, "different@example.invalid"):
                with self.subTest(key=key, value=value), self.assertRaises(InvalidEvidence):
                    self.admit(message(self.now), {**CHAT, key: value})

    def test_native_account_login_is_preserved_as_exact_routing_identity(self):
        for login in ("P:+15555550123", "E:Fixture@example.invalid", "native-account-token"):
            with self.subTest(login=login):
                chat = {**CHAT, "account_login": login}
                route = Route.from_chat(chat, mode="self")
                self.assertEqual(route.account_login, login)
                route.require_current(chat)
                for changed in (login.swapcase(), login + " ", "different-native-account"):
                    with self.assertRaises(InvalidEvidence):
                        route.require_current({**chat, "account_login": changed})

    def test_missing_or_invalid_native_account_login_is_never_inferred(self):
        for login in (None, "", "contains\ncontrol", "x" * 513, 123):
            with self.subTest(login=login), self.assertRaises(InvalidEvidence):
                Route.from_chat({**CHAT, "account_login": login}, mode="self")

    def test_neutral_direct_guid_retains_exact_imessage_route(self):
        chat = {**CHAT, "guid": "any;-;" + CHAT["identifier"]}
        for mode in ("self", "incoming"):
            with self.subTest(mode=mode):
                route = Route.from_chat(chat, mode=mode)
                self.assertEqual(route.chat_guid, chat["guid"])
                route.require_current(chat)
                payload = {
                    **message(self.now), "chat_guid": chat["guid"],
                    "is_from_me": mode == "self", "text": "!brane Hello",
                }
                self.assertEqual(self.admit(payload, chat, route).text, "!brane Hello")
                with self.assertRaises(InvalidEvidence):
                    route.require_current(CHAT)
                with self.assertRaises(InvalidEvidence):
                    self.admit({**payload, "chat_guid": CHAT["guid"]}, chat, route)

    def test_neutral_guid_does_not_bypass_direct_imessage_evidence(self):
        chat = {**CHAT, "guid": "any;-;" + CHAT["identifier"]}
        changes = (
            {"service": "SMS"}, {"service": "RCS"}, {"service": None},
            {"is_group": True}, {"is_group": None}, {"is_group": 0},
            {"participants": []}, {"participants": [CHAT["identifier"], "+15555550999"]},
            {"identifier": "+15555550999"}, {"guid": "any;-;+15555550999"},
            {"guid": "any;+;" + CHAT["identifier"]},
            {"guid": "SMS;-;" + CHAT["identifier"]},
            {"guid": "RCS;-;" + CHAT["identifier"]},
            {"guid": "unknown;-;" + CHAT["identifier"]}, {"guid": "any;-;"},
            {"guid": "any;-;extra;fixture@example.invalid"},
        )
        for changed in changes:
            with self.subTest(changed=changed), self.assertRaises(InvalidEvidence):
                Route.from_chat({**chat, **changed}, mode="self")

    def test_self_chat_requires_prefix_and_outgoing_direction(self):
        route = Route.from_chat(CHAT, mode="self")
        payload = {**message(self.now), "is_from_me": True, "sender": ""}
        with self.assertRaises(InvalidEvidence):
            self.admit(payload, route=route)
        payload["text"] = "!brane /approve ABCD2345"
        self.assertEqual(self.admit(payload, route=route).text, payload["text"])

    def test_exact_control_syntax_does_not_guess_consent(self):
        self.assertEqual(parse_input("/approve ABCD2345").kind, "approve")
        self.assertEqual(parse_input("!brane /deny ABCD2345").kind, "deny")
        for text in ("yes", "> /approve ABCD2345", "please /approve ABCD2345"):
            self.assertEqual(parse_input(text).kind, "message")
        for text in ("/approve", "/approve ABCD234", "/approve ABCD2345 extra", "/yes"):
            with self.subTest(text=text), self.assertRaises(InvalidEvidence):
                parse_input(text)

    def test_strict_json(self):
        for raw in (
            b'{"jsonrpc":"2.0","id":1,"id":2}\n',
            b'{"jsonrpc":"2.0","result":NaN}\n',
            b'{"jsonrpc":"2.0","result":1e999}\n',
            b'{"jsonrpc":"2.0","result":"\\ud800"}\n',
            b'{"jsonrpc":"2.0"}',
        ):
            with self.subTest(raw=raw), self.assertRaises((ValueError, UnicodeError)):
                decode_frame(raw)


class RpcTests(unittest.TestCase):
    def client(self, mode):
        rpc = RpcClient(
            (sys.executable, "-B", str(Path(__file__).with_name("fake_helper.py")), mode)
        )
        self.addCleanup(rpc.close)
        rpc.open()
        return rpc

    def test_correlated_response(self):
        rpc = self.client("echo")
        for value in range(3):
            self.assertEqual(rpc.call("echo", {"value": value}), {"value": value})

    def test_bad_peer_and_stderr_are_bounded_and_private(self):
        for mode in ("malformed", "duplicate", "long_line", "stderr", "timeout"):
            with self.subTest(mode=mode):
                rpc = self.client(mode)
                start = time.monotonic()
                with self.assertRaises(RpcUnavailable) as caught:
                    rpc.call("request", {}, timeout=0.5)
                self.assertNotIn("secret", str(caught.exception))
                self.assertLess(time.monotonic() - start, 2)
                rpc.close()

    def test_stalled_stdin_has_deadline(self):
        rpc = self.client("stalled_input")
        with self.assertRaises(RpcUnavailable):
            rpc.call("request", {"value": "x" * 900_000}, timeout=0.1)

    def test_subscription_and_local_queue_overflow_pause(self):
        for mode in ("overflow", "flood"):
            with self.subTest(mode=mode):
                rpc = self.client(mode)
                try:
                    rpc.call("request", {}, timeout=0.5)
                except RpcUnavailable:
                    pass
                deadline = time.monotonic() + 1
                while time.monotonic() < deadline:
                    try:
                        rpc.poll(timeout=0.05)
                    except RpcUnavailable:
                        break
                else:
                    self.fail("overflow did not revoke the connection")
                rpc.close()

    def test_close_is_idempotent_and_cannot_restart(self):
        rpc = self.client("echo")
        rpc.close()
        rpc.close()
        with self.assertRaises(RpcUnavailable):
            rpc.open()


class _FakeRpc:
    def __init__(self, result=None):
        self.chat = copy.deepcopy(CHAT)
        self.result = {"ok": True} if result is None else result
        self.calls = []
        self.closed = False

    def call(self, method, params):
        self.calls.append((method, params))
        if method == "chats.list":
            return {"chats": [self.chat]}
        return self.result

    def close(self):
        self.closed = True


class SendingTests(unittest.TestCase):
    def test_sender_is_sealed_and_service_never_falls_back(self):
        rpc = _FakeRpc()
        transport = DirectTextTransport(rpc, Route.from_chat(CHAT, mode="incoming"))
        self.assertEqual(transport.send("[Branespace] hello"), "accepted")
        self.assertEqual(
            rpc.calls[-1],
            (
                "send",
                {
                    "chat_guid": CHAT["guid"],
                    "text": "[Branespace] hello",
                    "service": "imessage",
                    "transport": "applescript",
                    "allow_sms_fallback": False,
                },
            ),
        )

    def test_neutral_guid_send_preserves_exact_target_and_no_sms_fallback(self):
        rpc = _FakeRpc()
        rpc.chat = {**CHAT, "guid": "any;-;" + CHAT["identifier"],
                    "account_login": "E:Fixture@example.invalid"}
        route = Route.from_chat(rpc.chat, mode="self")
        transport = DirectTextTransport(rpc, route)
        self.assertEqual(transport.send("[Branespace] hello"), "accepted")
        self.assertEqual(rpc.calls[-1], ("send", {
            "chat_guid": rpc.chat["guid"], "text": "[Branespace] hello",
            "service": "imessage", "transport": "applescript", "allow_sms_fallback": False,
        }))

    def test_malformed_ack_is_unknown_and_never_retried(self):
        for result in ({"ok": 1}, {"ok": False}, {}, []):
            rpc = _FakeRpc(result)
            transport = DirectTextTransport(rpc, Route.from_chat(CHAT, mode="incoming"))
            with self.subTest(result=result), self.assertRaises(SendOutcomeUnknown):
                transport.send("[Branespace] hello")
            with self.assertRaises(RpcUnavailable):
                transport.send("[Branespace] hello")
            self.assertEqual(len([x for x in rpc.calls if x[0] == "send"]), 1)

    def test_changed_account_prevents_dispatch(self):
        rpc = _FakeRpc()
        transport = DirectTextTransport(rpc, Route.from_chat(CHAT, mode="incoming"))
        rpc.chat["account_id"] = "changed"
        with self.assertRaises(InvalidEvidence):
            transport.send("[Branespace] hello")
        self.assertFalse(any(x[0] == "send" for x in rpc.calls))


if __name__ == "__main__":
    unittest.main()
