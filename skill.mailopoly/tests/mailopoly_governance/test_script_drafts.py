"""mailopoly_draft.py draft: phases L, R and W (11.5), the classification of 11.6, receipts and
their durability (11.7), and the draft argument rules (11.2)."""

from __future__ import annotations

import contextlib
import io
import json
import os
import socket
import stat
from unittest import mock

from mailopoly_governance.test_script_review import (
    ARGS,
    ARGV,
    HASH,
    KEY,
    KEYS,
    NEVER,
    TOKEN,
    TURNS,
    WALL,
    DraftCase,
    flow,
    saved,
    swapped,
    text,
    utc,
)
from mailopoly_harness import fakes_data as D, fakes_net as N

_STRINGIO, MADE = io.StringIO, []
CALL = ["initialize", "notifications/initialized", "tools/list", "tools/call"]
CHANGED = D.save_draft(description="Save one email draft to Mailopoly for the user to review.")


def recorded(*arguments):
    """Stands in for io.StringIO during one run, so that a hook can read stdout so far."""
    made = _STRINGIO(*arguments)
    MADE.append(made)
    return made


class CallResolver(N.FakeResolver):
    """Public answers, but the given answer to the call's own lookup (the fourth)."""

    def __init__(self, answer, at=4):
        super().__init__()
        self.answer, self.at = answer, at

    def __call__(self, host, port, type=None):
        if len(self.asked) + 1 != self.at:
            return super().__call__(host, port, type)
        self.asked.append((host, port, type))
        if isinstance(self.answer, BaseException):
            raise self.answer
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (self.answer, port))]


class Base(DraftCase):
    def states(self):
        return [(row["state"], row["stage"]) for row in self.records()]

    def accept(self, args, reply, **hooks):
        result = self.drafted(self.reviewed(args)["draft_tail"], reply, **hooks)
        self.assertEqual(result[0], 0, result[3])
        return result[1]["data"]

    def extras(self, result):
        return {k: v for k, v in result[1]["error"].items() if k not in ("code", "message")}


class DraftTests(Base):
    def test_an_accepted_draft(self):
        args = dict(ARGS, to=[{"email": "user@example.com", "name": "User One"}])
        review = self.reviewed(args)
        store, read, flushes, seen, claims = self.draft.STORE, self.draft.READ, [], {}, []
        real_flush, real_dump = store.flush, read.dump

        def flush(descriptor):
            info = os.fstat(descriptor)
            flushes.append((stat.S_ISDIR(info.st_mode), info.st_ino))
            real_flush(descriptor)

        def dump(value):
            if isinstance(value, dict) and value.get("event") == "claimed":
                claims.append(self.states())
            return real_dump(value)

        def connect(entry):
            if len(net.requests) != 4:
                return
            paths = list((self.state / "receipts").glob("*.json"))
            ino = paths[0].stat().st_ino if paths else None
            marks = [index for index, item in enumerate(flushes) if item == (False, ino)]
            folder = (True, (self.state / "receipts").stat().st_ino)
            seen.update(call=self.states(), out=MADE[0].getvalue() if MADE else "")
            seen["flushed"] = bool(marks) and folder in flushes[marks[0] + 1 :]

        def request(entry):
            if entry["method"] == "DELETE":
                seen["delete"] = self.states()

        hooks = {"connect": connect, "request": request}
        net = N.FakeNetwork(*flow(saved()), hooks=hooks, clock=self.clock)
        del MADE[:]
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(store, "flush", flush))
            stack.enter_context(mock.patch.object(read, "dump", dump))
            stack.enter_context(mock.patch("io.StringIO", recorded))
            code, envelope, network, out = self.run_draft(review["draft_tail"], network=net)
        self.assertEqual(code, 0, out)
        rid = envelope["data"]["receipt"]
        self.assertEqual(json.loads(out.splitlines()[1]), {"event": "claimed", "receipt": rid})
        self.assertEqual(claims, [[("dispatching", "dispatch")]], "claimed after the receipt")
        self.assertEqual(seen["call"], [("dispatching", "dispatch")], "durable before connect()")
        self.assertIn('{"event":"claimed","receipt":"' + rid + '"}', seen["out"])
        self.assertTrue(seen["flushed"], "the receipt was flushed, then its folder")
        self.assertEqual(seen["delete"], [("accepted", "final")], "DELETE after the final receipt")
        self.assertEqual(
            (network.methods(), network.paths()[-1]), (CALL, ("DELETE", "/mcp-server/"))
        )
        body = {"id": 3, "jsonrpc": "2.0", "method": "tools/call", "params": review["request"]}
        self.assertEqual(network.bodies()[3], body)
        reply = {"source": "structured", "blocks": [], "text_blocks_ignored": 1, "cut": []}
        reply.update(result={"draft_id": "dr_0123456789", "status": "saved"}, redacted=[])
        reply.update(redacted_count=0, mixed_script_paths=[], truncated_lists=[])
        expected = {
            "receipt": rid,
            "state": "accepted",
            "http_status": 200,
            "output_check": "valid",
        }
        expected.update(reply=reply, reply_omitted=None, token=dict(TOKEN, expires_in_seconds=3540))
        expected["session"] = {"protocol_version": "2025-11-25", "closed": "yes"}
        self.assertEqual((envelope["data"], envelope["untrusted"]), (expected, True))
        model, state_key = self.read.MODEL, self.state_key()
        fields = {"schema": "branespace.skill.mailopoly.receipt.v1", "receipt": rid}
        fields.update(created=utc(WALL + 60), updated=utc(WALL + 60), tool="save_draft", hash=HASH)
        fields.update(generation=D.GENERATION, key_id=model.key_id(KEY), review=review["review"])
        fields.update(review_turn=TURNS[0], draft_turn=TURNS[1], arg_keys=sorted(args))
        fields["fingerprint"] = model.fingerprint(state_key, "save_draft", args)
        fields["payload_sha256"] = model.payload_digest(state_key, "save_draft", args)
        fields.update(repeat_of=None, state="accepted", stage="final", http_status=200)
        fields.update(rpc_code=None, tool_error=False, output_check="valid", list_changed=False)
        self.assertEqual(self.records(), [dict(fields, resolution=None)])
        path = self.state / "receipts" / (rid + ".json")
        for value in NEVER:
            self.assertNotIn(value, path.read_text(), "no argument value is stored")
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(self.records("reviews"), [], "the review is consumed")

    def test_the_reply_is_projected_or_omitted(self):
        structured = {"draft_id": "dr_0123456789", "status": "saved, see https://mail.example/d/1"}
        data = self.accept(ARGS, saved(dict(structured, note="password: hunter2")))
        result = {"draft_id": "dr_0123456789", "status": "saved, see [link removed]"}
        self.assertEqual(data["reply"]["result"], dict(result, note="password: [removed]"))
        self.assertEqual(data["reply"]["redacted"], ["/reply/result/status", "/reply/result/note"])
        large = dict({f"k{n:05d}" + "x" * 30: "" for n in range(2000)}, draft_id="dr_1")
        data = self.accept(dict(ARGS, body="Second"), saved(large, "Saved"))
        self.assertEqual(
            (data["state"], data["reply"], data["reply_omitted"]), ("accepted", None, "too_large")
        )
        real = self.draft.STORE.save_receipt

        def late(state, receipt, old=None):
            real(state, receipt, old)
            if old is not None:
                self.clock.now += 95

        slow = {"draft_id": "dr_2", "status": "w " * 5000}
        with mock.patch.object(self.draft.STORE, "save_receipt", late):
            data = self.accept(dict(ARGS, body="Third"), saved(slow, "Saved"))
        self.assertEqual((data["reply"], data["reply_omitted"]), (None, "deadline"))
        self.assertEqual(data["session"]["closed"], "skipped")
        self.assertEqual(self.states(), [("accepted", "final")] * 3)

    def test_a_long_reply_text_is_cut_in_the_printed_reply(self):
        bare = dict(D.save_draft())
        del bare["outputSchema"]
        tools, long = swapped(bare), "Saved draft " * 1000
        tail = self.reviewed(tools=tools)["draft_tail"]
        result = self.drafted(tail, N.call_reply(N.tool_result(long), 3), tools=tools)
        self.assertEqual(result[0], 0, result[3])
        reply = result[1]["data"]["reply"]
        found = (reply["source"], reply["text"], reply["cut"], len(long))
        self.assertEqual(found, ("text", long[:4000], ["/reply/text"], 12000))

    def test_every_doubtful_reply_is_outcome_unknown_and_never_retried(self):
        progress = {"jsonrpc": "2.0", "method": "notifications/progress", "params": {"progress": 1}}
        asks = {"jsonrpc": "2.0", "id": 7, "method": "sampling/createMessage", "params": {}}
        rpc = N.message(None, 3, {"code": -32603, "message": "private-mailopoly-error-text"})
        rows = [
            (lambda: N.call_reply(N.tool_result("Failed", is_error=True), 3), 200, None, True),
            (lambda: N.json_reply(rpc), 200, -32603, None),
        ]
        statuses = (202, 204, 302, 400, 401, 403, 404, 429, 500, 503)
        rows += [(lambda s=s: N.status_reply(s), s, None, None) for s in statuses]
        failures = (
            lambda: N.Phase("request", OSError("send")),
            lambda: N.Phase("getresponse", socket.timeout("slow")),
            lambda: N.sse_reply(N.message(N.tool_result("x"), 3), silent_after=0),
            lambda: N.Phase("read", ConnectionResetError("reset")),
            lambda: N.json_reply(b"{}", headers={"Content-Length": "4194305"}),
            lambda: N.json_reply(b"{not json"),
            lambda: N.sse_reply(progress),
            lambda: N.sse_reply(progress, asks),
            lambda: N.sse_reply(N.message(N.tool_result("x"), 9)),
        )
        rows += [(make, None, None, None) for make in failures]
        for make, status, rpc_code, tool_error in rows:
            self.reset()
            result = self.drafted(self.reviewed()["draft_tail"], make())
            self.assertError(result, "outcome_unknown", 5)
            (receipt,) = self.records()
            extras = {"receipt": receipt["receipt"]}
            if status is not None:
                extras.update(http_status=status, rpc_code=rpc_code, tool_error=tool_error)
            self.assertEqual(self.extras(result), extras)
            found = (receipt["state"], receipt["stage"], receipt["http_status"])
            self.assertEqual(found, ("outcome_unknown", "final", status))
            self.assertEqual((receipt["rpc_code"], receipt["tool_error"]), (rpc_code, tool_error))
            self.assertEqual(result[2].methods().count("tools/call"), 1, "never retried")
            self.assertEqual(len(result[2].requests), 5)

    def test_unverified_and_accepted_results(self):
        listed = {"jsonrpc": "2.0", "method": "notifications/tools/list_changed"}
        bare = dict(D.save_draft())
        del bare["outputSchema"]
        answer = N.message(N.tool_result("Saved", {"draft_id": "dr_1"}), 3)
        rows = (
            (N.call_reply({"content": "not a list"}, 3), None, "accepted_unverified", None, False),
            (saved({"draft_id": 5}), None, "accepted_unverified", "invalid", False),
            (
                N.call_reply(N.tool_result("Saved"), 3),
                None,
                "accepted_unverified",
                "missing",
                False,
            ),
            (N.call_reply(N.tool_result("Saved"), 3), swapped(bare), "accepted", "none", False),
            (N.sse_reply(listed, answer), None, "accepted", "valid", True),
        )
        for reply, tools, state, check, changed in rows:
            self.reset()
            result = self.drafted(self.reviewed(tools=tools)["draft_tail"], reply, tools=tools)
            (receipt,) = self.records()
            if state == "accepted":
                self.assertEqual((result[0], result[1]["data"]["output_check"]), (0, check))
            else:
                self.assertError(result, "accepted_unverified", 5)
                self.assertEqual(self.extras(result), {"receipt": receipt["receipt"]})
            found = (receipt["state"], receipt["output_check"], receipt["tool_error"])
            self.assertEqual(found + (receipt["list_changed"],), (state, check, False, changed))

    def test_not_sent_only_when_nothing_left(self):
        store = self.draft.STORE
        real_take = store.take_review

        def slow_take(state, review):
            self.clock.now += 10
            return real_take(state, review)

        def slow_list(entry):
            if entry["body"] and b'"tools/list"' in entry["body"]:
                self.clock.now += 55

        for steps, hooks in (
            ([N.Phase("connect", OSError("unreachable"))], {}),
            ([], {"resolver": CallResolver("10.0.0.1")}),
            ([], {"resolver": CallResolver(OSError("lookup"))}),
            ([], {"stop": lambda: True}),
            (
                [],
                {"network": N.FakeNetwork(*flow(), hooks={"request": slow_list}, clock=self.clock)},
            ),
        ):
            self.reset()
            tail = self.reviewed()["draft_tail"]
            with mock.patch.object(
                store, "take_review", slow_take if "network" in hooks else real_take
            ):
                result = self.drafted(tail, *steps, **hooks)
            self.assertError(result, "not_sent", 10)
            (receipt,) = self.records()
            self.assertEqual(self.extras(result), {"receipt": receipt["receipt"]})
            self.assertEqual(self.states(), [("not_sent", "final")])
            self.assertIn('"event":"claimed"', result[3])
            self.assertEqual(result[2].methods(), CALL[:3], "no tools/call left")

    def test_a_receipt_that_cannot_be_written_or_finalized(self):
        store = self.draft.STORE
        tail = self.reviewed()["draft_tail"]
        with mock.patch.object(store, "save_receipt", side_effect=OSError("disk full")):
            self.refused(self.drafted(tail), "receipt_not_writable", 3)
        real = store.save_receipt

        def flaky(state, receipt, old=None):
            if old is not None:
                raise OSError("disk full")
            return real(state, receipt, old)

        with mock.patch.object(store, "save_receipt", flaky):
            result = self.drafted(tail, saved())
        self.assertError(result, "receipt_not_finalized", 5)
        self.assertEqual(self.states(), [("dispatching", "dispatch")])
        self.assertEqual(self.extras(result), {"receipt": self.records()[0]["receipt"]})
        result = self.run_draft(tail, allowed=self.allow("state"))
        self.assertError(result, "calls_blocked", 11)
        self.assertEqual(self.states(), [("outcome_unknown", "final")], "settled by the next lock")
        self.assertEqual(self.records()[0]["updated"], utc(WALL + 60))
        self.reset()
        tail = self.reviewed()["draft_tail"]
        with mock.patch.object(self.draft, "classify", side_effect=TypeError("bug")):
            result = self.drafted(tail, saved())
        self.assertError(result, "outcome_unknown", 5)
        self.assertEqual(self.states(), [("outcome_unknown", "final")], "an internal error")
        self.reset()
        tail = self.reviewed()["draft_tail"]
        with contextlib.ExitStack() as stack:
            stack.enter_context(
                mock.patch.object(self.draft, "classify", side_effect=TypeError("bug"))
            )
            stack.enter_context(mock.patch.object(store, "save_receipt", flaky))
            self.assertError(self.drafted(tail, saved()), "receipt_not_finalized", 5)
        self.reset()
        tail = self.reviewed()["draft_tail"]
        with mock.patch.object(store, "take_review", side_effect=OSError("busy disk")):
            result = self.drafted(tail)
        self.assertError(result, "not_sent", 10)
        self.assertEqual((self.states(), result[2].methods()), ([("not_sent", "final")], CALL[:3]))

    def test_a_reflected_credential_keeps_the_class(self):
        failed = N.tool_result("Failed for " + D.FAKE_ACCESS, is_error=True)
        for reply, state in (
            (saved(text_="Saved for " + D.FAKE_ACCESS), "accepted"),
            (N.call_reply(failed, 3), "outcome_unknown"),
        ):
            self.reset()
            tail = self.reviewed()["draft_tail"]
            result = self.drafted(tail, reply, allowed=self.allow("token", "marker", "state"))
            self.assertError(result, "credential_reflected", 4)
            (receipt,) = self.records()
            extras = {"receipt": receipt["receipt"], "receipt_state": state}
            extras.update(credential="access_token", marker_written=True)
            self.assertEqual(self.extras(result), extras)
            self.assertEqual((receipt["state"], receipt["stage"]), (state, "final"))
            marker = self.folder / "token.pending"
            self.assertEqual(json.loads(marker.read_text())["reason"], "reflected")
            os.unlink(str(marker))


class RefusalTests(Base):
    """Every refusal of phases L and R sends no tools/call and writes no receipt."""

    def test_phase_l_refusals(self):
        tail = self.reviewed()["draft_tail"]
        for hooks in (
            {"cwd": str(self.temp)},
            {"script": str(self.turns[0].skill / "mailopoly_draft.py")},
            {"pwd": str(self.temp)},
        ):
            self.refused(self.run_draft(tail, allowed=(), **hooks), "bad_cwd", 2)
        key = (self.folder / "local.key").read_bytes()
        os.unlink(str(self.folder / "local.key"))
        self.refused(self.run_draft(tail, allowed=()), "key_missing", 3)
        self.write_file("local.key", ("d8" * 32 + "\n").encode("ascii"))
        self.refused(self.run_draft(tail, allowed=()), "review_missing", 3)
        self.write_file("local.key", key)
        for index, value in (
            (4, "--args=" + text(dict(ARGS, body="Other"))),
            (2, "--expect=d-" + "0" * 32),
        ):
            self.refused(
                self.run_draft(tail[:index] + [value] + tail[index + 1 :], allowed=()),
                "review_missing",
                3,
            )
        self.refused(self.run_draft(tail, wall=WALL + 900, allowed=()), "review_expired", 3)
        self.activate("save_draft", "read", KEYS)
        self.refused(self.run_draft(tail, allowed=()), "wrong_category", 3)
        self.activate("save_draft", "draft", ("body",))
        result = self.refused(self.run_draft(tail, allowed=()), "bad_arguments", 2)
        self.assertEqual(self.extras(result), {"option": "args", "rule": "key_not_allowed"})
        value = {"schema": "branespace.skill.mailopoly.activations.v1", "tools": {}}
        (self.state / "activations.json").write_text(json.dumps(value))
        self.refused(self.run_draft(tail, allowed=()), "not_activated", 3)
        self.activate("save_draft", "draft", KEYS)
        real = self.draft.STORE.settle

        def slow(state, now):
            self.clock.now += 46
            return real(state, now)

        with mock.patch.object(self.draft.STORE, "settle", slow):
            result = self.refused(self.run_draft(tail, allowed=()), "deadline_exceeded", 8)
        self.assertEqual((result[2].requests, len(self.records("reviews"))), ([], 1))
        self.assertEqual(self.drafted(tail, saved())[0], 0, "the review was kept")

    def test_phase_r_refusals(self):
        tail = self.reviewed()["draft_tail"]
        marker, allowed = self.folder / "token.pending", self.allow("token", "marker")
        self.write_file("token.json", D.token_record(access=None))
        for reply, code, exit_code in (
            (N.oauth_reply(400, "invalid_grant"), "refresh_refused", 4),
            (N.status_reply(503), "refresh_interrupted", 3),
        ):
            result = self.refused(self.run_draft(tail, reply, allowed=allowed), code, exit_code)
            self.assertEqual(result[2].paths(), [("POST", "/mcp/oauth/token")])
            os.unlink(str(marker))
        lookup = N.FakeResolver(OSError("lookup"))
        self.refused(self.run_draft(tail, resolver=lookup, allowed=allowed), "network_error", 8)
        self.assertFalse(marker.exists(), "a refresh that never left keeps no marker")
        self.write_file("token.json", D.token_record())
        lookup = N.FakeResolver(OSError("lookup"))
        result = self.refused(self.run_draft(tail, resolver=lookup, allowed=()), "network_error", 8)
        self.assertEqual(result[2].requests, [])
        self.write_file("token.json", D.token_record(scopes=("read",)))
        self.refused(self.run_draft(tail, allowed=()), "scope_missing", 4)
        self.write_file("token.json", D.token_record())
        for tools, code in (
            (swapped(None), "tool_missing"),
            (swapped(CHANGED), "descriptor_changed"),
        ):
            self.refused(self.drafted(tail, tools=tools, allowed=()), code)
        self.activate("save_draft", "draft", KEYS, tools=swapped(CHANGED))
        self.refused(self.drafted(tail, tools=swapped(CHANGED), allowed=()), "stale", 2)
        self.activate("save_draft", "draft", KEYS)
        real = self.draft.READ.token_step

        def signed_in_again(ctx, routes, on_limit=None):
            self.write_file("token.json", D.token_record(generation=D.OTHER_GENERATION))
            return real(ctx, routes, on_limit)

        with mock.patch.object(self.draft.READ, "token_step", signed_in_again):
            self.refused(self.drafted(tail, allowed=self.allow("token")), "stale", 2)
        self.write_file("token.json", D.token_record())
        changed = tail[:3] + ["--confirm=AAAAAAAAAA"] + tail[4:]
        self.refused(self.drafted(changed, allowed=()), "confirm_mismatch", 2)
        other = self.reviewed(dict(ARGS, body="Another body"))["draft_tail"]
        self.assertEqual(other[2], tail[2], "the same stamp")
        self.refused(
            self.drafted(other[:3] + tail[3:4] + other[4:], allowed=()), "confirm_mismatch", 2
        )

        def late(entry):
            if entry["body"] and b'"tools/list"' in entry["body"]:
                self.clock.now += 61

        net = N.FakeNetwork(*flow(), hooks={"request": late}, clock=self.clock)
        self.refused(self.run_draft(tail, network=net, allowed=()), "deadline_exceeded", 8)
        self.assertEqual(self.drafted(tail, saved())[0], 0, "the review was kept")

    def test_draft_argument_rules(self):
        tail = self.reviewed()["draft_tail"]
        cases = (
            ({"body": "Line one\r\nLine two"}, "characters"),
            ({"body": "Tab\there"}, "characters"),
            ({"body": "No" + chr(0xA0) + "break"}, "characters"),
            ({"body": "Zero" + chr(0x200B) + "width"}, "characters"),
            ({"body": "Turn" + chr(0x202E) + "around"}, "characters"),
            ({"body": "Cafe" + chr(0x301)}, "characters"),
            ({"body": " Leading"}, "characters"),
            ({"body": "Trailing\n"}, "characters"),
            ({"body": "Line \nend"}, "characters"),
            # The review's fenced blocks do not wrap: no run of three spaces or line breaks.
            ({"body": "Three   spaces"}, "characters"),
            ({"body": "Two blank\n\n\nlines"}, "characters"),
            ({"body": "x", "subject": "Wide" + " " * 120 + "gap"}, "characters"),
            ({"body": "P" + chr(0x430) + "yment due"}, "mixed_scripts"),
            ({"b" + chr(0x43E) + "dy": "Key"}, "mixed_scripts"),
            ({"body": "a" * 2000, "subject": "b" * 1001}, "length"),
            ({"body": chr(0x4E2D) * 2044 + "ab"}, "length"),
            ({"body": chr(0xE9) * 3000}, "length"),
            # within 6,144 bytes and 3,000 characters, but its escaped body exceeds 16 KiB
            ({"body": chr(0xE9) * 2700}, "length"),
            ({"body": "x", "to": [[[{"email": "user@example.com"}]]]}, "depth"),
            ({"body": "x", "to": ["user@example.com"] * 21}, "length"),
            ({"body": "x", "count": 2**53}, "range"),
        )
        for args, rule in cases:
            for result in (
                self.run_draft(tail[:4] + ["--args=" + text(args)], allowed=()),
                self.run_review(
                    ["review", "--tool=save_draft", "--args=" + text(args)], allowed=()
                ),
            ):
                self.refused(result, "bad_arguments", 2)
                self.assertEqual(self.extras(result), {"option": "args", "rule": rule}, args)
                self.assertEqual(result[2].requests, [])
        for args in (
            {"body": "One blank line\n\nthen two  spaces", "subject": "Two  spaces"},
            {"body": "a" * 2000, "subject": "b" * 1000},
            {"body": chr(0x4E2D) * 2044 + "a"},
            {"body": chr(0xE9) * 2650},
        ):
            self.assertLessEqual(len(text(args).encode("utf-8")), 6144)
            self.assertEqual(self.accept(args, saved())["state"], "accepted")

    def test_r8_refuses_a_draft_tool_that_sends_while_the_scope_is_requested(self):
        sends = swapped(D.save_draft(description="Save a draft that Mailopoly sends later."))
        self.activate("save_draft", "draft", KEYS, tools=sends)
        tail = self.reviewed(tools=sends)["draft_tail"]
        self.write_file("token.json", D.requested_record())
        result = self.refused(self.drafted(tail, tools=sends, allowed=()), "tool_refused", 3)
        self.assertEqual(result[1]["error"]["reasons"], ["R8:sends"])
        self.assertError(self.run_review(ARGV, *flow(tools=sends), allowed=()), "tool_refused", 3)
        self.write_file("token.json", D.token_record())
        self.assertEqual(self.drafted(tail, saved(), tools=sends)[0], 0, "admitted when granted")
