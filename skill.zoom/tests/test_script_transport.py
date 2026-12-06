"""The explicit-phase transport (6.5), the status mapping and rate-limit headers (6.11)."""

from __future__ import annotations

import http.client
import io
import json
import ssl
import unittest
from unittest import mock

from tests.fakes import (
    FAKE_ACCESS,
    MEETING,
    WALL,
    FakeClock,
    FakeNetwork,
    FakeResponse,
    Phase,
    ScriptTestCase,
    error,
    meeting_raw,
    reply,
    token,
    user,
)
from tests.support import load

ARGV = ["meeting", "--meeting=" + MEETING]


class TransportTests(ScriptTestCase):
    def meeting(self, *steps, **hooks):
        return self.run_rest(ARGV, *self.read_flow(*steps), **hooks)

    def test_hosts_paths_headers_and_methods_are_the_fixed_ones(self):
        code, envelope, network, text = self.meeting(reply(meeting_raw()))
        self.assertEqual(code, 0, text)
        self.assertEqual(
            network.paths(),
            [
                ("zoom.us", "POST", "/oauth/token"),
                ("api.zoom.us", "GET", "/v2/users/me"),
                ("api.zoom.us", "GET", "/v2/meetings/" + MEETING),
            ],
        )
        token_headers, api = network.requests[0]["headers"], network.requests[2]
        self.assertEqual(
            sorted(token_headers), ["Accept", "Accept-Encoding", "Content-Type", "User-Agent"]
        )
        self.assertEqual(
            (token_headers["Accept-Encoding"], token_headers["User-Agent"]),
            ("identity", "branespace-skill-zoom/0.2.0"),
        )
        expected = {"Authorization": "Bearer " + FAKE_ACCESS, "Accept": "application/json"}
        expected.update(
            {"Accept-Encoding": "identity", "User-Agent": "branespace-skill-zoom/0.2.0"}
        )
        self.assertEqual(api["headers"], expected)
        self.assertIsNone(api["body"])
        for entry in network.requests:
            self.assertNotIn(FAKE_ACCESS, entry["target"], "the token is never in a query")
            self.assertEqual((entry["timeout"], entry.get("closed")), (25, True))
        self.assertEqual(
            [call["endpoint"] for call in envelope["calls"]],
            ["POST /oauth/token", "GET /users/{user}", "GET /meetings/{meetingId}"],
        )
        self.assertEqual([call["status"] for call in envelope["calls"]], [200, 200, 200])

    def test_tls_context_and_connection(self):
        context = self.rest.tls_context()
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertTrue(context.check_hostname)
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        connection = self.rest.open_connection("api.zoom.us", 25)
        self.assertIsInstance(connection, http.client.HTTPSConnection)
        self.assertEqual(
            (connection.host, connection.port, connection.timeout), ("api.zoom.us", 443, 25)
        )
        self.assertEqual(connection._context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertIsNone(connection.sock, "nothing connects before connect()")
        weak = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        weak.minimum_version = ssl.TLSVersion.MINIMUM_SUPPORTED
        with mock.patch.object(ssl, "create_default_context", return_value=weak):
            self.assertEqual(self.rest.tls_context().minimum_version, ssl.TLSVersion.TLSv1_2)

    def test_api_replies_are_capped_at_4_mib(self):
        raw = json.dumps(meeting_raw()).encode()
        exact = raw + b" " * (4 * 1024 * 1024 - len(raw))
        self.assertEqual(self.meeting(reply(exact, chunk=65536))[0], 0)
        for headers in ({}, {"Content-Length": str(len(exact) + 1)}):
            result = self.meeting(reply(exact + b" ", headers=headers, chunk=65536))
            self.assertError(result, "bad_response", 1)

    def test_connect_failures_are_network_or_certificate_errors(self):
        result = self.meeting(Phase("connect", OSError("unreachable")))
        self.assertError(result, "network_error", 8)
        self.assertEqual(
            result[1]["calls"][-1], {"endpoint": "GET /meetings/{meetingId}", "status": None}
        )
        self.assertError(
            self.meeting(Phase("connect", ssl.SSLCertVerificationError("bad"))), "tls_failed", 8
        )
        self.assertError(
            self.meeting(Phase("connect", http.client.HTTPException("bad"))), "network_error", 8
        )

    def test_failures_after_connect_are_never_retried(self):
        for step in (
            Phase("request", OSError("reset")),
            Phase("getresponse", TimeoutError("slow")),
            Phase("read", OSError("cut")),
        ):
            result = self.meeting(step)
            self.assertError(result, "network_error", 8)
            self.assertEqual(len(result[2].requests), 3, "one attempt only")

    def test_redirects_are_never_followed(self):
        for status in (301, 302, 303, 307, 308):
            result = self.meeting(
                error(status, headers={"Location": "https://example.com/elsewhere"})
            )
            self.assertError(result, "zoom_unavailable", 8)
            self.assertEqual(len(result[2].requests), 3)
            self.assertEqual(result[1]["error"]["http_status"], status)

    def test_the_status_mapping(self):
        for status, zoom_code, code, exit_code in (
            (400, 3161, "hosting_not_allowed", 4),
            (400, 1010, "user_not_found", 6),
            (400, 300, "request_refused", 1),
            (400, None, "request_refused", 1),
            (401, 4700, "unauthorized", 4),
            (401, 124, "unauthorized", 4),
            (401, None, "unauthorized", 4),
            (403, 3001, "forbidden", 4),
            (403, None, "forbidden", 4),
            (404, 1001, "user_not_found", 6),
            (404, 3001, "meeting_not_found", 6),
            (404, 3301, "recording_not_found", 6),
            (404, 3322, "transcript_not_found", 6),
            (404, 9999, "not_found", 6),
            (404, None, "not_found", 6),
            (409, 3000, "request_refused", 1),
            (422, None, "request_refused", 1),
            (429, 429, "rate_limited", 7),
            (500, None, "zoom_unavailable", 8),
            (502, 0, "zoom_unavailable", 8),
            (503, None, "zoom_unavailable", 8),
        ):
            result = self.meeting(error(status, zoom_code))
            self.assertError(result, code, exit_code)
            self.assertEqual(
                (result[1]["error"]["http_status"], result[1]["error"]["zoom_code"]),
                (status, zoom_code),
                status,
            )
        for raw in (
            FakeResponse(600, b"{}"),
            FakeResponse(201, json.dumps(meeting_raw()).encode()),
        ):
            result = self.meeting(raw)
            self.assertError(result, "bad_response", 1)
            self.assertNotIn("http_status", result[1]["error"])

    def test_error_bodies_give_only_a_bounded_integer_code(self):
        for body, expected in (
            (json.dumps({"code": "3001"}).encode(), None),
            (json.dumps({"code": True}).encode(), None),
            (json.dumps({"code": 100000}).encode(), None),
            (json.dumps({"code": -1}).encode(), None),
            (json.dumps({"code": 3001, "pad": "x" * 20000}).encode(), None),
            (b"<html>not json</html>", None),
            (json.dumps({"code": 3001}).encode(), 3001),
        ):
            result = self.meeting(error(404, body=body))
            self.assertEqual(result[1]["error"]["zoom_code"], expected, body[:40])

    def test_a_200_with_a_code_and_other_bad_replies(self):
        for step in (
            reply({"code": 300, "message": "private-zoom-error-text"}),
            reply(b"[1, 2]"),
            reply(b'{"id": NaN}'),
            reply(b'{"id": 1, "id": 2}'),
            reply(b"\xff\xfe"),
            reply(b"{}", headers={"Content-Encoding": "gzip"}),
            reply(b"{}", headers={"Content-Length": "2, 2"}),
            FakeResponse(200, b"{}", [("Content-Length", "2"), ("Content-Length", "2")]),
            reply(b"{}", headers={"Content-Length": str(4 * 1024 * 1024 + 1)}),
            reply(b"{" + b" " * (4 * 1024 * 1024) + b"}", chunk=65536),
        ):
            result = self.meeting(step)
            self.assertError(result, "bad_response", 1)
            self.assertEqual(len(result[2].requests), 3)

    def test_bodies_are_read_in_chunks_under_the_deadline(self):
        raw = json.dumps(meeting_raw()).encode()
        self.assertEqual(self.meeting(reply(raw, chunk=7))[0], 0)
        self.assertEqual(self.meeting(reply(raw, headers={"Content-Length": str(len(raw))}))[0], 0)
        clock = FakeClock(step=2.0)
        result = self.meeting(reply(raw + b" " * 4000, chunk=100), clock=clock)
        self.assertError(result, "deadline_exceeded", 8)

    def test_no_request_starts_with_less_than_20_seconds(self):
        clock = FakeClock()
        steps = (token(), user())

        def late(entry):
            if entry["host"] == "api.zoom.us" and entry.get("target") == "/v2/users/me":
                clock.now += 61.0

        network = FakeNetwork(*steps, hooks={"request": late})
        result = self.run_rest(ARGV, network=network, clock=clock)
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(len(network.requests), 2)
        clock = FakeClock()

        def slow(entry):
            if entry.get("target") == "/v2/users/me":
                clock.now += 55.0

        network = FakeNetwork(token(), user(), reply(meeting_raw()), hooks={"request": slow})
        self.assertEqual(self.run_rest(ARGV, network=network, clock=clock)[0], 0)
        self.assertEqual(network.requests[2]["timeout"], 25)
        clock = FakeClock()

        def slower(entry):
            if entry.get("target") == "/v2/users/me":
                clock.now += 58.0

        network = FakeNetwork(token(), user(), reply(meeting_raw()), hooks={"request": slower})
        self.assertEqual(self.run_rest(ARGV, network=network, clock=clock)[0], 0)
        self.assertEqual(network.requests[2]["timeout"], 22)

    def test_rate_limit_headers(self):
        for headers, seconds, kind in (
            ({"Retry-After": "30"}, 30, None),
            ({"Retry-After": "0"}, 1, None),
            ({"Retry-After": "999999"}, 86400, None),
            ({"Retry-After": "2026-09-21T14:14:20Z"}, 60, None),
            ({"Retry-After": "2026-09-21T14:14:20.250Z"}, 60, None),
            ({"Retry-After": "Mon, 21 Sep 2026 14:15:20 GMT"}, 120, None),
            ({"Retry-After": "soon"}, None, None),
            ({"Retry-After": "Mon, 99 Foo 2026 99:99:99 GMT"}, None, None),
            ({"X-RateLimit-Reset": str(WALL + 90)}, 90, None),
            ({"Retry-After": "soon", "X-RateLimit-Reset": str(WALL + 5)}, 5, None),
            ({"X-RateLimit-Type": "Daily-limit"}, None, "Daily-limit"),
            ({"X-RateLimit-Type": "QPS", "Retry-After": "2"}, 2, "QPS"),
            ({"X-RateLimit-Type": "Per-minute"}, None, None),
        ):
            result = self.meeting(error(429, 429, headers=headers))
            self.assertError(result, "rate_limited", 7)
            failure = result[1]["error"]
            self.assertEqual(
                (failure.get("retry_after_seconds"), failure.get("limit_type")),
                (seconds, kind),
                headers,
            )
        repeated = FakeResponse(
            429,
            b"{}",
            [
                ("Retry-After", "5"),
                ("Retry-After", "6"),
                ("X-RateLimit-Type", "QPS"),
                ("X-RateLimit-Type", "QPS"),
            ],
        )
        failure = self.meeting(repeated)[1]["error"]
        self.assertNotIn("retry_after_seconds", failure)
        self.assertNotIn("limit_type", failure)

    def test_an_unparseable_http_date_is_left_out_whatever_the_parser_raises(self):
        model = self.rest.MODEL
        headers = {"retry-after": ["Mon, 21 Sep 2026 14:15:20 GMT"]}
        for exception in (TypeError, ValueError, IndexError, OverflowError):

            def broken(value, exception=exception):
                raise exception("cannot parse")

            self.assertEqual(model.rate_limit(headers, WALL, broken), (None, None), exception)
        self.assertEqual(model.rate_limit(headers, WALL), (120, None))
        self.assertEqual(model.rate_limit({"retry-after": ["not a date"]}, WALL), (None, None))
        self.assertEqual(
            model.rate_limit(headers, WALL, lambda value: "not a datetime"), (None, None)
        )


class ExchangeUnitTests(unittest.TestCase):
    """The low-level request rules, called directly."""

    def setUp(self):
        self.rest = load("rest")

    def context(self, *steps, clock=None):
        hooks = {
            "connection": FakeNetwork(*steps),
            "clock": clock or FakeClock(),
            "wall": lambda: WALL,
        }
        ctx = self.rest._Context(self.rest.REST_PROGRAM, "meeting", io.StringIO(), 60000, hooks)
        ctx.token = FAKE_ACCESS
        return ctx

    def send(
        self, ctx, name="A3", values=None, query=(), data=None, method_headers=None, routes=None
    ):
        headers = method_headers or self.rest.api_headers(ctx)
        routes = routes or self.rest.READ_ROUTES
        values = {"meetingId": MEETING} if values is None else values
        return self.rest.exchange(ctx, routes, name, values, query, data, headers, (200,), 1024)

    def refused(self, ctx, **keywords):
        with self.assertRaises(self.rest.Failure) as caught:
            self.send(ctx, **keywords)
        self.assertEqual((caught.exception.code, caught.exception.sent), ("request_refused", False))
        self.assertEqual(ctx.connection.requests, [], "nothing connects")

    def test_only_routes_of_the_callers_table(self):
        self.refused(self.context(), name="W2")
        self.refused(self.context(), name="D1")
        write_routes = load("write").ROUTES
        self.refused(self.context(), name="A2", routes=write_routes, values={"user": "me"})

    def test_values_query_keys_bodies_and_headers(self):
        self.refused(self.context(), values={"meetingId": "../x?y"})
        self.refused(self.context(), values={"meetingId": ""})
        self.refused(self.context(), values={})
        self.refused(
            self.context(),
            name="A2",
            values={"user": "me"},
            query=[("page_size", "30"), ("type", "scheduled")],
        )
        self.refused(
            self.context(), name="A2", values={"user": "me"}, query=[("include_fields", "x")]
        )
        self.refused(self.context(), data=b"{}")
        self.refused(self.context(), name="T1", values={}, data=None)
        ctx = self.context()
        self.refused(ctx, method_headers=dict(self.rest.api_headers(ctx), Extra="caf" + chr(233)))
        ctx = self.context(reply(b"{}"))
        query = [("type", "scheduled"), ("page_size", "30"), ("next_page_token", "a b&c")]
        self.send(ctx, name="A2", values={"user": "me"}, query=query)
        self.assertEqual(
            ctx.connection.requests[0]["target"],
            "/v2/users/me/meetings?type=scheduled&page_size=30&next_page_token=a%20b%26c",
        )

    def test_at_most_nine_requests(self):
        self.assertEqual(self.rest.MAX_REQUESTS, 9)
        ctx = self.context(*[reply(b"{}") for _ in range(9)])
        for _ in range(9):
            self.send(ctx)
        with self.assertRaises(self.rest.Failure) as caught:
            self.send(ctx)
        self.assertEqual(
            (caught.exception.code, len(ctx.connection.requests)), ("request_refused", 9)
        )

    def test_deadline_and_socket_timeout(self):
        clock = FakeClock()
        ctx = self.context(reply(b"{}"), clock=clock)
        clock.now += 61.0
        with self.assertRaises(self.rest.Failure) as caught:
            self.send(ctx)
        self.assertEqual(
            (caught.exception.code, caught.exception.sent), ("deadline_exceeded", False)
        )
        clock.now -= 2.0
        self.send(ctx)
        self.assertEqual(ctx.connection.requests[0]["timeout"], 21.0)
        self.assertEqual(self.rest.COMMAND_DEADLINE, 80)


if __name__ == "__main__":
    unittest.main()
