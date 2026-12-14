"""The transport of the mailopoly skill (design 7.1, 7.9, 7.10 and 7.11): the pinned host and the
route tables, the headers, one connection per request, the public-address rules, the pinned TLS
connection, connect failures, the timeout reset before every read, the call phase, the request
budget, redirects, compression, lengths and Retry-After. The harness fakes only; no network."""

from __future__ import annotations

import ast
import http.client
import io
import json
import socket
import ssl
from unittest import mock

from mailopoly_harness import fakes_data as D, fakes_net as N
from mailopoly_harness.support import SKILL_DIR, ScriptTestCase

HOST = "fastapi.prod.aws.mailopoly.com"
TOOLS = [D.search_emails()]
READ = ["read", "--tool=search_emails", '--args={"query":"invoice"}']
RESULT = N.tool_result(text="one invented result")
DEADLINE = 1090.0  # a FakeClock starts at 1000; a command's deadline is 90 s later
M1, M2, T1 = ("POST", "/mcp-server/"), ("DELETE", "/mcp-server/"), ("POST", "/mcp/oauth/token")
JSON = {"Content-Type": "application/json"}
FIRST = {
    "Authorization": "Bearer " + D.FAKE_ACCESS,
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
    "Accept-Encoding": "identity",
    "User-Agent": "branespace-skill-mailopoly/0.2.0",
}
LATER = dict(FIRST, **{"Mcp-Session-Id": D.FAKE_SESSION, "MCP-Protocol-Version": "2025-11-25"})
# Refused on Python 3.9 and 3.14 alike; is_global alone admits several of them on either.
REFUSED = ("10.0.0.1", "172.16.0.1", "192.168.1.1", "127.0.0.1", "169.254.1.1", "100.64.0.1")
REFUSED += ("100.127.255.254", "192.88.99.1", "224.0.0.1", "239.1.2.3", "240.0.0.1", "0.0.0.0")
REFUSED += ("255.255.255.255", "198.18.0.1", "::1", "::", "fe80::1", "fc00::1", "ff0e::1")
REFUSED += ("2002:808:808::1", "2001::1", "2001:0:4136:e378:8000:63bf:3fff:fdd2")
REFUSED += ("64:ff9b::808:808", "64:ff9b:1::1", "::ffff:8.8.8.8", "4000::1", "::8.8.8.8")
PUBLIC = ("8.8.8.8", "1.1.1.1", "9.9.9.9", "2001:4860:4860::8888")
IMPORTS = {"collections", "contextlib", "http.client", "ipaddress", "re", "socket", "ssl"}
IMPORTS |= {"urllib.parse"}


def jump(clock, needle, left, phase="request"):
    """Hooks that set the clock to `left` seconds before the deadline when the request whose
    body holds needle reaches the phase."""

    def hook(entry):
        if needle in (entry.get("body") or b""):
            clock.now = DEADLINE - left

    return {phase: hook}


class Lookups:
    """Scripted name lookups in turn, the last one repeating: address lists or an exception."""

    def __init__(self, *rounds):
        self.rounds, self.asked = list(rounds), []

    def __call__(self, host, port, type=None):
        self.asked.append((host, port, type))
        answers = self.rounds.pop(0) if len(self.rounds) > 1 else self.rounds[0]
        return N.FakeResolver(answers)(host, port, type)


class Raw:
    """A connected socket for PinnedHTTPS: records its timeouts and whether it was closed."""

    def __init__(self):
        self.timeouts, self.closed = [], False

    def settimeout(self, seconds):
        self.timeouts.append(seconds)

    def close(self):
        self.closed = True


class WireTests(ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.wire = self.read.WIRE
        self.activate("search_emails", keys=("query",))

    def flow(self, *tail, **keywords):
        """initialize, initialized and one catalog page, then the given steps."""
        return N.session_steps(tools=TOOLS, **keywords) + list(tail)

    def read_run(self, *steps, **hooks):
        hooks.setdefault("allowed", self.allow("token", "notes"))
        return self.run_read(READ, *steps, **hooks)

    def timed(self, steps, clock, hooks, argv=READ):
        network = N.FakeNetwork(*steps, hooks=hooks, clock=clock)
        allowed = self.allow("token", "notes")
        return self.run_read(argv, network=network, clock=clock, allowed=allowed)

    def context(self, *steps, program=None, command="read"):
        """A command's context for driving the wire directly."""
        clock = N.FakeClock()
        hooks = {"connection": N.FakeNetwork(*steps, clock=clock), "clock": clock}
        hooks.update(wall=lambda: D.WALL, resolver=N.FakeResolver(), home=str(self.home))
        program = program or self.read.READ_PROGRAM
        return self.read._Context(program, command, io.StringIO(), 60000, hooks)

    def refused(self, code, function, *arguments):
        with self.assertRaises(self.wire.Fault) as caught:
            function(*arguments)
        self.assertEqual((caught.exception.code, caught.exception.sent), (code, False))

    def notes(self):
        folder = self.state / "notes"
        return sorted(folder.iterdir()) if folder.is_dir() else []

    def test_only_the_pinned_host_and_fixed_routes_one_connection_each(self):
        self.write_file("token.json", D.token_record(access=None))
        steps = [N.token_reply()] + self.flow(N.call_reply(RESULT, 3), N.deleted())

        def count(entry):
            entry["sent"] = entry.get("sent", 0) + 1

        network = N.FakeNetwork(*steps, hooks={"request": count}, clock=self.clock)
        code, envelope, network, text = self.read_run(network=network)
        self.assertEqual(code, 0, text)
        self.assertEqual(network.paths(), [T1, M1, M1, M1, M1, M2])
        routes = set(self.wire.ROUTES.values())
        for entry in network.requests:
            self.assertEqual((entry["host"], entry["address"]), (HOST, "8.8.8.8"))
            self.assertEqual((entry["sent"], entry.get("closed")), (1, True), "one request each")
            self.assertIn((entry["method"], entry["target"]), routes)
        self.assertEqual([entry["timeout"] for entry in network.requests], [20, 20, 20, 20, 20, 5])
        self.assertEqual(
            [call["endpoint"] for call in envelope["calls"]],
            ["POST /mcp/oauth/token"] + ["POST /mcp-server/"] * 4 + ["DELETE /mcp-server/"],
        )
        expected = {"M1": M1, "M2": M2, "T1": T1, "T2": T1, "R1": ("POST", "/mcp/oauth/register")}
        expected.update(D1=("GET", "/.well-known/oauth-protected-resource/mcp-server"))
        expected.update(D2=("GET", "/.well-known/oauth-authorization-server"))
        self.assertEqual(self.wire.ROUTES, expected)
        origin = "https://" + HOST
        self.assertEqual(
            (self.wire.HOST, self.wire.ORIGIN, self.wire.ENDPOINT),
            (HOST, origin, origin + "/mcp-server/"),
        )

    def test_a_route_or_a_call_outside_the_scripts_table_never_connects(self):
        wire, read_routes = self.wire, self.read.READ_ROUTES
        self.assertEqual(read_routes, wire.table("M1", "M2", "T1", calls=("read",)))
        self.assertEqual(self.review.ROUTES, wire.table("M1", "M2", "T1"))
        self.assertEqual(self.draft.ROUTES, wire.table("M1", "M2", "T1", calls=("draft",)))
        pairs = ((self.review.ROUTES, "read"), (self.review.ROUTES, "draft"))
        pairs += ((read_routes, "draft"), (self.draft.ROUTES, "read"))
        for routes, category in pairs:
            ctx = self.context(N.call_reply(RESULT, 2))
            session = wire.Session(ctx, routes, D.FAKE_ACCESS, True)
            self.refused("request_refused", session.call, category, "search_emails", {})
            self.assertEqual((ctx.connection.requests, ctx.calls), ([], []))
        for name in ("D1", "D2", "R1", "T2"):
            ctx = self.context(N.json_reply({}))
            self.refused("request_refused", wire.exchange, ctx, read_routes, name, None, {}, 1024)
            self.assertEqual((ctx.connection.requests, ctx.calls), ([], []))
        ctx = self.context(N.json_reply({}))
        self.refused("request_refused", wire.get_json, ctx, read_routes, "D1", 1024)
        self.refused("request_refused", wire._start, ctx, read_routes, "M1", b"x" * 16385, {})
        broken = {"User-Agent": "line\nbreak"}
        self.refused("request_refused", wire._start, ctx, read_routes, "M1", b"{}", broken)
        self.assertEqual((ctx.connection.requests, ctx.calls), ([], []))
        for routes, category in ((read_routes, "read"), (self.draft.ROUTES, "draft")):
            ctx = self.context(N.call_reply(RESULT, 2))
            session = wire.Session(ctx, routes, D.FAKE_ACCESS, True)
            self.assertEqual(session.call(category, "search_emails", {})[0], 200)
            self.assertEqual(ctx.connection.paths(), [M1])

    def test_the_transport_is_http_client_only(self):
        tree = ast.parse((SKILL_DIR / "mailopoly_wire.py").read_text(encoding="ascii"))
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                found.add(node.module)
        self.assertEqual(found, IMPORTS, "no urllib.request, no proxy or redirect handling")

    def test_headers_on_every_request_and_never_a_cookie(self):
        init, listing = N.init_reply(), N.page_reply(TOOLS, 2)
        init.headers["Set-Cookie"] = "sid=fake-cookie-one; Path=/"
        listing.headers["Set-Cookie"] = "other=fake-cookie-two"
        steps = [init, N.accepted(), listing, N.call_reply(RESULT, 3), N.deleted()]
        code, envelope, network, text = self.read_run(*steps)
        self.assertEqual(code, 0, text)
        heads = [entry["headers"] for entry in network.requests]
        self.assertEqual(heads[:4], [FIRST, LATER, LATER, LATER])
        needed = ("Authorization", "Mcp-Session-Id", "MCP-Protocol-Version")
        self.assertEqual({key: heads[4].get(key) for key in needed}, {k: LATER[k] for k in needed})
        for head in heads:
            self.assertNotIn("cookie", {key.lower() for key in head}, "never a cookie")
        for entry in network.requests[:4]:
            value = json.loads(entry["body"])
            text = json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
            self.assertEqual(entry["body"], text.encode("ascii"), "canonical ASCII JSON")
        self.assertIsNone(network.requests[4]["body"])

    def test_every_address_rule(self):
        for text in REFUSED:
            self.assertFalse(self.wire.public(text), text)
        for text in PUBLIC:
            self.assertTrue(self.wire.public(text), text)
        resolve = self.wire.resolve
        distinct = [f"8.8.{i // 100}.{1 + i % 100}" for i in range(33)]
        self.assertEqual(resolve(N.FakeResolver(distinct[:32])), "8.8.0.1")
        self.assertEqual(resolve(N.FakeResolver(["9.9.9.9", "1.1.1.1", "8.8.8.8"])), "1.1.1.1")
        cases = [([], "address_refused"), (distinct, "address_refused")]
        cases += [(["8.8.8.8"] * 33, "address_refused"), (["not-an-address"], "address_refused")]
        cases += [(["8.8.8.8", "1.1.1.1", text], "address_refused") for text in REFUSED]
        cases += [(OSError("lookup"), "network_error"), (UnicodeError("idna"), "network_error")]
        cases += [(socket.gaierror(8, "no such name"), "network_error")]
        for answers, code in cases:
            self.refused(code, resolve, N.FakeResolver(answers))

    def test_a_refused_address_stops_before_any_connection(self):
        rounds = [[text] for text in REFUSED] + [[], ["8.8.8.8"] * 33, ["8.8.8.8", "10.0.0.1"]]
        for answers in rounds:
            result = self.run_read(["tools"], N.init_reply(), resolver=N.FakeResolver(answers))
            self.assertError(result, "address_refused", 8)
            self.assertEqual(result[2].requests, [], answers)
            self.assertEqual(
                result[1]["calls"], [{"endpoint": "POST /mcp-server/", "status": None}]
            )
        result = self.run_read(["tools"], N.init_reply(), resolver=N.FakeResolver(OSError("dns")))
        self.assertError(result, "network_error", 8)
        self.assertEqual(result[2].requests, [])
        resolver = N.FakeResolver(["9.9.9.9", "1.1.1.1", "8.8.8.8"])
        steps = self.flow(N.call_reply(RESULT, 3), N.deleted())
        code, envelope, network, text = self.read_run(*steps, resolver=resolver)
        self.assertEqual(code, 0, text)
        self.assertEqual([entry["address"] for entry in network.requests], ["1.1.1.1"] * 5)
        self.assertEqual(resolver.asked, [(HOST, 443, socket.SOCK_STREAM)] * 5)

    def test_the_pinned_tls_connection(self):
        link = self.wire.PinnedHTTPS(HOST, 20, address="8.8.4.4")
        self.assertIsInstance(link, http.client.HTTPSConnection)
        self.assertEqual((link.host, link.port, link.timeout, link.sock), (HOST, 443, 20, None))
        context = link._context
        self.assertEqual(context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertEqual((context.check_hostname, context.verify_mode), (True, ssl.CERT_REQUIRED))
        weak = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        weak.minimum_version = ssl.TLSVersion.MINIMUM_SUPPORTED
        with mock.patch.object(ssl, "create_default_context", return_value=weak):
            pinned = self.wire.PinnedHTTPS(HOST, 5, address="8.8.4.4")
        self.assertEqual(pinned._context.minimum_version, ssl.TLSVersion.TLSv1_2)
        raw, opened, wrapped = Raw(), [], []

        def create(address, timeout=None):
            opened.append((address, timeout))
            return raw

        def wrap(sock, server_hostname=None):
            wrapped.append((sock, server_hostname))
            return sock

        patch = mock.patch.object
        with patch(socket, "create_connection", create), patch(context, "wrap_socket", wrap):
            link.connect()
        self.assertEqual(opened, [(("8.8.4.4", 443), 20)], "the checked address, never the name")
        self.assertEqual((wrapped, link.sock), ([(raw, HOST)], raw), "TLS verifies the name")
        link.settimeout(7.5)
        link.settimeout(-1)
        self.assertEqual(raw.timeouts, [7.5, 0.001])

        def reject(sock, server_hostname=None):
            raise ssl.SSLCertVerificationError("bad certificate")

        failed = self.wire.PinnedHTTPS(HOST, 20, address="8.8.4.4")
        tls = failed._context
        with patch(socket, "create_connection", create), patch(tls, "wrap_socket", reject):
            self.assertRaises(ssl.SSLError, failed.connect)
        self.assertTrue(raw.closed)

    def test_the_default_connection_is_the_pinned_one(self):
        raw, opened = Raw(), []

        def create(address, timeout=None):
            opened.append((address, timeout))
            return raw

        def accept(context, sock, server_hostname=None):
            return sock

        def reject(context, sock, server_hostname=None):
            raise ssl.SSLCertVerificationError("bad certificate")

        for wrap, code in ((accept, None), (reject, "tls_failed")):
            ctx = self.context()
            ctx.connection, ctx.resolver = None, N.FakeResolver(["9.9.9.9", "1.1.1.1"])
            opening = mock.patch.object(socket, "create_connection", create)
            with opening, mock.patch.object(ssl.SSLContext, "wrap_socket", wrap):
                if code is None:
                    link = self.wire._start(ctx, self.read.READ_ROUTES, "M1", b"{}", {})[0]
                    self.assertIsInstance(link, self.wire.PinnedHTTPS)
                else:
                    start = self.wire._start
                    self.refused(code, start, ctx, self.read.READ_ROUTES, "M1", b"{}", {})
        self.assertEqual(opened, [(("1.1.1.1", 443), 20)] * 2)
        ctx = self.context()
        ctx.connection = None
        with mock.patch.object(socket, "create_connection", side_effect=OSError("unreachable")):
            start = self.wire._start
            self.refused("network_error", start, ctx, self.read.READ_ROUTES, "M1", b"{}", {})

    def test_connect_failures_prove_that_nothing_was_sent(self):
        errors = [(OSError("unreachable"), "network_error")]
        errors += [(http.client.HTTPException("x"), "network_error")]
        errors += [(ssl.SSLCertVerificationError("bad"), "tls_failed")]
        errors += [(ssl.SSLError("x"), "tls_failed")]
        for error, code in errors:
            result = self.run_read(["tools"], N.Phase("connect", error), *self.flow(N.deleted()))
            self.assertError(result, code, 8)
            self.assertEqual(
                result[1]["calls"], [{"endpoint": "POST /mcp-server/", "status": None}]
            )
            self.assertEqual([entry["phase"] for entry in result[2].requests], ["connect"])
            result = self.read_run(*self.flow(N.Phase("connect", error), N.deleted()))
            self.assertError(result, code, 8)
            self.assertEqual(result[2].paths(), [M1, M1, M1, (None, None), M2])
            self.assertNotIn("note", result[1]["error"], "nothing was sent: no note")
            self.assertEqual(self.notes(), [])
        lookups = Lookups(["8.8.8.8"], ["8.8.8.8"], ["8.8.8.8"], ["10.0.0.1"], ["8.8.8.8"])
        result = self.read_run(*self.flow(N.deleted()), resolver=lookups)
        self.assertError(result, "address_refused", 8)
        self.assertEqual((result[2].paths(), self.notes()), ([M1, M1, M1, M2], []))
        self.assertNotIn("note", result[1]["error"])

    def test_failures_after_connect_are_never_retried(self):
        for phase, error in (
            ("request", OSError("reset")),
            ("getresponse", socket.timeout("slow")),
            ("read", OSError("cut")),
        ):
            result = self.run_read(["tools"], N.Phase(phase, error), *self.flow(N.deleted()))
            self.assertError(result, "network_error", 8)
            self.assertEqual(len(result[2].requests), 1, "one attempt only")
            result = self.read_run(*self.flow(N.Phase(phase, error), N.deleted()))
            self.assertError(result, "reply_lost", 8)
            self.assertEqual(result[2].paths()[-1], M2)
            self.assertIn(result[1]["error"]["note"], [path.name[17:33] for path in self.notes()])
        self.assertEqual(len(self.notes()), 3)

    def test_a_silent_call_stops_after_60_seconds(self):
        call = N.FakeResponse(200, b'{"jsonrpc"', JSON, silent_after=4)
        result = self.read_run(*self.flow(call, N.deleted()))
        self.assertError(result, "reply_lost", 8)
        self.assertEqual(self.clock.now, 1060.0)
        self.assertEqual(result[2].requests[3]["timeouts"], [60.0] * 4)
        self.assertEqual((len(self.notes()), result[2].paths()[-1]), (1, M2))

    def test_a_trickling_call_stops_at_the_end_of_its_phase(self):
        body = b'{"jsonrpc": "2.0", "id": 3, "result": ' + b" " * 300 + b"{}}"
        for start, stop in ((1000.0, 1060.0), (1030.0, 1080.0)):
            clock = N.FakeClock()
            call = N.FakeResponse(200, body, JSON, chunk=1, pace=5.0)
            hooks = jump(clock, b'"tools/list"', DEADLINE - start)
            result = self.timed(self.flow(call, N.deleted()), clock, hooks)
            self.assertError(result, "reply_lost", 8)
            self.assertEqual(clock.now, stop, "the earlier of 60 s and 10 s before the deadline")
            span = stop - start
            reads = [span - 5.0 * index for index in range(int(span // 5))]
            self.assertEqual(result[2].requests[3]["timeouts"], [span, span] + reads)
            self.assertEqual(result[2].paths()[-1], M2)

    def test_setup_reads_reset_the_timeout_and_stop_at_the_deadline(self):
        clock = N.FakeClock()
        body = json.dumps(N.message({"tools": TOOLS}, 2)).encode()
        listing = N.FakeResponse(200, body, JSON, chunk=2, pace=4.0)
        steps = [N.init_reply(), N.accepted(), listing, N.deleted()]
        result = self.timed(steps, clock, jump(clock, b'"tools/list"', 18.0), ["tools"])
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(result[2].requests[2]["timeouts"], [20, 18.0, 18.0, 14.0, 10.0, 6.0, 2.0])
        self.assertEqual(result[2].paths(), [M1, M1, M1], "no DELETE with less than 8 s left")

    def test_no_request_below_15_seconds_and_no_call_below_30(self):
        clock = N.FakeClock()
        steps = [N.init_reply(), N.accepted(), N.deleted()]
        hooks = jump(clock, b"notifications/initialized", 14.9)
        result = self.timed(steps, clock, hooks, ["tools"])
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(result[2].paths(), [M1, M1, M2])
        rpcs = [call.get("rpc") for call in result[1]["calls"]]
        self.assertEqual(rpcs, ["initialize", "notifications/initialized", None])
        clock = N.FakeClock()
        hooks = jump(clock, b"notifications/initialized", 15.0)
        result = self.timed(self.flow(N.deleted()), clock, hooks, ["tools"])
        self.assertEqual((result[0], result[2].requests[2]["timeout"]), (0, 15.0), result[3])
        clock = N.FakeClock()
        result = self.timed(self.flow(N.deleted()), clock, jump(clock, b'"tools/list"', 29.9))
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual((result[2].paths(), self.notes()), ([M1, M1, M1, M2], []))
        self.assertNotIn("tools/call", result[2].methods())
        clock = N.FakeClock()
        steps = self.flow(N.call_reply(RESULT, 3), N.deleted())
        result = self.timed(steps, clock, jump(clock, b'"tools/list"', 30.0))
        self.assertEqual(result[0], 0, result[3])
        self.assertEqual(result[2].requests[3]["timeouts"][:2], [20.0, 20.0])

    def test_the_request_budget(self):
        wire, form, head = self.wire, b"grant_type=refresh_token", {"User-Agent": "x"}
        programs = ((self.read.READ_PROGRAM, "read", 10), (self.read.READ_PROGRAM, "tools", 10))
        programs += ((self.review.PROGRAM, "review", 10), (self.review.PROGRAM, "reconcile", 8))
        programs += ((self.draft.PROGRAM, "draft", 10), (self.read.READ_PROGRAM, "sign-in", 12))
        for program, command, limit in programs:
            steps = [N.json_reply({}) for _ in range(limit + 1)]
            ctx, routes = self.context(*steps, program=program, command=command), wire.table("T1")
            for _ in range(limit):
                self.assertEqual(wire.exchange(ctx, routes, "T1", form, head, 1024).status, 200)
            self.refused("request_refused", wire.exchange, ctx, routes, "T1", form, head, 1024)
            self.assertEqual((len(ctx.connection.requests), len(ctx.calls)), (limit, limit))
        ctx = self.context(N.deleted(), program=self.review.PROGRAM, command="reconcile")
        session = wire.Session(ctx, self.review.ROUTES, D.FAKE_ACCESS, True)
        session.session_id, ctx.calls[:] = D.FAKE_SESSION, [{}] * 8
        self.assertEqual((session.delete(), ctx.connection.requests), ("skipped", []))
        self.write_file("token.json", D.token_record(access=None))
        pages = [[D.tool(f"get_item_{i}", "Get one invented item.")] for i in range(4)] + [TOOLS]
        steps = [N.token_reply()] + N.session_steps(pages=pages)
        code, envelope, network, text = self.read_run(*steps, N.call_reply(RESULT, 7), N.deleted())
        self.assertEqual(code, 0, text)
        self.assertEqual(
            (len(network.requests), envelope["data"]["session"]["closed"]), (10, "yes")
        )

    def test_redirects_compression_and_lengths_are_refused(self):
        for status in (301, 302, 303, 307, 308):
            reply = N.status_reply(status, headers={"Location": N.ENDPOINT})
            result = self.run_read(["tools"], reply, *self.flow(N.deleted()))
            self.assertError(result, "mailopoly_unavailable", 8)
            self.assertEqual(
                (result[1]["error"]["http_status"], len(result[2].requests)), (status, 1)
            )
        reply = N.status_reply(307, headers={"Location": N.ENDPOINT})
        result = self.read_run(*self.flow(reply, N.call_reply(RESULT, 3), N.deleted()))
        self.assertError(result, "mailopoly_unavailable", 8)
        self.assertEqual((result[2].paths(), len(self.notes())), ([M1] * 4 + [M2], 1))
        body = json.dumps(N.message(N.initialize_result(), 1)).encode()
        size, kind = str(len(body)), ("Content-Type", "application/json")
        for headers in (
            [("Content-Encoding", "gzip")],
            [("Content-Encoding", "identity, gzip")],
            [("Content-Length", size), ("Content-Length", size)],
            [("Content-Length", "65537")],
            [("Content-Length", "1e3")],
        ):
            reply = N.FakeResponse(200, body, [kind, ("Mcp-Session-Id", D.FAKE_SESSION)] + headers)
            result = self.run_read(["tools"], reply, *self.flow(N.deleted())[1:])
            self.assertError(result, "bad_reply", 1)
            self.assertEqual(len(result[2].requests), 1, headers)
        for headers in ([("Content-Encoding", "identity")], [("Content-Length", size)]):
            reply = N.FakeResponse(200, body, [kind, ("Mcp-Session-Id", D.FAKE_SESSION)] + headers)
            self.assertEqual(self.run_read(["tools"], reply, *self.flow(N.deleted())[1:])[0], 0)

    def test_retry_after_forms(self):
        cases = [("30", 30), ("1", 1), ("86400", 86400), ("0", None), ("86401", None)]
        cases += [("-5", None), ("soon", None), ("Mon, 21 Sep 2026 14:15:20 GMT", 120)]
        cases += [("2026-09-21T14:14:20Z", 60), ("Sun, 20 Sep 2026 14:15:20 GMT", None)]
        cases += [("Wed, 21 Oct 2026 14:13:21 GMT", None), ("2026-09-21T14:13:20Z", None)]
        for value, seconds in cases + [(None, None), ("two", None)]:
            headers = [("Retry-After", value)] if value else []
            headers = [("Retry-After", "5"), ("Retry-After", "6")] if value == "two" else headers
            result = self.run_read(["tools"], N.status_reply(429, headers=headers), *self.flow())
            self.assertError(result, "rate_limited", 7)
            failure = result[1]["error"]
            self.assertEqual(failure.get("retry_after_seconds"), seconds, value)
            self.assertEqual((failure["http_status"], len(result[2].requests)), (429, 1))
        limited = N.status_reply(429, headers={"Retry-After": "9"})
        result = self.read_run(*self.flow(limited, N.deleted()))
        self.assertError(result, "rate_limited", 7)
        self.assertEqual(result[1]["error"]["retry_after_seconds"], 9)
        model, headers = self.read.MODEL, {"retry-after": ["Mon, 21 Sep 2026 14:15:20 GMT"]}
        for error in (TypeError, ValueError, IndexError, OverflowError):

            def broken(value, error=error):
                raise error("cannot parse")  # Python 3.9 raises TypeError here

            self.assertIsNone(model.retry_after(headers, D.WALL, broken), error)
        self.assertEqual(model.retry_after(headers, D.WALL), 120)
        self.assertIsNone(model.retry_after(headers, D.WALL, lambda value: "not a datetime"))
