"""The API transport of design 11.1 and the output budget of 4.5: hf_wire's route table only
(E, G, S, C; anything else is RouteRefused before any connection, internal_error in a run);
MAX_REQUESTS; TLS 1.2 or later on every context, for open_connection and PinnedHTTPS alike;
proxy variables ignored; sent=False only before connect() succeeded, a TLS failure told apart
from a TCP one; body caps, encodings and lengths; strict JSON; the X-Correlation-ID shape; the
headers of each route; emit() replacing an oversized result with output_too_large while keeping
the receipt; and the calls entries {"endpoint", "status", "prompt"}.
"""

import contextlib
import http.client
import os
import socket
import ssl
import types
import unittest
from unittest import mock

from higgsfield_harness import fakes_net as net, support as S

ROUTES = {"E": ("POST", "/estimate/"), "G": ("POST", "/"), "S": ("GET", "/requests/")}
ROUTES["C"] = ("POST", "/requests/")
SIX = ("recraft/v4.1/text-to-image", "ideogram/v4.0", "xai/grok-imagine-image-2.0")
SIX += ("bytedance/seedance-2.0/text-to-video", "kling-video/v3.0-turbo/text-to-video")
SIX += ("minimax/h3/text-to-video",)
BODY, KEY = b'{"aspect_ratio":"1:1","prompt":"P"}', (S.FAKE_KEY_ID, S.FAKE_SECRET)
AUTHORIZATION = "Key " + S.FAKE_KEY_ID + ":" + S.FAKE_SECRET
BASE = {"Authorization": AUTHORIZATION, "Accept": "application/json", "Accept-Encoding": "identity"}
BASE["User-Agent"] = "branespace-skill-higgsfield/0.1.0"
PROXIES = {"https_proxy": "http://proxy.invalid:3128", "HTTPS_PROXY": "http://proxy.invalid:3128"}
PROXIES.update(http_proxy="http://proxy.invalid:3128", HTTP_PROXY="http://proxy.invalid:3128")
PROXIES.update(ALL_PROXY="socks5://proxy.invalid:1080", all_proxy="socks5://proxy.invalid:1080")
PROXIES.update(no_proxy="", NO_PROXY="")


class WireCase(S.ScriptTestCase):
    """A bare command context for hf_wire.exchange: the six routes, the key's secrets, a clock."""

    def context(self, *steps, key=KEY, left=90, calls=None, network=None):
        clock = net.FakeClock()
        network = network or net.FakeNetwork(*steps, clock=clock)
        routes = frozenset(spec["route"] for spec in self.profiles.PROFILES.values())
        ctx = types.SimpleNamespace(routes=routes, model=self.model, calls=calls or [])
        ctx.secrets, ctx.deadline, ctx.clock = self.model.secrets(*key), clock.now + left, clock
        ctx.connection, ctx.network = network, network
        return ctx

    def exchange(self, ctx, name, key=KEY, **keywords):
        return self.wire.exchange(ctx, key, name, **keywords)

    def fault(self, ctx, name, **keywords):
        with self.assertRaises(self.wire.Fault) as caught:
            self.exchange(ctx, name, **keywords)
        found = caught.exception
        return found.code, found.sent, found.tls, found.status

    def refused(self, name, **keywords):
        """RouteRefused, before any connection and before any call is listed."""
        ctx = self.context(net.json_reply({}))
        with self.assertRaises(self.wire.RouteRefused):
            self.exchange(ctx, name, **keywords)
        self.assertEqual((ctx.network.requests, ctx.calls), ([], []), (name, keywords))

    def status(self, ctx, **keywords):
        return self.exchange(ctx, "S", request_id=S.REQUEST_ID, **keywords)


class RouteTests(WireCase):
    """The only targets (11.1): anything else is a programming error, never a request."""

    def test_the_route_table_and_its_limits(self):
        wire = self.wire
        self.assertEqual(wire.ROUTES, ROUTES)
        found = (wire.API_HOST, wire.API_ORIGIN, wire.USER_AGENT)
        self.assertEqual(
            found, ("api.higgsfield.ai", "https://api.higgsfield.ai", BASE["User-Agent"])
        )
        found = (wire.MAX_REQUESTS, wire.MAX_RESPONSE, wire.MAX_ERROR_BODY)
        self.assertEqual(found, (17, 1048576, 16384))
        self.assertEqual((wire.SOCKET_TIMEOUT, wire.MIN_SECONDS), (15, 15))
        self.assertEqual(
            frozenset(SIX), frozenset(s["route"] for s in self.profiles.PROFILES.values())
        )

    def test_an_estimate_goes_to_the_estimate_path_of_its_route(self):
        for route in SIX:
            ctx = self.context(net.estimate_reply())
            reply = self.exchange(ctx, "E", route=route, body=BODY, prompt="placeholder")
            entry = ctx.network.requests[0]
            self.assertEqual(
                (entry["method"], entry["target"], entry["body"]),
                ("POST", "/estimate/" + route, BODY),
            )
            self.assertEqual(
                (entry["host"], entry["timeout"], reply.status), ("api.higgsfield.ai", 15, 200)
            )
            call = {"endpoint": "POST /estimate/" + route, "status": 200, "prompt": "placeholder"}
            self.assertEqual(ctx.calls, [call])

    def test_a_generation_goes_to_its_route_with_the_idempotency_key(self):
        for route in SIX:
            ctx = self.context(net.submit_reply(S.REQUEST_ID))
            self.exchange(
                ctx,
                "G",
                route=route,
                body=BODY,
                idempotency=S.IDEMPOTENCY,
                prompt="exact",
                success=(200, 201, 202),
            )
            entry = ctx.network.requests[0]
            self.assertEqual((entry["method"], entry["target"]), ("POST", "/" + route))
            self.assertEqual(entry["headers"]["Idempotency-Key"], S.IDEMPOTENCY)
            self.assertEqual(
                ctx.calls, [{"endpoint": "POST /" + route, "status": 200, "prompt": "exact"}]
            )

    def test_a_status_read_and_a_cancel_name_the_request(self):
        ctx = self.context(net.status_reply(S.REQUEST_ID), net.json_reply({}, 202))
        self.status(ctx)
        self.exchange(ctx, "C", request_id=S.REQUEST_ID, success=(202,))
        found = [(r["method"], r["target"], r["body"]) for r in ctx.network.requests]
        expected = [("GET", "/requests/" + S.REQUEST_ID + "/status", None)]
        expected += [("POST", "/requests/" + S.REQUEST_ID + "/cancel", None)]
        self.assertEqual(found, expected)
        calls = [{"endpoint": "GET /requests/{id}/status", "status": 200, "prompt": None}]
        calls += [{"endpoint": "POST /requests/{id}/cancel", "status": 202, "prompt": None}]
        self.assertEqual(ctx.calls, calls, "the template, never the request ID")

    def test_an_unknown_route_name_is_refused_before_any_connection(self):
        for name in ("X", "", "D", "e", "s", None, "EG"):
            self.refused(name, route=SIX[0], body=BODY)
            self.refused(name, request_id=S.REQUEST_ID)

    def test_a_route_outside_the_six_is_refused(self):
        for route in ("soul/v2/standard", SIX[0] + "/../x", "", None, SIX[0].upper(), "/" + SIX[0]):
            self.refused("E", route=route, body=BODY)
            self.refused("G", route=route, body=BODY, idempotency=S.IDEMPOTENCY)

    def test_a_request_id_that_is_not_a_lowercase_uuid_is_refused(self):
        bad = ("not-a-uuid", S.REQUEST_ID.upper(), "{" + S.REQUEST_ID + "}", S.REQUEST_ID + "/x")
        bad += ("../" + S.REQUEST_ID, S.REQUEST_ID[:-1], None, 123, "")
        for request_id in bad:
            self.refused("S", request_id=request_id)
            self.refused("C", request_id=request_id)

    def test_a_body_on_a_status_read_or_a_cancel_is_refused(self):
        for body in (b"{}", b"", BODY):
            self.refused("S", request_id=S.REQUEST_ID, body=body)
            self.refused("C", request_id=S.REQUEST_ID, body=body)

    def test_a_generation_without_a_uuid4_idempotency_key_is_refused(self):
        for key in (
            None,
            "not-a-uuid",
            "0f6b2a8e-3c4d-1e5f-9a1b-2c3d4e5f6a7b",
            S.IDEMPOTENCY.upper(),
            "",
        ):
            self.refused("G", route=SIX[0], body=BODY, idempotency=key)

    def test_an_idempotency_key_anywhere_but_a_generation_is_refused(self):
        self.refused("E", route=SIX[0], body=BODY, idempotency=S.IDEMPOTENCY)
        self.refused("S", request_id=S.REQUEST_ID, idempotency=S.IDEMPOTENCY)
        self.refused("C", request_id=S.REQUEST_ID, idempotency=S.IDEMPOTENCY)

    def test_an_estimate_or_generation_body_must_be_bytes(self):
        for body in (None, BODY.decode("ascii"), bytearray(BODY)):
            self.refused("E", route=SIX[0], body=body)
            self.refused("G", route=SIX[0], body=body, idempotency=S.IDEMPOTENCY)

    def test_a_refused_route_is_internal_error_in_a_run(self):
        def handler(ctx, options, values):
            ctx.key = KEY
            ctx.secrets = self.model.secrets(*KEY)
            self.rest.api(ctx, "S", request_id="not-a-uuid")

        program = self.rest.Program(
            "hf_rest.py", {"try": ((),)}, {"try": handler}, (), (), ("posix",), None
        )
        code, envelope, network, _ = self.run_script("rest", ["try"], program=program, allowed=[])
        self.assertEqual((code, envelope["error"]["code"]), (1, "internal_error"))
        self.assertEqual((envelope["error"]["type"], envelope["calls"]), ("RouteRefused", []))
        self.assertEqual(network.requests, [])

    def test_at_most_17_requests_per_command(self):
        call = {"endpoint": "GET /requests/{id}/status", "status": 200, "prompt": None}
        ctx = self.context(net.status_reply(S.REQUEST_ID), calls=[dict(call) for _ in range(16)])
        self.assertEqual(self.status(ctx).status, 200, "the 17th request is allowed")
        self.assertEqual(len(ctx.calls), 17)
        with self.assertRaises(self.wire.RouteRefused):
            self.status(ctx)
        self.assertEqual(
            (len(ctx.calls), len(ctx.network.requests)), (17, 1), "the 18th never starts"
        )

    def test_no_request_starts_with_less_than_15_seconds_left(self):
        ctx = self.context(net.status_reply(S.REQUEST_ID), left=14.9)
        self.assertEqual(
            self.fault(ctx, "S", request_id=S.REQUEST_ID), ("deadline_exceeded", False, False, None)
        )
        self.assertEqual((ctx.network.requests, ctx.calls), ([], []))
        ctx = self.context(net.status_reply(S.REQUEST_ID), left=15)
        self.assertEqual(self.status(ctx).status, 200)
        self.assertEqual(ctx.network.requests[0]["timeout"], 15)


class TlsTests(WireCase):
    """11.1: ssl.create_default_context() with minimum_version TLSv1_2, verification on, no proxy."""

    def test_tls_context_sets_tls_1_2_as_its_minimum(self):
        class Context:
            def __init__(self):
                self.minimum_version = ssl.TLSVersion.MINIMUM_SUPPORTED
                self.verify_mode, self.check_hostname = ssl.CERT_REQUIRED, True

        with mock.patch.object(ssl, "create_default_context", Context):
            found = self.wire.tls_context()
        self.assertIsInstance(found, Context, "made by create_default_context")
        self.assertEqual(
            found.minimum_version, ssl.TLSVersion.TLSv1_2, "set, not left to the default"
        )

    def test_the_real_context_verifies_certificates_and_host_names(self):
        context = self.wire.tls_context()
        self.assertIsInstance(context, ssl.SSLContext)
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertEqual((context.verify_mode, context.check_hostname), (ssl.CERT_REQUIRED, True))
        self.assertEqual(self.wire.tls_report()["tls_minimum"], "TLSv1_2")

    def test_open_connection_and_pinned_https_use_the_tls_context(self):
        made, real = [], self.wire.tls_context

        def recording():
            made.append(real())
            return made[-1]

        with mock.patch.object(self.wire, "tls_context", recording):
            link = self.wire.open_connection("api.higgsfield.ai", 15)
            pinned = self.wire.PinnedHTTPS("cdn.example.com", "93.184.215.14", 5, 15)
        self.assertEqual(len(made), 2)
        self.assertIs(link._context, made[0])
        self.assertIs(pinned._context, made[1])
        for context in made:
            self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertIsInstance(link, http.client.HTTPSConnection)
        self.assertEqual((link.host, link.port, link.timeout), ("api.higgsfield.ai", 443, 15))

    def test_proxy_variables_are_ignored(self):
        built = []

        class Recorder:
            def __init__(self, host, port=None, **keywords):
                built.append(("made", host, port, keywords.get("timeout"), keywords.get("context")))

            def set_tunnel(self, *arguments, **keywords):
                built.append(("tunnel",) + arguments)

        with (
            mock.patch.dict(os.environ, PROXIES),
            mock.patch.object(http.client, "HTTPSConnection", Recorder),
        ):
            self.wire.open_connection("api.higgsfield.ai", 15)
        self.assertEqual(len(built), 1, "one connection, never a tunnel through a proxy")
        kind, host, port, timeout, context = built[0]
        self.assertEqual((kind, host, port, timeout), ("made", "api.higgsfield.ai", 443, 15))
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
        with mock.patch.dict(os.environ, PROXIES):
            link = self.wire.open_connection("api.higgsfield.ai", 15)
        self.assertEqual(
            (link.host, link.port, link._tunnel_host), ("api.higgsfield.ai", 443, None)
        )

    def test_the_fake_connection_sees_the_same_request_with_proxies_set(self):
        plain = self.context(net.status_reply(S.REQUEST_ID))
        self.status(plain)
        with mock.patch.dict(os.environ, PROXIES):
            proxied = self.context(net.status_reply(S.REQUEST_ID))
            self.status(proxied)
        keys = ("host", "timeout", "method", "target", "headers", "body")
        found = [tuple(ctx.network.requests[0][k] for k in keys) for ctx in (plain, proxied)]
        self.assertEqual(found[0], found[1])
        self.assertEqual(found[0][0], "api.higgsfield.ai")


class PhaseTests(WireCase):
    """11.1: connect() failing proves nothing was sent; any later failure leaves it open."""

    def test_a_failed_connect_proves_nothing_was_sent(self):
        errors = (
            ConnectionRefusedError(),
            socket.timeout(),
            OSError("unreachable"),
            socket.gaierror(),
        )
        errors += (http.client.HTTPException("x"), ValueError("x"))
        for error in errors:
            ctx = self.context(net.Phase("connect", error))
            self.assertEqual(
                self.fault(ctx, "S", request_id=S.REQUEST_ID), ("network_error", False, False, None)
            )
            self.assertEqual(ctx.calls[0]["status"], None, error)

    def test_a_tls_failure_at_connect_is_told_apart_from_a_tcp_one(self):
        for error in (ssl.SSLError(1, "handshake"), ssl.SSLCertVerificationError(1, "certificate")):
            ctx = self.context(net.Phase("connect", error))
            self.assertEqual(
                self.fault(ctx, "S", request_id=S.REQUEST_ID), ("tls_failed", False, True, None)
            )

    def test_a_failure_after_connect_leaves_the_outcome_open(self):
        errors = (OSError("reset"), http.client.RemoteDisconnected("gone"), socket.timeout())
        errors += (ssl.SSLError(1, "late"), http.client.IncompleteRead(b""), ValueError("x"))
        for phase in ("request", "getresponse"):
            for error in errors:
                ctx = self.context(net.Phase(phase, error))
                found = self.fault(ctx, "G", route=SIX[0], body=BODY, idempotency=S.IDEMPOTENCY)
                self.assertEqual(found, ("network_error", None, False, None), (phase, error))

    def test_a_failed_read_of_a_success_body_leaves_the_outcome_open(self):
        ctx = self.context(net.Phase("read", OSError("reset")))
        found = self.fault(
            ctx, "G", route=SIX[0], body=BODY, idempotency=S.IDEMPOTENCY, success=(200, 201, 202)
        )
        self.assertEqual(found, ("network_error", None, False, 200))
        self.assertEqual(ctx.calls[0]["status"], 200)

    def test_a_failed_read_of_an_error_body_keeps_what_was_read(self):
        reply = net.FakeResponse(400, b"x" * 100, {"Content-Type": "application/json"}, chunk=10)
        reply.fail_read = OSError("reset")
        ctx = self.context(reply)
        found = self.status(ctx)
        self.assertEqual((found.status, found.body), (400, b"x" * 10))

    def test_the_connection_is_closed_after_every_exchange(self):
        steps = (
            net.status_reply(S.REQUEST_ID),
            net.Phase("connect", OSError()),
            net.Phase("request", OSError()),
        )
        for step in steps + (net.error_reply(500), net.Phase("read", OSError())):
            ctx = self.context(step)
            with contextlib.suppress(self.wire.Fault):
                self.status(ctx)
            self.assertTrue(ctx.network.requests[0].get("closed"), step)

    def test_a_status_that_is_not_an_integer_is_never_a_success(self):
        reply = net.json_reply({})
        reply.status = "200"
        ctx = self.context(reply)
        found = self.status(ctx)
        self.assertEqual((found.status, ctx.calls[0]["status"]), (0, None))


class BodyTests(WireCase):
    """11.1 limits: success bodies at most 1 MiB, error bodies read to 16 KiB for the reflection
    check; on a success status, an encoding other than identity or a bad length is bad_response."""

    def test_a_success_body_up_to_the_cap_is_kept(self):
        body = b"[" + b" " * (self.wire.MAX_RESPONSE - 2) + b"]"
        ctx = self.context(
            net.FakeResponse(200, body, {"Content-Type": "application/json"}, chunk=65536)
        )
        self.assertEqual(len(self.status(ctx).body), self.wire.MAX_RESPONSE)

    def test_a_success_body_over_the_cap_is_bad_response(self):
        body = b" " * (self.wire.MAX_RESPONSE + 1)
        ctx = self.context(net.FakeResponse(200, body, {}, chunk=65536))
        self.assertEqual(
            self.fault(ctx, "S", request_id=S.REQUEST_ID), ("bad_response", True, False, 200)
        )

    def test_a_declared_length_over_the_cap_is_refused_unread(self):
        reply = net.FakeResponse(200, b"{}", {"Content-Length": str(self.wire.MAX_RESPONSE + 1)})
        ctx = self.context(reply)
        self.assertEqual(self.fault(ctx, "S", request_id=S.REQUEST_ID)[0], "bad_response")
        self.assertEqual(reply.reads, 0)

    def test_an_error_body_is_read_up_to_its_cap_for_the_reflection_check(self):
        cap = self.wire.MAX_ERROR_BODY
        body = b"e" * 100000
        reply = net.FakeResponse(400, body, {"Content-Type": "application/json"}, chunk=4096)
        found = self.status(self.context(reply))
        self.assertEqual(found.status, 400)
        self.assertLessEqual(len(found.body), cap + 1)
        self.assertLess(reply.position, len(body), "the rest is never read")
        near = b"e" * 100 + S.FAKE_SECRET.encode("ascii") + b"e" * 50000
        found = self.status(self.context(net.FakeResponse(500, near, {}, chunk=4096)))
        self.assertEqual(found.reflected, "key_secret")
        far = b"e" * (cap + 4096) + S.FAKE_SECRET.encode("ascii")
        found = self.status(self.context(net.FakeResponse(500, far, {}, chunk=4096)))
        self.assertIsNone(found.reflected, "beyond what is read")

    def test_an_encoding_other_than_identity_is_bad_response_on_success(self):
        for value in ("gzip", "deflate", "br", "identity, gzip", "x-gzip"):
            ctx = self.context(net.json_reply({}, headers={"Content-Encoding": value}))
            self.assertEqual(
                self.fault(ctx, "S", request_id=S.REQUEST_ID),
                ("bad_response", True, False, 200),
                value,
            )
        for value in ("identity", " Identity "):
            self.assertEqual(
                self.status(
                    self.context(net.json_reply({}, headers={"Content-Encoding": value}))
                ).status,
                200,
            )

    def test_a_bad_or_repeated_length_is_bad_response_on_success(self):
        for headers in (
            [("Content-Length", "2"), ("Content-Length", "2")],
            {"Content-Length": "abc"},
        ):
            ctx = self.context(net.FakeResponse(200, b"{}", headers))
            self.assertEqual(
                self.fault(ctx, "S", request_id=S.REQUEST_ID)[0], "bad_response", headers
            )
        for value in ("-1", "1e3", "", "0x2", "2 2"):
            ctx = self.context(net.FakeResponse(200, b"{}", {"Content-Length": value}))
            self.assertEqual(
                self.fault(ctx, "S", request_id=S.REQUEST_ID)[0], "bad_response", value
            )
        self.assertEqual(
            self.status(
                self.context(net.FakeResponse(200, b"{}", {"Content-Length": " 2 "}))
            ).status,
            200,
        )

    def test_error_statuses_are_read_whatever_their_headers_say(self):
        cases = (
            (400, {"Content-Encoding": "gzip"}),
            (500, [("Content-Length", "1"), ("Content-Length", "9")]),
        )
        cases += ((404, {"Content-Length": "99999999"}), (503, {"Content-Length": "x"}))
        for status, headers in cases:
            found = self.status(self.context(net.FakeResponse(status, b'{"detail":"x"}', headers)))
            self.assertEqual((found.status, found.body), (status, b'{"detail":"x"}'))

    def test_strict_json_refuses_duplicates_nan_infinity_and_long_integers(self):
        strict = self.model.strict_json
        bad = (b'{"a":1,"a":2}', b'{"a":{"b":1,"b":1}}', b'{"a":NaN}', b'{"a":Infinity}')
        bad += (b'{"a":-Infinity}', b'{"a":1e400}', b'{"a":' + b"1" * 41 + b"}", b"\xff", b"{")
        for raw in bad:
            with self.assertRaises(ValueError):
                strict(raw)
        self.assertEqual(strict(b'{"a":' + b"1" * 40 + b"}"), {"a": int("1" * 40)})
        self.assertEqual(strict('{"usd":"0.035","x":[1.5]}'), {"usd": "0.035", "x": [1.5]})

    def test_strict_json_in_an_estimate_run_is_bad_response(self):
        for raw in (b'{"usd":"0.035","usd":"0.04","credits":"1"}', b'{"usd":NaN,"credits":"1"}'):
            result = self.run_estimate(net.json_reply(raw))
            self.assertError(result, "bad_response", 1)
            self.assertEqual(result[1]["calls"][0]["status"], 200)


class HeaderTests(WireCase):
    """The headers of each route, the key only in Authorization, built in memory per request."""

    def test_the_headers_of_each_route(self):
        ctx = self.context(net.estimate_reply(), net.submit_reply(S.REQUEST_ID))
        ctx.network.steps += [net.status_reply(S.REQUEST_ID), net.json_reply({}, 202)]
        self.exchange(ctx, "E", route=SIX[0], body=BODY)
        self.exchange(ctx, "G", route=SIX[0], body=BODY, idempotency=S.IDEMPOTENCY)
        self.status(ctx)
        self.exchange(ctx, "C", request_id=S.REQUEST_ID, success=(202,))
        found = [entry["headers"] for entry in ctx.network.requests]
        body = dict(BASE, **{"Content-Type": "application/json"})
        expected = [body, dict(body, **{"Idempotency-Key": S.IDEMPOTENCY}), BASE]
        expected.append(dict(BASE, **{"Content-Length": "0"}))
        self.assertEqual(found, expected)

    def test_the_key_travels_only_in_the_authorization_header(self):
        for key in (KEY, (S.OTHER_KEY_ID, S.OTHER_SECRET)):
            ctx = self.context(net.estimate_reply(), key=key)
            self.exchange(ctx, "E", key=key, route=SIX[0], body=BODY)
            entry = ctx.network.requests[0]
            self.assertEqual(entry["headers"]["Authorization"], "Key " + key[0] + ":" + key[1])
            others = [entry["target"], entry["body"].decode("ascii"), entry["host"]]
            others += [v for k, v in entry["headers"].items() if k != "Authorization"]
            for text in others:
                self.assertNotIn(key[0], text)
                self.assertNotIn(key[1], text)
            self.assertNotIn(key[1], repr(ctx.calls))

    def test_a_header_outside_printable_ascii_is_refused_before_connecting(self):
        ctx = self.context(net.status_reply(S.REQUEST_ID))
        for key in (
            ("fake-key-id\r\nX-Injected: 1", S.FAKE_SECRET),
            (S.FAKE_KEY_ID, S.FAKE_SECRET + "\n"),
        ):
            with self.assertRaises(self.wire.RouteRefused):
                self.status(ctx, key=key)
        self.assertEqual((ctx.network.requests, ctx.calls), ([], []))


class CorrelationTests(WireCase):
    """X-Correlation-ID: one value of 1 to 128 of [A-Za-z0-9._:-], else null (4.6, 11.1)."""

    def test_the_correlation_shape(self):
        correlation = self.model.correlation
        for value in ("abc", "A-z0.9_:x", "x" * 128, "req_01HX:abc.def-9"):
            self.assertEqual(correlation([value]), value)
        for value in (
            "x" * 129,
            "",
            "a b",
            "a/b",
            "a\tb",
            "caf" + chr(0xE9),
            "a,b",
            "a;b",
            "a=b",
            "<a>",
        ):
            self.assertIsNone(correlation([value]), ascii(value))

    def test_only_one_correlation_value_is_kept(self):
        for values in ([], ["a", "b"], ["a", "a"], ["a", "b", "c"]):
            self.assertIsNone(self.model.correlation(values), values)

    def test_the_correlation_of_a_reply(self):
        cases = [
            ({"X-Correlation-ID": "corr-1"}, "corr-1"),
            ({"x-correlation-id": "corr.2"}, "corr.2"),
        ]
        cases += [
            ([("X-Correlation-ID", "a"), ("X-Correlation-ID", "b")], None),
            ({"X-Correlation-ID": "a b"}, None),
        ]
        cases += [({}, None)]
        for headers, expected in cases:
            ctx = self.context(net.FakeResponse(200, b"{}", headers))
            self.assertEqual(self.status(ctx).correlation, expected, headers)

    def test_an_error_reply_keeps_its_correlation(self):
        ctx = self.context(net.error_reply(422, correlation="corr-422"))
        found = self.status(ctx)
        self.assertEqual((found.status, found.correlation), (422, "corr-422"))


class EmitTests(S.ScriptTestCase):
    """4.5: the lines would exceed STDOUT_BUDGET, so the result becomes output_too_large (exit 1),
    which keeps receipt and receipt_state when the command has a receipt."""

    def program(self, total, receipt=None):
        """A test-only command whose ok result makes stdout exactly total bytes long."""

        def handler(ctx, options, values):
            ctx.receipt = receipt
            empty = self.rest.ok(ctx, {"blob": ""})
            used = sum(len(line) + 1 for line in ctx.printed) + len(self.rest.dump(empty)) + 1
            return self.rest.ok(ctx, {"blob": "x" * (total - used)})

        return self.rest.Program(
            "hf_rest.py", {"big": ((),)}, {"big": handler}, (), (), ("posix",), None
        )

    def test_the_budget_is_64_kib(self):
        self.assertEqual(self.rest.STDOUT_BUDGET, 65536)
        self.assertEqual(self.rest.ERRORS["output_too_large"][0], 1)

    def test_a_result_that_fits_exactly_is_printed(self):
        code, envelope, _, text = self.run_script("rest", ["big"], program=self.program(65536))
        self.assertEqual((code, envelope["status"], len(text)), (0, "ok", 65536))

    def test_one_byte_more_becomes_output_too_large(self):
        for total in (65537, 70000, 786432):
            code, envelope, _, text = self.run_script("rest", ["big"], program=self.program(total))
            self.assertEqual((code, envelope["error"]["code"]), (1, "output_too_large"), total)
            self.assertEqual(sorted(envelope["error"]), ["code", "message"], "no receipt to keep")
            self.assertLess(len(text), 2000)

    def test_output_too_large_keeps_the_receipt_and_its_state(self):
        program = self.program(70000, ("0123456789abcdef", "submitted"))
        code, envelope, _, _ = self.run_script("rest", ["big"], program=program)
        error = envelope["error"]
        self.assertEqual((code, error["code"]), (1, "output_too_large"))
        self.assertEqual(
            (error["receipt"], error["receipt_state"]), ("0123456789abcdef", "submitted")
        )

    def test_the_budget_counts_the_claimed_line_too(self):
        def handler(ctx, options, values):
            self.rest.claim(ctx, "0123456789abcdef")
            ctx.receipt = ("0123456789abcdef", "dispatching")
            empty = self.rest.ok(ctx, {"blob": ""})
            used = sum(len(line) + 1 for line in ctx.printed[:1]) + len(self.rest.dump(empty)) + 1
            return self.rest.ok(ctx, {"blob": "x" * (65536 - used)})

        program = self.rest.Program(
            "hf_rest.py", {"big": ((),)}, {"big": handler}, (), (), ("posix",), None
        )
        code, envelope, _, text = self.run_script("rest", ["big"], program=program, claimed=True)
        self.assertEqual((code, envelope["error"]["code"]), (1, "output_too_large"))
        self.assertEqual(envelope["error"]["receipt_state"], "dispatching")
        self.assertIn('{"event":"claimed","receipt":"0123456789abcdef"}', text)

    def test_the_calls_entries_of_an_estimate(self):
        result = self.run_estimate(net.estimate_reply("0.035"))
        call = {
            "endpoint": "POST /estimate/recraft/v4.1/text-to-image",
            "status": 200,
            "prompt": "placeholder",
        }
        self.assertEqual(result[1]["calls"], [call])
        result = self.run_estimate(net.error_reply(401), shape={"profile": "kling"})
        endpoint = "POST /estimate/kling-video/v3.0-turbo/text-to-video"
        self.assertEqual(
            result[1]["calls"], [{"endpoint": endpoint, "status": 401, "prompt": "placeholder"}]
        )


if __name__ == "__main__":
    unittest.main()
