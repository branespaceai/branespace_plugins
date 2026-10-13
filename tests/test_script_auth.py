"""Credentials, file checks, refresh-token rotation, scopes, identity and local.key."""

from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import os
import ssl
import stat
from types import SimpleNamespace
from unittest import mock

from tests.fakes import (
    ACCOUNT,
    EMAIL,
    FAKE_ACCESS,
    FAKE_CLIENT_ID,
    FAKE_KEY,
    FAKE_REFRESH,
    FAKE_ROTATED,
    FAKE_SECRET,
    HOST,
    MEETING,
    READ_A,
    READ_B,
    READ_CHANGES,
    READ_SCOPES,
    FakeNetwork,
    Phase,
    ScriptTestCase,
    error,
    make_home,
    meeting_raw,
    page,
    reply,
    secret_fragments,
    token,
    user,
)

PENDING = READ_CHANGES + (".config/branespace-zoom/read.pending",)
ADMIN_SCOPES = " ".join(scope + ":admin" for scope in READ_SCOPES.split(" "))


def sha(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


class CredentialFileTests(ScriptTestCase):
    """4.5 and 4.6: the folder and file checks, the key sets and the value rules."""

    def refused(self, code, argv=("meeting", "--meeting=" + MEETING), **hooks):
        result = self.run_rest(list(argv), allowed=READ_CHANGES, **hooks)
        self.assertError(result, code, 3)
        self.assertEqual(result[2].requests, [], "nothing is sent")
        return result

    def test_a_missing_folder_or_file_is_credential_missing(self):
        os.unlink(str(self.folder / "read.json"))
        self.refused("credential_missing")
        self.refused("credential_missing", home=str(self.temp / "nowhere"))
        self.refused("credential_missing", home="relative/home")

    def test_links_owners_modes_and_hard_links_are_unsafe(self):
        target = self.temp / "elsewhere.json"
        target.write_text(json.dumps(READ_A))
        os.chmod(str(target), 0o600)
        os.unlink(str(self.folder / "read.json"))
        os.symlink(str(target), str(self.folder / "read.json"))
        self.refused("credential_unsafe")
        os.unlink(str(self.folder / "read.json"))
        self.write_file("read.json", READ_A)
        os.link(str(self.folder / "read.json"), str(self.temp / "second-name.json"))
        self.refused("credential_unsafe")
        os.unlink(str(self.temp / "second-name.json"))
        for mode in (0o640, 0o604, 0o700, 0o4600):
            os.chmod(str(self.folder / "read.json"), mode)
            self.refused("credential_unsafe")
        os.chmod(str(self.folder / "read.json"), 0o400)
        self.run_rest(["meeting", "--meeting=" + MEETING], *self.read_flow(reply(meeting_raw())))
        os.chmod(str(self.folder / "read.json"), 0o600)
        with mock.patch.object(os, "getuid", return_value=os.getuid() + 1):
            self.refused("credential_unsafe")

    def test_the_folder_must_be_private_and_not_a_link(self):
        for mode in (0o750, 0o755, 0o500, 0o701):
            os.chmod(str(self.folder), mode)
            self.refused("credential_unsafe")
        os.chmod(str(self.folder), 0o700)
        moved = self.temp / "real-folder"
        os.rename(str(self.folder), str(moved))
        os.symlink(str(moved), str(self.folder))
        self.refused("credential_unsafe")
        os.unlink(str(self.folder))
        os.mkdir(str(self.folder), 0o700)
        (self.folder / "read.json").mkdir(mode=0o700)
        self.refused("credential_unsafe")

    def test_size_and_a_change_during_the_read(self):
        self.write_file("read.json", json.dumps(READ_A).encode() + b" " * 33000)
        self.refused("credential_invalid")
        self.write_file("read.json", READ_A)
        inode, real = (self.folder / "read.json").stat().st_ino, os.fstat

        def grown(descriptor):
            info = real(descriptor)
            if info.st_ino != inode:
                return info
            values = list(info[:10])
            values[6] += 5
            return os.stat_result(values)

        with mock.patch.object(os, "fstat", grown):
            self.refused("credential_invalid")

    def test_strict_json_key_sets_and_value_rules(self):
        good = json.dumps(READ_A)
        for raw in (
            good[:-1] + ', "account_id": "' + ACCOUNT + '"}',
            good[:-1] + ', "extra": 1}',
            good.replace('"' + HOST + '"', "NaN"),
            '{"a": ' + "1" * 41 + "}",
            "[" + good + "]",
            good[:-1],
            "\xef\xbb\xbf" + good,
        ):
            self.write_file("read.json", raw.encode("latin-1"))
            self.refused("credential_invalid")
        missing = {key: value for key, value in READ_A.items() if key != "user_id"}
        mixed = dict(READ_A, client_secret=FAKE_SECRET)
        for value in (missing, mixed, dict(READ_B, refresh_token=FAKE_REFRESH), {}):
            self.write_file("read.json", value)
            self.refused("credential_invalid")
        for key, bad in (
            ("client_id", "has:colon"),
            ("client_id", "x" * 257),
            ("client_id", "has space"),
            ("refresh_token", ""),
            ("refresh_token", "x" * 16385),
            ("refresh_token", "REPLACE_WITH_TOKEN"),
            ("refresh_token", "Bearer abc"),
            ("client_id", "YOUR_CLIENT_ID"),
            ("account_id", "bad/account"),
            ("account_id", "x" * 65),
            ("user_id", ""),
            ("user_id", 12345),
        ):
            self.write_file("read.json", dict(READ_A, **{key: bad}))
            self.refused("credential_invalid")
        for host_user in ("me", "ME", "a@b", "x" * 65, "user@example", "two@@example.com"):
            self.write_file("read.json", dict(READ_B, host_user=host_user))
            self.refused("credential_invalid")
        self.write_file("read.json", dict(READ_B, client_secret="x" * 4097))
        self.refused("credential_invalid")


class RouteTests(ScriptTestCase):
    """T1 on both routes, A1 first, and the identity pins of 6.6."""

    def test_route_a_refreshes_with_the_client_id_and_no_authorization(self):
        code, envelope, network, text = self.run_rest(["whoami"], *self.read_flow())
        self.assertEqual(code, 0, text)
        first = network.requests[0]
        self.assertEqual(
            (first["host"], first["method"], first["target"]), ("zoom.us", "POST", "/oauth/token")
        )
        form = network.form(0)
        self.assertEqual(
            form,
            {
                "grant_type": "refresh_token",
                "refresh_token": FAKE_REFRESH,
                "client_id": FAKE_CLIENT_ID,
            },
        )
        self.assertNotIn("Authorization", first["headers"])
        self.assertEqual(first["headers"]["Content-Type"], "application/x-www-form-urlencoded")
        second = network.requests[1]
        self.assertEqual(
            (second["host"], second["method"], second["target"]),
            ("api.zoom.us", "GET", "/v2/users/me"),
        )
        self.assertEqual(second["headers"]["Authorization"], "Bearer " + FAKE_ACCESS)
        self.assertIsNone(second["body"])
        self.assertEqual(
            envelope["calls"][0],
            {"endpoint": "POST /oauth/token", "status": 200, "grant": "refresh_token"},
        )
        data = envelope["data"]
        self.assertEqual(
            (data["route"], data["app"], data["account_id"], data["refresh_rotated"]),
            ("user", "read", ACCOUNT, False),
        )
        self.assertEqual(data["host"]["id"], HOST)
        self.assertEqual(data["host"]["pinned_by"], "sign_in")
        self.assertNotIn(EMAIL, text)
        self.assertTrue(all(data["commands"].values()))

    def test_route_b_mints_with_basic_and_pins_the_host_path(self):
        self.write_file("read.json", READ_B)
        code, envelope, network, text = self.run_rest(["meetings"], *self.read_flow(page([])))
        self.assertEqual(code, 0, text)
        first = network.requests[0]
        pair = base64.b64encode((FAKE_CLIENT_ID + ":" + FAKE_SECRET).encode()).decode()
        self.assertEqual(first["headers"]["Authorization"], "Basic " + pair)
        self.assertEqual(
            network.form(0), {"grant_type": "account_credentials", "account_id": ACCOUNT}
        )
        paths = [path for _, _, path in network.paths()]
        self.assertEqual(
            paths, ["/oauth/token", "/v2/users/" + HOST, "/v2/users/" + HOST + "/meetings"]
        )
        for entry in network.requests:
            self.assertEqual(secret_fragments(entry["target"]), [], "no secret in a URL")
        self.assertEqual(self.credential(), READ_B, "route B never rewrites the file")

    def test_route_b_email_pin_matches_without_case_and_never_reaches_a_path_again(self):
        self.write_file("read.json", dict(READ_B, host_user="USER@Example.COM"))
        code, envelope, network, text = self.run_rest(["meetings"], *self.read_flow(page([])))
        self.assertEqual(code, 0, text)
        paths = [path for _, _, path in network.paths()]
        self.assertEqual(
            paths[1:], ["/v2/users/USER%40Example.COM", "/v2/users/" + HOST + "/meetings"]
        )
        self.assertEqual(envelope["data"]["rows"], [])
        self.write_file("read.json", dict(READ_B, host_user="other@example.com"))
        result = self.run_rest(["meetings"], *self.read_flow())
        self.assertError(result, "host_mismatch", 4)
        self.assertEqual(len(result[2].requests), 2)

    def test_identity_mismatches_stop_after_a1(self):
        for steps, code in (
            ((token(), user(identifier="SomeoneElse")), "host_mismatch"),
            ((token(), user(account="OtherAccount")), "account_mismatch"),
            ((token(), user(identifier="bad id!")), "bad_response"),
        ):
            result = self.run_rest(["meeting", "--meeting=" + MEETING], *steps)
            self.assertError(result, code)
            self.assertEqual(len(result[2].requests), 2, code)
        self.write_file("read.json", dict(READ_B, host_user="OtherHost"))
        result = self.run_rest(["whoami"], token(), user())
        self.assertError(result, "host_mismatch", 4)
        self.write_file("read.json", READ_B)
        result = self.run_rest(["whoami"], token(), user(account="OtherAccount"))
        self.assertError(result, "account_mismatch", 4)
        result = self.run_rest(["whoami"], token(), error(404, 1001))
        self.assertError(result, "user_not_found", 6)
        self.assertEqual(result[1]["error"]["zoom_code"], 1001)

    def test_a1_runs_before_the_command_request(self):
        code, envelope, network, text = self.run_rest(
            ["meeting", "--meeting=" + MEETING], *self.read_flow(reply(meeting_raw()))
        )
        self.assertEqual(
            [call["endpoint"] for call in envelope["calls"]],
            ["POST /oauth/token", "GET /users/{user}", "GET /meetings/{meetingId}"],
        )

    def test_route_b_token_refusals_and_limits(self):
        self.write_file("read.json", READ_B)
        body = json.dumps({"reason": "private-zoom-error-text", "error": "invalid_client"}).encode()
        result = self.run_rest(["whoami"], error(401, body=body))
        self.assertError(result, "credentials_refused", 4)
        self.assertEqual(
            result[1]["error"],
            dict(result[1]["error"], http_status=401, oauth_error="invalid_client", zoom_code=None),
        )
        body = json.dumps({"code": 4711, "error": "something_new"}).encode()
        result = self.run_rest(["whoami"], error(400, body=body))
        self.assertEqual(
            (result[1]["error"]["zoom_code"], "oauth_error" in result[1]["error"]), (4711, False)
        )
        body = json.dumps({"code": 124, "message": "x"}).encode()
        self.assertIsNone(self.run_rest(["whoami"], error(401, body=body))[1]["error"]["zoom_code"])
        self.assertError(self.run_rest(["whoami"], error(429, 429)), "rate_limited", 7)
        self.assertError(self.run_rest(["whoami"], error(503)), "zoom_unavailable", 8)
        self.assertError(self.run_rest(["whoami"], error(302)), "zoom_unavailable", 8)

    def test_token_reply_checks(self):
        self.write_file("read.json", READ_B)
        for fields in (
            {"expires_in": 59},
            {"expires_in": 7201},
            {"expires_in": True},
            {"expires_in": 3599.0},
            {"token_type": "mac"},
            {"access_token": "has space"},
            {"access_token": ""},
            {"access_token": None},
            {"scope": None},
            {"scope": ["user:read:user"]},
            {"api_url": "https://api.zoom.us/" + "x" * 200},
            {"refresh_token": ""},
            {"code": 124},
        ):
            result = self.run_rest(["whoami"], token(**fields))
            self.assertError(result, "bad_response", 1)
            self.assertEqual(len(result[2].requests), 1, fields)
        for fields in (
            {"expires_in": 60},
            {"expires_in": 7200},
            {"token_type": "BEARER"},
            {"api_url": None},
        ):
            self.assertEqual(self.run_rest(["whoami"], token(**fields), user())[0], 0, fields)
        self.assertError(self.run_rest(["whoami"], reply(b"not json")), "bad_response", 1)
        self.assertError(self.run_rest(["whoami"], reply(b'{"a": 1, "a": 2}')), "bad_response", 1)
        self.assertError(self.run_rest(["whoami"], reply(b"x" * 40000)), "bad_response", 1)

    def test_api_url_kinds_are_reported_and_regional_ones_accepted(self):
        for url, kind in (
            ("https://api.zoom.us", "global"),
            ("https://api-eu.zoom.us", "regional"),
            ("https://example.zoom.us", "vanity"),
            ("https://api.zoom.us.example.com", "other"),
            (None, "absent"),
        ):
            code, envelope, network, text = self.run_rest(["whoami"], token(api_url=url), user())
            self.assertEqual((code, envelope["data"]["api_url_kind"]), (0, kind), text)
            self.assertEqual({host for host, _, _ in network.paths()}, {"zoom.us", "api.zoom.us"})


class RotationTests(ScriptTestCase):
    """4.7: the marker before the request, every row of the table, and save before use."""

    def setUp(self):
        super().setUp()
        self.flushes, self.real_flush = [], self.rest.STORE.flush
        real = self.real_flush

        def flush(descriptor):
            info = os.fstat(descriptor)
            self.flushes.append((stat.S_ISDIR(info.st_mode), info.st_ino))
            real(descriptor)

        patcher = mock.patch.object(self.rest.STORE, "flush", flush)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.marker = self.folder / "read.pending"

    def run_meeting(self, *steps, allowed=PENDING, hooks=None):
        network = FakeNetwork(*steps, hooks=hooks)
        return self.run_rest(["meeting", "--meeting=" + MEETING], network=network, allowed=allowed)

    def assert_marker(self, old=FAKE_REFRESH):
        value = json.loads(self.marker.read_text())
        expected = {"schema": "branespace.skill.zoom.pending.v1", "app": "read", "old": sha(old)}
        self.assertEqual(value, dict(expected, started="2026-09-21T14:13:20Z"))
        self.assertEqual(stat.S_IMODE(self.marker.stat().st_mode), 0o600)

    def test_the_marker_is_durable_before_connect(self):
        seen = []

        def check(entry):
            if entry["host"] != "zoom.us":
                return
            self.assert_marker()
            inode, folder = self.marker.stat().st_ino, self.folder.stat().st_ino
            self.assertIn((False, inode), self.flushes, "the marker file is flushed")
            index = self.flushes.index((False, inode))
            self.assertIn((True, folder), self.flushes[index + 1 :], "then the folder")
            seen.append(True)

        result = self.run_meeting(*self.read_flow(reply(meeting_raw())), hooks={"connect": check})
        self.assertEqual((result[0], seen), (0, [True]))
        self.assertFalse(self.marker.exists())

    def test_flush_uses_full_fsync_where_it_exists(self):
        store = self.rest.STORE
        with mock.patch.object(os, "fsync") as fsync:
            fake = SimpleNamespace(F_FULLFSYNC=51, fcntl=mock.Mock())
            with mock.patch.object(store, "fcntl", fake):
                self.real_flush(7)
            fake.fcntl.assert_called_once_with(7, 51)
            fsync.assert_not_called()
            with mock.patch.object(store, "fcntl", SimpleNamespace(fcntl=mock.Mock())):
                self.real_flush(8)
            fsync.assert_called_once_with(8)
        self.assertEqual(hasattr(fcntl, "F_FULLFSYNC"), os.uname().sysname == "Darwin")

    def test_connect_failures_remove_the_marker_and_keep_the_token(self):
        for failure, code in (
            (OSError("refused"), "network_error"),
            (ssl.SSLCertVerificationError("bad"), "tls_failed"),
        ):
            result = self.run_meeting(Phase("connect", failure), allowed=READ_CHANGES)
            self.assertError(result, code, 8)
            self.assertFalse(self.marker.exists())
            self.assertEqual(self.credential(), READ_A)
            self.assertEqual(
                self.run_meeting(*self.read_flow(reply(meeting_raw())))[0], 0, "refreshes normally"
            )

    def test_doubtful_failures_keep_the_marker_then_need_a_sign_in(self):
        for step in (
            Phase("request", OSError("reset")),
            Phase("getresponse", TimeoutError("slow")),
            Phase("read", OSError("cut")),
            reply(b"x" * 40000),
            reply(b"not json"),
            token(lifetime=30),
            token(scope=None),
            error(302),
            error(500),
            error(503),
            error(429, 429),
        ):
            result = self.run_meeting(step)
            self.assertError(result, "refresh_interrupted", 3)
            self.assert_marker()
            self.assertEqual(self.credential(), READ_A)
            later = self.run_meeting()
            self.assertError(later, "signin_required", 3)
            self.assertEqual(later[2].requests, [], "the old token is never sent again")
            os.unlink(str(self.marker))

    def test_a_refused_refresh_keeps_the_marker(self):
        body = json.dumps(
            {"reason": "private-zoom-error-text", "error": "invalid_grant", "code": 4709}
        ).encode()
        for status in (400, 401):
            result = self.run_meeting(error(status, body=body))
            self.assertError(result, "refresh_refused", 4)
            failure = result[1]["error"]
            self.assertEqual(
                (failure["oauth_error"], failure["zoom_code"], failure["http_status"]),
                ("invalid_grant", 4709, status),
            )
            self.assert_marker()
            self.assertError(self.run_meeting(), "signin_required", 3)
            os.unlink(str(self.marker))

    def test_an_unchanged_token_leaves_the_file_untouched(self):
        before = (self.folder / "read.json").stat()
        raw = (self.folder / "read.json").read_bytes()
        result = self.run_meeting(
            token(refresh=FAKE_REFRESH), user(), reply(meeting_raw()), allowed=READ_CHANGES
        )
        self.assertEqual(result[0], 0)
        after = (self.folder / "read.json").stat()
        self.assertEqual(
            (after.st_ino, after.st_mtime_ns, (self.folder / "read.json").read_bytes()),
            (before.st_ino, before.st_mtime_ns, raw),
        )
        self.assertFalse(self.marker.exists())

    def test_a_new_token_is_saved_by_rename_before_a1(self):
        before = (self.folder / "read.json").stat().st_ino
        seen = []

        def check(entry):
            if entry["host"] == "api.zoom.us" and not seen:
                self.assertEqual(self.credential(), dict(READ_A, refresh_token=FAKE_ROTATED))
                self.assertFalse(self.marker.exists())
                seen.append(True)

        steps = (token(refresh=FAKE_ROTATED), user(), reply(meeting_raw()))
        result = self.run_meeting(*steps, hooks={"connect": check}, allowed=READ_CHANGES)
        self.assertEqual((result[0], seen), (0, [True]))
        info = (self.folder / "read.json").stat()
        self.assertNotEqual(info.st_ino, before, "a new file renamed into place")
        self.assertEqual((stat.S_IMODE(info.st_mode), info.st_nlink), (0o600, 1))
        self.assertEqual(
            sorted(p.name for p in self.folder.iterdir()), ["local.key", "read.json", "read.lock"]
        )
        self.assertEqual(result[1]["calls"][0]["grant"], "refresh_token")
        self.assertNotIn(FAKE_ROTATED[-12:], result[3])
        code, envelope, network, _ = self.run_rest(["whoami"], token(), user())
        self.assertEqual(network.form(0)["refresh_token"], FAKE_ROTATED)
        self.assertTrue(envelope["data"]["refresh_rotated"] is False)

    def test_a_failed_save_never_uses_the_new_token(self):
        with mock.patch.object(self.rest.STORE, "_replace", side_effect=OSError("disk full")):
            result = self.run_meeting(token(refresh=FAKE_ROTATED), user())
        self.assertError(result, "credential_not_saved", 3)
        self.assertEqual(len(result[2].requests), 1, "no API request after a failed save")
        self.assertEqual(self.credential(), READ_A)
        self.assert_marker()
        self.assertError(self.run_meeting(), "signin_required", 3)

    def test_a_stale_temporary_file_is_never_promoted(self):
        stale = self.write_file(
            "read.json.tmp", dict(READ_A, refresh_token="fake-stale-temporary-token")
        )
        result = self.run_meeting(
            token(refresh=FAKE_ROTATED),
            user(),
            allowed=PENDING + (".config/branespace-zoom/read.json.tmp",),
        )
        self.assertError(result, "credential_not_saved", 3)
        self.assertEqual(result[2].form(0)["refresh_token"], FAKE_REFRESH)
        self.assertEqual(self.credential(), READ_A)
        self.assertIn("fake-stale-temporary-token", stale.read_text())

    def test_an_earlier_marker(self):
        self.write_file(
            "read.pending",
            {
                "schema": "branespace.skill.zoom.pending.v1",
                "app": "read",
                "started": "2026-09-21T14:00:00Z",
                "old": sha("an-older-token"),
            },
        )
        result = self.run_meeting(*self.read_flow(reply(meeting_raw())), allowed=PENDING)
        self.assertEqual(result[0], 0, "the earlier save completed: the marker goes")
        self.assertFalse(self.marker.exists())
        for value in (
            {
                "schema": "branespace.skill.zoom.pending.v1",
                "app": "read",
                "started": "2026-09-21T14:00:00Z",
                "old": sha(FAKE_REFRESH),
            },
            {
                "schema": "branespace.skill.zoom.pending.v1",
                "app": "write",
                "started": "2026-09-21T14:00:00Z",
                "old": sha("x"),
            },
            {"schema": "other", "app": "read", "started": "2026-09-21T14:00:00Z", "old": sha("x")},
            {
                "schema": "branespace.skill.zoom.pending.v1",
                "app": "read",
                "started": "yesterday",
                "old": sha("x"),
            },
            {
                "schema": "branespace.skill.zoom.pending.v1",
                "app": "read",
                "started": "2026-09-21T14:00:00Z",
                "old": "ABC",
            },
            b"not json",
        ):
            self.write_file("read.pending", value)
            result = self.run_meeting(allowed=PENDING)
            self.assertError(result, "signin_required", 3)
            self.assertEqual(result[2].requests, [])
        os.unlink(str(self.marker))
        os.symlink(str(self.temp / "anything"), str(self.marker))
        self.assertError(self.run_meeting(), "credential_unsafe", 3)

    def test_a_held_lock_is_busy(self):
        descriptor = os.open(str(self.folder / "read.lock"), os.O_RDWR | os.O_CREAT, 0o600)
        self.addCleanup(os.close, descriptor)
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = self.run_meeting()
        self.assertError(result, "busy", 3)
        self.assertEqual(result[2].requests, [])
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        self.assertEqual(self.run_meeting(*self.read_flow(reply(meeting_raw())))[0], 0)
        os.unlink(str(self.folder / "read.lock"))
        os.symlink(str(self.temp / "lock-target"), str(self.folder / "read.lock"))
        self.assertError(self.run_meeting(), "credential_unsafe", 3)

    def test_too_little_time_sends_nothing(self):
        clock = iter([1000.0, 1000.0, 1061.0] + [1061.0] * 20)
        result = self.run_rest(
            ["meeting", "--meeting=" + MEETING], clock=lambda: next(clock), allowed=PENDING
        )
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(result[2].requests, [])
        self.assertFalse(self.marker.exists())


class ScopeTests(ScriptTestCase):
    """4.9: the allow-lists on the token reply's scope string, before any API request."""

    def scoped(self, scope, argv=("whoami",)):
        return self.run_rest(list(argv), token(scope=scope), user())

    def test_scopes_beyond_the_allow_list_are_refused_and_named(self):
        for extra in (
            "meeting:write:meeting",
            "meeting:update:meeting",
            "user:read:user:admin",
            "meeting:read:meeting:master",
            "meeting:read",
            "recording:read",
            "meeting:read:list_upcoming_meetings",
            "meeting:read:search",
            "cloud_recording:read:recording_transcript",
            "meeting:read:summary",
        ):
            result = self.scoped(READ_SCOPES + " " + extra)
            self.assertError(result, "scope_excess", 4)
            self.assertEqual(result[1]["error"]["scopes"], [extra])
            self.assertEqual(len(result[2].requests), 1, "no API request")
        many = " ".join(
            "meeting:read:x" + chr(97 + index // 26) + chr(97 + index % 26) for index in range(60)
        )
        result = self.scoped(READ_SCOPES + " " + many + " Bad!Scope")
        self.assertEqual(len(result[1]["error"]["scopes"]), 50)
        self.assertNotIn("Bad!Scope", result[1]["error"]["scopes"])

    def test_a_missing_scope_stops_before_the_command_request(self):
        everything = READ_SCOPES.split(" ")
        for argv, needed in (
            (["whoami"], "user:read:user"),
            (["meetings"], "meeting:read:list_meetings"),
            (["meeting", "--meeting=" + MEETING], "meeting:read:meeting"),
            (["sessions", "--meeting=" + MEETING], "meeting:read:list_past_instances"),
            (["sessions", "--meeting=" + MEETING], "meeting:read:meeting"),
            (
                ["recordings", "--from=2026-09-01", "--to=2026-09-20"],
                "cloud_recording:read:list_user_recordings",
            ),
            (["files", "--session=abcdefgh"], "cloud_recording:read:list_recording_files"),
            (
                ["transcript", "--session=abcdefgh", "--file=f"],
                "cloud_recording:read:list_recording_files",
            ),
        ):
            granted = " ".join(scope for scope in everything if scope != needed)
            result = self.run_rest(argv, token(scope=granted), allowed=READ_CHANGES)
            self.assertError(result, "scope_missing", 4)
            self.assertEqual(
                (result[1]["error"]["scope"], len(result[2].requests)), (needed, 1), argv
            )

    def test_route_b_accepts_either_form_and_route_a_only_the_user_form(self):
        self.write_file("read.json", READ_B)
        code, envelope, network, text = self.scoped(ADMIN_SCOPES)
        self.assertEqual(code, 0, text)
        self.assertTrue(all(envelope["data"]["commands"].values()))
        self.assertEqual(self.scoped(READ_SCOPES)[0], 0)
        mixed = READ_SCOPES.replace("user:read:user", "user:read:user:admin")
        self.assertEqual(self.scoped(mixed)[0], 0)
        self.assertError(
            self.scoped(READ_SCOPES + " meeting:write:meeting:admin"), "scope_excess", 4
        )
        master = " ".join(scope + ":master" for scope in READ_SCOPES.split(" "))
        for granted in (master, READ_SCOPES + " meeting:read:meeting:master"):
            result = self.scoped(granted)
            self.assertError(result, "scope_excess", 4)
            self.assertEqual(len(result[2].requests), 1, "no API request")
        self.write_file("read.json", READ_A)
        self.assertError(self.scoped(ADMIN_SCOPES), "scope_excess", 4)

    def test_whoami_reports_what_each_command_may_do(self):
        granted = "user:read:user meeting:read:meeting"
        code, envelope, network, text = self.scoped(granted)
        self.assertEqual(code, 0, text)
        commands = envelope["data"]["commands"]
        self.assertEqual(
            sorted(word for word, allowed in commands.items() if allowed),
            ["meeting", "review-create", "review-update"],
        )
        self.assertEqual(envelope["data"]["scopes"], sorted(granted.split(" ")))


class LocalKeyTests(ScriptTestCase):
    """4.8: local.key is created once, after the credential checks, and checked like one."""

    def test_the_first_command_that_needs_it_creates_it(self):
        os.unlink(str(self.folder / "local.key"))
        result = self.run_rest(
            ["meeting", "--meeting=" + MEETING], *self.read_flow(reply(meeting_raw()))
        )
        self.assertEqual(result[0], 0)
        raw = (self.folder / "local.key").read_bytes()
        self.assertRegex(raw.decode("ascii"), "^[0-9a-f]{64}\n$")
        self.assertEqual(stat.S_IMODE((self.folder / "local.key").stat().st_mode), 0o600)
        self.assertNotIn(raw[:64].decode(), result[3])
        stamp = result[1]["data"]["meeting"]["stamp"]
        again = self.run_rest(
            ["meeting", "--meeting=" + MEETING], *self.read_flow(reply(meeting_raw()))
        )
        self.assertEqual(again[1]["data"]["meeting"]["stamp"], stamp)
        self.assertEqual((self.folder / "local.key").read_bytes(), raw)

    def test_whoami_and_check_never_create_it(self):
        os.unlink(str(self.folder / "local.key"))
        self.assertEqual(self.run_rest(["whoami"], *self.read_flow())[0], 0)
        result = self.run_rest(["check"])
        self.assertEqual((result[0], result[1]["data"]["local_key"]), (0, "missing"))
        self.assertFalse((self.folder / "local.key").exists())

    def test_it_is_created_only_after_the_credential_passes(self):
        os.unlink(str(self.folder / "local.key"))
        self.write_file("read.json", dict(READ_A, extra="x"))
        self.assertError(
            self.run_rest(["meeting", "--meeting=" + MEETING]), "credential_invalid", 3
        )
        self.assertFalse((self.folder / "local.key").exists())

    def test_a_bad_key_is_refused(self):
        for raw, mode in (
            (FAKE_KEY.encode(), 0o600),
            ((FAKE_KEY.upper() + "\n").encode(), 0o600),
            ((FAKE_KEY + "\n\n").encode(), 0o600),
            ((FAKE_KEY[:-1] + "g\n").encode(), 0o600),
            ((FAKE_KEY + "\n").encode(), 0o640),
        ):
            self.write_file("local.key", raw, mode)
            result = self.run_rest(["meeting", "--meeting=" + MEETING])
            self.assertError(result, "key_unsafe", 3)
            self.assertEqual(result[2].requests, [])
            self.assertEqual(self.run_rest(["check"])[1]["data"]["local_key"], "unsafe")
        os.unlink(str(self.folder / "local.key"))
        os.symlink(str(self.temp / "key-elsewhere"), str(self.folder / "local.key"))
        self.assertError(self.run_rest(["meeting", "--meeting=" + MEETING]), "key_unsafe", 3)

    def test_check_reports_every_file_state_without_sending(self):
        code, envelope, network, text = self.run_rest(["check"])
        self.assertEqual(code, 0, text)
        data = envelope["data"]
        expected = {"read_credential": "ok", "read_route": "user", "write_credential": "missing"}
        expected.update(local_key="ok", state_folder="missing", unresolved_writes=None)
        self.assertEqual({key: data[key] for key in expected}, expected)
        self.assertEqual((network.requests, envelope["untrusted"]), ([], False))
        self.write_file("write.json", b"never opened by check", 0o644)
        self.assertEqual(self.run_rest(["check"])[1]["data"]["write_credential"], "unsafe")
        os.chmod(str(self.folder / "write.json"), 0o600)
        with mock.patch.object(
            self.rest.STORE, "load_credential", wraps=self.rest.STORE.load_credential
        ) as loads:
            data = self.run_rest(["check"])[1]["data"]
        self.assertEqual(data["write_credential"], "present")
        self.assertEqual(
            [c.args[1] for c in loads.call_args_list], ["read"], "write.json is never opened"
        )
        self.write_file("read.pending", b"x")
        result = self.run_rest(["check"], allowed=PENDING)
        self.assertError(result, "signin_required", 3)
        self.assertEqual(result[1]["data"]["read_credential"], "signin_required")
        home = make_home(self.temp / "b", read=READ_B, key=None)
        result = self.run_rest(["check"], home=str(home), allowed=("../b/home*",))
        self.assertEqual(
            (result[0], result[1]["data"]["read_route"], result[1]["data"]["local_key"]),
            (0, "server_to_server", "missing"),
        )


class InternalErrorTests(ScriptTestCase):
    def test_an_unexpected_exception_prints_only_its_class_name(self):
        def broken(ctx, options, values):
            raise RuntimeError("/Users/someone/.config/branespace-zoom private-zoom-error-text")

        with mock.patch.dict(self.rest.REST_PROGRAM.handlers, {"check": broken}):
            result = self.run_rest(["check"])
        self.assertError(result, "internal_error", 1)
        self.assertEqual(
            result[1]["error"],
            {
                "code": "internal_error",
                "message": "Unexpected internal error.",
                "type": "RuntimeError",
            },
        )
        for never in ("someone", ".config", "private-zoom-error-text"):
            self.assertNotIn(never, result[3])
