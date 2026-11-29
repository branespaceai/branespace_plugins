"""Fixed setup guidance with injected openers; nothing real is opened."""

from __future__ import annotations

import contextlib
import json
import os
import re
import unittest
from pathlib import Path
from unittest import mock

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_ACTION_CAPABILITY,
    CHANNEL_SETUP_INSPECT_CAPABILITY,
    validate_channel_setup_payload,
)

from discord_channel import native_open, native_process, native_setup
from discord_channel.native_process import ProcessResult, ProcessUnavailable
from discord_channel.native_setup import (
    PORTAL_URL,
    SETTINGS_JSON,
    NativeAccess,
    inspect_setup,
    perform_setup_action,
)
from tests.doubles import TOKEN
from tests.support import on

ROOT = Path(__file__).parents[1]
XDG_OPEN = "/usr/bin/xdg-open"
MAC_OPEN = "/usr/bin/open"


class Access:
    def __init__(self, *, can_open=True, opens=True, error=None):
        self._can_open, self._opens, self._error, self.opened = can_open, opens, error, []

    def can_open(self):
        return self._can_open

    def open(self, url):
        self.opened.append(url)
        if self._error:
            raise self._error
        return self._opens


def inspect(access):
    result = inspect_setup(access=access)
    validate_channel_setup_payload(CHANNEL_SETUP_INSPECT_CAPABILITY, result, response=True)
    return result


def act(action_id, access, settings=SETTINGS_JSON):
    result = perform_setup_action(action_id, settings, access=access)
    validate_channel_setup_payload(CHANNEL_SETUP_ACTION_CAPABILITY, result, response=True)
    return result


@contextlib.contextmanager
def mac_open(present):
    """The probe sees /usr/bin/open as ``present``; every other path is the real one."""
    real_isfile, real_access = os.path.isfile, os.access

    def isfile(path):
        return present if path == MAC_OPEN else real_isfile(path)

    def access(path, mode, **options):
        return present if path == MAC_OPEN else real_access(path, mode, **options)

    with (
        mock.patch.object(native_open.os.path, "isfile", isfile),
        mock.patch.object(native_open.os, "access", access),
    ):
        yield


def desktop(**values):
    """os.environ without any desktop session, plus ``values``."""
    environ = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    return mock.patch.dict(os.environ, {**environ, **values}, clear=True)


def no_processes():
    return (
        mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError("spawn")),
        mock.patch.object(native_process.subprocess, "Popen", side_effect=AssertionError("spawn")),
    )


class SetupTests(unittest.TestCase):
    def test_setup_is_identified_whether_or_not_a_browser_can_be_opened(self):
        for can_open in (True, False):
            with self.subTest(can_open=can_open):
                result = inspect(Access(can_open=can_open))
                self.assertIs(result["supported"], True)
                self.assertEqual(result["helper_state"], "identified")
                self.assertEqual(result["settings_json"], SETTINGS_JSON)
                self.assertEqual(
                    [c["id"] for c in result["checks"]],
                    ["platform", "application", "token", "server", "conversation"],
                )
                self.assertEqual(result["checks"][0]["title"], "This computer")
                self.assertEqual(result["checks"][0]["state"], "ready")
                [action] = result["actions"]
                self.assertEqual(
                    (action["id"], action["title"]),
                    ("open_developer_portal", "Open Developer Portal"),
                )
                self.assertIs(action["available"], can_open)
                text = json.dumps(result)
                self.assertNotIn(TOKEN, text)
                self.assertIsNone(re.search(r"\bMac\b|macOS", text))
                # Core pins the reviewed action; the same computer gives the same answer.
                self.assertEqual(result, inspect(Access(can_open=can_open)))
        self.assertEqual(SETTINGS_JSON, '{"transport":"gateway"}')

    def test_without_an_opener_the_page_shows_the_address_to_open(self):
        manual = inspect(Access(can_open=False))
        [action] = manual["actions"]
        self.assertIn(PORTAL_URL + " yourself", action["description"])
        self.assertIn("Reset Token", action["description"])
        self.assertIn(PORTAL_URL, manual["checks"][1]["detail"])
        self.assertNotIn("Use Open Developer Portal", manual["checks"][1]["detail"])
        opener = inspect(Access(can_open=True))
        self.assertIn("Use Open Developer Portal", opener["checks"][1]["detail"])
        self.assertIn("Public Bot", opener["actions"][0]["description"])
        self.assertIn("Nothing is sent from this computer", opener["actions"][0]["description"])

    def test_the_guidance_states_what_pairing_and_discord_require(self):
        checks = {c["id"]: c["detail"] for c in inspect(Access())["checks"]}
        self.assertIn("share a server", checks["server"])
        self.assertIn("application's owner", checks["conversation"])
        self.assertIn("No privileged intent", checks["application"])
        self.assertIn("pass through Discord's servers", inspect(Access())["message"])

    def test_the_action_opens_only_the_developer_portal(self):
        access = Access()
        result = act("open_developer_portal", access)
        self.assertEqual((result["state"], result["reason_code"]), ("completed", "opened"))
        self.assertEqual(access.opened, [PORTAL_URL])
        self.assertEqual(PORTAL_URL, "https://discord.com/developers/applications")

    def test_no_opener_refuses_before_opening_and_names_the_address(self):
        access = Access(can_open=False)
        result = act("open_developer_portal", access)
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "opener_unavailable"))
        self.assertIn(PORTAL_URL, result["message"])
        self.assertEqual(access.opened, [])

    def test_changed_setup_unknown_actions_and_failures_are_explicit(self):
        access = Access()
        self.assertEqual(act("reset_token", access)["reason_code"], "unsupported_setup_action")
        self.assertEqual(
            act("open_developer_portal", access, '{"transport":"webhook"}')["reason_code"],
            "setup_changed",
        )
        refused = act("open_developer_portal", Access(opens=False))
        self.assertEqual((refused["state"], refused["reason_code"]), ("failed", "open_unavailable"))
        self.assertIn(PORTAL_URL, refused["message"])
        uncertain = Access(error=ProcessUnavailable("process_timeout", started=True))
        result = act("open_developer_portal", uncertain)
        self.assertEqual(
            (result["state"], result["reason_code"]), ("outcome_unknown", "process_timeout")
        )
        self.assertIn(PORTAL_URL, result["message"])
        self.assertEqual(uncertain.opened, [PORTAL_URL])  # one attempt, never retried
        unstarted = Access(error=ProcessUnavailable("process_unavailable", started=False))
        self.assertEqual(act("open_developer_portal", unstarted)["state"], "failed")
        self.assertEqual(access.opened, [])
        self.assertTrue(native_setup._ACTION_LOCK.acquire(blocking=False))
        try:
            self.assertEqual(act("open_developer_portal", access)["reason_code"], "setup_busy")
        finally:
            native_setup._ACTION_LOCK.release()

    def test_runtime_sources_use_no_other_opener_or_mac_wording(self):
        for path in sorted((ROOT / "discord_channel").glob("*.py")):
            source = path.read_text()
            with self.subTest(path=path.name):
                self.assertIsNone(re.search(r"^\s*(import|from) webbrowser\b", source, re.M))
                self.assertNotIn("shell=True", source)
                self.assertNotIn("this Mac", source)


class OpenerProbeTests(unittest.TestCase):
    """NativeAccess.can_open per OS; probing never starts a process."""

    def probe(self, system, **environ):
        first, second = no_processes()
        with on(system), desktop(**environ), first, second:
            return NativeAccess().can_open()

    def test_the_probe_is_the_openers_public_one(self):
        for answer in (True, False):
            with (
                self.subTest(answer=answer),
                mock.patch.object(native_setup, "opener_available", return_value=answer) as probe,
            ):
                self.assertIs(NativeAccess().can_open(), answer)
                probe.assert_called_once_with()
        # No caller re-derives the opener from native_open's private helpers.
        private = sorted(n for n in vars(native_open) if n.startswith("_") and n[1] != "_")
        self.assertIn("_xdg_open", private)
        for path in sorted((ROOT / "discord_channel").glob("*.py")):
            if path.name in ("native_open.py", "native_process.py"):
                continue
            source = path.read_text()
            for name in private:
                with self.subTest(path=path.name, name=name):
                    self.assertIsNone(re.search(rf"\b{name}\b", source))

    def test_macos_needs_its_system_open(self):
        with mac_open(True):
            self.assertIs(self.probe("darwin"), True)
        with mac_open(False):
            self.assertIs(self.probe("darwin"), False)

    def test_linux_needs_a_desktop_session_and_xdg_open(self):
        with mock.patch.object(native_open, "_xdg_open", return_value=XDG_OPEN) as found:
            self.assertIs(self.probe("linux", DISPLAY=":0"), True)
            self.assertIs(self.probe("linux", WAYLAND_DISPLAY="wayland-0"), True)
            self.assertIs(self.probe("linux"), False)
            self.assertIs(self.probe("linux", DISPLAY="", WAYLAND_DISPLAY=""), False)
        # Without a desktop session xdg-open is not even looked up.
        self.assertEqual(found.call_count, 2)
        with mock.patch.object(native_open, "_xdg_open", return_value=None):
            self.assertIs(self.probe("linux", DISPLAY=":0"), False)

    def test_linux_probe_uses_the_openers_own_xdg_open_lookup(self):
        # Only xdg-open counts; Debian's /usr/bin/open (openvt) is never considered.
        with mock.patch.object(native_open.shutil, "which", return_value=None) as which:
            self.assertIs(self.probe("linux", DISPLAY=":0"), False)
        which.assert_called_once_with("xdg-open")

    def test_windows_needs_the_shell_launcher(self):
        with mock.patch.object(os, "startfile", lambda target: None, create=True):
            self.assertIs(self.probe("win32"), True)
        with mock.patch.object(os, "startfile", None, create=True):
            self.assertIs(self.probe("win32"), False)

    def test_other_systems_have_no_opener(self):
        for system in ("freebsd14", "cygwin", "emscripten", "android"):
            with self.subTest(system=system):
                self.assertIs(self.probe(system, DISPLAY=":0"), False)


class PlatformSetupTests(unittest.TestCase):
    """The real NativeAccess on each OS branch, with every launch intercepted."""

    def test_macos_opens_with_absolute_open_through_the_bounded_runner(self):
        calls = []

        def runner(argv, **options):
            calls.append((argv, options))
            return ProcessResult(0, b"")

        with on("darwin"), mac_open(True), mock.patch.object(native_open, "run_bounded", runner):
            self.assertIs(inspect(None)["actions"][0]["available"], True)
            result = act("open_developer_portal", None)
        self.assertEqual(result["state"], "completed")
        [(argv, options)] = calls
        self.assertEqual(argv, (MAC_OPEN, PORTAL_URL))
        environment = options["environment"]
        self.assertEqual(set(environment), {"PATH", "HOME", "TMPDIR", "LANG"})
        # The simulated macOS, not the host, shapes the runner's environment.
        self.assertEqual(
            (environment["PATH"], environment["LANG"]), ("/usr/bin:/bin", "en_US.UTF-8")
        )

    def test_macos_without_its_system_open_shows_the_address(self):
        first, second = no_processes()
        runner = mock.patch.object(native_open, "run_bounded", side_effect=AssertionError("run"))
        with on("darwin"), mac_open(False), runner, first, second:
            result = inspect(None)
            action = act("open_developer_portal", None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertIs(result["actions"][0]["available"], False)
        self.assertIn(PORTAL_URL, result["actions"][0]["description"])
        self.assertEqual(action["reason_code"], "opener_unavailable")

    def test_headless_linux_is_identified_and_shows_the_address(self):
        first, second = no_processes()
        with on("linux"), desktop(), first, second:
            result = inspect(None)
            action = act("open_developer_portal", None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertIs(result["actions"][0]["available"], False)
        self.assertIn(PORTAL_URL, result["actions"][0]["description"])
        self.assertEqual(action["reason_code"], "opener_unavailable")

    def test_linux_desktop_opens_with_detached_xdg_open(self):
        spawned = []

        class Opened:
            def wait(self, timeout):
                return 0

        def popen(argv, **options):
            spawned.append((argv, options))
            return Opened()

        with (
            on("linux"),
            desktop(DISPLAY=":0"),
            mock.patch.object(native_open, "_xdg_open", return_value=XDG_OPEN),
            mock.patch.object(native_open.subprocess, "Popen", popen),
        ):
            self.assertIs(inspect(None)["actions"][0]["available"], True)
            result = act("open_developer_portal", None)
        self.assertEqual(result["state"], "completed")
        [(argv, options)] = spawned
        self.assertEqual(argv, (XDG_OPEN, PORTAL_URL))
        self.assertIs(options["start_new_session"], True)
        self.assertNotIn("shell", options)
        self.assertEqual(options["env"]["DISPLAY"], ":0")

    def test_windows_opens_through_the_shell_without_a_subprocess(self):
        seen = []
        first, second = no_processes()
        with (
            on("win32"),
            mock.patch.object(os, "startfile", seen.append, create=True),
            first,
            second,
        ):
            self.assertIs(inspect(None)["actions"][0]["available"], True)
            result = act("open_developer_portal", None)
        self.assertEqual(result["state"], "completed")
        self.assertEqual(seen, [PORTAL_URL])

    def test_windows_shell_refusal_is_reported_once(self):
        seen = []

        def refuse(target):
            seen.append(target)
            raise OSError(1155, "No application is associated")

        first, second = no_processes()
        with on("win32"), mock.patch.object(os, "startfile", refuse, create=True), first, second:
            result = act("open_developer_portal", None)
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "open_unavailable"))
        self.assertEqual(seen, [PORTAL_URL])

    def test_unknown_systems_stay_identified_without_an_opener(self):
        first, second = no_processes()
        with on("freebsd14"), first, second:
            result = inspect(None)
            action = act("open_developer_portal", None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertIs(result["actions"][0]["available"], False)
        self.assertEqual(action["reason_code"], "opener_unavailable")


if __name__ == "__main__":
    unittest.main()
