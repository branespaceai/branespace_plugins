"""The stdio JSON-RPC client against a real fake signal-cli subprocess."""

from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

from signal_channel import signal_cli
from signal_channel.routing import may_be_note_to_self
from signal_channel.rpc import PROTOCOL_REFUSALS, RpcClient, RpcError, RpcUnavailable
from tests.doubles import ACI, NUMBER, isolated_state, note, script


class RpcTests(unittest.TestCase):
    def client(self, *, keep=None, notification_limit=128, **behavior):
        state = isolated_state()
        state.__enter__()
        self.addCleanup(state.__exit__, None, None, None)
        cli, _ = signal_cli.find()
        data = Path(tempfile.mkdtemp())
        script(data, **behavior)
        client = RpcClient(
            signal_cli.session_command(cli, data, NUMBER),
            cwd=str(data),
            env=signal_cli.environment(cli.executable),
            notifications=frozenset(("receive",)),
            keep=keep,
            notification_limit=notification_limit,
        )
        self.addCleanup(client.close, grace=0.5)
        client.open()
        return client

    def test_requests_and_manual_receive_notifications(self):
        client = self.client(notifications=[{"text": "!brane hello"}])
        self.assertEqual(client.call("version", {}, timeout=10), {"version": "0.14.8"})
        self.assertEqual(client.call("subscribeReceive", {}, timeout=10), 0)
        deadline = time.monotonic() + 5
        item = None
        while item is None and time.monotonic() < deadline:
            item = client.poll(timeout=0.2)
        method, params = item
        self.assertEqual(method, "receive")
        self.assertEqual(set(params), {"subscription", "result"})

    def test_error_codes_are_kept_and_messages_are_not(self):
        client = self.client(version=-1)
        with self.assertRaises(RpcError) as raised:
            client.call("version", {}, timeout=10)
        self.assertEqual(raised.exception.code, -1)
        self.assertNotIn("PRIVATE", str(raised.exception))
        self.assertNotIn(NUMBER, str(raised.exception))
        with self.assertRaises(RpcError) as raised:
            client.call("unregister", {}, timeout=10)
        self.assertIn(raised.exception.code, PROTOCOL_REFUSALS)

    def test_unknown_notifications_are_ignored(self):
        other = {"raw": {"jsonrpc": "2.0", "method": "somethingElse", "params": {}}}
        client = self.client(notifications=[other, {"text": "!brane hello"}])
        client.call("subscribeReceive", {}, timeout=10)
        deadline = time.monotonic() + 5
        item = None
        while item is None and time.monotonic() < deadline:
            item = client.poll(timeout=0.2)
        self.assertEqual(item[0], "receive")

    def test_filtered_notifications_never_fill_the_queue(self):
        # A burst of other traffic is dropped on the reader thread, before the bounded queue.
        other = "00000000-0000-4000-8000-000000000000"
        client = self.client(
            notifications=[{"text": "!brane x", "to": other}] * 5 + [{"text": "!brane kept"}],
            keep=lambda params: may_be_note_to_self(params, ACI),
            notification_limit=1,
        )
        client.call("subscribeReceive", {}, timeout=10)
        deadline = time.monotonic() + 5
        item = None
        while item is None and time.monotonic() < deadline:
            item = client.poll(timeout=0.2)
        message = item[1]["result"]["envelope"]["syncMessage"]["sentMessage"]["message"]
        self.assertEqual(message, "!brane kept")
        self.assertIsNone(client.poll(timeout=0.2))
        self.assertEqual(client.call("version", {}, timeout=10), {"version": "0.14.8"})

    def test_oversized_output_and_exit_fail_closed(self):
        for last in ("OVERSIZE", "EXIT"):
            with self.subTest(last=last):
                client = self.client(notifications=[last])
                client.call("subscribeReceive", {}, timeout=10)
                deadline = time.monotonic() + 5
                with self.assertRaises(RpcUnavailable):
                    while time.monotonic() < deadline:
                        client.poll(timeout=0.2)
                with self.assertRaises(RpcUnavailable):
                    client.call("version", {}, timeout=5)

    def test_a_silent_signal_cli_times_out_and_stops(self):
        client = self.client(send="hang")
        started = time.monotonic()
        with self.assertRaises(RpcUnavailable):
            client.call("send", {"noteToSelf": True, "message": "[Branespace] x"}, timeout=0.5)
        self.assertLess(time.monotonic() - started, 5)
        with self.assertRaises(RpcUnavailable):
            client.call("version", {}, timeout=5)

    def test_parameters_are_checked_before_starting(self):
        with self.assertRaises(ValueError):
            RpcClient((), cwd="/", env={}, notifications=frozenset())
        with self.assertRaises(ValueError):
            RpcClient(("/bin/x",), cwd="relative", env={}, notifications=frozenset())
        with self.assertRaises(ValueError):
            RpcClient(("/bin/x",), cwd="/", env={}, notifications=frozenset(), keep="all")
        client = RpcClient(("/bin/x",), cwd="/", env={}, notifications=frozenset())
        with self.assertRaises(ValueError):
            client.call("version", {}, timeout=241)
        self.assertEqual(note()["subscription"], 0)


if __name__ == "__main__":
    unittest.main()
