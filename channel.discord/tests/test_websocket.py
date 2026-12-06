"""RFC 6455 client against an in-process server over a socket pair; no network."""

from __future__ import annotations

import base64
import hashlib
import socket
import threading
import unittest

from discord_channel.websocket import (
    MAX_MESSAGE_BYTES,
    MAX_SEND_BYTES,
    WebSocket,
    WebSocketClosed,
    connect,
    gateway_endpoint,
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
        key = [
            line.split(": ", 1)[1]
            for line in self.request.decode().split("\r\n")
            if line.lower().startswith("sec-websocket-key")
        ][0]
        accept = self.accept or base64.b64encode(hashlib.sha1(key.encode() + GUID).digest())
        if isinstance(accept, bytes):
            accept = accept.decode()
        self.peer.sendall(
            (
                "HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                f"Sec-WebSocket-Accept: {accept}\r\n{self.headers}\r\n"
            ).encode()
            + b"".join(self.frames)
        )

    def connector(self, host, port, timeout):
        self.seen = (host, port)
        return self.client


class EndpointTests(unittest.TestCase):
    def test_only_bare_wss_urls_on_gateway_hosts(self):
        for url, host in (
            ("wss://gateway.discord.gg", "gateway.discord.gg"),
            ("wss://gateway.discord.gg/", "gateway.discord.gg"),
            ("wss://gateway-us-east1-b.discord.gg", "gateway-us-east1-b.discord.gg"),
            ("wss://gateway.discord.gg:443", "gateway.discord.gg"),
        ):
            with self.subTest(url=url):
                self.assertEqual(gateway_endpoint(url), (host, 443))
        for url in (
            "ws://gateway.discord.gg",
            "https://gateway.discord.gg",
            "wss://discord.gg.evil.test",
            "wss://gateway.discord.gg.evil.test",
            "wss://evil.test",
            "wss://discord.gg",
            "wss://user:pw@gateway.discord.gg",
            "wss://gateway.discord.gg/#x",
            "wss://gateway.discord.gg/?v=9",
            "wss://gateway.discord.gg/path",
            "wss://gateway.discord.gg:8443",
            "wss://gateway.discord.gg:99999",
            "wss://gateway.discord.gg/a b",
            "wss://gateway.discord.gg\n",
            "wss://gateway.discord.gg" + chr(0xE9),
            "wss://gate_way.discord.gg",
            None,
        ):
            with self.subTest(url=url), self.assertRaises(WebSocketClosed):
                gateway_endpoint(url)


class WebSocketTests(unittest.TestCase):
    def open(self, frames=(), **options):
        server = Server(frames, **options)
        self.addCleanup(server.peer.close)
        websocket = connect("wss://gateway.discord.gg", timeout=2, connector=server.connector)
        self.addCleanup(websocket.close)
        return websocket, server

    def test_handshake_asks_for_version_10_json_and_reads_text_messages(self):
        websocket, server = self.open([frame(0x1, b'{"op":10}')])
        self.assertEqual(server.seen, ("gateway.discord.gg", 443))
        self.assertIn(
            b"GET /?v=10&encoding=json HTTP/1.1\r\nHost: gateway.discord.gg", server.request
        )
        self.assertIn(b"Sec-WebSocket-Version: 13", server.request)
        # The release in the agent follows the manifest (test_provider.ManifestTests).
        self.assertIn(b"User-Agent: DiscordBot (https://branespace.ai, ", server.request)
        self.assertNotIn(b"compress", server.request)
        self.assertEqual(websocket.receive(timeout=2), '{"op":10}')
        self.assertIsNone(websocket.receive(timeout=0.05))

    def test_invalid_handshakes_are_refused(self):
        for options in (
            {"accept": "wrong"},
            {"headers": "Sec-WebSocket-Extensions: permessage-deflate\r\n"},
            {"headers": "Sec-WebSocket-Protocol: json\r\n"},
        ):
            with self.subTest(options=options):
                server = Server(**options)
                self.addCleanup(server.peer.close)
                with self.assertRaises(WebSocketClosed):
                    connect("wss://gateway.discord.gg", timeout=2, connector=server.connector)

    def test_fragments_pings_and_client_masking(self):
        websocket, server = self.open(
            [
                frame(0x9, b"hi"),
                frame(0x1, b'{"a":', final=False),
                frame(0x0, b"1}"),
                frame(0xA, b""),
                frame(0x1, chr(0xE9).encode()),
            ]
        )
        self.assertEqual(websocket.receive(timeout=2), '{"a":1}')
        self.assertEqual(read_client_frame(server.peer), (0xA, True, b"hi"))
        self.assertEqual(websocket.receive(timeout=2), chr(0xE9))
        websocket.send_text('{"op":1,"d":null}')
        self.assertEqual(read_client_frame(server.peer), (0x1, True, b'{"op":1,"d":null}'))

    def test_sends_over_discords_payload_limit_are_refused(self):
        websocket, server = self.open()
        with self.assertRaises(WebSocketClosed):
            websocket.send_text("x" * (MAX_SEND_BYTES + 1))
        websocket.send_text("y" * MAX_SEND_BYTES)
        opcode, masked, data = read_client_frame(server.peer)
        self.assertEqual((opcode, masked, data), (0x1, True, b"y" * MAX_SEND_BYTES))

    def test_close_sends_the_chosen_code_once(self):
        for code in (1000, 4000):
            with self.subTest(code=code):
                websocket, server = self.open()
                websocket.close(code)
                self.assertEqual(
                    read_client_frame(server.peer), (0x8, True, code.to_bytes(2, "big"))
                )
                self.assertTrue(websocket.closed)
                websocket.close()
                self.assertEqual(server.peer.recv(16), b"")  # Closed, and nothing sent twice.

    def test_protocol_violations_and_close_are_terminal(self):
        for frames in (
            [frame(0x1, b"x", masked=True)],
            [frame(0x1, b"x", rsv=0x40)],
            [frame(0x2, b"binary")],
            [frame(0x0, b"orphan")],
            [frame(0x1, b"\xff")],
            [frame(0x9, b"x" * 126)],
            [frame(0x9, b"x", final=False)],
            [frame(0x8, (4004).to_bytes(2, "big"))],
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
