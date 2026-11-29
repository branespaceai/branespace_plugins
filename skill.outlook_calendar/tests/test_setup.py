"""The user's own setup: the same steps, terminal lines and configuration files in README.md and
setup.md, least privilege, and a token hand-off that never shows or passes the token."""

from __future__ import annotations

import re
import tomllib
import unittest

from tests.policy import classify
from tests.support import (
    ACCOUNT_NAMES,
    CALENDARS_SELECT,
    CALENDARS_URL,
    CLIENT_IDS,
    COMMANDS_MD,
    CONFIG_INDEX,
    CORE_LIFECYCLE_LINES,
    DOCUMENTS,
    ENV_CHECK,
    PREFIX,
    README_MD,
    SAFETY_MD,
    SCOPES,
    SETUP_MD,
    SETUP_MESSAGE,
    SKILL_MD,
    USER_CHECK_URL,
    USER_TERMINAL_LINES,
    fence_languages,
    fenced_blocks,
    normalized,
    read_text,
    sh_lines,
    token_file_lines,
)

_STEP = re.compile(r"^#{2,3} ([0-9]\. .+)$", re.MULTILINE)
_STEPS = (
    "1. Check curl",
    "2. Install Ortie",
    "3. Check the terminal's environment",
    "4. Register the Microsoft Entra apps",
    "5. Configure Ortie",
    "6. Sign in with Ortie",
    "7. Write the read file, before each working session",
    "8. Check it and tell the Agent the paths",
)
_ENDPOINT = "https://login.microsoftonline.com/common/oauth2/v2.0/"


def _readme_user_lines() -> list[str]:
    return [
        line
        for line in sh_lines(README_MD)
        if not any(pattern.fullmatch(line) for pattern in CORE_LIFECYCLE_LINES)
    ]


class TerminalLineTests(unittest.TestCase):
    def test_user_lines_are_the_documented_steps_only(self) -> None:
        self.assertEqual(_readme_user_lines(), list(USER_TERMINAL_LINES))
        self.assertEqual(sh_lines(SETUP_MD), list(USER_TERMINAL_LINES))
        self.assertIn(ENV_CHECK, USER_TERMINAL_LINES)
        for line in USER_TERMINAL_LINES:
            self.assertNotIn("--json", line)
            self.assertNotRegex(line, r"(?<![\w-])(echo|--verbose|--trace)(?![\w-])")
            self.assertNotRegex(line, r"(?<![\w-])(attendees|DELETE|PATCH|-X)(?![\w-])")
            if line.startswith("curl "):
                self.assertNotRegex(line, r"(?<![\w-])-v(?![\w-])")

    def test_the_token_is_only_ever_captured_and_written_by_the_shell(self) -> None:
        shows = [line for line in USER_TERMINAL_LINES if "token show" in line]
        self.assertEqual(
            shows,
            [
                'OC_TOKEN="$(ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a'
                ' outlook-calendar-read token show)"',
                'OC_TOKEN="$(ortie -c ~/.config/brane-outlook-calendar/ortie.toml -a'
                ' outlook-calendar-write token show)"',
            ],
        )
        for account, name in (("outlook-calendar-read", "read"), ("outlook-calendar-write", "write")):
            lines = token_file_lines(account, name)
            # The block starts one line before the account's own refresh line.
            start = USER_TERMINAL_LINES.index(lines[1]) - 1
            self.assertEqual(USER_TERMINAL_LINES[start : start + len(lines)], lines)
            # The token reaches the file only through printf, built into zsh and bash, and the
            # variable is removed at once; the file is the user's alone.
            self.assertEqual(lines[0], "umask 077")
            self.assertTrue(lines[3].startswith("printf 'header = \"Authorization: Bearer %s\"\\n'"))
            self.assertEqual(lines[4], "unset OC_TOKEN")
            self.assertEqual(lines[5], f"chmod 600 ~/.config/brane-outlook-calendar/{name}.curl")
        self.assertEqual(sum(line.startswith("printf ") for line in USER_TERMINAL_LINES), 2)
        self.assertTrue(all("$OC_TOKEN" not in line or line.startswith("printf ")
                            for line in USER_TERMINAL_LINES))

    def test_user_checks_read_only_the_default_calendar_and_compare(self) -> None:
        checks = [line for line in USER_TERMINAL_LINES if line.startswith("curl -q ")]
        self.assertEqual(len(checks), 2)
        for line in checks:
            self.assertTrue(line.endswith(" --url-query '$select=name,owner' " + USER_CHECK_URL), line)
            self.assertIn(" --proto '=https' --proto-redir '=https' --max-redirs 0 ", line)
            self.assertNotIn("-H ", line)
        # The write check differs from the read check only in its file, so the user can compare the
        # default calendar's id and owner that the two sign-ins print.
        read, write = checks
        self.assertIn("/read.curl ", read)
        self.assertEqual(write, read.replace("/read.curl ", "/write.curl "))
        for path in (README_MD, SETUP_MD):
            text = normalized(read_text(path))
            self.assertIn("same Microsoft account as for reading", text, path.name)
            self.assertIn(
                "must print the same `id` and the same owner `address` as the step 8 check", text,
                path.name,
            )
            self.assertIn("the write sign-in used another account", text, path.name)

    def test_readme_and_setup_carry_the_same_numbered_steps(self) -> None:
        for path in (README_MD, SETUP_MD):
            self.assertEqual(tuple(_STEP.findall(read_text(path))), _STEPS, path.name)

    def test_every_fenced_block_is_a_checked_block(self) -> None:
        expected = {
            # The example command line and the setup message are the README's two text blocks.
            README_MD: ({"sh", "toml", "text"}, 2),
            SETUP_MD: ({"sh", "toml", "text"}, 1),
            SKILL_MD: ({"json"}, 0),
            COMMANDS_MD: ({"json"}, 0),
            SAFETY_MD: (set(), 0),
        }
        for path, (languages, texts) in expected.items():
            text = read_text(path)
            tags = fence_languages(text)
            fence_lines = sum(line.startswith("```") for line in text.splitlines())
            self.assertEqual(fence_lines, 2 * len(tags), path.name)
            self.assertLessEqual(set(tags), languages, path.name)
            self.assertEqual(tags.count("text"), texts, path.name)

    def test_setup_message_is_stated_identically_and_fits_the_policy(self) -> None:
        self.assertIn(SETUP_MESSAGE, fenced_blocks(read_text(SETUP_MD), "text"))
        self.assertEqual(fenced_blocks(read_text(README_MD), "text")[1], SETUP_MESSAGE)
        values = dict(line.split(": ", 1) for line in SETUP_MESSAGE.splitlines()[1:])
        self.assertEqual(set(values), {"curl", "read", "zone"})
        request = (
            values["curl"], *PREFIX[1:CONFIG_INDEX], values["read"], "-H",
            f'Prefer: outlook.timezone="{values["zone"]}"', "--url-query", CALENDARS_SELECT,
            "--url-query", "$top=100", CALENDARS_URL,
        )
        self.assertEqual(classify(request), "list calendars")


class ConfigurationTests(unittest.TestCase):
    def test_configuration_files_are_identical_and_least_privilege(self) -> None:
        blocks = {path: fenced_blocks(read_text(path), "toml") for path in (README_MD, SETUP_MD)}
        self.assertEqual(blocks[README_MD], blocks[SETUP_MD])
        ortie, linux = (tomllib.loads(block) for block in blocks[SETUP_MD])
        self.assertEqual(set(ortie), {"accounts"})
        self.assertEqual(tuple(ortie["accounts"]), ACCOUNT_NAMES)
        for name, account in ortie["accounts"].items():
            self.assertEqual(
                set(account), {"client-id", "endpoints", "scopes", "auto-refresh", "storage"}, name
            )
            self.assertEqual(account["client-id"], CLIENT_IDS[name])
            self.assertEqual(
                account["endpoints"],
                {
                    "authorization": _ENDPOINT + "authorize",
                    "token": _ENDPOINT + "token",
                    "redirection": "http://localhost:8765",
                },
            )
            self.assertEqual(account["scopes"], SCOPES[name], name)
            self.assertIs(account["auto-refresh"], True)
            self.assertEqual(
                account["storage"]["read"]["command"],
                ["/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", name, "-w"],
            )
            self.assertEqual(
                account["storage"]["write"]["command"],
                f'/usr/bin/security add-generic-password -U -s ortie -a {name} -w "$(cat)"',
            )
        self.assertEqual(
            linux["storage"]["read"]["command"],
            ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", ACCOUNT_NAMES[0]],
        )
        self.assertEqual(
            linux["storage"]["write"]["command"],
            f"/usr/bin/secret-tool store --label ortie/{ACCOUNT_NAMES[0]} service ortie account "
            f"{ACCOUNT_NAMES[0]}",
        )

    def test_only_the_write_sign_in_can_change_events(self) -> None:
        read, write = (SCOPES[name] for name in ACCOUNT_NAMES)
        self.assertNotIn("https://graph.microsoft.com/Calendars.ReadWrite", read)
        self.assertNotIn("https://graph.microsoft.com/Calendars.Read", read)
        self.assertIn("https://graph.microsoft.com/Calendars.ReadBasic", read)
        self.assertIn("https://graph.microsoft.com/Calendars.ReadWrite", write)
        for scopes in (read, write):
            self.assertFalse([scope for scope in scopes if "Mail" in scope or "Shared" in scope])

    def test_no_document_asks_for_mail_or_borrows_a_client(self) -> None:
        # Built from fragments: Microsoft's Graph command-line client, Thunderbird's, and the
        # shared Entra application of Ortie's README, whose sign-in asks for mail and more.
        borrowed = ("14d82eec" + "-204b", "9e5f94bc" + "-e8a4", "ba9b19e1" + "-973e")
        for path in DOCUMENTS:
            text = read_text(path)
            for client in borrowed:
                self.assertNotIn(client, text, path.name)
            for block in fenced_blocks(text, "toml"):
                self.assertNotIn("Mail.", block, path.name)
                self.assertNotIn("default", block, path.name)
                self.assertNotIn("client-secret", block, path.name)


if __name__ == "__main__":
    unittest.main()
