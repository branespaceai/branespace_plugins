"""zoom_write.py: phases L, R and W of 8.4, classification (8.5), receipts, guards and resolve."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import shutil
import stat
import time
from unittest import mock

from tests.fakes import (
    ACCOUNT,
    FAKE_KEY,
    FAKE_WRITE_REFRESH,
    HOST,
    MEETING,
    OTHER,
    READ_B,
    START,
    STATE_CHANGES,
    TURNS,
    WALL,
    WRITE_A,
    WRITE_SCOPES,
    FakeClock,
    FakeNetwork,
    FakeResponse,
    Phase,
    WriteTestCase,
    error,
    meeting_raw,
    reply,
    token,
    user,
)
from tests.test_script_review import FIXED, UPDATE, put_receipt

KEY = bytes.fromhex(FAKE_KEY)
CREATED = {
    "id": 81234567899,
    "uuid": "NewMeetingUuid==",
    "host_id": HOST,
    "type": 2,
    "topic": "Kickoff",
}
CREATED.update(
    join_url="https://us06web.zoom.us/j/81234567899?pwd=FAKEJOINPWD", password="PW-NEVER-9"
)
CREATED.update(start_url="https://us06web.zoom.us/s/81234567899?zak=FAKE-ZAK", settings=dict(FIXED))
PENDING = STATE_CHANGES + (".config/branespace-zoom/write.pending",)


def write_flow(*steps, scope=WRITE_SCOPES):
    return (token(scope=scope), user()) + steps


class WriteCase(WriteTestCase):
    def create_review(self, topic="Kickoff", wall=WALL, turn=0, agenda=None):
        argv = ["review-create", "--topic=" + topic] + (
            ["--agenda=" + agenda] if agenda is not None else []
        )
        result = self.run_review(
            argv + ["--start=" + START, "--duration=30"], token(), user(), turn=turn, wall=wall
        )
        self.assertEqual(result[0], 0, result[3])
        return result[1]["data"]

    def update_review(self, raw=None, argv=UPDATE, wall=WALL):
        result = self.run_review(
            argv, token(), user(), reply(meeting_raw() if raw is None else raw), wall=wall
        )
        self.assertEqual(result[0], 0, result[3])
        return result[1]["data"]

    def created(self, **fields):
        return reply(dict(CREATED, **fields), status=201)

    def assert_nothing_written(self, result, known=()):
        sent = [(r["host"], r.get("method")) for r in result[2].requests]
        self.assertNotIn(("api.zoom.us", "POST"), sent)
        self.assertNotIn(("api.zoom.us", "PATCH"), sent)
        self.assertEqual([r["receipt"] for r in self.records()], sorted(known), "no new receipt")
        self.assertNotIn('"event":"claimed"', result[3])

    def receipt(self):
        (value,) = self.records()
        return value

    def reset_state(self):
        shutil.rmtree(str(self.state), True)


class CreateTests(WriteCase):
    def test_create_after_a_review_in_an_earlier_turn(self):
        review = self.create_review(agenda="  Agenda kept as typed  ")
        store, flushes, seen = self.write.REST.STORE, [], []
        real = store.flush

        def flush(descriptor):
            info = os.fstat(descriptor)
            flushes.append((stat.S_ISDIR(info.st_mode), info.st_ino))
            real(descriptor)

        def connect(entry):
            seen.append([(r["state"], r["stage"]) for r in self.records()])
            if len(seen) == 3:
                path = next((self.state / "receipts").glob("*.json"))
                index = flushes.index((False, path.stat().st_ino))
                self.assertIn((True, (self.state / "receipts").stat().st_ino), flushes[index + 1 :])

        network = FakeNetwork(*write_flow(self.created()), hooks={"connect": connect})
        with mock.patch.object(store, "flush", flush):
            code, envelope, network, text = self.run_write(review["write_tail"], network=network)
        self.assertEqual(code, 0, text)
        self.assertEqual(
            seen, [[], [], [("dispatching", "dispatch")]], "the receipt is durable before connect"
        )
        lines = [json.loads(line) for line in text.splitlines()]
        rid = envelope["data"]["receipt"]
        self.assertEqual(lines[1], {"event": "claimed", "receipt": rid})
        self.assertEqual(
            envelope["data"],
            {
                "receipt": rid,
                "state": "accepted",
                "meeting_id": "81234567899",
                "settings_differ": [],
                "http_status": 201,
            },
        )
        self.assertFalse(envelope["untrusted"])
        self.assertEqual(network.form(0)["refresh_token"], FAKE_WRITE_REFRESH, "the write app")
        w1 = network.requests[2]
        self.assertEqual(
            (w1["host"], w1["method"], w1["target"]),
            ("api.zoom.us", "POST", "/v2/users/me/meetings"),
        )
        payload = dict(review["payload"])
        self.assertEqual(json.loads(w1["body"]), payload)
        self.assertEqual(w1["body"], self.rest.MODEL.canonical(payload).encode())
        self.assertEqual((payload["settings"], payload["timezone"]), (FIXED, "Europe/Bratislava"))
        self.assertEqual(payload["agenda"], "  Agenda kept as typed  ")
        self.assertEqual(w1["headers"]["Content-Type"], "application/json")
        for never in ("FAKEJOINPWD", "FAKE-ZAK", "PW-NEVER", "join_url", "Kickoff"):
            self.assertNotIn(never, text)
        receipt = self.receipt()
        self.assertEqual(sorted(receipt), sorted(self.rest.STORE.RECEIPT_KEYS))
        model = self.rest.MODEL
        expected = {
            "receipt": rid,
            "kind": "create",
            "route": "user",
            "account": ACCOUNT,
            "host": HOST,
            "state": "accepted",
        }
        expected.update(
            stage="final",
            http_status=201,
            meeting_id="81234567899",
            review=review["review"],
            review_turn=TURNS[0],
        )
        expected.update(
            write_turn=TURNS[1],
            repeat_of=None,
            resolution=None,
            key_id=model.key_id(KEY),
            before={},
        )
        state_key = self.state_key()
        expected.update(
            fingerprint=model.fingerprint(state_key, ACCOUNT, HOST, "create", None, payload),
            payload_sha256=model.payload_digest(state_key, payload),
        )
        names = ("topic", "start_time", "duration")
        expected["match"] = {n: model.value_digest(KEY, n, payload[n]) for n in names}
        self.assertEqual({key: receipt[key] for key in expected}, expected)
        unkeyed = model.sha256(model.canonical([ACCOUNT, HOST, "create", None, payload]))
        self.assertNotIn(unkeyed, (receipt["fingerprint"], receipt["payload_sha256"]))
        self.assertNotIn(model.sha256(model.canonical(payload)), json.dumps(receipt))
        self.assertEqual(receipt["after"]["topic"], model.value_digest(KEY, "topic", "Kickoff"))
        raw = (self.state / "receipts" / (rid + ".json")).read_text()
        for never in ("Kickoff", "Agenda", START, "Bratislava"):
            self.assertNotIn(never, raw)
        self.assertEqual(self.records("reviews"), [], "the review is consumed")
        self.assertEqual(
            stat.S_IMODE((self.state / "receipts" / (rid + ".json")).stat().st_mode), 0o600
        )

    def test_settings_that_came_back_different_and_unverified_creations(self):
        review = self.create_review()
        settings = dict(FIXED, waiting_room=False, join_before_host=True)
        result = self.run_write(review["write_tail"], *write_flow(self.created(settings=settings)))
        self.assertEqual(result[1]["data"]["settings_differ"], ["join_before_host", "waiting_room"])
        for body in (
            dict(CREATED, host_id=OTHER),
            dict(CREATED, type=3),
            dict(CREATED, id="abc"),
            b"not json",
            b"[]",
            dict(CREATED, code=300),
        ):
            self.reset_state()
            review = self.create_review()
            result = self.run_write(review["write_tail"], *write_flow(reply(body, status=201)))
            self.assertError(result, "accepted_unverified", 5)
            receipt = self.receipt()
            self.assertEqual(
                (result[1]["error"]["receipt"], receipt["state"], receipt["meeting_id"]),
                (receipt["receipt"], "accepted_unverified", None),
            )

    def test_every_other_reply_leaves_the_outcome_unknown(self):
        for step, status in (
            (error(200), 200),
            (FakeResponse(202, b""), 202),
            (error(302), 302),
            (error(400, 3000), 400),
            (error(401, 124), 401),
            (error(404, 1001), 404),
            (error(409), 409),
            (error(500), 500),
            (Phase("request", OSError("reset")), None),
            (Phase("getresponse", TimeoutError("slow")), None),
        ):
            self.reset_state()
            review = self.create_review()
            result = self.run_write(review["write_tail"], *write_flow(step))
            self.assertError(result, "outcome_unknown", 5)
            failure, receipt = result[1]["error"], self.receipt()
            self.assertEqual(
                (
                    failure["receipt"],
                    failure["http_status"],
                    receipt["state"],
                    receipt["http_status"],
                ),
                (receipt["receipt"], status, "outcome_unknown", status),
            )
            self.assertEqual(len(result[2].requests), 3, "never retried")
            self.assertEqual(failure.get("zoom_code"), {400: 3000, 401: 124, 404: 1001}.get(status))

    def test_a_429_on_the_write_sets_the_cooldown(self):
        review = self.create_review()
        result = self.run_write(
            review["write_tail"], *write_flow(error(429, 429, headers={"Retry-After": "30"}))
        )
        self.assertError(result, "outcome_unknown", 5)
        self.assertEqual(
            (result[1]["error"]["http_status"], result[1]["error"]["zoom_code"]), (429, 429)
        )
        self.assertEqual(
            json.loads((self.state / "cooldown.json").read_text()),
            {ACCOUNT + "/" + HOST: WALL + 60 + 30},
        )

    def test_a_connect_failure_is_not_sent_and_blocks_nothing(self):
        review = self.create_review()
        result = self.run_write(
            review["write_tail"], *write_flow(Phase("connect", OSError("unreachable")))
        )
        self.assertError(result, "not_sent", 10)
        self.assertEqual(self.receipt()["state"], "not_sent")
        self.assertIn('"event":"claimed"', result[3])
        review = self.create_review()
        self.assertEqual(
            self.run_write(review["write_tail"], *write_flow(self.created()))[0],
            0,
            "no duplicate, no block",
        )

    def test_the_stop_and_time_checks_after_the_claim(self):
        review = self.create_review()
        result = self.run_write(review["write_tail"], *write_flow(), stop=lambda: True)
        self.assertError(result, "not_sent", 10)
        self.assertEqual((len(result[2].requests), self.receipt()["state"]), (2, "not_sent"))
        self.reset_state()
        review = self.create_review()
        clock = FakeClock()

        def late(entry, seconds):
            if entry.get("target") == "/v2/users/me":
                clock.now += seconds

        network = FakeNetwork(*write_flow(), hooks={"request": lambda entry: late(entry, 61.0)})
        result = self.run_write(review["write_tail"], network=network, clock=clock)
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(self.records(), [], "too little time is refused before the receipt")
        clock, store = FakeClock(), self.write.REST.STORE
        real = store.take_review

        def slow_take(state, review_id):
            clock.now += 10.0
            return real(state, review_id)

        network = FakeNetwork(*write_flow(), hooks={"request": lambda entry: late(entry, 55.0)})
        with mock.patch.object(store, "take_review", slow_take):
            result = self.run_write(review["write_tail"], network=network, clock=clock)
        self.assertError(result, "not_sent", 10)
        self.assertEqual((len(network.requests), self.receipt()["state"]), (2, "not_sent"))

    def test_a_receipt_that_cannot_be_finalized(self):
        review = self.create_review()
        store, real = self.write.REST.STORE, self.write.REST.STORE.save_receipt

        def flaky(state, receipt, old=None):
            if old is not None:
                raise OSError("disk full")
            return real(state, receipt, old)

        with mock.patch.object(store, "save_receipt", flaky):
            result = self.run_write(review["write_tail"], *write_flow(self.created()))
        self.assertError(result, "receipt_not_finalized", 5)
        self.assertEqual(self.receipt()["state"], "dispatching")
        result = self.run_write(review["write_tail"])
        self.assertError(result, "writes_blocked", 11)
        self.assertEqual(
            (self.receipt()["state"], self.receipt()["stage"]),
            ("outcome_unknown", "final"),
            "settled under the lock",
        )
        with mock.patch.object(store, "save_receipt", side_effect=OSError("disk full")):
            self.reset_state()
            review = self.create_review()
            result = self.run_write(review["write_tail"], *write_flow())
        self.assertError(result, "receipt_not_writable", 3)
        self.assert_nothing_written(result)

    def test_an_internal_error_after_the_claim(self):
        review = self.create_review()
        with mock.patch.object(self.write, "classify", side_effect=TypeError("bug")):
            result = self.run_write(review["write_tail"], *write_flow(self.created()))
        self.assertError(result, "outcome_unknown", 5)
        self.assertEqual(self.receipt()["state"], "outcome_unknown")

    def test_a_review_that_cannot_be_consumed(self):
        review = self.create_review()
        with mock.patch.object(
            self.write.REST.STORE, "take_review", side_effect=OSError("busy disk")
        ):
            result = self.run_write(review["write_tail"], *write_flow())
        self.assertError(result, "not_sent", 10)
        self.assertEqual((len(result[2].requests), self.receipt()["state"]), (2, "not_sent"))


class RefusalTests(WriteCase):
    """Every refusal of phases L and R sends nothing to W1 or W2 and writes no receipt."""

    def refused(self, tail, code, *steps, allowed=STATE_CHANGES, **hooks):
        known = [r["receipt"] for r in self.records()]
        result = self.run_write(tail, *steps, allowed=allowed, **hooks)
        self.assertError(result, code)
        self.assert_nothing_written(result, known)
        return result

    def test_local_refusals(self):
        tail = self.create_review()["write_tail"]
        self.refused(tail, "review_same_turn", turn=0)
        self.assertEqual(len(self.records("reviews")), 1, "the record is kept")
        self.refused(tail, "review_expired", wall=WALL + 901)
        for old, new in (
            ("--duration=30", "--duration=31"),
            ("--timezone=Europe/Bratislava", "--timezone=UTC"),
        ):
            self.refused([new if part == old else part for part in tail], "review_missing")
        store, created = (
            self.write.REST.STORE,
            self.rest.STORE.epoch(self.records("reviews")[0]["created"]),
        )
        for born in (None, created - 3600, created, created + 0.5):
            with mock.patch.object(store, "born", return_value=born):
                self.refused(tail, "review_same_turn")
        self.assertGreater(
            store.born(str(self.turns[1].root)), created + 1, "a later folder passes"
        )
        self.refused(
            tail[:2] + ["--confirm=AAAAAAAAAA"] + tail[3:], "confirm_mismatch", *write_flow()
        )
        self.write_file("write.json", READ_B)
        self.refused(tail, "credential_route")
        os.unlink(str(self.folder / "write.json"))
        self.refused(tail, "credential_missing")
        self.write_file("write.json", WRITE_A)
        os.rename(str(self.folder / "local.key"), str(self.temp / "kept.key"))
        self.refused(tail, "key_missing")
        os.rename(str(self.temp / "kept.key"), str(self.folder / "local.key"))
        self.write_file("write.json", dict(WRITE_A, user_id=OTHER))
        self.refused(tail, "review_missing")
        self.write_file("write.json", WRITE_A)
        self.assertEqual(self.run_write(tail, *write_flow(self.created()))[0], 0)

    def test_a_turn_folder_older_than_its_review_is_refused(self):
        """A write from an older turn's folder (/usr/bin/env -C, a wrapper's cd) is refused."""
        now = time.time() + 5  # the review is recorded after both turn folders were made
        start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + 7 * 86400))
        argv = ["review-create", "--topic=Kickoff", "--start=" + start, "--duration=30"]
        result = self.run_review(argv, token(), user(), wall=now)
        self.assertEqual(result[0], 0, result[3])
        self.refused(result[1]["data"]["write_tail"], "review_same_turn", wall=now + 60)
        self.assertEqual(len(self.records("reviews")), 1, "the record is kept")

    def test_a_review_under_another_key_is_missing(self):
        tail = self.create_review()["write_tail"]
        self.write_file("local.key", ("d8" * 32 + "\n").encode())
        self.refused(tail, "review_missing")

    def test_remote_refusals(self):
        tail = self.create_review()["write_tail"]
        self.refused(
            tail,
            "scope_missing",
            token(scope="user:read:user meeting:read:meeting meeting:update:meeting"),
        )
        self.refused(
            tail, "scope_excess", token(scope=WRITE_SCOPES + " meeting:read:list_meetings")
        )
        body = json.dumps({"error": "invalid_grant", "reason": "private-zoom-error-text"}).encode()
        self.refused(tail, "refresh_refused", error(400, body=body), allowed=PENDING)
        os.unlink(str(self.folder / "write.pending"))
        self.refused(tail, "host_mismatch", token(scope=WRITE_SCOPES), user(identifier=OTHER))
        self.refused(
            tail, "account_mismatch", token(scope=WRITE_SCOPES), user(account="OtherAccount")
        )
        self.assertEqual(self.run_write(tail, *write_flow(self.created()))[0], 0)

    def test_rate_limits_set_the_cooldown(self):
        tail = self.create_review()["write_tail"]
        result = self.refused(
            tail,
            "refresh_interrupted",
            error(429, 429, headers={"Retry-After": "120"}),
            allowed=PENDING,
        )
        self.assertEqual(
            json.loads((self.state / "cooldown.json").read_text()),
            {ACCOUNT + "/" + HOST: WALL + 60 + 120},
        )
        self.assertEqual(len(result[2].requests), 1)
        os.unlink(str(self.folder / "write.pending"))
        result = self.refused(tail, "cooldown_active")
        self.assertEqual((result[1]["error"]["retry_after_seconds"], result[2].requests), (120, []))
        self.assertError(
            self.run_review(UPDATE, token(), user(), reply(meeting_raw()), wall=WALL + 61),
            "cooldown_active",
            7,
        )
        for headers, until in (
            ({"X-RateLimit-Type": "Daily-limit"}, 1790035200),
            ({}, WALL + 200 + 60),
            ({"Retry-After": "999999"}, WALL + 200 + 86400),
        ):
            os.unlink(str(self.state / "cooldown.json"))
            result = self.refused(
                tail,
                "rate_limited",
                token(scope=WRITE_SCOPES),
                error(429, 429, headers=headers),
                wall=WALL + 200,
            )
            self.assertEqual(
                json.loads((self.state / "cooldown.json").read_text()),
                {ACCOUNT + "/" + HOST: until},
                headers,
            )

    def test_guards_on_receipts(self):
        tail = self.create_review()["write_tail"]
        for state in ("dispatching", "outcome_unknown", "accepted_unverified"):
            blocking = put_receipt(self, state=state, key_id="0" * 16)
            result = self.refused(tail, "writes_blocked")
            self.assertEqual(result[1]["error"]["receipts"], [blocking["receipt"]])
            self.assertEqual(result[2].requests, [])
            os.unlink(str(self.state / "receipts" / (blocking["receipt"] + ".json")))
        for _ in range(20):
            put_receipt(self, state="accepted")
        result = self.run_write(tail)
        self.assertError(result, "daily_cap_reached", 7)
        self.assertEqual(
            (result[1]["error"]["writes_today"], result[1]["error"]["daily_cap"]), (20, 20)
        )

    def test_the_cap_counts_all_but_not_sent_today(self):
        for _ in range(19):
            put_receipt(self, state="accepted")
        for _ in range(5):
            put_receipt(self, state="not_sent")
        for _ in range(3):
            put_receipt(self, state="accepted", created="2026-09-20T23:59:59Z")
        put_receipt(self, state="accepted", host=OTHER)
        review = self.create_review()
        self.assertEqual(review["writes_today"], 19)
        self.assertEqual(self.run_write(review["write_tail"], *write_flow(self.created()))[0], 0)
        self.assertError(self.run_write(review["write_tail"]), "daily_cap_reached", 7)
        self.assertError(
            self.run_review(
                ["review-create", "--topic=Next", "--start=" + START, "--duration=30"],
                token(),
                user(),
            ),
            "daily_cap_reached",
            7,
        )


class DuplicateTests(WriteCase):
    def test_the_duplicate_guard_and_repeat_of(self):
        tail = self.create_review()["write_tail"]
        first = self.run_write(tail, *write_flow(self.created()))[1]["data"]["receipt"]
        tail = self.create_review()["write_tail"]
        result = self.run_write(tail)
        self.assertError(result, "duplicate", 3)
        self.assertEqual((result[1]["error"]["receipts"], len(self.records())), ([first], 1))
        result = self.run_write(tail + ["--repeat-of=" + "0" * 16])
        self.assertError(result, "repeat_mismatch", 3)
        code, envelope, network, text = self.run_write(
            tail + ["--repeat-of=" + first],
            *write_flow(self.created(id=81234567898)),
            wall=WALL + 120,
        )
        self.assertEqual(code, 0, text)
        second = envelope["data"]["receipt"]
        self.assertEqual(
            [r["repeat_of"] for r in self.records() if r["receipt"] == second], [first]
        )
        tail = self.create_review()["write_tail"]
        self.assertError(self.run_write(tail + ["--repeat-of=" + first]), "repeat_mismatch", 3)
        result = self.run_write(tail)
        self.assertEqual(sorted(result[1]["error"]["receipts"]), sorted([first, second]))

    def test_a_new_key_lifts_no_guard(self):
        self.write_file("local.key", ("e9" * 32 + "\n").encode())
        tail = self.create_review()["write_tail"]
        put_receipt(self, state="outcome_unknown", key_id="0" * 16)
        result = self.run_write(tail)
        self.assertError(result, "writes_blocked", 11)
        self.reset_state()
        tail = self.create_review()["write_tail"]
        self.assertEqual(self.run_write(tail, *write_flow(self.created()))[0], 0)
        self.write_file("local.key", ("f1" * 32 + "\n").encode())
        self.assertError(self.run_write(self.create_review()["write_tail"]), "duplicate", 3)


class UpdateTests(WriteCase):
    def update(self, tail, *steps, **hooks):
        return self.run_write(tail, *write_flow(*steps), **hooks)

    def test_update_after_review(self):
        review = self.update_review()
        code, envelope, network, text = self.update(
            review["write_tail"], reply(meeting_raw()), FakeResponse(204, b"")
        )
        self.assertEqual(code, 0, text)
        self.assertEqual(
            envelope["data"],
            {
                "receipt": envelope["data"]["receipt"],
                "state": "accepted",
                "meeting_id": MEETING,
                "http_status": 204,
            },
        )
        a3, w2 = network.requests[2], network.requests[3]
        self.assertEqual((a3["method"], a3["target"]), ("GET", "/v2/meetings/" + MEETING))
        self.assertEqual(
            (w2["method"], w2["target"], w2["body"]),
            ("PATCH", "/v2/meetings/" + MEETING, b'{"duration":45,"topic":"New topic"}'),
        )
        receipt, model = self.receipt(), self.rest.MODEL
        self.assertEqual(
            receipt["before"],
            {
                "topic": model.value_digest(KEY, "topic", "Planning review"),
                "duration": model.value_digest(KEY, "duration", 30),
            },
        )
        self.assertEqual(
            (receipt["fields"], receipt["match"], receipt["meeting_id"]),
            (["topic", "duration"], None, MEETING),
        )
        self.assertNotIn("Planning review", text)

    def test_update_bodies_send_utc_and_never_settings_or_a_zone(self):
        argv = [
            "review-update",
            "--meeting=" + MEETING,
            "--agenda=",
            "--start=" + START.replace("Z", "+00:00"),
        ]
        review = self.update_review(argv=argv)
        result = self.update(review["write_tail"], reply(meeting_raw()), FakeResponse(204, b""))
        body = result[2].requests[3]["body"]
        self.assertEqual(body, ('{"agenda":"","start_time":"' + START + '"}').encode())

    def test_other_statuses_after_an_update(self):
        for step in (
            FakeResponse(200, b"{}"),
            FakeResponse(201, b"{}"),
            error(400, 300),
            error(429),
        ):
            self.reset_state()
            review = self.update_review()
            result = self.update(review["write_tail"], reply(meeting_raw()), step)
            self.assertError(result, "outcome_unknown", 5)

    def test_freshness_and_writability_at_write_time(self):
        review = self.update_review()
        tail = review["write_tail"]
        for raw, code in (
            (meeting_raw(topic="Changed in Zoom"), "stale"),
            (
                meeting_raw(settings=dict(meeting_raw()["settings"], email_notification=False)),
                "stale",
            ),
            (
                meeting_raw(
                    start_url="https://us06web.zoom.us/s/1?zak=OTHER-ZAK",
                    join_url="https://x.zoom.us/j/2",
                ),
                None,
            ),
            (meeting_raw(recurrence={"type": 1}), "not_writable"),
            (
                meeting_raw(
                    settings=dict(meeting_raw()["settings"], alternative_hosts="a@example.com")
                ),
                "not_writable",
            ),
            (meeting_raw(host_id=OTHER), "outside_host"),
        ):
            if code is None:
                self.assertEqual(
                    self.update(tail, reply(raw), FakeResponse(204, b""))[0],
                    0,
                    "rotating links are not in the stamp",
                )
                self.reset_state()
                tail = self.update_review()["write_tail"]
                continue
            result = self.update(tail, reply(raw))
            self.assertError(result, code)
            self.assert_nothing_written(result)
        result = self.update(tail, error(429, 429))
        self.assertError(result, "rate_limited", 7)
        self.assertTrue((self.state / "cooldown.json").exists())


class StampTests(WriteCase):
    def test_stamps_are_keyed_and_cover_the_raw_values(self):
        model, raw = self.rest.MODEL, meeting_raw()
        stamp = model.meeting_stamp(KEY, raw)
        self.assertNotEqual(model.meeting_stamp(bytes.fromhex("b6" * 32), raw), stamp)
        self.assertNotEqual(model.meeting_stamp(KEY, dict(raw, password="654321")), stamp)
        self.assertNotEqual(model.meeting_stamp(KEY, dict(raw, agenda=raw["agenda"] + " ")), stamp)
        self.assertEqual(
            model.meeting_stamp(KEY, dict(raw, start_url="https://x/s", join_url="https://x/j")),
            stamp,
        )
        self.assertEqual(
            model.meeting_stamp(KEY, dict(raw, created_at="2020-01-01T00:00:00Z")), stamp
        )
        flipped = dict(
            raw["settings"], email_notification=not raw["settings"]["email_notification"]
        )
        self.assertNotEqual(model.meeting_stamp(KEY, dict(raw, settings=flipped)), stamp)
        unkeyed = model.sha256(model.canonical(model.stamp_source(raw)))[:32]
        self.assertNotEqual(stamp[2:], unkeyed)
        self.assertNotEqual(
            model.host_stamp(KEY, ACCOUNT, HOST),
            model.host_stamp(bytes.fromhex("b6" * 32), ACCOUNT, HOST),
        )

    def test_the_confirmation_code_binds_the_exact_change(self):
        """One vector computed here without the model's helpers; look-alike topics differ."""
        model, expect = self.rest.MODEL, self.rest.MODEL.host_stamp(KEY, ACCOUNT, HOST)
        payload = {"duration": 30, "settings": FIXED, "start_time": "2026-09-28T14:13:20Z"}
        payload.update(timezone="UTC", topic="Kickoff", type=2)
        value = ["zoom-confirm-v1", "create", ACCOUNT, HOST, None, payload, expect]
        text = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("ascii")
        purpose = hmac.new(KEY, b"branespace-zoom-confirm-v1\0", hashlib.sha256).digest()
        mac = hmac.new(purpose, text, hashlib.sha256).digest()
        self.assertEqual(base64.b32encode(mac).decode("ascii")[:10], "F7LTZVI5MP")

        def code(**changes):
            return model.confirm_code(
                KEY, "create", ACCOUNT, HOST, None, dict(payload, **changes), expect
            )

        self.assertEqual(code(), "F7LTZVI5MP")
        look_alike = ("Kickoff", chr(0x41A) + "ickoff", "Kick" + chr(0x43E) + "ff", "Kickoff ")
        self.assertEqual(len({code(topic=topic) for topic in look_alike}), 4)
        self.assertNotEqual(code(timezone="Europe/Bratislava"), code())
        self.assertNotEqual(code(duration=31), code())


class ReceiptStoreTests(WriteCase):
    def test_check_transition(self):
        check, at = self.rest.STORE.check_transition, "2026-09-21T14:20:00Z"
        first = put_receipt(self, state="dispatching", stage="dispatch")
        check(None, first)
        for new in (
            dict(first, state="accepted", stage="final"),
            dict(first, resolution={"verdict": "applied", "at": at}),
            dict(first, schema="other"),
            dict(first, state="lost"),
            dict(first, extra=1),
            {key: value for key, value in first.items() if key != "match"},
        ):
            self.assertRaises(ValueError, check, None, new)
        final = dict(first, state="accepted", stage="final", http_status=204, updated=at)
        check(first, final)
        check(dict(first, kind="create", meeting_id=None), dict(final, kind="create"))
        for new in (
            dict(final, state="dispatching"),
            dict(final, resolution={"verdict": "applied", "at": at}),
            dict(final, meeting_id="81234567891"),
            dict(final, fingerprint="0" * 64),
            dict(final, payload_sha256="0" * 64),
            dict(final, created=at),
            dict(final, account="OtherAccount"),
        ):
            self.assertRaises(ValueError, check, first, new)
        check(final, dict(final, updated="2026-09-21T15:00:00Z"))
        for new in (
            dict(final, state="outcome_unknown"),
            dict(final, http_status=201),
            dict(final, resolution={"verdict": "applied", "at": at}),
        ):
            self.assertRaises(ValueError, check, final, new)
        for state in ("outcome_unknown", "accepted_unverified"):
            unknown = dict(final, state=state)
            resolved = dict(unknown, resolution={"verdict": "not_applied", "at": at})
            check(unknown, resolved)
            for new in (
                dict(unknown, state="accepted"),
                dict(resolved, state="accepted"),
                dict(unknown, resolution={"verdict": "maybe", "at": at}),
                dict(unknown, resolution={"verdict": "applied", "at": at, "by": "x"}),
            ):
                self.assertRaises(ValueError, check, unknown, new)
            self.assertRaises(
                ValueError,
                check,
                resolved,
                dict(resolved, resolution={"verdict": "applied", "at": at}),
            )

    def test_a_replace_flushes_the_file_then_renames_then_flushes_the_folder(self):
        store, events = self.rest.STORE, []
        real_flush, real_replace = store.flush, os.replace

        def flush(descriptor):
            events.append("folder" if stat.S_ISDIR(os.fstat(descriptor).st_mode) else "file")
            real_flush(descriptor)

        def replace(*arguments, **keywords):
            events.append("rename")
            return real_replace(*arguments, **keywords)

        folder = os.open(str(self.temp), os.O_RDONLY)
        self.addCleanup(os.close, folder)
        with mock.patch.object(store, "flush", flush), mock.patch.object(os, "replace", replace):
            store._replace(folder, b"{}\n", ".0123456789abcdef.tmp", "x.json")
        self.assertEqual(events, ["file", "rename", "folder"])
        self.assertEqual(sorted(os.listdir(str(self.temp))), sorted(["x.json", "home", "base"]))


class ResolveTests(WriteCase):
    def resolve(self, rid, answers, terminal=True, **hooks):
        said, typed = [], list(answers)
        hooks.setdefault("cwd", str(self.temp))
        hooks.setdefault(
            "script", str(self.turns[0].skill.parents[2].parent / "elsewhere" / "zoom_write.py")
        )
        hooks.update(say=said.append, ask=lambda prompt: typed.pop(0), terminal=lambda: terminal)
        result = self.run_script(
            "write", ["resolve", "--receipt=" + rid], allowed=STATE_CHANGES, **hooks
        )
        return result, said

    def test_resolve_records_a_verdict_and_lifts_the_block(self):
        blocking = put_receipt(self, state="outcome_unknown")
        (code, envelope, network, text), said = self.resolve(
            blocking["receipt"], [blocking["receipt"], "not_applied"]
        )
        self.assertEqual(code, 0, text)
        self.assertEqual(
            envelope["data"],
            {
                "receipt": blocking["receipt"],
                "state": "outcome_unknown",
                "resolution": {"verdict": "not_applied", "at": "2026-09-21T14:13:20Z"},
            },
        )
        self.assertIn("zoom_review.py reconcile --receipt=" + blocking["receipt"], said[1])
        stored = self.receipt()
        self.assertEqual(
            (stored["state"], stored["resolution"]["verdict"]), ("outcome_unknown", "not_applied")
        )
        self.assertEqual(self.create_review()["writes_today"], 1, "the block is lifted")
        result, _ = self.resolve(blocking["receipt"], [])
        self.assertError(result, "unknown_receipt", 3)

    def test_resolve_needs_the_typed_id_a_verdict_and_a_terminal(self):
        blocking = put_receipt(self, state="accepted_unverified")
        for answers in (
            [blocking["receipt"][:-1] + ("1" if blocking["receipt"][-1] == "0" else "0")],
            [blocking["receipt"], "maybe"],
            [blocking["receipt"], "Applied"],
        ):
            result, _ = self.resolve(blocking["receipt"], answers)
            self.assertError(result, "input_invalid", 2)
        self.assertIsNone(self.receipt()["resolution"])
        result, said = self.resolve(blocking["receipt"], [], terminal=False)
        self.assertError(result, "terminal_required", 2)
        self.assertEqual(said, [])
        for hooks in (self.turns[0].hooks("zoom_write.py"), {"cwd": str(self.turns[1].work)}):
            result, said = self.resolve(blocking["receipt"], [], **hooks)
            self.assertError(result, "terminal_required", 2)
        accepted = put_receipt(self, state="accepted")
        self.assertError(self.resolve(accepted["receipt"], [])[0], "unknown_receipt", 3)
        self.assertError(self.resolve("0" * 16, [])[0], "unknown_receipt", 3)

    def test_resolve_settles_a_stale_dispatch_first(self):
        stale = put_receipt(self, state="dispatching", stage="dispatch")
        (code, envelope, network, text), _ = self.resolve(
            stale["receipt"], [stale["receipt"], "applied"]
        )
        self.assertEqual((code, envelope["data"]["state"]), (0, "outcome_unknown"))
        self.assertEqual(self.receipt()["stage"], "final")

    def test_whoami_of_the_write_app_only_in_the_terminal(self):
        hooks = {"cwd": str(self.temp), "terminal": lambda: True}
        code, envelope, network, text = self.run_script(
            "write", ["whoami"], *write_flow(), allowed=STATE_CHANGES, **hooks
        )
        self.assertEqual(code, 0, text)
        self.assertEqual(
            (envelope["data"]["app"], envelope["data"]["commands"]),
            ("write", {"create": True, "update": True}),
        )
        result = self.run_script("write", ["whoami"], terminal=lambda: False, allowed=STATE_CHANGES)
        self.assertError(result, "terminal_required", 2)
        result = self.run_script(
            "write",
            ["whoami"],
            terminal=lambda: True,
            allowed=STATE_CHANGES,
            **self.turns[1].hooks("zoom_write.py"),
        )
        self.assertError(result, "terminal_required", 2)
