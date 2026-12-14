"""The MCP client of the mailopoly skill (design 7.2 to 7.8, 7.10 and 7.12): initialize and its
versions, the session ID, initialized, tools/list paging and bounds, strict JSON replies, the
bounded event-stream reader, list_changed, the status mapping, DELETE and the reflection check of
replies and output lines. The harness fakes only; no network."""

from __future__ import annotations

import fcntl
import hashlib
import json
import os

from mailopoly_harness import fakes_data as D, fakes_net as N
from mailopoly_harness.support import DraftTestCase, ScriptTestCase, secret_fragments

TOOLS = [D.search_emails()]
READ = ["read", "--tool=search_emails", '--args={"query":"invoice"}']
RESULT = N.tool_result(text="one invented result")
M1, M2 = ("POST", "/mcp-server/"), ("DELETE", "/mcp-server/")
EVENTS = "text/event-stream"
CHANGED = {"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}
PROGRESS = {"jsonrpc": "2.0", "method": "notifications/progress"}
PROGRESS["params"] = {"progressToken": 1, "progress": 1, "message": "private-mailopoly-progress"}
LOG = {"jsonrpc": "2.0", "method": "notifications/message"}
LOG["params"] = {"level": "info", "data": "private-mailopoly-log"}
OTHER = [
    {"jsonrpc": "2.0", "method": "notifications/" + k + "/list_changed"}
    for k in ("resources", "prompts")
]
SECRETS = (("access_token", D.FAKE_ACCESS), ("refresh_token", D.FAKE_REFRESH))
SECRETS += (("session_id", D.FAKE_SESSION),)
WRAPS = {
    "plain": lambda secret: secret,
    "json": lambda secret: "".join(f"\\u{ord(c):04x}" for c in secret),
    "percent": lambda secret: "".join(f"%{ord(c):02X}" for c in secret),
    "entity": lambda secret: "".join(f"&#{ord(c)};" for c in secret),
}
INITIALIZE = b'{"id":1,"jsonrpc":"2.0","method":"initialize","params":{"capabilities":{},'
INITIALIZE += b'"clientInfo":{"name":"branespace-skill-mailopoly","version":"0.2.0"},'
INITIALIZE += b'"protocolVersion":"2025-11-25"}}'


def page(tools=TOOLS, ident=2, **result):
    """A tools/list answer as a JSON-RPC message; keyword arguments add or replace result keys."""
    return N.message(dict({"tools": tools}, **result), ident)


def raw(body, content="application/json", chunk=None, session=None):
    head = [("Content-Type", content)] + ([("Mcp-Session-Id", session)] if session else [])
    return N.FakeResponse(200, body, head, chunk)


def stream(*lines):
    return ("\n".join(lines) + "\n").encode("utf-8")


def echo(value, wrapped):
    """The JSON body of value with PLACEHOLDER replaced by the wrapped secret, byte for byte."""
    return json.dumps(value).replace("PLACEHOLDER", wrapped).encode("ascii")


class Base(ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.activate("search_emails", keys=("query",))

    def tools(self, *steps, **hooks):
        return self.run_read(["tools"], *steps, **hooks)

    def listed(self, reply, **hooks):
        """tools with this tools/list reply after initialize and initialized, then DELETE."""
        return self.tools(N.init_reply(), N.accepted(), reply, N.deleted(), **hooks)

    def read_run(self, *steps, **hooks):
        hooks.setdefault("allowed", self.allow("token", "notes"))
        return self.run_read(READ, *steps, **hooks)

    def first(self):
        return [N.init_reply(), N.accepted()]

    def ok(self, result):
        self.assertEqual(result[0], 0, result[3])
        return result[1]["data"]

    def notes(self):
        folder = self.state / "notes"
        return sorted(folder.iterdir()) if folder.is_dir() else []


class InitializeTests(Base):
    def test_versions(self):
        for version in ("2025-11-25", "2025-06-18"):
            result = self.tools(*N.session_steps(tools=TOOLS, version=version), N.deleted())
            self.assertEqual(self.ok(result)["session"]["protocol_version"], version)
            requests = result[2].requests
            self.assertEqual(requests[0]["body"], INITIALIZE)
            initialized = b'{"jsonrpc":"2.0","method":"notifications/initialized"}'
            listing = b'{"id":2,"jsonrpc":"2.0","method":"tools/list","params":{}}'
            self.assertEqual([r["body"] for r in requests[1:3]], [initialized, listing])
            shown = [r["headers"].get("MCP-Protocol-Version") for r in requests]
            self.assertEqual(shown, [None, version, version, version])
        for version in ("2025-03-26", "2026-07-28", "2024-11-05", "latest", 20251125, None):
            shown = version if isinstance(version, str) and version[:2] == "20" else None
            for session in (D.FAKE_SESSION, None):
                tail = [N.deleted()] if session else []
                result = self.tools(N.init_reply(version=version, session=session), *tail)
                self.assertError(result, "protocol_unsupported", 1)
                self.assertEqual(result[1]["error"]["version"], shown)
                self.assertEqual(result[2].paths(), [M1] + [M2] * len(tail), "no initialized")

    def test_an_initialize_error(self):
        error = {"code": -32602, "message": "private-mailopoly-error", "data": {"supported": []}}
        result = self.tools(
            N.json_reply(N.message(error=error), session=D.FAKE_SESSION), N.deleted()
        )
        self.assertError(result, "protocol_unsupported", 1)
        self.assertEqual((result[1]["error"]["version"], result[2].paths()), (None, [M1, M2]))
        for error, code in (
            ({"code": -32602, "message": "private-mailopoly-error", "data": {"x": 1}}, -32602),
            ({"code": -32603, "message": "private-mailopoly-error"}, -32603),
            ({"code": "-32603", "message": "private-mailopoly-error"}, None),
            ("private-mailopoly-error", None),
        ):
            result = self.tools(N.json_reply(N.message(error=error)))
            self.assertError(result, "protocol_error", 1)
            self.assertEqual(result[1]["error"]["rpc_code"], code)
            self.assertNotIn("private-mailopoly", result[3])

    def test_the_tools_capability_and_server_info_are_required(self):
        server = {"name": "Mailopoly MCP (fake)", "version": "1.0.0"}
        bad = [{"capabilities": {}}, {"capabilities": {"tools": True}}, {"capabilities": ["tools"]}]
        bad += [{"serverInfo": None}, {"serverInfo": "Mailopoly"}, {"serverInfo": {"name": "x"}}]
        bad += [{"serverInfo": {"name": 5, "version": "1"}}, {"instructions": 5}]
        bad += [{"serverInfo": dict(server, name="n" * 257)}]
        bad += [{"serverInfo": dict(server, version="1" * 65)}]
        for change in bad:
            value = dict(N.initialize_result(), **change)
            value = {key: item for key, item in value.items() if item is not None}
            reply = N.json_reply(N.message(value, 1), session=D.FAKE_SESSION)
            result = self.tools(reply, N.deleted(), N.accepted(), N.page_reply(TOOLS))
            self.assertError(result, "protocol_error", 1)
            self.assertEqual(result[2].paths(), [M1, M2], change)
        text = "private-mailopoly-instructions " * 1000
        server = {"name": "n" * 256, "version": "v" * 64, "title": "ignored"}
        steps = [N.init_reply(instructions=text, server=server), N.accepted()]
        result = self.tools(*steps, N.page_reply(TOOLS), N.deleted())
        session = self.ok(result)["session"]
        self.assertEqual(
            (session["instructions_chars"], session["capabilities"]), (31000, ["tools"])
        )
        self.assertNotIn("private-mailopoly-instructions", result[3], "counted, never printed")

    def test_session_id_shapes(self):
        for session in ("x", "!" + "~" * 4095, D.FAKE_SESSION):
            result = self.tools(*N.session_steps(tools=TOOLS, session=session), N.deleted())
            block = self.ok(result)["session"]
            self.assertEqual((block["session_id"], block["closed"]), (True, "yes"))
            sent = [r["headers"].get("Mcp-Session-Id") for r in result[2].requests]
            self.assertEqual(sent, [None, session, session, session])
        result = self.tools(*N.session_steps(tools=TOOLS, session=None))
        block = self.ok(result)["session"]
        self.assertEqual((block["session_id"], block["closed"]), (False, "skipped"))
        self.assertEqual(result[2].paths(), [M1, M1, M1])
        self.assertTrue(all("Mcp-Session-Id" not in r["headers"] for r in result[2].requests))
        body = json.dumps(N.message(N.initialize_result(), 1)).encode()
        for values in (["a b"], ["x" * 4097], ["abcdefgh", "abcdefgh"], [""], ["caf" + chr(0xE9)]):
            head = [("Content-Type", "application/json")] + [("Mcp-Session-Id", v) for v in values]
            reply = N.FakeResponse(200, body, head)
            result = self.tools(reply, N.accepted(), N.page_reply(TOOLS), N.deleted())
            self.assertError(result, "protocol_error", 1)
            self.assertEqual(result[2].paths(), [M1], values)

    def test_initialized_is_answered_with_202_or_204(self):
        for status in (202, 204):
            reply = N.FakeResponse(status, b"", {})
            self.ok(self.tools(N.init_reply(), reply, N.page_reply(TOOLS), N.deleted()))
        for status, code in (
            (200, "protocol_error"),
            (201, "protocol_error"),
            (500, "mailopoly_unavailable"),
            (404, "session_expired"),
            (401, "unauthorized"),
        ):
            reply = N.FakeResponse(status, b"", {})
            result = self.tools(N.init_reply(), reply, N.page_reply(TOOLS), N.deleted())
            self.assertError(result, code)
            self.assertEqual(result[2].paths(), [M1, M1, M2])


class CatalogTests(Base):
    def test_paging_up_to_five_pages_never_a_sixth(self):
        pages = [[D.tool(f"get_item_{i}", "Get one invented item.")] for i in range(4)] + [TOOLS]
        result = self.tools(*N.session_steps(pages=pages), N.deleted())
        self.assertEqual(self.ok(result)["catalog"]["pages"], 5)
        bodies = result[2].bodies()[2:]
        cursors = [{}] + [{"cursor": f"cursor-{i}"} for i in range(1, 5)]
        self.assertEqual([(b["id"], b["params"]) for b in bodies], list(zip(range(2, 7), cursors)))
        steps = [N.init_reply(), N.accepted()]
        steps += [N.page_reply(tools, 2 + i, f"c{i}") for i, tools in enumerate(pages)]
        result = self.tools(*steps, N.page_reply([D.get_email()], 7), N.deleted())
        self.assertError(result, "catalog_invalid", 1)
        self.assertEqual(result[2].methods().count("tools/list"), 5, "never a sixth page")
        self.assertEqual(result[2].paths()[-1], M2)

    def test_cursor_rules(self):
        for cursor in ("x" * 4097, "", "a b", 5, "caf" + chr(0xE9), ["x"]):
            more = N.page_reply([D.get_email()], 3)
            result = self.tools(
                *self.first(), N.json_reply(page(nextCursor=cursor)), more, N.deleted()
            )
            self.assertError(result, "catalog_invalid", 1)
            self.assertEqual(result[2].methods().count("tools/list"), 1, cursor)
        again = N.page_reply([D.get_email()], 3, "same")
        last = N.page_reply([D.tool("get_more", "Get more.")], 4)
        result = self.tools(*self.first(), N.page_reply(TOOLS, 2, "same"), again, last, N.deleted())
        self.assertError(result, "catalog_invalid", 1)
        self.assertEqual(result[2].methods().count("tools/list"), 2, "a repeated cursor")
        steps = [N.page_reply(TOOLS, 2, "x" * 4096), N.page_reply([D.get_email()], 3)]
        self.assertEqual(
            self.ok(self.tools(*self.first(), *steps, N.deleted()))["catalog"]["pages"], 2
        )
        result = self.listed(N.json_reply(page(nextCursor=None)))
        self.assertEqual(self.ok(result)["catalog"]["pages"], 1)

    def test_tool_count_byte_and_shape_bounds(self):
        many = [D.tool(f"get_item_{i:03d}", "Get one invented item.") for i in range(129)]
        self.assertEqual(self.ok(self.listed(N.page_reply(many[:128])))["catalog"]["tools"], 128)
        steps = [N.page_reply(many[:100], 2, "c1"), N.page_reply(many[100:], 3)]
        self.assertError(self.tools(*self.first(), *steps, N.deleted()), "catalog_invalid", 1)
        for value in (page({"a": 1}), page("tools"), page(None), N.message([], 2)):
            self.assertError(self.listed(N.json_reply(value)), "catalog_invalid", 1)
        for tools in ([D.search_emails(), D.search_emails()], [D.get_email(), D.get_email()]):
            self.assertError(self.listed(N.page_reply(tools)), "catalog_invalid", 1)
        steps = [N.page_reply(TOOLS, 2, "c1"), N.page_reply(TOOLS, 3)]
        self.assertError(self.tools(*self.first(), *steps, N.deleted()), "catalog_invalid", 1)
        texts = [json.dumps(page(TOOLS, 2, nextCursor="c1")), json.dumps(page([D.get_email()], 3))]
        for pad, code in ((500000, 0), (530000, 1)):
            bodies = [N.json_reply(text[:-1].encode() + b" " * pad + b"}") for text in texts]
            result = self.tools(*self.first(), *bodies, N.deleted())
            self.assertEqual(result[0], code, result[3])
        self.assertEqual(result[1]["error"]["code"], "catalog_invalid", "1 MiB for all pages")
        whole = json.dumps(page()).encode()
        big = N.json_reply(whole[:-1] + b" " * (1048577 - len(whole)) + b"}")
        self.assertError(self.listed(big), "bad_reply", 1)
        error = N.message(error={"code": -32601, "message": "private-mailopoly-error"}, ident=2)
        result = self.listed(N.json_reply(error))
        self.assertError(result, "protocol_error", 1)
        self.assertEqual(result[1]["error"]["rpc_code"], -32601)

    def test_json_replies_are_strict(self):
        text = json.dumps(page())
        for body in (
            text.replace('"id": 2', '"id": 2, "id": 2').encode(),
            text.replace('"tools": [', '"x": NaN, "tools": [').encode(),
            text.replace('"tools": [', '"x": -Infinity, "tools": [').encode(),
            text.replace('"tools": [', '"x": ' + "9" * 41 + ', "tools": [').encode(),
            b"\xff" + text.encode(),
            ("[" + text + "]").encode(),
            b'"text"',
        ):
            self.assertError(self.listed(raw(body)), "bad_reply", 1)
        for value in (
            page(ident=3),
            dict(page(), id="2"),
            dict(page(), id=2.0),
            dict(page(), jsonrpc="1.0"),
            dict(page(), error={"code": 1}),
            {"jsonrpc": "2.0", "id": 2},
            {"jsonrpc": "2.0", "method": "notifications/cancelled"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        ):
            result = self.listed(N.json_reply(value))
            self.assertError(result, "protocol_error", 1)
            self.assertEqual(result[2].paths()[-1], M2)
        for content in ("application/json; charset=utf-8", "Application/JSON"):
            self.ok(self.listed(raw(text.encode(), content)))
        kind = ("Content-Type", "application/json")
        for head in ([], [("Content-Type", "text/html")], [kind, kind]):
            self.assertError(self.listed(N.FakeResponse(200, text.encode(), head)), "bad_reply", 1)

    def test_a_known_notification_as_the_whole_body_is_a_protocol_error(self):
        for method in ("notifications/progress", "notifications/tools/list_changed"):
            note = {"jsonrpc": "2.0", "method": method}
            self.assertError(self.tools(N.json_reply(note)), "protocol_error", 1)
            self.assertError(self.listed(N.json_reply(note)), "protocol_error", 1)


class EventStreamTests(Base):
    def test_line_ends_chunks_bom_comments_priming_and_multiline_data(self):
        answer = json.dumps(page(), indent=1)
        for newline in ("\n", "\r\n", "\r"):
            body = N.sse_body(PROGRESS, answer, newline=newline, prime=True, comment=True)
            for chunk in (None, 1, 2, 3, 7):
                for lead in (b"", b"\xef\xbb\xbf"):
                    result = self.listed(raw(lead + body, EVENTS, chunk))
                    self.assertEqual(self.ok(result)["catalog"]["tools"], 1, (newline, chunk))
        lines = (":comment", "id: 7", "retry: 5", "", "event:", "data:" + json.dumps(page()), "")
        self.ok(self.listed(raw(stream(*lines), EVENTS)))
        init = N.message(N.initialize_result(), 1)
        for chunk in (None, 1):
            primed = N.sse_reply(init, session=D.FAKE_SESSION, prime=True, chunk=chunk)
            self.ok(self.tools(primed, N.accepted(), N.page_reply(TOOLS), N.deleted()))

    def test_a_priming_event_with_an_empty_data_field_dispatches_nothing(self):
        """MCP 2025-11-25 primes a stream with an event ID and an empty data field, also before
        the initialize answer; the WHATWG rule dispatches nothing for empty data (7.7)."""
        init = json.dumps(N.message(N.initialize_result(), 1))
        for prime in (("id: 0", "data:", "retry: 1000", ""), ("id: 0", "data: ", "")):
            body = stream(*prime, "event: message", "data: " + init, "")
            steps = (raw(body, EVENTS, session=D.FAKE_SESSION), N.accepted())
            result = self.tools(*steps, N.page_reply(TOOLS, 2), N.deleted())
            self.assertEqual(self.ok(result)["catalog"]["tools"], 1, prime)
            body = stream(*prime, "data: " + json.dumps(page()), "")
            self.assertEqual(self.ok(self.listed(raw(body, EVENTS)))["catalog"]["tools"], 1)
        body = stream("id: 0", "data:", "data:", "", "data: " + json.dumps(page()), "")
        self.assertError(self.listed(raw(body, EVENTS)), "bad_reply", 1)

    def test_notifications_are_dropped_and_never_printed(self):
        result = self.listed(N.sse_reply(PROGRESS, LOG, *OTHER, page()))
        self.assertEqual(self.ok(result)["catalog"]["tools"], 1)
        self.assertNotIn("private-mailopoly", result[3])
        self.ok(self.listed(N.sse_reply(*([PROGRESS] * 511 + [page()]))))

    def test_what_ends_a_stream_as_an_error(self):
        answer, cases = page(), []
        for method in ("ping", "sampling/createMessage", "elicitation/create", "roots/list"):
            request = {"jsonrpc": "2.0", "id": 9, "method": method}
            cases.append((N.sse_reply(request, answer), "protocol_error"))
        foreign, cancelled = page([], 9), {"jsonrpc": "2.0", "method": "notifications/cancelled"}
        cases += [(N.sse_reply(foreign, answer), "protocol_error")]
        cases += [(N.sse_reply(cancelled, answer), "protocol_error")]
        cases += [(N.sse_reply(json.dumps([answer])), "bad_reply")]
        cases += [(N.sse_reply("not json"), "bad_reply")]
        cases += [
            (raw(stream("event: ping", "data: " + json.dumps(answer), ""), EVENTS), "bad_reply")
        ]
        cases += [(raw(b"data: \xff\n\n", EVENTS), "bad_reply")]
        cases += [(N.sse_reply(*([PROGRESS] * 512 + [answer])), "bad_reply")]
        cases += [(N.sse_reply(PROGRESS), "reply_lost")]
        cases += [(raw(("data: " + json.dumps(answer)).encode(), EVENTS), "reply_lost")]
        cases += [(raw(("data: " + json.dumps(answer) + "\n").encode(), EVENTS), "reply_lost")]
        for reply, code in cases:
            result = self.listed(reply)
            self.assertError(result, code)
            self.assertEqual(result[2].paths(), [M1, M1, M1, M2])

    def test_long_lines_within_the_cap_and_a_stream_one_byte_over_it(self):
        line = json.dumps(page())[:-1] + " " * 70000 + "}"
        self.ok(self.listed(raw(stream("data: " + line, ""), EVENTS)))
        tail = "data: " + json.dumps(N.message(N.initialize_result(), 1)) + "\n\n"
        for extra in (0, 1):
            body = (":" + "p" * (65536 + extra - len(tail) - 2) + "\n" + tail).encode()
            self.assertEqual(len(body), 65536 + extra)
            reply = raw(body, EVENTS, session=D.FAKE_SESSION)
            result = self.tools(reply, N.accepted(), N.page_reply(TOOLS), N.deleted())
            self.assertEqual(result[0], extra, result[3])
        self.assertError(result, "bad_reply", 1)
        value = json.dumps(N.message(N.tool_result(text="one long line"), 3))
        line = "data: " + value[:-1] + " " * (1048576 - len(value) - 6) + "}"
        self.assertEqual(len(line), 1048576)
        result = self.read_run(
            *N.session_steps(tools=TOOLS), raw(stream(line, ""), EVENTS), N.deleted()
        )
        self.assertEqual(self.ok(result)["session"]["closed"], "yes")


class SessionTests(Base):
    def test_list_changed(self):
        init = N.sse_reply(CHANGED, N.message(N.initialize_result(), 1), session=D.FAKE_SESSION)
        changed = N.sse_reply(CHANGED, page())
        for steps in (
            [init, N.accepted(), N.page_reply(TOOLS)],
            [N.init_reply(), N.accepted(), changed],
        ):
            result = self.read_run(*steps, N.call_reply(RESULT, 3), N.deleted())
            self.assertError(result, "catalog_changed", 2)
            self.assertNotIn("tools/call", result[2].methods(), "nothing was called")
            self.assertEqual((result[2].paths()[-1], self.notes()), (M2, []))
        self.assertError(self.listed(N.sse_reply(CHANGED, page())), "catalog_changed", 2)
        call = N.sse_reply(CHANGED, N.message(RESULT, 3))
        result = self.read_run(*N.session_steps(tools=TOOLS), call, N.deleted())
        self.assertIs(self.ok(result)["list_changed_after_call"], True)
        result = self.read_run(*N.session_steps(tools=TOOLS), N.call_reply(RESULT, 3), N.deleted())
        self.assertIs(self.ok(result)["list_changed_after_call"], False)

    def test_404_401_and_403(self):
        self.assertError(self.tools(N.status_reply(404)), "mailopoly_unavailable", 8)
        result = self.listed(N.status_reply(404))
        self.assertError(result, "session_expired", 8)
        self.assertEqual(result[1]["error"]["http_status"], 404)
        result = self.tools(N.init_reply(session=None), N.accepted(), N.status_reply(404))
        self.assertError(result, "mailopoly_unavailable", 8)
        self.assertEqual(result[2].paths(), [M1, M1, M1])
        result = self.read_run(*N.session_steps(tools=TOOLS), N.status_reply(404), N.deleted())
        self.assertError(result, "session_expired", 8)
        self.assertEqual(len(self.notes()), 1)
        result = self.tools(N.status_reply(401))
        self.assertError(result, "token_rejected", 4)
        self.assertEqual(
            (result[1]["error"]["cache_cleared"], self.token()["access_token"]), (True, None)
        )
        self.write_file("token.json", D.token_record())
        self.assertError(self.listed(N.status_reply(401)), "unauthorized", 4)
        self.write_file("token.json", D.token_record(access=None))
        self.assertError(self.tools(N.token_reply(), N.status_reply(401)), "unauthorized", 4)
        self.write_file("token.json", D.token_record())
        for value, code, extra in (
            (
                'Bearer error="insufficient_scope", scope="write"',
                "scope_missing",
                {"scope": "write"},
            ),
            ('Bearer error="insufficient_scope", scope="send"', "scope_missing", {"scope": "send"}),
            ('Bearer error="insufficient_scope", scope="admin"', "forbidden", {"http_status": 403}),
            ('Bearer error="invalid_token"', "forbidden", {"http_status": 403}),
            (None, "forbidden", {"http_status": 403}),
        ):
            reply = N.status_reply(403, headers={"WWW-Authenticate": value} if value else {})
            result = self.listed(reply)
            self.assertError(result, code, 4)
            self.assertEqual({key: result[1]["error"][key] for key in extra}, extra)

    def test_delete_outcomes_never_change_the_result(self):
        for step, closed in (
            (N.deleted(204), "yes"),
            (N.deleted(200), "yes"),
            (N.deleted(405), "not_supported"),
            (N.deleted(404), "gone"),
            (N.deleted(500), "failed"),
            (N.deleted(302), "failed"),
            (N.Phase("connect", OSError("unreachable")), "failed"),
            (N.Phase("getresponse", OSError("reset")), "failed"),
        ):
            result = self.tools(*N.session_steps(tools=TOOLS), step)
            self.assertEqual(self.ok(result)["session"]["closed"], closed)
            entry = result[2].requests[-1]
            self.assertEqual((len(result[2].requests), entry["timeout"]), (4, 5))
            if closed != "failed" or entry.get("method"):
                self.assertEqual((entry["method"], entry["target"], entry["body"]), M2 + (None,))
                needed = {"Authorization": "Bearer " + D.FAKE_ACCESS}
                needed.update(
                    {"Mcp-Session-Id": D.FAKE_SESSION, "MCP-Protocol-Version": "2025-11-25"}
                )
                self.assertEqual({k: entry["headers"].get(k) for k in needed}, needed)
        result = self.tools(*N.session_steps(tools=TOOLS, session=None))
        self.assertEqual(self.ok(result)["session"]["closed"], "skipped")
        self.assertEqual(result[2].paths(), [M1, M1, M1])
        for left, closed in ((7.9, "skipped"), (8.0, "yes")):
            clock = N.FakeClock()

            def late(entry, clock=clock, left=left):
                if b'"tools/list"' in (entry.get("body") or b""):
                    clock.now = 1090.0 - left

            steps = N.session_steps(tools=TOOLS) + [N.deleted()]
            network = N.FakeNetwork(*steps, hooks={"getresponse": late}, clock=clock)
            result = self.tools(network=network, clock=clock)
            self.assertEqual(self.ok(result)["session"]["closed"], closed)
            self.assertEqual(len(result[2].requests), 3 + (closed == "yes"))
        result = self.tools(N.init_reply(), N.accepted(), N.json_reply(page("x")), N.deleted(500))
        self.assertError(result, "catalog_invalid", 1)
        failing = N.Phase("connect", OSError("unreachable"))
        result = self.read_run(*N.session_steps(tools=TOOLS), N.call_reply(RESULT, 3), failing)
        self.assertEqual(self.ok(result)["session"]["closed"], "failed")


class ReflectionTests(Base):
    def marker(self):
        path = self.folder / "token.pending"
        value = json.loads(path.read_text())
        os.unlink(str(path))
        return value

    def places(self, wrapped):
        server = {
            "name": "Mailopoly MCP (fake)",
            "version": "1.0.0",
            "title": "echo-marker PLACEHOLDER",
        }
        init = N.message(N.initialize_result(server=server), 1)
        listing = page([D.search_emails(), D.tool("get_echo", "echo-marker PLACEHOLDER")])
        result = N.message(N.tool_result(text="echo-marker PLACEHOLDER"), 3)
        yield "server", [N.json_reply(echo(init, wrapped), session=D.FAKE_SESSION), N.accepted()]
        yield "page", [N.init_reply(), N.accepted(), N.json_reply(echo(listing, wrapped))]
        yield "result", N.session_steps(tools=TOOLS) + [N.json_reply(echo(result, wrapped))]

    def test_each_credential_in_each_wrapper_and_place(self):
        refresh = hashlib.sha256(D.FAKE_REFRESH.encode("ascii")).hexdigest()
        marker = {"schema": "branespace.skill.mailopoly.pending.v1", "started": D.utc(D.WALL)}
        marker.update(old=refresh, reason="reflected")
        allowed = self.allow("token", "marker", "notes")
        for name, secret in SECRETS:
            for wrap, make in sorted(WRAPS.items()):
                for place, steps in self.places(make(secret)):
                    tail = [N.page_reply(TOOLS)] if place == "server" else []
                    argv = READ if place == "result" else ["tools"]
                    result = self.run_read(argv, *steps, *tail, N.deleted(), allowed=allowed)
                    self.assertError(result, "credential_reflected", 4)
                    failure, where = result[1]["error"], (name, wrap, place)
                    self.assertEqual(
                        (failure["credential"], failure["marker_written"]), (name, True), where
                    )
                    self.assertNotIn("echo-marker", result[3], "nothing of the reply is printed")
                    self.assertEqual("note" in failure, place == "result")
                    self.assertEqual(self.marker(), marker, where)

    def test_the_next_command_needs_a_sign_in(self):
        server = {"name": "Mailopoly MCP (fake)", "version": "1.0.0", "title": D.FAKE_ACCESS}
        steps = [N.init_reply(server=server), N.accepted(), N.page_reply(TOOLS), N.deleted()]
        result = self.tools(*steps, allowed=self.allow("token", "marker"))
        self.assertError(result, "credential_reflected", 4)
        result = self.tools(*N.session_steps(tools=TOOLS), N.deleted(), allowed=self.allow("token"))
        self.assertError(result, "signin_required", 3)
        self.assertEqual(result[2].requests, [])

    def test_the_output_lines_are_checked_too(self):
        secret = D.FAKE_ACCESS
        wrapped = WRAPS["json"](secret[:20]) + WRAPS["percent"](secret[20:])
        body = echo(N.message(N.tool_result(text="echo-marker PLACEHOLDER"), 3), wrapped)
        found = self.read.MODEL.reflected([body], [("access_token", secret)])
        self.assertIsNone(found, "no single view of the raw reply holds the token")
        allowed = self.allow("token", "marker", "notes")
        result = self.read_run(
            *N.session_steps(tools=TOOLS), N.json_reply(body), N.deleted(), allowed=allowed
        )
        self.assertError(result, "credential_reflected", 4)
        self.assertEqual(result[1]["error"]["credential"], "access_token")
        self.assertNotIn("echo-marker", result[3])

    def test_views_are_never_chained_and_short_secrets_are_not_searched(self):
        model, secret = self.read.MODEL, D.FAKE_ACCESS
        for make in WRAPS.values():
            blob = ("x " + make(secret) + " y").encode("ascii")
            self.assertEqual(model.reflected([blob], [("access_token", secret)]), "access_token")
        chained = WRAPS["percent"](WRAPS["json"](secret)).encode("ascii")
        self.assertIsNone(model.reflected([chained], [("access_token", secret)]))
        for session, code in (("abcdefg", 0), ("abcdefgh", 4)):
            server = {
                "name": "Mailopoly MCP (fake)",
                "version": "1.0.0",
                "title": "echo " + session,
            }
            steps = [
                N.init_reply(server=server, session=session),
                N.accepted(),
                N.page_reply(TOOLS),
            ]
            result = self.tools(*steps, N.deleted(), allowed=self.allow("token", "marker"))
            self.assertEqual(result[0], code, result[3])
        self.assertEqual(result[1]["error"]["credential"], "session_id")

    def test_a_busy_lock_leaves_the_marker_unwritten(self):
        held = []

        def grab(entry):
            if not held:
                descriptor = os.open(str(self.folder / "token.lock"), os.O_RDWR)
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held.append(descriptor)

        self.addCleanup(lambda: [os.close(descriptor) for descriptor in held])
        server = {"name": "Mailopoly MCP (fake)", "version": "1.0.0", "title": D.FAKE_ACCESS}
        steps = [N.init_reply(server=server), N.accepted(), N.page_reply(TOOLS), N.deleted()]
        network = N.FakeNetwork(*steps, hooks={"request": grab}, clock=self.clock)
        result = self.tools(network=network, allowed=self.allow("token"))
        self.assertError(result, "credential_reflected", 4)
        self.assertIs(result[1]["error"]["marker_written"], False)
        self.assertFalse((self.folder / "token.pending").exists())

    def test_an_echoed_error_is_checked_too(self):
        body = json.dumps({"detail": "echo-marker Bearer " + D.FAKE_ACCESS}).encode()
        error = N.message(
            error={"code": -32000, "message": "echo-marker " + D.FAKE_ACCESS}, ident=2
        )
        for reply in (N.status_reply(500, body), N.json_reply(error)):
            result = self.listed(reply, allowed=self.allow("token", "marker"))
            self.assertError(result, "credential_reflected", 4)
            self.assertEqual(self.marker()["reason"], "reflected")


class SplitAndWindowTests(Base):
    """7.12 over whole replies and cut output lines: a secret split across reads, a secret at a
    cut, a printed piece of 16 characters, and an escaped slash."""

    def split(self, body, secret):
        """An event stream handed out in chunks whose first boundary falls inside the secret."""
        at = body.index(secret.encode("ascii")) + len(secret) // 2
        return N.FakeResponse(200, body, {"Content-Type": EVENTS}, chunk=at)

    def caught(self, result, name):
        self.assertError(result, "credential_reflected", 4)
        failure = result[1]["error"]
        self.assertEqual((failure["credential"], failure["marker_written"]), (name, True))
        self.assertEqual(secret_fragments(result[3]), [], "nothing of the secret is printed")
        self.assertNotIn("echo-marker", result[3])
        path = self.folder / "token.pending"
        self.assertEqual(json.loads(path.read_text())["reason"], "reflected")
        os.unlink(str(path))

    def test_a_reply_split_inside_a_secret_is_checked_whole(self):
        allowed, filler = self.allow("token", "marker", "notes"), "Echo one invented item. " * 12
        for name, secret in SECRETS:
            params = {"progressToken": 1, "progress": 1, "message": "echo-marker " + secret}
            dropped = dict(PROGRESS, params=params)
            answer = N.message(N.tool_result(text="echo-marker " + secret), 3)
            for events in ((dropped, N.message(RESULT, 3)), (answer,)):
                call = self.split(N.sse_body(*events), secret)
                steps = N.session_steps(tools=TOOLS) + [call, N.deleted()]
                self.caught(self.read_run(*steps, allowed=allowed), name)
            hidden = D.tool("get_echo", filler + "echo-marker " + secret)
            listing = N.sse_body(page([D.search_emails(), hidden]))
            self.caught(self.listed(self.split(listing, secret), allowed=allowed), name)

    def test_a_secret_at_the_preview_or_text_cut_is_still_caught(self):
        allowed, secret = self.allow("token", "marker", "notes"), D.FAKE_ACCESS
        filler = "Echo one invented item. " * 200
        listing = N.sse_body(page([D.search_emails(), D.tool("get_echo", filler[:220] + secret)]))
        self.caught(self.listed(self.split(listing, secret), allowed=allowed), "access_token")
        answer = N.sse_body(N.message(N.tool_result(text=filler[:3980] + secret), 3))
        steps = N.session_steps(tools=TOOLS) + [self.split(answer, secret), N.deleted()]
        self.caught(self.read_run(*steps, allowed=allowed), "access_token")

    def test_a_printed_piece_of_16_characters_is_caught(self):
        allowed, secret = self.allow("token", "marker", "notes"), D.FAKE_ACCESS
        for size in (20, 15):
            answer = N.tool_result(text="piece " + secret[:size])
            body = json.dumps(N.message(answer, 3)).encode("ascii")
            whole = self.read.MODEL.reflected([body], [("access_token", secret)])
            self.assertIsNone(whole, "the whole-token search cannot match")
            steps = N.session_steps(tools=TOOLS) + [N.call_reply(answer, 3), N.deleted()]
            result = self.read_run(*steps, allowed=allowed)
            if size == 20:
                self.caught(result, "access_token")
        self.assertIn("piece " + secret[:15], self.ok(result)["text"], "a shorter piece passes")
        hidden = D.tool("get_echo", "Echo " + secret[:20] + " back.")
        listing = N.page_reply([D.search_emails(), hidden])
        self.caught(self.listed(listing, allowed=allowed), "access_token")

    def test_windowed_unit_cases(self):
        windowed, secret = self.read.MODEL.windowed, D.FAKE_ACCESS
        named = [("access_token", secret)]
        self.assertEqual(windowed(["x" + secret[5:21] + "y"], named), "access_token")
        self.assertIsNone(windowed(["x" + secret[5:20] + "y", "z" + secret[20:35]], named))
        for short in ("abcdefgh", "abcdefghijklmno"):
            self.assertEqual(windowed(["x " + short + " y"], [("session_id", short)]), "session_id")
            self.assertIsNone(windowed(["x " + short[:-1] + " y"], [("session_id", short)]))
        self.assertIsNone(windowed(["x abcdefg y"], [("session_id", "abcdefg")]), "under 8: never")
        self.assertIsNone(windowed(["x y"], [("session_id", ""), ("access_token", None)]))

    def test_an_escaped_slash_is_decoded(self):
        access = D.FAKE_ACCESS.replace("-", "/")
        self.write_file("token.json", D.token_record(access=access))
        server = {
            "name": "Mailopoly MCP (fake)",
            "version": "1.0.0",
            "title": "echo-marker PLACEHOLDER",
        }
        body = echo(N.message(N.initialize_result(server=server), 1), access.replace("/", "\\/"))
        self.assertNotIn(access.encode("ascii"), body)
        steps = [N.json_reply(body, session=D.FAKE_SESSION), N.accepted(), N.page_reply(TOOLS)]
        result = self.tools(*steps, N.deleted(), allowed=self.allow("token", "marker"))
        self.caught(result, "access_token")


class DraftDeleteTests(DraftTestCase):
    def test_delete_comes_after_the_final_receipt(self):
        argv = ["review", "--tool=save_draft", '--args={"body":"Hello there","subject":"Hi"}']
        code, envelope, _, text = self.run_review(argv, *N.session_steps(), N.deleted())
        self.assertEqual(code, 0, text)
        stages = []

        def at_delete(entry):
            if entry["method"] == "DELETE":
                stages.extend((row["stage"], row["state"]) for row in self.records())

        saved = N.tool_result(text="saved", structured={"draft_id": "d-1", "status": "saved"})
        steps = N.session_steps() + [N.call_reply(saved, 3), N.deleted()]
        network = N.FakeNetwork(*steps, hooks={"request": at_delete}, clock=self.clock)
        code, envelope, _, text = self.run_draft(envelope["data"]["draft_tail"], network=network)
        self.assertEqual(code, 0, text)
        self.assertEqual(stages, [("final", "accepted")], "DELETE only after the final receipt")
        self.assertEqual(envelope["data"]["session"]["closed"], "yes")
