"""The token file: fixed path, private folder and file, strict value, never printed."""

from __future__ import annotations

import os
import shutil
import stat
import unittest
from unittest import mock

from tests.fakes import FAKE_TOKEN, ScriptTestCase, make_home, me_body, respond

MARKER = "UniqueTokenMarker7"
CHECK_KEYS = [
    "ca_certificates",
    "dont_write_bytecode",
    "isolated",
    "no_site",
    "python",
    "token",
    "turn_folder",
    "utf8_mode",
]


def foreign_owner(kind):
    """An os.fstat that reports another owner for descriptors of one kind only."""
    real = os.fstat

    def fake(descriptor):
        info = real(descriptor)
        if not kind(info.st_mode):
            return info
        values = list(info[:10])
        values[stat.ST_UID] = os.getuid() + 1
        return os.stat_result(values)

    return fake


class TokenFileTests(ScriptTestCase):
    def folder(self, home=None):
        return (self.home if home is None else home) / ".config" / "branespace-figma"

    def whoami_refused(self, home, code):
        result = self.execute(["whoami"], respond(me_body()), home=home)
        self.assertError(result, code, 3)
        self.assertEqual(result[2].requests, [], "nothing is sent without a usable token")
        self.assertNotIn(MARKER, result[3])
        return result

    def home_with(self, name, content, **modes):
        return make_home(self.temp / name, content=content, **modes)

    def test_a_valid_token_goes_only_into_the_figma_token_header(self):
        code, envelope, opener, _ = self.execute(["whoami"], respond(me_body()))
        self.assertEqual(code, 0)
        (request,) = opener.requests
        self.assertEqual(request["headers"]["X-figma-token"], FAKE_TOKEN)
        self.assertNotIn("Authorization", request["headers"])
        self.assertNotIn(FAKE_TOKEN, request["url"])
        self.assertTrue(request["url"].startswith("https://api.figma.com/"))

    def test_missing_home_folder_or_file(self):
        self.whoami_refused(self.temp / "nowhere", "token_missing")
        self.whoami_refused("relative/home", "token_missing")
        self.whoami_refused("", "token_missing")

    def test_a_relative_home_is_refused_even_when_it_exists(self):
        """A relative HOME would resolve against the working folder, not the account."""
        make_home(self.temp / "relative")
        previous = os.getcwd()
        os.chdir(str(self.temp / "relative"))
        self.addCleanup(os.chdir, previous)
        self.assertTrue(
            os.path.isfile(os.path.join("home", ".config", "branespace-figma", "read-token"))
        )
        self.whoami_refused("home", "token_missing")
        empty = self.temp / "empty-home"
        (empty / ".config" / "branespace-figma").mkdir(parents=True, mode=0o700)
        os.chmod(str(empty / ".config" / "branespace-figma"), 0o700)
        self.whoami_refused(empty, "token_missing")

    def test_symlinked_token_file_is_refused(self):
        home = self.home_with("link-file", (MARKER + "\n").encode())
        real = self.folder(home) / "real-token"
        os.replace(str(self.folder(home) / "read-token"), str(real))
        os.symlink("real-token", str(self.folder(home) / "read-token"))
        self.whoami_refused(home, "token_unsafe")

    def test_symlinked_token_folder_is_refused(self):
        home = self.home_with("link-folder", (MARKER + "\n").encode())
        moved = self.temp / "link-folder" / "elsewhere"
        os.replace(str(self.folder(home)), str(moved))
        os.symlink(str(moved), str(self.folder(home)))
        self.whoami_refused(home, "token_unsafe")

    def test_group_or_world_bits_on_the_file_are_refused(self):
        for mode in (0o640, 0o604, 0o644, 0o660, 0o606):
            home = self.home_with(f"file-{mode:o}", (MARKER + "\n").encode(), file_mode=mode)
            self.whoami_refused(home, "token_unsafe")

    def test_group_or_world_bits_on_the_folder_are_refused(self):
        for mode in (0o750, 0o705, 0o755, 0o770, 0o701):
            home = self.home_with(f"dir-{mode:o}", (MARKER + "\n").encode(), folder_mode=mode)
            self.whoami_refused(home, "token_unsafe")

    def test_read_only_owner_modes_are_accepted(self):
        home = make_home(self.temp / "read-only", file_mode=0o400, folder_mode=0o500)
        self.addCleanup(os.chmod, str(self.folder(home)), 0o700)
        self.assertEqual(self.execute(["whoami"], respond(me_body()), home=home)[0], 0)

    def test_another_owner_is_refused(self):
        with mock.patch.object(self.figma.os, "getuid", return_value=os.getuid() + 1):
            self.whoami_refused(self.home, "token_unsafe")

    def test_the_file_and_the_folder_owners_are_checked_separately(self):
        for kind in (stat.S_ISREG, stat.S_ISDIR):
            with mock.patch.object(self.figma.os, "fstat", foreign_owner(kind)):
                self.whoami_refused(self.home, "token_unsafe")
        self.assertEqual(self.execute(["whoami"], respond(me_body()))[0], 0)

    def test_non_regular_files_and_folders_are_refused(self):
        fifo_home = self.home_with("fifo", b"x")
        os.unlink(str(self.folder(fifo_home) / "read-token"))
        os.mkfifo(str(self.folder(fifo_home) / "read-token"), 0o600)
        self.whoami_refused(fifo_home, "token_unsafe")
        dir_home = self.home_with("dir", b"x")
        os.unlink(str(self.folder(dir_home) / "read-token"))
        os.mkdir(str(self.folder(dir_home) / "read-token"), 0o700)
        self.whoami_refused(dir_home, "token_unsafe")
        file_home = self.temp / "file-folder"
        (file_home / ".config").mkdir(parents=True)
        (file_home / ".config" / "branespace-figma").write_bytes(b"x")
        self.whoami_refused(file_home, "token_unsafe")

    def test_oversize_file_holds_no_token(self):
        """Too large to hold one token: token_invalid, whose message says so, not token_unsafe."""
        self.whoami_refused(self.home_with("big", (MARKER + "a" * 8200).encode()), "token_invalid")
        self.whoami_refused(self.home_with("big2", b"a" * 8193), "token_invalid")

    def test_a_file_that_changes_while_it_is_read_holds_no_token(self):
        real_read = os.read

        def short_read(descriptor, count):
            return real_read(descriptor, count)[:-1]

        with mock.patch.object(self.figma.os, "read", short_read):
            self.whoami_refused(self.home, "token_invalid")

    def test_value_shape_is_strict(self):
        for name, content in (
            ("empty", b""),
            ("newline", b"\n"),
            ("crlf-only", b"\r\n"),
            ("two-lines", (MARKER + "\nsecond\n").encode()),
            ("blank-line", (MARKER + "\n\n").encode()),
            ("space", (MARKER + " x\n").encode()),
            ("leading-space", (" " + MARKER + "\n").encode()),
            ("tab", (MARKER + "\tx\n").encode()),
            ("carriage-return", (MARKER + "\r").encode()),
            ("control", (MARKER + "\x01\n").encode()),
            ("delete", (MARKER + "\x7f\n").encode()),
            ("non-ascii", (MARKER + "\u00e9\n").encode("utf-8")),
            ("too-long", ("a" * 4097 + "\n").encode()),
        ):
            self.whoami_refused(self.home_with(name, content), "token_invalid")

    def test_line_endings_are_stripped_once(self):
        for name, content in (
            ("lf", (FAKE_TOKEN + "\n").encode()),
            ("crlf", (FAKE_TOKEN + "\r\n").encode()),
            ("none", FAKE_TOKEN.encode()),
        ):
            home = self.home_with(name, content)
            _, _, opener, _ = self.execute(["whoami"], respond(me_body()), home=home)
            self.assertEqual(opener.requests[0]["headers"]["X-figma-token"], FAKE_TOKEN)
        longest = self.home_with("longest", ("a" * 4096 + "\n").encode())
        self.assertEqual(self.execute(["whoami"], respond(me_body()), home=longest)[0], 0)

    def test_check_reports_the_token_state_without_its_value(self):
        code, envelope, opener, text = self.execute(["check"])
        self.assertEqual((code, envelope["data"]["token"]), (0, "ok"))
        self.assertEqual(sorted(envelope["data"]), CHECK_KEYS)
        self.assertEqual(opener.requests, [])
        self.assertTrue(envelope["data"]["turn_folder"])
        bad = self.home_with("check-bad", (MARKER + " x\n").encode())
        code, envelope, _, text = self.execute(["check"], home=bad)
        self.assertEqual((code, envelope["data"]["token"]), (3, "invalid"))
        self.assertEqual(sorted(envelope["data"]), CHECK_KEYS)
        self.assertNotIn(MARKER, text)

    def test_check_outside_a_turn_reports_no_turn_folder_and_still_passes(self):
        """README and setup.md tell the user to expect "turn_folder":false in a terminal."""
        code, envelope, _, _ = self.execute(["check"], cwd=self.temp)
        self.assertEqual((code, envelope["data"]["turn_folder"]), (0, False))
        self.assertFalse(envelope["untrusted"])
        os.chmod(str(self.outputs), 0o755)
        code, envelope, _, _ = self.execute(["check"])
        self.assertEqual((code, envelope["data"]["turn_folder"]), (0, False))

    def test_the_token_folder_is_not_xdg_config_home(self):
        alternative = self.temp / "xdg"
        shutil.copytree(str(self.folder()), str(alternative / "branespace-figma"))
        shutil.rmtree(str(self.folder()))
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(alternative)}):
            self.whoami_refused(self.home, "token_missing")


if __name__ == "__main__":
    unittest.main()
