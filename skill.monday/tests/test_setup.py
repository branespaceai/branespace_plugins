"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

from __future__ import annotations

import json
import re
import shlex
import unittest

from tests.policy import classify
from tests.support import (
    API,
    CHECK_LINE,
    CONFIG_FILE,
    CONFIG_HOME,
    DOCUMENTS,
    ENV_LINE,
    INSTALL_LINES,
    KEY_LINES,
    PREFIX,
    README_MD,
    SETUP_MD,
    TOKEN_CHECK_LINE,
    USER_TERMINAL_LINES,
    VERSION_HEADER,
    body,
    fenced_blocks,
    normalized,
    read_text,
    request,
    sh_lines,
)

_FENCE = re.compile(r"^ *```[a-z]*\n.*?^ *```$", re.DOTALL | re.MULTILINE)


def _prose(text: str) -> str:
    return normalized(_FENCE.sub("", text))


def _setup_message(path) -> list[str]:
    return [
        block
        for block in fenced_blocks(read_text(path), "text")
        if block.startswith("monday.com setup")
    ]


class UserTerminalTests(unittest.TestCase):
    def test_user_lines_are_the_documented_setup_only(self) -> None:
        self.assertEqual(set(sh_lines(SETUP_MD)), set(USER_TERMINAL_LINES))
        self.assertEqual(set(sh_lines(README_MD)), USER_TERMINAL_LINES | INSTALL_LINES)
        for path in DOCUMENTS:
            if path not in (SETUP_MD, README_MD):
                self.assertFalse(
                    set(sh_lines(path)) & USER_TERMINAL_LINES, f"{path.name} repeats setup lines"
                )
        for path in (SETUP_MD, README_MD):
            for line in sh_lines(path):
                self.assertNotRegex(
                    line.replace("command -v", "command").replace("read -rs", "read"),
                    r"(^| )-[kvoLdFGX]( |$)|--insecure|--trace|--data|MONDAY_API_TOKEN|MONDAY_TOKEN"
                    r"|\becho\b|\bexport MD|\bsudo\b|\bcat\b|history|Idempotency-Key|Bearer"
                    r"|\bey[J]",
                    (path.name, line),
                )

    def test_token_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh") if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        self.assertEqual(KEY_LINES[2:4], ("umask 077", "read -rs MD_TOKEN"))
        self.assertEqual(KEY_LINES[4], TOKEN_CHECK_LINE)
        # The file is written only when every character is a letter, a digit, `.`, `_` or `-`,
        # so that the token cannot break the quoted header line; printf is a shell builtin in zsh
        # and bash, so the token reaches no program's argv, and the file holds exactly the one
        # header line that curl reads with -K: no Bearer and no version line.
        words = shlex.split(TOKEN_CHECK_LINE)
        self.assertEqual(words[:4], ["case", "$MD_TOKEN", "in", "|*[^A-Za-z0-9._-]*)"])
        self.assertEqual(words[-8:], ["*)", "printf", 'header = "Authorization: %s"\\n',
                                      "$MD_TOKEN", ">", CONFIG_FILE, ";;", "esac"])
        self.assertEqual(TOKEN_CHECK_LINE.count(" > "), 1)
        self.assertLess(TOKEN_CHECK_LINE.index("Unexpected"), TOKEN_CHECK_LINE.index(" > "))
        self.assertNotIn("!", TOKEN_CHECK_LINE)  # no history expansion in an interactive shell
        for text in ("Bearer", "API-Version", "echo"):
            self.assertNotIn(text, TOKEN_CHECK_LINE)
        self.assertEqual(KEY_LINES[5:], ("unset MD_TOKEN", f"chmod 600 {CONFIG_FILE}"))
        self.assertEqual(KEY_LINES[:2], (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}"))
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "MD_TOKEN" in line],
                         [line for line in KEY_LINES if "MD_TOKEN" in line] * 2)

    def test_token_check_pattern_matches_the_documented_character_set(self) -> None:
        # The shell pattern's set, read as a regular expression, refuses exactly what would break
        # the curl configuration line.
        pattern = re.compile(r"[^A-Za-z0-9._-]")
        # Built from fragments so that the repository's secret scan does not match this file.
        for token in ("ey" + "JhbGciOiJIUzI1NiJ9." + "ey" + "J0aWQiOjF9.abc_DEF-123", "abc123"):
            self.assertIsNone(pattern.search(token), token)
        for token in ('a"b', "a\\b", "a b", "a\tb", "Bearer x", "a=b", "a+b/c", "caf\u00e9"):
            self.assertIsNotNone(pattern.search(token), token)

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:3], ["env", "|", "grep"])
        self.assertEqual(words[3], "-oiE")
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        names = words[4][2:-2].split("|")
        self.assertEqual(
            names,
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_line_uses_the_fixed_prefix_and_check(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        self.assertIn(f" -H '{VERSION_HEADER}' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(tuple(words[16:18]), PREFIX[16:])
        self.assertEqual(words[18:], ["--json", body("CHECK"), API])
        # The single-quoted body holds nothing that zsh or bash would expand.
        self.assertFalse(set(body("CHECK")) & set("'$`!\\"))
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])), "CHECK")


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Get the personal API token", "3. Check the environment",
             "4. Save the token in a curl configuration file", "5. Check it",
             "6. Tell the Agent the paths", "7. First live use"],
        )
        for heading in ("Replacing the token", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "`https://api.monday.com/v2`",
                "Developers, then API token (some pages call it My access tokens)",
                "Administration, Connections, Personal API token",
                "viewers, guests and deactivated users cannot",
                "under Administration, Permissions (from monday.com's support pages; not "
                "verified)",
                "The token has all permission scopes and acts as",
                "including deleting boards and items, and it cannot be limited to reading or to "
                "some boards",
                "monday.com documents no expiry",
                "legacy app tokens stopped working on 2026-10-01, and the newer OAuth tokens "
                "expire",
                "are the only limits",
                "disposable classic board without consequential automations",
                "need curl 7.83.0 or newer: 7.82.0 added `--json`",
                "stops with exit code 26 when the `-K` file cannot be opened",
                "curl 7.82.0 carries on and sends the request without the token",
                "with no warning under the skill's `-sS`",
                "8.4.0",
                "Ubuntu 22.04 ships curl 7.81.0, which is too old",
                "Core's computer resource runs on macOS, Linux and Windows, but on Windows a "
                "conversation may run only Windows PowerShell commands, each approved on its own, "
                "not the `/usr/bin/env` commands this skill uses, so the skill cannot run there",
                "Branespace runs curl without them",
                "`CURL_HOME` does not matter",
                "`umask 077`",
                "`read -rs`",
                "`case` line writes the file only when the token holds nothing but letters, "
                "digits, `.`, `_` and `-`",
                "(that every monday.com token passes this check is not verified)",
                "(on a first setup the next `chmod` then fails; when replacing a token, the old "
                "file stays as it was)",
                "`printf` is built into the shell",
                "`unset MD_TOKEN`",
                "no `Bearer`",
                "no `API-Version` line",
                "`MONDAY_API_TOKEN`",
                "`drwx------`",
                "`-rw-------`",
                "is the skill's CHECK",
                "`\"value\":\"2026-07\"`",
                "zsh, the default shell on macOS",
                "the quotes around `API-Version: 2026-07` keep it one argument",
                "without `~`",
                "only the two paths",
                "a change of one text column of a test item",
                "shows how monday.com keeps the line break",
                "which ends the old token at once and also breaks every other integration that "
                "uses it",
                "Where exactly the regenerate button is shown is not verified.",
                "Deleting the key file alone does not end the token.",
            ):
                self.assertIn(phrase, normal, phrase)

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        self.assertRegex(_prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_first_live_use_reads_before_it_changes(self) -> None:
        steps = re.search(r"## 7\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 8)
        for item, phrase in zip(
            items,
            ("a CHECK", "a list of the boards", "a read of one board", "a list of that board's "
             "items", "a read of one item, its updates and the names of its files",
             "a change of one text column", "a new test item", "a plain-text update"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        for item in items[5:]:
            self.assertIn("a read that confirms it", item)

    def test_setup_message_names_only_the_two_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        arguments = request("CHECK", curl=fields["curl"], config=fields["config"])
        self.assertEqual(classify(arguments), "CHECK")
        self.assertTrue(fields["config"].endswith("/.config/brane-monday/monday.curl"))
        self.assertEqual(json.loads(arguments[-2])["variables"], {})


if __name__ == "__main__":
    unittest.main()
