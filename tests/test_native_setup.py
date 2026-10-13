"""Fixed setup guidance with an injected system and browser opener; nothing is opened."""

from __future__ import annotations

import contextlib
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_ACTION_CAPABILITY,
    CHANNEL_SETUP_INSPECT_CAPABILITY,
    validate_channel_setup_payload,
)

from teams_channel import native_open, native_setup, provider
from teams_channel.native_process import ProcessResult, ProcessUnavailable
from teams_channel.native_setup import (
    DEV_TUNNEL_DOCS_URL,
    DEVELOPER_PORTAL_URL,
    SETTINGS_JSON,
    NativeAccess,
    inspect_setup,
    perform_setup_action,
)
from tests.doubles import SECRET

SYSTEMS = ("darwin", "linux", "win32", "freebsd14")
INSTALLERS = {
    "darwin": "brew install --cask devtunnel",
    "win32": "winget install Microsoft.devtunnel",
    "linux": "curl -sL https://aka.ms/DevTunnelCliInstall | bash",
}
NO_DESKTOP = {"DISPLAY": "", "WAYLAND_DISPLAY": ""}


class Access(NativeAccess):
    """An injected system and opener probe; the opener only records."""

    def __init__(self, *, system="darwin", can_open=True, opens=True, error=None):
        self._system, self._can_open = system, can_open
        self._opens, self._error, self.opened = opens, error, []

    def system(self):
        return self._system

    def can_open(self):
        return self._can_open

    def open(self, url):
        self.opened.append(url)
        if self._error:
            raise self._error
        return self._opens


def inspect(system, *, can_open=True):
    result = inspect_setup(access=Access(system=system, can_open=can_open))
    validate_channel_setup_payload(CHANNEL_SETUP_INSPECT_CAPABILITY, result, response=True)
    return result


def act(action_id, access, settings=SETTINGS_JSON):
    result = perform_setup_action(action_id, settings, access=access)
    validate_channel_setup_payload(CHANNEL_SETUP_ACTION_CAPABILITY, result, response=True)
    return result


def on(system):
    return mock.patch.object(native_open, "_system", return_value=system)


class InspectionTests(unittest.TestCase):
    def test_setup_is_identified_on_every_system_and_never_names_a_secret(self):
        for system in SYSTEMS:
            for can_open in (True, False):
                with self.subTest(system=system, can_open=can_open):
                    result = inspect(system, can_open=can_open)
                    self.assertIs(result["supported"], True)
                    self.assertEqual(result["helper_state"], "identified")
                    self.assertEqual(result["settings_json"], SETTINGS_JSON)
                    self.assertEqual(
                        [c["id"] for c in result["checks"]],
                        ["platform", "bot", "tunnel", "connection", "conversation"],
                    )
                    self.assertEqual(result["checks"][0]["title"], "This computer")
                    self.assertEqual(result["checks"][0]["state"], "ready")
                    self.assertNotIn(SECRET, json.dumps(result))
        self.assertEqual(SETTINGS_JSON, '{"transport":"bot_framework"}')

    def test_only_the_browser_action_depends_on_the_opener_probe(self):
        for system in SYSTEMS:
            for can_open in (True, False):
                with self.subTest(system=system, can_open=can_open):
                    result = inspect(system, can_open=can_open)
                    [action] = result["actions"]
                    self.assertEqual(action["id"], "open_developer_portal")
                    self.assertIs(action["available"], can_open)
                    # The address is always shown, so setup continues without the opener.
                    self.assertIn(DEVELOPER_PORTAL_URL, action["description"])
                    self.assertIn(DEVELOPER_PORTAL_URL, result["checks"][1]["detail"])
                    platform = result["checks"][0]["detail"]
                    self.assertEqual(DEVELOPER_PORTAL_URL in platform, not can_open)
                    self.assertEqual(
                        "graphical desktop session" in platform,
                        not can_open and system == "linux",
                    )
            # Everything else is the same whether or not an opener exists.
            with_opener, without = inspect(system), inspect(system, can_open=False)
            without["actions"][0]["available"] = True
            without["checks"][0]["detail"] = with_opener["checks"][0]["detail"]
            self.assertEqual(without, with_opener)

    def test_the_tunnel_hint_names_this_systems_installer_only(self):
        for system in SYSTEMS:
            with self.subTest(system=system):
                tunnel = inspect(system)["checks"][2]["detail"]
                for other, command in INSTALLERS.items():
                    self.assertEqual(command in tunnel, other == system)
                self.assertEqual(DEV_TUNNEL_DOCS_URL in tunnel, system not in INSTALLERS)
                for command in (
                    "devtunnel user login",
                    "devtunnel create -a",
                    "devtunnel port create -p 3978",
                    "devtunnel host",
                    "in a terminal",
                ):
                    self.assertIn(command, tunnel)

    def test_wording_names_macos_only_where_it_is_macos_specific(self):
        for system in SYSTEMS:
            for can_open in (True, False):
                with self.subTest(system=system, can_open=can_open):
                    text = json.dumps(inspect(system, can_open=can_open), ensure_ascii=False)
                    self.assertNotIn("Terminal", text)
                    self.assertNotIn("this Mac", text)
                    self.assertEqual(text.count("macOS"), 1 if system == "darwin" else 0)
                    self.assertNotRegex(text, r"\bMac\b")
        self.assertIn("on macOS: brew install --cask devtunnel", json.dumps(inspect("darwin")))

    def test_the_real_gate_is_the_shared_opener_probe(self):
        self.assertEqual(NativeAccess().system(), sys.platform)
        self.assertIs(NativeAccess().can_open(), native_open.opener_available())
        for probe in (True, False):
            with (
                self.subTest(probe=probe),
                mock.patch.object(native_setup, "opener_available", return_value=probe),
            ):
                self.assertIs(NativeAccess().can_open(), probe)
                # Registered setup inspection on this host is identified either way.
                result = provider.setup_inspect(
                    SimpleNamespace(payload={"schema_version": 1}), None
                )
                self.assertEqual(
                    (result["supported"], result["helper_state"]), (True, "identified")
                )
                self.assertIs(result["actions"][0]["available"], probe)


class ActionTests(unittest.TestCase):
    def test_the_action_opens_only_the_developer_portal(self):
        for system in ("darwin", "linux", "win32"):
            with self.subTest(system=system):
                access = Access(system=system)
                result = act("open_developer_portal", access)
                self.assertEqual((result["state"], result["reason_code"]), ("completed", "opened"))
                self.assertEqual(access.opened, [DEVELOPER_PORTAL_URL])
        self.assertEqual(DEVELOPER_PORTAL_URL, "https://dev.teams.microsoft.com/bots")

    def test_without_an_opener_nothing_starts_and_the_address_is_shown(self):
        for system in SYSTEMS:
            with self.subTest(system=system):
                access = Access(system=system, can_open=False)
                result = act("open_developer_portal", access)
                self.assertEqual(
                    (result["state"], result["reason_code"]), ("failed", "opener_unavailable")
                )
                self.assertIn(DEVELOPER_PORTAL_URL, result["message"])
                self.assertEqual(
                    "graphical desktop session" in result["message"], system == "linux"
                )
                self.assertNotIn("macOS", result["message"])
                self.assertEqual(access.opened, [])

    def test_changed_setup_unknown_actions_and_failures_are_explicit(self):
        access = Access()
        self.assertEqual(act("start_tunnel", access)["reason_code"], "unsupported_setup_action")
        self.assertEqual(
            act("open_developer_portal", access, '{"transport":"webhook"}')["reason_code"],
            "setup_changed",
        )
        closed = act("open_developer_portal", Access(opens=False))
        self.assertEqual(closed["reason_code"], "open_unavailable")
        self.assertIn(DEVELOPER_PORTAL_URL, closed["message"])
        uncertain = Access(error=ProcessUnavailable("process_timeout", started=True))
        result = act("open_developer_portal", uncertain)
        self.assertEqual(
            (result["state"], result["reason_code"]), ("outcome_unknown", "process_timeout")
        )
        self.assertIn(DEVELOPER_PORTAL_URL, result["message"])
        self.assertEqual(uncertain.opened, [DEVELOPER_PORTAL_URL])  # never retried
        never = Access(error=ProcessUnavailable("process_unavailable", started=False))
        self.assertEqual(act("open_developer_portal", never)["state"], "failed")
        self.assertTrue(native_setup._ACTION_LOCK.acquire(blocking=False))
        try:
            self.assertEqual(act("open_developer_portal", access)["reason_code"], "setup_busy")
        finally:
            native_setup._ACTION_LOCK.release()
        self.assertEqual(access.opened, [])

    def test_linux_without_a_desktop_explains_why_nothing_opened(self):
        result = act("open_developer_portal", Access(system="linux", opens=False))
        self.assertIn("graphical desktop session", result["message"])
        other = act("open_developer_portal", Access(system="win32", opens=False))
        self.assertNotIn("graphical", other["message"])


class Linux(NativeAccess):
    def system(self):
        return "linux"


@contextlib.contextmanager
def linux(environ, xdg_open="/usr/bin/xdg-open"):
    """Linux with these desktop variables, through the real probe and opener; nothing starts."""
    with (
        on("linux"),
        mock.patch.dict(os.environ, environ),
        mock.patch.object(native_open, "_xdg_open", return_value=xdg_open),
        mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError("started")),
    ):
        yield Linux()


class OpenerTests(unittest.TestCase):
    """NativeAccess through the shipped native_open, one OS branch at a time."""

    def test_macos_uses_absolute_open_with_a_closed_environment(self):
        calls = []

        def runner(argv, **options):
            calls.append((argv, options))
            return ProcessResult(0, b"")

        with on("darwin"), mock.patch.object(native_open, "run_bounded", runner):
            self.assertTrue(NativeAccess().open(DEVELOPER_PORTAL_URL))
        [(argv, options)] = calls
        self.assertEqual(argv, ("/usr/bin/open", DEVELOPER_PORTAL_URL))
        self.assertEqual(set(options["environment"]), {"PATH", "HOME", "TMPDIR", "LANG"})

    def test_windows_hands_the_address_to_the_shell_without_a_subprocess(self):
        seen = []
        with (
            on("win32"),
            mock.patch.object(native_open.os, "startfile", seen.append, create=True),
            mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError),
            mock.patch.object(native_open, "run_bounded", side_effect=AssertionError),
        ):
            self.assertTrue(NativeAccess().can_open())
            self.assertTrue(NativeAccess().open(DEVELOPER_PORTAL_URL))
        self.assertEqual(seen, [DEVELOPER_PORTAL_URL])

    def test_linux_without_a_graphical_session_offers_only_the_address(self):
        with linux(NO_DESKTOP) as access:
            self.assertFalse(access.can_open())
            self.assertFalse(access.open(DEVELOPER_PORTAL_URL))
            result = inspect_setup(access=access)
            refused = act("open_developer_portal", access)
        self.assertIs(result["actions"][0]["available"], False)
        self.assertIn(DEVELOPER_PORTAL_URL, result["checks"][0]["detail"])
        self.assertIn("graphical desktop session", result["checks"][0]["detail"])
        self.assertEqual(
            (refused["state"], refused["reason_code"]), ("failed", "opener_unavailable")
        )
        self.assertIn(DEVELOPER_PORTAL_URL, refused["message"])

    def test_linux_desktop_needs_xdg_open_and_probing_starts_nothing(self):
        with linux({"DISPLAY": ":0"}, xdg_open=None) as access:
            self.assertIs(inspect_setup(access=access)["actions"][0]["available"], False)
            self.assertEqual(
                act("open_developer_portal", access)["reason_code"], "opener_unavailable"
            )
        with linux({"DISPLAY": ":0"}) as access:
            result = inspect_setup(access=access)
        self.assertIs(result["actions"][0]["available"], True)
        self.assertNotIn(DEVELOPER_PORTAL_URL, result["checks"][0]["detail"])

    def test_other_systems_have_no_opener(self):
        with (
            on("freebsd14"),
            mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError),
        ):
            self.assertFalse(NativeAccess().can_open())
            self.assertIs(inspect_setup()["actions"][0]["available"], False)

    def test_setup_uses_only_the_public_opener_and_no_browser_module_or_shell(self):
        setup = Path(native_setup.__file__).read_text(encoding="utf-8")
        for private in ("_xdg_open", "_graphical_session", "native_open._", "startfile", "DISPLAY"):
            self.assertNotIn(private, setup)
        for module in (native_setup, native_open):
            source = Path(module.__file__).read_text(encoding="utf-8")
            self.assertNotIn("import webbrowser", source)
            self.assertNotIn("shell=True", source)


if __name__ == "__main__":
    unittest.main()
