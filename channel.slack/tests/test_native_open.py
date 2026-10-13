"""Opener selection per OS. Real launches use a fake xdg-open or a missing file only.

Ported from the portable reference primitives' tests, plus opener_available().
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from slack_channel import native_open, native_process
from slack_channel.native_open import open_target, opener_available
from slack_channel.native_process import ProcessResult, ProcessUnavailable
from slack_channel.native_setup import APPS_URL, create_app_url
from tests.support import PY, kill_quietly, read_pid, wait_dead

URL = APPS_URL
FAKE_OPENER = """#!{python}
import json, os, sys, time
record = {{"argv": sys.argv, "env": dict(os.environ), "leader": os.getsid(0) == os.getpid()}}
with open({out!r} + ".tmp", "w") as stream:
    json.dump(record, stream)
os.replace({out!r} + ".tmp", {out!r})
with open({pid!r} + ".tmp", "w") as stream:
    stream.write(f"{{os.getpid()}}\\n")
os.replace({pid!r} + ".tmp", {pid!r})
time.sleep({sleep})
sys.exit({code})
"""


def on(system):
    return mock.patch.object(native_open, "_system", return_value=system)


class TargetValidationTest(unittest.TestCase):
    def test_only_web_addresses_and_absolute_html_files(self):
        valid = {
            "darwin": (URL, "http://127.0.0.1:3978/", "/tmp/link/link.html", "/tmp/x/PAGE.HTM"),
            "linux": (URL, "/tmp/branespace-signal-link-1/link.html"),
            "win32": (URL, "C:\\Users\\ada\\AppData\\Local\\Temp\\x\\link.html"),
        }
        invalid = {
            "darwin": (
                "-a",
                "--help",
                "link.html",
                "/tmp/run.command",
                "/tmp/x.app",
                "ftp://x",
                "file:///tmp/x.html",
                URL + "\n",
                "https://x\0",
                "",
                None,
                "x" * 20_000,
            ),
            "linux": ("/tmp/evil.desktop", "~/link.html", "javascript:alert(1)"),
            "win32": (
                "/tmp/link.html",
                "\\\\server\\share\\link.html",
                "C:\\x\\run.exe",
                "C:\\x\\a.lnk",
                "C:link.html",
            ),
        }
        runner = mock.patch.object(native_open, "run_bounded", return_value=ProcessResult(0, b""))
        with (
            runner,
            mock.patch.object(native_open, "_open_linux", return_value=True),
            mock.patch.object(native_open, "_open_windows", return_value=True),
        ):
            for system, targets in valid.items():
                for target in targets:
                    with self.subTest(system=system, target=target), on(system):
                        self.assertTrue(open_target(target))
            for system, targets in invalid.items():
                for target in targets:
                    with self.subTest(system=system, target=target), on(system):
                        with self.assertRaises(ValueError):
                            open_target(target)

    def test_timeout_is_bounded(self):
        for timeout in (0, 61, "5", None):
            with self.subTest(timeout=timeout), on("darwin"), self.assertRaises(ValueError):
                open_target(URL, timeout=timeout)


class MacOpenTest(unittest.TestCase):
    def test_uses_absolute_open_through_the_bounded_runner(self):
        calls = []

        def runner(argv, **kwargs):
            calls.append((argv, kwargs))
            return ProcessResult(0, b"")

        with on("darwin"), mock.patch.object(native_open, "run_bounded", runner):
            self.assertTrue(open_target(URL))
        ((argv, options),) = calls
        self.assertEqual(argv, ("/usr/bin/open", URL))
        self.assertEqual(options["timeout"], 10)
        self.assertEqual(set(options["environment"]), {"PATH", "HOME", "TMPDIR", "LANG"})

    def test_failure_and_uncertainty_keep_their_meaning(self):
        with on("darwin"):
            with mock.patch.object(native_open, "run_bounded", return_value=ProcessResult(1, b"")):
                self.assertFalse(open_target(URL))
            timeout = ProcessUnavailable("process_timeout", started=True)
            with mock.patch.object(native_open, "run_bounded", side_effect=timeout):
                with self.assertRaises(ProcessUnavailable) as caught:
                    open_target(URL)
        self.assertTrue(caught.exception.started)

    @unittest.skipIf(sys.platform != "darwin", "the real /usr/bin/open")
    def test_real_open_reports_a_missing_page_as_not_opened(self):
        # No browser starts: open(1) refuses a file that does not exist.
        self.assertFalse(open_target("/nonexistent-branespace-test/link.html"))


@unittest.skipIf(os.name != "posix", "fake xdg-open is a POSIX script")
class LinuxOpenTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.out = self.folder / "record.json"
        self.pid = self.folder / "pid"

    def install(self, *, code=0, sleep=0, name="xdg-open"):
        script = self.folder / "bin" / name
        script.parent.mkdir(exist_ok=True)
        script.write_text(
            FAKE_OPENER.format(
                python=PY, out=str(self.out), pid=str(self.pid), sleep=sleep, code=code
            )
        )
        script.chmod(0o755)
        return script

    def session(self, **extra):
        values = {
            "PATH": str(self.folder / "bin"),
            "HOME": str(self.folder),
            "DISPLAY": ":7",
            "XAUTHORITY": "/run/user/1000/gdm/Xauthority",
            "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus",
            "XDG_CURRENT_DESKTOP": "GNOME",
            "BRANESPACE_TEST_SECRET": "must-not-leak",
            "LD_PRELOAD": "/tmp/evil.so",
            "HTTPS_PROXY": "http://proxy.invalid",
            **extra,
        }
        return mock.patch.dict(os.environ, values, clear=True)

    def test_detached_absolute_xdg_open_with_a_desktop_environment(self):
        script = self.install()
        with on("linux"), self.session():
            self.assertTrue(open_target(URL))
        record = json.loads(self.out.read_text())
        self.assertEqual(record["argv"], [str(script), URL])
        self.assertTrue(record["leader"], "xdg-open must lead its own session")
        env = record["env"]
        self.assertEqual(env["DISPLAY"], ":7")
        self.assertEqual(env["XAUTHORITY"], "/run/user/1000/gdm/Xauthority")
        self.assertEqual(env["PATH"], "/usr/local/bin:/usr/bin:/bin:/snap/bin")
        for name in ("BRANESPACE_TEST_SECRET", "LD_PRELOAD", "HTTPS_PROXY"):
            self.assertNotIn(name, env)

    def test_nonzero_exit_is_not_opened(self):
        self.install(code=4)
        with on("linux"), self.session():
            self.assertFalse(open_target("/tmp/branespace-link/link.html"))

    def test_a_long_running_opener_is_left_alone_and_reported_uncertain(self):
        self.install(sleep=30)
        started = time.monotonic()
        with on("linux"), self.session(), self.assertRaises(ProcessUnavailable) as caught:
            open_target(URL, timeout=0.5)
        self.assertLess(time.monotonic() - started, 3)
        self.assertEqual(
            (caught.exception.code, caught.exception.started), ("process_timeout", True)
        )
        pid = read_pid(self.pid)
        self.addCleanup(kill_quietly, pid)
        time.sleep(0.3)
        self.assertFalse(wait_dead(pid, 0.2), "the browser-owning opener must survive")

    def test_wayland_alone_is_a_graphical_session(self):
        self.install()
        with on("linux"), self.session(DISPLAY="", WAYLAND_DISPLAY="wayland-0"):
            self.assertTrue(open_target(URL))
        self.assertEqual(json.loads(self.out.read_text())["env"]["WAYLAND_DISPLAY"], "wayland-0")

    def test_no_graphical_session_starts_nothing(self):
        self.install()
        with (
            on("linux"),
            self.session(DISPLAY=""),
            mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError),
        ):
            self.assertFalse(open_target(URL))

    def test_only_an_absolute_executable_xdg_open(self):
        with on("linux"), self.session():
            self.assertFalse(open_target(URL))  # none installed
            self.install(name="open")  # Debian's openvt alias is never considered
            self.assertFalse(open_target(URL))
        script = self.install()
        script.chmod(0o644)
        with on("linux"), self.session():
            self.assertFalse(open_target(URL))
        script.chmod(0o755)
        # A relative PATH entry makes which() answer a relative, cwd-dependent name.
        relative = mock.patch.object(native_open.shutil, "which", return_value="bin/xdg-open")
        with on("linux"), self.session(PATH="bin"), relative:
            self.assertFalse(open_target(URL))

    @unittest.skipIf(not sys.platform.startswith("linux"), "the real Linux environment")
    def test_real_linux_default_without_a_display(self):
        if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
            self.skipTest("a real desktop session would open a browser")
        with mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError):
            self.assertFalse(open_target(URL))


class WindowsOpenTest(unittest.TestCase):
    def windows(self, startfile):
        return (
            on("win32"),
            mock.patch.object(native_open.os, "startfile", startfile, create=True),
            mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError),
            mock.patch.object(native_process.subprocess, "Popen", side_effect=AssertionError),
        )

    def run_with(self, startfile, target=URL, **kwargs):
        first, second, third, fourth = self.windows(startfile)
        with first, second, third, fourth:
            return open_target(target, **kwargs)

    def test_startfile_without_any_subprocess(self):
        seen = []
        page = "C:\\Users\\ada\\AppData\\Local\\Temp\\branespace-link\\link.html"
        self.assertTrue(self.run_with(seen.append, page))
        self.assertEqual(seen, [page])

    def test_shell_refusal_is_not_opened(self):
        def refuse(target):
            raise OSError(1155, "No application is associated")

        self.assertFalse(self.run_with(refuse))

    def test_a_hung_shell_is_bounded_and_uncertain(self):
        release = threading.Event()
        self.addCleanup(release.set)
        started = time.monotonic()
        with self.assertRaises(ProcessUnavailable) as caught:
            self.run_with(lambda target: release.wait(30), timeout=0.3)
        self.assertLess(time.monotonic() - started, 2)
        self.assertTrue(caught.exception.started)


class OtherSystemsTest(unittest.TestCase):
    def test_unknown_systems_are_unavailable(self):
        for system in ("freebsd14", "cygwin", "emscripten", "android"):
            with (
                self.subTest(system=system),
                on(system),
                mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError),
            ):
                self.assertFalse(open_target(URL))

    def test_no_webbrowser_module(self):
        source = Path(native_open.__file__).read_text()
        self.assertNotIn("import webbrowser", source)
        self.assertNotIn("shell=True", source)


class SlackPagesTest(unittest.TestCase):
    def test_both_fixed_pages_are_valid_targets_on_every_system(self):
        for system in ("darwin", "linux", "win32"):
            for page in (APPS_URL, create_app_url()):
                with self.subTest(system=system, page=page[:40]):
                    self.assertTrue(native_open._valid_target(page, system))

    def test_prefilled_address_fits_the_windows_shell_url_limit(self):
        # ShellExecute handles URLs up to INTERNET_MAX_URL_LENGTH (2,083) reliably.
        self.assertLess(len(create_app_url()), 2048)


class OpenerAvailableTest(unittest.TestCase):
    """The probe starts nothing on any OS; it only looks for the opener."""

    def quiet(self):
        return (
            mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError),
            mock.patch.object(native_process.subprocess, "Popen", side_effect=AssertionError),
        )

    def probe(self, system):
        first, second = self.quiet()
        with on(system), first, second:
            return opener_available()

    def test_macos_needs_the_executable_system_open(self):
        for exists, executable, expected in (
            (True, True, True),
            (False, True, False),
            (True, False, False),
        ):
            with (
                self.subTest(exists=exists, executable=executable),
                mock.patch.object(native_open.os.path, "isfile", return_value=exists) as isfile,
                mock.patch.object(native_open.os, "access", return_value=executable),
            ):
                self.assertIs(self.probe("darwin"), expected)
                isfile.assert_called_with("/usr/bin/open")

    def test_windows_needs_the_shell(self):
        with mock.patch.object(native_open.os, "startfile", lambda target: None, create=True):
            self.assertIs(self.probe("win32"), True)
        with mock.patch.object(native_open.os, "startfile", None, create=True):
            self.assertIs(self.probe("win32"), False)

    def test_unknown_systems_have_no_opener(self):
        for system in ("freebsd14", "cygwin", "emscripten", "android"):
            with self.subTest(system=system):
                self.assertIs(self.probe(system), False)

    @unittest.skipIf(sys.platform != "darwin", "the real macOS opener")
    def test_real_macos_has_its_opener(self):
        self.assertIs(self.probe("darwin"), True)

    @unittest.skipIf(not sys.platform.startswith("linux"), "the real Linux environment")
    def test_real_linux_without_a_display_has_no_opener(self):
        if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
            self.skipTest("a real desktop session")
        self.assertIs(self.probe("linux"), False)


@unittest.skipIf(os.name != "posix", "fake xdg-open is a POSIX script")
class LinuxOpenerAvailableTest(unittest.TestCase):
    """LinuxOpenTest's fixtures, asking only whether xdg-open could run."""

    setUp = LinuxOpenTest.setUp
    install = LinuxOpenTest.install
    session = LinuxOpenTest.session

    def probe(self, **extra):
        with (
            on("linux"),
            self.session(**extra),
            mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError),
        ):
            return opener_available()

    def test_graphical_session_with_executable_xdg_open(self):
        self.install()
        self.assertIs(self.probe(), True)
        self.assertIs(self.probe(DISPLAY="", WAYLAND_DISPLAY="wayland-0"), True)
        self.assertFalse(self.out.exists(), "the probe must not run xdg-open")

    def test_no_session_or_no_usable_xdg_open(self):
        self.assertIs(self.probe(), False)  # none installed
        script = self.install()
        self.assertIs(self.probe(DISPLAY=""), False)
        script.chmod(0o644)
        self.assertIs(self.probe(), False)
        script.chmod(0o755)
        relative = mock.patch.object(native_open.shutil, "which", return_value="bin/xdg-open")
        with relative:
            self.assertIs(self.probe(PATH="bin"), False)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
