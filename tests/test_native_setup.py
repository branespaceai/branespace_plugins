"""Fixed native setup with injected Node/npm/Homebrew; device folders are temporary."""

from __future__ import annotations

import json
import platform
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_ACTION_CAPABILITY,
    CHANNEL_SETUP_INSPECT_CAPABILITY,
    validate_channel_setup_payload,
)

from tests.doubles import (
    IDENTITY,
    KEY_SENTINEL,
    command,
    environment,
    isolated_state,
    linked_device,
)
from tests.fake_helper import ACCOUNT
from whatsapp_channel import devices, native_setup
from whatsapp_channel.helper import Node
from whatsapp_channel.linking import LINK_NOTIFICATIONS, LOGOUT_NOTIFICATIONS
from whatsapp_channel.native_process import ProcessResult, ProcessUnavailable
from whatsapp_channel.native_setup import NativeAccess, inspect_setup, perform_setup_action
from whatsapp_channel.rpc import RpcClient, RpcUnavailable

NODE = Node("/fixture/node", "sha256:" + "a" * 64, (24, 16, 0))


class FakeAccess(NativeAccess):
    page_linger = 0

    def __init__(
        self,
        *,
        supported=True,
        node=NODE,
        too_old=None,
        brew="/opt/homebrew/bin/brew",
        npm=True,
        helper=IDENTITY,
        busy=frozenset(),
        scenario=None,
        opens=True,
        opener=True,
        system="darwin",
    ):
        self._system, self._opener = system, opener
        self._supported, self._node, self._too_old, self._brew = supported, node, too_old, brew
        self._npm, self._helper, self._busy, self._opens = npm, helper, busy, opens
        self.scenario, self.installs, self.opened = scenario or {}, [], []

    def system(self):
        return self._system

    def supported(self):
        return self._supported

    def node(self):
        return self._node, self._too_old

    def brew(self):
        return self._brew

    def npm(self, node):
        return self._npm

    def opener(self):
        return self._opener

    def identity(self, node):
        return self._helper

    def busy(self):
        return self._busy

    def install_node(self, brew):
        self.installs.append(("node", brew))
        self._node = NODE
        return ProcessResult(0, b"")

    def install_helper(self, node):
        self.installs.append(("helper", node.path))
        self._helper = IDENTITY
        return "completed", "helper_installed"

    def helper_client(self, current, mode, device):
        return RpcClient(
            command(mode, device),
            cwd="/",
            env=environment(self.scenario),
            notifications=LINK_NOTIFICATIONS if mode == "link" else LOGOUT_NOTIFICATIONS,
        )

    def open_page(self, path):
        self.opened.append(path)
        return self._opens


class UnremovableAccess(FakeAccess):
    """Deleting a device folder fails, as when another process holds one of its files."""

    def __init__(self, *, error=None, **kwargs):
        super().__init__(**kwargs)
        self.error = error or devices.DeviceUnavailable("device_removal_unconfirmed")
        self.removals = []

    def remove_device(self, path):
        self.removals.append(path)
        raise self.error


def inspect(access):
    result = inspect_setup(access=access)
    validate_channel_setup_payload(CHANNEL_SETUP_INSPECT_CAPABILITY, result, response=True)
    return result


def available(result):
    return {action["id"] for action in result["actions"] if action["available"]}


def check(result, identity):
    return next(item for item in result["checks"] if item["id"] == identity)


def act(action_id, access, settings=None):
    if settings is None:
        settings = inspect(access)["settings_json"]
    result = perform_setup_action(action_id, settings, access=access)
    validate_channel_setup_payload(CHANNEL_SETUP_ACTION_CAPABILITY, result, response=True)
    return result


class InspectionTests(unittest.TestCase):
    def test_each_missing_prerequisite_offers_only_its_fixed_next_action(self):
        with isolated_state() as root:
            cases = (
                (FakeAccess(supported=False), "unavailable", set()),
                (FakeAccess(node=None), "missing", {"install_node"}),
                (FakeAccess(node=None, brew=None), "missing", set()),
                (FakeAccess(node=None, too_old=(20, 11, 0)), "incompatible", set()),
                (FakeAccess(helper=None), "missing", {"install_helper"}),
                (FakeAccess(helper=None, npm=False), "missing", set()),
                (FakeAccess(), "missing", {"link_device"}),
            )
            for access, state, actions in cases:
                with self.subTest(state=state, actions=actions):
                    result = inspect(access)
                    self.assertEqual(result["helper_state"], state)
                    self.assertEqual(available(result), actions)
            linked_device(root)
            result = inspect(FakeAccess())
            self.assertEqual(result["helper_state"], "identified")
            self.assertEqual(available(result), {"unlink_device", "forget_device"})
            self.assertIn("+420700000001", check(result, "device")["detail"])

    def test_settings_pin_identity_but_never_contain_keys(self):
        with isolated_state() as root:
            self.assertEqual(inspect(FakeAccess(node=None))["settings_json"], "")
            partial = json.loads(inspect(FakeAccess(helper=None))["settings_json"])
            self.assertEqual(set(partial), {"node_path", "node_digest"})
            linked_device(root, device_id="1" * 32)
            settings = json.loads(inspect(FakeAccess())["settings_json"])
            self.assertEqual(
                settings,
                {
                    "node_path": NODE.path,
                    "node_digest": NODE.digest,
                    "helper_digest": IDENTITY.helper_digest,
                    "device_id": "1" * 32,
                },
            )
            self.assertNotIn(KEY_SENTINEL, json.dumps(inspect(FakeAccess())))

    def test_listening_conversation_blocks_every_device_change(self):
        with isolated_state() as root:
            linked_device(root)
            result = inspect(FakeAccess(busy=frozenset({"0" * 32})))
            self.assertEqual(available(result), set())
            self.assertEqual(check(result, "connection")["state"], "ready")

    def test_unreadable_or_ambiguous_keys_offer_only_deletion(self):
        with isolated_state() as root:
            linked_device(root, device_id="1" * 32)
            linked_device(root, device_id="2" * 32)
            result = inspect(FakeAccess())
            self.assertEqual(available(result), {"forget_device"})
            self.assertNotEqual(result["helper_state"], "identified")
            self.assertNotIn("device_id", result["settings_json"])
        with isolated_state() as root:
            devices.private_directory(root / "devices")
            (root / "devices" / "unexpected").mkdir()
            result = inspect(FakeAccess())
            self.assertEqual(check(result, "device")["state"], "action_required")
            self.assertEqual(available(result), {"forget_device"})


class ActionTests(unittest.TestCase):
    def test_reviewed_settings_must_still_describe_this_computer(self):
        with isolated_state():
            access = FakeAccess()
            for settings in ("", '{"node_path":"/other"}', "not json", '{"b":"1","a":"2"}'):
                with self.subTest(settings=settings):
                    result = act("link_device", access, settings)
                    self.assertEqual(result["state"], "failed")
            self.assertEqual(act("run_shell", access)["reason_code"], "unsupported_setup_action")
            self.assertEqual(access.opened, [])

    def test_install_actions_are_explicit_and_never_upgrade(self):
        with isolated_state():
            access = FakeAccess(node=None)
            self.assertEqual(act("install_node", access)["state"], "completed")
            access = FakeAccess(helper=None)
            self.assertEqual(act("install_helper", access)["state"], "completed")
            self.assertEqual(access.installs, [("helper", NODE.path)])
            self.assertEqual(
                act("install_helper", FakeAccess())["reason_code"], "helper_already_present"
            )

    def test_link_creates_one_private_device_after_a_scan(self):
        with isolated_state():
            access = FakeAccess(scenario={"link": "ok"})
            result = act("link_device", access)
            self.assertEqual(result["state"], "completed", result)
            self.assertEqual(len(access.opened), 1)
            device = devices.linked_device()
            self.assertEqual(device.account, ACCOUNT)
            self.assertFalse(access.opened[0].exists())
            self.assertEqual(inspect(access)["helper_state"], "identified")

    def test_failed_or_uncertain_link_leaves_no_device_folder(self):
        for scenario, state in (
            ({"link": "expire"}, "failed"),
            ({"link": "drop_after_scan"}, "outcome_unknown"),
            ({"link": "no_creds"}, "outcome_unknown"),
        ):
            with self.subTest(scenario=scenario), isolated_state():
                result = act("link_device", FakeAccess(scenario=scenario))
                self.assertEqual(result["state"], state)
                self.assertEqual(devices.scan(), ((), ()))
                self.assertNotIn("could not be deleted", result["message"])

    def test_unlink_deletes_keys_only_after_confirmed_removal(self):
        with isolated_state() as root:
            path = linked_device(root)
            result = act("unlink_device", FakeAccess(scenario={"logout": "lost"}))
            self.assertEqual(result["state"], "outcome_unknown")
            self.assertTrue(path.exists())
            result = act("unlink_device", FakeAccess(scenario={"logout": "ok"}))
            self.assertEqual(result["state"], "completed")
            self.assertFalse(path.exists())

    def test_forget_deletes_all_local_keys_without_contacting_whatsapp(self):
        with isolated_state() as root:
            linked_device(root, device_id="1" * 32)
            linked_device(root, device_id="2" * 32)
            access = FakeAccess()
            self.assertEqual(act("forget_device", access)["state"], "completed")
            self.assertEqual(devices.scan(), ((), ()))
            self.assertEqual(access.opened, [])

    def test_listening_or_concurrent_setup_is_refused(self):
        with isolated_state() as root:
            linked_device(root)
            busy = FakeAccess(busy=frozenset({"0" * 32}))
            self.assertEqual(act("forget_device", busy)["reason_code"], "conversation_listening")
            self.assertTrue(native_setup._ACTION_LOCK.acquire(blocking=False))
            try:
                self.assertEqual(act("forget_device", FakeAccess())["reason_code"], "setup_busy")
            finally:
                native_setup._ACTION_LOCK.release()


class LinkOutcomeTests(unittest.TestCase):
    """A failed folder cleanup is reported beside the link's outcome, never in its place."""

    def test_uncertain_link_stays_uncertain_when_its_folder_cannot_be_deleted(self):
        for error in (
            devices.DeviceUnavailable("device_removal_unconfirmed"),
            PermissionError(13, "denied"),
        ):
            with self.subTest(error=type(error).__name__), isolated_state():
                scenario = {"link": "drop_after_scan"}
                clean = act("link_device", FakeAccess(scenario=scenario))
                access = UnremovableAccess(error=error, scenario=scenario)
                result = act("link_device", access)
                self.assertEqual(
                    (result["state"], result["reason_code"]),
                    ("outcome_unknown", clean["reason_code"]),
                )
                self.assertTrue(result["message"].startswith(clean["message"]))
                self.assertIn("could not be deleted", result["message"])
                self.assertEqual(len(access.removals), 1)
                # The advice is truthful: the leftover folder can be deleted from setup.
                self.assertIn("forget_device", available(inspect(FakeAccess())))

    def test_unconfirmed_identity_stays_uncertain_when_its_folder_cannot_be_deleted(self):
        with isolated_state():
            result = act("link_device", UnremovableAccess(scenario={"link": "no_creds"}))
        self.assertEqual(
            (result["state"], result["reason_code"]),
            ("outcome_unknown", "linked_identity_unavailable"),
        )
        self.assertIn("could not be deleted", result["message"])

    def test_failed_link_keeps_its_own_reason_when_its_folder_cannot_be_deleted(self):
        with isolated_state():
            access = UnremovableAccess(scenario={"link": "expire"})
            result = act("link_device", access)
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "qr_expired"))
        self.assertIn("could not be deleted", result["message"])
        self.assertEqual(len(access.removals), 1)

    def test_an_error_on_its_way_keeps_its_meaning_when_cleanup_fails(self):
        for error, expected in (
            (
                ProcessUnavailable("process_timeout", started=True),
                ("outcome_unknown", "process_timeout"),
            ),
            (ProcessUnavailable("process_start_failed", started=False), None),
            (RpcUnavailable("helper_unavailable"), ("failed", "helper_start_failed")),
        ):
            access = UnremovableAccess()
            with (
                self.subTest(error=error),
                isolated_state(),
                mock.patch.object(access, "helper_client", side_effect=error),
            ):
                result = act("link_device", access)
            self.assertEqual(
                (result["state"], result["reason_code"]),
                expected or ("failed", "process_start_failed"),
            )
            self.assertEqual(len(access.removals), 1)

    def test_an_unreadable_identity_after_the_scan_is_uncertain_not_failed(self):
        with isolated_state():
            access = FakeAccess(scenario={"link": "ok"})
            unreadable = devices.DeviceUnavailable("device_unavailable")
            with mock.patch.object(access, "read_identity", side_effect=unreadable):
                result = act("link_device", access)
            self.assertEqual(
                (result["state"], result["reason_code"]),
                ("outcome_unknown", "linked_identity_unavailable"),
            )
            self.assertEqual(devices.scan(), ((), ()))

    def test_link_needs_a_page_opener_on_the_computer_running_branespace(self):
        with isolated_state():
            for system in ("darwin", "linux", "win32"):
                with self.subTest(system=system):
                    result = inspect(FakeAccess(opener=False, system=system))
                    self.assertNotIn("link_device", available(result))
                    device = check(result, "device")
                    self.assertEqual(device["state"], "unavailable")
                    self.assertIn("browser on the computer running Branespace", device["detail"])
                    self.assertNotIn("Use Link WhatsApp", device["detail"])
                    self.assertEqual("desktop session" in device["detail"], system == "linux")
                    self.assertNotIn("Mac", json.dumps(result).replace("macOS", ""))
            self.assertIn("link_device", available(inspect(FakeAccess(opener=True))))

    def test_link_without_an_opener_starts_nothing_and_creates_no_folder(self):
        with isolated_state():
            access = FakeAccess(opener=False, scenario={"link": "ok"})
            with mock.patch.object(access, "helper_client", side_effect=AssertionError("started")):
                result = act("link_device", access)
            self.assertEqual(
                (result["state"], result["reason_code"]), ("failed", "link_page_unavailable")
            )
            self.assertIn("No device was linked", result["message"])
            self.assertEqual(access.opened, [])
            self.assertEqual(devices.scan(), ((), ()))

    def test_the_opener_probe_is_native_open_s_public_one(self):
        for value in (True, False):
            with mock.patch.object(native_setup, "opener_available", return_value=value) as probe:
                self.assertIs(NativeAccess().opener(), value)
            probe.assert_called_once_with()
        source = Path(native_setup.__file__).read_text()
        for private in ("_xdg_open", "_graphical_session", "native_open._"):
            self.assertNotIn(private, source)

    def test_every_suggested_action_is_an_available_one(self):
        with isolated_state() as root:
            accesses = [
                FakeAccess(node=None),
                FakeAccess(node=None, brew=None),
                FakeAccess(node=None, too_old=(20, 11, 0)),
                FakeAccess(node=None, opener=False),
                FakeAccess(helper=None),
                FakeAccess(helper=None, npm=False),
                FakeAccess(opener=False),
                FakeAccess(),
            ]
            results = [inspect(access) for access in accesses]
            linked_device(root)
            results.append(inspect(FakeAccess()))
        for result in results:
            offered = available(result)
            for item in result["checks"]:
                for identity, title, _ in native_setup._ACTIONS:
                    if f"Use {title}" in item["detail"]:
                        with self.subTest(check=item["id"], action=identity):
                            self.assertIn(identity, offered)
        missing = check(results[0], "helper")["detail"]
        self.assertIn("once Node.js 22.13 or later is found", missing)
        self.assertIn("Use Install WhatsApp helper.", check(results[4], "helper")["detail"])


class PlatformTests(unittest.TestCase):
    def test_gate_opens_on_macos_linux_and_windows_without_a_version_floor(self):
        with mock.patch.object(platform, "mac_ver", side_effect=AssertionError):
            for system, expected in (
                ("darwin", True),
                ("linux", True),
                ("win32", True),
                ("freebsd14", False),
                ("cygwin", False),
                ("emscripten", False),
            ):
                with (
                    self.subTest(system=system),
                    mock.patch.object(native_setup, "_system", return_value=system),
                ):
                    self.assertIs(NativeAccess().supported(), expected)
                    self.assertEqual(NativeAccess().system(), system)

    def test_platform_check_names_this_computer_and_is_honest_about_windows(self):
        with isolated_state():
            details = {}
            for system in ("darwin", "linux", "win32"):
                result = inspect(FakeAccess(system=system))
                platform_check = check(result, "platform")
                self.assertEqual(
                    (platform_check["title"], platform_check["state"]), ("This computer", "ready")
                )
                details[system] = platform_check["detail"]
                self.assertNotIn("Mac", json.dumps(result).replace("macOS", ""))
            self.assertEqual(details["darwin"], "macOS detected.")
            self.assertEqual(details["linux"], "Linux detected.")
            self.assertIn("not yet tested on a real Windows computer", details["win32"])

    def test_unsupported_system_checks_nothing_and_offers_nothing(self):
        with isolated_state():
            result = inspect(FakeAccess(supported=False, system="freebsd14"))
        self.assertEqual(result["helper_state"], "unavailable")
        self.assertEqual(available(result), set())
        self.assertIn("macOS, Linux and Windows", check(result, "platform")["detail"])
        for identity in ("node", "helper", "device"):
            with self.subTest(identity=identity):
                self.assertEqual(check(result, identity)["state"], "unavailable")
                self.assertNotIn("Use ", check(result, identity)["detail"])
        refused = perform_setup_action("install_node", "", access=FakeAccess(supported=False))
        self.assertEqual(refused["reason_code"], "unsupported_platform")

    def test_missing_node_gets_a_manual_hint_for_each_system(self):
        expected = {
            "darwin": "Homebrew",
            "linux": "nvm",
            "win32": "winget install OpenJS.NodeJS.LTS",
        }
        with isolated_state():
            for system, hint in expected.items():
                with self.subTest(system=system):
                    result = inspect(FakeAccess(node=None, brew=None, system=system))
                    detail = check(result, "node")["detail"]
                    self.assertIn("22.13", detail)
                    self.assertIn("nodejs.org", detail)
                    self.assertIn(hint, detail)
                    self.assertNotIn("install_node", available(result))
                    old = inspect(FakeAccess(node=None, too_old=(20, 11, 0), system=system))
                    self.assertIn(hint, check(old, "node")["detail"])
                    self.assertNotIn("install_node", available(old))
            no_npm = inspect(FakeAccess(helper=None, npm=False, system="linux"))
            self.assertIn("separate npm package", check(no_npm, "helper")["detail"])
            no_npm = inspect(FakeAccess(helper=None, npm=False, system="win32"))
            self.assertNotIn("Linux", check(no_npm, "helper")["detail"])
            brewed = inspect(
                FakeAccess(node=None, system="linux", brew="/home/linuxbrew/.linuxbrew/bin/brew")
            )
            self.assertIn("Use Install Node.js.", check(brewed, "node")["detail"])
            self.assertIn("install_node", available(brewed))

    def test_homebrew_is_looked_for_only_where_it_installs(self):
        if Path("/home/linuxbrew/.linuxbrew/bin/brew").exists():
            self.skipTest("a real Homebrew on Linux is installed")
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder).resolve()
            brew = home / ".linuxbrew" / "bin" / "brew"
            brew.parent.mkdir(parents=True)
            brew.write_text("#!/bin/sh\n")
            with mock.patch.object(native_setup.Path, "home", return_value=home):
                with mock.patch.object(native_setup, "_system", return_value="win32"):
                    self.assertIsNone(NativeAccess().brew())
                with mock.patch.object(native_setup, "_system", return_value="linux"):
                    self.assertIsNone(NativeAccess().brew())  # not executable
                    brew.chmod(0o755)
                    self.assertEqual(NativeAccess().brew(), str(brew))
        self.assertEqual(
            native_setup._brew_candidates("linux")[0], Path("/home/linuxbrew/.linuxbrew/bin/brew")
        )
        self.assertEqual(
            native_setup._brew_candidates("darwin"),
            (Path("/opt/homebrew/bin/brew"), Path("/usr/local/bin/brew")),
        )
        self.assertEqual(native_setup._brew_candidates("win32"), ())

    def test_page_opener_failures_only_fail_the_link(self):
        page = Path(tempfile.gettempdir()) / "branespace-test" / "link.html"
        for effect, expected in (
            (None, True),
            (ValueError("invalid_open_target"), False),
            (ProcessUnavailable("process_timeout", started=True), False),
        ):
            with (
                self.subTest(effect=effect),
                mock.patch.object(
                    native_setup, "open_target", return_value=True, side_effect=effect
                ) as opener,
            ):
                self.assertIs(NativeAccess().open_page(page), expected)
                opener.assert_called_once_with(str(page))

    def test_device_keys_go_under_the_lock_and_the_lock_file_after_it(self):
        # Windows cannot delete the open lock file, so it goes after release.
        with isolated_state() as root:
            path = linked_device(root)
            seen = []
            real_release = devices.DeviceLock.release

            def release(lock):
                if lock._lock._fd is not None:
                    seen.append(sorted(entry.name for entry in path.iterdir()))
                real_release(lock)

            with mock.patch.object(devices.DeviceLock, "release", release):
                NativeAccess().remove_device(path)
            self.assertEqual(seen, [[".lock"]])
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
