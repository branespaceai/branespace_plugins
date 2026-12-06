"""Where a 200 body ends: proven by its framing, or marked only by the close.

read1 returns b"" at the end of the stream without IncompleteRead. A body cut
short of its Content-Length would pass as whole, and a body with no usable length
and no chunked framing ends at the close whether it came whole or cut. Real
children read raw answers from a loopback peer; nothing contacts NVIDIA.
"""

import http.client
import json
import socket
import threading
import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

from fixtures import (
    CHAT_URL,
    MODEL,
    card,
    connection,
    context,
    loopback_nvidia_nim,
    models,
    reply,
    request,
    response,
)
from test_http_runtime import invocation

from nvidia_nim_provider import api, catalog, transport
from nvidia_nim_provider.api import NvidiaNimProviderError
from nvidia_nim_provider.runtime import handle_model_infer
from nvidia_nim_provider.transport import NvidiaNimHttpResponse, NvidiaNimHttpTransportError

SUCCESS = transport._HTTP_TRANSPORT_SUCCESS
AT_CLOSE = transport._HTTP_TRANSPORT_SUCCESS_AT_CLOSE
NETWORK_FAILURE = transport._HTTP_TRANSPORT_NETWORK_FAILURE
HEAD = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
OLD_HEAD = b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\n"
WHOLE = json.dumps(response()).encode()
CUT = WHOLE[: len(WHOLE) // 2]
LISTED = json.dumps(models(card(MODEL))).encode()


def framed(body, *, length=None, head=HEAD):
    """A head with a Content-Length, then the body, which may fall short of it."""
    declared = len(body) if length is None else length
    return head + b"Content-Length: " + str(declared).encode() + b"\r\n\r\n" + body


def at_close(body, *, head=HEAD):
    """No length and no chunked framing: only the connection's close ends the body."""
    return head + b"\r\n" + body


def chunked(body, *, size=None):
    """One chunk; with a larger declared size it stops partway, with no terminator."""
    end = b"\r\n0\r\n\r\n" if size is None else b""
    size = len(body) if size is None else size
    return HEAD + b"Transfer-Encoding: chunked\r\n\r\n" + b"%x\r\n" % size + body + end


def frame(status, body=b""):
    return transport._HTTP_TRANSPORT_FRAME_HEADER.pack(status, len(body)) + body


def outcome(call):
    """What a call returned, or the failure it raised."""
    try:
        return call()
    except NvidiaNimHttpTransportError as error:
        return error.failure_code
    except NvidiaNimProviderError:
        return NvidiaNimProviderError


@contextmanager
def child_frames():
    """Record each frame a real child writes, before the parent parses it."""
    frames = []
    parse = transport._parse_output

    def record(output, *, max_response_bytes):
        frames.append(output)
        return parse(output, max_response_bytes=max_response_bytes)

    with patch.object(transport, "_parse_output", record):
        yield frames


class RawPeer:
    """A loopback peer that answers each whole request with exact bytes, then closes.

    Raw answers set the framing exactly: a Content-Length the body never reaches,
    no usable length, or headers that stop partway. The peer half-closes after
    each answer and waits for the child to close, so the child reads an ordinary
    end of stream, never a reset.
    """

    def __init__(self, answers):
        self.answers = answers
        self.requests = []
        self._errors = []
        self._stop = threading.Event()
        self._listener = socket.create_server(("127.0.0.1", 0))
        self._listener.settimeout(0.02)
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, traceback):
        self._stop.set()
        self._thread.join(timeout=5)
        self._listener.close()
        if exc_type is None and (self._errors or self._thread.is_alive()):
            raise AssertionError("the raw peer failed") from next(iter(self._errors), None)
        return False

    def url(self, path):
        return f"http://127.0.0.1:{self._listener.getsockname()[1]}{path}"

    def _serve(self):
        while not self._stop.is_set():
            try:
                peer, _ = self._listener.accept()
            except TimeoutError:
                continue
            try:
                with peer:
                    peer.settimeout(5)
                    self._answer(peer)
            except Exception as error:
                self._errors.append(error)

    def _answer(self, peer):
        received = b""
        while b"\r\n\r\n" not in received:
            chunk = peer.recv(65536)
            if not chunk:
                raise ConnectionError("the request ended before its headers did")
            received += chunk
        head, _, body = received.partition(b"\r\n\r\n")
        request_line, *fields = head.decode("ascii").split("\r\n")
        method, path, _ = request_line.split(" ")
        length = 0
        for name, _, value in (field.partition(":") for field in fields):
            if name.lower() == "content-length":
                length = int(value)
        while len(body) < length:
            chunk = peer.recv(65536)
            if not chunk:
                raise ConnectionError("the request ended before its body did")
            body += chunk
        self.requests.append((method, path, body))
        peer.sendall(self.answers[path])
        peer.shutdown(socket.SHUT_WR)
        while peer.recv(65536):
            pass


@contextmanager
def nvidia_over(answers):
    """A raw peer that both pinned destinations reach."""
    with (
        RawPeer(answers) as peer,
        loopback_nvidia_nim(peer.url("/v1/chat/completions"), peer.url("/v1/models")),
    ):
        yield peer


class RealChildTests(unittest.TestCase):
    def test_a_chat_body_whose_end_is_not_proven_is_uncertain_when_it_does_not_decode(self):
        cases = (
            # A cut the child can see: a declared length or a chunk it never reached.
            ("cut against Content-Length: 900", framed(CUT, length=900), frame(NETWORK_FAILURE)),
            (
                "HTTP/1.0, cut against Content-Length",
                framed(CUT, length=len(WHOLE), head=OLD_HEAD),
                frame(NETWORK_FAILURE),
            ),
            ("chunked, cut", chunked(CUT, size=len(WHOLE)), frame(NETWORK_FAILURE)),
            # A cut that looks like any other close: only the decode can tell.
            ("HTTP/1.1 ended by close, cut", at_close(CUT), frame(AT_CLOSE, CUT)),
            ("HTTP/1.0 ended by close, cut", at_close(CUT, head=OLD_HEAD), frame(AT_CLOSE, CUT)),
            ("invalid length 9x9, cut", framed(CUT, length="9x9"), frame(AT_CLOSE, CUT)),
            ("negative length -5, cut", framed(CUT, length=-5), frame(AT_CLOSE, CUT)),
            (
                "headers cut before the framing headers",
                b"HTTP/1.1 200 OK\r\nContent-Type: appl",
                frame(AT_CLOSE),
            ),
            ("dropped after the status line", b"HTTP/1.1 200 OK\r\n", frame(AT_CLOSE)),
        )
        for name, answer, expected in cases:
            with self.subTest(answer=name):
                result, frames, peer = self.chat(answer)
                self.assertEqual(frames, [expected])
                self.assertEqual(result, "transport_failed")
                self.assertEqual(
                    [row[:2] for row in peer.requests], [("POST", "/v1/chat/completions")]
                )

    def test_a_whole_body_succeeds_and_a_proven_invalid_one_stays_a_provider_failure(self):
        cases = (
            ("HTTP/1.1 ended by close", at_close(WHOLE), frame(AT_CLOSE, WHOLE), response()),
            (
                "HTTP/1.0 ended by close",
                at_close(WHOLE, head=OLD_HEAD),
                frame(AT_CLOSE, WHOLE),
                response(),
            ),
            ("invalid length 9x9", framed(WHOLE, length="9x9"), frame(AT_CLOSE, WHOLE), response()),
            ("Content-Length reached", framed(WHOLE), frame(SUCCESS, WHOLE), response()),
            ("chunked terminator reached", chunked(WHOLE), frame(SUCCESS, WHOLE), response()),
            (
                "whole invalid body with Content-Length",
                framed(b"not json!"),
                frame(SUCCESS, b"not json!"),
                NvidiaNimProviderError,
            ),
            ("Content-Length: 0", framed(b""), frame(SUCCESS), NvidiaNimProviderError),
            (
                "whole invalid chunked body",
                chunked(b"not json!"),
                frame(SUCCESS, b"not json!"),
                NvidiaNimProviderError,
            ),
            # A document that decodes came whole; its wrong shape is the provider's.
            (
                "wrong shape ended by close",
                at_close(b"[]"),
                frame(AT_CLOSE, b"[]"),
                NvidiaNimProviderError,
            ),
        )
        for name, answer, expected_frame, expected in cases:
            with self.subTest(answer=name):
                result, frames, _ = self.chat(answer)
                self.assertEqual(frames, [expected_frame])
                self.assertEqual(result, expected)

    def test_the_model_list_follows_the_same_rule_and_discovery_stays_closed(self):
        cases = (
            (at_close(LISTED[:-1]), "transport_failed"),
            (framed(LISTED[:-1], length=len(LISTED)), "transport_failed"),
            (b"HTTP/1.1 200 OK\r\nContent-Ty", "transport_failed"),
            (framed(b"not json!"), NvidiaNimProviderError),
            (at_close(b"[]"), NvidiaNimProviderError),
            (at_close(LISTED), {MODEL: card(MODEL)}),
        )
        for answer, expected in cases:
            with self.subTest(answer=answer), nvidia_over({"/v1/models": answer}) as peer:
                self.assertEqual(outcome(lambda: catalog.model_cards(connection())), expected)
            self.assertEqual(peer.requests, [("GET", "/v1/models", b"")])
        # The list serves discovery only, which has no failure result to report.
        with (
            nvidia_over({"/v1/models": at_close(LISTED[:-1])}) as peer,
            self.assertRaises(NvidiaNimProviderError),
        ):
            catalog.resolve_account_catalog(
                SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=8),
                context(),
            )
        self.assertEqual(peer.requests, [("GET", "/v1/models", b"")])

    def test_a_cut_chat_answer_is_transport_failed_end_to_end_and_sent_once(self):
        for answer, expected in (
            (at_close(CUT), "transport_failed"),
            (framed(CUT, length=900), "transport_failed"),
            (framed(b"not json!"), "provider_failed"),
        ):
            with self.subTest(answer=answer), nvidia_over({"/v1/chat/completions": answer}) as peer:
                core, ctx, _, custody = invocation(request())
                result = handle_model_infer(core, ctx)
                custody.require_consumed()
            self.assertEqual(result.code.value, expected)
            self.assertEqual([row[:2] for row in peer.requests], [("POST", "/v1/chat/completions")])
            ctx.record_native_stats.assert_not_called()

    def chat(self, answer):
        with nvidia_over({"/v1/chat/completions": answer}) as peer, child_frames() as frames:
            result = outcome(
                lambda: api.request_json(
                    connection=connection(),
                    url=peer.url("/v1/chat/completions"),
                    payload={"model": MODEL},
                    timeout=5,
                )
            )
        return result, frames, peer


class UnitTests(unittest.TestCase):
    def test_the_child_proves_an_end_only_by_a_reached_length_or_the_chunk_terminator(self):
        namespace = {}
        exec(
            transport._HTTP_TRANSPORT_CHILD_PROGRAM.removesuffix("\nraise SystemExit(main())\n"),
            namespace,
        )
        success, at_close = namespace["SUCCESS"], namespace["SUCCESS_AT_CLOSE"]

        def answer(**framing):
            chunks = [b"{}", b""]
            return SimpleNamespace(read1=lambda amount: chunks.pop(0), **framing)

        for framing, expected in (
            ({"length": 0}, success),
            ({"length": None, "chunked": True}, success),
            ({"length": None, "chunked": False}, at_close),
            ({}, at_close),
        ):
            with self.subTest(framing=framing):
                self.assertEqual(namespace["read_body"](answer(**framing), 8), (expected, b"{}"))
        # A declared length the stream never reached is a cut, whatever arrived.
        with self.assertRaises(http.client.IncompleteRead):
            namespace["read_body"](answer(length=3, chunked=False), 8)

    def test_the_parent_accepts_only_the_two_success_kinds_and_refuses_any_other(self):
        parse = transport._parse_output
        self.assertEqual(
            parse(frame(SUCCESS, b"{}"), max_response_bytes=8),
            NvidiaNimHttpResponse(body=b"{}", end_proven=True),
        )
        self.assertEqual(
            parse(frame(AT_CLOSE, b"{}"), max_response_bytes=8),
            NvidiaNimHttpResponse(body=b"{}", end_proven=False),
        )
        header = transport._HTTP_TRANSPORT_FRAME_HEADER
        for output in (
            frame(b"c", b"{}"),
            frame(b"P", b"{}"),
            frame(b"\x00", b"{}"),
            frame(NETWORK_FAILURE, b"{}"),
            header.pack(AT_CLOSE, 3) + b"{}",
            header.pack(AT_CLOSE, 1) + b"{}",
            frame(AT_CLOSE, b"x" * 9),
            frame(AT_CLOSE)[:-1],
        ):
            with (
                self.subTest(output=output),
                self.assertRaises(NvidiaNimHttpTransportError) as raised,
            ):
                parse(output, max_response_bytes=8)
            self.assertEqual(raised.exception.failure_code, "provider_failed")

    def test_a_body_that_does_not_decode_is_uncertain_only_when_its_end_is_unproven(self):
        def read(raw, end_proven):
            with patch.object(
                api,
                "run_nvidia_nim_http_transport_process",
                return_value=reply(raw, end_proven=end_proven),
            ):
                return outcome(
                    lambda: api.request_json(
                        connection=connection(), url=CHAT_URL, payload={}, timeout=5
                    )
                )

        # Nesting too deep for the parser, and an integer past Python's digit
        # limit, fail through RecursionError and ValueError.
        undecodable = (b"", b"\xff", b'{"choices":', b'{"a":1,"a":2}', b'{"a":NaN}')
        for raw in undecodable + (b"[" * 100_000, b"1" * 5_000):
            with self.subTest(raw=raw):
                self.assertEqual(read(raw, False), "transport_failed")
                self.assertIs(read(raw, True), NvidiaNimProviderError)
        # A document that decodes came whole: a wrong shape is the provider's.
        for raw in (b"[]", b"7", b'{"error":{"message":"private"}}'):
            with self.subTest(raw=raw):
                self.assertIs(read(raw, False), NvidiaNimProviderError)
                self.assertIs(read(raw, True), NvidiaNimProviderError)
        self.assertEqual(read(b'{"ok":true}', False), {"ok": True})


if __name__ == "__main__":
    unittest.main()
