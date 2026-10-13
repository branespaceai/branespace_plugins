"""The OAuth credential: one refresh grant and a read-scope check per command, and the user-only
sign-in that saves it, with PKCE and the out-of-band redirect, in the user's own terminal."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import stat
import unittest
from urllib.parse import parse_qsl, urlsplit

from tests.fakes import (
    EXPIRY,
    FAKE_ACCESS,
    FAKE_CLIENT_ID,
    FAKE_CODE,
    FAKE_PAT,
    FAKE_REFRESH,
    FAKE_SECRET,
    OAUTH_CREDENTIAL,
    OAUTH_TOKEN_URL,
    PROJECT,
    READ_SCOPES,
    TOKEN_INFO_URL,
    ScriptTestCase,
    form,
    http_error,
    oauth_steps,
    oauth_token,
    page,
    project_node,
    sent,
    single,
    task_node,
    token_info,
    user_node,
)
from tests.support import SIGNIN, load_module

SCOPES = sorted(READ_SCOPES.split())


class RefreshTests(ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.oauth = self.home_with("oauth", credential=OAUTH_CREDENTIAL)

    def test_every_network_command_refreshes_then_checks_the_scopes(self):
        code, envelope, opener, _ = self.execute(
            ["whoami"], *oauth_steps(), single(user_node()), home=self.oauth
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            sent(opener), ["POST /-/oauth_token", "POST /-/token_info", "GET /api/1.0/users/me"]
        )
        grant, check, read = opener.requests
        self.assertEqual(grant["url"], OAUTH_TOKEN_URL)
        self.assertEqual(
            form(grant),
            {
                "grant_type": "refresh_token",
                "refresh_token": FAKE_REFRESH,
                "client_id": FAKE_CLIENT_ID,
                "client_secret": FAKE_SECRET,
            },
        )
        self.assertEqual((check["url"], form(check)), (TOKEN_INFO_URL, {"token": FAKE_ACCESS}))
        self.assertEqual(read["headers"]["Authorization"], "Bearer " + FAKE_ACCESS)
        for request in opener.requests[:2]:
            self.assertNotIn("Authorization", request["headers"])
            self.assertEqual(
                request["headers"]["Content-type"], "application/x-www-form-urlencoded"
            )
        data = envelope["data"]
        self.assertEqual((data["credential_kind"], data["scopes"]), ("oauth", SCOPES))
        self.assertIsNone(data["token_expires_at"], "the one-hour access token's exp is not shown")
        self.assertNotIn("2026-09-21T15:13:20Z", json.dumps(envelope))
        steps = (*oauth_steps(), single(project_node()), page([task_node()]))
        code, _, opener, _ = self.execute(
            ["tasks", "--project=" + PROJECT], *steps, home=self.oauth
        )
        self.assertEqual((code, len(opener.requests)), (0, 4))

    def test_a_scope_beyond_the_read_scopes_stops_before_any_read(self):
        for extra in ("tasks:write", "tasks:delete", "default", "openid", "email", "stories:write"):
            steps = (oauth_token(), token_info(scope=READ_SCOPES + " " + extra))
            result = self.execute(["task", "--task=1"], *steps, home=self.oauth)
            self.assertError(result, "scope_excess", 4)
            self.assertEqual(result[1]["error"]["scopes"], [extra])
            self.assertEqual(len(result[2].requests), 2, "nothing is read")
        many = " ".join("extra_" + chr(97 + number) + ":write" for number in range(25))
        steps = (oauth_token(), token_info(scope=READ_SCOPES + " " + many))
        result = self.execute(["whoami"], *steps, home=self.oauth)
        self.assertError(result, "scope_excess", 4)
        self.assertEqual(result[1]["error"]["scopes"], sorted(many.split())[:20], "at most 20")
        steps = (oauth_token(), token_info(scope="tasks:read"))
        result = self.execute(["whoami"], *steps, single(user_node()), home=self.oauth)
        self.assertEqual((result[0], result[1]["data"]["scopes"]), (0, ["tasks:read"]))

    def test_token_check_replies_are_strict(self):
        for reply in (
            token_info(active=False, scope=READ_SCOPES),
            token_info(active="true", scope=READ_SCOPES),
            token_info(exp="2105000000", scope=READ_SCOPES),
            token_info(exp=None, scope=READ_SCOPES),
            token_info(scope=None),
            token_info(scope=7),
            token_info(scope="x" * 4097),
        ):
            result = self.execute(["whoami"], oauth_token(), reply, home=self.oauth)
            self.assertIn(result[1]["error"]["code"], ("unauthorized", "bad_response"))
            self.assertEqual(len(result[2].requests), 2)
        inactive = self.execute(
            ["whoami"], oauth_token(), token_info(active=False, scope=READ_SCOPES), home=self.oauth
        )
        self.assertError(inactive, "unauthorized", 4)
        for reply in (
            token_info(active=False),
            token_info(active="true"),
            token_info(exp="2105000000"),
            token_info(exp=None),
            token_info(exp=0),
            token_info(exp=253402300800),
        ):
            result = self.execute(["whoami"], single(user_node()), reply)
            self.assertIn(result[1]["error"]["code"], ("unauthorized", "bad_response"))
            self.assertEqual(len(result[2].requests), 2, "a PAT's check is strict too")
        self.assertError(
            self.execute(["whoami"], single(user_node()), token_info(exp=None)), "bad_response", 1
        )

    def test_exchange_replies_are_strict_and_their_data_is_never_kept(self):
        for reply in (
            oauth_token(lifetime=59),
            oauth_token(lifetime=86401),
            oauth_token(lifetime="3600"),
            oauth_token(token_type="mac"),
            oauth_token(access_token="has space"),
            oauth_token(access_token="Bearer" + FAKE_ACCESS),
            oauth_token(access_token=None),
        ):
            result = self.execute(["whoami"], reply, home=self.oauth)
            self.assertError(result, "bad_response", 1)
        steps = (
            oauth_token(token_type="Bearer"),
            token_info(scope=READ_SCOPES),
            single(user_node()),
        )
        self.assertEqual(self.execute(["whoami"], *steps, home=self.oauth)[0], 0)

    def test_a_rotated_refresh_token_stops_the_command(self):
        result = self.execute(["whoami"], oauth_token(refresh="another-refresh"), home=self.oauth)
        self.assertError(result, "refresh_rotated", 4)
        self.assertEqual(len(result[2].requests), 1)
        steps = (oauth_token(refresh=FAKE_REFRESH), token_info(scope=READ_SCOPES))
        self.assertEqual(
            self.execute(["whoami"], *steps, single(user_node()), home=self.oauth)[0], 0
        )

    def test_token_endpoint_statuses(self):
        for status, code, exit_code in (
            (400, "unauthorized", 4),
            (401, "unauthorized", 4),
            (403, "asana_unavailable", 8),
            (429, "rate_limited", 7),
            (500, "asana_unavailable", 8),
        ):
            result = self.execute(
                ["whoami"], http_error(status, url=OAUTH_TOKEN_URL), home=self.oauth
            )
            self.assertError(result, code, exit_code)
            self.assertNotIn("private-error-body-text", result[3])
            self.assertEqual(
                result[1]["calls"], [{"endpoint": "POST /-/oauth_token", "status": status}]
            )

    def test_a_pat_never_sends_the_token_check_outside_whoami(self):
        steps = (single(project_node()), page([task_node()]))
        code, _, opener, _ = self.execute(["tasks", "--project=" + PROJECT], *steps)
        self.assertEqual((code, [r["method"] for r in opener.requests]), (0, ["GET", "GET"]))
        code, envelope, opener, _ = self.execute(["whoami"], single(user_node()), token_info())
        self.assertEqual(envelope["data"]["scopes"], None, "a PAT's scope is never printed")
        self.assertEqual(form(opener.requests[1]), {"token": FAKE_PAT})


class SignInTests(ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.bare = self.home_with("bare", without=("token",))
        self.prompts = []

    def answers(self, *values):
        values = list(values or (FAKE_CLIENT_ID, FAKE_SECRET, FAKE_CODE))

        def ask(prompt):
            self.prompts.append(prompt)
            return values.pop(0)

        return ask

    def sign_in(self, *steps, home=None, writes=1, ask=None, terminal=lambda: True):
        steps = steps or (oauth_token(refresh=FAKE_REFRESH), oauth_steps()[1])
        return self.execute(
            ["sign-in"],
            *steps,
            home=self.bare if home is None else home,
            terminal=terminal,
            ask=ask or self.answers(),
            writes=writes,
        )

    def test_sign_in_saves_exactly_the_oauth_credential_once(self):
        code, envelope, opener, _ = self.sign_in()
        self.assertEqual(code, 0)
        self.assertEqual(
            envelope["data"], {"credential": "saved", "credential_kind": "oauth", "scopes": SCOPES}
        )
        path = self.bare / ".config" / "branespace-asana" / "token.json"
        self.assertEqual(stat.S_IMODE(os.lstat(str(path)).st_mode), 0o600)
        self.assertEqual(json.loads(path.read_text()), OAUTH_CREDENTIAL)
        self.assertEqual(sent(opener), ["POST /-/oauth_token", "POST /-/token_info"])
        grant = form(opener.requests[0])
        verifier = grant.pop("code_verifier")
        self.assertEqual(
            grant,
            {
                "grant_type": "authorization_code",
                "client_id": FAKE_CLIENT_ID,
                "client_secret": FAKE_SECRET,
                "redirect_uri": "urn:ietf:wg:oauth:2.0:oob",
                "code": FAKE_CODE,
            },
        )
        self.assertEqual(form(opener.requests[1]), {"token": FAKE_ACCESS})
        address = [line for line in self.prompts[2].splitlines() if line.startswith("https://")][0]
        parts = urlsplit(address)
        self.assertEqual(
            (parts.scheme, parts.netloc, parts.path),
            ("https", "app.asana.com", "/-/oauth_authorize"),
        )
        self.assertNotIn("+", parts.query, "spaces in the scope are %20")
        fields = dict(parse_qsl(parts.query, strict_parsing=True))
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(
            b"="
        )
        self.assertEqual(fields.pop("code_challenge"), challenge.decode())
        self.assertGreaterEqual(len(fields.pop("state")), 20)
        self.assertEqual(
            fields,
            {
                "client_id": FAKE_CLIENT_ID,
                "redirect_uri": "urn:ietf:wg:oauth:2.0:oob",
                "response_type": "code",
                "code_challenge_method": "S256",
                "scope": READ_SCOPES,
            },
        )
        self.assertEqual(len(self.prompts), 3)
        self.assertTrue(all("not shown" in prompt for prompt in self.prompts))

    def test_sign_in_needs_a_terminal_and_asks_nothing_otherwise(self):
        result = self.execute(["sign-in"], home=self.bare)
        self.assertError(result, "terminal_required", 2)
        self.assertEqual((result[2].requests, self.prompts), ([], []))

    def test_an_existing_file_or_link_stops_before_any_question(self):
        result = self.sign_in(home=self.home, writes=0)
        self.assertError(result, "credential_exists", 3)
        self.assertEqual((result[2].requests, self.prompts), ([], []))
        linked = self.home_with("linked", without=("token",))
        os.symlink(
            "/nonexistent/target", str(linked / ".config" / "branespace-asana" / "token.json")
        )
        result = self.sign_in(home=linked, writes=0)
        self.assertError(result, "credential_exists", 3)
        unsafe = self.home_with("unsafe", without=("token",), folder_mode=0o755)
        self.assertError(self.sign_in(home=unsafe, writes=0), "credential_unsafe", 3)
        self.assertError(
            self.sign_in(home=self.temp / "nowhere", writes=0), "credential_missing", 3
        )

    def test_typed_values_follow_the_token_rule(self):
        for values in (("", FAKE_SECRET, FAKE_CODE), (FAKE_CLIENT_ID, "a b", FAKE_CODE)):
            result = self.sign_in(ask=self.answers(*values), writes=0)
            self.assertError(result, "input_invalid", 2)
            self.assertEqual(result[2].requests, [])
        result = self.sign_in(ask=self.answers(FAKE_CLIENT_ID, FAKE_SECRET, "YOUR_CODE"), writes=0)
        self.assertError(result, "input_invalid", 2)
        padded = self.answers(" " + FAKE_CLIENT_ID + " ", FAKE_SECRET + "\n", FAKE_CODE)
        self.assertEqual(self.sign_in(ask=padded)[0], 0)

    def test_nothing_is_saved_when_asana_refuses_or_the_scopes_are_too_broad(self):
        for steps, code, exit_code in (
            ((http_error(400, url=OAUTH_TOKEN_URL),), "sign_in_refused", 4),
            ((http_error(401, url=OAUTH_TOKEN_URL),), "sign_in_refused", 4),
            ((oauth_token(),), "bad_response", 1),
            ((oauth_token(refresh="has space"),), "bad_response", 1),
            (
                (oauth_token(refresh=FAKE_REFRESH), token_info(scope=READ_SCOPES + " tasks:write")),
                "scope_excess",
                4,
            ),
            (
                (oauth_token(refresh=FAKE_REFRESH), token_info(active=False, scope=READ_SCOPES)),
                "unauthorized",
                4,
            ),
        ):
            self.prompts.clear()
            self.assertError(self.sign_in(*steps, writes=0), code, exit_code)
        self.assertFalse((self.bare / ".config" / "branespace-asana" / "token.json").exists())

    def test_the_module_creates_the_file_exclusively(self):
        signin = load_module(SIGNIN)
        folder = os.open(str(self.bare / ".config" / "branespace-asana"), os.O_RDONLY)
        self.addCleanup(os.close, folder)
        signin.save(folder, b"{}\n")
        with self.assertRaises(signin.Refused) as caught:
            signin.save(folder, b"{}\n")
        self.assertEqual(caught.exception.code, "credential_exists")
        os.unlink(str(self.bare / ".config" / "branespace-asana" / "token.json"))
        self.assertEqual(signin.TOKEN_FILE, "token.json")

    def test_the_saved_file_is_accepted_by_every_later_command(self):
        self.assertEqual(self.sign_in()[0], 0)
        steps = (*oauth_steps(), single(user_node()))
        code, envelope, _, _ = self.execute(["whoami"], *steps, home=self.bare)
        self.assertEqual((code, envelope["data"]["credential_kind"]), (0, "oauth"))
        self.assertIsNone(envelope["data"]["token_expires_at"])
        code, envelope, _, _ = self.execute(["whoami"], single(user_node()), token_info())
        self.assertEqual(envelope["data"]["token_expires_at"], "2036-09-14T10:13:20Z", "a PAT's")
        self.assertEqual(EXPIRY, 2105000000)


if __name__ == "__main__":
    unittest.main()
