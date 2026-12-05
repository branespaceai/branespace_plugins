"""The user's terminal lines, the helper's commands and the setup steps in setup.md and
README.md."""

from __future__ import annotations

import fcntl
import os
import re
import shlex
import unittest
import unittest.mock
import urllib.parse

from tests.helper_fakes import (
    CODE,
    NEW_REFRESH,
    REALM,
    REFRESH,
    HelperTestCase,
    reply,
    tokens,
)
from tests.support import (
    ACCEPT,
    ALICE_REALM,
    CHECK_LINE,
    CONFIG_HOME,
    DOCUMENTS,
    ENV_LINE,
    HELPER_COPY,
    HELPER_LINES,
    INSTALL_LINES,
    MINOR,
    PREFIX,
    README_MD,
    SANDBOX_FILE,
    SANDBOX_HOST,
    SETUP_MD,
    USER_TERMINAL_LINES,
    fenced_blocks,
    normalized,
    read_text,
    request,
    sh_lines,
    without_fences,
)

_STEPS = [
    "1. Check curl and python3", "2. Create the Intuit app", "3. Choose the company",
    "4. Check the environment", "5. Save the helper and the app's keys",
    "6. Connect the company", "7. Check it", "8. Tell the Agent the paths", "9. First live use",
]
_HELPER_COMMANDS = ("credentials sandbox", "connect sandbox", "authorize sandbox",
                    "status sandbox REALM", "refresh sandbox REALM", "disconnect sandbox REALM")
_ACCOUNT = "sandbox-" + REALM


def _prose(text: str) -> str:
    return normalized(without_fences(text))


def _setup_message(path) -> list[str]:
    return [block for block in fenced_blocks(read_text(path), "text")
            if block.startswith("QuickBooks setup")]


class UserTerminalTests(unittest.TestCase):
    def test_user_lines_are_the_documented_setup_only(self) -> None:
        self.assertEqual(set(sh_lines(SETUP_MD)), set(USER_TERMINAL_LINES))
        self.assertEqual(set(sh_lines(README_MD)), USER_TERMINAL_LINES | INSTALL_LINES)
        for path in DOCUMENTS:
            if path not in (SETUP_MD, README_MD):
                self.assertFalse(set(sh_lines(path)) & USER_TERMINAL_LINES,
                                 f"{path.name} repeats setup lines")
        for path in (SETUP_MD, README_MD):
            for line in sh_lines(path):
                checked = line.replace("command -v", "command").replace(f"-H '{ACCEPT}'", "")
                self.assertNotRegex(
                    checked,
                    r"(^| )-[kvoLdFGXI]( |$)|--insecure|--trace|--data|--json|\becho\b|"
                    r"\bexport QB|\bsudo\b|\bcat\b|history|Bearer|estimate|query=|requestid",
                    (path.name, line),
                )

    def test_the_helper_is_copied_into_the_private_folder_and_run_from_there(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh")
                      if "cp PLUGIN/" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), HELPER_LINES, path.name)
        self.assertEqual(HELPER_LINES[:2], (f"mkdir -p -m 700 {CONFIG_HOME}",
                                            f"chmod 700 {CONFIG_HOME}"))
        self.assertEqual(HELPER_LINES[3], f"chmod 600 {HELPER_COPY}")
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        runs = sorted(line for line in lines if line.startswith("python3 ~"))
        self.assertEqual(runs, sorted(f"python3 {HELPER_COPY} {command}"
                                      for command in _HELPER_COMMANDS for _ in (1, 2)))
        # The helper takes no secret as an argument: every line holds placeholders only.
        for line in runs:
            words = shlex.split(line)
            self.assertLessEqual(len(words), 5, line)
            self.assertIn(words[2], ("credentials", "connect", "authorize", "status", "refresh",
                                     "disconnect"))

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:4], ["env", "|", "grep", "-oiE"])
        self.assertEqual(
            words[4][2:-2].split("|"),
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_line_is_the_company_read(self) -> None:
        # Imported here: tests.policy needs Python 3.10, and HelperPromiseTests below also run
        # under Python 3.9.
        from tests.policy import classify

        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        self.assertIn(f" -H '{ACCEPT}' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], SANDBOX_FILE)
        self.assertEqual(tuple(words[16:18]), PREFIX[16:])
        self.assertEqual(words[18:], ["--url-query", MINOR,
                                      f"https://{SANDBOX_HOST}/v3/company/REALM/companyinfo/REALM"])
        config = "/Users/alice" + SANDBOX_FILE.removeprefix("~").replace("REALM", ALICE_REALM)
        filled = [word.replace("REALM", ALICE_REALM) for word in words[16:]]
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *filled)), "COMPANY")


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        self.assertEqual(re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE), _STEPS)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), _STEPS)
        for heading in ("Before each working session", "Replacing the keys", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "Intuit's hosted and local MCP servers, its command-line tool, community tools "
                "and third-party gateways are not supported",
                "need curl 7.87.0 or newer: 7.87.0 added `--url-query`, 7.82.0 added `--json`",
                "stops with exit code 26 when the `-K` file cannot be opened",
                "curl 7.82.0 carries on and sends the request without the token",
                "Ubuntu 22.04 ships curl 7.81.0, which is too old",
                "The helper needs Python 3.9 or newer",
                "`secret-tool` at `/usr/bin/secret-tool`",
                "Core's computer resource runs on macOS, Linux and Windows, but on Windows a "
                "conversation may run only Windows PowerShell commands, each approved on its own, "
                "not the `/usr/bin/env` commands this skill uses, so the skill cannot run there",
                "`com.intuit.quickbooks.accounting`, and no other",
                "(section 3.1(i)) require",
                "Development keys, which reach only sandbox companies, and Production keys, which "
                "reach only real companies",
                "Getting Production keys needs Intuit's app assessment questionnaire, also for a "
                "private app, and an annual security assessment.",
                "Intuit offers no read-only scope, so a token of this app can create, change, "
                "void, delete and email transactions in the company",
                "Only a QuickBooks Online administrator can connect an app to a company.",
                "`http://localhost:8765/callback`", "\"Copy for AI\"",
                "(up to 10, each valid for two years)",
                "hether Intuit's OAuth 2.0 Playground issues tokens for",
                "500,000 on Intuit's free tier, then refused",
                "Branespace runs curl without them, and the helper ignores proxies as well",
                "(with exit code 6, 7, 28 or 60; not verified)",
                "PLUGIN is the absolute path of this plugin's folder, `skill.quickbooks`",
                "it uses only Python's standard library, sends requests only to Intuit's token "
                "and revocation addresses",
                "refuses to run without a terminal",
                "at hidden prompts and saves them in the keyring",
                "ecrets reach the keyring tools on standard input and Intuit inside HTTPS "
                "requests that Python sends itself",
                "Allow, never Always Allow",
                "(whether `security` accepts that empty list on its standard input, and whether "
                "the dialog appears, are not verified)",
                "`https://developer.intuit.com/app/developer/playground`",
                "Get authorization code, which also shows the Realm ID, and then Get tokens",
                "Refresh Access Token",
                "Intuit asks for refreshes one at a time, and two holders of one refresh token "
                "break that rule",
                "Get Curl command, which puts the token in a command line and",
                "where nothing listens",
                "(that browsers keep the address there is inferred)",
                "checks that the address answers its own sign-in, then exchanges the code once",
                "the helper saves the refresh token in the keyring first, then writes "
                "`~/.config/brane-quickbooks/sandbox-REALM.curl` with mode 600, replacing the old "
                "file in one step, with exactly one line",
                "`header = \"Authorization: Bearer ...\"`",
                "`drwx------`", "`-rw-------`",
                "without reading the keyring or contacting Intuit",
                "is the skill's COMPANY read and prints only the company's details, never the "
                "token",
                "zsh, the default shell on macOS",
                "and the quotes around the header because it holds a space",
                "`curl` is the output of `command -v curl`, or the path of the newer curl from "
                "step 1. The skill refuses a curl under `/tmp`, `/private`, `/var`, `/dev`, "
                "`/Volumes`, `/System/Volumes`, `/media`, `/run/media`, `/run/lock`, `/run/shm`, "
                "`/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a top-level folder "
                "whose name starts with a dot, such as `/.vol`, which other accounts or "
                "removable disks can fill or which lead into such folders.",
                "without `~`",
                "`/Users/NAME/.config/brane-quickbooks/sandbox-REALM.curl` on macOS, or "
                "`/home/NAME/.config/brane-quickbooks/sandbox-REALM.curl` on Linux",
                "a production company's starts with `production-`",
                "ccepts no other place",
                "The message holds no token, only the paths.",
                "The Agent restates them in its replies, so that later turns of a long "
                "conversation still have them",
                "The access token lasts 60 minutes",
                "Intuit gives a new refresh token about every 24 hours, after which the old one "
                "stops working",
                "saves the new one in the keyring before it writes the config file",
                "A refresh token unused for 100 days expires, and every connection ends at the "
                "latest five years after it began",
                "The helper holds a lock, so two refreshes never run at once",
                "never repeats a failed refresh",
                "which also disconnects the app from the company",
                "Intuit's terms (section 8.2(f)) ask for User Data to be deleted within 30 days "
                "after a disconnect",
                "this skill deletes nothing outside its own files",
                "the helper ignores proxies as well and refuses to contact Intuit while "
                "`SSL_CERT_FILE`, `SSL_CERT_DIR` or `SSLKEYLOGFILE` is set (the last would "
                "write the keys of its encrypted requests to a file)",
                "run its Install Certificates command once",
                "paste the realm ID and the refresh token at its hidden prompts, never the "
                "access token",
                "and refreshes once to get its own access token",
                "`connect` takes new tokens: after a failed refresh,",
                "a newer one, such as Homebrew's, which Homebrew keeps off the `PATH` (on a Mac "
                "with Apple silicon at `/opt/homebrew/opt/curl/bin/curl`)",
                "`https://developer.intuit.com/v2/OAuth2Playground/RedirectUrl` to the app's "
                "Production redirect URIs: third parties report that the Playground then issues "
                "tokens for Production keys (not verified).",
                "(`production-client` instead of `sandbox-client` for Production keys)",
                "the refresh never left",
            ):
                self.assertIn(phrase, normal, phrase)

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        readme = _prose(read_text(README_MD))
        self.assertRegex(readme, r"\byour own terminal\b")
        self.assertNotRegex(readme, r"\bthe user (runs|checks|opens|saves|creates|copies|reads)\b")

    def test_first_live_use_reads_before_it_writes_in_a_sandbox(self) -> None:
        steps = re.search(r"## 9\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]+\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 7)
        for item, phrase in zip(items, (
            "a COMPANY read, which must show the sandbox company's name",
            "a PREFS read, noting `UsingSalesTax`",
            "the first page of customers and their count",
            "a profit and loss for one month on an accrual basis and a balance sheet as of that "
            "month's last day, compared with the same reports in QuickBooks",
            "an edit of one `Pending` estimate's private note, after checking the review and the "
            "approval dialog",
            "if the gate passes, one estimate with one line, then the date query that must find "
            "its marker",
            "a `status` in the user's terminal and a refresh before the hour is over",
        ), strict=True):
            self.assertIn(phrase, item)
        self.assertIn("in a sandbox company only", normalized(steps))
        readme = normalized(read_text(README_MD))
        for phrase in ("in a sandbox company only, ask the Agent for small steps",
                       "never use a production company for the first live use",
                       "keep tokens out of any report",
                       "a profit and loss for one month on an accrual basis and a balance sheet "
                       "as of that month's last day, compared with the same reports in "
                       "QuickBooks"):
            self.assertIn(phrase, readme)

    def test_setup_message_names_the_paths(self) -> None:
        from tests.policy import classify

        (message,) = _setup_message(SETUP_MD)
        fields = [line.split(": ", 1) for line in message.splitlines()[1:]]
        self.assertEqual([name for name, _ in fields], ["curl", "config"])
        values = dict(fields)
        arguments = request("COMPANY", curl=values["curl"], config=values["config"],
                            HOST=SANDBOX_HOST, REALM=ALICE_REALM)
        self.assertEqual(classify(arguments), "COMPANY")
        self.assertTrue(values["config"].endswith(f"/.config/brane-quickbooks/sandbox-"
                                                  f"{ALICE_REALM}.curl"))


class HelperPromiseTests(HelperTestCase):
    """What setup.md, README.md and safety.md promise about the helper when something goes
    wrong: a refresh token goes to Intuit at most once, a refresh that never left this computer
    forces no new connection, and only a plain value reaches the keyring tool's standard input.
    tests/test_helper_session.py holds the helper's other tests."""

    def _refuse_files(self, suffix):
        """Make every write of a file whose name ends in suffix fail; return the real write."""
        write = self.module.write_private

        def refuse(folder, name, text):
            if name.endswith(suffix):
                raise OSError(name)
            write(folder, name, text)

        self.module.write_private = refuse
        return write

    def test_a_mark_that_cannot_be_written_sends_nothing(self):
        self.connected()
        mark = self.folder / (_ACCOUNT + ".failed")
        self.folder.mkdir(parents=True)
        mark.write_text("refresh\n")
        write = self._refuse_files(".failed")
        code, printed = self.run_helper("connect", "sandbox", answers=[REALM, NEW_REFRESH])
        self.assertEqual((code, self.opener.requests), (2, []))
        self.assertIn("Could not write in ~/.config/brane-quickbooks, so nothing was sent", printed)
        # The old mark went with the old token, and the new token was never sent.
        self.assertEqual((self.saved(_ACCOUNT), mark.exists()), (NEW_REFRESH, False))
        code, _ = self.run_helper("refresh", "sandbox", REALM)
        self.assertEqual((code, self.opener.requests), (2, []))
        self.module.write_private = write
        code, _ = self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual((code, len(self.opener.requests)), (0, 1))

    def test_a_curl_file_that_cannot_be_written_keeps_the_new_token_usable(self):
        self.connected()
        write = self._refuse_files(".curl")
        code, printed = self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual(code, 1, printed)
        # The keyring holds the new refresh token, never sent, so no mark stops the next refresh.
        self.assertEqual(self.saved(_ACCOUNT), NEW_REFRESH)
        self.assertFalse((self.folder / (_ACCOUNT + ".failed")).exists())
        self.module.write_private = write
        code, _ = self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual(code, 0)
        self.assertIn("refresh_token=" + NEW_REFRESH, self.opener.requests[-1]["data"].decode())

    def test_the_company_lock_is_held_while_a_token_request_is_out(self):
        self.with_client()
        held = []

        def probe():
            handle = os.open(str(self.folder / (_ACCOUNT + ".lock")), os.O_RDWR)
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held.append(False)
            except OSError:
                held.append(True)
            finally:
                os.close(handle)

        self.opener.before_each = probe
        code, _ = self.run_helper("connect", "sandbox", answers=[REALM, REFRESH],
                                  replies=[reply(200, tokens())])
        self.assertEqual(code, 0)
        code, _ = self.run_helper("refresh", "sandbox", REALM, replies=[reply(200, tokens())])
        self.assertEqual((code, held), (0, [True, True]))

    def test_authorize_marks_the_company_until_the_keyring_keeps_the_token(self):
        self.with_client()
        address = self.module.REDIRECT_URI + "?" + urllib.parse.urlencode(
            {"code": CODE, "state": "fixedstate", "realmId": REALM})
        mark = self.folder / (_ACCOUNT + ".failed")
        self.keyring.keep_writes = False
        with unittest.mock.patch.object(self.module.secrets, "token_urlsafe",
                                        lambda size: "fixedstate"):
            code, printed = self.run_helper("authorize", "sandbox", answers=[address],
                                            replies=[reply(200, tokens())])
            self.assertEqual((code, mark.exists()), (2, True), printed)
            self.assertIn("marked as failed", printed)
            self.keyring.keep_writes = True
            code, _ = self.run_helper("authorize", "sandbox", answers=[address],
                                      replies=[reply(200, tokens())])
        self.assertEqual((code, mark.exists(), self.saved(_ACCOUNT)), (0, False, NEW_REFRESH))

    def test_the_keyring_tool_gets_only_plain_values(self):
        # security -i reads its command on standard input, so a space, quote or line break in a
        # value could add arguments or commands: such a value never reaches the tool, and the
        # refusal names the command to run again when there is one.
        for value in ("a b", "x\ndelete-keychain", '"q"', "-w", ""):
            for again, refusal in (("connect", "keyring_again"), (None, "keyring_write")):
                with self.assertRaises(self.module.Refused) as raised:
                    self.module.keyring_write(_ACCOUNT, value, True, again)
                self.assertEqual(raised.exception.code, refusal, value)
        self.assertEqual(self.keyring.calls, [])


if __name__ == "__main__":
    unittest.main()
