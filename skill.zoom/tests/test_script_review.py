"""zoom_review.py: the reviews of 8.3, receipts and reconcile of 8.8."""

from __future__ import annotations

import json
import os
import time

from tests.fakes import (
    ACCOUNT,
    FAKE_KEY,
    HOST,
    MEETING,
    OTHER,
    READ_B,
    READ_CHANGES,
    START,
    TURNS,
    WALL,
    ScriptTestCase,
    WriteTestCase,
    error,
    list_row,
    meeting_raw,
    page,
    reply,
    token,
    tree_state,
    user,
)

KEY = bytes.fromhex(FAKE_KEY)
CREATE = ["review-create", "--topic=Kickoff", "--start=" + START, "--duration=30"]
UPDATE = ["review-update", "--meeting=" + MEETING, "--topic=New topic", "--duration=45"]
FIXED = {
    "alternative_hosts_email_notification": False,
    "auto_recording": "none",
    "email_notification": False,
}
FIXED.update(
    host_video=False,
    join_before_host=False,
    participant_video=False,
    use_pmi=False,
    waiting_room=True,
)
DISCLOSURE = (
    "This creates or changes a real scheduled Zoom meeting. Calendar integrations and account"
    " rules may react, and locked account settings may override the requested ones. This skill"
    " sends no invitation, starts no recording and joins no meeting, but Zoom may still email"
    " users with scheduling privileges about it. A new meeting is shown in your Zoom profile's"
    " time zone, or in UTC when the profile names none; a changed start keeps the meeting's own"
    " time zone. The check before the write is not a lock: a change made in Zoom in between can"
    " be overwritten."
)
CREATE_KEYS = ["action", "after", "before", "confirm", "cut", "daily_cap", "disclosure", "expect"]
CREATE_KEYS += [
    "expires_in_seconds",
    "fields",
    "payload",
    "redacted",
    "review",
    "settings",
    "start_input",
]
CREATE_KEYS = sorted(
    CREATE_KEYS
    + ["start_utc", "target", "text_checks", "write_tail", "writes_today"]
    + ["timezone", "timezone_source"]
)
UPDATE_KEYS = sorted(set(CREATE_KEYS) - {"settings"} | {"notifications"})
RECEIPT_ROW = [
    "created",
    "http_status",
    "kind",
    "meeting_id",
    "receipt",
    "resolution",
    "state",
    "updated",
    "zoom_code",
]


def put_receipt(test, **fields):
    """A receipt file as zoom_write.py writes it, with the given fields changed."""
    store = test.rest.STORE
    value = dict.fromkeys(store.RECEIPT_KEYS)
    value.update(
        schema=store.RECEIPT_SCHEMA, receipt=os.urandom(8).hex(), kind="update", route="user"
    )
    value.update(
        created=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(WALL)), account=ACCOUNT, host=HOST
    )
    value.update(
        key_id=test.rest.MODEL.key_id(KEY),
        meeting_id=MEETING,
        fingerprint="f" * 64,
        payload_sha256="e" * 64,
    )
    value.update(
        fields=["topic"],
        before={},
        after={},
        review="0" * 16,
        review_turn=TURNS[0],
        write_turn=TURNS[1],
    )
    value.update(state="accepted", stage="final", settings_differ=[])
    value["updated"] = value["created"]
    value.update(fields)
    folder = test.state / "receipts"
    folder.mkdir(parents=True, exist_ok=True)
    for path in (test.state.parents[1], test.state.parent, test.state, folder):
        if path.is_dir() and str(path).startswith(str(test.home)):
            os.chmod(str(path), 0o700)
    if not (test.state / "state.key").exists():
        (test.state / "state.key").write_text(os.urandom(32).hex() + "\n")
        os.chmod(str(test.state / "state.key"), 0o600)
    target = folder / (value["receipt"] + ".json")
    target.write_text(json.dumps(value, sort_keys=True, indent=1) + "\n")
    os.chmod(str(target), 0o600)
    return value


class ReviewCreateTests(WriteTestCase):
    def test_a_create_review(self):
        code, envelope, network, text = self.run_review(CREATE, token(), user())
        self.assertEqual(code, 0, text)
        self.assertEqual([path for _, _, path in network.paths()], ["/oauth/token", "/v2/users/me"])
        data = envelope["data"]
        self.assertEqual(sorted(data), CREATE_KEYS)
        payload = {
            "duration": 30,
            "settings": FIXED,
            "start_time": START,
            "timezone": "Europe/Bratislava",
            "topic": "Kickoff",
            "type": 2,
        }
        self.assertEqual(
            (data["action"], data["target"], data["fields"], data["before"]),
            ("create", {"host": HOST}, ["topic", "start_time", "duration"], {}),
        )
        self.assertEqual(
            (data["timezone"], data["timezone_source"]), ("Europe/Bratislava", "profile")
        )
        self.assertEqual(
            (data["payload"], data["settings"], data["after"]),
            (payload, FIXED, {"topic": "Kickoff", "start_time": START, "duration": 30}),
        )
        self.assertEqual(data["expect"], self.rest.MODEL.host_stamp(KEY, ACCOUNT, HOST))
        code_ = self.rest.MODEL.confirm_code(
            KEY, "create", ACCOUNT, HOST, None, payload, data["expect"]
        )
        self.assertEqual(data["confirm"], code_)
        self.assertRegex(data["confirm"], "^[A-Z2-7]{10}$")
        self.assertEqual(
            data["write_tail"],
            [
                "create",
                "--expect=" + data["expect"],
                "--confirm=" + code_,
                "--topic=Kickoff",
                "--start=" + START,
                "--duration=30",
                "--timezone=Europe/Bratislava",
            ],
        )
        self.assertEqual(
            (
                data["expires_in_seconds"],
                data["writes_today"],
                data["daily_cap"],
                data["disclosure"],
            ),
            (900, 0, 20, DISCLOSURE),
        )
        self.assertEqual(
            data["text_checks"],
            {"topic": {"non_ascii": 0, "scripts": ["LATIN"], "mixed_scripts": False}},
        )
        self.assertFalse(envelope["untrusted"])
        records = self.records("reviews")
        self.assertEqual(len(records), 1)
        record = records[0]
        expected = {
            "schema": "branespace.skill.zoom.review.v1",
            "review": data["review"],
            "turn": TURNS[0],
            "kind": "create",
        }
        expected.update(
            route="user",
            account=ACCOUNT,
            host=HOST,
            key_id=self.rest.MODEL.key_id(KEY),
            target=None,
        )
        expected.update(
            fields=data["fields"],
            payload_sha256=self.rest.MODEL.payload_digest(self.state_key(), payload),
            expect=data["expect"],
        )
        expected.update(
            confirm_sha256=self.rest.MODEL.sha256(code_),
            created="2026-09-21T14:13:20Z",
            expires="2026-09-21T14:28:20Z",
        )
        self.assertEqual(record, expected)
        for path in (self.state, self.state / "reviews", self.state / "receipts"):
            self.assertEqual(os.stat(str(path)).st_mode & 0o777, 0o700)
        self.assertEqual(
            sorted(p.name for p in self.state.iterdir()),
            ["receipts", "reviews", "state.key", "state.lock"],
        )
        self.assertNotEqual(
            record["payload_sha256"], self.rest.MODEL.sha256(self.rest.MODEL.canonical(payload))
        )

    def test_a_new_meeting_takes_the_profile_time_zone_or_utc(self):
        for zone, expected in (
            ("America/Argentina/Buenos_Aires", ("America/Argentina/Buenos_Aires", "profile")),
            (None, ("UTC", "default")),
            ("", ("UTC", "default")),
            ("Not a zone", ("UTC", "default")),
            ("../../etc", ("UTC", "default")),
        ):
            code, envelope, network, text = self.run_review(CREATE, token(), user(timezone=zone))
            self.assertEqual(code, 0, text)
            data = envelope["data"]
            self.assertEqual((data["timezone"], data["timezone_source"]), expected, zone)
            self.assertEqual(
                (data["payload"]["timezone"], data["write_tail"][-1]),
                (expected[0], "--timezone=" + expected[0]),
            )

    def test_the_state_key(self):
        self.assertEqual(self.run_review(CREATE, token(), user())[0], 0)
        path = self.state / "state.key"
        raw = path.read_bytes()
        self.assertEqual((len(raw), os.stat(str(path)).st_mode & 0o777), (65, 0o600))
        self.assertRegex(raw.decode("ascii"), "^[0-9a-f]{64}\n$")
        self.assertNotEqual(raw, (self.folder / "local.key").read_bytes(), "apart from local.key")
        digest = self.records("reviews")[0]["payload_sha256"]
        self.assertEqual(self.run_review(CREATE, token(), user(), wall=WALL + 1)[0], 0)
        self.assertEqual(
            (path.read_bytes(), self.records("reviews")[0]["payload_sha256"]), (raw, digest)
        )
        os.chmod(str(path), 0o644)
        self.assertError(self.run_review(CREATE, token(), user()), "state_unsafe", 3)
        path.write_bytes(raw[:-2] + b"\n")
        os.chmod(str(path), 0o600)
        self.assertError(self.run_review(CREATE, token(), user()), "state_unsafe", 3)
        os.unlink(str(path))
        self.assertError(self.run_review(CREATE, token(), user()), "state_unsafe", 3)
        self.assertFalse(path.exists(), "a lost key with records is never made again")

    def test_offsets_agenda_and_text_checks(self):
        offset = time.strftime("%Y-%m-%dT%H:%M:%S+02:00", time.gmtime(WALL + 7 * 86400 + 7200))
        word = "".join(map(chr, (0x43E, 0x43F, 0x43B, 0x430, 0x442, 0x430)))
        topic = "Payment " + word + " caf" + chr(0xE9)
        argv = [
            "review-create",
            "--topic=" + topic,
            "--agenda=  Line one\nLine two  ",
            "--start=" + offset,
            "--duration=30",
        ]
        code, envelope, network, text = self.run_review(argv, token(), user())
        data = envelope["data"]
        self.assertEqual(
            (data["start_input"], data["start_utc"], data["payload"]["start_time"]),
            (offset, START, START),
        )
        self.assertEqual(data["payload"]["agenda"], "  Line one\nLine two  ")
        self.assertEqual(
            data["text_checks"]["topic"],
            {"non_ascii": 7, "scripts": ["CYRILLIC", "LATIN"], "mixed_scripts": True},
        )
        self.assertEqual(data["text_checks"]["agenda"]["mixed_scripts"], False)
        self.assertEqual(
            data["write_tail"][3:],
            [
                "--topic=" + topic,
                "--agenda=  Line one\nLine two  ",
                "--start=" + offset,
                "--duration=30",
                "--timezone=Europe/Bratislava",
            ],
        )
        self.assertIn("\\u0430", text)

    def test_reviews_use_only_the_read_app_and_need_the_turn_folder(self):
        os.unlink(str(self.folder / "write.json"))
        self.assertEqual(self.run_review(CREATE, token(), user())[0], 0)
        result = self.run_review(
            CREATE, cwd=str(self.temp), script=str(self.turns[0].skill / "zoom_review.py")
        )
        self.assertError(result, "bad_cwd", 2)
        self.write_file("read.json", READ_B)
        self.assertEqual(
            self.run_review(CREATE, token(), user())[0], 0, "a route B read app may review"
        )

    def test_records_are_replaced_capped_and_expired(self):
        for index in range(21):
            argv = [
                "review-create",
                f"--topic=Topic {index}",
                "--start=" + START,
                "--duration=30",
            ]
            self.assertEqual(self.run_review(argv, token(), user(), wall=WALL + index)[0], 0)
        records = self.records("reviews")
        self.assertEqual(len(records), 20)
        self.assertNotIn("2026-09-21T14:13:20Z", [r["created"] for r in records], "the oldest goes")
        self.assertEqual(self.run_review(CREATE, token(), user(), wall=WALL + 30)[0], 0)
        self.assertEqual(self.run_review(CREATE, token(), user(), wall=WALL + 31)[0], 0)
        self.assertEqual(
            len([r for r in self.records("reviews") if r["created"] >= "2026-09-21T14:13:50Z"]),
            1,
            "same key replaced",
        )
        self.assertEqual(self.run_review(CREATE, token(), user(), wall=WALL + 1000)[0], 0)
        self.assertEqual(len(self.records("reviews")), 1, "expired records are dropped")

    def test_early_refusals_read_the_receipts_without_changing_them(self):
        blocking = put_receipt(self, state="dispatching", stage="dispatch")
        before = tree_state(self.state / "receipts")
        result = self.run_review(CREATE, token(), user())
        self.assertError(result, "writes_blocked", 11)
        self.assertEqual(result[1]["error"]["receipts"], [blocking["receipt"]])
        self.assertEqual(tree_state(self.state / "receipts"), before, "a review never settles")
        self.assertEqual(self.records("reviews"), [])
        os.unlink(str(self.state / "receipts" / (blocking["receipt"] + ".json")))
        put_receipt(self, account="OtherAccount", state="outcome_unknown")
        put_receipt(self, host=OTHER, state="outcome_unknown")
        self.assertEqual(self.run_review(CREATE, token(), user())[0], 0, "other hosts do not block")
        (self.state / "cooldown.json").write_text(json.dumps({ACCOUNT + "/" + HOST: WALL + 30}))
        os.chmod(str(self.state / "cooldown.json"), 0o600)
        result = self.run_review(CREATE, token(), user())
        self.assertError(result, "cooldown_active", 7)
        self.assertEqual(result[1]["error"]["retry_after_seconds"], 30)
        os.unlink(str(self.state / "cooldown.json"))
        for _ in range(20):
            put_receipt(self, state="accepted")
        result = self.run_review(CREATE, token(), user())
        self.assertError(result, "daily_cap_reached", 7)
        self.assertEqual(
            (result[1]["error"]["writes_today"], result[1]["error"]["daily_cap"]), (20, 20)
        )

    def test_unsafe_state_folders(self):
        self.state.parent.mkdir(parents=True, mode=0o700)
        os.symlink(str(self.temp), str(self.state))
        self.assertError(self.run_review(CREATE, token(), user()), "state_unsafe", 3)
        os.unlink(str(self.state))
        self.state.mkdir(mode=0o755)
        self.assertError(self.run_review(CREATE, token(), user()), "state_unsafe", 3)


class ReviewUpdateTests(WriteTestCase):
    def update_review(self, raw=None, argv=UPDATE, **hooks):
        raw = meeting_raw() if raw is None else raw
        return self.run_review(argv, token(), user(), reply(raw), **hooks)

    def test_an_update_review(self):
        settings = dict(meeting_raw()["settings"], email_notification=True)
        raw = meeting_raw(settings=settings, timezone="America/New_York")
        code, envelope, network, text = self.update_review(raw)
        self.assertEqual(code, 0, text)
        data = envelope["data"]
        self.assertEqual(sorted(data), UPDATE_KEYS)
        self.assertEqual(
            (data["timezone"], data["timezone_source"]), ("America/New_York", "meeting")
        )
        self.assertEqual(
            data["target"],
            {
                "id": MEETING,
                "topic": "Planning review",
                "start_time": raw["start_time"],
                "status": "waiting",
            },
        )
        self.assertEqual(
            (data["fields"], data["before"], data["after"]),
            (
                ["topic", "duration"],
                {"topic": "Planning review", "duration": 30},
                {"topic": "New topic", "duration": 45},
            ),
        )
        self.assertEqual(
            (data["payload"], data["notifications"], envelope["untrusted"]),
            ({"topic": "New topic", "duration": 45}, True, True),
        )
        self.assertEqual(data["expect"], self.rest.MODEL.meeting_stamp(KEY, raw))
        self.assertEqual(
            data["write_tail"],
            [
                "update",
                "--meeting=" + MEETING,
                "--expect=" + data["expect"],
                "--confirm=" + data["confirm"],
                "--topic=New topic",
                "--duration=45",
            ],
        )
        self.assertEqual(self.records("reviews")[0]["target"], MEETING)
        settings = dict(meeting_raw()["settings"])
        settings.pop("email_notification")
        self.assertIsNone(
            self.update_review(meeting_raw(settings=settings))[1]["data"]["notifications"]
        )

    def test_bounded_before_values(self):
        topic = chr(0x4E2D) * 40 + "T" * 300
        agenda = "Passcode: 123456 " + chr(0x1F600) * 30 + "x" * 9000
        argv = [
            "review-update",
            "--meeting=" + MEETING,
            "--topic=Short",
            "--agenda=New agenda",
            "--start=" + START,
        ]
        code, envelope, network, text = self.update_review(
            meeting_raw(topic=topic, agenda=agenda), argv=argv
        )
        self.assertEqual(code, 0, text)
        before = envelope["data"]["before"]
        printed = json.dumps(before["topic"])[1:-1]
        self.assertLessEqual(len(printed), 200)
        self.assertEqual(before["topic"], chr(0x4E2D) * 33)
        self.assertEqual(before["agenda"]["chars"], len(agenda))
        shown = json.dumps(before["agenda"]["begins"])[1:-1]
        self.assertLessEqual(len(shown), 120)
        self.assertTrue(before["agenda"]["begins"].startswith("Passcode: [removed] "))
        self.assertTrue(shown.endswith("\\ude00"), "a surrogate pair is never split")
        self.assertEqual(before["start_time"], meeting_raw()["start_time"])
        self.assertEqual(
            sorted(envelope["data"]["cut"]), ["before.agenda", "before.topic", "target.topic"]
        )
        self.assertEqual(sorted(envelope["data"]["redacted"]), ["before.agenda"])
        self.assertLess(len(text), 12000)

    def test_refusals(self):
        self.assertError(self.update_review(meeting_raw(host_id=OTHER)), "outside_host", 6)
        self.assertError(self.update_review(meeting_raw(number="81234567891")), "bad_response", 1)
        for fields, reasons in (
            ({"type": 3}, ["not_scheduled"]),
            ({"recurrence": {"type": 1}}, ["recurring"]),
            ({"settings": dict(meeting_raw()["settings"], use_pmi=True)}, ["pmi"]),
            ({"status": "started"}, ["not_waiting"]),
            (
                {"settings": dict(meeting_raw()["settings"], alternative_hosts="x@example.com")},
                ["has_alternative_hosts"],
            ),
            ({"start_time": "2026-09-21T14:16:00Z"}, ["starts_soon"]),
        ):
            result = self.update_review(meeting_raw(**fields))
            self.assertError(result, "not_writable", 2)
            self.assertEqual(result[1]["error"]["reasons"], reasons)
        same = ["review-update", "--meeting=" + MEETING, "--topic=Planning review", "--duration=30"]
        self.assertError(self.update_review(argv=same), "no_change", 2)
        start = meeting_raw()["start_time"].replace("Z", "+00:00")
        self.assertError(
            self.update_review(argv=["review-update", "--meeting=" + MEETING, "--start=" + start]),
            "no_change",
            2,
        )
        clear = ["review-update", "--meeting=" + MEETING, "--agenda="]
        self.assertError(self.update_review(meeting_raw(agenda=None), argv=clear), "no_change", 2)
        self.assertEqual(self.update_review(argv=clear)[1]["data"]["payload"], {"agenda": ""})
        self.assertEqual(self.records("reviews")[-1]["fields"], ["agenda"])
        self.assertError(
            self.run_review(UPDATE, token(), user(), error(404, 3001)), "meeting_not_found", 6
        )
        self.assertError(
            self.run_review(UPDATE, token(scope="user:read:user"), allowed=READ_CHANGES),
            "scope_missing",
            4,
        )

    def test_start_changes_send_utc_and_keep_the_time_zone(self):
        argv = ["review-update", "--meeting=" + MEETING, "--start=" + START]
        data = self.update_review(meeting_raw(timezone="Asia/Tokyo"), argv=argv)[1]["data"]
        self.assertEqual(data["payload"], {"start_time": START}, "an update never sends a zone")
        self.assertEqual((data["timezone"], data["timezone_source"]), ("Asia/Tokyo", "meeting"))
        self.assertEqual(data["write_tail"][-1], "--start=" + START)
        self.assertEqual(
            (data["fields"], data["before"]),
            (["start_time"], {"start_time": meeting_raw()["start_time"]}),
        )


class ReceiptsTests(WriteTestCase):
    def test_receipts_list_without_network_or_credentials(self):
        os.unlink(str(self.folder / "read.json"))
        code, envelope, network, text = self.run_review(["receipts"])
        self.assertEqual(
            (code, envelope["data"]), (0, {"rows": [], "unresolved": 0, "state_folder": "missing"})
        )
        self.assertFalse(self.state.exists())
        made = [
            put_receipt(self, created=f"2026-09-21T14:{n:02d}:00Z", state="accepted")
            for n in range(55)
        ]
        made.append(put_receipt(self, created="2026-09-21T15:00:00Z", state="outcome_unknown"))
        code, envelope, network, text = self.run_review(["receipts"])
        data = envelope["data"]
        self.assertEqual(
            (len(data["rows"]), data["unresolved"], data["state_folder"]), (50, 1, "ok")
        )
        self.assertEqual(sorted(data["rows"][0]), RECEIPT_ROW)
        self.assertEqual(data["rows"][0]["receipt"], made[-1]["receipt"], "newest first")
        self.assertEqual((network.requests, envelope["untrusted"]), ([], False))
        self.assertNotIn("fingerprint", text)

    def test_a_damaged_receipt_is_unreadable(self):
        value = put_receipt(self)
        path = self.state / "receipts" / (value["receipt"] + ".json")
        path.write_text(json.dumps(dict(value, extra=1)))
        self.assertError(self.run_review(["receipts"]), "receipt_unreadable", 3)
        path.write_text(json.dumps(dict(value, receipt="0" * 16)))
        self.assertError(self.run_review(["receipts"]), "receipt_unreadable", 3)
        os.chmod(str(path), 0o644)
        self.assertError(self.run_review(["receipts"]), "receipt_unreadable", 3)


class ReconcileTests(WriteTestCase):
    def reconcile(self, receipt, *steps, **hooks):
        before = tree_state(self.state)
        result = self.run_review(
            ["reconcile", "--receipt=" + receipt["receipt"]], *steps, allowed=READ_CHANGES, **hooks
        )
        self.assertEqual(tree_state(self.state), before, "reconcile writes nothing")
        return result

    def digests(self, **values):
        return {
            name: self.rest.MODEL.value_digest(KEY, name, value) for name, value in values.items()
        }

    def test_update_verdicts(self):
        raw = meeting_raw(topic="After", duration=45)
        receipt = put_receipt(
            self,
            fields=["topic", "duration"],
            after=self.digests(topic="After", duration=45),
            before=self.digests(topic="Before", duration=30),
            state="outcome_unknown",
        )
        code, envelope, network, text = self.reconcile(receipt, token(), user(), reply(raw))
        self.assertEqual(code, 0, text)
        data = envelope["data"]
        self.assertEqual(
            (data["verdict"], data["reason"], data["meeting_ids"]),
            ("matches_after", None, [MEETING]),
        )
        self.assertEqual(sorted(data["receipt"]), RECEIPT_ROW)
        self.assertTrue(data["note"].startswith("A match shows the value is there now"))
        self.assertNotIn("After", text, "no Zoom text is printed")
        for meeting, verdict, reason in (
            (meeting_raw(topic="Before", duration=30), "matches_before", None),
            (meeting_raw(topic="After", duration=30), "cannot_tell", "mixed"),
        ):
            data = self.reconcile(receipt, token(), user(), reply(meeting))[1]["data"]
            self.assertEqual((data["verdict"], data["reason"]), (verdict, reason))
        data = self.reconcile(receipt, token(), user(), error(404, 3001))[1]["data"]
        self.assertEqual(
            (data["verdict"], data["reason"], data["meeting_ids"]),
            ("cannot_tell", "meeting_gone", []),
        )
        data = self.reconcile(receipt, token(), user(), reply(meeting_raw(host_id=OTHER)))[1][
            "data"
        ]
        self.assertEqual((data["verdict"], data["reason"]), ("cannot_tell", "other_host"))
        self.assertError(
            self.reconcile(receipt, token(), user(), error(500)), "zoom_unavailable", 8
        )

    def test_create_verdicts(self):
        match = self.digests(topic="Kickoff", start_time=START, duration=30)
        receipt = put_receipt(
            self,
            kind="create",
            meeting_id=None,
            match=match,
            state="accepted_unverified",
            created="2026-09-21T14:13:20Z",
        )
        hit = list_row(
            "81234567001",
            topic="Kickoff",
            start_time=START,
            duration=30,
            created_at="2026-09-21T14:12:00Z",
        )
        old = list_row(
            "81234567002",
            topic="Kickoff",
            start_time=START,
            duration=30,
            created_at="2026-09-21T14:00:00Z",
        )
        other = list_row(
            "81234567003",
            topic="Kickoff",
            start_time=START,
            duration=45,
            created_at="2026-09-21T14:14:00Z",
        )
        code, envelope, network, text = self.reconcile(
            receipt, token(), user(), page([hit, old, other])
        )
        self.assertEqual(
            (envelope["data"]["verdict"], envelope["data"]["meeting_ids"]),
            ("found", ["81234567001"]),
        )
        self.assertEqual(
            network.requests[2]["target"], "/v2/users/me/meetings?type=scheduled&page_size=30"
        )
        twice = list_row(
            "81234567004",
            topic="Kickoff",
            start_time=START,
            duration=30,
            created_at="2026-09-21T14:15:00Z",
        )
        data = self.reconcile(receipt, token(), user(), page([hit], token_="p2"), page([twice]))[1][
            "data"
        ]
        self.assertEqual(
            (data["verdict"], data["meeting_ids"]),
            ("found_several", ["81234567001", "81234567004"]),
        )
        data = self.reconcile(receipt, token(), user(), page([old, other]))[1]["data"]
        self.assertEqual((data["verdict"], data["reason"]), ("not_seen", None))
        pages = [page([other], token_=f"p{n}") for n in range(5)]
        data = self.reconcile(receipt, token(), user(), *pages)[1]["data"]
        self.assertEqual((data["verdict"], data["reason"]), ("cannot_tell", "listing_incomplete"))

    def test_a_new_key_or_an_unknown_receipt(self):
        receipt = put_receipt(self, state="outcome_unknown")
        self.write_file("local.key", ("c7" * 32 + "\n").encode())
        code, envelope, network, text = self.reconcile(receipt)
        self.assertEqual(
            (envelope["data"]["verdict"], envelope["data"]["reason"], network.requests),
            ("cannot_tell", "key_changed", []),
        )
        os.unlink(str(self.folder / "local.key"))
        self.assertEqual(self.reconcile(receipt)[1]["data"]["reason"], "key_changed")
        self.assertError(self.reconcile(dict(receipt, receipt="0" * 16)), "unknown_receipt", 3)


class ReviewRefusalTests(ScriptTestCase):
    def test_a_missing_state_folder_makes_reconcile_unknown(self):
        result = self.run_script("review", ["reconcile", "--receipt=" + "1" * 16])
        self.assertError(result, "unknown_receipt", 3)
        self.assertEqual(result[2].requests, [])
