"""RFC 6455 client against an in-process server over a socket pair; no network."""

from __future__ import annotations

import base64
import hashlib
import socket
import threading
import unittest

from mattermost_channel.websocket import (
    MAX_MESSAGE_BYTES,
    WebSocket,
    WebSocketClosed,
    connect,
    endpoint,
)
from tests.doubles import SERVER, TOKEN

GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def frame(opcode, payload=b"", *, final=True, masked=False, rsv=0):
    head = bytearray([(0x80 if final else 0) | rsv | opcode])
    length = len(payload)
    marker = 0x80 if masked else 0
    if length < 126:
        head.append(marker | length)
    elif length < 65_536:
        head += bytes([marker | 126]) + length.to_bytes(2, "big")
    else:
        head += bytes([marker | 127]) + length.to_bytes(8, "big")
    if masked:
        head += b"\0\0\0\0"
    return bytes(head) + payload


def read_client_frame(sock):
    """Decode one client frame: the client must always mask."""
    head = sock.recv(2, socket.MSG_WAITALL)
    opcode, masked, length = head[0] & 0x0F, head[1] & 0x80, head[1] & 0x7F
    if length == 126:
        length = int.from_bytes(sock.recv(2, socket.MSG_WAITALL), "big")
    key = sock.recv(4, socket.MSG_WAITALL)
    data = sock.recv(length, socket.MSG_WAITALL) if length else b""
    return opcode, bool(masked), bytes(b ^ key[i % 4] for i, b in enumerate(data))


class Server:
    """Performs the server side of one handshake, then sends scripted frames."""

    def __init__(self, frames=(), *, accept=None, headers="", status="101 Switching Protocols"):
        self.client, self.peer = socket.socketpair()
        self.frames, self.accept, self.headers, self.status = list(frames), accept, headers, status
        self.request = b""
        self.connected = []
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        while b"\r\n\r\n" not in self.request:
            self.request += self.peer.recv(4096)
        key = [
            line.split(": ", 1)[1]
            for line in self.request.decode().split("\r\n")
            if line.lower().startswith("sec-websocket-key")
        ][0]
        accept = self.accept or base64.b64encode(hashlib.sha1(key.encode() + GUID).digest()).decode()
        self.peer.sendall(
            (
                f"HTTP/1.1 {self.status}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n{self.headers}\r\n"
            ).encode()
            + b"".join(self.frames)
        )

    def connector(self, host, port, timeout):
        self.connected.append((host, port))
        return self.client


class EndpointTests(unittest.TestCase):
    def test_only_the_canonical_servers_event_path(self):
        self.assertEqual(
            endpoint(SERVER), ("chat.example.test", 443, "chat.example.test", "/api/v4/websocket")
        )
        self.assertEqual(
            endpoint("https://example.test:8443/team/chat"),
            ("example.test", 8443, "example.test:8443", "/team/chat/api/v4/websocket"),
        )
        self.assertEqual(
            endpoint("https://[2001:db8::1]:8443"),
            ("2001:db8::1", 8443, "[2001:db8::1]:8443", "/api/v4/websocket"),
        )
        for server in (SERVER + "/", "http://chat.example.test", "wss://chat.example.test", None):
            with self.subTest(server=server), self.assertRaises(WebSocketClosed):
                endpoint(server)


class WebSocketTests(unittest.TestCase):
    def open(self, frames=(), server=SERVER, **options):
        fake = Server(frames, **options)
        self.addCleanup(fake.peer.close)
        websocket = connect(server, TOKEN, timeout=2, connector=fake.connector)
        self.addCleanup(websocket.close)
        return websocket, fake

    def test_handshake_request_carries_the_bearer_and_no_resume_parameters(self):
        websocket, fake = self.open([frame(0x1, b'{"event":"hello"}')], "https://example.test:8443/chat")
        request = fake.request.decode()
        self.assertTrue(request.startswith("GET /chat/api/v4/websocket HTTP/1.1\r\n"))
        self.assertIn("\r\nHost: example.test:8443\r\n", request)
        self.assertIn("\r\nAuthorization: Bearer " + TOKEN + "\r\n", request)
        self.assertIn("\r\nSec-WebSocket-Version: 13\r\n", request)
        for absent in ("connection_id", "sequence_number", "posted_ack", "?", "Origin"):
            self.assertNotIn(absent, request)
        self.assertEqual(fake.connected, [("example.test", 8443)])
        self.assertEqual(websocket.receive(timeout=2), '{"event":"hello"}')
        self.assertIsNone(websocket.receive(timeout=0.05))

    def test_malformed_tokens_and_servers_are_refused_before_connecting(self):
        connected = []

        def connector(host, port, timeout):
            connected.append(host)
            raise AssertionError("connected")

        for server, token in (
            (SERVER, TOKEN + "\r\nX-Evil: 1"),
            (SERVER, None),
            ("http://x.test", TOKEN),
        ):
            with self.subTest(server=server), self.assertRaises(WebSocketClosed):
                connect(server, token, timeout=2, connector=connector)
        self.assertEqual(connected, [])

    def test_invalid_handshakes_are_refused(self):
        for options in (
            {"accept": "wrong"},
            {"headers": "Sec-WebSocket-Extensions: permessage-deflate\r\n"},
            {"status": "401 Unauthorized"},
        ):
            with self.subTest(options=options):
                fake = Server(**options)
                self.addCleanup(fake.peer.close)
                with self.assertRaises(WebSocketClosed):
                    connect(SERVER, TOKEN, timeout=2, connector=fake.connector)

    def test_fragments_pings_and_client_masking(self):
        websocket, fake = self.open(
            [
                frame(0x9, b"hi"),
                frame(0x1, b'{"a":', final=False),
                frame(0x0, b"1}"),
                frame(0x1, chr(0xE9).encode()),
            ]
        )
        self.assertEqual(websocket.receive(timeout=2), '{"a":1}')
        self.assertEqual(read_client_frame(fake.peer), (0xA, True, b"hi"))
        self.assertEqual(websocket.receive(timeout=2), chr(0xE9))
        websocket.ping()
        self.assertEqual(read_client_frame(fake.peer)[:2], (0x9, True))

    def test_pong_updates_liveness(self):
        websocket, _ = self.open([frame(0xA, b"")])
        before = websocket.last_pong
        websocket.receive(timeout=0.2)
        self.assertGreaterEqual(websocket.last_pong, before)

    def test_protocol_violations_and_close_are_terminal(self):
        for frames in (
            [frame(0x1, b"x", masked=True)],
            [frame(0x1, b"x", rsv=0x40)],
            [frame(0x2, b"bin")],
            [frame(0x0, b"orphan")],
            [frame(0x1, b"\xff")],
            [frame(0x9, b"x" * 126)],
            [frame(0x9, b"x", final=False)],
            [frame(0x8, (1000).to_bytes(2, "big"))],
            [frame(0x1, b"a", final=False), frame(0x1, b"b")],
        ):
            with self.subTest(frames=frames[0][:4]):
                websocket, _ = self.open(frames)
                with self.assertRaises(WebSocketClosed):
                    websocket.receive(timeout=2)
                self.assertTrue(websocket.closed)

    def test_oversized_messages_and_peer_loss_fail_closed(self):
        oversized = bytes([0x81, 127]) + (MAX_MESSAGE_BYTES + 1).to_bytes(8, "big")
        websocket, _ = self.open([oversized])
        with self.assertRaises(WebSocketClosed):
            websocket.receive(timeout=2)
        websocket, fake = self.open()
        fake.thread.join(2)
        fake.peer.close()
        with self.assertRaises(WebSocketClosed):
            websocket.receive(timeout=2)
        with self.assertRaises(WebSocketClosed):
            websocket.ping()

    def test_construction_is_inert(self):
        client, peer = socket.socketpair()
        self.addCleanup(client.close)
        self.addCleanup(peer.close)
        WebSocket(client)
        peer.setblocking(False)
        with self.assertRaises(BlockingIOError):
            peer.recv(1)


if __name__ == "__main__":
    unittest.main()
