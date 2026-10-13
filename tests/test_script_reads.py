"""whoami and the six reads: projections, redaction, identity, paging and the output budget."""

from __future__ import annotations

import json

from tests.fakes import (
    ACCOUNT,
    EMAIL,
    FAKE_KEY,
    HOST,
    MEETING,
    OTHER,
    READ_A,
    READ_B,
    SESSION,
    WALL,
    FakeClock,
    FakeNetwork,
    ScriptTestCase,
    error,
    list_row,
    meeting_raw,
    page,
    recording_file,
    reply,
    session_raw,
    token,
    user,
)

KEY = bytes.fromhex(FAKE_KEY)
ROW_KEYS = sorted(
    ["id", "topic", "type", "start_time", "duration", "timezone", "created_at"]
    + ["agenda_preview", "pmi_meeting", "cut", "redacted"]
)
MEETING_KEYS = [
    "id",
    "uuid",
    "topic",
    "agenda",
    "type",
    "status",
    "start_time",
    "duration",
    "timezone",
]
MEETING_KEYS += [
    "created_at",
    "pmi_meeting",
    "recurring",
    "has_passcode",
    "settings",
    "occurrences",
]
MEETING_KEYS = sorted(
    MEETING_KEYS + ["occurrences_truncated", "writable", "not_writable", "stamp", "cut", "redacted"]
)
SETTINGS = sorted(
    [
        "waiting_room",
        "join_before_host",
        "auto_recording",
        "meeting_authentication",
        "host_video",
        "participant_video",
    ]
)
RECORDING_KEYS = [
    "uuid",
    "meeting_id",
    "topic",
    "start_time",
    "duration",
    "recording_count",
    "total_size",
]
RECORDING_KEYS = sorted(RECORDING_KEYS + ["file_types", "has_transcript", "cut", "redacted"])
FILE_KEYS = [
    "id",
    "file_type",
    "file_extension",
    "recording_type",
    "status",
    "file_size",
    "recording_start",
]
FILE_KEYS = sorted(FILE_KEYS + ["recording_end", "readable", "reason"])
NEVER_KEYS = (
    "start_url",
    "join_url",
    "password",
    "encrypted_password",
    "h323_password",
    "pstn_password",
)
NEVER_KEYS += (
    "registration_url",
    "share_url",
    "recording_play_passcode",
    "download_url",
    "play_url",
)
NEVER_KEYS += (
    "download_access_token",
    "file_path",
    "host_email",
    "email",
    "alternative_hosts",
    "pic_url",
)
NEVER_KEYS += ("personal_meeting_url", "vanity_url", "phone_number", "jid", "tracking_fields")
NEVER_KEYS += (
    "global_dial_in_numbers",
    "pmi",
    "host_id",
    "account_id_of_row",
    "use_pmi",
    "approval_type",
)
SECRETS = {
    "password": "PW-NEVER-1",
    "encrypted_password": "PW-NEVER-2",
    "h323_password": "PW-NEVER-3",
}
SECRETS["pstn_password"] = "PW-NEVER-4"
VECTORS = (
    ("Join https://us06web.zoom.us/j/81234567890?pwd=AbC1 now", "Join [zoom address removed] now"),
    ("81234567890.123456@zoomcrc.com", "[zoom address removed]"),
    ("Passcode: 123456", "Passcode: [removed]"),
    ("+16465588656,,81234567890#,,,,*123456# US", "+16465588656,,81234567890#,,,,*[removed]# US"),
    ("https://example.com/x?token=abc&b=1", "https://example.com/x?token=[removed]&b=1"),
    ("evilzoom.us/j/1", "evilzoom.us/j/1"),
)


def never_printed(test, text):
    for key in NEVER_KEYS:
        test.assertNotIn('"' + key + '"', text)
    for value in list(SECRETS.values()) + [
        "FAKEJOINPWD",
        "FAKE-ZAK",
        "FAKEENCRYPTED",
        "FAKEPMIPWD",
        EMAIL,
        "pic.png",
    ]:
        test.assertNotIn(value, text)


class ScrubTests(ScriptTestCase):
    def test_the_pinned_vectors(self):
        for raw, clean in VECTORS:
            self.assertEqual(self.rest.MODEL.scrub(raw), clean, raw)
        more = (
            ("zoom.us", "[zoom address removed]"),
            (
                "see ZOOM.US/j/1 and x.zoomgov.com",
                "see [zoom address removed] and [zoom address removed]",
            ),
            ("mail me@zoom.com.", "mail [zoom address removed]"),
            (
                "pwd=abc tk=def zak=ghi access_token=jkl",
                "pwd=[removed] tk=[removed] zak=[removed] access_token=[removed]",
            ),
            ("my_pwd=keep", "my_pwd=keep"),
            ("PASSWORD = s3cr3t!", "PASSWORD = [removed]"),
            ("*12# and *12345678901234567#", "*12# and *12345678901234567#"),
            ("*1234# and *123#", "*[removed]# and *123#"),
            ("dial *1234567890123456#", "dial *[removed]#"),
            ("notzoom.usx", "notzoom.usx"),
        )
        for raw, clean in more:
            self.assertEqual(self.rest.MODEL.scrub(raw), clean, raw)

    def test_uuid_double_encoding_vectors(self):
        path = self.rest.MODEL.uuid_path
        self.assertEqual(path("/ajXp112QmuoKj4854875=="), "%252FajXp112QmuoKj4854875%253D%253D")
        self.assertEqual(path("ab//cd+e=="), "ab%252F%252Fcd%252Be%253D%253D")
        self.assertEqual(path("abc+/de=="), "abc%2B%2Fde%3D%3D")
        self.assertEqual(path("plainuuid"), "plainuuid")


class WhoamiTests(ScriptTestCase):
    def test_whoami_keys(self):
        code, envelope, network, text = self.run_rest(["whoami"], *self.read_flow())
        self.assertEqual(code, 0, text)
        data = envelope["data"]
        expected = [
            "account_id",
            "api_url_kind",
            "app",
            "commands",
            "host",
            "refresh_rotated",
            "route",
            "scopes",
            "token_lifetime_seconds",
        ]
        self.assertEqual(sorted(data), expected)
        self.assertEqual(
            sorted(data["host"]), ["display_name", "id", "pinned_by", "status", "timezone", "type"]
        )
        self.assertEqual(
            (data["token_lifetime_seconds"], envelope["untrusted"], envelope["coverage"]),
            (3599, True, None),
        )
        never_printed(self, text)
        self.write_file("read.json", dict(READ_B, host_user=EMAIL))
        code, envelope, network, text = self.run_rest(["whoami"], *self.read_flow())
        self.assertEqual(
            (envelope["data"]["host"]["pinned_by"], envelope["data"]["refresh_rotated"]),
            ("email", None),
        )
        self.assertNotIn(EMAIL, text, "the pinned email is never printed")


class MeetingTests(ScriptTestCase):
    def meeting(self, raw, **hooks):
        return self.run_rest(
            ["meeting", "--meeting=" + MEETING], *self.read_flow(reply(raw)), **hooks
        )

    def test_one_meeting_prints_only_its_allow_list(self):
        raw = meeting_raw(**SECRETS)
        code, envelope, network, text = self.meeting(raw)
        self.assertEqual(code, 0, text)
        row = envelope["data"]["meeting"]
        self.assertEqual(
            (sorted(envelope["data"]), sorted(row), sorted(row["settings"])),
            (["meeting"], MEETING_KEYS, SETTINGS),
        )
        self.assertEqual(
            (row["id"], row["topic"], row["has_passcode"], row["pmi_meeting"]),
            (MEETING, "Planning review", True, False),
        )
        self.assertEqual(
            (row["writable"], row["not_writable"], row["cut"], row["redacted"]), (True, [], [], [])
        )
        self.assertRegex(row["stamp"], "^m-[0-9a-f]{32}$")
        self.assertEqual(row["stamp"], self.rest.MODEL.meeting_stamp(KEY, raw))
        self.assertTrue(envelope["untrusted"])
        never_printed(self, text)

    def test_reasons_a_meeting_is_not_writable(self):
        for fields, reasons in (
            ({"type": 8, "recurrence": {"type": 1}}, ["not_scheduled", "recurring"]),
            ({"settings": dict(meeting_raw()["settings"], use_pmi=True)}, ["pmi"]),
            ({"pmi": MEETING}, ["pmi"]),
            ({"status": "started"}, ["not_waiting"]),
            (
                {"settings": dict(meeting_raw()["settings"], alternative_hosts="a@example.com")},
                ["has_alternative_hosts"],
            ),
            ({"start_time": "2026-09-21T14:15:00Z"}, ["starts_soon"]),
            ({"start_time": None}, ["starts_soon"]),
            (
                {
                    "occurrences": [
                        {
                            "occurrence_id": 1,
                            "start_time": "2026-10-01T10:00:00Z",
                            "status": "available",
                        }
                    ]
                },
                ["recurring"],
            ),
        ):
            code, envelope, network, text = self.meeting(meeting_raw(**fields))
            self.assertEqual(code, 0, text)
            row = envelope["data"]["meeting"]
            self.assertEqual((row["writable"], row["not_writable"]), (False, reasons), fields)
            self.assertNotIn("a@example.com", text)
        host = user(pmi=int(MEETING))
        result = self.run_rest(
            ["meeting", "--meeting=" + MEETING], token(), host, reply(meeting_raw())
        )
        self.assertEqual(
            result[1]["data"]["meeting"]["not_writable"], ["pmi"], "the host's own PMI"
        )

    def test_occurrences_are_bounded(self):
        items = [
            {
                "occurrence_id": str(1000 + n),
                "start_time": "2026-10-01T10:00:00Z",
                "duration": 30,
                "status": "available",
                "extra": "x",
            }
            for n in range(51)
        ]
        row = self.meeting(meeting_raw(occurrences=items))[1]["data"]["meeting"]
        self.assertEqual((len(row["occurrences"]), row["occurrences_truncated"]), (50, True))
        self.assertEqual(
            sorted(row["occurrences"][0]), ["duration", "occurrence_id", "start_time", "status"]
        )

    def test_long_text_is_cut_and_named_and_bidi_characters_are_escaped(self):
        topic = "T" * 2001
        agenda = "rlo " + chr(0x202E) + " " + "A" * 6100
        code, envelope, network, text = self.meeting(meeting_raw(topic=topic, agenda=agenda))
        row = envelope["data"]["meeting"]
        self.assertEqual(
            (len(row["topic"]), len(row["agenda"]), sorted(row["cut"])),
            (2000, 6000, ["agenda", "topic"]),
        )
        self.assertIn("\\u202e", text)
        self.assertNotIn(chr(0x202E), text)

    def test_text_is_scrubbed_but_the_stamp_uses_the_raw_value(self):
        first = meeting_raw(
            agenda="Join https://us06web.zoom.us/j/1?pwd=AAA Passcode: 111111",
            topic="Call zoom.us now",
        )
        second = meeting_raw(
            agenda="Join https://us06web.zoom.us/j/1?pwd=BBB Passcode: 222222",
            topic="Call zoom.us now",
        )
        one, two = (
            self.meeting(first)[1]["data"]["meeting"],
            self.meeting(second)[1]["data"]["meeting"],
        )
        self.assertEqual(one["agenda"], "Join [zoom address removed] Passcode: [removed]")
        self.assertEqual(
            (one["topic"], sorted(one["redacted"])),
            ("Call [zoom address removed] now", ["agenda", "topic"]),
        )
        self.assertEqual(one["agenda"], two["agenda"])
        self.assertNotEqual(one["stamp"], two["stamp"], "a passcode change changes the stamp")
        self.assertNotIn("AAA", json.dumps(one))

    def test_other_hosts_meetings_print_nothing(self):
        for raw in (
            meeting_raw(host_id=OTHER, topic="Secret plan"),
            meeting_raw(host_id=None, topic="Secret plan"),
        ):
            result = self.meeting(raw)
            self.assertError(result, "outside_host", 6)
            self.assertNotIn("Secret plan", result[3])
        self.assertError(self.meeting(meeting_raw(number="81234567891")), "bad_response", 1)
        self.assertError(self.meeting(meeting_raw(topic=12)), "bad_response", 1)
        self.assertError(self.meeting(meeting_raw(timezone="x" * 65)), "bad_response", 1)
        self.assertError(self.meeting(meeting_raw(duration=-1)), "bad_response", 1)
        self.assertError(self.meeting(meeting_raw(uuid="bad uuid")), "bad_response", 1)


class SessionsTests(ScriptTestCase):
    def test_sessions_check_the_meeting_host_first(self):
        instances = {
            "meetings": [
                {
                    "uuid": "Session" + str(n) + "uuid==",
                    "start_time": f"2026-09-0{n + 1}T10:00:00Z",
                }
                for n in range(3)
            ]
        }
        code, envelope, network, text = self.run_rest(
            ["sessions", "--meeting=" + MEETING],
            *self.read_flow(reply(meeting_raw()), reply(instances)),
        )
        self.assertEqual(code, 0, text)
        data = envelope["data"]
        self.assertEqual(
            (data["meeting_id"], len(data["sessions"]), data["truncated"]), (MEETING, 3, False)
        )
        self.assertEqual(sorted(data["sessions"][0]), ["start_time", "uuid"])
        self.assertEqual(
            network.paths()[-1],
            ("api.zoom.us", "GET", "/v2/past_meetings/" + MEETING + "/instances"),
        )
        self.assertNotIn("Planning review", text, "the A3 reply is only a host check")
        result = self.run_rest(
            ["sessions", "--meeting=" + MEETING], *self.read_flow(reply(meeting_raw(host_id=OTHER)))
        )
        self.assertError(result, "outside_host", 6)
        self.assertEqual(len(result[2].requests), 3)
        many = {
            "meetings": [{"uuid": f"Session{n:04d}uuid", "start_time": None} for n in range(301)]
        }
        data = self.run_rest(
            ["sessions", "--meeting=" + MEETING], *self.read_flow(reply(meeting_raw()), reply(many))
        )[1]["data"]
        self.assertEqual((len(data["sessions"]), data["truncated"]), (300, True))


class ListingTests(ScriptTestCase):
    def rows(self, count, start=0, **fields):
        return [list_row(str(81234560000 + start + n), **fields) for n in range(count)]

    def test_one_page_of_meetings(self):
        code, envelope, network, text = self.run_rest(
            ["meetings"],
            *self.read_flow(
                page(self.rows(3, join_url="https://us06web.zoom.us/j/1?pwd=FAKEJOINPWD"))
            ),
        )
        self.assertEqual(code, 0, text)
        data = envelope["data"]
        self.assertEqual(
            (data["type"], data["page"], data["pages_fetched"], len(data["rows"])),
            ("scheduled", 1, 1, 3),
        )
        self.assertEqual(sorted(data["rows"][0]), ROW_KEYS)
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "none"))
        self.assertIn("never instant meetings", envelope["coverage"])
        self.assertEqual(
            network.requests[2]["target"], "/v2/users/me/meetings?type=scheduled&page_size=30"
        )
        never_printed(self, text)
        code, envelope, network, text = self.run_rest(
            ["meetings", "--type=upcoming"], *self.read_flow(page([]))
        )
        self.assertEqual(
            network.requests[2]["target"], "/v2/users/me/meetings?type=upcoming&page_size=30"
        )
        self.assertIn("at most 6 months ahead", envelope["coverage"])

    def test_previews_are_cut_and_scrubbed(self):
        rows = self.rows(1, agenda="Passcode: 999999 " + "a" * 400, topic="Join zoom.us/j/1")
        row = self.run_rest(["meetings"], *self.read_flow(page(rows)))[1]["data"]["rows"][0]
        self.assertEqual(
            (len(row["agenda_preview"]), row["cut"], sorted(row["redacted"])),
            (300, ["agenda_preview"], ["agenda_preview", "topic"]),
        )
        self.assertTrue(row["agenda_preview"].startswith("Passcode: [removed] aaa"))

    def test_foreign_rows_refuse_the_page_and_rows_without_a_host_pass(self):
        rows = self.rows(2)
        rows[1]["host_id"] = OTHER
        self.assertError(
            self.run_rest(["meetings"], *self.read_flow(page(rows))), "bad_response", 1
        )
        rows[1].pop("host_id")
        self.assertEqual(self.run_rest(["meetings"], *self.read_flow(page(rows)))[0], 0)
        self.assertError(
            self.run_rest(["meetings"], *self.read_flow(page(self.rows(31)))), "bad_response", 1
        )
        self.assertError(
            self.run_rest(["meetings"], *self.read_flow(page([], token_="bad token"))),
            "bad_response",
            1,
        )

    def test_signed_next_continues_with_zoom_token(self):
        first = self.run_rest(
            ["meetings"], *self.read_flow(page(self.rows(2), token_="zoom-token-2"))
        )[1]
        self.assertEqual(first["next_status"], "more")
        self.assertRegex(first["next"], r"^meetings-2\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]{22}$")
        self.assertNotIn("zoom-token-2", json.dumps(first["data"]))
        code, envelope, network, text = self.run_rest(
            ["meetings", "--next=" + first["next"]],
            *self.read_flow(page(self.rows(1, 50))),
            wall=lambda: WALL + 700,
        )
        self.assertEqual(code, 0, text)
        self.assertEqual(
            network.requests[2]["target"],
            "/v2/users/me/meetings?type=scheduled&page_size=30&next_page_token=zoom-token-2",
        )
        self.assertEqual((envelope["data"]["page"], envelope["next_status"]), (2, "none"))

    def test_forged_expired_and_foreign_next_values(self):
        value = self.run_rest(["meetings"], *self.read_flow(page(self.rows(1), token_="t2")))[1][
            "next"
        ]
        head, payload, tag = value.split(".")
        for forged in (
            head + "." + payload + "." + ("A" if tag[0] != "A" else "B") + tag[1:],
            head + "." + payload[:-2] + "." + tag,
        ):
            result = self.run_rest(["meetings", "--next=" + forged])
            self.assertError(result, "next_invalid", 2)
            self.assertEqual(result[2].requests, [], "checked before any request")
        for wall in (WALL + 721, WALL - 61):
            result = self.run_rest(["meetings", "--next=" + value], wall=lambda wall=wall: wall)
            self.assertError(result, "next_expired", 2)
            self.assertEqual(result[2].requests, [])
        self.assertEqual(
            self.run_rest(
                ["meetings", "--next=" + value], *self.read_flow(page([])), wall=lambda: WALL - 60
            )[0],
            0,
        )
        self.write_file("read.json", dict(READ_A, user_id=OTHER))
        result = self.run_rest(["meetings", "--next=" + value], token(), user(identifier=OTHER))
        self.assertError(result, "next_invalid", 2)
        self.assertEqual(len(result[2].requests), 2)
        self.write_file("read.json", READ_B)
        self.assertError(
            self.run_rest(["meetings", "--next=" + value], token(), user()), "next_invalid", 2
        )
        self.write_file("read.json", READ_A)
        self.write_file("local.key", ("b6" * 32 + "\n").encode())
        self.assertError(self.run_rest(["meetings", "--next=" + value]), "next_invalid", 2)

    def test_a_validly_signed_page_six_is_refused(self):
        model = self.rest.MODEL
        state = {
            "v": 1,
            "k": "meetings",
            "r": "user",
            "a": model.value_digest(KEY, "account", ACCOUNT),
            "h": model.value_digest(KEY, "host", HOST),
        }
        state.update(q={"type": "scheduled"}, p=6, z="t6", u=[], t=WALL)
        result = self.run_rest(["meetings", "--next=" + model.sign_next(KEY, "meetings-6", state)])
        self.assertError(result, "bad_arguments", 2)
        state["p"] = 5
        five = model.sign_next(KEY, "meetings-5", state)
        code, envelope, network, text = self.run_rest(
            ["meetings", "--next=" + five], *self.read_flow(page(self.rows(1), token_="t7"))
        )
        self.assertEqual((code, envelope["next"], envelope["next_status"]), (0, None, "window_end"))
        mismatch = model.sign_next(KEY, "meetings-4", dict(state, p=3))
        self.assertError(self.run_rest(["meetings", "--next=" + mismatch]), "next_invalid", 2)

    def test_five_pages_in_one_command(self):
        pages = [page(self.rows(30, 100 * n), token_=f"tok-{n + 2}") for n in range(5)]
        code, envelope, network, text = self.run_rest(
            ["meetings", "--pages=5"], *self.read_flow(*pages)
        )
        self.assertEqual(code, 0, text)
        self.assertEqual(
            (
                len(network.requests),
                envelope["data"]["pages_fetched"],
                len(envelope["data"]["rows"]),
            ),
            (7, 5, 150),
        )
        self.assertEqual((envelope["next"], envelope["next_status"]), (None, "window_end"))
        self.assertLess(len(text), 65536)

    def test_a_repeated_token_stops_the_window(self):
        pages = (page(self.rows(1), token_="same"), page(self.rows(1, 5), token_="same"))
        code, envelope, network, text = self.run_rest(
            ["meetings", "--pages=2"], *self.read_flow(*pages)
        )
        self.assertEqual(
            (envelope["next"], envelope["next_status"], envelope["data"]["pages_fetched"]),
            (None, "repeated", 2),
        )

    def test_the_output_budget_and_the_deadline(self):
        wide = page(self.rows(30, topic="T" * 2000, agenda="A" * 400), token_="next-one")
        code, envelope, network, text = self.run_rest(["meetings"], *self.read_flow(wide))
        self.assertEqual(code, 0, text)
        self.assertEqual(
            (envelope["truncated"], envelope["next"], envelope["next_status"]),
            (True, None, "truncated"),
        )
        self.assertLess(len(envelope["data"]["rows"]), 30)
        half = [page(self.rows(30, 100 * n, topic="T" * 900), token_=f"tok-{n}") for n in range(3)]
        code, envelope, network, text = self.run_rest(
            ["meetings", "--pages=3"], *self.read_flow(*half)
        )
        self.assertEqual(
            (envelope["next_status"], envelope["data"]["pages_fetched"], envelope["truncated"]),
            ("budget", 1, False),
        )
        self.assertRegex(envelope["next"], "^meetings-2[.]")
        clock = FakeClock()

        def late(entry):
            if (entry.get("target") or "").endswith("page_size=30"):
                clock.now += 65.0

        network = FakeNetwork(
            *self.read_flow(*[page(self.rows(1, n), token_=f"d-{n}") for n in range(3)]),
            hooks={"request": late},
        )
        code, envelope, _, text = self.run_rest(
            ["meetings", "--pages=3"], network=network, clock=clock
        )
        self.assertEqual(
            (code, envelope["next_status"], envelope["data"]["pages_fetched"]), (0, "deadline", 1)
        )
        self.assertRegex(envelope["next"], "^meetings-2[.]")


class RecordingsTests(ScriptTestCase):
    ARGV = ["recordings", "--from=2026-09-01", "--to=2026-09-20"]

    def recording(self, number, **fields):
        return session_raw(
            "Rec" + str(number) + "uuid==", **dict({"id": 81234500000 + number}, **fields)
        )

    def test_rows_keys_and_zoom_window_on_later_pages(self):
        first = page(
            [self.recording(1), self.recording(2, files=[])],
            token_="r2",
            **{"from": "2026-09-02", "to": "2026-09-19"},
        )
        code, envelope, network, text = self.run_rest(self.ARGV, *self.read_flow(first))
        self.assertEqual(code, 0, text)
        self.assertEqual(
            network.requests[2]["target"],
            "/v2/users/me/recordings?from=2026-09-01&to=2026-09-20"
            "&recording_source_type=cloud_recording_only&page_size=30",
        )
        data = envelope["data"]
        self.assertEqual(
            (data["from"], data["to"], len(data["rows"])), ("2026-09-02", "2026-09-19", 2)
        )
        row = data["rows"][0]
        self.assertEqual(sorted(row), RECORDING_KEYS)
        self.assertEqual((row["file_types"], row["has_transcript"]), (["TRANSCRIPT"], True))
        self.assertEqual(data["rows"][1]["file_types"], [])
        never_printed(self, text)
        self.assertNotIn("fake-download-access-token", text)
        later = self.run_rest(
            ["recordings", "--next=" + envelope["next"]], *self.read_flow(page([self.recording(3)]))
        )
        self.assertEqual(
            later[2].requests[2]["target"],
            "/v2/users/me/recordings?from=2026-09-02&to=2026-09-19"
            "&recording_source_type=cloud_recording_only&page_size=30&next_page_token=r2",
        )
        self.assertEqual(
            (later[1]["data"]["from"], later[1]["data"]["to"]), ("2026-09-02", "2026-09-19")
        )

    def test_row_topics_are_scrubbed(self):
        raw, clean = VECTORS[0]
        rows = [self.recording(1, topic=raw), self.recording(2, topic="Plain")]
        code, envelope, network, text = self.run_rest(self.ARGV, *self.read_flow(page(rows)))
        self.assertEqual(code, 0, text)
        first, second = envelope["data"]["rows"]
        self.assertEqual((first["topic"], first["redacted"]), (clean, ["topic"]))
        self.assertEqual((second["topic"], second["redacted"]), ("Plain", []))
        self.assertNotIn("AbC1", text)

    def test_zoom_dates_outside_the_asked_window_and_foreign_rows(self):
        for dates in (
            {"from": "2026-08-31", "to": "2026-09-20"},
            {"from": "2026-09-01", "to": "2026-09-21"},
            {"from": "2026-09-10", "to": "2026-09-09"},
            {"from": "bad", "to": "2026-09-20"},
        ):
            self.assertError(
                self.run_rest(self.ARGV, *self.read_flow(page([], **dates))), "bad_response", 1
            )
        for fields in ({"host_id": OTHER}, {"account_id": "OtherAccount"}, {"uuid": "bad uuid"}):
            self.assertError(
                self.run_rest(self.ARGV, *self.read_flow(page([self.recording(1, **fields)]))),
                "bad_response",
                1,
            )
        self.assertEqual(
            self.run_rest(
                self.ARGV, *self.read_flow(page([self.recording(1, host_id=None, account_id=None)]))
            )[0],
            0,
        )
        self.assertEqual(
            self.run_rest(self.ARGV, *self.read_flow(page([])))[1]["data"]["to"], "2026-09-20"
        )


class FilesTests(ScriptTestCase):
    def files(self, raw, uuid=SESSION):
        return self.run_rest(["files", "--session=" + uuid], *self.read_flow(reply(raw)))

    def test_files_double_encode_the_uuid_and_print_metadata_only(self):
        items = [
            recording_file(),
            recording_file("mp4-1", "MP4", "MP4"),
            recording_file("m4a-1", "M4A", "M4A"),
            recording_file("chat-1", "CHAT", "TXT"),
            recording_file("cc-1", "CC", "VTT"),
            recording_file("t-2", status="processing"),
            recording_file("", file_size=5),
            recording_file("t-4", download_url=""),
            recording_file("t-5", file_size=5 * 1024 * 1024 + 1),
            recording_file("t-6", file_size=None),
        ]
        code, envelope, network, text = self.files(session_raw(files=items))
        self.assertEqual(code, 0, text)
        self.assertEqual(
            network.requests[2]["target"],
            "/v2/meetings/%252FajXp112QmuoKj4854875%253D%253D/recordings",
        )
        data = envelope["data"]
        self.assertEqual(sorted(data), ["files", "participant_audio_files", "session", "truncated"])
        self.assertEqual(sorted(data["session"]), sorted(self.rest.MODEL.SESSION_KEYS))
        self.assertEqual(sorted(data["files"][0]), FILE_KEYS)
        reasons = [(row["id"], row["readable"], row["reason"]) for row in data["files"]]
        self.assertEqual(
            reasons,
            [
                ("file-transcript-0001", True, None),
                ("mp4-1", False, "media_metadata_only"),
                ("m4a-1", False, "media_metadata_only"),
                ("chat-1", False, "type_not_read"),
                ("cc-1", False, "type_not_read"),
                ("t-2", False, "not_completed"),
                (None, False, "no_id"),
                ("t-4", False, "no_download"),
                ("t-5", False, "too_large"),
                ("t-6", True, None),
            ],
        )
        self.assertEqual(data["participant_audio_files"], 1)
        never_printed(self, text)
        self.assertNotIn("/rec/", text)

    def test_the_session_topic_is_scrubbed(self):
        raw, clean = VECTORS[3]
        data = self.files(session_raw(topic=raw))[1]["data"]
        self.assertEqual(
            (data["session"]["topic"], data["session"]["redacted"]), (clean, ["topic"])
        )

    def test_the_session_must_be_the_asked_one_and_this_hosts(self):
        self.assertError(self.files(session_raw("/ajXp112QmuoKj4854875=")), "bad_response", 1)
        self.assertError(self.files(session_raw(host_id=OTHER)), "outside_host", 6)
        self.assertError(self.files(session_raw(host_id=None)), "outside_host", 6)
        self.assertError(
            self.files(session_raw(files=[{"file_type": "bad type"}])), "bad_response", 1
        )
        many = session_raw(files=[recording_file(f"f{n}", "MP4", "MP4") for n in range(201)])
        data = self.files(many)[1]["data"]
        self.assertEqual((len(data["files"]), data["truncated"]), (200, True))
        result = self.run_rest(
            ["files", "--session=abc+/de=="], *self.read_flow(reply(session_raw("abc+/de==")))
        )
        self.assertEqual(
            result[2].requests[2]["target"], "/v2/meetings/abc%2B%2Fde%3D%3D/recordings"
        )
        result = self.run_rest(["files", "--session=" + SESSION], *self.read_flow(error(404, 3301)))
        self.assertError(result, "recording_not_found", 6)
