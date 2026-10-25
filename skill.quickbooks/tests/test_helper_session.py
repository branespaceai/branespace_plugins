"""The user's helper, tested with stubs and a temporary home folder: its arguments, the token
replies it accepts, the lock, the curl file it writes, the refresh it never repeats, the secrets
it never puts in a command line or prints, and its sources. No network and no real keyring."""

import ast
import base64
import fcntl
import json
import os
import socket
import ssl
import stat
import sys
import unittest
import unittest.mock
import urllib.error
import urllib.parse
import urllib.request

from tests.helper_fakes import (
    ACCESS,
    CLIENT_ID,
    CLIENT_SECRET,
    CODE,
    HELPER,
    NEW_ACCESS,
    NEW_REFRESH,
    REALM,
    REFRESH,
    HelperTestCase,
    load_helper,
    reply,
    run_helper_tests_under_python_3_9,
    tokens,
)

ACCOUNT = "sandbox-" + REALM
STDLIB = {"base64", "contextlib", "fcntl", "getpass", "json", "os", "re", "secrets", "socket",
          "ssl", "stat", "subprocess", "sys", "time", "urllib.error", "urllib.parse",
          "urllib.request"}


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.source = HELPER.read_text(encoding="ascii")
        self.tree = ast.parse(self.source, feature_version=(3, 9))

    def test_standard_library_only_and_python_3_9_syntax(self):
        imported = set()
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module)
        self.assertEqual(imported, STDLIB)
        for banned in ("shell=True", "os.system", "eval(", "exec(", "pickle", "os.popen",
                       "print(token", "print(secret", "#!"):
            self.assertNotIn(banned, self.source)
        self.assertFalse(HELPER.stat().st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH))
        self.assertIn('\nif __name__ == "__main__":\n    sys.exit(main())\n', self.source)

    def test_programs_run_only_through_one_wrapper_with_input_on_stdin(self):
        calls = [node for node in ast.walk(self.tree) if isinstance(node, ast.Attribute)
                 and isinstance(node.value, ast.Name) and node.value.id == "subprocess"]
        self.assertEqual([node.attr for node in calls], ["run"])
        helper = load_helper()
        seen = []

        def fake_run(command, **options):
            seen.append((command, options))
            return None

        with unittest.mock.patch.object(helper.subprocess, "run", fake_run):
            helper._run([helper.SECURITY, "-i"], "add-generic-password -w x")
        ((command, options),) = seen
        self.assertEqual(command, [helper.SECURITY, "-i"])
        self.assertEqual(options, {"input": "add-generic-password -w x", "capture_output": True,
                                   "text": True, "timeout": 300, "check": False})

    def test_it_talks_only_to_intuit_s_documented_endpoints(self):
        helper = load_helper()
        self.assertEqual(helper.TOKEN_URL,
                         "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer")
        self.assertEqual(helper.REVOKE_URL,
                         "https://developer.api.intuit.com/v2/oauth2/tokens/revoke")
        self.assertEqual(helper.AUTHORIZE_URL, "https://appcenter.intuit.com/connect/oauth2")
        self.assertEqual(helper.SCOPE, "com.intuit.quickbooks.accounting")
        self.assertEqual(helper.REDIRECT_URI, "http://localhost:8765/callback")
        urls = {node.value for node in ast.walk(self.tree) if isinstance(node, ast.Constant)
                and isinstance(node.value, str) and "://" in node.value}
        self.assertEqual(urls, {helper.TOKEN_URL, helper.REVOKE_URL, helper.AUTHORIZE_URL,
                                helper.REDIRECT_URI})
        # Proxies from the environment are ignored, and no redirect is followed.
        with unittest.mock.patch.dict(os.environ, {"HTTPS_PROXY": "http://127.0.0.1:9"}):
            opener = helper._opener()
        names = [type(handler).__name__ for handler in opener.handlers]
        self.assertIn("_NoRedirect", names)
        self.assertNotIn("HTTPRedirectHandler", names)
        self.assertFalse([handler for handler in opener.handlers
                          if isinstance(handler, urllib.request.ProxyHandler) and handler.proxies])
        self.assertIsNone(helper._NoRedirect().redirect_request(None, None, 302, "", {}, "x"))

    def test_version_and_usage_match_the_plugin_and_the_documents(self):
        helper = load_helper()
        with open(str(HELPER.parents[1] / "plugin.json"), encoding="utf-8") as handle:
            self.assertEqual(helper.VERSION, json.load(handle)["version"])
        lines = helper.USAGE.splitlines()
        self.assertEqual(len(lines), 8)
        shapes = [line.split("qbo_session.py ", 1)[1].split("  ")[0] for line in lines[1:7]]
        self.assertEqual(shapes, ["credentials ENV", "connect ENV", "authorize sandbox",
                                  "refresh ENV REALM", "status ENV REALM", "disconnect ENV REALM"])
        self.assertEqual(sorted(helper.SHAPES), sorted(shape.split()[0] for shape in shapes))
        self.assertIn("before each session and after HTTP 401", lines[4])
        self.assertIn("refresh token", lines[2])

    def test_the_helper_tests_pass_under_python_3_9(self):
        # ast and ruff check only the syntax; a newer library call fails on the macOS system
        # Python 3.9, so these tests also run there whenever such an interpreter exists.
        if sys.version_info[:2] == (3, 9):
            self.skipTest("this run is Python 3.9 already")
        result = run_helper_tests_under_python_3_9()
        if result is None:
            self.skipTest("no Python 3.9 on this computer")
        self.assertEqual(result.returncode, 0, result.stderr[-3000:])


class ArgumentTests(HelperTestCase):
    def test_documented_shapes_parse(self):
        parse = self.module.parse_args
        self.assertEqual(parse(["credentials", "sandbox"]), ("credentials", "sandbox", None))
        self.assertEqual(parse(["connect", "production"]), ("connect", "production", None))
        self.assertEqual(parse(["authorize", "sandbox"]), ("authorize", "sandbox", None))
        for command in ("refresh", "status", "disconnect"):
            self.assertEqual(parse([command, "production", REALM]), (command, "production",
                                                                      REALM))

    def test_other_shapes_are_refused_before_anything_happens(self):
        bad = ([], ["refresh"], ["refresh", "sandbox"], ["refresh", "sandbox", REALM, "x"],
               ["connect", "sandbox", REALM], ["login", "sandbox"], ["refresh", "staging", REALM],
               ["refresh", "Sandbox", REALM], ["refresh", "sandbox", "0123"],
               ["refresh", "sandbox", "abc"], ["refresh", "sandbox", "1" * 21],
               ["refresh", "sandbox", ""], ["refresh", "sandbox", REALM + "\n"],
               ["authorize", "production"], ["--help"])
        for argv in bad:
            code, printed = self.run_helper(*argv)
            self.assertEqual(code, 2, argv)
            self.assertTrue(printed.strip(), argv)
        self.assertEqual(self.keyring.calls, [])
        self.assertEqual(self.opener.requests, [])
        self.assertFalse(self.folder.exists())

    def test_it_refuses_to_run_without_a_terminal(self):
        self.connected()
        self.terminal = False
        for argv in (("refresh", "sandbox", REALM), ("credentials", "sandbox"),
                     ("status", "sandbox", REALM)):
            code, printed = self.run_helper(*argv)
            self.assertEqual(code, 2)
            self.assertIn("own terminal", printed)
        self.assertEqual((self.keyring.calls, self.opener.requests), ([], []))

    def test_other_platforms_and_shared_folders_are_refused(self):
        self.connected()
        self.module.PLATFORM = "win32"
        code, printed = self.run_helper("refresh", "sandbox", REALM)
        self.assertEqual((code, self.opener.requests, self.keyring.calls), (2, [], []))
        self.assertIn("macOS and Linux", printed)
        self.assertFalse(self.folder.exists())
        self.module.PLATFORM = "darwin"
        (self.home / ".config").mkdir()
        os.symlink(str(self.home), str(self.folder))
        code, printed = self.run_helper("refresh", "sandbox", REALM)
        self.assertEqual((code, self.opener.requests), (2, []))
        self.assertIn("not a link", printed)

    def test_tls_variables_stop_every_command_that_contacts_intuit(self):
        self.connected()
        for name in ("SSL_CERT_FILE", "SSL_CERT_DIR", "SSLKEYLOGFILE"):
            with unittest.mock.patch.dict(os.environ, {name: str(self.home / "inspector.pem")}):
                for argv in (("refresh", "sandbox", REALM), ("disconnect", "sandbox", REALM),
                             ("connect", "sandbox"), ("authorize", "sandbox")):
                    code, printed = self.run_helper(*argv)
                    self.assertEqual(code, 2, argv)
                    self.assertIn("SSL_CERT_FILE, SSL_CERT_DIR or SSLKEYLOGFILE is set", printed)
                self.assertEqual((self.keyring.calls, self.opener.requests), ([], []))
                self.assertEqual(self.run_helper("status", "sandbox", REALM)[0], 0)
        self.assertFalse(self.folder.exists())


class TokenReplyTests(HelperTestCase):
    def test_a_complete_reply_is_accepted(self):
        parsed = self.module.parse_tokens(tokens())
        self.assertEqual((parsed["access"], parsed["refresh"], parsed["expires_in"]),
                         (NEW_ACCESS, NEW_REFRESH, 3600))
        self.assertEqual((parsed["refresh_expires_in"], parsed["hard_expires_in"]),
                         (8640000, 157680000))
        bare = tokens()
        del bare["x_refresh_token_expires_in"], bare["x_refresh_token_hard_expires_in"]
        self.assertIsNone(self.module.parse_tokens(bare)["hard_expires_in"])
        self.assertEqual(self.module.parse_tokens(tokens(token_type="Bearer"))["access"],
                         NEW_ACCESS)

    def test_replies_that_are_off_are_refused(self):
        bad = (None, [], {}, tokens(access=""), tokens(refresh=""), tokens(access=None),
               tokens(access="x" * 15), tokens(access="a" * 4097), tokens(refresh="r" * 513),
               tokens(access="-" + "a" * 20), tokens(refresh="RT" + " " * 20),
               tokens(access="AT " + "a" * 20), tokens(access="AT\\" + "a" * 20),
               tokens(access="AT/" + "a" * 20), tokens(refresh="RT+" + "a" * 20),
               tokens(access="AT" + '"' * 20), tokens(refresh="RT\n" + "a" * 20),
               tokens(access="AT" + "\u00e9" * 20), tokens(token_type="mac"),
               tokens(token_type=None), tokens(expires_in="3600"), tokens(expires_in=True),
               tokens(expires_in=3600.0), tokens(expires_in=0), tokens(expires_in=86401))
        for answer in bad:
            with self.assertRaises(self.module.Failed, msg=answer):
                self.module.parse_tokens(answer)
        self.assertIsNone(self.module.parse_tokens(
            tokens(x_refresh_token_expires_in="8640000"))["refresh_expires_in"])

    def test_the_token_request_is_one_form_post_with_basic_authentication(self):
        self.opener.replies.append(reply(200, tokens()))
        form = {"grant_type": "refresh_token", "refresh_token": REFRESH}
        parsed = self.module.token_request(CLIENT_ID, CLIENT_SECRET, form)
        self.assertEqual(parsed["refresh"], NEW_REFRESH)
        (sent,) = self.opener.requests
        self.assertEqual((sent["url"], sent["method"]), (self.module.TOKEN_URL, "POST"))
        basic = base64.b64encode((CLIENT_ID + ":" + CLIENT_SECRET).encode()).decode()
        self.assertEqual(sent["headers"]["Authorization"], "Basic " + basic)
        self.assertEqual(sent["headers"]["Accept"], "application/json")
        self.assertEqual(sent["headers"]["Content-type"], "application/x-www-form-urlencoded")
        self.assertEqual(sent["headers"]["X-include-refresh-token-hard-expires-in"], "true")
        self.assertEqual(urllib.parse.parse_qs(sent["data"].decode()),
                         {"grant_type": ["refresh_token"], "refresh_token": [REFRESH]})
        self.assertEqual(sent["timeout"], 60)

    def test_errors_are_classified_without_repeating_anything(self):
        cases = (
            (reply(400, {"error": "invalid_grant", "error_description": "x"}), "http",
             (400, "invalid_grant")),
            (reply(401, {"error": "invalid_client"}), "http", (401, "invalid_client")),
            (reply(400, b"<html>not json</html>"), "http", (400, "")),
            (reply(400, {"error": "Not A Code!"}), "http", (400, "")),
            (reply(302, b""), "http", (302, "")),
            (reply(503, b""), "http", (503, "")),
            (reply(200, b"not json"), "reply", (200, "")),
            (urllib.error.URLError(ConnectionResetError()), "network", (None, "")),
            (urllib.error.URLError(socket.timeout()), "network", (None, "")),
            (socket.timeout(), "network", (None, "")),
            (ConnectionResetError(), "network", (None, "")),
        )
        for answer, code, (status, error) in cases:
            self.opener.replies[:] = [answer]
            with self.assertRaises(self.module.Failed) as raised:
                self.module.token_request(CLIENT_ID, CLIENT_SECRET, {"grant_type": "x"})
            self.assertEqual((raised.exception.code, raised.exception.status,
                              raised.exception.error), (code, status, error), answer)
        for reason, refusal in ((socket.gaierror(), "not_sent"),
                                (ConnectionRefusedError(), "not_sent"),
                                (ssl.SSLCertVerificationError(), "certificate")):
            self.opener.replies[:] = [urllib.error.URLError(reason)]
            with self.assertRaises(self.module.Refused) as raised:
                self.module.token_request(CLIENT_ID, CLIENT_SECRET, {"grant_type": "x"})
            self.assertEqual(raised.exception.code, refusal)


class RefreshTests(HelperTestCase):
    def test_a_refresh_saves_the_new_refresh_token_before_the_curl_file(self):
        self.connected()
        order = []
        write = self.module.write_private

        def spy(folder, name, text):
            order.append((name, self.saved(ACCOUNT), len(self.opener.requests)))
            write(folder, name, text)

        self.module.write_private = spy
        code, printed = self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual(code, 0, printed)
        # The failed mark comes before anything is sent, the curl file only once the keyring
        # holds the new refresh token.
        self.assertEqual(order[:2], [(ACCOUNT + ".failed", REFRESH, 0),
                                     (ACCOUNT + ".curl", NEW_REFRESH, 1)])
        self.assertEqual(self.saved(ACCOUNT), NEW_REFRESH)
        path = self.folder / (ACCOUNT + ".curl")
        self.assertEqual(path.read_text(), f'header = "Authorization: Bearer {NEW_ACCESS}"\n')
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.folder.stat().st_mode), 0o700)
        self.assertEqual(sorted(entry.name for entry in self.folder.iterdir()),
                         sorted([ACCOUNT + ".curl", ACCOUNT + ".json", ACCOUNT + ".lock"]))
        saved = json.loads((self.folder / (ACCOUNT + ".json")).read_text())
        self.assertEqual(saved, {"saved_at": self.now, "expires_in": 3600,
                                 "refresh_expires_in": 8640000, "hard_expires_in": 157680000})
        self.assertIn("about 60 minutes", printed)
        self.assertIn("100 more days", printed)
        self.assertIn("1825 days", printed)
        self.assert_no_secret(printed)

    def test_the_curl_file_is_replaced_in_one_step_and_never_through_a_link(self):
        self.connected()
        self.folder.mkdir(parents=True)
        outside = self.home / "outside.txt"
        outside.write_text("untouched\n")
        os.symlink(str(outside), str(self.folder / (ACCOUNT + ".curl")))
        code, _ = self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual(code, 0)
        path = self.folder / (ACCOUNT + ".curl")
        self.assertFalse(path.is_symlink())
        self.assertEqual(outside.read_text(), "untouched\n")
        self.assertEqual(path.read_text().count("\n"), 1)
        self.assertFalse([entry for entry in os.listdir(str(self.folder))
                          if entry.endswith(".tmp")])

    def test_a_second_run_refuses_while_the_lock_is_held(self):
        self.connected()
        self.folder.mkdir(parents=True)
        handle = os.open(str(self.folder / (ACCOUNT + ".lock")), os.O_RDWR | os.O_CREAT, 0o600)
        self.addCleanup(os.close, handle)
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for argv in (("refresh", "sandbox", REALM), ("disconnect", "sandbox", REALM)):
            code, printed = self.run_helper(*argv)
            self.assertEqual(code, 2)
            self.assertIn("holds the lock", printed)
        self.assertEqual((self.keyring.calls, self.opener.requests), ([], []))
        fcntl.flock(handle, fcntl.LOCK_UN)
        code, _ = self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual(code, 0)

    def test_a_failed_refresh_is_never_repeated(self):
        for failure in (reply(400, {"error": "invalid_grant"}), reply(500, b""),
                        reply(200, {"access_token": "x"}), ConnectionResetError(),
                        urllib.error.URLError(socket.timeout())):
            with self.subTest(failure=failure):
                self.setUp()
                self.connected()
                code, printed = self.run_helper("refresh", "sandbox", REALM, replies=[failure])
                self.assertEqual(code, 1, printed)
                self.assertRegex(printed, "never repeats a refresh.*again with new tokens")
                self.assertTrue((self.folder / (ACCOUNT + ".failed")).exists())
                self.assertFalse((self.folder / (ACCOUNT + ".curl")).exists())
                self.assertEqual(len(self.opener.requests), 1)
                code, printed = self.run_helper("refresh", "sandbox", REALM)
                self.assertEqual(code, 2)
                self.assertIn("Connect the company again with new tokens", printed)
                self.assertEqual(len(self.opener.requests), 1)
                code, printed = self.run_helper("status", "sandbox", REALM)
                self.assertIn("The last refresh failed", printed)
                self.assert_no_secret(printed)
        # Connecting again with a new refresh token clears the mark, and the next refresh runs.
        code, _ = self.run_helper("connect", "sandbox", answers=[REALM, NEW_REFRESH],
                                  replies=[reply(200, tokens())])
        self.assertEqual(code, 0)
        self.assertFalse((self.folder / (ACCOUNT + ".failed")).exists())
        code, _ = self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual(code, 0)

    def test_a_refresh_cut_off_after_it_was_sent_is_never_repeated(self):
        # A run killed after Intuit answered (here while the keyring saves the new token) runs
        # no except clause: the mark written before the request still stops the next run.
        class Killed(BaseException):
            pass

        self.connected()
        mark, marks = self.folder / (ACCOUNT + ".failed"), []
        self.opener.before_each = lambda: marks.append(mark.exists())
        self.keyring.raise_on_write = Killed()
        with self.assertRaises(Killed):
            self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual((marks, mark.exists()), ([True], True))
        self.keyring.raise_on_write = None
        code, printed = self.run_helper("refresh", "sandbox", REALM)
        self.assertEqual(code, 2)
        self.assertIn("Connect the company again", printed)
        self.assertEqual(len(self.opener.requests), 1)
        self.assertIn("cut off", self.run_helper("status", "sandbox", REALM)[1])

    def test_a_refresh_that_never_left_this_computer_may_run_again(self):
        for failure, advice in ((socket.gaierror(), "Try again later"),
                                (ssl.SSLCertVerificationError(), "Install Certificates")):
            self.setUp()
            self.connected()
            code, printed = self.run_helper("refresh", "sandbox", REALM,
                                            replies=[urllib.error.URLError(failure)])
            self.assertEqual(code, 2)
            self.assertIn("nothing was sent", printed)
            self.assertIn(advice, printed)
            self.assertFalse((self.folder / (ACCOUNT + ".failed")).exists())
            code, _ = self.run_helper("refresh", "sandbox", REALM,
                                      replies=[reply(200, tokens())])
            self.assertEqual(code, 0)

    def test_a_keyring_that_does_not_keep_the_new_token_marks_the_connection(self):
        self.connected()
        self.keyring.keep_writes = False
        code, printed = self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual(code, 2)
        self.assertIn("did not keep", printed)
        self.assertFalse((self.folder / (ACCOUNT + ".curl")).exists())
        self.assertTrue((self.folder / (ACCOUNT + ".failed")).exists())
        self.assert_no_secret(printed)

    def test_missing_credentials_or_connection_send_nothing(self):
        code, printed = self.run_helper("refresh", "sandbox", REALM)
        self.assertEqual((code, self.opener.requests), (2, []))
        self.assertIn("credentials sandbox", printed)
        self.with_client()
        code, printed = self.run_helper("refresh", "sandbox", REALM)
        self.assertEqual((code, self.opener.requests), (2, []))
        self.assertIn("run connect or authorize", printed)


class SecretHandlingTests(HelperTestCase):
    def _every_flow(self):
        outputs = []
        outputs.append(self.run_helper("credentials", "sandbox",
                                       answers=[CLIENT_ID, CLIENT_SECRET]))
        outputs.append(self.run_helper("connect", "sandbox", answers=[REALM, REFRESH],
                                       replies=[reply(200, tokens())]))
        outputs.append(self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())]))
        outputs.append(self.run_helper("status", "sandbox", REALM))
        outputs.append(self.run_helper("disconnect", "sandbox", REALM, replies=[reply(200, b"")]))
        outputs.append(self.run_helper("connect", "sandbox", answers=[REALM, REFRESH],
                                       replies=[reply(200, tokens())]))
        outputs.append(self.run_helper("refresh", "sandbox", REALM,
                                       replies=[reply(400, {"error": "invalid_grant"})]))
        return outputs

    def test_secrets_never_reach_a_command_line_or_the_screen(self):
        for platform in ("darwin", "linux"):
            with self.subTest(platform=platform):
                self.setUp()
                self.module.PLATFORM = platform
                outputs = self._every_flow()
                self.assertEqual([code for code, _ in outputs], [0, 0, 0, 0, 0, 0, 1])
                for _, printed in outputs:
                    self.assert_no_secret(printed)
                self.assert_no_secret_in_argv()
                writes = [stdin for command, stdin in self.keyring.calls
                          if command[1:2] in (["-i"], ["store"])]
                self.assertTrue(writes)
                self.assertTrue(any(CLIENT_SECRET in stdin for stdin in writes))
                self.assertTrue(all(command[0] in (self.module.SECURITY, self.module.SECRET_TOOL)
                                    for command, _ in self.keyring.calls))

    def test_credentials_are_checked_saved_together_and_replaced(self):
        code, printed = self.run_helper("credentials", "production",
                                        answers=[CLIENT_ID, CLIENT_SECRET])
        self.assertEqual(code, 0)
        self.assertEqual(self.saved("production-client"), CLIENT_ID + ":" + CLIENT_SECRET)
        self.assertIn("Production keys", printed)
        self.assertTrue(all("not shown" in prompt for prompt in self.prompts))
        commands = [command for command, _ in self.keyring.calls]
        self.assertEqual(commands[0][1], "delete-generic-password")
        for answers in (["short", CLIENT_SECRET], [CLIENT_ID, "bad secret!"], [CLIENT_ID, ""],
                        [CLIENT_ID, CLIENT_ID], ["a:b" * 5, CLIENT_SECRET]):
            self.keyring.calls.clear()
            code, printed = self.run_helper("credentials", "sandbox", answers=answers)
            self.assertEqual(code, 2, answers)
            self.assertEqual(self.keyring.calls, [])
            self.assert_no_secret(printed)

    def test_connect_asks_only_for_the_realm_and_a_refresh_token_then_refreshes_once(self):
        # A macOS terminal line holds at most 1,023 characters and Intuit allows 4,096 for an
        # access token, so connect never asks for one.
        code, printed = self.run_helper("connect", "sandbox", answers=[REALM, REFRESH])
        self.assertEqual((code, self.prompts), (2, []))
        self.assertIn("credentials sandbox", printed)
        self.with_client()
        for answers in (["0123"], [REALM, "short"], [REALM, "bad token"],
                        [REALM, ACCESS + "x" * 500]):
            code, printed = self.run_helper("connect", "sandbox", answers=answers)
            self.assertEqual(code, 2, answers)
            self.assert_no_secret(printed)
        self.assertFalse([command for command, _ in self.keyring.calls
                          if command[1:2] in (["-i"], ["store"])])
        self.assertEqual(self.opener.requests, [])
        self.prompts.clear()
        code, printed = self.run_helper("connect", "sandbox", answers=[REALM, REFRESH],
                                        replies=[reply(200, tokens())])
        self.assertEqual((code, len(self.prompts)), (0, 2), printed)
        self.assertFalse([prompt for prompt in self.prompts if "ccess token" in prompt])
        (sent,) = self.opener.requests
        self.assertEqual(urllib.parse.parse_qs(sent["data"].decode()),
                         {"grant_type": ["refresh_token"], "refresh_token": [REFRESH]})
        self.assertEqual(self.saved(ACCOUNT), NEW_REFRESH)
        self.assertEqual((self.folder / (ACCOUNT + ".curl")).read_text(),
                         f'header = "Authorization: Bearer {NEW_ACCESS}"\n')
        self.assertIn("Refresh Access Token", printed)
        self.assertIn("1825 days", printed)

    def test_a_connect_that_could_not_reach_intuit_keeps_the_token_for_a_refresh(self):
        self.with_client()
        code, printed = self.run_helper("connect", "sandbox", answers=[REALM, REFRESH],
                                        replies=[urllib.error.URLError(socket.gaierror())])
        self.assertEqual(code, 2, printed)
        self.assertIn("nothing was sent", printed)
        self.assertEqual(self.saved(ACCOUNT), REFRESH)
        self.assertFalse((self.folder / (ACCOUNT + ".failed")).exists())
        code, _ = self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual(code, 0)

    def test_a_keyring_that_does_not_keep_a_value_says_which_and_what_to_run(self):
        self.keyring.keep_writes = False
        code, printed = self.run_helper("credentials", "sandbox",
                                        answers=[CLIENT_ID, CLIENT_SECRET])
        self.assertEqual(code, 2)
        self.assertIn("did not keep what you entered", printed)
        self.assertIn("run credentials again", printed)
        self.with_client()
        code, connect_printed = self.run_helper("connect", "sandbox", answers=[REALM, REFRESH])
        self.assertEqual((code, self.opener.requests), (2, []))
        self.assertIn("run connect again", connect_printed)
        for text in (printed, connect_printed):
            self.assertNotIn("marked as failed", text)
            self.assert_no_secret(text)
        self.assertFalse((self.folder / (ACCOUNT + ".failed")).exists())

    def test_credentials_hold_the_lock_of_the_key_set(self):
        self.folder.mkdir(parents=True)
        handle = os.open(str(self.folder / "sandbox-client.lock"), os.O_RDWR | os.O_CREAT)
        self.addCleanup(os.close, handle)
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        code, printed = self.run_helper("credentials", "sandbox",
                                        answers=[CLIENT_ID, CLIENT_SECRET])
        self.assertEqual((code, self.keyring.calls), (2, []))
        self.assertIn("holds the lock", printed)


class AuthorizeTests(HelperTestCase):
    def _address(self, printed):
        (line,) = [line for line in printed.splitlines() if line.startswith("https://")]
        return urllib.parse.parse_qs(urllib.parse.urlsplit(line).query)

    def _pasted(self, expected, **changes):
        query = {"code": CODE, "state": expected, "realmId": REALM}
        query.update(changes)
        return self.module.REDIRECT_URI + "?" + urllib.parse.urlencode(
            {key: value for key, value in query.items() if value is not None})

    def test_the_code_is_exchanged_once_after_the_state_checks_out(self):
        self.with_client()
        state = {}

        def answer(prompt):
            state.update(self._address(self.printed.getvalue()))
            return self._pasted(state["state"][0])

        import contextlib
        import io
        self.printed = io.StringIO()
        self.module._ask = answer
        self.opener.replies.append(reply(200, tokens()))
        with contextlib.redirect_stdout(self.printed):
            code = self.module.main(["authorize", "sandbox"])
        self.assertEqual(code, 0)
        self.assertEqual(state["response_type"], ["code"])
        self.assertEqual(state["scope"], [self.module.SCOPE])
        self.assertEqual(state["redirect_uri"], [self.module.REDIRECT_URI])
        self.assertEqual(state["client_id"], [CLIENT_ID])
        (sent,) = self.opener.requests
        self.assertEqual(urllib.parse.parse_qs(sent["data"].decode()),
                         {"grant_type": ["authorization_code"], "code": [CODE],
                          "redirect_uri": [self.module.REDIRECT_URI]})
        self.assertEqual(self.saved(ACCOUNT), NEW_REFRESH)
        self.assert_no_secret(self.printed.getvalue())

    def test_addresses_that_do_not_answer_this_sign_in_send_nothing(self):
        parse = self.module.parse_redirect
        state = "s" * 32
        self.assertEqual(parse(self._pasted(state), state), (CODE, REALM))
        bad = (
            (self._pasted("other"), "state"), (self._pasted(state, state=None), "state"),
            (self._pasted(state, error="access_denied"), "denied"),
            (self._pasted(state, code=None), "address"),
            (self._pasted(state, realmId="0123"), "address"),
            (self._pasted(state, code="a b"), "address"),
            (self._pasted(state).replace("localhost:8765", "localhost:8766"), "address"),
            (self._pasted(state).replace("http://", "https://"), "address"),
            (self._pasted(state).replace("/callback", "/other"), "address"),
            (self._pasted(state) + "#x", "address"),
            (self._pasted(state) + "&code=" + CODE, "address"),
            ("not an address", "address"), ("", "address"),
        )
        for pasted, refusal in bad:
            with self.assertRaises(self.module.Refused, msg=pasted) as raised:
                parse(pasted, state)
            self.assertEqual(raised.exception.code, refusal, pasted)
        self.with_client()
        code, printed = self.run_helper("authorize", "sandbox", answers=[self._pasted("x")])
        self.assertEqual((code, self.opener.requests), (2, []))
        self.assert_no_secret(printed)

    def test_a_failed_exchange_asks_for_a_new_sign_in(self):
        self.with_client()
        failing = reply(400, {"error": "invalid_grant"})
        with unittest.mock.patch.object(self.module.secrets, "token_urlsafe", lambda n: "fixed"):
            code, printed = self.run_helper("authorize", "sandbox",
                                            answers=[self._pasted("fixed")], replies=[failing])
        self.assertEqual(code, 1)
        self.assertIn("run authorize again", printed)
        self.assertEqual(len(self.opener.requests), 1)


class DisconnectAndStatusTests(HelperTestCase):
    def test_disconnect_revokes_once_and_deletes_the_local_copies(self):
        self.connected()
        self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        code, printed = self.run_helper("disconnect", "sandbox", REALM, replies=[reply(200, b"")])
        self.assertEqual(code, 0)
        revoke = self.opener.requests[-1]
        self.assertEqual((revoke["url"], revoke["method"]), (self.module.REVOKE_URL, "POST"))
        self.assertEqual(json.loads(revoke["data"].decode()), {"token": NEW_REFRESH})
        self.assertEqual(revoke["headers"]["Content-type"], "application/json")
        self.assertTrue(revoke["headers"]["Authorization"].startswith("Basic "))
        self.assertIsNone(self.saved(ACCOUNT))
        self.assertEqual(sorted(os.listdir(str(self.folder))), [ACCOUNT + ".lock"])
        self.assertIn("revoked", printed)
        self.assertEqual(self.saved("sandbox-client"), CLIENT_ID + ":" + CLIENT_SECRET)

    def test_an_unconfirmed_revocation_still_deletes_and_says_so(self):
        for failure in (reply(400, {"error": "invalid_request"}), ConnectionResetError()):
            self.setUp()
            self.connected()
            code, printed = self.run_helper("disconnect", "sandbox", REALM, replies=[failure])
            self.assertEqual(code, 0)
            self.assertIn("disconnect the app in QuickBooks yourself", printed)
            self.assertIsNone(self.saved(ACCOUNT))
            self.assertEqual(len(self.opener.requests), 1)

    def test_status_reads_no_keyring_and_contacts_no_one(self):
        code, printed = self.run_helper("status", "sandbox", REALM)
        self.assertEqual(code, 0)
        self.assertIn("No config file", printed)
        self.connected()
        self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.keyring.calls.clear()
        requests = len(self.opener.requests)
        os.utime(str(self.folder / (ACCOUNT + ".curl")), (self.now, self.now))
        self.now += 30 * 60
        code, printed = self.run_helper("status", "sandbox", REALM)
        self.assertEqual(code, 0)
        self.assertIn("mode 600, written 30 minutes ago", printed)
        self.assertIn("99 more days", printed)
        self.assertIn("1824 days", printed)
        self.assertEqual((self.keyring.calls, len(self.opener.requests)), ([], requests))
        self.assert_no_secret(printed)


if __name__ == "__main__":
    unittest.main()
