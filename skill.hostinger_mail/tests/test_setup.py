"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

from __future__ import annotations

import re
import shlex
import unittest

from tests.policy import check_address, classify
from tests.support import (
    API,
    CHECK_LINE,
    CONFIG_FILE,
    CONFIG_HOME,
    CURL_FOLDERS,
    DOCUMENTS,
    ENV_LINE,
    INSTALL_LINES,
    KEY_LINES,
    PREFIX,
    README_MD,
    SETUP_MD,
    SHARED_REASON,
    TOKEN_ALPHABET,
    TOKEN_CHECK_LINE,
    USER_TERMINAL_LINES,
    fenced_blocks,
    normalized,
    read_text,
    request,
    sh_lines,
    without_fences,
)

_STEPS = [
    "1. Check curl", "2. Create a Mail API token", "3. Limit outgoing mail",
    "4. Check the environment", "5. Save the token in a curl configuration file",
    "6. Check it", "7. Tell the Agent the paths", "8. First live use",
]


def _prose(text: str) -> str:
    return normalized(without_fences(text))


def _setup_message(path) -> list[str]:
    return [block for block in fenced_blocks(read_text(path), "text")
            if block.startswith("Hostinger Mail setup")]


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
                self.assertNotRegex(
                    line.replace("command -v", "command").replace("read -rs", "read"),
                    r"(^| )-[kvoLdFGXHI]( |$)|--insecure|--trace|--data|HOSTINGER_MAIL_API_TOKEN"
                    r"|HOSTINGER_API_TOKEN|\becho\b|\bexport HM|\bsudo\b|\bcat\b|history"
                    r"|Bearer [^%]|hapi|api_url|developers\.hostinger|mcp\.mail",
                    (path.name, line),
                )

    def test_token_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh")
                      if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        self.assertEqual(KEY_LINES[2:4], ("umask 077", "read -rs HM_TOKEN"))
        self.assertEqual(KEY_LINES[4], TOKEN_CHECK_LINE)
        # The file is written only when every character is in the token alphabet; printf is a
        # shell builtin in zsh and bash, so the token reaches no program's argv, and the file
        # holds exactly the one header line that curl reads with -K.
        words = shlex.split(TOKEN_CHECK_LINE)
        self.assertEqual(words[:3], ["case", "$HM_TOKEN", "in"])
        self.assertEqual(words[3], "*[^" + TOKEN_ALPHABET + "]*)")
        write = words.index("?*)")
        self.assertEqual(words[write : write + 7],
                         ["?*)", "printf", 'header = "Authorization: Bearer %s"\\n', "$HM_TOKEN",
                          ">", CONFIG_FILE, ";;"])
        self.assertEqual(words[-5:], ["*)", "printf", "No token: nothing was saved.\\n", ";;",
                                      "esac"])
        self.assertEqual(TOKEN_CHECK_LINE.count(" > "), 1)
        self.assertLess(TOKEN_CHECK_LINE.index("Unexpected"), TOKEN_CHECK_LINE.index(" > "))
        self.assertNotIn("!", TOKEN_CHECK_LINE)  # no history expansion in an interactive shell
        self.assertNotIn("echo", TOKEN_CHECK_LINE)
        # The `|` is escaped, or the shell would end the case pattern there.
        self.assertIn("=\\|-]", TOKEN_CHECK_LINE)
        self.assertEqual(KEY_LINES[5:], ("unset HM_TOKEN", f"chmod 600 {CONFIG_FILE}"))
        self.assertEqual(KEY_LINES[:2],
                         (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}"))
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "HM_TOKEN" in line],
                         [line for line in KEY_LINES if "HM_TOKEN" in line] * 2)

    def test_token_check_matches_the_documented_character_set(self) -> None:
        # The shell patterns, read as regular expressions over code points: the first refuses
        # exactly what lies outside the listed alphabet, the second writes any other token.
        self.assertEqual(len(TOKEN_ALPHABET), len(set(TOKEN_ALPHABET)))
        self.assertEqual(
            set(TOKEN_ALPHABET),
            {chr(c) for c in range(0x41, 0x5B)} | {chr(c) for c in range(0x61, 0x7B)}
            | set("0123456789._~+/=|-"),
        )
        refuse = re.compile("[^" + re.escape(TOKEN_ALPHABET) + "]")
        # Built from fragments so that the repository's secret scan does not match this file.
        for token in ("abcXYZ019", "a" + "b" * 40, "12" + "|" + "abcDEF" * 6,
                      "dGVzdA" + "==", "x.y_z~a+b/c=d-e"):
            self.assertIsNone(refuse.search(token), token)
        for token in ('a"b', "a\\b", "a b", "a\tb", "caf\u00e9", "a\u200bb", "A\u00a0B", "a;b",
                      "a$b", "a#b", "a,b", "a*b", "a[b", "a]b", "a^b", "a!b", "a:b", "a@b",
                      "Bearer x", "a'b", "a`b", "a\nb"):
            self.assertIsNotNone(refuse.search(token), token)
        self.assertNotIn(" ", TOKEN_ALPHABET)
        self.assertFalse({'"', "\\", "'"} & set(TOKEN_ALPHABET))

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:3], ["env", "|", "grep"])
        self.assertEqual(words[3], "-oiE")
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        self.assertEqual(
            words[4][2:-2].split("|"),
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_line_uses_the_fixed_prefix_and_the_me_read(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(words[16:], [API + "me"])
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])), "ME")


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        self.assertEqual(re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE), _STEPS)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), _STEPS)
        for heading in ("Replacing the token", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "`https://api.mail.hostinger.com/api/v1/`",
                "Hostinger's MCP server, its `hostinger-mail` command-line tool, its hosting "
                "API and mailbox passwords are not supported",
                "Agentic mail in the sidebar, then API (some guides say API access)",
                "Mailbox access: Selected mailboxes, with only the mailbox or mailboxes the "
                "Agent should use; never All mailboxes, which also covers every mailbox added "
                "later.",
                "Permissions: Manage all SMTP/IMAP actions only; never Manage webhooks.",
                "Create token shows the token once",
                "An order holds at most 10 tokens (from Hostinger's hosting API reference).",
                "in its webmail under Settings, Agentic Mail, API access (from Hostinger's help "
                "center)",
                "The token is not read-only: Hostinger offers no read-only token, and Manage all "
                "SMTP/IMAP actions covers reading, sending, flagging, moving and permanently "
                "deleting mail and creating, renaming and deleting folders in the chosen "
                "mailboxes.",
                "So the token can do everything in those mailboxes, including deleting.",
                "the mailbox restriction and the allow list of step 3 are",
                "Hostinger documents no expiry date for these tokens",
                "carries the whole account's permissions and can create and revoke mail tokens "
                "and manage every mailbox",
                "When the allow list has entries, the mailbox can send only to the listed "
                "addresses or whole domains, and Hostinger recommends it for agents that send "
                "mail.",
                "An address on the block list is rejected at send time without a bounce, and "
                "the block list wins over the allow list (from Hostinger's help article).",
                "is not verified: step 8 tests it",
                "need curl 7.83.0 or newer: 7.82.0 added `--json`",
                "stops with exit code 26 when the `-K` file cannot be opened",
                "curl 7.82.0 carries on and sends the request without the token",
                "with no warning under the skill's `-sS`",
                "8.4.0",
                "Ubuntu 22.04 ships curl 7.81.0, which is too old",
                "on Windows a conversation may run only Windows PowerShell commands",
                "Branespace runs curl without them",
                "`CURL_HOME` does not matter",
                "`umask 077`",
                "`read -rs`",
                "`case` line writes the file only when the token holds nothing but ASCII "
                "letters, digits and the characters `.`, `_`, `~`, `+`, `/`, `=`, `|` and `-`, "
                "listed one by one so that no language setting widens them",
                "(that every Hostinger Mail API token passes this check is not verified)",
                "(on a first setup the next `chmod` then fails; when replacing a token, the old "
                "file stays as it was)",
                "Hostinger does not publish the token's format, so the check knows no prefix",
                "`printf` is built into the shell",
                "`unset HM_TOKEN`",
                '`header = "Authorization: Bearer ..."`',
                "`HOSTINGER_MAIL_API_TOKEN`",
                "`drwx------`",
                "`-rw-------`",
                "is the skill's ME read",
                "`ERR_UNAUTHORIZED` (HTTP 401)",
                "it is wrong, revoked or not a Mail API token",
                "a new Mail API token if needed (step 2)",
                "zsh, the default shell on macOS",
                "without `~`",
                "`/Users/NAME/.config/brane-hostinger/hostinger.curl` on macOS, or "
                "`/home/NAME/.config/brane-hostinger/hostinger.curl` on Linux",
                "ccepts no other place",
                "is the address of the mailbox the Agent should use, one that the step 6 check "
                "listed",
                "only the paths and the address",
                "`curl` is the output of `command -v curl`. The skill refuses a curl under "
                + CURL_FOLDERS + ", such as `/.vol`, " + SHARED_REASON + ".",
                "The Agent restates them in its replies, so that later turns of a long "
                "conversation still have them",
                "Hostinger offers no way to regenerate a Mail API token.",
                "Revoking takes effect at once and cannot be undone (from Hostinger's hosting "
                "API reference).",
                "Deleting the key file alone does not end the token.",
            ):
                self.assertIn(phrase, normal, phrase)
        # The Agent asks for the setup message again when it no longer sees the restated line.
        for text, asks in ((setup, "asks for"), (readme, "asks you for")):
            self.assertIn(f"still have them, and {asks} this message again when it no longer "
                          "sees them.", normalized(text))

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        readme = _prose(read_text(README_MD))
        self.assertRegex(readme, r"\byour own terminal\b")
        self.assertNotRegex(readme, r"\bthe user (runs|checks|opens|saves|creates|copies)\b")

    def test_first_live_use_reads_before_it_sends(self) -> None:
        steps = re.search(r"## 8\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]+\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 9)
        for item, phrase in zip(
            items,
            ("a ME read, which must show the order and only the chosen mailboxes",
             "which must show `INBOX` and `INBOX.Sent` with `.` as their delimiter",
             "a list of the newest messages in `INBOX`", "a read of one message's details",
             "a source read of a small unread test message",
             "a text read of another test message, after agreeing that it will be marked read",
             "a send to another address of the user's own",
             "a reply to that test email, from its copy in `INBOX.Sent`",
             "a send to another address of the user's own that is not on the allow list"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        self.assertIn("which show whether the source read marked it read", items[4])
        self.assertIn("after checking the review and the approval dialog, of a text with a few "
                      "characters outside ASCII, then its confirmation in `INBOX.Sent`, which "
                      "must list no attachments, and a source read of that copy, which must show "
                      "the agreed subject, recipients and text", items[6])
        self.assertIn("checking that the reply goes to the same other address", items[7])
        self.assertIn("which must show the `\\Answered` flag", items[7])
        self.assertIn("refuses it or answers as sent and drops it (not verified)", items[8])
        # The README states the same nine steps in one paragraph.
        readme = normalized(read_text(README_MD))
        for phrase in ("a ME read, which must show the order and only the chosen mailboxes",
                       "which must show `INBOX` and `INBOX.Sent` with `.` as their delimiter",
                       "a list of the newest messages in `INBOX`",
                       "a read of one message's details",
                       "a source read of a small unread test message",
                       "which show whether the source read marked it read",
                       "a text read of another test message, after agreeing that it will be "
                       "marked read",
                       "a send to another address of your own, after checking the review and "
                       "the approval dialog, of a text with a few characters outside ASCII, "
                       "then its confirmation in `INBOX.Sent`, which must list no attachments, "
                       "and a source read of that copy, which must show the agreed subject, "
                       "recipients and text",
                       "a reply to that test email, from its copy in `INBOX.Sent`",
                       "and a new read of the copy's details, which must show the `\\Answered` "
                       "flag",
                       "a send to another address of your own that is not on the allow list",
                       "refuses it or answers as sent and drops it (not verified)"):
            self.assertIn(phrase, readme)

    def test_setup_message_names_the_paths_and_the_mailbox(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config", "mailbox"])
        self.assertEqual(classify(request("ME", curl=fields["curl"], config=fields["config"])),
                         "ME")
        self.assertTrue(fields["config"].endswith("/.config/brane-hostinger/hostinger.curl"))
        check_address(fields["mailbox"])


if __name__ == "__main__":
    unittest.main()
