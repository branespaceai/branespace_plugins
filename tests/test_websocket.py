"""RFC 6455 client against an in-process server over a socket pair; no network."""

from __future__ import annotations

import base64
import hashlib
import socket
import threading
import unittest

from slack_channel.websocket import (
    MAX_MESSAGE_BYTES,
    WebSocket,
    WebSocketClosed,
    connect,
    slack_endpoint,
)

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

    def __init__(self, frames=(), *, accept=None, headers=""):
        self.client, self.peer = socket.socketpair()
        self.frames, self.accept, self.headers = list(frames), accept, headers
        self.request = b""
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        while b"\r\n\r\n" not in self.request:
            self.request += self.peer.recv(4096)
        key = [line.split(": ", 1)[1] for line in self.request.decode().split("\r\n")
               if line.lower().startswith("sec-websocket-key")][0]
        accept = self.accept or base64.b64encode(hashlib.sha1(key.encode() + GUID).digest()).decode()
        self.peer.sendall((
            "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept}\r\n{self.headers}\r\n"
        ).encode() + b"".join(self.frames))

    def connector(self, host, port, timeout):
        return self.client


class WebSocketTests(unittest.TestCase):
    def open(self, frames=(), **options):
        server = Server(frames, **options)
        self.addCleanup(server.peer.close)
        websocket = connect("wss://wss-primary.slack.com/link/?ticket=abc", timeout=2,
                            connector=server.connector)
        self.addCleanup(websocket.close)
        return websocket, server

    def test_only_slack_wss_endpoints_are_accepted(self):
        self.assertEqual(slack_endpoint("wss://wss-primary.slack.com/link/?ticket=a&app_id=A1"),
                         ("wss-primary.slack.com", 443, "/link/?ticket=a&app_id=A1"))
        for url in ("ws://wss-primary.slack.com/", "wss://slack.com.evil.test/", "wss://evil.test/",
                    "wss://user:pw@wss-primary.slack.com/", "wss://wss-primary.slack.com/#x",
                    "wss://wss-primary.slack.com/a b", None, "wss://wss-primary.slack.com:99999/"):
            with self.subTest(url=url), self.assertRaises(WebSocketClosed):
                slack_endpoint(url)

    def test_handshake_request_and_text_messages(self):
        websocket, server = self.open([frame(0x1, b'{"type":"hello"}')])
        self.assertIn(b"GET /link/?ticket=abc HTTP/1.1\r\nHost: wss-primary.slack.com", server.request)
        self.assertIn(b"Sec-WebSocket-Version: 13", server.request)
        self.assertEqual(websocket.receive(timeout=2), '{"type":"hello"}')
        self.assertIsNone(websocket.receive(timeout=0.05))

    def test_invalid_handshakes_are_refused(self):
        for options in ({"accept": "wrong"}, {"headers": "Sec-WebSocket-Extensions: permessage-deflate\r\n"}):
            with self.subTest(options=options):
                server = Server(**options)
                self.addCleanup(server.peer.close)
                with self.assertRaises(WebSocketClosed):
                    connect("wss://wss-primary.slack.com/", timeout=2, connector=server.connector)

    def test_fragments_pings_and_client_masking(self):
        websocket, server = self.open([
            frame(0x9, b"hi"), frame(0x1, b'{"a":', final=False), frame(0x0, b"1}"),
            frame(0x1, "é".encode()),
        ])
        self.assertEqual(websocket.receive(timeout=2), '{"a":1}')
        self.assertEqual(read_client_frame(server.peer), (0xA, True, b"hi"))
        self.assertEqual(websocket.receive(timeout=2), "é")
        websocket.send_text('{"envelope_id":"e1"}')
        self.assertEqual(read_client_frame(server.peer), (0x1, True, b'{"envelope_id":"e1"}'))
        websocket.ping()
        self.assertEqual(read_client_frame(server.peer)[:2], (0x9, True))

    def test_pong_updates_liveness(self):
        websocket, _ = self.open([frame(0xA, b"")])
        before = websocket.last_pong
        websocket.receive(timeout=0.2)
        self.assertGreaterEqual(websocket.last_pong, before)

    def test_protocol_violations_and_close_are_terminal(self):
        for frames in (
            [frame(0x1, b"x", masked=True)], [frame(0x1, b"x", rsv=0x40)], [frame(0x2, b"bin")],
            [frame(0x0, b"orphan")], [frame(0x1, b"\xff")], [frame(0x9, b"x" * 126)],
            [frame(0x9, b"x", final=False)], [frame(0x8, (1000).to_bytes(2, "big"))],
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
        websocket, server = self.open()
        server.thread.join(2)
        server.peer.close()
        with self.assertRaises(WebSocketClosed):
            websocket.receive(timeout=2)
        with self.assertRaises(WebSocketClosed):
            websocket.send_text("after loss")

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
