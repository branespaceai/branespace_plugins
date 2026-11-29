"""The user's own terminal lines, Ortie configuration and token files are the documented ones."""

from __future__ import annotations

import re
import tomllib
import unittest

from tests.support import (
    ACCOUNT_NAMES,
    AGENTS_MD,
    CHECK_LINE,
    CLIENT_IDS,
    CORE_LIFECYCLE_LINES,
    DOCUMENTS,
    ENV_CHECK,
    READ_RENEW,
    README_MD,
    SCOPES,
    SETUP_MD,
    SETUP_MESSAGE,
    TAILS,
    UPLOAD_RENEW,
    USER_TERMINAL_LINES,
    classify,
    fence_tags,
    fenced_blocks,
    normalized,
    prefix_for,
    read_text,
    sh_lines,
)

_STEP = re.compile(r"^#{2,3} ([0-9]\. .+)$", re.MULTILINE)
_ENDPOINT = "https://login.microsoftonline.com/common/oauth2/v2.0/"
# Built from fragments: the client IDs of Microsoft's Graph command-line tool, the Azure
# command-line tool and Thunderbird, which a borrowed sign-in would use.
_BORROWED = ("14d82eec" + "-204b", "04b07795" + "-8ddb", "9e5f94bc" + "-e8a4")
_WIDE = ("Files.ReadWrite.All", "Sites.ReadWrite.All", "Sites.Manage.All", "Sites.FullControl.All")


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
            self.assertNotRegex(line, r"(?<![\w-])(DELETE|PATCH|POST|PUT|--data\S*)(?![\w-])")
            if line.startswith("curl "):
                self.assertNotRegex(line, r"(?<![\w-])(-T|-o|-O|-L|-v|-k|-x|-w)(?![\w-])", line)
            self.assertNotIn("--json", line)
            self.assertNotIn("echo", line)
            self.assertNotIn("printf", line)

    def test_token_show_runs_only_inside_a_renew_pipe(self) -> None:
        for line in USER_TERMINAL_LINES:
            if "token show" in line:
                self.assertIn(line, (READ_RENEW, UPLOAD_RENEW))
        for renew, account, file in (
            (READ_RENEW, "onedrive-read", "read.curl"),
            (UPLOAD_RENEW, "onedrive-upload", "upload.curl"),
        ):
            # The token goes from Ortie's stdout through a pipe into sed and the file: no
            # argument, variable or printed output ever holds it.
            self.assertTrue(renew.startswith("(umask 077 && set -o pipefail && "), renew)
            self.assertIn(f"ortie -a {account} token show | sed -n ", renew)
            self.assertIn("'1s/.*/header = \"Authorization: Bearer &\"/p'", renew)
            self.assertTrue(renew.endswith(f" > ~/.config/brane-onedrive/{file})"), renew)
            self.assertNotIn("$(", renew)
            self.assertEqual(renew.count("|"), 1)

    def test_each_renew_line_follows_its_refresh(self) -> None:
        lines = list(USER_TERMINAL_LINES)
        for renew, account in ((READ_RENEW, "onedrive-read"), (UPLOAD_RENEW, "onedrive-upload")):
            self.assertEqual(lines[lines.index(renew) - 1], f"ortie -a {account} token refresh")

    def test_check_line_is_the_my_drive_request(self) -> None:
        words = CHECK_LINE.replace("'", "").split()
        self.assertEqual(words[0], "curl")
        arguments = ["/usr/bin/curl", *words[1:]]
        arguments[arguments.index("-K") + 1] = "/Users/alice/.config/brane-onedrive/read.curl"
        self.assertEqual(classify(arguments), "my drive")
        self.assertEqual(tuple(arguments[-3:]), TAILS["my drive"])
        self.assertEqual(len(arguments), len(prefix_for("my drive") + TAILS["my drive"]))

    def test_readme_and_setup_carry_the_same_numbered_steps(self) -> None:
        steps = {path: _STEP.findall(read_text(path)) for path in (README_MD, SETUP_MD)}
        self.assertEqual(len(steps[SETUP_MD]), 9)
        self.assertEqual(steps[README_MD], steps[SETUP_MD])
        self.assertEqual(steps[SETUP_MD][6], "7. Write the token files")

    def test_fenced_blocks_are_checked_kinds_only(self) -> None:
        for path in (README_MD, SETUP_MD):
            tags = fence_tags(read_text(path))
            fence_lines = sum(line.startswith("```") for line in read_text(path).splitlines())
            self.assertEqual(fence_lines, 2 * len(tags), path.name)
            self.assertLessEqual(set(tags), {"sh", "toml", "text"}, path.name)
        self.assertEqual(fenced_blocks(read_text(SETUP_MD), "text"), [SETUP_MESSAGE])
        self.assertEqual(fenced_blocks(read_text(README_MD), "text")[1:], [SETUP_MESSAGE])


class OrtieConfigurationTests(unittest.TestCase):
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
            ["/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "onedrive-read"],
        )
        self.assertEqual(
            linux["storage"]["write"]["command"],
            "/usr/bin/secret-tool store --label ortie/onedrive-read service ortie account "
            "onedrive-read",
        )

    def test_read_sign_in_cannot_write(self) -> None:
        read = " ".join(SCOPES["onedrive-read"])
        self.assertNotIn("ReadWrite", read)
        upload = " ".join(SCOPES["onedrive-upload"])
        self.assertNotIn(".All", upload)

    def test_no_document_grants_wide_write_or_borrows_a_client(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            for client in _BORROWED:
                self.assertNotIn(client, text, path.name)
            for block in fenced_blocks(text, "toml"):
                for scope in _WIDE:
                    self.assertNotIn(scope, block, path.name)
                self.assertNotIn("client-secret", block, path.name)
                self.assertNotIn("default", block, path.name)
        # The wide write permissions appear only where they are refused.
        for path in (README_MD, SETUP_MD):
            for line in normalized(read_text(path)).split(". "):
                if "Files.ReadWrite.All" in line:
                    self.assertRegex(line, r"(?i)\b(never|no|not|none|neither)\b", line)

    def test_ortie_version_and_paths_are_stated(self) -> None:
        for path in (README_MD, SETUP_MD):
            text = normalized(read_text(path))
            for phrase in (
                "written against Ortie 3.0.0",
                "`~/.config/ortie/config.toml`",
                "it names no `~/Library/Application Support` path on macOS",
                "Ortie 3.0.0 prints a sign-in link instead of opening a browser",
                "never the token itself",
                "`~/.config/brane-onedrive/read.curl`",
                "with mode 600",
                "An access token lasts 60 to 90 minutes",
            ):
                self.assertIn(phrase, text, (path.name, phrase))
        self.assertIn("Ortie 3.0.0", normalized(read_text(AGENTS_MD)))


if __name__ == "__main__":
    unittest.main()
