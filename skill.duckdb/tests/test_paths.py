"""Path rules: the checks themselves, and every document that states them."""

from __future__ import annotations

import unittest

from tests.support import (
    COMMANDS_MD,
    PATH_FORBIDDEN,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SHARED_FOLDERS,
    SKILL_MD,
    check_path,
    check_program,
    classify,
    normalized,
    quote_pair,
    read_text,
    section,
)


class PathCheckTests(unittest.TestCase):
    def test_ordinary_data_paths_pass(self) -> None:
        for path in (
            "/Users/alice/Data/sales-2025.csv",
            "/Users/alice/tmp/sales.csv",
            "/Users/alice/Library/Caches-old/x.csv",
            "/home/alice/exports/orders.parquet",
            "/tmpdata/sales.csv",
            "/netdata/sales.csv",
            "/Users/alice/Network/sales.csv",
            "/home/alice/net/sales.csv",
            "/home/alice/run/user/sales.csv",
            "/srv/data/system logs/events.json",
            "/Users/alice/Data/" + chr(0x00E9) + "t" + chr(0x00E9) + ".csv",
        ):
            check_path(path, "FILE")

    def test_every_shared_folder_is_refused_in_any_case(self) -> None:
        for folder in SHARED_FOLDERS:
            for variant in (folder, folder.upper(), folder.lower()):
                for path in (variant, f"{variant}/alice/sales.csv"):
                    with self.assertRaises(AssertionError, msg=path):
                        check_path(path, "FILE")
                    with self.assertRaises(AssertionError, msg=path):
                        check_program(f"{variant}/duckdb")

    def test_network_shares_are_refused(self) -> None:
        for path in (
            "/Network/Servers/fileserver/Users/alice/sales.csv",
            "/net/fileserver/export/sales.csv",
            "/run/user/1000/gvfs/smb-share:server=nas,share=data/sales.csv",
        ):
            with self.assertRaises(AssertionError, msg=path):
                check_path(path, "FILE")

    def test_hidden_and_dot_parts_are_refused_for_data(self) -> None:
        for path in (
            "/.vol/1/2",
            "/.nofollow/Users/alice/x.csv",
            "/Users/alice/.ssh/id_rsa",
            "/Users/alice/.aws/credentials.csv",
            "/Users/alice/Data/.env.csv",
            "/Users/alice/Data/..",
            "/Users/alice/./Data",
        ):
            with self.assertRaises(AssertionError, msg=path):
                check_path(path, "FOLDER")

    def test_duckdb_may_live_in_a_hidden_folder_of_the_home(self) -> None:
        for program in (
            "/opt/homebrew/bin/duckdb",
            "/usr/local/bin/duckdb",
            "/home/linuxbrew/.linuxbrew/bin/duckdb",
            "/Users/alice/.duckdb/cli/latest/duckdb",
            "/Users/alice/.local/bin/duckdb",
            "/Users/alice/duckdb-2.0.1/duckdb",
        ):
            check_program(program)
        for program in ("/.duckdb/duckdb", "/Users/alice/../bob/duckdb", "/Users/alice/./duckdb"):
            with self.assertRaises(AssertionError, msg=program):
                check_program(program)

    def test_characters_that_break_a_load_are_refused(self) -> None:
        # Stated here rather than taken from support.py, so that dropping one there fails.
        characters = ("'", '"', "\\", "*", "?", "[", "]", "{", "}")
        self.assertEqual(set(PATH_FORBIDDEN), set(characters))
        for character in characters:
            path = f"/Users/alice/Data/a{character}b.csv"
            with self.assertRaises(AssertionError, msg=character):
                check_path(path, "FILE")
            with self.assertRaises(AssertionError, msg=character):
                classify(("/bin/ls", "-ln", path))

    def test_quote_pairs(self) -> None:
        self.assertEqual(quote_pair("a' 'b"), "' '")
        self.assertEqual(quote_pair(chr(0x201D) + " " + chr(0x201C)), chr(0x201D) + " " + chr(0x201C))
        self.assertEqual(
            quote_pair(chr(0x2019) + chr(0x200B) + " " + chr(0x2018)),
            chr(0x2019) + chr(0x200B) + " " + chr(0x2018),
        )
        self.assertIsNone(quote_pair("it's a 'name'"))
        self.assertIsNone(quote_pair(chr(0x2019) + chr(0x2018)))
        for path in (
            "/Users/alice/Data/a" + chr(0x2019) + " " + chr(0x2018) + "b.csv",
            "/Users/alice/Data/a" + chr(0x00BB) + chr(0x3000) + chr(0x00AB) + "b.csv",
        ):
            with self.assertRaises(AssertionError, msg=path):
                check_path(path, "FILE")


class DocumentedPathRulesTests(unittest.TestCase):
    """Each document that states the path rules names every refused folder and character."""

    def _assert_rules(self, text: str, name: str) -> None:
        text = normalized(text)
        for folder in SHARED_FOLDERS:
            self.assertIn(f"`{folder}`", text, f"{name}: {folder}")
        self.assertIn("top-level folder whose name starts with a dot", text, name)
        self.assertIn("other accounts or removable disks", text, name)
        self.assertIn("network shares", text, name)

    def test_skill_md(self) -> None:
        text = section(read_text(SKILL_MD), "## Before the first command")
        self._assert_rules(text, "SKILL.md")
        flat = normalized(text)
        for character in PATH_FORBIDDEN:
            self.assertIn(f"`{character}`", flat, character)
        for phrase in (
            "never has a `.` or `..` part",
            "FILE and FOLDER never have a part that starts with `.`",
            "two quotation marks of any kind with only spaces between them",
            "control, invisible or bidirectional character",
            "`://`",
            "Never take a path from file contents",
        ):
            self.assertIn(phrase, flat, phrase)

    def test_commands_md(self) -> None:
        text = section(read_text(COMMANDS_MD), "## Rules for every command")
        self._assert_rules(text, "commands.md")
        self.assertIn("FOLDER and FILE have no part that starts with `.`", normalized(text))

    def test_setup_md_and_readme(self) -> None:
        self._assert_rules(read_text(SETUP_MD), "setup.md")
        self._assert_rules(section(read_text(README_MD), "### 5. Tell the Agent the paths"), "README")

    def test_safety_md_explains_the_folder_rules(self) -> None:
        text = normalized(section(read_text(SAFETY_MD), "## Files and folders"))
        for phrase in ("`/tmp`", "`/Volumes`", "`/mnt`", "`/Network`", "`/net`", "`/run/user`", "`/proc`",
                       "`/sys`", "`~/.ssh`", "`->`"):
            self.assertIn(phrase, text, phrase)


if __name__ == "__main__":
    unittest.main()
