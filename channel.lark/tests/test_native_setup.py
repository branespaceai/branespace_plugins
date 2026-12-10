"""Fixed setup guidance with injected openers; nothing real is opened."""

from __future__ import annotations

import contextlib
import json
import os
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_ACTION_CAPABILITY,
    CHANNEL_SETUP_INSPECT_CAPABILITY,
    validate_channel_setup_payload,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

from lark_channel import native_open, native_process, native_setup, provider
from lark_channel.native_process import ProcessResult, ProcessUnavailable
from lark_channel.native_setup import (
    CONSOLES,
    SETTINGS_JSON,
    NativeAccess,
    inspect_setup,
    perform_setup_action,
)
from tests.doubles import APP_ID, APP_SECRET
from tests.support import on

ROOT = Path(__file__).parents[1]
XDG_OPEN = "/usr/bin/xdg-open"
MAC_OPEN = "/usr/bin/open"
LARK_URL = "https://open.larksuite.com/app"
FEISHU_URL = "https://open.feishu.cn/app"
ACTION = "open_lark_console"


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


def check(result, identity):
    return next(item for item in result["checks"] if item["id"] == identity)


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
                    ["platform", "app", "connection", "conversation", "events"],
                )
                self.assertEqual(check(result, "platform")["state"], "ready")
                self.assertEqual(
                    [(a["id"], a["title"], a["available"]) for a in result["actions"]],
                    [
                        ("open_lark_console", "Open Lark developer console", can_open),
                        ("open_feishu_console", "Open Feishu developer console", can_open),
                    ],
                )
                text = json.dumps(result)
                self.assertNotIn(APP_SECRET, text)
                self.assertNotIn(APP_ID, text)
                self.assertIsNone(re.search(r"\bMac\b|macOS", text))
                # Core pins the reviewed action; the same computer gives the same answer.
                self.assertEqual(result, inspect(Access(can_open=can_open)))
        self.assertEqual(SETTINGS_JSON, '{"transport":"long_connection"}')

    def test_the_checks_name_the_app_scopes_connection_and_event_order(self):
        result = inspect(Access())
        app = check(result, "app")["detail"]
        for part in (
            "custom app", "Bot", "im:message.p2p_msg:readonly", "im:message:send_as_bot",
            "application:application:self_manage", "availability to yourself", "publish",
            "creator", LARK_URL, FEISHU_URL,
        ):  # fmt: skip
            self.assertIn(part, app)
        connection = check(result, "connection")["detail"]
        for part in ("System > Settings > Connections", "App ID", "App Secret", "never sees it"):
            self.assertIn(part, connection)
        self.assertIn("creator", check(result, "conversation")["detail"])
        self.assertIn("while a long connection is open", check(result, "conversation")["detail"])
        events = check(result, "events")["detail"]
        for part in ("persistent connection", "im.message.receive_v1", "new version"):
            self.assertIn(part, events)

    def test_without_an_opener_the_page_shows_the_address_to_open(self):
        manual = inspect(Access(can_open=False))
        for action, url in zip(manual["actions"], (LARK_URL, FEISHU_URL), strict=True):
            self.assertIn(url + " yourself", action["description"])
        opener = inspect(Access(can_open=True))
        self.assertIn("Nothing is sent from this computer", opener["actions"][0]["description"])

    def test_each_action_opens_only_its_fixed_console(self):
        self.assertEqual(
            CONSOLES,
            {
                "open_lark_console": ("Lark", LARK_URL),
                "open_feishu_console": ("Feishu", FEISHU_URL),
            },
        )
        for action, url in (("open_lark_console", LARK_URL), ("open_feishu_console", FEISHU_URL)):
            with self.subTest(action=action):
                access = Access()
                result = act(action, access)
                self.assertEqual((result["state"], result["reason_code"]), ("completed", "opened"))
                self.assertEqual(access.opened, [url])

    def test_no_opener_refuses_before_opening_and_names_the_address(self):
        access = Access(can_open=False)
        result = act(ACTION, access)
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "opener_unavailable"))
        self.assertIn(LARK_URL, result["message"])
        self.assertEqual(access.opened, [])

    def test_changed_setup_unknown_actions_and_failures_are_explicit(self):
        access = Access()
        self.assertEqual(act("create_app", access)["reason_code"], "unsupported_setup_action")
        self.assertEqual(
            act(ACTION, access, '{"transport":"webhook"}')["reason_code"], "setup_changed"
        )
        refused = act(ACTION, Access(opens=False))
        self.assertEqual((refused["state"], refused["reason_code"]), ("failed", "open_unavailable"))
        self.assertIn(LARK_URL, refused["message"])
        uncertain = Access(error=ProcessUnavailable("process_timeout", started=True))
        result = act(ACTION, uncertain)
        self.assertEqual(
            (result["state"], result["reason_code"]), ("outcome_unknown", "process_timeout")
        )
        self.assertIn(LARK_URL, result["message"])
        self.assertEqual(uncertain.opened, [LARK_URL])  # one attempt, never retried
        unstarted = Access(error=ProcessUnavailable("process_unavailable", started=False))
        self.assertEqual(act(ACTION, unstarted)["state"], "failed")
        self.assertEqual(access.opened, [])
        self.assertTrue(native_setup._ACTION_LOCK.acquire(blocking=False))
        try:
            self.assertEqual(act(ACTION, access)["reason_code"], "setup_busy")
        finally:
            native_setup._ACTION_LOCK.release()

    def test_runtime_sources_use_no_other_opener_or_mac_wording(self):
        for path in sorted((ROOT / "lark_channel").glob("*.py")):
            source = path.read_text()
            with self.subTest(path=path.name):
                self.assertIsNone(re.search(r"^\s*(import|from) webbrowser\b", source, re.M))
                self.assertNotIn("shell=True", source)
                self.assertNotIn("this Mac", source)

    def test_provider_inspection_on_this_computer_starts_nothing(self):
        first, second = no_processes()
        with first, second:
            result = provider.setup_inspect(SimpleNamespace(payload={"schema_version": 1}), None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertEqual(result["settings_json"], SETTINGS_JSON)
        refused = provider.setup_inspect(SimpleNamespace(payload={"schema_version": 2}), None)
        self.assertIs(type(refused), CapabilityProviderFailure)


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
        for path in sorted((ROOT / "lark_channel").glob("*.py")):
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
            result = act(ACTION, None)
        self.assertEqual(result["state"], "completed")
        [(argv, options)] = calls
        self.assertEqual(argv, (MAC_OPEN, LARK_URL))
        environment = options["environment"]
        self.assertEqual(set(environment), {"PATH", "HOME", "TMPDIR", "LANG"})
        self.assertEqual(
            (environment["PATH"], environment["LANG"]), ("/usr/bin:/bin", "en_US.UTF-8")
        )

    def test_headless_linux_is_identified_and_shows_the_address(self):
        first, second = no_processes()
        with on("linux"), desktop(), first, second:
            result = inspect(None)
            action = act(ACTION, None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertIs(result["actions"][0]["available"], False)
        self.assertIn(LARK_URL, result["actions"][0]["description"])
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
            result = act(ACTION, None)
        self.assertEqual(result["state"], "completed")
        [(argv, options)] = spawned
        self.assertEqual(argv, (XDG_OPEN, LARK_URL))
        self.assertIs(options["start_new_session"], True)
        self.assertNotIn("shell", options)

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
            result = act(ACTION, None)
        self.assertEqual(result["state"], "completed")
        self.assertEqual(seen, [LARK_URL])

    def test_windows_shell_refusal_is_reported_once(self):
        seen = []

        def refuse(target):
            seen.append(target)
            raise OSError(1155, "No application is associated")

        first, second = no_processes()
        with on("win32"), mock.patch.object(os, "startfile", refuse, create=True), first, second:
            result = act(ACTION, None)
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "open_unavailable"))
        self.assertEqual(seen, [LARK_URL])

    def test_unknown_systems_stay_identified_without_an_opener(self):
        first, second = no_processes()
        with on("freebsd14"), first, second:
            result = inspect(None)
            action = act(ACTION, None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertIs(result["actions"][0]["available"], False)
        self.assertEqual(action["reason_code"], "opener_unavailable")


if __name__ == "__main__":
    unittest.main()
