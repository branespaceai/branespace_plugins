"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

from __future__ import annotations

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
    fenced_blocks,
    normalized,
    read_text,
    request,
    sh_lines,
    without_fences,
)


def _prose(text: str) -> str:
    return normalized(without_fences(text))


def _setup_message(path) -> list[str]:
    return [
        block
        for block in fenced_blocks(read_text(path), "text")
        if block.startswith("ClickUp setup")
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
                    r"(^| )-[kvoLdFGXH]( |$)|--insecure|--trace|--data|CLICKUP_API_TOKEN"
                    r"|CLICKUP_TOKEN|\becho\b|\bexport CU|\bsudo\b|\bcat\b|history|Bearer"
                    r"|pk_[0-9]",
                    (path.name, line),
                )

    def test_token_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh")
                      if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        self.assertEqual(KEY_LINES[2:4], ("umask 077", "read -rs CU_TOKEN"))
        self.assertEqual(KEY_LINES[4], TOKEN_CHECK_LINE)
        # The file is written only when every character is a letter, a digit or `_` and the
        # token starts with `pk_`; printf is a shell builtin in zsh and bash, so the token reaches
        # no program's argv, and the file holds exactly the one header line that curl reads with
        # -K, with no Bearer: ClickUp takes a personal token as it is.
        words = shlex.split(TOKEN_CHECK_LINE)
        self.assertEqual(words[:4], ["case", "$CU_TOKEN", "in", "*[^A-Za-z0-9_]*)"])
        write = words.index("pk_?*)")
        self.assertEqual(words[write : write + 7],
                         ["pk_?*)", "printf", 'header = "Authorization: %s"\\n', "$CU_TOKEN", ">",
                          CONFIG_FILE, ";;"])
        self.assertEqual(words[-5:], ["*)", "printf",
                                      "Not a personal API token: nothing was saved.\\n", ";;",
                                      "esac"])
        self.assertEqual(TOKEN_CHECK_LINE.count(" > "), 1)
        self.assertLess(TOKEN_CHECK_LINE.index("Unexpected"), TOKEN_CHECK_LINE.index(" > "))
        self.assertNotIn("!", TOKEN_CHECK_LINE)  # no history expansion in an interactive shell
        for text in ("Bearer", "echo", "API-Version"):
            self.assertNotIn(text, TOKEN_CHECK_LINE)
        self.assertEqual(KEY_LINES[5:], ("unset CU_TOKEN", f"chmod 600 {CONFIG_FILE}"))
        self.assertEqual(KEY_LINES[:2],
                         (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}"))
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "CU_TOKEN" in line],
                         [line for line in KEY_LINES if "CU_TOKEN" in line] * 2)

    def test_token_check_matches_the_documented_character_set(self) -> None:
        # The shell patterns, read as regular expressions: the first refuses exactly what would
        # break the curl configuration line, and the second keeps only personal API tokens.
        refuse = re.compile(r"[^A-Za-z0-9_]")
        write = re.compile(r"pk_.+", re.DOTALL)
        # Built from fragments so that the repository's secret scan does not match this file.
        for token in ("pk" + "_12345678_" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345", "pk_a"):
            self.assertIsNone(refuse.search(token), token)
            self.assertIsNotNone(write.fullmatch(token), token)
        for token in ('pk_a"b', "pk_a\\b", "pk_a b", "pk_a\tb", "Bearer pk_x", "pk_a=b",
                      "pk_a+b/c", "pk_caf\u00e9", "pk_a-b", "pk_a.b"):
            self.assertIsNotNone(refuse.search(token), token)
        for token in ("", "pk_", "PK_abc", "abc", "ey" + "J0eXAiOiJKV1QifQ", "_pk_abc"):
            self.assertTrue(refuse.search(token) or not write.fullmatch(token), token)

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

    def test_check_line_uses_the_fixed_prefix_and_the_user_read(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(words[16:], [API + "user"])
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])), "USER")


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
                "`https://api.clickup.com/api/v2/`",
                "avatar in the upper-right corner",
                "Settings, then Apps in the sidebar, and under API Token",
                "Generate, or Regenerate if a token exists",
                "which starts with `pk_`",
                "limited members with full edit permission may use a personal API token",
                "on the Business Plus and Enterprise plans an admin can turn the Personal API "
                "Tokens permission off (from ClickUp's help center)",
                "it reaches every Workspace",
                "with the same access",
                "including deleting tasks, Lists and Spaces, and it cannot be limited to reading "
                "or to some Workspaces",
                "Personal tokens never expire",
                "there is no read-only token, and an OAuth app needs a Workspace admin and a "
                "client secret and has no scopes either",
                "are the only limits",
                "disposable List without consequential automations",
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
                "digits and `_` and starts with `pk_`",
                "(that every ClickUp token passes this check is not verified)",
                "(on a first setup the next `chmod` then fails; when replacing a token, the old "
                "file stays as it was)",
                "`printf` is built into the shell",
                "`unset CU_TOKEN`",
                "no `Bearer`",
                "`CLICKUP_API_TOKEN`",
                "`drwx------`",
                "`-rw-------`",
                "is the skill's USER read",
                "`OAUTH_019`",
                "zsh, the default shell on macOS",
                "without `~`",
                "`workspace` is optional",
                "the digits right after `https://app.clickup.com/`",
                "sends the names and e-mail addresses of every member to the model provider",
                "only the paths and that ID",
                "a new test task",
                "tasks created since the start (00:00 UTC) of the day before the test",
                "both of which must show the test task with the marker in its `description` and "
                "`text_content`",
                "shows how ClickUp keeps the line break",
                "a required Custom Field, a new test task, which ClickUp should refuse (not "
                "verified)",
                "ClickUp's documentation does not say what happens to the old token",
                "(not verified)",
                "Deleting the key file alone does not end the token.",
            ):
                self.assertIn(phrase, normal, phrase)

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        self.assertRegex(_prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_first_live_use_reads_before_it_writes(self) -> None:
        steps = re.search(r"## 7\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]+\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 10)
        for item, phrase in zip(
            items,
            ("a USER read", "the Workspace's Spaces", "the Folders of one Space",
             "a read of one List, with its statuses", "a list of that List's tasks",
             "a read of one task and its comments", "a new test task",
             "tasks created since the start (00:00 UTC) of the day before the test",
             "a comment of two lines", "a required Custom Field"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        for item in (items[6], items[8]):
            self.assertIn("a read that confirms it", item)
        # The check after an unclear new task reads the marker on these pages, so the first
        # live use confirms that a task page carries it.
        self.assertIn("both of which must show the test task with the marker in its "
                      "`description` and `text_content`", items[7])
        self.assertIn("a read that shows that no task was created", items[9])
        self.assertIn("after checking the review and the approval dialog", items[6])

    def test_setup_message_names_the_paths_and_an_optional_workspace(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config", "workspace"])
        arguments = request("USER", curl=fields["curl"], config=fields["config"])
        self.assertEqual(classify(arguments), "USER")
        self.assertTrue(fields["config"].endswith("/.config/brane-clickup/clickup.curl"))
        spaces = request("SPACES", curl=fields["curl"], config=fields["config"],
                         TEAM_ID=fields["workspace"])
        self.assertEqual(classify(spaces), "SPACES")


if __name__ == "__main__":
    unittest.main()
