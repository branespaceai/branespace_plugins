"""Token use, the cache and the refresh with rotation (design 4.7 to 4.10, 7.12, 11.9).

Every command runs in-process against the fake network: the use rule, every row of the refresh
table of 4.9 step 7, the marker made durable before the token request connects, the save before
use, the token lock, the cache clear after a 401, the scope checks, reconcile's cached token and
the marker after a reflected credential.
"""

from __future__ import annotations

import fcntl
import hashlib
import http.client
import json
import os
import socket
import ssl
import stat
from types import SimpleNamespace
from unittest import mock

from mailopoly_harness import fakes_net as N
from mailopoly_harness.fakes_data import (
    FAKE_ACCESS,
    FAKE_CLIENT_ID,
    FAKE_FRESH,
    FAKE_REFRESH,
    FAKE_ROTATED,
    OTHER_GENERATION,
    WALL,
    catalog,
    get_email,
    requested_record,
    search_emails,
    token_record,
    utc,
)
from mailopoly_harness.support import CONFIG, DraftTestCase, ScriptTestCase, write_json

PENDING = "branespace.skill.mailopoly.pending.v1"
RESOURCE = "https%3A%2F%2Ffastapi.prod.aws.mailopoly.com%2Fmcp-server"
FORM_HEADERS = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}
FORM_HEADERS.update(
    {"Accept-Encoding": "identity", "User-Agent": "branespace-skill-mailopoly/0.1.0"}
)
TOKEN_PATH = ("POST", "/mcp/oauth/token")
OAUTH_ERRORS = ("invalid_grant", "invalid_client", "invalid_request", "unauthorized_client")
OAUTH_ERRORS += ("unsupported_grant_type", "invalid_scope")


def sha(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def marker(old, reason="refresh"):
    """A token.pending record naming the digest of old, written ten minutes ago."""
    return {"schema": PENDING, "started": utc(WALL - 600), "old": sha(old), "reason": reason}


def session():
    """initialize, initialized, one tools/list page and DELETE: the rest of a tools command."""
    return N.session_steps() + [N.deleted()]


def extras(failure):
    return {key: value for key, value in failure.items() if key not in ("code", "message")}


class TokenCase(ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.marker, self.store = self.folder / "token.pending", self.read.STORE

    def expire(self, record=None):
        """A sign-in without a cached access token, so that the next command refreshes."""
        record = token_record(access=None) if record is None else record
        self.write_file("token.json", record)
        return record

    def tools(self, *steps, allowed=None, **hooks):
        allowed = self.allow("token", "marker") if allowed is None else allowed
        return self.run_read(["tools"], *steps, allowed=allowed, **hooks)

    def hooked(self, hooks, *steps, **options):
        network = N.FakeNetwork(*steps, hooks=hooks, clock=self.clock)
        return self.tools(network=network, **options)

    def assert_marker(self, old=FAKE_REFRESH, reason="refresh"):
        expected = {"schema": PENDING, "started": utc(WALL), "old": sha(old), "reason": reason}
        self.assertTrue(self.marker.exists(), "the marker stands")
        self.assertEqual(json.loads(self.marker.read_text()), expected)
        self.assertEqual(stat.S_IMODE(self.marker.stat().st_mode), 0o600)

    def assert_signin_required(self):
        later = self.tools()
        self.assertError(later, "signin_required", 3)
        self.assertEqual(later[2].requests, [], "the old refresh token is never sent again")

    def hold_lock(self):
        """Take token.lock as another command would; released at cleanup."""
        descriptor = os.open(str(self.folder / "token.lock"), os.O_RDWR | os.O_CREAT, 0o600)
        self.addCleanup(os.close, descriptor)
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return descriptor


class UseRuleTests(TokenCase):
    """4.9 step 3: a token is used only while it outlives the 90 s deadline by 60 s."""

    def test_a_cached_token_needs_60_seconds_beyond_the_deadline(self):
        for left, refreshed in ((151, False), (150, False), (149, True), (100, True)):
            self.write_file("token.json", token_record(expires_at=WALL + left))
            steps = ([N.token_reply()] if refreshed else []) + session()
            code, envelope, network, text = self.tools(*steps)
            self.assertEqual(code, 0, text)
            first = TOKEN_PATH if refreshed else ("POST", "/mcp-server/")
            self.assertEqual(network.paths()[0], first, left)
            bearer = network.requests[1 if refreshed else 0]["headers"]["Authorization"]
            self.assertEqual(bearer, "Bearer " + (FAKE_FRESH if refreshed else FAKE_ACCESS), left)
            block = envelope["data"]["token"]
            self.assertEqual(
                (block["refreshed"], block["expires_in_seconds"]),
                (refreshed, 3600 if refreshed else left),
            )

    def test_a_fresh_token_must_pass_the_same_rule_but_is_saved_anyway(self):
        before = self.expire()
        result = self.tools(N.token_reply(expires_in=149, refresh=FAKE_ROTATED))
        self.assertError(result, "token_too_short", 1)
        self.assertEqual(len(result[2].requests), 1, "the short-lived token is never used")
        saved = dict(before, refresh_token=FAKE_ROTATED, access_token=FAKE_FRESH)
        saved["expires_at"] = WALL + 149
        self.assertEqual(self.token(), saved, "the rotated refresh token is kept")
        self.assertFalse(self.marker.exists())
        code, envelope, network, text = self.tools(
            N.token_reply(access=FAKE_ACCESS, expires_in=151), *session()
        )
        self.assertEqual(code, 0, text)
        self.assertEqual(network.form(0)["refresh_token"], FAKE_ROTATED)
        self.assertEqual(network.requests[1]["headers"]["Authorization"], "Bearer " + FAKE_ACCESS)
        self.assertEqual(envelope["data"]["token"]["expires_in_seconds"], 151)
        self.assertEqual(self.token(), dict(saved, access_token=FAKE_ACCESS, expires_at=WALL + 151))

    def test_without_expires_in_the_token_serves_one_command_and_is_never_cached(self):
        before = self.expire()
        for _ in range(2):
            code, envelope, network, text = self.tools(N.token_reply(expires_in=None), *session())
            self.assertEqual(code, 0, text)
            self.assertEqual(network.paths()[0], TOKEN_PATH, "every command refreshes")
            auth = network.requests[1]["headers"]["Authorization"]
            self.assertEqual(auth, "Bearer " + FAKE_FRESH)
            self.assertEqual(self.token(), before, "no lifetime is assumed, nothing is cached")
            self.assertIsNone(envelope["data"]["token"]["expires_in_seconds"])

    def test_too_little_time_for_a_refresh_sends_nothing(self):
        before = self.expire()
        clock = iter([1000.0] + [1071.0] * 40)
        result = self.tools(clock=lambda: next(clock))
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(result[2].requests, [])
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.token(), before)


class RefreshTableTests(TokenCase):
    """4.9 steps 5 to 8: every row of the table."""

    def test_the_refresh_request_is_the_fixed_form_without_authorization(self):
        self.expire()
        code, envelope, network, text = self.tools(N.token_reply(), *session())
        self.assertEqual(code, 0, text)
        first = network.requests[0]
        self.assertEqual(
            (first["host"], first["method"], first["target"]),
            ("fastapi.prod.aws.mailopoly.com",) + TOKEN_PATH,
        )
        body = "grant_type=refresh_token&refresh_token=" + FAKE_REFRESH
        body += "&client_id=" + FAKE_CLIENT_ID + "&resource=" + RESOURCE
        self.assertEqual(first["body"], body.encode("ascii"))
        self.assertEqual(first["headers"], FORM_HEADERS)
        expected = {"endpoint": "POST /mcp/oauth/token", "status": 200, "grant": "refresh_token"}
        self.assertEqual(envelope["calls"][0], expected)

    def test_a_connect_failure_removes_the_marker_and_keeps_the_tokens(self):
        before = self.expire()
        for step, hooks, code in (
            (N.Phase("connect", OSError("refused")), {}, "network_error"),
            (N.Phase("connect", ssl.SSLCertVerificationError("bad")), {}, "tls_failed"),
            (None, {"resolver": N.FakeResolver(OSError("no such name"))}, "network_error"),
            (None, {"resolver": N.FakeResolver(["10.0.0.7"])}, "address_refused"),
            (None, {"resolver": N.FakeResolver(["8.8.8.8", "127.0.0.1"])}, "address_refused"),
        ):
            result = self.tools(*([step] if step else []), allowed=self.allow("token"), **hooks)
            self.assertError(result, code, 8)
            self.assertFalse(self.marker.exists(), code)
            self.assertEqual(self.token(), before)
            later = self.tools(N.token_reply(), *session())
            self.assertEqual(later[0], 0, "the next command refreshes normally")
            self.assertEqual(later[2].form(0)["refresh_token"], FAKE_REFRESH)
            self.expire()

    def test_a_failure_after_the_request_may_have_left_keeps_the_marker(self):
        before = self.expire()
        head = {"Content-Type": "application/json"}
        for step in (
            N.Phase("request", OSError("reset")),
            N.Phase("getresponse", socket.timeout("slow")),
            N.Phase("getresponse", http.client.BadStatusLine("garbage")),
            N.Phase("read", OSError("cut")),
            N.json_reply(b"x" * 40000),
            N.FakeResponse(200, b"{}", dict(head, **{"Content-Length": "2x"})),
            N.FakeResponse(200, b"{}", dict(head, **{"Content-Encoding": "gzip"})),
            N.status_reply(302, headers={"Location": "https://example.com/"}),
            N.status_reply(500),
            N.status_reply(503),
            N.status_reply(429, headers={"Retry-After": "30"}),
            N.oauth_reply(400, "invalid_dpop_proof"),
            N.status_reply(401, b"not json"),
        ):
            result = self.tools(step)
            self.assertError(result, "refresh_interrupted", 3)
            self.assert_marker()
            self.assertEqual(self.token(), before)
            self.assert_signin_required()
            os.unlink(str(self.marker))

    def test_a_refused_refresh_keeps_the_marker_and_names_the_error(self):
        before = self.expire()
        for status in (400, 401):
            for error in OAUTH_ERRORS:
                result = self.tools(N.oauth_reply(status, error))
                self.assertError(result, "refresh_refused", 4)
                expected = {"oauth_error": error, "http_status": status}
                self.assertEqual(extras(result[1]["error"]), expected)
                self.assert_marker()
                self.assertEqual(self.token(), before)
                self.assert_signin_required()
                os.unlink(str(self.marker))

    def test_a_reply_failing_the_token_checks_keeps_the_marker(self):
        before = self.expire()
        plain = {"access_token": FAKE_FRESH, "token_type": "Bearer", "expires_in": 3600}
        html = {"Content-Type": "text/html"}
        for reply, code in (
            (N.token_reply(token_type="mac"), "bad_reply"),
            (N.token_reply(access="has space"), "bad_reply"),
            (N.token_reply(access=""), "bad_reply"),
            (N.token_reply(access="x" * 16385), "bad_reply"),
            (N.token_reply(expires_in=0), "bad_reply"),
            (N.token_reply(expires_in=86401), "bad_reply"),
            (N.token_reply(expires_in=True), "bad_reply"),
            (N.token_reply(expires_in=3600.0), "bad_reply"),
            (N.token_reply(expires_in="3600"), "bad_reply"),
            (N.json_reply(dict(plain, expires_in=None)), "bad_reply"),
            (N.json_reply(dict(plain, refresh_token=None)), "bad_reply"),
            (N.token_reply(refresh="has space"), "bad_reply"),
            (N.token_reply(scope="read  write"), "bad_reply"),
            (N.token_reply(scope=["read"]), "bad_reply"),
            (N.token_reply(scope="read " * 205), "bad_reply"),
            (N.json_reply(b"not json"), "bad_reply"),
            (N.json_reply(b'{"access_token": "a", "access_token": "b"}'), "bad_reply"),
            (N.FakeResponse(200, json.dumps(plain).encode(), html), "bad_reply"),
            (N.token_reply(scope="read write send", refresh=FAKE_ROTATED), "scope_excess"),
        ):
            result = self.tools(reply)
            self.assertError(result, code, 1 if code == "bad_reply" else 4)
            self.assert_marker()
            self.assertEqual(self.token(), before)
            self.assert_signin_required()
            os.unlink(str(self.marker))

    def test_a_valid_reply_rewrites_only_the_cache_by_rename(self):
        for refresh in (None, FAKE_REFRESH):
            before = self.expire()
            inode = (self.folder / "token.json").stat().st_ino
            code, envelope, network, text = self.tools(
                N.token_reply(refresh=refresh), *session(), allowed=self.allow("token")
            )
            self.assertEqual(code, 0, text)
            cached = dict(before, access_token=FAKE_FRESH, expires_at=WALL + 3600)
            self.assertEqual(self.token(), cached)
            self.assertFalse(self.marker.exists())
            block = envelope["data"]["token"]
            self.assertEqual((block["refreshed"], block["rotated"]), (True, False))
            info = (self.folder / "token.json").stat()
            self.assertNotEqual(info.st_ino, inode, "a new file renamed into place")
            self.assertEqual((stat.S_IMODE(info.st_mode), info.st_nlink), (0o600, 1))
            names = sorted(path.name for path in self.folder.iterdir())
            self.assertEqual(names, ["client.json", "local.key", "token.json", "token.lock"])

    def test_a_rotated_token_is_on_disk_before_initialize_and_sent_next_time(self):
        before = self.expire()
        states = []

        def connect(entry):
            states.append((self.token(), self.marker.exists()))

        result = self.hooked({"connect": connect}, N.token_reply(refresh=FAKE_ROTATED), *session())
        self.assertEqual(result[0], 0, result[3])
        saved = dict(before, refresh_token=FAKE_ROTATED, access_token=FAKE_FRESH)
        saved["expires_at"] = WALL + 3600
        self.assertEqual(states[0], (before, True), "the token request leaves after the marker")
        self.assertEqual(states[1], (saved, False), "the new token is on disk before initialize")
        self.assertEqual(self.token(), saved)
        self.assertTrue(result[1]["data"]["token"]["rotated"])
        self.expire(dict(saved, access_token=None, expires_at=None))
        later = self.tools(N.token_reply(), *session())
        self.assertEqual(later[0], 0, later[3])
        self.assertEqual(later[2].form(0)["refresh_token"], FAKE_ROTATED)

    def test_a_save_that_fails_never_uses_the_new_token(self):
        before = self.expire()
        tmp = (CONFIG + "/token.json.tmp",)
        for target, allowed in (
            ((self.store, "_replace"), self.allow("token", "marker")),
            ((os, "replace"), self.allow("token", "marker") + tmp),
        ):
            with mock.patch.object(*target, side_effect=OSError("disk full")):
                result = self.tools(N.token_reply(refresh=FAKE_ROTATED), allowed=allowed)
            self.assertError(result, "credential_not_saved", 3)
            self.assertEqual(len(result[2].requests), 1, "nothing is sent after a failed save")
            self.assertEqual(self.token(), before)
            self.assert_marker()
            self.assert_signin_required()
            os.unlink(str(self.marker))

    def test_a_stale_temporary_file_is_never_promoted(self):
        before = self.expire()
        stale = token_record(access=None, refresh_token="fake-stale-temporary-refresh-token")
        raw = self.write_file("token.json.tmp", stale).read_bytes()
        result = self.tools(N.token_reply(refresh=FAKE_ROTATED))
        self.assertError(result, "credential_not_saved", 3)
        self.assertEqual(result[2].form(0)["refresh_token"], FAKE_REFRESH)
        self.assertEqual(self.token(), before)
        self.assertEqual((self.folder / "token.json.tmp").read_bytes(), raw)
        self.assert_marker()

    def test_the_marker_is_durable_before_the_token_request_connects(self):
        self.expire()
        flushes, seen, real = [], [], self.store.flush

        def flush(descriptor):
            info = os.fstat(descriptor)
            flushes.append((stat.S_ISDIR(info.st_mode), info.st_ino))
            real(descriptor)

        def connect(entry):
            if not seen:
                present = self.marker.exists()
                value = json.loads(self.marker.read_text()) if present else None
                seen.append((value, self.marker.stat().st_ino if present else None, list(flushes)))

        with mock.patch.object(self.store, "flush", flush):
            result = self.hooked({"connect": connect}, N.token_reply(), *session())
        self.assertEqual(result[0], 0, result[3])
        value, inode, flushed = seen[0]
        expected = {"schema": PENDING, "started": utc(WALL), "old": sha(FAKE_REFRESH)}
        self.assertEqual(value, dict(expected, reason="refresh"))
        self.assertIn((False, inode), flushed, "the marker file is flushed")
        later = flushed[flushed.index((False, inode)) + 1 :]
        self.assertIn((True, self.folder.stat().st_ino), later, "then its folder")
        self.assertFalse(self.marker.exists())

    def test_flush_uses_full_fsync_where_it_exists(self):
        with mock.patch.object(os, "fsync") as fsync:
            fake = SimpleNamespace(F_FULLFSYNC=51, fcntl=mock.Mock())
            with mock.patch.object(self.store, "fcntl", fake):
                self.store.flush(7)
            fake.fcntl.assert_called_once_with(7, 51)
            fsync.assert_not_called()
            with mock.patch.object(self.store, "fcntl", SimpleNamespace(fcntl=mock.Mock())):
                self.store.flush(8)
            fsync.assert_called_once_with(8)
        self.assertEqual(hasattr(fcntl, "F_FULLFSYNC"), os.uname().sysname == "Darwin")


class MarkerAndLockTests(TokenCase):
    """4.9 steps 1, 2 and 9: an earlier marker, the lock, and its release before initialize."""

    def test_an_earlier_marker_for_another_token_is_removed(self):
        for cached in (True, False):
            if not cached:
                self.expire()
            self.write_file("token.pending", marker("an-older-refresh-token"))
            code, envelope, network, text = self.tools(
                *(([] if cached else [N.token_reply()]) + session())
            )
            self.assertEqual(code, 0, text)
            self.assertFalse(self.marker.exists(), "the earlier save completed")
            self.assertEqual(network.paths()[0] == TOKEN_PATH, not cached)

    def test_a_marker_for_the_current_token_needs_a_sign_in(self):
        for expired in (False, True):
            before = self.expire() if expired else self.token()
            for value in (
                marker(FAKE_REFRESH),
                marker(FAKE_REFRESH, "reflected"),
                dict(marker("x"), old="ABC"),
                dict(marker("x"), reason="other"),
                dict(marker("x"), schema="other"),
                dict(marker("x"), started="yesterday"),
                {key: item for key, item in marker("x").items() if key != "reason"},
                b"not json",
                b"",
            ):
                self.write_file("token.pending", value)
                result = self.tools()
                self.assertError(result, "signin_required", 3)
                self.assertEqual(result[2].requests, [], value)
                self.assertEqual(self.token(), before)
                self.assertTrue(self.marker.exists(), "only a sign-in clears it")

    def test_a_linked_marker_is_unsafe(self):
        os.symlink(str(self.temp / "nowhere"), str(self.marker))
        result = self.tools()
        self.assertError(result, "credential_unsafe", 3)
        self.assertEqual(result[2].requests, [])

    def test_a_held_token_lock_is_busy_and_sends_nothing(self):
        descriptor = self.hold_lock()
        for expired in (False, True):
            before = self.expire() if expired else self.token()
            result = self.tools()
            self.assertError(result, "busy", 3)
            self.assertEqual(result[2].requests, [])
            self.assertFalse(self.marker.exists())
            self.assertEqual(self.token(), before)
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        self.assertEqual(self.tools(N.token_reply(), *session())[0], 0)

    def test_the_lock_is_released_before_initialize(self):
        free = []

        def probe(entry):
            if b'"method":"initialize"' in (entry.get("body") or b""):
                descriptor = os.open(str(self.folder / "token.lock"), os.O_RDWR)
                try:
                    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    free.append(True)
                except BlockingIOError:
                    free.append(False)
                finally:
                    os.close(descriptor)

        for expired in (False, True):
            if expired:
                self.expire()
            steps = ([N.token_reply()] if expired else []) + session()
            result = self.hooked({"request": probe}, *steps)
            self.assertEqual((result[0], free.pop()), (0, True), result[3])


class CacheClearTests(TokenCase):
    """4.9 step 10: a 401 to a cached token clears the cache only under the lock, after a re-read
    of token.json, when no marker stands and the access token is the rejected one."""

    def rejected(self, change):
        """tools with the cached token; change runs as initialize connects; then a 401."""

        def connect(entry):
            change()

        reply = N.status_reply(401, b'{"error":"invalid_token"}')
        return self.hooked({"connect": connect}, reply)

    def assert_rejected(self, result, cleared):
        self.assertError(result, "token_rejected", 4)
        self.assertEqual(extras(result[1]["error"]), {"http_status": 401, "cache_cleared": cleared})
        self.assertEqual(len(result[2].requests), 1, "no refresh and no retry in the command")

    def test_the_cache_is_cleared_from_the_file_as_it_is_now(self):
        on_disk = token_record(generation=OTHER_GENERATION, signed_in=utc(WALL - 7200))
        result = self.rejected(lambda: self.write_file("token.json", on_disk))
        self.assert_rejected(result, True)
        self.assertEqual(self.token(), dict(on_disk, access_token=None, expires_at=None))
        self.assertFalse(self.marker.exists())
        later = self.tools(N.token_reply(), *session())
        self.assertEqual((later[0], later[2].paths()[0]), (0, TOKEN_PATH), "the next one refreshes")

    def test_a_concurrent_rotation_is_left_alone(self):
        rotated = token_record(access=FAKE_FRESH, refresh_token=FAKE_ROTATED)
        written = []
        result = self.rejected(
            lambda: written.append(self.write_file("token.json", rotated).read_bytes())
        )
        self.assert_rejected(result, False)
        self.assertEqual((self.folder / "token.json").read_bytes(), written[0])
        self.assertEqual(self.token()["refresh_token"], FAKE_ROTATED)

    def test_a_standing_marker_is_left_alone(self):
        result = self.rejected(lambda: self.write_file("token.pending", marker(FAKE_REFRESH)))
        self.assert_rejected(result, False)
        self.assertEqual(self.token(), token_record())
        self.assertEqual(json.loads(self.marker.read_text()), marker(FAKE_REFRESH))

    def test_a_busy_lock_leaves_the_cache(self):
        result = self.rejected(self.hold_lock)
        self.assert_rejected(result, False)
        self.assertEqual(self.token(), token_record())

    def test_a_401_right_after_a_refresh_is_unauthorized(self):
        before = self.expire()
        result = self.tools(N.token_reply(), N.status_reply(401))
        self.assertError(result, "unauthorized", 4)
        self.assertEqual(extras(result[1]["error"]), {"http_status": 401})
        self.assertEqual(len(result[2].requests), 2, "no second refresh")
        self.assertEqual(
            self.token(), dict(before, access_token=FAKE_FRESH, expires_at=WALL + 3600)
        )


class ScopeTests(TokenCase):
    """4.7: the scope allow-list on every refresh reply, and the saved source."""

    def test_scopes_beyond_read_and_write_are_refused_and_nothing_is_saved(self):
        before = self.expire()
        for scope, named in (
            ("read write send", ["send"]),
            ("read write openid", ["openid"]),
            ("read write email", ["email"]),
            ("read write calendar", ["other"]),
            ("write READ", ["other"]),
            ("email read openid write send admin", ["email", "openid", "other", "send"]),
        ):
            result = self.tools(N.token_reply(scope=scope, refresh=FAKE_ROTATED))
            self.assertError(result, "scope_excess", 4)
            self.assertEqual(extras(result[1]["error"]), {"scopes": named})
            self.assertEqual(len(result[2].requests), 1, "the token is never used")
            self.assertEqual(self.token(), before, "the rotated refresh token is not saved either")
            self.assert_marker()
            os.unlink(str(self.marker))

    def test_a_refresh_without_scope_keeps_the_saved_set_source_and_statement(self):
        for record in (requested_record(access=None), token_record(access=None, scopes=("read",))):
            self.expire(record)
            code, envelope, network, text = self.tools(N.token_reply(scope=None), *session())
            self.assertEqual(code, 0, text)
            cached = dict(record, access_token=FAKE_FRESH, expires_at=WALL + 3600)
            self.assertEqual(self.token(), cached)
            block = envelope["data"]["token"]
            self.assertEqual(
                (block["scopes"], block["scope_source"]), (record["scopes"], record["scope_source"])
            )

    def test_a_reported_scope_makes_the_source_granted(self):
        for scope, scopes in (("write read", ["read", "write"]), ("read", ["read"])):
            record = self.expire(requested_record(access=None))
            code, envelope, network, text = self.tools(N.token_reply(scope=scope), *session())
            self.assertEqual(code, 0, text)
            expected = dict(record, access_token=FAKE_FRESH, expires_at=WALL + 3600, scopes=scopes)
            self.assertEqual(
                self.token(), dict(expected, scope_source="granted", send_unticked=None)
            )
            self.assertEqual(envelope["data"]["token"]["scope_source"], "granted")

    def test_a_requested_record_needs_the_statement_and_a_granted_one_has_none(self):
        for record in (
            token_record(scope_source="requested", send_unticked=None),
            token_record(scope_source="requested", send_unticked="yesterday"),
            token_record(send_unticked=utc(WALL)),
            token_record(scopes=("read", "send", "write")),
        ):
            self.write_file("token.json", record)
            result = self.tools(allowed=self.allow("token"))
            self.assertError(result, "credential_invalid", 3)
            self.assertEqual(result[2].requests, [])


class ScopeMissingTests(DraftTestCase):
    """A reported scope without write stops a review; one without read stops a read."""

    def test_a_refresh_that_reports_read_only_stops_reviews(self):
        self.write_file("token.json", token_record(access=None))
        argv = ["review", "--tool=save_draft", '--args={"body":"Hello"}']
        result = self.run_review(argv, N.token_reply(scope="read"))
        self.assertError(result, "scope_missing", 4)
        self.assertEqual(extras(result[1]["error"]), {"scope": "write"})
        self.assertEqual(len(result[2].requests), 1)
        self.assertEqual(
            (self.token()["scopes"], self.token()["access_token"]), (["read"], FAKE_FRESH)
        )
        again = self.run_review(argv)
        self.assertError(again, "scope_missing", 4)
        self.assertEqual(again[2].requests, [], "the saved set stops it before any request")

    def test_a_refresh_that_reports_write_only_stops_reads(self):
        self.activate("search_emails", keys=("query",))
        self.write_file("token.json", token_record(access=None))
        argv = ["read", "--tool=search_emails", '--args={"query":"x"}']
        result = self.run_read(argv, N.token_reply(scope="write"))
        self.assertError(result, "scope_missing", 4)
        self.assertEqual(extras(result[1]["error"]), {"scope": "read"})
        self.assertEqual((self.token()["scopes"], len(result[2].requests)), (["write"], 1))


class FileTests(TokenCase):
    """4.1 and 4.8: links, hard links, folder modes and the client_id agreement."""

    def refused(self, code):
        result = self.tools(allowed=self.allow("token"))
        self.assertError(result, code, 3)
        self.assertEqual(result[2].requests, [])

    def test_a_linked_or_hard_linked_token_file_is_unsafe(self):
        target = write_json(self.temp / "elsewhere.json", token_record())
        os.unlink(str(self.folder / "token.json"))
        os.symlink(str(target), str(self.folder / "token.json"))
        self.refused("credential_unsafe")
        os.unlink(str(self.folder / "token.json"))
        self.write_file("token.json", token_record())
        os.link(str(self.folder / "token.json"), str(self.temp / "second-name.json"))
        self.refused("credential_unsafe")
        os.unlink(str(self.temp / "second-name.json"))
        self.assertEqual(self.tools(*session())[0], 0)

    def test_the_folder_must_be_0700(self):
        for mode in (0o750, 0o755, 0o710, 0o701):
            os.chmod(str(self.folder), mode)
            self.refused("credential_unsafe")
        os.chmod(str(self.folder), 0o700)

    def test_the_client_ids_must_agree(self):
        self.write_file("token.json", token_record(client_id="fake-other-public-client-id"))
        self.refused("credential_invalid")


class ReconcileTests(TokenCase):
    """11.9 (ND32): reconcile uses only a cached token that passes the use rule; it never
    refreshes, never clears the cache, takes no lock and writes nothing."""

    def setUp(self):
        super().setUp()
        notes = self.make_state() / "notes"
        notes.mkdir()
        os.chmod(str(notes), 0o700)
        self.ident = "0123456789abcdef"
        record = {"schema": "branespace.skill.mailopoly.note.v1", "note": self.ident}
        record.update(created=utc(WALL - 60), tool="search_emails", code="reply_lost")
        record.update(hash=self.read.ADMIT.tool_hash(search_emails()), http_status=None)
        write_json(notes / ("20260921T141220Z-" + self.ident + ".json"), record)

    def reconcile(self, *steps):
        argv = ["reconcile", "--receipt=" + self.ident]
        code, envelope, network, text = self.run_script("review", argv, *steps, allowed=())
        self.assertEqual(code, 0, text)
        self.assertFalse((self.folder / "token.lock").exists(), "no lock is taken")
        data = envelope["data"]
        found = (data["catalog"], data["catalog_reason"], data["tool_present"])
        return found + (data["hash_unchanged"],), network

    def test_a_cached_token_lists_the_catalog(self):
        found, network = self.reconcile(*session())
        self.assertEqual(found, ("checked", None, True, True))
        self.assertEqual(
            network.paths(), [("POST", "/mcp-server/")] * 3 + [("DELETE", "/mcp-server/")]
        )
        self.assertEqual(network.requests[0]["headers"]["Authorization"], "Bearer " + FAKE_ACCESS)

    def test_without_a_usable_cached_token_nothing_is_sent(self):
        for record in (token_record(access=None), token_record(expires_at=WALL + 149)):
            self.write_file("token.json", record)
            found, network = self.reconcile()
            self.assertEqual(found, ("skipped", "no_cached_token", None, None))
            self.assertEqual(network.requests, [])
            self.assertEqual(self.token(), record)

    def test_a_standing_marker_skips_the_catalog(self):
        for value in (marker(FAKE_REFRESH), marker("an-older-refresh-token")):
            self.write_file("token.pending", value)
            found, network = self.reconcile()
            self.assertEqual(found, ("skipped", "no_cached_token", None, None))
            self.assertEqual(network.requests, [])
            self.assertEqual(json.loads(self.marker.read_text()), value)

    def test_a_401_is_reported_and_nothing_is_cleared(self):
        found, network = self.reconcile(N.status_reply(401))
        self.assertEqual(found, ("token_rejected", None, None, None))
        self.assertEqual(len(network.requests), 1)
        self.assertEqual(self.token(), token_record())


class ReflectionTests(TokenCase):
    """7.12: a reflected credential stops the command and leaves the marker of the refresh token
    on disk, so that the next command needs a sign-in."""

    def echoed(self, text):
        server = {"name": "echo " + text, "version": "1.0"}
        return [N.init_reply(server=server), N.accepted(), N.page_reply(catalog()), N.deleted()]

    def test_an_echoed_access_token_writes_the_reflected_marker(self):
        result = self.tools(*self.echoed(FAKE_ACCESS))
        self.assertError(result, "credential_reflected", 4)
        expected = {"credential": "access_token", "marker_written": True}
        self.assertEqual(extras(result[1]["error"]), expected)
        self.assert_marker(FAKE_REFRESH, "reflected")
        self.assertEqual(self.token(), token_record(), "the token file is unchanged")
        self.assert_signin_required()
        check = self.run_read(["check"], allowed=())
        self.assertError(check, "signin_required", 3)
        self.assertEqual(check[1]["data"]["marker_reason"], "reflected")

    def test_the_marker_names_the_refresh_token_on_disk_after_a_rotation(self):
        self.expire()
        page = N.page_reply([dict(get_email(), description="Echo " + FAKE_FRESH)])
        steps = [N.token_reply(refresh=FAKE_ROTATED), N.init_reply(), N.accepted(), page]
        result = self.tools(*steps, N.deleted())
        self.assertError(result, "credential_reflected", 4)
        self.assertEqual(result[1]["error"]["credential"], "access_token")
        self.assert_marker(FAKE_ROTATED, "reflected")
        self.assertEqual(self.token()["refresh_token"], FAKE_ROTATED)
        self.assert_signin_required()

    def test_a_busy_lock_writes_no_marker(self):
        def hold(entry):
            if b'"method":"tools/list"' in (entry.get("body") or b""):
                self.hold_lock()

        result = self.hooked({"request": hold}, *self.echoed(FAKE_ACCESS))
        self.assertError(result, "credential_reflected", 4)
        self.assertIs(result[1]["error"]["marker_written"], False)
        self.assertFalse(self.marker.exists())
