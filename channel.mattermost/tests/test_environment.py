"""The closed POSIX child environment."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mattermost_channel import native_process
from mattermost_channel.native_process import closed_environment


class PosixEnvironmentTest(unittest.TestCase):
    def build(self, *args, system="linux", **kwargs):
        with mock.patch.dict(
            os.environ,
            {
                "BRANESPACE_TEST_SECRET": "must-not-leak",
                "JAVA_TOOL_OPTIONS": "-javaagent:/tmp/evil.jar",
                "NODE_OPTIONS": "--require /tmp/evil.js",
                "LD_PRELOAD": "/tmp/evil.so",
                "DYLD_INSERT_LIBRARIES": "/tmp/evil.dylib",
                "HTTPS_PROXY": "http://proxy.invalid",
                "JAVA_HOME": "/opt/jdk-21",
            },
        ):
            return closed_environment(*args, system=system, **kwargs)

    def test_exactly_path_home_tmpdir_and_lang(self):
        environment = self.build(("/opt/homebrew/bin",))
        self.assertEqual(
            environment,
            {
                "PATH": "/opt/homebrew/bin:/usr/bin:/bin",
                "HOME": str(Path.home()),
                "TMPDIR": tempfile.gettempdir(),
                "LANG": "C.UTF-8",
            },
        )

    def test_macos_keeps_its_locale(self):
        self.assertEqual(self.build(system="darwin")["LANG"], "en_US.UTF-8")
        self.assertEqual(self.build(system="darwin")["PATH"], "/usr/bin:/bin")

    def test_duplicate_directories_collapse(self):
        environment = self.build(("/usr/bin", "/opt/a", "/opt/a"))
        self.assertEqual(environment["PATH"], "/usr/bin:/opt/a:/bin")

    def test_directories_that_would_split_or_escape_path_are_refused(self):
        for directory in ("relative/bin", "", "/opt/a:/tmp/evil", "/opt/\0", "/opt/a\n", None):
            with self.subTest(directory=directory), self.assertRaises(ValueError):
                self.build((directory,))

    def test_java_home_passes_only_on_request(self):
        self.assertNotIn("JAVA_HOME", self.build())
        self.assertEqual(self.build(java_home=True)["JAVA_HOME"], "/opt/jdk-21")
        with mock.patch.dict(os.environ, {"JAVA_HOME": "jdk"}):
            self.assertNotIn("JAVA_HOME", closed_environment(java_home=True, system="linux"))


class HomeFallbackTest(unittest.TestCase):
    def test_a_missing_home_is_omitted_instead_of_failing(self):
        with mock.patch.object(native_process.Path, "home", side_effect=RuntimeError("no home")):
            environment = native_process.closed_environment(system="linux")
        self.assertNotIn("HOME", environment)
        self.assertEqual(environment["PATH"], "/usr/bin:/bin")
        self.assertIn("TMPDIR", environment)

    def test_every_home_lookup_failure_and_a_relative_home_are_omitted(self):
        cases = (
            {"side_effect": KeyError("HOME")},
            {"side_effect": OSError("no passwd entry")},
            {"return_value": Path("relative")},
        )
        for case in cases:
            with self.subTest(case=case):
                with mock.patch.object(native_process.Path, "home", **case):
                    environment = native_process.closed_environment(system="darwin")
                self.assertEqual(set(environment), {"PATH", "TMPDIR", "LANG"})


if __name__ == "__main__":
    unittest.main()
