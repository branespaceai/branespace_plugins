"""The stdlib HTTPS client: hosts, scope binding, status mapping and idle pulls; no network."""

from __future__ import annotations

import http.client
import io
import json
import ssl
import unittest
import urllib.error
import urllib.request
from unittest import mock

from googlechat_channel import google_api
from googlechat_channel.google_api import (
    CHAT_SCOPE,
    PUBSUB_SCOPE,
    GoogleApiError,
    GoogleIdle,
    GoogleUnavailable,
    Token,
)
from tests.doubles import SPACE, SUBSCRIPTION, TOPIC

CHAT_TOKEN = Token(CHAT_SCOPE, "chat-token")
PUBSUB_TOKEN = Token(PUBSUB_SCOPE, "pubsub-token")


class Transport:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, method, url, headers, body, timeout, limit):
        self.calls.append((method, url, headers, body, timeout, limit))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def ok(value=None):
    return 200, json.dumps({} if value is None else value).encode()


class ClientTests(unittest.TestCase):
    def use(self, *responses):
        transport = Transport(*responses)
        patcher = mock.patch.object(google_api, "https_transport", transport)
        patcher.start()
        self.addCleanup(patcher.stop)
        return transport

    def test_each_token_goes_only_to_its_own_host(self):
        transport = self.use(ok({"name": SUBSCRIPTION}), ok({"name": SPACE + "/messages/a"}))
        google_api.get_subscription(PUBSUB_TOKEN, SUBSCRIPTION)
        google_api.create_message(CHAT_TOKEN, SPACE, "[Branespace] hi")
        (_, pubsub_url, pubsub_headers, *_), (_, chat_url, chat_headers, *_) = transport.calls
        self.assertEqual(pubsub_url, "https://pubsub.googleapis.com/v1/" + SUBSCRIPTION)
        self.assertEqual(pubsub_headers["Authorization"], "Bearer pubsub-token")
        self.assertEqual(chat_url, f"https://chat.googleapis.com/v1/{SPACE}/messages")
        self.assertEqual(chat_headers["Authorization"], "Bearer chat-token")
        for call, token, target in (
            (google_api.get_subscription, CHAT_TOKEN, SUBSCRIPTION),
            (google_api.create_message, PUBSUB_TOKEN, SPACE),
            (google_api.direct_messages, PUBSUB_TOKEN, None),
            (google_api.get_subscription, "pubsub-token", SUBSCRIPTION),
        ):
            with self.subTest(call=call.__name__), self.assertRaises(ValueError):
                if target is None:
                    call(token)
                elif call is google_api.create_message:
                    call(token, target, "x")
                else:
                    call(token, target)
        self.assertEqual(len(transport.calls), 2)  # A refused token sends nothing.

    def test_only_allowlisted_https_hosts(self):
        transport = self.use()
        for url in (
            "http://pubsub.googleapis.com/v1/x",
            "https://pubsub.googleapis.com:8443/v1/x",
            "https://user@pubsub.googleapis.com/v1/x",
            "https://pubsub.googleapis.com.evil.example/v1/x",
            "https://www.googleapis.com/v1/x",
            "https://pubsub.googleapis.com/v1/x#frag",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                google_api._authorized("GET", url, PUBSUB_TOKEN)
        self.assertEqual(transport.calls, [])
        self.assertEqual(
            google_api.HOSTS,
            {"oauth2.googleapis.com", "pubsub.googleapis.com", "chat.googleapis.com"},
        )

    def test_status_mapping(self):
        for status, error in (
            (400, GoogleApiError),
            (401, GoogleApiError),
            (403, GoogleApiError),
            (404, GoogleApiError),
            (429, GoogleApiError),
            (408, GoogleUnavailable),
            (499, GoogleUnavailable),
            (500, GoogleUnavailable),
            (503, GoogleUnavailable),
            (100, GoogleUnavailable),
            (302, GoogleUnavailable),
            (None, GoogleUnavailable),
        ):
            with self.subTest(status=status):
                self.use((status, b"{}"))
                with self.assertRaises(error) as caught:
                    google_api.get_subscription(PUBSUB_TOKEN, SUBSCRIPTION)
                self.assertNotIn("pubsub-token", str(caught.exception))
                if error is GoogleApiError:
                    self.assertEqual(caught.exception.status, status)
        for status in (200, 201, 204):
            with self.subTest(status=status):
                self.use((status, b'{"name": "x"}'))
                self.assertEqual(
                    google_api.get_subscription(PUBSUB_TOKEN, SUBSCRIPTION), {"name": "x"}
                )

    def test_malformed_bodies_are_unavailable_never_parsed_further(self):
        for raw in (b"", b"[]", b"not json", b'{"a": 1, "a": 2}', b"\xff", "x" * 5):
            with self.subTest(raw=raw):
                self.use((200, raw))
                with self.assertRaises(GoogleUnavailable) as caught:
                    google_api.get_subscription(PUBSUB_TOKEN, SUBSCRIPTION)
                # No chained exception: a JSONDecodeError would carry the response body.
                self.assertIsNone(caught.exception.__context__)
        self.use((200, b"{" + b" " * google_api.MAX_RESPONSE_BYTES + b"}"))
        with self.assertRaises(GoogleUnavailable):
            google_api.get_subscription(PUBSUB_TOKEN, SUBSCRIPTION)

    def test_pull_and_acknowledge_requests(self):
        transport = self.use((200, b""), (200, b"  "), ok({"receivedMessages": []}))
        self.assertEqual(google_api.acknowledge(PUBSUB_TOKEN, SUBSCRIPTION, ["a", "b"]), None)
        self.assertEqual(
            google_api.pull(PUBSUB_TOKEN, SUBSCRIPTION, max_messages=1, timeout=30), {}
        )
        self.assertEqual(
            google_api.pull(PUBSUB_TOKEN, SUBSCRIPTION, max_messages=1, timeout=30),
            {"receivedMessages": []},
        )
        ack, pull, _ = transport.calls
        self.assertEqual(ack[1], f"https://pubsub.googleapis.com/v1/{SUBSCRIPTION}:acknowledge")
        self.assertEqual(json.loads(ack[3]), {"ackIds": ["a", "b"]})
        self.assertEqual(pull[1], f"https://pubsub.googleapis.com/v1/{SUBSCRIPTION}:pull")
        self.assertEqual(json.loads(pull[3]), {"maxMessages": 1})
        self.assertEqual((pull[4], pull[5]), (30, google_api.MAX_PULL_BYTES))
        self.assertGreater(google_api.MAX_PULL_BYTES, 10_000_000 * 4 // 3 + 65_536)

    def test_metadata_requests(self):
        transport = self.use(ok(), ok(), ok(), ok())
        google_api.permissions(PUBSUB_TOKEN, TOPIC, ["pubsub.topics.publish"])
        google_api.direct_messages(CHAT_TOKEN)
        google_api.human_members(CHAT_TOKEN, SPACE)
        google_api.create_message(CHAT_TOKEN, SPACE, "[Branespace] <b>")
        test, spaces, members, create = transport.calls
        self.assertEqual(test[1], f"https://pubsub.googleapis.com/v1/{TOPIC}:testIamPermissions")
        self.assertEqual(json.loads(test[3]), {"permissions": ["pubsub.topics.publish"]})
        self.assertEqual(
            spaces[1],
            "https://chat.googleapis.com/v1/spaces?filter=spaceType%20%3D%20%22DIRECT_MESSAGE%22"
            "&pageSize=100",
        )
        self.assertEqual(
            members[1],
            f"https://chat.googleapis.com/v1/{SPACE}/members?filter=member.type%20%3D%20%22HUMAN%22"
            "&pageSize=10",
        )
        self.assertEqual((spaces[0], spaces[3]), ("GET", None))
        self.assertEqual(
            json.loads(create[3]),
            {"text": "[Branespace] <b>", "markupSyntax": "MARKUP_SYNTAX_CHAT"},
        )
        self.assertEqual(create[4], 20.0)
        for call in transport.calls:
            self.assertEqual(call[2]["Accept"], "application/json")


class Response(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class TransportTests(unittest.TestCase):
    def opener(self, outcome):
        opener = mock.Mock()
        if isinstance(outcome, BaseException):
            opener.open.side_effect = outcome
        else:
            opener.open.return_value = outcome
        return mock.patch.object(google_api, "_opener", return_value=opener)

    def run_transport(self, outcome, limit=100):
        with self.opener(outcome):
            return google_api.https_transport("POST", google_api.TOKEN_URL, {}, b"x", 5.0, limit)

    def test_a_timeout_before_any_response_head_is_an_idle_round(self):
        with self.assertRaises(GoogleIdle):
            self.run_transport(TimeoutError("timed out"))
        self.assertTrue(issubclass(GoogleIdle, GoogleUnavailable))

    def test_connection_failures_are_unavailable_and_content_free(self):
        for error in (
            urllib.error.URLError(TimeoutError("connect timed out")),
            urllib.error.URLError("secret-host"),
            ConnectionResetError("reset"),
            http.client.RemoteDisconnected("gone"),
            http.client.BadStatusLine("junk"),
            ssl.SSLError("bad"),
            ValueError("bad url"),
        ):
            with self.subTest(error=type(error).__name__):
                with self.assertRaises(GoogleUnavailable) as caught:
                    self.run_transport(error)
                self.assertNotIsInstance(caught.exception, GoogleIdle)
                self.assertEqual(str(caught.exception), "google_unreachable")

    def test_http_errors_return_their_status_without_a_body(self):
        error = urllib.error.HTTPError(google_api.TOKEN_URL, 403, "no", {}, io.BytesIO(b"secret"))
        self.assertEqual(self.run_transport(error), (403, b""))

    def test_reads_at_most_one_byte_past_the_limit(self):
        self.assertEqual(self.run_transport(Response(b"x" * 500), limit=100), (200, b"x" * 101))

    def test_a_failed_body_read_is_unavailable(self):
        response = Response(b"")
        response.read = mock.Mock(side_effect=http.client.IncompleteRead(b"part"))
        with self.assertRaises(GoogleUnavailable):
            self.run_transport(response)

    def test_the_opener_has_no_proxy_no_redirect_and_verified_tls(self):
        with mock.patch.dict("os.environ", {"HTTPS_PROXY": "http://proxy.invalid:8080"}):
            opener = google_api._opener()
        handlers = {type(handler): handler for handler in opener.handlers}
        # The empty ProxyHandler replaces the environment's and installs no proxy at all.
        self.assertFalse(any(isinstance(h, urllib.request.ProxyHandler) for h in opener.handlers))
        self.assertIn(google_api._NoRedirect, handlers)
        self.assertNotIn(urllib.request.HTTPRedirectHandler, handlers)
        self.assertIsNone(handlers[google_api._NoRedirect].redirect_request())
        context = handlers[urllib.request.HTTPSHandler]._context
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)

    def test_tokens_never_render(self):
        self.assertEqual(repr(CHAT_TOKEN), "<Google access token>")
        self.assertNotIn("chat-token", repr(CHAT_TOKEN) + str(CHAT_TOKEN))


if __name__ == "__main__":
    unittest.main()
