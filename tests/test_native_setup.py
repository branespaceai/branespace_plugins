"""Fixed native setup over an injected computer; links run against the fake signal-cli."""

from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_ACTION_CAPABILITY,
    CHANNEL_SETUP_INSPECT_CAPABILITY,
    validate_channel_setup_payload,
)

from signal_channel import devices, native_open, native_process, native_setup, signal_cli
from signal_channel.local_state import FileLock
from signal_channel.native_open import opener_available
from signal_channel.native_process import ProcessResult, ProcessUnavailable
from signal_channel.native_setup import NativeAccess, inspect_setup, perform_setup_action
from signal_channel.rpc import RpcUnavailable
from signal_channel.signal_cli import SignalCli
from tests.doubles import ACI, NUMBER, isolated_state, script

CLI = SignalCli(
    "/opt/homebrew/Cellar/signal-cli/0.14.8/bin/signal-cli", "sha256:" + "a" * 64, (0, 14, 8)
)
DEVICE = devices.LinkedDevice("f" * 32, Path("/private/devices/" + "f" * 32), ACI, NUMBER)
PNG = "data:image/png;base64," + "A" * 128


class Access:
    """A described computer; every effect is recorded, none is performed."""

    page_linger = 0

    def __init__(
        self,
        *,
        system="darwin",
        supported=True,
        cli=CLI,
        too_old=None,
        brew="/opt/homebrew/bin/brew",
        linked=(),
        incomplete=(),
        device_error=False,
        busy=frozenset(),
        install_code=0,
        installs=None,
        java=None,
        opener=True,
        mixed_release=False,
    ):
        self._system, self._java, self._opener = system, java, opener
        self._mixed_release = mixed_release
        self._supported, self._cli, self._too_old, self._brew = supported, cli, too_old, brew
        self._linked, self._incomplete, self._error = linked, incomplete, device_error
        self._busy, self._install_code, self._installs = busy, install_code, installs
        self.effects = []

    def system(self):
        return self._system

    def supported(self):
        return self._supported

    def cli(self):
        if self._mixed_release:
            raise signal_cli.SignalCliUnavailable("mixed_signal_cli_releases")
        return self._cli, self._too_old

    def brew(self):
        return self._brew

    def java(self):
        return self._java

    def opener_available(self):
        return self._opener

    def devices(self):
        if self._error:
            raise devices.DeviceUnavailable("device_unavailable")
        return self._linked, self._incomplete

    def busy(self):
        return self._busy

    def install_signal_cli(self, brew):
        self.effects.append(("install", brew))
        if isinstance(self._install_code, Exception):
            raise self._install_code
        self._cli = self._installs
        return ProcessResult(self._install_code, b"")

    def forget_all(self):
        self.effects.append(("forget",))


def inspect(access):
    result = inspect_setup(access=access)
    validate_channel_setup_payload(CHANNEL_SETUP_INSPECT_CAPABILITY, result, response=True)
    return result


def act(action_id, access, settings=None):
    if settings is None:
        settings = inspect_setup(access=access)["settings_json"]
    result = perform_setup_action(action_id, settings, access=access)
    validate_channel_setup_payload(CHANNEL_SETUP_ACTION_CAPABILITY, result, response=True)
    return result


def available(result):
    return {action["id"] for action in result["actions"] if action["available"]}


def checks(result):
    return {check["id"]: check["state"] for check in result["checks"]}


class InspectionTests(unittest.TestCase):
    def test_setup_states_and_available_actions(self):
        cases = (
            (Access(supported=False), "unavailable", set()),
            (Access(cli=None), "missing", {"install_signal_cli"}),
            (Access(cli=None, brew=None), "missing", set()),
            (Access(cli=None, too_old=(0, 13, 1)), "incompatible", set()),
            (Access(), "missing", {"link_device"}),
            (Access(incomplete=(Path("/x"),)), "missing", {"link_device", "forget_device"}),
            (Access(linked=(DEVICE,)), "identified", {"forget_device"}),
            (Access(device_error=True), "missing", {"forget_device"}),
            (Access(linked=(DEVICE,), busy=frozenset(("f" * 32,))), "identified", set()),
        )
        for access, helper_state, actions in cases:
            with self.subTest(helper_state=helper_state, actions=actions):
                result = inspect(access)
                self.assertEqual(result["helper_state"], helper_state)
                self.assertEqual(available(result), actions)

    def test_identified_settings_pin_the_executable_and_device_only(self):
        result = inspect(Access(linked=(DEVICE,)))
        self.assertEqual(
            json.loads(result["settings_json"]),
            {
                "cli_digest": CLI.digest,
                "cli_path": CLI.path,
                "device_id": DEVICE.device_id,
            },
        )
        self.assertEqual(checks(result)["device"], "ready")
        self.assertIn(NUMBER, json.dumps(result))
        self.assertNotIn(ACI, json.dumps(result))
        self.assertEqual(inspect(Access(cli=None))["settings_json"], "")
        busy = inspect(Access(linked=(DEVICE,), busy=frozenset(("f" * 32,))))
        self.assertEqual(checks(busy)["connection"], "ready")
        self.assertIn("unofficial", busy["message"])
        self.assertIn("!brane", json.dumps(busy["checks"]))

    def test_link_signal_needs_a_browser_opener(self):
        for system, hint in (("darwin", False), ("linux", True), ("win32", False)):
            with self.subTest(system=system):
                result = inspect(Access(system=system, opener=False))
                self.assertEqual(available(result), set())
                self.assertEqual(checks(result)["device"], "action_required")
                text = detail(result, "device")
                self.assertIn("Link Signal is unavailable", text)
                self.assertIn("cannot open the QR code page in a browser", text)
                self.assertIs("desktop session" in text, hint)
                self.assertIs("DISPLAY" in text, hint)
                self.assertIsNone(re.search(r"\bMac\b", json.dumps(result)))
                self.assertIn("Use Link Signal", detail(inspect(Access(system=system)), "device"))
        # Keys can still be deleted without an opener.
        stale = inspect(Access(opener=False, incomplete=(Path("/x"),)))
        self.assertEqual(available(stale), {"forget_device"})
        self.assertIn(
            "Linked as", detail(inspect(Access(opener=False, linked=(DEVICE,))), "device")
        )

    def test_a_mixed_windows_release_is_incompatible_with_a_hint(self):
        result = inspect(Access(system="win32", cli=None, brew=None, mixed_release=True))
        self.assertEqual(result["helper_state"], "incompatible")
        self.assertEqual(result["settings_json"], "")
        self.assertEqual(checks(result)["signal_cli"], "action_required")
        self.assertIn("more than one signal-cli jar", detail(result, "signal_cli"))
        self.assertIn("Extract each release into its own folder", detail(result, "signal_cli"))
        self.assertEqual(available(result), set())
        mixed = Access(cli=None, mixed_release=True)  # even with Homebrew nothing is offered
        self.assertEqual(available(inspect(mixed)), set())
        refused = act("link_device", Access(system="win32", brew=None, mixed_release=True), "")
        self.assertEqual((refused["state"], refused["reason_code"]), ("failed", "setup_changed"))


class ActionTests(unittest.TestCase):
    def test_link_without_an_opener_starts_nothing(self):
        for system in ("darwin", "linux", "win32"):
            with self.subTest(system=system):
                access = Access(system=system, opener=False)
                result = act("link_device", access)
                self.assertEqual(
                    (result["state"], result["reason_code"]), ("failed", "opener_unavailable")
                )
                self.assertIn("Nothing was linked.", result["message"])
                self.assertEqual(access.effects, [])

    def test_closed_list_reviewed_settings_and_busy_listeners(self):
        access = Access(linked=(DEVICE,))
        self.assertEqual(act("unregister", access)["reason_code"], "unsupported_setup_action")
        self.assertEqual(
            act("forget_device", access, '{"cli_path":1}')["reason_code"], "invalid_setup_settings"
        )
        self.assertEqual(
            act("forget_device", access, '{"cli_path":"/other"}')["reason_code"], "setup_changed"
        )
        busy = Access(linked=(DEVICE,), busy=frozenset(("f" * 32,)))
        self.assertEqual(act("forget_device", busy)["reason_code"], "conversation_listening")
        self.assertEqual(act("forget_device", Access(supported=False), "")["state"], "failed")
        self.assertTrue(native_setup._ACTION_LOCK.acquire(blocking=False))
        try:
            self.assertEqual(act("forget_device", access)["reason_code"], "setup_busy")
        finally:
            native_setup._ACTION_LOCK.release()
        self.assertEqual(access.effects, [])
        self.assertEqual(act("forget_device", access)["state"], "completed")
        self.assertEqual(access.effects, [("forget",)])

    def test_install_uses_homebrew_once_and_never_upgrades(self):
        access = Access(cli=None, installs=CLI)
        result = act("install_signal_cli", access)
        self.assertEqual(
            (result["state"], result["reason_code"]), ("completed", "signal_cli_installed")
        )
        self.assertEqual(access.effects, [("install", "/opt/homebrew/bin/brew")])
        present = Access()
        self.assertEqual(
            act("install_signal_cli", present)["reason_code"], "signal_cli_already_present"
        )
        self.assertEqual(present.effects, [])
        for access, state in (
            (Access(cli=None, install_code=1, installs=None), "outcome_unknown"),
            (Access(cli=None, installs=None), "outcome_unknown"),
            (
                Access(cli=None, install_code=ProcessUnavailable("process_timeout", started=True)),
                "outcome_unknown",
            ),
            (
                Access(
                    cli=None, install_code=ProcessUnavailable("process_unavailable", started=False)
                ),
                "failed",
            ),
        ):
            with self.subTest(state=state):
                self.assertEqual(act("install_signal_cli", access)["state"], state)
        self.assertEqual(
            act("install_signal_cli", Access(cli=None, brew=None))["reason_code"],
            "homebrew_missing",
        )


WINDOWS_CLI = SignalCli(
    "C:\\Tools\\signal-cli-0.14.8\\bin\\signal-cli.bat",
    "sha256:" + "b" * 64,
    (0, 14, 8),
    (
        "C:\\Java\\bin\\java.exe",
        "--enable-native-access=ALL-UNNAMED",
        "-classpath",
        "C:\\Tools\\signal-cli-0.14.8\\lib\\*",
        "org.asamk.signal.Main",
    ),
)


def detail(result, identity):
    return next(check["detail"] for check in result["checks"] if check["id"] == identity)


class PlatformTests(unittest.TestCase):
    def test_macos_linux_and_windows_are_supported_without_a_version_floor(self):
        for system, supported in (
            ("darwin", True),
            ("linux", True),
            ("win32", True),
            ("freebsd14", False),
            ("cygwin", False),
        ):
            with (
                self.subTest(system=system),
                patch.object(NativeAccess, "system", return_value=system),
            ):
                self.assertIs(NativeAccess().supported(), supported)

    def test_the_platform_check_names_the_os_and_says_windows_is_untested(self):
        for system, text in (
            ("darwin", "macOS detected."),
            ("linux", "Linux detected."),
            ("win32", "not yet tested on real Windows"),
        ):
            with self.subTest(system=system):
                result = inspect(Access(system=system))
                self.assertEqual(checks(result)["platform"], "ready")
                self.assertIn(text, detail(result, "platform"))
        self.assertIn("profile permissions", detail(inspect(Access(system="win32")), "platform"))
        unsupported = inspect(Access(system="freebsd14", supported=False))
        self.assertEqual(unsupported["helper_state"], "unavailable")
        self.assertIn("macOS, Linux and Windows", detail(unsupported, "platform"))
        self.assertEqual(available(unsupported), set())
        refused = act("forget_device", Access(system="freebsd14", supported=False), "")
        self.assertEqual(refused["reason_code"], "unsupported_platform")
        self.assertIn("macOS, Linux or Windows", refused["message"])

    def test_homebrew_prefixes_per_platform(self):
        self.assertEqual(native_setup._BREW["linux"], ("/home/linuxbrew/.linuxbrew/bin/brew",))
        with (
            patch.object(NativeAccess, "system", return_value="win32"),
            patch.object(native_setup.Path, "is_file", side_effect=AssertionError("disk")),
        ):
            self.assertIsNone(NativeAccess().brew())
        with tempfile.TemporaryDirectory() as folder:
            brew = Path(folder).resolve() / "brew"
            brew.write_text("#!/bin/sh\n")
            brew.chmod(0o755)
            with (
                patch.object(NativeAccess, "system", return_value="linux"),
                patch.dict(native_setup._BREW, {"linux": ("/nonexistent/brew", str(brew))}),
            ):
                self.assertEqual(NativeAccess().brew(), str(brew))

    def test_java_is_looked_up_only_on_windows(self):
        java = "C:\\Java\\bin\\java.exe"
        with patch.object(signal_cli, "find_java", return_value=java) as find:
            for system, expected in (("darwin", None), ("linux", None), ("win32", java)):
                with (
                    self.subTest(system=system),
                    patch.object(NativeAccess, "system", return_value=system),
                ):
                    self.assertEqual(NativeAccess().java(), expected)
        self.assertEqual(find.call_count, 1)


class HintTests(unittest.TestCase):
    """What each OS is told to do; nothing is installed without the reviewed action."""

    def test_missing_signal_cli_hints_per_platform(self):
        linuxbrew = "/home/linuxbrew/.linuxbrew/Homebrew/bin/brew"
        java = "C:\\Java\\bin\\java.exe"
        for access, actions, text in (
            (Access(cli=None), {"install_signal_cli"}, "Use Install signal-cli."),
            (Access(cli=None, brew=None), set(), "Install it with Homebrew"),
            (Access(system="linux", cli=None, brew=linuxbrew), {"install_signal_cli"}, "Use"),
            (Access(system="linux", cli=None, brew=None), set(), "the Linux native build"),
            (Access(system="win32", cli=None, brew=None, java=java), set(), "bin folder to PATH"),
            (Access(system="win32", cli=None, brew=None), set(), "No Java runtime was found"),
        ):
            with self.subTest(system=access.system(), text=text):
                result = inspect(access)
                self.assertEqual(result["helper_state"], "missing")
                self.assertEqual(available(result), actions)
                self.assertIn(text, detail(result, "signal_cli"))
        linux = detail(inspect(Access(system="linux", cli=None, brew=None)), "signal_cli")
        windows = detail(
            inspect(Access(system="win32", cli=None, brew=None, java=java)), "signal_cli"
        )
        for hint in (linux, windows):
            self.assertIn("Java 25 or later", hint)
            self.assertIn(signal_cli.RELEASES, hint)
            self.assertNotIn("brew", hint)
        self.assertIn(".tar.gz", windows)
        self.assertNotIn("No Java runtime", windows)

    def test_too_old_hints_per_platform(self):
        for access, text in (
            (Access(cli=None, too_old=(0, 13, 1)), "(brew upgrade signal-cli)"),
            (Access(system="linux", cli=None, too_old=(0, 13, 1), brew=None), "from https://"),
            (Access(system="win32", cli=None, too_old=(0, 13, 1), brew=None), "from https://"),
        ):
            with self.subTest(system=access.system()):
                result = inspect(access)
                self.assertEqual(result["helper_state"], "incompatible")
                self.assertIn(
                    "0.13.1 is too old. Update to 0.14.0 or later", detail(result, "signal_cli")
                )
                self.assertIn(text, detail(result, "signal_cli"))

    def test_windows_shows_the_java_that_runs_the_pinned_release(self):
        result = inspect(Access(system="win32", brew=None, cli=WINDOWS_CLI, linked=(DEVICE,)))
        self.assertEqual(result["helper_state"], "identified")
        self.assertEqual(json.loads(result["settings_json"])["cli_path"], WINDOWS_CLI.path)
        self.assertIn("It runs with Java at C:\\Java\\bin\\java.exe.", detail(result, "signal_cli"))
        self.assertNotIn("Java", detail(inspect(Access(linked=(DEVICE,))), "signal_cli"))

    def test_install_without_homebrew_names_the_manual_route_and_installs_nothing(self):
        for system, text in (
            ("darwin", "Install Homebrew first"),
            ("linux", "the Linux native build"),
            ("win32", "bin folder to PATH"),
        ):
            with self.subTest(system=system):
                access = Access(system=system, cli=None, brew=None)
                result = act("install_signal_cli", access)
                self.assertEqual(
                    (result["state"], result["reason_code"]), ("failed", "homebrew_missing")
                )
                self.assertIn(text, result["message"])
                self.assertEqual(access.effects, [])

    def test_linuxbrew_installs_once_with_its_own_brew(self):
        brew = "/home/linuxbrew/.linuxbrew/Homebrew/bin/brew"
        access = Access(system="linux", cli=None, brew=brew, installs=CLI)
        result = act("install_signal_cli", access)
        self.assertEqual(
            (result["state"], result["reason_code"]), ("completed", "signal_cli_installed")
        )
        self.assertEqual(access.effects, [("install", brew)])

    def test_no_platform_says_this_mac(self):
        for system in ("darwin", "linux", "win32"):
            for access in (
                Access(system=system),
                Access(system=system, cli=None, brew=None),
                Access(system=system, linked=(DEVICE,)),
                Access(system=system, device_error=True),
            ):
                with self.subTest(system=system):
                    self.assertIsNone(re.search(r"\bMac\b", json.dumps(inspect(access))))
            forgotten = act("forget_device", Access(system=system, linked=(DEVICE,)))
            self.assertIsNone(re.search(r"\bMac\b", forgotten["message"]))


class OpenerTests(unittest.TestCase):
    """The link page opens through native_open on every OS; a failure shows no page."""

    PAGE = "/tmp/branespace-signal-link-x/link.html"

    def test_open_page_uses_the_platform_opener_and_fails_closed(self):
        opened = []
        with patch.object(
            native_setup, "open_target", lambda target: opened.append(target) or True
        ):
            self.assertTrue(NativeAccess().open_page(Path(self.PAGE)))
        self.assertEqual(opened, [self.PAGE])
        for error in (
            ProcessUnavailable("process_timeout", started=True),
            ValueError("invalid_open_target"),
        ):
            with (
                self.subTest(error=error),
                patch.object(native_setup, "open_target", side_effect=error),
            ):
                self.assertFalse(NativeAccess().open_page(Path(self.PAGE)))

    def test_each_os_opens_the_page_its_own_way(self):
        calls = []

        def bounded(argv, **options):
            calls.append((argv, options))
            return ProcessResult(0, b"")

        with (
            patch.object(native_open, "_system", return_value="darwin"),
            patch.object(native_open, "run_bounded", bounded),
        ):
            self.assertTrue(native_open.open_target(self.PAGE))
        self.assertEqual(calls[0][0], ("/usr/bin/open", self.PAGE))
        # Linux opens pages only inside a graphical session; nothing starts without one.
        with (
            patch.object(native_open, "_system", return_value="linux"),
            patch.dict(os.environ, {"PATH": "/usr/bin"}, clear=True),
            patch.object(native_open.subprocess, "Popen", side_effect=AssertionError("process")),
        ):
            self.assertFalse(native_open.open_target(self.PAGE))
        started = []
        page = "C:\\Users\\ada\\AppData\\Local\\Temp\\branespace-signal-link-x\\link.html"
        with (
            patch.object(native_open, "_system", return_value="win32"),
            patch.object(native_open.os, "startfile", started.append, create=True),
            patch.object(native_open.subprocess, "Popen", side_effect=AssertionError("process")),
        ):
            self.assertTrue(native_open.open_target(page))
        self.assertEqual(started, [page])
        for target in ("link.html", "/tmp/x/link.sh", "-x.html"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                native_open.open_target(target)


class OpenerAvailableTests(unittest.TestCase):
    """The probe starts nothing and mirrors each system's opener (portable reference)."""

    def probe(self, system, **patches):
        with (
            patch.object(native_open, "_system", return_value=system),
            patch.object(native_process.subprocess, "Popen", side_effect=AssertionError("started")),
        ):
            with patch.dict(os.environ, patches.get("environ", {}), clear="environ" in patches):
                return opener_available()

    def test_linux_needs_a_display_and_an_absolute_xdg_open(self):
        with patch.object(native_open, "_xdg_open", return_value="/usr/bin/xdg-open"):
            self.assertTrue(self.probe("linux", environ={"DISPLAY": ":0"}))
            self.assertTrue(self.probe("linux", environ={"WAYLAND_DISPLAY": "wayland-0"}))
            self.assertFalse(self.probe("linux", environ={}))
        with patch.object(native_open, "_xdg_open", return_value=None):
            self.assertFalse(self.probe("linux", environ={"DISPLAY": ":0"}))

    def test_windows_needs_os_startfile(self):
        with patch.object(native_open.os, "startfile", create=True, new=lambda *_: None):
            self.assertTrue(self.probe("win32"))
        with patch.object(native_open.os, "startfile", create=True, new=None):
            self.assertFalse(self.probe("win32"))

    def test_macos_needs_the_system_open_and_other_systems_have_none(self):
        with (
            patch.object(native_open.os.path, "isfile", return_value=True),
            patch.object(native_open.os, "access", return_value=True),
        ):
            self.assertTrue(self.probe("darwin"))
        with patch.object(native_open.os.path, "isfile", return_value=False):
            self.assertFalse(self.probe("darwin"))
        self.assertFalse(self.probe("freebsd14"))

    def test_setup_asks_the_public_probe(self):
        for value in (True, False):
            with (
                self.subTest(value=value),
                patch.object(native_setup, "opener_available", return_value=value) as probe,
            ):
                self.assertIs(NativeAccess().opener_available(), value)
            probe.assert_called_once_with()
        source = Path(native_setup.__file__).read_text()
        for private in ("_xdg_open", "_graphical_session", "startfile", '"DISPLAY"'):
            self.assertNotIn(private, source)

    def test_a_linux_host_without_a_desktop_session_offers_no_link(self):
        access = Access(system="linux")
        access.opener_available = NativeAccess().opener_available
        with (
            patch.object(native_open, "_system", return_value="linux"),
            patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}, clear=True),
            patch.object(native_process.subprocess, "Popen", side_effect=AssertionError("started")),
        ):
            result = inspect(access)
            self.assertNotIn("link_device", available(result))
            self.assertIn("desktop session", detail(result, "device"))
            refused = act("link_device", access)
        self.assertEqual(refused["reason_code"], "opener_unavailable")
        self.assertEqual(access.effects, [])


@contextlib.contextmanager
def windows_open_files():
    """Windows refuses to delete a file this process still holds open, such as a lock."""
    held, acquire, release, unlink = set(), FileLock.acquire, FileLock.release, os.unlink

    def holding(lock, **options):
        acquire(lock, **options)
        held.add(lock)
        return lock

    def releasing(lock):
        held.discard(lock)
        release(lock)

    def deleting(path, *arguments, **options):
        if held and os.path.basename(os.fsdecode(path)) == ".lock":
            raise PermissionError(13, "sharing violation")
        return unlink(path, *arguments, **options)

    with (
        patch.object(FileLock, "acquire", holding),
        patch.object(FileLock, "release", releasing),
        patch.object(os, "unlink", deleting),
    ):
        yield


class LinkActionTests(unittest.TestCase):
    """The real computer boundary, except the browser and the QR drawing."""

    def setUp(self):
        state = isolated_state()
        self.root = state.__enter__()
        self.addCleanup(state.__exit__, None, None, None)
        self.pages = []
        access = self.access = NativeAccess()
        access.page_linger = 0
        access.render_qr = lambda uri: PNG
        access.open_page = lambda path: self.pages.append(path) or True
        access.supported = lambda: True
        # Linux test hosts have no desktop session; the real probe is tested on its own.
        access.opener_available = lambda: True
        self.script = {}
        self.started = []
        original = access.link_client

        def client(cli, device):
            self.started.append(device)
            script(device, **self.script)
            return original(cli, device)

        access.link_client = client

    def test_a_confirmed_link_records_exactly_one_device(self):
        stale = devices.create_device()
        result = act("link_device", self.access)
        self.assertEqual((result["state"], result["reason_code"]), ("completed", "device_linked"))
        device = devices.linked_device()
        self.assertEqual((device.aci, device.number), (ACI, NUMBER))
        self.assertFalse(stale.exists())
        self.assertEqual(len(self.pages), 1)
        self.assertFalse(self.pages[0].exists())
        argv = json.loads((device.path / "argv.json").read_text())
        self.assertEqual(argv[-3:], ["jsonRpc", "--receive-mode", "manual"])
        cli, _ = signal_cli.find()
        self.assertEqual(
            json.loads(inspect_setup(access=self.access)["settings_json"]),
            {"cli_digest": cli.digest, "cli_path": cli.path, "device_id": device.device_id},
        )

    def test_refused_and_uncertain_links_keep_no_keys(self):
        for behavior, state in (
            ("refused", "failed"),
            ("error_after_store", "outcome_unknown"),
            ("mismatch", "outcome_unknown"),
        ):
            with self.subTest(behavior=behavior):
                self.script = {"finishLink": behavior}
                self.assertEqual(act("link_device", self.access)["state"], state)
                self.assertEqual(devices.scan(), ((), ()))

    def test_held_lock_files_never_change_link_outcomes_on_windows(self):
        with windows_open_files():
            for behavior, state in (
                ("refused", "failed"),
                ("error_after_store", "outcome_unknown"),
            ):
                with self.subTest(behavior=behavior):
                    self.script = {"finishLink": behavior}
                    result = act("link_device", self.access)
                    self.assertEqual(result["state"], state)
                    self.assertNotEqual(result["reason_code"], "setup_unavailable")
                    self.assertEqual(devices.scan(), ((), ()))
            self.script = {}
            stale = devices.create_device()
            with devices.DeviceLock(stale).acquire(timeout=0):
                pass  # an interrupted link leaves its lock file behind
            result = act("link_device", self.access)
            self.assertEqual(
                (result["state"], result["reason_code"]), ("completed", "device_linked")
            )
            self.assertFalse(stale.exists())

    def test_without_an_opener_no_folder_is_made_and_signal_cli_never_starts(self):
        self.access.opener_available = lambda: False
        result = act("link_device", self.access)
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "opener_unavailable"))
        self.assertEqual((self.started, self.pages), ([], []))
        self.assertEqual(devices.scan(), ((), ()))

    @contextlib.contextmanager
    def failing_cleanup(self, error):
        """Deleting the new folder fails, as when a lingering process still holds it."""
        removals, remove = [], self.access.remove_device

        def removing(path):
            removals.append(path)
            raise error

        self.access.remove_device = removing
        try:
            yield removals
        finally:
            self.access.remove_device = remove
            for path in removals:
                remove(path)

    def test_a_failed_cleanup_never_replaces_a_returned_outcome(self):
        for error in (
            devices.DeviceUnavailable("device_busy"),
            devices.DeviceUnavailable("device_removal_unconfirmed"),
            PermissionError(13, "sharing violation"),
        ):
            for behavior, state, code in (
                ("refused", "failed", "link_not_finished"),
                ("error_after_store", "outcome_unknown", "link_unconfirmed"),
                ("mismatch", "outcome_unknown", "linked_identity_unavailable"),
            ):
                with (
                    self.subTest(error=error, behavior=behavior),
                    self.failing_cleanup(error) as removals,
                ):
                    self.script = {"finishLink": behavior}
                    result = act("link_device", self.access)
                    self.assertEqual((result["state"], result["reason_code"]), (state, code))
                    self.assertIn("folder could not be deleted", result["message"])
                    self.assertEqual(len(removals), 1)
        self.assertEqual(devices.scan(), ((), ()))

    def test_a_failed_cleanup_never_replaces_a_raised_outcome(self):
        for raised, state, code in (
            (
                ProcessUnavailable("process_timeout", started=True),
                "outcome_unknown",
                "process_timeout",
            ),
            (
                ProcessUnavailable("process_unavailable", started=False),
                "failed",
                "process_unavailable",
            ),
            (RpcUnavailable("helper_start_failed"), "failed", "signal_cli_start_failed"),
        ):
            with (
                self.subTest(raised=raised),
                patch.object(native_setup, "run_link", side_effect=raised),
                self.failing_cleanup(devices.DeviceUnavailable("device_busy")) as removals,
            ):
                result = act("link_device", self.access)
                self.assertEqual((result["state"], result["reason_code"]), (state, code))
                self.assertEqual(len(removals), 1)
        self.assertEqual(devices.scan(), ((), ()))

    def test_a_confirmed_link_is_never_cleaned_up(self):
        with self.failing_cleanup(AssertionError("cleanup")) as removals:
            result = act("link_device", self.access)
            self.assertEqual(result["state"], "completed")
            self.assertNotIn("could not be deleted", result["message"])
            self.assertEqual(removals, [])
            self.assertIsNotNone(devices.linked_device())


if __name__ == "__main__":
    unittest.main()
