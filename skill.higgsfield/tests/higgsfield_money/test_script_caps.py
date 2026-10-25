"""The caps (design 7.8, with the owner's decision of 2026-10-16: a rolling 24-hour window in
place of the calendar day): the window edges with a fixed wall clock (an attempt 86,399 s old
counts, one 86,400 s old does not, a future-dated one counts), which receipt states and replay
entries count (replays by their start), frees_at, caps.json strictness and bounds, the defaults,
and the cap checked by estimate, generate and a resolve replay.

No local time zone is involved any more: the window is epoch seconds, so TZ and localtime no
longer exist in the scripts.
"""

import json
import os
import time

from higgsfield_harness import fakes_net as net, support as S

DAY = 86400
WALL = S.WALL


def utc(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def row(created, state="submitted", kind="image", replays=()):
    """The fields counting reads: kind, created, state and replays."""
    return {"kind": kind, "created": utc(created), "state": state, "replays": list(replays)}


def entry(at, state="unknown"):
    return {"at": utc(at), "fresh_usd": "0.035", "state": state}


class CapsCase(S.ScriptTestCase):
    def write_caps(self, value):
        """caps.json as the given object or raw bytes, mode 0600, in a made state root."""
        self.make_state()
        path = self.root / "caps.json"
        raw = value if isinstance(value, bytes) else json.dumps(value).encode("ascii")
        path.write_bytes(raw)
        os.chmod(str(path), 0o600)

    def caps_file(self, images=10, videos=2, **extra):
        value = {"schema": "branespace.skill.higgsfield.caps.v1", "images": images}
        value.update(videos=videos, updated="2026-10-15T11:00:00Z")
        value.update(extra)
        return value

    def state(self):
        state = self.store.open_state(str(self.root), True)
        self.addCleanup(state.close)
        return state

    def template(self):
        """A receipt a real flow wrote, taken off the disk so that only copies count."""
        data, tail = self.estimated()
        result = self.run_generate(
            tail, net.estimate_reply("0.035"), net.submit_reply(S.REQUEST_ID)
        )
        receipt = self.receipt(self.assertOk(result)["receipt"])
        (self.root / "receipts" / (receipt["receipt"] + ".json")).unlink()
        return receipt

    def copy(self, template, index, created, **changes):
        record = dict(template, receipt=format(index, "016x"), created=utc(created))
        record.update(updated=utc(created), fingerprint=format(index, "064x"), **changes)
        self.write_record("receipts", record, "receipt")
        return record


class WindowTests(CapsCase):
    def test_the_window_is_24_hours(self):
        self.assertEqual(self.store.CAP_WINDOW, DAY)

    def test_an_attempt_counts_until_it_is_24_hours_old(self):
        counted = self.store.counted
        self.assertEqual(counted([row(WALL - DAY + 1)], WALL, "image"), 1, "86,399 s old")
        self.assertEqual(counted([row(WALL - DAY)], WALL, "image"), 0, "86,400 s old")
        self.assertEqual(counted([row(WALL - DAY - 1)], WALL, "image"), 0)
        self.assertEqual(counted([row(WALL)], WALL, "image"), 1)

    def test_a_future_dated_attempt_counts(self):
        self.assertEqual(self.store.counted([row(WALL + 3600)], WALL, "image"), 1)
        self.assertEqual(
            self.store.attempts([row(WALL + DAY * 3)], WALL, "image"), [WALL + DAY * 3]
        )

    def test_attempts_are_sorted_epoch_seconds(self):
        rows = [row(WALL - 10), row(WALL - 500), row(WALL - 20, kind="video"), row(WALL - 30)]
        self.assertEqual(
            self.store.attempts(rows, WALL, "image"), [WALL - 500, WALL - 30, WALL - 10]
        )
        self.assertEqual(self.store.attempts(rows, WALL, "video"), [WALL - 20])

    def test_receipts_that_may_have_been_charged_count(self):
        for state in ("dispatching", "submitted", "accepted_unverified", "outcome_unknown"):
            self.assertEqual(self.store.counted([row(WALL - 60, state)], WALL, "image"), 1, state)
        resolved = dict(row(WALL - 60, "outcome_unknown"), resolution={"verdict": "not_created"})
        self.assertEqual(
            self.store.counted([resolved], WALL, "image"), 1, "a verdict changes no count"
        )

    def test_pricing_refused_and_not_sent_never_count(self):
        for state in ("pricing", "refused", "not_sent"):
            self.assertEqual(self.store.counted([row(WALL - 60, state)], WALL, "image"), 0, state)

    def test_replay_entries_count_by_their_start(self):
        old = WALL - DAY * 2
        for state in ("dispatching", "returned", "unknown"):
            rows = [row(old, "outcome_unknown", replays=[entry(WALL - 100, state)])]
            self.assertEqual(self.store.attempts(rows, WALL, "image"), [WALL - 100], state)
        for state in ("refused", "not_sent"):
            rows = [row(old, "outcome_unknown", replays=[entry(WALL - 100, state)])]
            self.assertEqual(self.store.counted(rows, WALL, "image"), 0, state)
        rows = [row(old, "outcome_unknown", replays=[entry(WALL - DAY), entry(WALL - DAY + 1)])]
        self.assertEqual(self.store.attempts(rows, WALL, "image"), [WALL - DAY + 1])
        rows = [row(WALL - 300, "outcome_unknown", replays=[entry(WALL - 200), entry(WALL - 100)])]
        self.assertEqual(self.store.counted(rows, WALL, "image"), 3, "the receipt and both replays")
        self.assertEqual(self.store.counted(rows, WALL, "video"), 0)

    def test_window_names_its_start_and_both_kinds(self):
        state = self.state()
        rows = [row(WALL - 60), row(WALL - 50, kind="video"), row(WALL - 40, "refused")]
        found = self.store.window(state, rows, WALL)
        expected = {"since": utc(WALL - DAY), "images": {"used": 1, "cap": 10}}
        expected["videos"] = {"used": 1, "cap": 2}
        self.assertEqual(found, expected)
        one = self.store.window(state, rows, WALL, "video")
        self.assertEqual(one, {"since": utc(WALL - DAY), "videos": {"used": 1, "cap": 2}})


class FreesAtTests(CapsCase):
    def guard(self, rows, kind="image"):
        state = self.state()
        with self.assertRaises(self.store.Refused) as raised:
            self.store.cap_guard(state, rows, kind, WALL)
        self.assertEqual(raised.exception.code, "daily_cap_reached")
        return raised.exception.extra

    def test_the_cap_frees_when_the_oldest_needed_attempt_leaves_the_window(self):
        rows = [row(WALL - 1000 + index) for index in range(10)]
        extra = self.guard(rows)
        self.assertEqual(
            extra, {"kind": "image", "used": 10, "cap": 10, "frees_at": utc(WALL - 1000 + DAY)}
        )
        self.write_caps(self.caps_file(images=2))
        times = (WALL - 900, WALL - 600, WALL - 300)
        extra = self.guard([row(t) for t in times])
        self.assertEqual(
            (extra["used"], extra["cap"], extra["frees_at"]), (3, 2, utc(WALL - 600 + DAY))
        )

    def test_a_cap_of_zero_never_frees(self):
        self.write_caps(self.caps_file(videos=0))
        extra = self.guard([], "video")
        self.assertEqual(extra, {"kind": "video", "used": 0, "cap": 0, "frees_at": None})

    def test_under_the_cap_the_guard_returns_the_count(self):
        state = self.state()
        rows = [row(WALL - 60, kind="video")]
        self.assertEqual(self.store.cap_guard(state, rows, "video", WALL), {"used": 1, "cap": 2})


class CapsFileTests(CapsCase):
    def test_the_defaults_when_caps_json_is_missing(self):
        self.assertEqual(self.store.DEFAULT_CAPS, {"images": 10, "videos": 2})
        data = self.assertOk(self.run_estimate(net.estimate_reply()))
        self.assertEqual((data["last_24_hours"]["used"], data["last_24_hours"]["cap"]), (0, 10))
        video = self.assertOk(
            self.run_estimate(net.estimate_reply("0.28"), shape={"profile": "kling"})
        )
        expected = {"since": utc(WALL - DAY), "kind": "video", "used": 0, "cap": 2}
        self.assertEqual(video["last_24_hours"], expected)

    def test_caps_json_must_be_exactly_its_schema(self):
        good = self.caps_file()
        bad = [dict(good, note="x"), {k: v for k, v in good.items() if k != "updated"}]
        bad += [
            dict(good, schema="branespace.skill.higgsfield.caps.v2"),
            dict(good, updated="2026-10-15"),
        ]
        bad += [dict(good, images="5"), dict(good, images=5.0), dict(good, images=True)]
        bad += [dict(good, videos=False), dict(good, images=-1), dict(good, images=None), [good]]
        raw = [
            b'{"schema": "branespace.skill.higgsfield.caps.v1", "images": 1, "images": 2, "videos": 2,'
            b' "updated": "2026-10-15T11:00:00Z"}'
        ]
        raw += [json.dumps(good).replace('"images": 10', '"images": NaN').encode()]
        raw += [json.dumps(good).replace('"images": 10', '"images": ' + "1" * 41).encode()]
        for value in bad + raw:
            with self.subTest(value=value):
                self.write_caps(value)
                result = self.run_estimate(net.estimate_reply())
                self.assertError(result, "state_unsafe", 3)
                self.assertEqual(result[2].requests, [], "refused before any request")

    def test_caps_outside_their_bounds_are_state_unsafe(self):
        for images, videos in ((51, 2), (500, 2), (10, 11), (10, -1)):
            with self.subTest(images=images, videos=videos):
                self.write_caps(self.caps_file(images, videos))
                self.assertError(self.run_estimate(net.estimate_reply()), "state_unsafe", 3)

    def test_the_bounds_are_inclusive(self):
        for images, videos in ((50, 10), (1, 0), (0, 0)):
            with self.subTest(images=images, videos=videos):
                self.write_caps(self.caps_file(images, videos))
                self.assertEqual(
                    self.store.caps(self.state()), {"images": images, "videos": videos}
                )
        self.write_caps(self.caps_file(50, 10))
        data = self.assertOk(self.run_estimate(net.estimate_reply()))
        self.assertEqual(data["last_24_hours"]["cap"], 50)

    def test_a_caps_file_that_is_not_private_is_state_unsafe(self):
        self.write_caps(self.caps_file())
        os.chmod(str(self.root / "caps.json"), 0o644)
        self.assertError(self.run_estimate(net.estimate_reply()), "state_unsafe", 3)

    def test_save_caps_keeps_to_the_bounds(self):
        state = self.state()
        for images, videos in ((51, 2), (10, 11), (True, 2), (10, -1), ("5", 2)):
            with self.subTest(images=images, videos=videos):
                with self.assertRaises(self.store.Refused) as raised:
                    self.store.save_caps(state, images, videos, utc(WALL))
                self.assertEqual(raised.exception.code, "input_invalid")
        self.store.save_caps(state, 50, 10, utc(WALL))
        value = json.loads((self.root / "caps.json").read_text())
        self.assertEqual(value, self.caps_file(50, 10, updated=utc(WALL)))
        self.assertEqual(os.stat(str(self.root / "caps.json")).st_mode & 0o777, 0o600)

    def test_the_terminal_shows_and_sets_the_caps(self):
        hooks = {"cwd": str(self.temp), "pwd": str(self.temp)}
        data = self.assertOk(self.run_script("terminal", ["caps"], **hooks))
        expected = {
            "since": utc(WALL - DAY),
            "images": {"used": 0, "cap": 10},
            "videos": {"used": 0, "cap": 2},
        }
        self.assertEqual(data, expected)
        line = (
            "Caps for the last 24 hours (since "
            + utc(WALL - DAY)
            + "): images 0 of 10, videos 0 of 2."
        )
        self.assertEqual(self.said, [line])
        self.answers[:] = ["yes"]
        data = self.assertOk(
            self.run_script("terminal", ["caps", "--images=5", "--videos=3"], **hooks)
        )
        self.assertEqual(
            (data["saved"], data["images"]["cap"], data["videos"]["cap"]), (True, 5, 3)
        )
        self.assertEqual(self.said[-1], "New caps: images 5, videos 3. Type yes to save: ")
        self.answers[:] = ["no"]
        result = self.run_script("terminal", ["caps", "--images=0", "--videos=0"], **hooks)
        self.assertError(result, "input_invalid", 2)
        self.assertEqual(self.store.caps(self.state()), {"images": 5, "videos": 3})
        refused = self.run_script("terminal", ["caps", "--images=51", "--videos=3"], **hooks)
        self.assertError(refused, "bad_arguments", 2)
        self.assertEqual(refused[1]["error"]["rule"], "range")


class GuardTests(CapsCase):
    def test_the_estimate_counts_the_last_24_hours(self):
        template = self.template()
        self.copy(template, 1, WALL - DAY + 1)
        self.write_caps(self.caps_file(images=1))
        result = self.run_estimate(net.estimate_reply(), shape={"prompt": "A quiet harbor at dusk"})
        self.assertError(result, "daily_cap_reached", 7)
        error = result[1]["error"]
        found = (error["kind"], error["used"], error["cap"], error["frees_at"])
        self.assertEqual(found, ("image", 1, 1, utc(WALL + 1)))
        self.assertEqual(result[2].requests, [])
        later = self.run_estimate(
            net.estimate_reply(), wall=WALL + 1, shape={"prompt": "A quiet harbor at dusk"}
        )
        self.assertEqual(
            self.assertOk(later)["last_24_hours"]["used"], 0, "86,400 s old no longer counts"
        )

    def test_uncounted_states_never_fill_the_cap(self):
        template = self.template()
        self.copy(template, 1, WALL - 60, state="refused", provider_status=None, request_id=None)
        self.copy(
            template, 2, WALL - 50, state="not_sent", reason="price_check_failed", request_id=None
        )
        self.copy(template, 3, WALL - 40, state="pricing", stage="price_check", request_id=None)
        self.write_caps(self.caps_file(images=1))
        data = self.assertOk(
            self.run_estimate(net.estimate_reply(), shape={"prompt": "A quiet harbor at dusk"})
        )
        self.assertEqual(data["last_24_hours"]["used"], 0)

    def test_generate_counts_a_replay_by_its_start(self):
        template = self.template()
        data, tail = self.estimated()
        replays = [{"at": utc(WALL - 100), "fresh_usd": "0.035", "state": "unknown"}]
        verdict = {"verdict": "not_created", "at": utc(WALL - 90)}
        changes = {"state": "outcome_unknown", "request_id": None, "replays": replays}
        self.copy(template, 1, WALL - DAY * 2, resolution=verdict, **changes)
        self.write_caps(self.caps_file(images=1))
        result = self.run_generate(tail, net.estimate_reply(), wall=WALL + 60)
        self.assertError(result, "daily_cap_reached", 7)
        self.assertEqual(
            (result[1]["error"]["used"], result[1]["error"]["frees_at"]), (1, utc(WALL - 100 + DAY))
        )
        self.assertEqual(result[2].requests, [])

    def test_a_replay_is_refused_at_the_cap(self):
        data, tail = self.estimated()
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.error_reply(503))
        rid = result[1]["error"]["receipt"]
        self.write_caps(self.caps_file(images=1))
        self.answers[:] = ["replay"]
        hooks = {"cwd": str(self.temp), "pwd": str(self.temp), "wall": lambda: WALL + 120}
        replay = self.run_script(
            "terminal", ["resolve", "--receipt=" + rid], net.estimate_reply("0.035"), **hooks
        )
        self.assertError(replay, "daily_cap_reached", 7)
        self.assertEqual((replay[1]["error"]["used"], replay[1]["error"]["cap"]), (1, 1))
        self.assertEqual(replay[2].requests, [], "refused before the price check")
        self.assertEqual(self.receipt(rid)["replays"], [])
        self.write_caps(self.caps_file(images=2))
        self.answers[:] = ["replay", rid, "replay"]
        steps = (net.estimate_reply("0.035"), net.submit_reply(S.REQUEST_ID))
        self.assertOk(self.run_script("terminal", ["resolve", "--receipt=" + rid], *steps, **hooks))
        self.assertIn("(1 of 2 images used in the last 24 hours)", " ".join(self.said))
