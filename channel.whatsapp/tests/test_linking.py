"""QR linking and unlinking against the helper double, and the per-OS page opener.

No browser or WhatsApp: real launches use a fake xdg-open or a missing file only.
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

from tests.doubles import PY, command, environment, kill_quietly, read_pid, wait_dead
from tests.fake_helper import ACCOUNT, LID
from whatsapp_channel import linking, native_open, native_process
from whatsapp_channel.linking import (
    LINK_NOTIFICATIONS,
    LOGOUT_NOTIFICATIONS,
    LinkPage,
    qr_document,
    run_link,
    run_logout,
)
from whatsapp_channel.native_open import open_target, opener_available
from whatsapp_channel.native_process import ProcessResult, ProcessUnavailable
from whatsapp_channel.rpc import RpcClient


class Opener:
    def __init__(self, result=True):
        self.calls, self.result, self.documents = [], result, []

    def __call__(self, path):
        self.calls.append(path)
        self.documents.append(Path(path).read_text())
        return self.result


class LinkTests(unittest.TestCase):
    def setUp(self):
        self._temporary = tempfile.TemporaryDirectory()
        self.device = Path(self._temporary.name)

    def tearDown(self):
        self._temporary.cleanup()

    def link(self, scenario, *, opener=None, seconds=10, final=True):
        opener = opener or Opener()
        client = RpcClient(
            command("link", self.device),
            cwd="/",
            env=environment(scenario),
            notifications=LINK_NOTIFICATIONS,
        )
        page = LinkPage(opener)
        try:
            client.open()
            outcome = run_link(client, page, seconds=seconds)
            return outcome, page.path.read_text() if final else None, opener
        finally:
            client.close()
            page.close()
            self.assertFalse(page.path.parent.exists())

    def test_scan_links_the_exact_account_and_opens_one_private_page(self):
        outcome, final, opener = self.link({"link": "ok"})
        self.assertEqual(outcome["state"], "completed")
        self.assertEqual((outcome["account"], outcome["lid"]), (ACCOUNT, LID))
        self.assertIn("+420700000001", outcome["message"])
        self.assertEqual(len(opener.calls), 1)
        self.assertIn("data:image/png;base64,", opener.documents[0])
        self.assertNotIn("refresh", final)
        self.assertIn("WhatsApp linked", final)
        self.assertTrue((self.device / "creds.json").exists())

    def test_page_is_script_free_and_escapes_every_value(self):
        document = qr_document('data:image/png;base64,AAAA"><script>x</script>')
        self.assertNotIn("<script>", document)
        self.assertIn("&quot;&gt;&lt;script&gt;", document)
        self.assertIn("default-src 'none'; img-src data:", document)
        self.assertIn('http-equiv="refresh"', document)

    def test_expired_or_unscanned_code_is_a_definite_failure(self):
        for scenario, code in (
            ({"link": "expire"}, "qr_expired"),
            ({"link": "bad_qr"}, "invalid_qr"),
        ):
            with self.subTest(scenario=scenario):
                outcome, _, _ = self.link(scenario)
                self.assertEqual((outcome["state"], outcome["reason_code"]), ("failed", code))

    def test_failure_after_the_scan_stays_uncertain(self):
        outcome, final, _ = self.link({"link": "drop_after_scan"})
        self.assertEqual(outcome["state"], "outcome_unknown")
        self.assertIn("Linked devices", outcome["message"])
        self.assertIn("Linking did not finish", final)

    def test_unopenable_page_links_nothing(self):
        outcome, _, _ = self.link({"link": "ok"}, opener=Opener(result=False))
        self.assertEqual(
            (outcome["state"], outcome["reason_code"]), ("failed", "link_page_unavailable")
        )
        self.assertIn("desktop session", outcome["message"])
        self.assertNotIn("Mac", outcome["message"])

    def test_an_unwritable_first_page_is_never_opened(self):
        opener = Opener()
        with mock.patch.object(linking, "open_private_file", side_effect=PermissionError):
            outcome, _, _ = self.link({"link": "ok"}, opener=opener, final=False)
        self.assertEqual(
            (outcome["state"], outcome["reason_code"]), ("failed", "link_page_unavailable")
        )
        self.assertEqual(opener.calls, [])

    def test_a_page_held_open_after_the_scan_keeps_the_outcome_uncertain(self):
        # Windows refuses os.replace while a browser or scanner holds the page open.
        real_replace, calls = os.replace, []

        def replace(source, target):
            calls.append(target)
            if len(calls) > 1:
                raise PermissionError(13, "sharing violation")
            real_replace(source, target)

        with mock.patch.object(linking.os, "replace", replace):
            outcome, final, _ = self.link({"link": "drop_after_scan"})
        self.assertEqual(outcome["state"], "outcome_unknown")
        self.assertGreater(len(calls), 1)
        self.assertIn("data:image/png;base64,", final)  # stale, not rewritten

    def test_deadline_is_bounded(self):
        client = RpcClient(
            command("session", self.device),
            cwd="/",
            env=environment({"never_live": True}),
            notifications=LINK_NOTIFICATIONS | frozenset({"state"}),
        )
        page = LinkPage(Opener())
        try:
            client.open()
            outcome = run_link(client, page, seconds=0.5)
        finally:
            client.close()
            page.close()
        self.assertEqual((outcome["state"], outcome["reason_code"]), ("failed", "link_timeout"))


class LogoutTests(unittest.TestCase):
    def test_only_confirmed_removal_is_true(self):
        for scenario, expected in (({"logout": "ok"}, True), ({"logout": "lost"}, None)):
            with self.subTest(scenario=scenario):
                client = RpcClient(
                    command("logout", "/unused"),
                    cwd="/",
                    env=environment(scenario),
                    notifications=LOGOUT_NOTIFICATIONS,
                )
                try:
                    client.open()
                    self.assertIs(run_logout(client, seconds=5), expected)
                finally:
                    client.close()


URL = "https://t.me/BotFather"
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


class OpenerAvailableTest(unittest.TestCase):
    """The probe starts nothing and mirrors each system's opener."""

    def probe(self, system, **patches):
        with (
            mock.patch.object(native_open, "_system", return_value=system),
            mock.patch.object(
                native_process.subprocess, "Popen", side_effect=AssertionError("started")
            ),
        ):
            with mock.patch.dict(
                os.environ, patches.get("environ", {}), clear="environ" in patches
            ):
                return opener_available()

    def test_linux_needs_a_display_and_an_absolute_xdg_open(self):
        with mock.patch.object(native_open, "_xdg_open", return_value="/usr/bin/xdg-open"):
            self.assertTrue(self.probe("linux", environ={"DISPLAY": ":0"}))
            self.assertTrue(self.probe("linux", environ={"WAYLAND_DISPLAY": "wayland-0"}))
            self.assertFalse(self.probe("linux", environ={}))
        with mock.patch.object(native_open, "_xdg_open", return_value=None):
            self.assertFalse(self.probe("linux", environ={"DISPLAY": ":0"}))

    def test_windows_needs_os_startfile(self):
        with mock.patch.object(native_open.os, "startfile", create=True, new=lambda *_: None):
            self.assertTrue(self.probe("win32"))
        with mock.patch.object(native_open.os, "startfile", create=True, new=None):
            self.assertFalse(self.probe("win32"))

    def test_macos_needs_the_system_open_and_other_systems_have_none(self):
        with (
            mock.patch.object(native_open.os.path, "isfile", return_value=True),
            mock.patch.object(native_open.os, "access", return_value=True),
        ):
            self.assertTrue(self.probe("darwin"))
        with mock.patch.object(native_open.os.path, "isfile", return_value=False):
            self.assertFalse(self.probe("darwin"))
        self.assertFalse(self.probe("freebsd14"))


if __name__ == "__main__":
    unittest.main()
