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
    TOKEN_LENGTH,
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
        if block.startswith("Todoist setup")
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
                    r"(^| )-[kvoLdFGXH]( |$)|--insecure|--trace|--data|TODOIST_API_TOKEN"
                    r"|TODOIST_TOKEN|\becho\b|\bexport TD|\bsudo\b|\bcat\b|history|/api/v1/user"
                    r"|/sync|[0-9a-f]{40}",
                    (path.name, line),
                )

    def test_token_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh")
                      if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        self.assertEqual(KEY_LINES[2:4], ("umask 077", "read -rs TD_TOKEN"))
        self.assertEqual(KEY_LINES[4], TOKEN_CHECK_LINE)
        # The file is written only when every character is a letter or a digit and the token has
        # 40 characters; printf is a shell builtin in zsh and bash, so the token reaches no
        # program's argv, and the file holds exactly the one header line that curl reads with -K.
        words = shlex.split(TOKEN_CHECK_LINE)
        self.assertEqual(words[:4], ["case", "$TD_TOKEN", "in", "*[^A-Za-z0-9]*)"])
        write = words.index("?" * TOKEN_LENGTH + ")")
        self.assertEqual(words[write : write + 7],
                         ["?" * TOKEN_LENGTH + ")", "printf",
                          'header = "Authorization: Bearer %s"\\n', "$TD_TOKEN", ">",
                          CONFIG_FILE, ";;"])
        self.assertEqual(words[-5:], ["*)", "printf",
                                      "Not a 40-character API token: nothing was saved.\\n", ";;",
                                      "esac"])
        self.assertEqual(TOKEN_CHECK_LINE.count(" > "), 1)
        self.assertLess(TOKEN_CHECK_LINE.index("Unexpected"), TOKEN_CHECK_LINE.index(" > "))
        self.assertNotIn("!", TOKEN_CHECK_LINE)  # no history expansion in an interactive shell
        for text in ("echo", "Todoist-Version", "pk_"):
            self.assertNotIn(text, TOKEN_CHECK_LINE)
        self.assertEqual(KEY_LINES[5:], ("unset TD_TOKEN", f"chmod 600 {CONFIG_FILE}"))
        self.assertEqual(KEY_LINES[:2],
                         (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}"))
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "TD_TOKEN" in line],
                         [line for line in KEY_LINES if "TD_TOKEN" in line] * 2)

    def test_token_check_matches_the_documented_character_set(self) -> None:
        # The shell patterns, read as regular expressions: the first refuses exactly what would
        # break the curl configuration line, and the second keeps only tokens of 40 characters.
        refuse = re.compile(r"[^A-Za-z0-9]")
        write = re.compile(".{40}", re.DOTALL)
        # Built from fragments so that the repository's secret scan does not match this file.
        for token in ("0123456789abcdef" + "0123456789abcdef" + "01234567", "a" * 40,
                      "Z9" * 20):
            self.assertIsNone(refuse.search(token), token)
            self.assertIsNotNone(write.fullmatch(token), token)
        for token in ('a"b' + "c" * 37, "a\\b" + "c" * 37, "a b" + "c" * 37, "a\tb" + "c" * 37,
                      "Bearer " + "a" * 33, "a=b" + "c" * 37, "a+b/" + "c" * 36,
                      "caf\u00e9" + "c" * 36, "a-b" + "c" * 37, "a_b" + "c" * 37):
            self.assertIsNotNone(refuse.search(token), token)
        for token in ("", "a" * 39, "a" * 41, "abc"):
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

    def test_check_line_uses_the_fixed_prefix_and_the_projects_read(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        self.assertTrue(CHECK_LINE.endswith(f" '{API}projects?limit=50'"))
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(words[16:], [API + "projects?limit=50"])
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])),
                         "PROJECTS")
        # The check never reads the user's record, whose reply holds the token.
        self.assertNotIn("/user", CHECK_LINE)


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
                "`https://api.todoist.com/api/v1/`",
                "avatar at the top left",
                "Settings, then the Integrations tab and its Developer tab",
                "Copy API token",
                "40 lower-case hexadecimal characters",
                "with the same access",
                "including completing and deleting tasks and deleting projects, and it cannot be "
                "limited to reading or to some projects",
                "Todoist gives a personal API token no scopes",
                "only for OAuth applications",
                "Todoist documents no expiry for the personal token (not verified)",
                "are the only limits",
                "disposable project of",
                "need curl 7.87.0 or newer: 7.87.0 added `--url-query`",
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
                "`case` line writes the file only when the token holds nothing but letters and "
                "digits and has exactly 40 characters",
                "(that every Todoist token passes this check is not verified)",
                "(on a first setup the next `chmod` then fails; when replacing a token, the old "
                "file stays as it was)",
                "`printf` is built into the shell",
                "`unset TD_TOKEN`",
                "`header = \"Authorization: Bearer ...\"`",
                "`TODOIST_API_TOKEN`",
                "`drwx------`",
                "`-rw-------`",
                "is the skill's PROJECTS read",
                "`\"inbox_project\":true`",
                "`UNAUTHORIZED`",
                "zsh, the default shell on macOS",
                "keep zsh from reading its `?` as a file pattern",
                "without `~`",
                "only the two paths",
                "a new test task",
                "the approval dialog and choosing \"Approve once\"",
                "whose `added_by_uid` must equal",
                "must show the test task with the marker in its `description`",
                "shows how Todoist keeps the line break",
                "which Todoist should refuse with HTTP 400 (not verified)",
                "Issue a new API token",
                "logs the account out of Todoist on all devices",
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
            ("a PROJECTS read", "a read of one project and a list of its sections",
             "a list of that project's tasks", "a filtered list with a space, an `&` and a `#`",
             "a read of one task and its comments", "a list of the user's labels",
             "a new test task", "must show the test task with the marker",
             "a comment of two lines", "a filter that Todoist cannot read"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        for item in (items[6], items[8]):
            self.assertIn("a read that confirms it", item)
        # The account check takes the Inbox's creator as the user, so the first new task
        # confirms it; the check after an unclear new task reads the marker on a task page.
        self.assertIn("whose `added_by_uid` must equal the user's ID from the account check",
                      items[6])
        self.assertIn("after checking the review and the approval dialog", items[6])
        # A write is approved once, so that it can never repeat within the prompt unasked.
        self.assertIn("and choosing \"Approve once\"", items[6])
        self.assertIn("marker in its `description`", items[7])
        self.assertIn("which must show the same tasks as the same filter in Todoist", items[3])
        self.assertIn("which Todoist should refuse with HTTP 400 (not verified)", items[9])

    def test_setup_message_names_only_the_two_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        arguments = request("PROJECTS", curl=fields["curl"], config=fields["config"])
        self.assertEqual(classify(arguments), "PROJECTS")
        self.assertTrue(fields["config"].endswith("/.config/brane-todoist/todoist.curl"))


if __name__ == "__main__":
    unittest.main()
