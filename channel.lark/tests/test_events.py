"""The WebSocket client on a real socket pair, and the long-connection session on a fake one."""

from __future__ import annotations

import base64
import hashlib
import json
import socket
import ssl
import threading
import unittest
from unittest.mock import patch

from lark_channel import events, frames, websocket
from lark_channel.events import ACK, LongConnection, LongConnectionUnavailable, socket_endpoint
from lark_channel.frames import CONTROL, DATA, Frame
from lark_channel.websocket import WebSocketClosed
from tests.doubles import SERVICE, SOCKET_URL, event

GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
HOST = "msg-frontier.larksuite.com"
TARGET = "/ws/v2?device_id=7&access_key=a&service_id=33554678&ticket=t"


def server_frame(opcode: int, payload: bytes, *, final=True, first=None) -> bytes:
    head = bytearray([first if first is not None else (0x80 if final else 0) | opcode])
    if len(payload) < 126:
        head.append(len(payload))
    elif len(payload) < 65_536:
        head += bytes([126]) + len(payload).to_bytes(2, "big")
    else:
        head += bytes([127]) + len(payload).to_bytes(8, "big")
    return bytes(head) + payload


def read_exactly(sock, size: int) -> bytes:
    data = b""
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise AssertionError("peer closed")
        data += chunk
    return data


def client_frame(sock) -> tuple[int, bytes]:
    first, second = read_exactly(sock, 2)
    assert second & 0x80, "client frames are masked"
    length = second & 0x7F
    if length == 126:
        length = int.from_bytes(read_exactly(sock, 2), "big")
    elif length == 127:
        length = int.from_bytes(read_exactly(sock, 8), "big")
    key = read_exactly(sock, 4)
    masked = read_exactly(sock, length)
    return first & 0x0F, bytes(b ^ key[i % 4] for i, b in enumerate(masked))


class Peer:
    """The server end of a socket pair; it answers one upgrade request."""

    def __init__(self, *, response=None, extra="", status="HTTP/1.1 101 Switching Protocols"):
        self.client, self.server = socket.socketpair()
        self.request = b""
        self.response, self.extra, self.status = response, extra, status
        self.calls = []
        self._thread = threading.Thread(target=self._answer, daemon=True)
        self._thread.start()

    def connector(self, host, port, timeout):
        self.calls.append((host, port))
        return self.client

    def _answer(self):
        try:
            self._handshake()
        except OSError:
            pass  # The test closed the pair first.

    def _handshake(self):
        while b"\r\n\r\n" not in self.request:
            chunk = self.server.recv(4096)
            if not chunk:
                return
            self.request += chunk
        key = [
            line.split(":", 1)[1].strip()
            for line in self.request.decode().split("\r\n")
            if line.lower().startswith("sec-websocket-key:")
        ][0]
        accept = base64.b64encode(hashlib.sha1(key.encode() + GUID).digest()).decode()
        response = self.response or (
            f"{self.status}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept}\r\n{self.extra}\r\n"
        )
        self.server.sendall(response.encode())

    def open(self) -> websocket.WebSocket:
        socket_ = websocket.connect(HOST, TARGET, timeout=5, connector=self.connector)
        self._thread.join(5)
        self.server.settimeout(5)  # A missing answer fails the test instead of hanging it.
        return socket_

    def close(self):
        for end in (self.client, self.server):
            end.close()


class WebSocketTests(unittest.TestCase):
    def setUp(self):
        self.peer = Peer()
        self.addCleanup(self.peer.close)

    def test_the_upgrade_names_only_the_given_target_and_host_on_port_443(self):
        self.peer.open()
        lines = self.peer.request.decode().split("\r\n")
        self.assertEqual(lines[0], f"GET {TARGET} HTTP/1.1")
        self.assertIn(f"Host: {HOST}", lines)
        self.assertIn("User-Agent: Branespace-Lark-Channel/0.1", lines)
        self.assertFalse(any(line.lower().startswith("authorization") for line in lines))
        self.assertEqual(self.peer.calls, [(HOST, 443)])

    def test_binary_messages_arrive_whole_and_text_is_dropped(self):
        ws = self.peer.open()
        self.peer.server.sendall(
            server_frame(0x1, b"text")
            + server_frame(0x2, b"one")
            + server_frame(0x2, b"tw", final=False)
            + server_frame(0x0, b"o")
            + server_frame(0x1, b"te", final=False)
            + server_frame(0x0, b"xt")
            + server_frame(0x2, b"three")
        )
        self.assertEqual(ws.receive(timeout=2), b"one")
        self.assertEqual(ws.receive(timeout=2), b"two")
        self.assertEqual(ws.receive(timeout=2), b"three")
        self.assertIsNone(ws.receive(timeout=0.05))

    def test_a_server_ping_is_answered_and_a_close_ends_the_socket(self):
        ws = self.peer.open()
        self.peer.server.sendall(server_frame(0x9, b"hi"))
        self.assertIsNone(ws.receive(timeout=0.2))
        self.assertEqual(client_frame(self.peer.server), (0xA, b"hi"))
        self.peer.server.sendall(server_frame(0x8, (1000).to_bytes(2, "big")))
        with self.assertRaises(WebSocketClosed):
            ws.receive(timeout=1)
        self.assertTrue(ws.closed)

    def test_sent_messages_are_masked_binary_frames(self):
        ws = self.peer.open()
        ws.send_binary(b"\x08\x00payload")
        self.assertEqual(client_frame(self.peer.server), (0x2, b"\x08\x00payload"))
        for bad in ("text", b"x" * (websocket.MAX_MESSAGE_BYTES + 1)):
            with self.subTest(size=len(bad)), self.assertRaises(WebSocketClosed):
                ws.send_binary(bad)

    def test_protocol_violations_close_the_socket(self):
        for name, data in {
            "masked server frame": bytes([0x82, 0x81, 1, 2, 3, 4, 0]),
            "reserved bit": bytes([0xC2, 0x00]),
            "continuation without start": server_frame(0x0, b"x"),
            "unknown opcode": server_frame(0x3, b"x"),
            "fragmented control frame": server_frame(0x9, b"", final=False),
            "too large": bytes([0x82, 127]) + (websocket.MAX_MESSAGE_BYTES + 1).to_bytes(8, "big"),
        }.items():
            with self.subTest(case=name):
                peer = Peer()
                self.addCleanup(peer.close)
                ws = peer.open()
                peer.server.sendall(data)
                with self.assertRaises(WebSocketClosed):
                    ws.receive(timeout=1)
                self.assertTrue(ws.closed)

    def test_a_lost_connection_ends_the_socket(self):
        ws = self.peer.open()
        self.peer.server.close()
        with self.assertRaises(WebSocketClosed):
            ws.receive(timeout=1)


class Reads:
    """A stream double that hands the client the given reads in order, with no timing."""

    def __init__(self, data: bytes):
        self.reads = [data[i : i + 65_536] for i in range(0, len(data), 65_536)]

    def pending(self):
        return True  # So the client reads at once instead of waiting in select().

    def settimeout(self, timeout):
        pass

    def recv(self, size):
        return self.reads.pop(0) if self.reads else b""

    def sendall(self, data):
        pass

    def close(self):
        pass


class LimitTests(unittest.TestCase):
    def test_a_largest_message_and_the_next_in_one_read_both_arrive(self):
        largest = b"a" * websocket.MAX_MESSAGE_BYTES
        stream = Reads(server_frame(0x2, largest) + server_frame(0x2, b"b" * 1000))
        self.assertGreater(len(stream.reads[-1]), 1000)  # The last read holds both ends.
        ws = websocket.WebSocket(stream)
        self.assertEqual(ws.receive(timeout=1), largest)
        self.assertEqual(ws.receive(timeout=1), b"b" * 1000)

    def test_a_fragmented_message_is_bounded_in_total(self):
        half = websocket.MAX_MESSAGE_BYTES // 2
        for last, allowed in ((half, True), (half + 1, False)):
            with self.subTest(size=half + last):
                data = server_frame(0x2, b"a" * half, final=False) + server_frame(0x0, b"b" * last)
                ws = websocket.WebSocket(Reads(data))
                if allowed:
                    self.assertEqual(len(ws.receive(timeout=1)), websocket.MAX_MESSAGE_BYTES)
                    continue
                with self.assertRaises(WebSocketClosed):
                    ws.receive(timeout=1)
                self.assertTrue(ws.closed)


class HandshakeTests(unittest.TestCase):
    def test_answers_other_than_a_clean_upgrade_are_refused(self):
        for name, options in {
            "not 101": {"response": "HTTP/1.1 403 Forbidden\r\nHandshake-Status: 403\r\n\r\n"},
            "upgrade headers without 101": {"status": "HTTP/1.1 200 OK"},
            "HTTP/1.0": {"status": "HTTP/1.0 101 Switching Protocols"},
            "wrong accept": {
                "response": "HTTP/1.1 101 OK\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                "Sec-WebSocket-Accept: AAAA\r\n\r\n"
            },
            "an extension": {"extra": "Sec-WebSocket-Extensions: permessage-deflate\r\n"},
            "a subprotocol": {"extra": "Sec-WebSocket-Protocol: chat\r\n"},
        }.items():
            with self.subTest(case=name):
                peer = Peer(**options)
                self.addCleanup(peer.close)
                with self.assertRaises(WebSocketClosed):
                    peer.open()

    def test_nothing_but_a_plain_host_and_printable_target_reaches_the_request(self):
        calls = []

        def connector(*args):
            calls.append(args)
            raise AssertionError("connected")

        for host, target in (
            ("evil.com\r\nX: y", TARGET),
            ("Msg-Frontier.larksuite.com", TARGET),
            (HOST, "ws/v2"),
            (HOST, "/ws/v2 HTTP/1.1\r\nX: y"),
            (HOST, "/ws/v2?a=b\r\nX:y"),
            (HOST, "/ws/v2?a=b\tc"),
            (HOST, "/ws/v2?a=\u00e9"),
            (HOST, "/ws/v2?a=b c"),
            (None, TARGET),
        ):
            with self.subTest(host=host, target=target), self.assertRaises(WebSocketClosed):
                websocket.connect(host, target, connector=connector)
        self.assertEqual(calls, [])

    def test_tls_is_at_least_1_2_with_the_hosts_certificate_even_where_less_is_allowed(self):
        class Permissive:
            """A default context on a system whose OpenSSL allows older TLS."""

            minimum_version = ssl.TLSVersion.MINIMUM_SUPPORTED

            def __init__(self):
                self.wrapped = []

            def wrap_socket(self, raw, *, server_hostname):
                self.wrapped.append((raw, server_hostname))
                return "tls"

        context, raw = Permissive(), object()
        with (
            patch.object(websocket.ssl, "create_default_context", return_value=context) as made,
            patch.object(websocket.socket, "create_connection", return_value=raw) as opened,
        ):
            self.assertEqual(websocket.tls_connect(HOST, 443, 5.0), "tls")
        made.assert_called_once_with()  # Certificate and host name verification on.
        opened.assert_called_once_with((HOST, 443), timeout=5.0)
        self.assertEqual(context.wrapped, [(raw, HOST)])
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)

    def test_an_unreachable_host_is_a_closed_socket(self):
        def connector(*args):
            raise OSError("unreachable")

        with self.assertRaises(WebSocketClosed):
            websocket.connect(HOST, TARGET, connector=connector)


class EndpointTests(unittest.TestCase):
    def test_lark_and_feishu_urls_split_into_host_target_and_service(self):
        self.assertEqual(
            socket_endpoint("lark", SOCKET_URL),
            (HOST, SOCKET_URL.split(".com", 1)[1], SERVICE),
        )
        # The host other projects' public reports show for Lark, on Lark only.
        sg = "wss://msg-frontier-sg.larksuite.com/ws/v2?service_id=33554678"
        self.assertEqual(socket_endpoint("lark", sg)[0], "msg-frontier-sg.larksuite.com")
        with self.assertRaises(LongConnectionUnavailable):
            socket_endpoint("feishu", sg)
        url = "wss://msg-frontier.feishu.cn:443/ws/v2?device_id=1&service_id=0&access_key=x%2By"
        self.assertEqual(
            socket_endpoint("feishu", url),
            ("msg-frontier.feishu.cn", "/ws/v2?device_id=1&service_id=0&access_key=x%2By", 0),
        )

    def test_anything_else_is_refused(self):
        good = "wss://msg-frontier.larksuite.com/ws/v2?service_id=1"
        for url in (
            good.replace("wss:", "ws:"),
            good.replace("wss:", "https:"),
            good.replace("larksuite.com", "feishu.cn"),
            good.replace("larksuite.com", "larksuite.com.evil.com"),
            good.replace("msg-frontier.larksuite.com", "larksuite.com"),
            good.replace("msg-frontier", "user@msg-frontier"),
            good.replace("msg-frontier", "user:pw@msg-frontier"),
            good.replace(".com/", ".com:8443/"),
            good.replace(".com/", ".com:/"),
            good.replace("msg-frontier", "MSG-frontier"),
            good.replace("msg-frontier", "msg_frontier"),
            good.replace("msg-frontier", "-msg"),
            good + "#fragment",
            good.replace("/ws/v2", "/ws/../v2"),
            good.replace("/ws/v2", "/ws/./v2"),
            good.replace("/ws/v2", "/ws/%2e%2e/v2"),
            good.replace("/ws/v2", "/ws\\v2"),
            good.replace("/ws/v2", ""),
            good.replace("service_id=1", "service_id=1&service_id=2"),
            good.replace("service_id=1", "service=1"),
            good.replace("service_id=1", "service_id=01"),
            good.replace("service_id=1", "service_id=-1"),
            good.replace("service_id=1", "service_id=2147483648"),
            good.replace("service_id=1", "service_id=1&bare"),
            good.replace("service_id=1", "service_id=1&a=<b>"),
            good + " ",
            good + "\u00e9",
            good.replace("?", "?" + "a" * 4096 + "=1&"),
            "",
            None,
        ):
            with self.subTest(url=url if url is None else url[:90]):
                with self.assertRaises(LongConnectionUnavailable):
                    socket_endpoint("lark", url)
        with self.assertRaises(ValueError):
            socket_endpoint("slack", good)

    def test_ping_interval_is_the_servers_within_bounds(self):
        for config, seconds in (
            ({"PingInterval": 120}, 120),
            ({"PingInterval": 30}, 30),
            ({"PingInterval": 3}, 10),
            ({"PingInterval": 3600}, 120),
            ({"PingInterval": "30"}, 120),
            ({"PingInterval": True}, 120),
            ({}, 120),
            (None, 120),
        ):
            with self.subTest(config=config):
                self.assertEqual(events.ping_seconds(config), seconds)


class FakeSocket:
    def __init__(self, *messages):
        self.incoming, self.sent, self.closed = list(messages), [], False

    def receive(self, *, timeout):
        if not self.incoming:
            return None
        item = self.incoming.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item

    def send_binary(self, payload):
        if self.closed:
            raise WebSocketClosed("socket_closed")
        self.sent.append(payload)

    def close(self):
        self.closed = True


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def data(payload: bytes, *, kind="event", **headers) -> bytes:
    items = (("type", kind), ("message_id", "m-1"), ("trace_id", "t-1"), *headers.items())
    return frames.encode(Frame(9, 11, SERVICE, DATA, items, payload=payload))


EVENT = json.dumps(event()).encode()


class LongConnectionTests(unittest.TestCase):
    def connection(self, *messages, config=None):
        self.socket, self.clock, self.opened = FakeSocket(*messages), Clock(), []

        def connect(host, target):
            self.opened.append((host, target))
            return self.socket

        connection = LongConnection(connect=connect, clock=self.clock)
        connection.start("lark", SOCKET_URL, config or {"PingInterval": 30})
        return connection

    def pings(self) -> int:
        ping = frames.encode(frames.ping(SERVICE))
        return sum(1 for sent in self.socket.sent if sent == ping)

    def test_start_opens_the_checked_endpoint_and_pings_at_once_then_each_interval(self):
        connection = self.connection()
        self.assertEqual(self.opened, [(HOST, SOCKET_URL.split(".com", 1)[1])])
        self.assertIsNone(connection.receive(timeout=0))
        self.assertEqual(self.pings(), 1)
        self.clock.now += 29
        connection.receive(timeout=0)
        self.assertEqual(self.pings(), 1)
        self.clock.now += 1
        connection.receive(timeout=0)
        self.assertEqual(self.pings(), 2)

    def test_silence_longer_than_two_intervals_and_five_seconds_is_loss(self):
        connection = self.connection()
        self.clock.now += 65
        self.assertIsNone(connection.receive(timeout=0))
        self.socket.incoming.append(
            frames.encode(Frame(0, 0, SERVICE, CONTROL, (("type", "pong"),)))
        )
        connection.receive(timeout=0)  # Any frame counts as heard.
        self.clock.now += 65
        connection.receive(timeout=0)
        self.clock.now += 0.5
        with self.assertRaises(LongConnectionUnavailable):
            connection.receive(timeout=0)

    def test_a_pong_may_change_the_interval_within_bounds(self):
        connection = self.connection()
        for payload, interval in (
            (b'{"PingInterval":15}', 15),
            (b'{"PingInterval":1}', 10),
            (b'{"ReconnectCount":-1}', 10),
            (b"not json", 10),
            (b'{"PingInterval":45}', 45),
        ):
            pong = Frame(0, 0, SERVICE, CONTROL, (("type", "pong"),), payload=payload)
            self.socket.incoming.append(frames.encode(pong))
            self.assertIsNone(connection.receive(timeout=0))
            self.assertEqual(connection._ping, interval)

    def test_an_event_is_delivered_and_acknowledged_with_its_own_frame(self):
        connection = self.connection(data(EVENT))
        delivery = connection.receive(timeout=0)
        self.assertEqual(delivery.event, json.loads(EVENT))
        self.clock.now += 0.0125
        connection.ack(delivery)
        answer = frames.decode(self.socket.sent[-1])
        self.assertEqual(answer.payload, ACK)
        self.assertEqual(json.loads(ACK), {"code": 200, "headers": None, "data": None})
        self.assertEqual(
            answer.headers,
            (("type", "event"), ("message_id", "m-1"), ("trace_id", "t-1"), ("biz_rt", "12")),
        )
        self.assertEqual(
            (answer.seq_id, answer.log_id, answer.service, answer.method), (9, 11, SERVICE, DATA)
        )

    def test_a_repeated_header_name_counts_by_its_first_value_and_goes_back_in_the_ack(self):
        def frame(*types):
            names = (*(("type", kind) for kind in types), ("message_id", "m-1"), ("biz_rt", "7"))
            return frames.encode(Frame(9, 11, SERVICE, DATA, names, payload=EVENT))

        connection = self.connection(frame("card", "event"), frame("event", "card"))
        self.assertIsNone(connection.receive(timeout=0))  # A card callback, by its first type.
        delivery = connection.receive(timeout=0)
        self.assertEqual(delivery.event, json.loads(EVENT))
        connection.ack(delivery)  # Its own biz_rt in place of the frame's.
        self.assertEqual(
            frames.decode(self.socket.sent[-1]).headers,
            (("type", "event"), ("type", "card"), ("message_id", "m-1"), ("biz_rt", "0")),
        )

    def test_a_split_event_is_joined_and_expires(self):
        half = len(EVENT) // 2
        connection = self.connection(
            data(EVENT[half:], sum="2", seq="1"), data(EVENT[:half], sum="2", seq="0")
        )
        self.assertIsNone(connection.receive(timeout=0))
        self.assertEqual(connection.receive(timeout=0).event, json.loads(EVENT))
        self.socket.incoming.append(data(EVENT[:half], sum="2", seq="0"))
        self.assertIsNone(connection.receive(timeout=0))
        self.clock.now += 5.5
        self.socket.incoming.append(data(EVENT[half:], sum="2", seq="1"))
        self.assertIsNone(connection.receive(timeout=0))  # The first part had expired.

    def test_card_callbacks_and_parts_are_never_acknowledged_and_unreadable_events_are(self):
        connection = self.connection(data(b"{}", kind="card"))
        self.assertIsNone(connection.receive(timeout=0))
        self.assertEqual(self.socket.sent, [frames.encode(frames.ping(SERVICE))])
        for frame in (
            data(b"not json"),
            data(b'{"a":1,"a":2}'),
            frames.encode(Frame(1, 1, SERVICE, DATA, (("type", "event"),), "gzip", payload=EVENT)),
        ):
            self.socket.incoming.append(frame)
            delivery = connection.receive(timeout=0)
            self.assertIsNone(delivery.event)

    def test_malformed_frames_end_intake(self):
        for message in (
            b"\xff",
            frames.encode(Frame(0, 0, SERVICE, 2)),
            data(EVENT, sum="0"),
            data(EVENT, sum="17"),
            data(EVENT, sum="x"),
            data(EVENT, sum="2", seq="2"),
            frames.encode(Frame(0, 0, SERVICE, DATA, (("type", "event"), ("sum", "2")))),
        ):
            with self.subTest(message=message[:24]):
                connection = self.connection(message)
                with self.assertRaises(LongConnectionUnavailable):
                    connection.receive(timeout=0)

    def test_parts_of_one_event_must_agree_on_their_count(self):
        connection = self.connection(data(b"{", sum="2", seq="0"), data(b"}", sum="3", seq="1"))
        self.assertIsNone(connection.receive(timeout=0))
        with self.assertRaises(LongConnectionUnavailable):
            connection.receive(timeout=0)

    def test_pending_parts_are_bounded(self):
        def part(key):
            headers = (("type", "event"), ("message_id", key), ("sum", "2"), ("seq", "0"))
            return frames.encode(Frame(9, 11, SERVICE, DATA, headers, payload=b"{"))

        connection = self.connection()
        for index in range(events.MAX_PENDING):
            self.socket.incoming.append(part(f"m-{index}"))
            self.assertIsNone(connection.receive(timeout=0))
        self.socket.incoming.append(part("m-x"))
        with self.assertRaises(LongConnectionUnavailable):
            connection.receive(timeout=0)

    def test_a_split_event_is_bounded_in_size(self):
        big = b"x" * (events.MAX_EVENT_BYTES // 2 + 1)
        connection = self.connection(data(big, sum="2", seq="0"), data(big, sum="2", seq="1"))
        self.assertIsNone(connection.receive(timeout=0))
        with self.assertRaises(LongConnectionUnavailable):
            connection.receive(timeout=0)

    def test_a_lost_socket_ends_intake_and_close_is_final(self):
        connection = self.connection(WebSocketClosed("socket_lost"))
        with self.assertRaises(LongConnectionUnavailable):
            connection.receive(timeout=0)
        connection.close()
        self.assertTrue(self.socket.closed)
        with self.assertRaises(LongConnectionUnavailable):
            connection.receive(timeout=0)

    def test_a_start_after_abandon_opens_nothing(self):
        connection = LongConnection(connect=lambda *a: self.fail("connected"))
        connection.abandon()
        with self.assertRaises(LongConnectionUnavailable):
            connection.start("lark", SOCKET_URL, None)

    def test_a_socket_that_opens_after_abandon_is_closed_at_once(self):
        socket_ = FakeSocket()

        def connect(host, target):
            connection.abandon()  # Revoked while the socket was opening.
            return socket_

        connection = LongConnection(connect=connect)
        with self.assertRaises(LongConnectionUnavailable):
            connection.start("lark", SOCKET_URL, None)
        self.assertTrue(socket_.closed)

    def test_a_refused_endpoint_opens_nothing(self):
        connection = LongConnection(connect=lambda *a: self.fail("connected"))
        with self.assertRaises(LongConnectionUnavailable):
            connection.start("lark", SOCKET_URL.replace("larksuite.com", "evil.com"), None)

    def test_one_connection_per_app_in_this_process(self):
        with events.claim("lark", "cli_a1"):
            with self.assertRaises(LongConnectionUnavailable), events.claim("lark", "cli_a1"):
                pass
            with events.claim("feishu", "cli_a1"), events.claim("lark", "cli_a2"):
                pass
        with events.claim("lark", "cli_a1"):
            pass


if __name__ == "__main__":
    unittest.main()
