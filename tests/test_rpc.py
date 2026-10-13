"""Bounded stdio JSON-RPC with disposable subprocesses; nothing touches WhatsApp."""

from __future__ import annotations

import sys
import time
import unittest

from tests.doubles import FAKE, environment
from whatsapp_channel.framing import decode_frame
from whatsapp_channel.rpc import RpcClient, RpcError, RpcUnavailable

ARGV = (sys.executable, "-B", FAKE, "session", "/unused")


def client(behavior, **options):
    value = RpcClient(ARGV, cwd="/", env=environment({"rpc": behavior}),
                      notifications=frozenset({"message"}), **options)
    value.open()
    return value


class FramingTests(unittest.TestCase):
    def test_frames_are_strict(self):
        self.assertEqual(decode_frame(b'{"jsonrpc":"2.0","method":"m","params":{}}\n')["method"], "m")
        for raw in (
            b'{"jsonrpc":"2.0"}', b'{"jsonrpc":"1.0"}\n', b'[]\n', b'{"jsonrpc":"2.0","a":1,"a":2}\n',
            b'{"jsonrpc":"2.0","x":NaN}\n', b'{"jsonrpc":"2.0","x":1e999}\n', b"\xff\n",
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                decode_frame(raw)


class RpcTests(unittest.TestCase):
    def test_request_result_and_notification_are_separate(self):
        with self.subTest("echo"):
            rpc = client("echo")
            try:
                self.assertEqual(rpc.call("anything", {"value": 1}), {"value": 1})
                self.assertEqual(rpc.poll(timeout=1), ("message", {"n": 1}))
            finally:
                rpc.close()

    def test_bounded_refusal_code_is_distinct_from_transport_loss(self):
        rpc = client("refusal")
        try:
            with self.assertRaises(RpcError) as caught:
                rpc.call("send", {})
            self.assertEqual(caught.exception.code, "not_authorized")
        finally:
            rpc.close()

    def test_diagnostics_never_become_error_codes(self):
        rpc = client("stderr")
        try:
            with self.assertRaises(RpcUnavailable) as caught:
                rpc.call("send", {})
            self.assertEqual(str(caught.exception), "helper_request_failed")
        finally:
            rpc.close()

    def test_malformed_duplicate_and_oversized_frames_fail_closed(self):
        for behavior in ("malformed", "duplicate", "long_line", "unknown_notification"):
            with self.subTest(behavior=behavior):
                rpc = client(behavior)
                try:
                    with self.assertRaises(RpcUnavailable):
                        rpc.call("send", {}, timeout=3)
                        deadline = time.monotonic() + 3
                        while time.monotonic() < deadline:
                            rpc.poll(timeout=0.2)
                finally:
                    rpc.close()

    def test_timeout_and_flood_are_terminal(self):
        rpc = client("timeout")
        try:
            with self.assertRaises(RpcUnavailable):
                rpc.call("send", {}, timeout=0.3)
            with self.assertRaises(RpcUnavailable):
                rpc.call("send", {}, timeout=0.3)
        finally:
            rpc.close()
        rpc = client("flood", notification_limit=16)
        try:
            rpc.call("send", {})
            with self.assertRaises(RpcUnavailable):
                for _ in range(400):
                    rpc.poll(timeout=0.05)
        finally:
            rpc.close()

    def test_queued_notifications_drain_before_exit_is_reported(self):
        rpc = RpcClient((sys.executable, "-B", FAKE, "link", "/nonexistent-device"),
                        cwd="/", env=environment({"link": "expire"}),
                        notifications=frozenset({"qr", "closed"}))
        rpc.open()
        try:
            seen = []
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                try:
                    item = rpc.poll(timeout=0.2)
                except RpcUnavailable:
                    break
                if item:
                    seen.append(item[0])
            self.assertEqual(seen, ["qr", "closed"])
        finally:
            rpc.close()

    def test_construction_is_inert_and_close_is_bounded(self):
        rpc = RpcClient(ARGV, cwd="/", env=environment({"rpc": "stalled"}),
                        notifications=frozenset())
        with self.assertRaises(RpcUnavailable):
            rpc.call("send", {})
        rpc.close()
        rpc = client("stalled")
        started = time.monotonic()
        rpc.close(grace=0.2)
        self.assertLess(time.monotonic() - started, 3)
        with self.assertRaises(RpcUnavailable):
            rpc.open()

    def test_invalid_construction_is_rejected(self):
        for argv, cwd, env in (
            ((), "/", {}), (("python\0",), "/", {}), (ARGV, "relative", {}), (ARGV, "/", {"A": 1}),
        ):
            with self.subTest(argv=argv, cwd=cwd), self.assertRaises(ValueError):
                RpcClient(argv, cwd=cwd, env=env, notifications=frozenset())


if __name__ == "__main__":
    unittest.main()
