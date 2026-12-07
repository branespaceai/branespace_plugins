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

from tests.doubles import API_KEY, EMAIL
from tests.support import on
from zulip_channel import native_open, native_process, native_setup, provider
from zulip_channel.native_process import ProcessResult, ProcessUnavailable
from zulip_channel.native_setup import (
    GUIDE_URL,
    SETTINGS_JSON,
    NativeAccess,
    inspect_setup,
    perform_setup_action,
)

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
                    ["platform", "server", "bot", "connection", "conversation"],
                )
                self.assertEqual(check(result, "platform")["state"], "ready")
                [action] = result["actions"]
                self.assertEqual((action["id"], action["title"]), ("open_bot_guide", "Open bot guide"))
                self.assertIs(action["available"], can_open)
                text = json.dumps(result)
                self.assertNotIn(API_KEY, text)
                self.assertNotIn(EMAIL, text)
                self.assertIsNone(re.search(r"\bMac\b|macOS", text))
                # Core pins the reviewed action; the same computer gives the same answer.
                self.assertEqual(result, inspect(Access(can_open=can_open)))
        self.assertEqual(SETTINGS_JSON, '{"transport":"event_queue"}')

    def test_the_checks_name_the_version_bot_type_owner_and_controls(self):
        result = inspect(Access())
        server = check(result, "server")["detail"]
        for part in ("HTTPS", "zulipchat.com", "Zulip 7.0"):
            self.assertIn(part, server)
        bot = check(result, "bot")["detail"]
        for part in ("Personal settings > Bots", "Generic bot", "owner", "API key", "email"):
            self.assertIn(part, bot)
        connection = check(result, "connection")["detail"]
        for part in ("System > Settings > Connections", "email", "API key", "never sees it"):
            self.assertIn(part, connection)
        conversation = check(result, "conversation")["detail"]
        self.assertIn("owner", conversation)
        for control in ("/status", "/cancel", "/new", "/approve", "/deny"):
            self.assertIn(control, conversation)
        self.assertNotIn('" /', json.dumps(result))  # No leading-space workaround in Zulip.

    def test_without_an_opener_the_page_shows_the_address_to_open(self):
        manual = inspect(Access(can_open=False))
        [action] = manual["actions"]
        self.assertIn(GUIDE_URL + " yourself", action["description"])
        self.assertIn(GUIDE_URL, check(manual, "bot")["detail"])
        self.assertNotIn("Open bot guide", check(manual, "bot")["detail"])
        opener = inspect(Access(can_open=True))
        self.assertIn("Open bot guide shows", check(opener, "bot")["detail"])
        self.assertIn("Nothing is sent from this computer", opener["actions"][0]["description"])

    def test_the_action_opens_only_the_fixed_guide(self):
        access = Access()
        result = act("open_bot_guide", access)
        self.assertEqual((result["state"], result["reason_code"]), ("completed", "opened"))
        self.assertEqual(access.opened, [GUIDE_URL])
        self.assertEqual(GUIDE_URL, "https://zulip.com/help/add-a-bot-or-integration")

    def test_no_opener_refuses_before_opening_and_names_the_address(self):
        access = Access(can_open=False)
        result = act("open_bot_guide", access)
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "opener_unavailable"))
        self.assertIn(GUIDE_URL, result["message"])
        self.assertEqual(access.opened, [])

    def test_changed_setup_unknown_actions_and_failures_are_explicit(self):
        access = Access()
        self.assertEqual(act("create_bot", access)["reason_code"], "unsupported_setup_action")
        self.assertEqual(
            act("open_bot_guide", access, '{"transport":"webhook"}')["reason_code"], "setup_changed"
        )
        refused = act("open_bot_guide", Access(opens=False))
        self.assertEqual((refused["state"], refused["reason_code"]), ("failed", "open_unavailable"))
        self.assertIn(GUIDE_URL, refused["message"])
        uncertain = Access(error=ProcessUnavailable("process_timeout", started=True))
        result = act("open_bot_guide", uncertain)
        self.assertEqual(
            (result["state"], result["reason_code"]), ("outcome_unknown", "process_timeout")
        )
        self.assertIn(GUIDE_URL, result["message"])
        self.assertEqual(uncertain.opened, [GUIDE_URL])  # one attempt, never retried
        unstarted = Access(error=ProcessUnavailable("process_unavailable", started=False))
        self.assertEqual(act("open_bot_guide", unstarted)["state"], "failed")
        self.assertEqual(access.opened, [])
        self.assertTrue(native_setup._ACTION_LOCK.acquire(blocking=False))
        try:
            self.assertEqual(act("open_bot_guide", access)["reason_code"], "setup_busy")
        finally:
            native_setup._ACTION_LOCK.release()

    def test_runtime_sources_use_no_other_opener_or_mac_wording(self):
        for path in sorted((ROOT / "zulip_channel").glob("*.py")):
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
        for path in sorted((ROOT / "zulip_channel").glob("*.py")):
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
            result = act("open_bot_guide", None)
        self.assertEqual(result["state"], "completed")
        [(argv, options)] = calls
        self.assertEqual(argv, (MAC_OPEN, GUIDE_URL))
        environment = options["environment"]
        self.assertEqual(set(environment), {"PATH", "HOME", "TMPDIR", "LANG"})
        self.assertEqual(
            (environment["PATH"], environment["LANG"]), ("/usr/bin:/bin", "en_US.UTF-8")
        )

    def test_headless_linux_is_identified_and_shows_the_address(self):
        first, second = no_processes()
        with on("linux"), desktop(), first, second:
            result = inspect(None)
            action = act("open_bot_guide", None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertIs(result["actions"][0]["available"], False)
        self.assertIn(GUIDE_URL, result["actions"][0]["description"])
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
            result = act("open_bot_guide", None)
        self.assertEqual(result["state"], "completed")
        [(argv, options)] = spawned
        self.assertEqual(argv, (XDG_OPEN, GUIDE_URL))
        self.assertIs(options["start_new_session"], True)
        self.assertNotIn("shell", options)

    def test_windows_opens_through_the_shell_without_a_subprocess(self):
        seen = []
        first, second = no_processes()
        with on("win32"), mock.patch.object(os, "startfile", seen.append, create=True), first, second:
            self.assertIs(inspect(None)["actions"][0]["available"], True)
            result = act("open_bot_guide", None)
        self.assertEqual(result["state"], "completed")
        self.assertEqual(seen, [GUIDE_URL])

    def test_windows_shell_refusal_is_reported_once(self):
        seen = []

        def refuse(target):
            seen.append(target)
            raise OSError(1155, "No application is associated")

        first, second = no_processes()
        with on("win32"), mock.patch.object(os, "startfile", refuse, create=True), first, second:
            result = act("open_bot_guide", None)
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "open_unavailable"))
        self.assertEqual(seen, [GUIDE_URL])

    def test_unknown_systems_stay_identified_without_an_opener(self):
        first, second = no_processes()
        with on("freebsd14"), first, second:
            result = inspect(None)
            action = act("open_bot_guide", None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertIs(result["actions"][0]["available"], False)
        self.assertEqual(action["reason_code"], "opener_unavailable")


if __name__ == "__main__":
    unittest.main()
