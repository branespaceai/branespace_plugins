"""mailopoly_review.py review, receipts and reconcile, and mailopoly_draft.py resolve (11.3,
11.9), with the receipt, note and draft helpers that the draft and guard tests share."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import shutil
import stat
import time

from mailopoly_harness import fakes_data as D, fakes_net as N
from mailopoly_harness.support import DraftTestCase, ScriptTestCase, load, tree_state, write_json

KEY, WALL, TURNS = bytes.fromhex(D.FAKE_KEY), D.WALL, D.TURNS
KEYS = ("body", "subject", "to", "reply_to_email_id")
HASH = load("read").ADMIT.tool_hash(D.save_draft())
ARGS = {"body": "Quarterly figures attached", "subject": "Figures"}
NEVER = ("Quarterly", "Figures", "user@example.com", "User One")
RECEIPT_ROW = ("receipt", "tool", "state", "resolution", "created", "updated", "http_status")
RECEIPT_ROW += ("rpc_code", "tool_error", "output_check")
NOTE_ROW = ("note", "created", "tool", "code", "http_status")
REVIEW_DATA = sorted(
    ["tool", "hash", "request", "display", "text_checks", "expect", "confirm", "review"]
    + ["expires_in_seconds", "draft_tail", "drafts_today", "daily_cap", "disclosure", "token"]
    + ["repeat_of"]
)
TOKEN = {"scopes": ["read", "write"], "scope_source": "granted", "refreshed": False}
TOKEN.update(rotated=None, expires_in_seconds=3600)
DISCLOSURE = (
    "This saves one draft through Mailopoly's own tool; this skill never sends it. Mailopoly"
    " stores the draft and processes it with its AI providers. Mailopoly decides where the draft"
    " appears, in Mailopoly or in the mailbox's own Drafts folder, and whether a reply draft gets"
    " recipients or quoted text from the original message. Check the draft in Mailopoly and send"
    " it yourself if you want to. The check before the draft is not a lock: Mailopoly's tool can"
    " change in between."
)
HOW_TO_CHECK = (
    "This skill makes no tool call while a draft is unresolved, so it cannot look for the draft"
    " itself. In Mailopoly, and in the mailbox's own Drafts folder, look for a draft saved around"
    " the receipt's created time (UTC). Then the user runs resolve in their own terminal with"
    " saved or not_saved. A draft that is there does not show who saved it, and one that is"
    " missing may still appear later."
)
READ_NOTE = (
    "A read may have run in Mailopoly without its result reaching the Agent. Reads are never"
    " blocked or resolved; if it matters, look in Mailopoly for an effect the tool may have had."
)


def utc(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def text(value):
    """--args as the review prints it in draft_tail: compact, sorted, every glyph kept."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def flow(*steps, tools=None):
    """initialize, initialized and one catalog page, then the given steps, then DELETE."""
    return N.session_steps(tools) + list(steps) + [N.deleted()]


def saved(structured=None, text_=None):
    """The tools/call reply of a saved draft."""
    structured = (
        {"draft_id": "dr_0123456789", "status": "saved"} if structured is None else structured
    )
    return N.call_reply(N.tool_result(text_ or json.dumps(structured), structured), 3)


def swapped(tool):
    """The invented catalog with save_draft replaced by tool (or removed when None)."""
    found = [tool if item["name"] == "save_draft" else item for item in D.catalog()]
    return [item for item in found if item is not None]


def put_receipt(test, **fields):
    """A receipt file as mailopoly_draft.py writes it, with the given fields changed."""
    store = test.read.STORE
    value = dict.fromkeys(store.RECEIPT_KEYS)
    value.update(schema=store.SCHEMA + "receipt.v1", receipt=os.urandom(8).hex(), created=utc(WALL))
    value.update(tool="save_draft", hash=HASH, generation=D.GENERATION, review="0" * 16)
    value.update(key_id=test.read.MODEL.key_id(KEY), review_turn=TURNS[0], draft_turn=TURNS[1])
    value.update(fingerprint="f" * 64, payload_sha256="e" * 64, arg_keys=["body"], state="accepted")
    value.update(stage="final", http_status=200, tool_error=False, output_check="valid")
    value.update(list_changed=False)
    value.update(fields)
    value["updated"] = fields.get("updated", value["created"])
    state = test.make_state()
    if not (state / "state.key").exists():
        write_json(state / "state.key", (os.urandom(32).hex() + "\n").encode("ascii"))
    path = state / "receipts" / (value["receipt"] + ".json")
    write_json(path, (json.dumps(value, sort_keys=True, indent=1) + "\n").encode("ascii"))
    return value


def put_note(test, created=WALL, code="reply_lost", tool="search_emails"):
    """A note of an uncertain read, as mailopoly_read.py writes it."""
    folder = test.make_state() / "notes"
    folder.mkdir(mode=0o700, exist_ok=True)
    value = {"schema": "branespace.skill.mailopoly.note.v1", "note": os.urandom(8).hex()}
    value.update(created=utc(created), tool=tool, code=code, http_status=None)
    value["hash"] = test.read.ADMIT.tool_hash(D.search_emails())
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(created))
    write_json(folder / (stamp + "-" + value["note"] + ".json"), value)
    return value


class DraftCase(DraftTestCase):
    """save_draft activated as a draft tool; helpers for reviews, drafts and resolve. token.lock
    exists from the start, so that a run allowed no change proves that nothing was written."""

    def setUp(self):
        super().setUp()
        write_json(self.folder / "token.lock", b"")

    def reviewed(self, args=ARGS, turn=0, wall=WALL, tools=None, **hooks):
        argv = ["review", "--tool=save_draft", "--args=" + text(args)]
        result = self.run_review(argv, *flow(tools=tools), turn=turn, wall=wall, **hooks)
        self.assertEqual(result[0], 0, result[3])
        return result[1]["data"]

    def drafted(self, tail, *steps, tools=None, **hooks):
        return self.run_draft(tail, *flow(*steps, tools=tools), **hooks)

    def refused(self, result, code, exit_code=None, known=()):
        """An error that sent no tools/call, made no new receipt and printed no claim."""
        self.assertError(result, code, exit_code)
        self.assertNotIn("tools/call", result[2].methods())
        self.assertEqual(sorted(r["receipt"] for r in self.records()), sorted(known))
        self.assertNotIn('"event":"claimed"', result[3])
        return result

    def reset(self):
        """A new state folder holding only the activation."""
        shutil.rmtree(str(self.state))
        self.activate("save_draft", "draft", KEYS)

    def resolve(self, ident, answers, terminal=True, **hooks):
        said, typed = [], list(answers)
        hooks.update(say=said.append, ask=lambda prompt: typed.pop(0), terminal=lambda: terminal)
        argv = ["resolve", "--receipt=" + ident]
        return self.run_script("draft", argv, allowed=self.allow("state"), **hooks), said


ARGV = ["review", "--tool=save_draft", "--args=" + text(ARGS)]


class ReviewTests(DraftCase):
    def test_a_review_prints_the_exact_request_and_records_it(self):
        args = dict(ARGS, to=[{"email": "user@example.com", "name": "User One"}])
        args["reply_to_email_id"] = None
        code, envelope, network, out = self.run_review(
            ["review", "--tool=save_draft", "--args=" + text(args)], *flow()
        )
        self.assertEqual(code, 0, out)
        self.assertEqual(
            network.methods(), ["initialize", "notifications/initialized", "tools/list"]
        )
        self.assertEqual(network.paths()[-1], ("DELETE", "/mcp-server/"))
        data, model = envelope["data"], self.read.MODEL
        self.assertEqual(sorted(data), REVIEW_DATA)
        expect = model.stamp(KEY, D.GENERATION, "save_draft", HASH)
        confirm = model.confirm_code(KEY, D.GENERATION, "save_draft", HASH, args, expect)
        self.assertEqual(
            (data["tool"], data["hash"], data["expect"], data["confirm"]),
            ("save_draft", HASH, expect, confirm),
        )
        self.assertRegex(expect, "^d-[0-9a-f]{32}$")
        self.assertRegex(confirm, "^[A-Z2-7]{10}$")
        self.assertEqual(data["request"], {"name": "save_draft", "arguments": args})
        recipients = '[{"email":"user@example.com","name":"User One"}]'
        self.assertEqual(
            data["display"],
            [
                {"key": "body", "kind": "text", "value": ARGS["body"]},
                {"key": "reply_to_email_id", "kind": "json", "value": "null"},
                {"key": "subject", "kind": "text", "value": ARGS["subject"]},
                {"key": "to", "kind": "json", "value": recipients},
            ],
        )
        tail = ["draft", "--tool=save_draft", "--expect=" + expect, "--confirm=" + confirm]
        self.assertEqual(data["draft_tail"], tail + ["--args=" + text(args)])
        self.assertEqual(
            (data["text_checks"], data["expires_in_seconds"], data["drafts_today"]), ({}, 900, 0)
        )
        self.assertEqual(
            (data["daily_cap"], data["disclosure"], data["token"]), (20, DISCLOSURE, TOKEN)
        )
        self.assertFalse(envelope["untrusted"])
        (record,) = self.records("reviews")
        expected = {"schema": "branespace.skill.mailopoly.review.v1", "review": data["review"]}
        expected.update(
            created=utc(WALL), expires=utc(WALL + 900), turn=TURNS[0], tool="save_draft"
        )
        expected.update(hash=HASH, generation=D.GENERATION, key_id=model.key_id(KEY))
        expected["payload_sha256"] = model.payload_digest(self.state_key(), "save_draft", args)
        expected.update(expect=expect, confirm_sha256=model.sha256(confirm), arg_keys=sorted(args))
        expected["repeat_of"] = data["repeat_of"]
        self.assertIsNone(data["repeat_of"], "not a repeat")
        self.assertEqual(record, expected)
        unkeyed = model.sha256(model.canonical({"arguments": args, "name": "save_draft"}))
        self.assertNotEqual(record["payload_sha256"], unkeyed, "keyed with state.key")
        path = self.state / "reviews" / (data["review"] + ".json")
        for value in NEVER:
            self.assertNotIn(value, path.read_text(), "no argument value is stored")
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        names = ["activations.json", "receipts", "reviews", "state.key", "state.lock"]
        self.assertEqual(sorted(p.name for p in self.state.iterdir()), names)

    def test_stamps_and_codes_are_keyed_and_bound_to_the_generation(self):
        first = self.reviewed()

        def mac(key, context, value):
            derived = hmac.new(key, context + b"\0", hashlib.sha256).digest()
            data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
            return hmac.new(derived, data, hashlib.sha256).digest()

        stamp = ["mailopoly-stamp-v1", D.GENERATION, "save_draft", HASH]
        expect = "d-" + mac(KEY, b"branespace-mailopoly-stamp-v1", stamp).hex()[:32]
        value = ["mailopoly-confirm-v1", D.GENERATION, "save_draft", HASH, ARGS, expect]
        code = base64.b32encode(mac(KEY, b"branespace-mailopoly-confirm-v1", value))[:10]
        self.assertEqual((first["expect"], first["confirm"]), (expect, code.decode("ascii")))
        self.write_file("token.json", D.token_record(generation=D.OTHER_GENERATION))
        second = self.reviewed()
        self.assertNotEqual(second["expect"], first["expect"], "a new sign-in changes the stamp")
        self.assertNotEqual(second["confirm"], first["confirm"], "and the code")
        self.assertEqual(self.records("reviews")[0]["generation"], D.OTHER_GENERATION)
        self.write_file("local.key", ("c7" * 32 + "\n").encode("ascii"))
        third = self.reviewed()
        self.assertNotEqual(third["expect"], second["expect"], "a new local.key changes both")
        self.assertNotEqual(third["confirm"], second["confirm"])
        other = self.reviewed(dict(ARGS, body="Other text"))
        self.assertEqual(other["expect"], third["expect"], "the stamp names no argument")
        self.assertNotEqual(other["confirm"], third["confirm"], "the code binds the arguments")

    def test_display_and_text_checks_keep_every_glyph(self):
        cyrillic = "".join(map(chr, (0x43F, 0x440, 0x438, 0x432, 0x435, 0x442)))
        greek = "".join(map(chr, (0x391, 0x3BB, 0x3C6, 0x3B1)))
        args = {"body": "Hello " + cyrillic + "\nCaf" + chr(0xE9), "subject": "Plain"}
        args["to"] = [{"email": "user@example.com", "name": greek}]
        code, envelope, network, out = self.run_review(
            ["review", "--tool=save_draft", "--args=" + text(args)], *flow()
        )
        data = envelope["data"]
        self.assertEqual(
            data["text_checks"],
            {
                "/body": {"non_ascii": 7, "scripts": ["CYRILLIC", "LATIN"]},
                "/to/0/name": {"non_ascii": 4, "scripts": ["GREEK"]},
            },
        )
        self.assertEqual(data["display"][0], {"key": "body", "kind": "text", "value": args["body"]})
        recipients = '[{"email":"user@example.com","name":"' + greek + '"}]'
        self.assertEqual(data["display"][2], {"key": "to", "kind": "json", "value": recipients})
        self.assertEqual(data["draft_tail"][-1], "--args=" + text(args))
        self.assertIn("\\u0391", out)

    def test_local_refusals_send_nothing(self):
        for hooks in (
            {"cwd": str(self.temp)},
            {"script": str(self.turns[1].skill / "mailopoly_review.py")},
            {"pwd": str(self.temp)},
        ):
            result = self.run_review(ARGV, allowed=(), **hooks)
            self.assertError(result, "bad_cwd", 2)
            self.assertEqual(result[2].requests, [])
        os.unlink(str(self.folder / "local.key"))
        self.write_file("token.json", D.token_record(scopes=("read",)))
        result = self.run_review(ARGV, allowed=())
        self.assertError(result, "scope_missing", 4)
        self.assertEqual(result[1]["error"]["scope"], "write")
        self.write_file("token.json", D.token_record(generation="not-a-generation"))
        self.assertError(self.run_review(ARGV, allowed=()), "credential_invalid", 3)
        self.assertFalse((self.folder / "local.key").exists(), "made only after the sign-in")
        self.write_file("token.json", D.token_record())
        result = self.run_review(
            ["review", "--tool=get_draft", "--args={}"], allowed=self.allow("key")
        )
        self.assertError(result, "not_activated", 3)
        raw = (self.folder / "local.key").read_bytes()
        self.assertRegex(raw.decode("ascii"), "^[0-9a-f]{64}\n$")
        self.assertEqual(stat.S_IMODE((self.folder / "local.key").stat().st_mode), 0o600)
        self.assertNotEqual(raw[:64], D.FAKE_KEY.encode("ascii"))
        self.activate("search_emails")
        argv = ["review", "--tool=search_emails", '--args={"query":"invoice"}']
        self.assertError(self.run_review(argv, allowed=()), "wrong_category", 3)
        self.activate("save_draft", "draft", ("body",))
        result = self.run_review(ARGV, allowed=())
        self.assertError(result, "bad_arguments", 2)
        self.assertEqual(
            (result[1]["error"]["option"], result[1]["error"]["rule"]), ("args", "key_not_allowed")
        )
        self.assertEqual((result[2].requests, self.records("reviews")), ([], []))
        self.activate("save_draft", "draft", KEYS)
        data = self.reviewed()
        key = bytes.fromhex(raw[:64].decode("ascii"))
        self.assertEqual(
            data["expect"], self.read.MODEL.stamp(key, D.GENERATION, "save_draft", HASH)
        )

    def test_early_refusals_send_nothing(self):
        blocking = put_receipt(self, state="outcome_unknown", output_check=None)
        before = tree_state(self.state)
        result = self.run_review(ARGV, allowed=())
        self.assertError(result, "calls_blocked", 11)
        self.assertEqual(
            (result[1]["error"]["receipts"], result[2].requests), ([blocking["receipt"]], [])
        )
        self.assertEqual(tree_state(self.state), before, "an early refusal settles nothing")
        os.unlink(str(self.state / "receipts" / (blocking["receipt"] + ".json")))
        write_json(self.state / "cooldown.json", {"until": WALL + 30})
        result = self.run_review(ARGV, allowed=())
        self.assertError(result, "cooldown_active", 7)
        self.assertEqual((result[1]["error"]["retry_after_seconds"], result[2].requests), (30, []))
        os.unlink(str(self.state / "cooldown.json"))
        for _ in range(20):
            put_receipt(self)
        result = self.run_review(ARGV, allowed=())
        self.assertError(result, "daily_cap_reached", 7)
        failure = result[1]["error"]
        self.assertEqual(
            (failure["drafts_today"], failure["daily_cap"], result[2].requests), (20, 20, [])
        )
        self.assertEqual(self.records("reviews"), [])

    def test_every_review_relists_and_readmits(self):
        changed = D.save_draft(
            description="Save one email draft to Mailopoly for the user to review."
        )
        sends = D.save_draft(description="Save an email draft and sends it to the recipients.")
        for tools, code, exit_code in (
            (swapped(None), "tool_missing", 6),
            (swapped(changed), "descriptor_changed", 3),
        ):
            result = self.run_review(ARGV, *flow(tools=tools), allowed=())
            self.assertError(result, code, exit_code)
            self.assertNotIn("tools/call", result[2].methods())
        self.activate("save_draft", "draft", KEYS, tools=swapped(sends))
        result = self.run_review(ARGV, *flow(tools=swapped(sends)), allowed=())
        self.assertError(result, "tool_refused", 3)
        self.assertEqual(result[1]["error"]["reasons"], ["R4:and sends", "R4:sends it"])
        self.activate("save_draft", "draft", KEYS)
        for args, keyword in (
            ({"subject": "No body"}, "required"),
            ({"body": "x", "subject": 5}, None),
        ):
            argv = ["review", "--tool=save_draft", "--args=" + text(args)]
            result = self.run_review(argv, *flow(), allowed=())
            self.assertError(result, "bad_arguments", 2)
            failure = result[1]["error"]
            self.assertEqual((failure["option"], failure["rule"]), ("args", "schema"))
            self.assertEqual(failure["keyword"], keyword or failure["keyword"])
            self.assertNotIn("tools/call", result[2].methods())
        self.assertEqual(self.records("reviews"), [])

    def test_records_are_replaced_dropped_and_capped(self):
        self.reviewed()
        again = self.reviewed(wall=WALL + 1)
        (record,) = self.records("reviews")
        self.assertEqual((record["review"], record["created"]), (again["review"], utc(WALL + 1)))
        for index in range(20):
            self.reviewed(dict(ARGS, body="Draft number " + str(index)), wall=WALL + 2 + index)
        records = self.records("reviews")
        self.assertEqual(len(records), 20, "at most 20")
        self.assertNotIn(again["review"], [r["review"] for r in records], "the oldest goes")
        self.reviewed(wall=WALL + 2000)
        self.assertEqual([r["created"] for r in self.records("reviews")], [utc(WALL + 2000)])

    def test_the_state_key(self):
        self.reviewed()
        path = self.state / "state.key"
        raw = path.read_bytes()
        self.assertRegex(raw.decode("ascii"), "^[0-9a-f]{64}\n$")
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertNotEqual(raw, (self.folder / "local.key").read_bytes())
        self.reviewed(dict(ARGS, body="Second"), wall=WALL + 1)
        self.assertEqual(path.read_bytes(), raw, "made once")
        os.unlink(str(path))
        result = self.run_review(ARGV, *flow(), allowed=self.allow("state"))
        self.assertError(result, "state_unsafe", 3)
        self.assertFalse(path.exists(), "never made again while a record exists")

    def test_a_token_file_without_its_keys_is_credential_invalid(self):
        self.write_file("token.json", b"{}\n")
        self.assertError(self.run_review(ARGV, allowed=()), "credential_invalid", 3)


class ReceiptsTests(ScriptTestCase):
    def test_receipts_without_network_credential_or_state_folder(self):
        for name in ("token.json", "client.json", "local.key"):
            os.unlink(str(self.folder / name))
        code, envelope, network, out = self.run_script("review", ["receipts"], allowed=())
        self.assertEqual(code, 0, out)
        empty = {"rows": [], "unresolved": 0, "blocked": False, "uncertain_reads": []}
        empty.update(uncertain_reads_total=0, state_folder="missing")
        self.assertEqual((envelope["data"], network.requests), (empty, []))
        self.assertFalse(self.state.exists(), "never created here")
        for name, word in (("review", "reconcile"), ("draft", "resolve")):
            argv = [word, "--receipt=" + "1" * 16]
            result = self.run_script(name, argv, allowed=(), terminal=lambda: True)
            self.assertError(result, "unknown_receipt", 3)
        made = [put_receipt(self, created=utc(WALL - 3600 + n)) for n in range(55)]
        made.append(
            put_receipt(self, created=utc(WALL), state="outcome_unknown", output_check=None)
        )
        resolution = {"verdict": "saved", "at": utc(WALL + 2)}
        made.append(
            put_receipt(
                self, created=utc(WALL + 1), state="accepted_unverified", resolution=resolution
            )
        )
        notes = [put_note(self, WALL - 100 + n) for n in range(25)]
        code, envelope, network, out = self.run_script("review", ["receipts"], allowed=())
        data = envelope["data"]
        self.assertEqual(
            (len(data["rows"]), data["unresolved"], data["blocked"], data["state_folder"]),
            (50, 1, True, "ok"),
        )
        self.assertEqual(
            [r["receipt"] for r in data["rows"]], [m["receipt"] for m in made[::-1][:50]]
        )
        self.assertEqual(data["rows"][0], {key: made[-1][key] for key in RECEIPT_ROW})
        self.assertEqual(
            data["uncertain_reads"], [{k: n[k] for k in NOTE_ROW} for n in notes[::-1][:20]]
        )
        self.assertEqual((data["uncertain_reads_total"], network.requests), (25, []))
        self.assertNotIn("fingerprint", out)


class ReconcileTests(DraftCase):
    def reconcile(self, ident, *steps):
        before = tree_state(self.home)
        result = self.run_script("review", ["reconcile", "--receipt=" + ident], *steps, allowed=())
        self.assertEqual(tree_state(self.home), before, "reconcile writes nothing")
        self.assertNotIn("tools/call", result[2].methods())
        return result

    def test_reconcile_a_receipt(self):
        blocking = put_receipt(self, state="outcome_unknown", output_check=None)
        code, envelope, network, out = self.reconcile(blocking["receipt"], *flow())
        self.assertEqual(code, 0, out)
        expected = {
            "receipt": {key: blocking[key] for key in RECEIPT_ROW},
            "verdict": "cannot_tell",
        }
        expected.update(reason="no_lookup_while_blocked", catalog="checked", catalog_reason=None)
        expected.update(tool_present=True, hash_unchanged=True, how_to_check=HOW_TO_CHECK)
        self.assertEqual((envelope["data"], envelope["untrusted"]), (expected, False))
        self.assertEqual(
            network.methods(), ["initialize", "notifications/initialized", "tools/list"]
        )
        changed = D.save_draft(
            description="Save one email draft to Mailopoly for the user to review."
        )
        for tools, found in ((swapped(changed), (True, False)), (swapped(None), (False, None))):
            data = self.reconcile(blocking["receipt"], *flow(tools=tools))[1]["data"]
            self.assertEqual((data["tool_present"], data["hash_unchanged"]), found)
        resolution = {"verdict": "not_saved", "at": utc(WALL)}
        for fields, reason in (
            ({"state": "accepted_unverified", "resolution": resolution}, "resolved"),
            ({}, "not_uncertain"),
            ({"state": "not_sent", "output_check": None}, "not_uncertain"),
        ):
            receipt = put_receipt(self, **fields)
            data = self.reconcile(receipt["receipt"], *flow())[1]["data"]
            self.assertEqual((data["reason"], data["receipt"]["state"]), (reason, receipt["state"]))
        result = self.reconcile("0" * 16)
        self.assertError(result, "unknown_receipt", 3)
        self.assertEqual(result[2].requests, [])

    def test_reconcile_a_note_and_without_a_usable_token(self):
        note = put_note(self)
        code, envelope, network, out = self.reconcile(note["note"], *flow())
        expected = {"note": {key: note[key] for key in NOTE_ROW}, "verdict": "cannot_tell"}
        expected.update(reason="read_not_tracked", catalog="checked", catalog_reason=None)
        expected.update(tool_present=True, hash_unchanged=True, how_to_check=READ_NOTE)
        self.assertEqual(envelope["data"], expected)
        blocking = put_receipt(self, state="dispatching", stage="dispatch", output_check=None)
        for record in (D.token_record(access=None), D.token_record(expires_at=WALL + 100)):
            self.write_file("token.json", record)
            for ident in (note["note"], blocking["receipt"]):
                code, envelope, network, out = self.reconcile(ident)
                data = envelope["data"]
                self.assertEqual((code, network.requests), (0, []))
                self.assertEqual(
                    (
                        data["catalog"],
                        data["catalog_reason"],
                        data["tool_present"],
                        data["hash_unchanged"],
                    ),
                    ("skipped", "no_cached_token", None, None),
                )
        self.assertEqual(self.records()[0]["state"], "dispatching", "reconcile never settles")
        self.write_file("token.json", D.token_record())
        data = self.reconcile(blocking["receipt"], N.status_reply(401))[1]["data"]
        self.assertEqual((data["catalog"], data["catalog_reason"]), ("token_rejected", None))
        reflected = N.init_reply(server={"name": "x " + D.FAKE_ACCESS, "version": "1"})
        argv = ["reconcile", "--receipt=" + note["note"]]
        steps = [reflected, N.accepted(), N.page_reply(D.catalog()), N.deleted()]
        result = self.run_script("review", argv, *steps, allowed=self.allow("token", "marker"))
        self.assertError(result, "credential_reflected", 4)
        self.assertEqual(
            json.loads((self.folder / "token.pending").read_text())["reason"], "reflected"
        )
        self.assertEqual(self.token(), D.token_record(), "only the marker is written")


class ResolveTests(DraftCase):
    def test_resolve_records_a_verdict_and_lifts_the_block_last(self):
        older = put_receipt(
            self, created=utc(WALL - 120), state="outcome_unknown", output_check=None
        )
        newer = put_receipt(
            self, created=utc(WALL - 60), state="accepted_unverified", output_check="invalid"
        )
        (code, envelope, network, out), said = self.resolve(
            newer["receipt"], [newer["receipt"], "saved"]
        )
        self.assertEqual(code, 0, out)
        resolution = {"verdict": "saved", "at": utc(WALL)}
        expected = {"receipt": newer["receipt"], "state": "accepted_unverified"}
        expected.update(resolution=resolution, blocked=True)
        self.assertEqual((envelope["data"], network.requests), (expected, []))
        self.assertTrue(said[0].startswith("Unresolved draft: ") and newer["receipt"] in said[0])
        self.assertEqual(said[1:], [HOW_TO_CHECK])
        stored = {row["receipt"]: row for row in self.records()}
        self.assertEqual(
            stored[newer["receipt"]], dict(newer, updated=utc(WALL), resolution=resolution)
        )
        self.assertEqual(stored[older["receipt"]], older)
        result = self.run_review(ARGV, allowed=())
        self.assertError(result, "calls_blocked", 11)
        self.assertEqual(
            result[1]["error"]["receipts"], [older["receipt"]], "the other still blocks"
        )
        (code, envelope, network, out), said = self.resolve(
            older["receipt"], [older["receipt"], "not_saved"]
        )
        self.assertEqual(
            (envelope["data"]["state"], envelope["data"]["resolution"]["verdict"]),
            ("outcome_unknown", "not_saved"),
        )
        self.assertFalse(envelope["data"]["blocked"])
        self.assertEqual(self.reviewed()["drafts_today"], 2, "the block is lifted")
        self.assertError(self.resolve(older["receipt"], [])[0], "unknown_receipt", 3)

    def test_resolve_needs_a_terminal_the_typed_id_and_a_verdict(self):
        blocking = put_receipt(self, state="outcome_unknown", output_check=None)
        rid = blocking["receipt"]
        wrong = rid[:-1] + ("1" if rid[-1] == "0" else "0")
        for answers in ([wrong], [rid, "maybe"], [rid, "Saved"], [rid, ""]):
            self.assertError(self.resolve(rid, answers)[0], "input_invalid", 2)
        self.assertEqual(self.records(), [blocking], "nothing recorded")
        result, said = self.resolve(rid, [], terminal=False)
        self.assertError(result, "terminal_required", 2)
        self.assertEqual(said, [])
        for hooks in (self.turns[0].hooks("mailopoly_draft.py"), {"pwd": str(self.turns[1].work)}):
            self.assertError(self.resolve(rid, [], **hooks)[0], "terminal_required", 2)
        others = [put_note(self)["note"], put_receipt(self)["receipt"], "0" * 16]
        others.append(put_receipt(self, state="not_sent", output_check=None)["receipt"])
        for ident in others:
            self.assertError(self.resolve(ident, [])[0], "unknown_receipt", 3)
        stale = put_receipt(self, state="dispatching", stage="dispatch", output_check=None)
        result, said = self.resolve(stale["receipt"], [stale["receipt"], "not_saved"])
        self.assertEqual(
            (result[0], result[1]["data"]["state"]), (0, "outcome_unknown"), "settled first"
        )
