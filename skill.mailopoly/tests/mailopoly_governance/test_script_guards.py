"""The draft guards of 11.8: the block over every tool call, the daily cap, the cooldown after a
429, the duplicate guard with --repeat-of, and the earlier-turn rule of 11.5 step 10."""

from __future__ import annotations

import json
import os
import time
from unittest import mock

from mailopoly_governance.test_script_review import (
    ARGS,
    ARGV,
    HASH,
    KEY,
    WALL,
    DraftCase,
    flow,
    put_note,
    put_receipt,
    saved,
    text,
    utc,
)
from mailopoly_harness import fakes_data as D, fakes_net as N
from mailopoly_harness.support import write_json

READ = ["read", "--tool=search_emails", '--args={"query":"invoice"}']
RESOLVED = {"verdict": "not_saved", "at": utc(WALL)}


class Guards(DraftCase):
    def setUp(self):
        super().setUp()
        self.activate("search_emails")
        self.tail = self.reviewed()["draft_tail"]

    def blocked(self, ident):
        """read, review and draft each stop with calls_blocked naming ident, having sent nothing."""
        for result in (
            self.run_read(READ, allowed=()),
            self.run_review(ARGV, allowed=()),
            self.run_draft(self.tail, allowed=self.allow("state")),
        ):
            self.assertError(result, "calls_blocked", 11)
            self.assertEqual((result[1]["error"]["receipts"], result[2].requests), ([ident], []))

    def fingerprint(self, args=ARGS):
        return self.read.MODEL.fingerprint(self.state_key(), "save_draft", args)


class BlockTests(Guards):
    def test_every_unresolved_uncertain_receipt_blocks_every_tool_call(self):
        for state, check in (("outcome_unknown", None), ("accepted_unverified", "invalid")):
            receipt = put_receipt(self, state=state, output_check=check)
            self.blocked(receipt["receipt"])
            os.unlink(str(self.state / "receipts" / (receipt["receipt"] + ".json")))
        stale = put_receipt(self, state="dispatching", stage="dispatch", output_check=None)
        self.assertError(self.run_read(READ, allowed=()), "calls_blocked", 11)
        self.assertEqual(self.records(), [stale], "a read never settles")
        self.blocked(stale["receipt"])
        settled = dict(stale, state="outcome_unknown", stage="final", updated=utc(WALL + 60))
        self.assertEqual(self.records(), [settled], "the draft's lock settles it")

    def test_the_block_holds_across_sign_ins_and_keys(self):
        receipt = put_receipt(self, state="outcome_unknown", output_check=None)
        self.write_file("token.json", D.token_record(generation=D.OTHER_GENERATION))
        self.blocked(receipt["receipt"])
        self.write_file("local.key", ("c7" * 32 + "\n").encode("ascii"))
        self.blocked(receipt["receipt"])
        self.write_file("token.json", D.token_record())
        self.blocked(receipt["receipt"])

    def test_what_never_blocks(self):
        put_receipt(self, state="not_sent", output_check=None)
        put_receipt(self, state="outcome_unknown", output_check=None, resolution=RESOLVED)
        put_receipt(self, state="accepted_unverified", output_check="missing", resolution=RESOLVED)
        put_receipt(self)
        for second in range(3):
            put_note(self, WALL - second)
        reply = N.call_reply(N.tool_result("No results"), 3)
        code, envelope, network, out = self.run_read(
            READ, *flow(reply), allowed=self.allow("token")
        )
        self.assertEqual(code, 0, out)
        self.assertEqual(self.reviewed(dict(ARGS, body="Another"))["drafts_today"], 3)
        self.assertEqual(self.drafted(self.tail, saved())[0], 0)


class CapTests(Guards):
    def test_the_cap_counts_every_receipt_of_the_day_but_not_sent(self):
        kinds = ({}, {"state": "outcome_unknown", "output_check": None, "resolution": RESOLVED})
        kinds += (
            {"state": "accepted_unverified", "output_check": "invalid", "resolution": RESOLVED},
        )
        for n in range(19):
            put_receipt(self, created=utc(WALL - 3600 + n), **kinds[n % 3])
        put_receipt(self, created=utc(WALL - 60), state="not_sent", output_check=None)
        for n in range(5):
            put_receipt(self, created=utc(WALL - 86400 + n))
        second = self.reviewed(dict(ARGS, body="Second"))
        self.assertEqual(second["drafts_today"], 19, "not_sent and yesterday's do not count")
        self.assertEqual(self.drafted(self.tail, saved())[0], 0)
        result = self.run_review(
            ["review", "--tool=save_draft", "--args=" + text(dict(ARGS, body="Third"))], allowed=()
        )
        self.assertError(result, "daily_cap_reached", 7)
        failure = result[1]["error"]
        self.assertEqual(
            (failure["drafts_today"], failure["daily_cap"], result[2].requests), (20, 20, [])
        )
        known = [row["receipt"] for row in self.records()]
        result = self.refused(
            self.run_draft(second["draft_tail"], allowed=()), "daily_cap_reached", 7, known
        )
        self.assertEqual((result[1]["error"]["drafts_today"], result[2].requests), (20, []))


class CooldownTests(Guards):
    def test_every_429_a_draft_receives_sets_the_cooldown(self):
        cooldown, marker = self.state / "cooldown.json", self.folder / "token.pending"
        self.write_file("token.json", D.token_record(access=None))
        refresh = N.status_reply(429, headers={"Retry-After": "120"})
        allowed = self.allow("token", "marker", "state")
        self.refused(self.run_draft(self.tail, refresh, allowed=allowed), "refresh_interrupted", 3)
        self.assertEqual(json.loads(cooldown.read_text()), {"until": WALL + 60 + 120})
        self.assertTrue(marker.exists(), "the refresh keeps its marker")
        os.unlink(str(marker))
        self.write_file("token.json", D.token_record())
        page = N.status_reply(429, headers={"Retry-After": "30"})
        for steps, until, seconds in (
            ([N.status_reply(429)], WALL + 60 + 60, None),
            ([N.init_reply(), N.accepted(), page, N.deleted()], WALL + 60 + 30, 30),
        ):
            os.unlink(str(cooldown))
            result = self.refused(
                self.run_draft(self.tail, *steps, allowed=allowed), "rate_limited", 7
            )
            self.assertEqual(result[1]["error"].get("retry_after_seconds"), seconds)
            self.assertEqual(json.loads(cooldown.read_text()), {"until": until})
        os.unlink(str(cooldown))
        call = N.status_reply(429, headers={"Retry-After": "300"})
        result = self.drafted(self.tail, call)
        self.assertError(result, "outcome_unknown", 5)
        self.assertEqual(result[1]["error"]["http_status"], 429)
        self.assertEqual(json.loads(cooldown.read_text()), {"until": WALL + 60 + 300})

    def test_reviews_and_drafts_read_the_cooldown_and_reads_never_set_it(self):
        cooldown = self.state / "cooldown.json"
        write_json(cooldown, {"until": WALL + 90})
        result = self.run_review(ARGV, allowed=())
        self.assertError(result, "cooldown_active", 7)
        self.assertEqual((result[1]["error"]["retry_after_seconds"], result[2].requests), (90, []))
        result = self.refused(self.run_draft(self.tail, allowed=()), "cooldown_active", 7)
        self.assertEqual((result[1]["error"]["retry_after_seconds"], result[2].requests), (30, []))
        os.unlink(str(cooldown))
        result = self.run_read(READ, N.status_reply(429, headers={"Retry-After": "30"}), allowed=())
        self.assertError(result, "rate_limited", 7)
        self.assertFalse(cooldown.exists(), "a read stores no pause")
        write_json(cooldown, {"until": WALL + 59})
        self.assertEqual(self.drafted(self.tail, saved())[0], 0, "a past cooldown is no pause")


class DuplicateTests(Guards):
    def known(self):
        return [row["receipt"] for row in self.records()]

    def test_the_duplicate_guard_over_every_state_but_not_sent(self):
        put_receipt(self, fingerprint=self.fingerprint(), state="not_sent", output_check=None)
        first = self.drafted(self.tail, saved())[1]["data"]["receipt"]
        result = self.refused(
            self.run_review(ARGV, *flow(), allowed=()), "duplicate", 3, self.known()
        )
        self.assertEqual((result[1]["error"]["receipts"], self.records("reviews")), ([first], []))
        resolved = {"output_check": None, "resolution": RESOLVED}
        for n, fields in enumerate(
            (
                {},
                dict(resolved, state="outcome_unknown"),
                dict(resolved, state="accepted_unverified"),
            )
        ):
            args = dict(ARGS, body="Copy " + str(n))
            tail = self.reviewed(args)["draft_tail"]
            fields.update(fingerprint=self.fingerprint(args), created=utc(WALL + 61 + n))
            copy = put_receipt(self, **fields)["receipt"]
            result = self.refused(self.run_draft(tail, allowed=()), "duplicate", 3, self.known())
            self.assertEqual(result[1]["error"]["receipts"], [copy], "resolved or not")
            argv = ["review", "--tool=save_draft", "--args=" + text(args)]
            result = self.run_review(argv, *flow(), allowed=())
            self.refused(result, "duplicate", 3, self.known())
            self.assertEqual(result[1]["error"]["receipts"], [copy])

    def test_a_repeat_needs_a_review_of_its_own_naming_the_newest_attempt(self):
        older = put_receipt(self, fingerprint=self.fingerprint(), created=utc(WALL - 60))
        newer = put_receipt(self, fingerprint=self.fingerprint(), created=utc(WALL - 30))
        known, repeat = self.known(), "--repeat-of=" + newer["receipt"]
        for ident in (older["receipt"], "0" * 16):
            result = self.run_review(ARGV + ["--repeat-of=" + ident], *flow(), allowed=())
            self.refused(result, "repeat_mismatch", 3, known)
        self.assertEqual([r["repeat_of"] for r in self.records("reviews")], [None])
        for turn in (1, 0):
            result = self.run_draft(self.tail + [repeat], turn=turn, allowed=())
            self.refused(result, "repeat_mismatch", 3, known)
        self.refused(self.run_draft(self.tail, allowed=()), "duplicate", 3, known)
        code, envelope, network, out = self.run_review(ARGV + [repeat], *flow())
        data, model = envelope["data"], self.read.MODEL
        self.assertEqual(
            (code, data["repeat_of"], data["draft_tail"][-1]), (0, newer["receipt"], repeat)
        )
        self.assertEqual(
            data["draft_tail"][:-1], self.tail[:3] + [data["draft_tail"][3], self.tail[4]]
        )
        self.assertNotEqual(data["draft_tail"][3], self.tail[3], "the repeat is in the code")
        expected = model.confirm_code(
            KEY, D.GENERATION, "save_draft", HASH, ARGS, data["expect"], newer["receipt"]
        )
        self.assertEqual(data["confirm"], expected)
        self.assertEqual([r["repeat_of"] for r in self.records("reviews")], [newer["receipt"]])
        tail = data["draft_tail"]
        self.refused(self.run_draft(tail[:-1], allowed=()), "repeat_mismatch", 3, known)
        self.refused(self.run_draft(tail, turn=0, allowed=()), "review_same_turn", 3, known)
        code, envelope, network, out = self.drafted(tail, saved())
        self.assertEqual(code, 0, out)
        rid = envelope["data"]["receipt"]
        self.assertEqual(
            [r["repeat_of"] for r in self.records() if r["receipt"] == rid], [newer["receipt"]]
        )
        args = dict(ARGS, body="Fresh")
        argv = ["review", "--tool=save_draft", "--args=" + text(args), "--repeat-of=" + rid]
        self.refused(
            self.run_review(argv, *flow(), allowed=()), "repeat_mismatch", 3, known + [rid]
        )
        tail = self.reviewed(args)["draft_tail"] + ["--repeat-of=" + rid]
        self.refused(self.run_draft(tail, allowed=()), "repeat_mismatch", 3, known + [rid])


class UnreadableTests(Guards):
    def test_an_unreadable_receipt_stops_every_tool_call(self):
        good = put_receipt(self)
        path = self.state / "receipts" / (good["receipt"] + ".json")
        for raw in (
            b"{not json",
            json.dumps(dict(good, extra=1)).encode("ascii"),
            json.dumps(dict(good, created="yesterday")).encode("ascii"),
        ):
            write_json(path, raw)
            for result in (
                self.run_read(READ, allowed=()),
                self.run_review(ARGV, allowed=()),
                self.run_draft(self.tail, allowed=()),
            ):
                self.assertError(result, "receipt_unreadable", 3)
                self.assertEqual(result[2].requests, [], "nothing sent")
            self.assertEqual(path.read_bytes(), raw, "left as it was")


class SameTurnTests(Guards):
    def test_review_same_turn_by_turn_id_and_by_folder_birth_time(self):
        self.refused(self.run_draft(self.tail, turn=0, allowed=()), "review_same_turn", 3)
        for born in (None, WALL - 3600, WALL, WALL + 0.5):
            with mock.patch.object(self.draft.STORE, "born", return_value=born):
                self.refused(self.run_draft(self.tail, allowed=()), "review_same_turn", 3)
        self.assertEqual(len(self.records("reviews")), 1, "the record is kept")
        with mock.patch.object(self.draft.STORE, "born", return_value=WALL + 1):
            self.assertEqual(self.drafted(self.tail, saved())[0], 0)

    def test_a_turn_folder_made_before_the_review(self):
        now = int(time.time()) + 5
        self.write_file("token.json", D.token_record(expires_at=now + 7200))
        tail = self.reviewed(dict(ARGS, body="Later"), wall=now)["draft_tail"]
        self.refused(self.run_draft(tail, wall=now + 60, allowed=()), "review_same_turn", 3)
