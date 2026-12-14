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

from googlechat_channel import native_open, native_process, native_setup
from googlechat_channel.native_process import ProcessResult, ProcessUnavailable
from googlechat_channel.native_setup import (
    CHAT_URL,
    CONFIGURATION_URL,
    SETTINGS_JSON,
    NativeAccess,
    inspect_setup,
    perform_setup_action,
)
from tests.doubles import KEY_2048
from tests.support import on

ROOT = Path(__file__).parents[1]
XDG_OPEN = "/usr/bin/xdg-open"
MAC_OPEN = "/usr/bin/open"
ACTIONS = {"open_chat_configuration": CONFIGURATION_URL, "open_google_chat": CHAT_URL}
CHECKS = [
    "platform",
    "requirements",
    "organization_policy",
    "cloud",
    "key",
    "chat_app",
    "conversation",
]


class Access:
    def __init__(self, *, can_open=True, opens=True, error=None, system="darwin"):
        self._can_open, self._opens, self._error, self.opened = can_open, opens, error, []
        self._system = system

    def system(self):
        return self._system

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


def detail(result, identity):
    return next(check["detail"] for check in result["checks"] if check["id"] == identity)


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
                self.assertEqual([c["id"] for c in result["checks"]], CHECKS)
                self.assertEqual(result["checks"][0]["state"], "ready")
                # Nothing needing the key can be checked here, so it is not claimed.
                self.assertEqual({c["state"] for c in result["checks"][1:]}, {"unknown"})
                self.assertEqual([a["id"] for a in result["actions"]], list(ACTIONS))
                self.assertEqual({a["available"] for a in result["actions"]}, {can_open})
                text = json.dumps(result)
                self.assertNotIn(KEY_2048.splitlines()[1], text)
                self.assertIsNone(re.search(r"\bMac\b", text))
                self.assertEqual(result, inspect(Access(can_open=can_open)))
        self.assertEqual(SETTINGS_JSON, '{"transport":"pubsub_pull"}')

    def test_guidance_names_every_fixed_step(self):
        result = inspect(Access())
        cloud = detail(result, "cloud")
        for command in (
            "gcloud services enable chat.googleapis.com pubsub.googleapis.com",
            "gcloud iam service-accounts create branespace-google-chat",
            "gcloud pubsub topics create branespace-google-chat",
            "--member=serviceAccount:chat-api-push@system.gserviceaccount.com "
            "--role=roles/pubsub.publisher",
            "gcloud pubsub subscriptions create branespace-google-chat "
            "--topic=branespace-google-chat --ack-deadline=10 "
            "--message-retention-duration=10m --expiration-period=never",
            "--member=serviceAccount:branespace-google-chat@PROJECT_ID.iam.gserviceaccount.com "
            "--role=roles/pubsub.subscriber",
            "--role=roles/pubsub.viewer",
            "Cloud Shell",
        ):
            with self.subTest(command=command):
                self.assertIn(command, cloud)
        key = detail(result, "key")
        for words in ("keys create key.json", "keep exactly one", "rm key.json", "clipboard"):
            self.assertIn(words, key)
        chat = detail(result, "chat_app")
        for words in (
            "clear Build this Chat app as a Google Workspace add-on",
            "choose Disable in the dialog",
            "cannot be undone",
            "turn Enable interactive features on",
            "Cloud Pub/Sub",
            "projects/PROJECT_ID/topics/branespace-google-chat",
            "only yourself",
            "never a Google Group",
            "Leave Join spaces and group conversations off",
        ):
            self.assertIn(words, chat)
        policy = detail(result, "organization_policy")
        for words in (
            "3 May 2024",
            "iam.allowedPolicyMemberDomains",
            "iam.managed.disableServiceAccountKeyCreation",
            "administrator",
        ):
            self.assertIn(words, policy)
        self.assertIn("Business or Enterprise", detail(result, "requirements"))
        self.assertIn("dedicated", detail(result, "requirements"))
        self.assertIn("assume every service account", detail(result, "requirements"))
        self.assertIn("attach a subscription", detail(result, "requirements"))
        conversation = detail(result, "conversation")
        self.assertIn("send it any message", conversation)
        self.assertIn("If anyone else has a direct message with the app", conversation)
        self.assertIn("could not be read", conversation)
        self.assertIn("restrict the app's visibility to yourself", conversation)
        self.assertIn("proves nothing", conversation)
        self.assertIn("Send test message", conversation)
        self.assertIn("one computer", conversation)
        self.assertIn("no Google signature", result["message"])
        self.assertIn("stop listening", result["message"])
        self.assertIn("also sees that code in your reply", result["message"])

    def test_the_key_goes_to_the_vault_core_has_on_each_system(self):
        mac = detail(inspect(Access(system="darwin")), "key")
        self.assertIn("key field on this page", mac)
        self.assertIn("delete the file and clear the clipboard", mac)
        self.assertNotIn("env:", mac)
        # Core writes to its credential vault on Windows and Linux too; where that vault cannot
        # take the key, a read-only env: reference set for the backend alone is the fallback.
        for system in ("linux", "win32"):
            with self.subTest(system=system):
                result = inspect(Access(system=system))
                key = detail(result, "key")
                self.assertIn("key field on this page", key)
                self.assertIn("Once the key is saved, delete the file and clear the clipboard", key)
                self.assertIn("If the field cannot save the key", key)
                # The failed paste left the key on the clipboard, so the fallback clears it too.
                fallback = key.lower().split("if the field cannot save the key", 1)[1]
                self.assertIn("clear the clipboard", fallback)
                self.assertIn("still holds the key", fallback)
                self.assertIn("add env:GOOGLE_CHAT_KEY under System > Settings > Connections", key)
                self.assertIn("in that one process" if system == "win32" else "execs only", key)
                self.assertIn("Delete every other copy", key)
                self.assertIn("Programs running as your user", key)
                self.assertIn("helpers Branespace starts", key)
                self.assertIn("weaker custody than the vault", key)
                self.assertNotIn("no writable credential vault", key)
                self.assertNotIn("macOS", key)
                self.assertNotIn("computer resource", detail(result, "platform"))
        linux = detail(inspect(Access(system="linux")), "key")
        for fact in ("Secret Service", "default collection unlocked", "libsecret"):
            self.assertIn(fact, linux)
        self.assertIn("Branespace never starts or unlocks it", linux)
        self.assertIn("chmod 600", linux)
        self.assertIn("Never use a systemd Environment= line", linux)
        self.assertIn("shell profile", linux)
        self.assertNotIn("PowerShell", linux)
        windows = detail(inspect(Access(system="win32")), "key")
        self.assertIn("which Windows encrypts for your account", windows)
        self.assertIn("(Get-Content -Raw FILE).Trim()", windows)
        self.assertIn("Never use setx", windows)
        self.assertNotIn("systemd", windows)
        self.assertNotIn("Secret Service", windows)
        other = detail(inspect(Access(system="freebsd14")), "key")
        self.assertIn("no writable credential vault on this system", other)
        self.assertIn("chmod 600", other)
        self.assertIn("add env:GOOGLE_CHAT_KEY under System > Settings > Connections", other)
        self.assertNotIn("key field on this page", other)
        self.assertNotIn("computer resource", detail(inspect(Access()), "platform"))

    def test_without_an_opener_the_page_shows_the_addresses(self):
        manual = inspect(Access(can_open=False))
        for action in manual["actions"]:
            self.assertIn(ACTIONS[action["id"]] + " yourself", action["description"])
        self.assertIn(CONFIGURATION_URL + " yourself", detail(manual, "chat_app"))
        self.assertIn(CHAT_URL + " yourself", detail(manual, "conversation"))
        opener = inspect(Access(can_open=True))
        self.assertIn("use Open Chat API configuration", detail(opener, "chat_app"))
        self.assertIn("use Open Google Chat", detail(opener, "conversation"))
        for action in opener["actions"]:
            self.assertIn("Nothing is sent from this computer", action["description"])

    def test_each_action_opens_only_its_fixed_page(self):
        for action_id, url in ACTIONS.items():
            with self.subTest(action=action_id):
                access = Access()
                result = act(action_id, access)
                self.assertEqual((result["state"], result["reason_code"]), ("completed", "opened"))
                self.assertEqual(access.opened, [url])
        self.assertEqual(
            CONFIGURATION_URL,
            "https://console.cloud.google.com/apis/api/chat.googleapis.com/hangouts-chat",
        )
        self.assertEqual(CHAT_URL, "https://chat.google.com/")

    def test_no_opener_refuses_before_opening_and_names_the_address(self):
        access = Access(can_open=False)
        result = act("open_google_chat", access)
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "opener_unavailable"))
        self.assertIn(CHAT_URL, result["message"])
        self.assertEqual(access.opened, [])

    def test_changed_setup_unknown_actions_and_failures_are_explicit(self):
        access = Access()
        self.assertEqual(act("create_topic", access)["reason_code"], "unsupported_setup_action")
        self.assertEqual(
            act("open_google_chat", access, '{"transport":"push"}')["reason_code"], "setup_changed"
        )
        refused = act("open_google_chat", Access(opens=False))
        self.assertEqual((refused["state"], refused["reason_code"]), ("failed", "open_unavailable"))
        self.assertIn(CHAT_URL, refused["message"])
        uncertain = Access(error=ProcessUnavailable("process_timeout", started=True))
        result = act("open_chat_configuration", uncertain)
        self.assertEqual(
            (result["state"], result["reason_code"]), ("outcome_unknown", "process_timeout")
        )
        self.assertIn(CONFIGURATION_URL, result["message"])
        self.assertEqual(uncertain.opened, [CONFIGURATION_URL])  # One attempt, never retried.
        unstarted = Access(error=ProcessUnavailable("process_unavailable", started=False))
        self.assertEqual(act("open_google_chat", unstarted)["state"], "failed")
        self.assertEqual(access.opened, [])
        self.assertTrue(native_setup._ACTION_LOCK.acquire(blocking=False))
        try:
            self.assertEqual(act("open_google_chat", access)["reason_code"], "setup_busy")
        finally:
            native_setup._ACTION_LOCK.release()

    def test_runtime_sources_use_no_other_opener_or_mac_wording(self):
        for path in sorted((ROOT / "googlechat_channel").glob("*.py")):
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
        private = sorted(n for n in vars(native_open) if n.startswith("_") and n[1] != "_")
        self.assertIn("_xdg_open", private)
        for path in sorted((ROOT / "googlechat_channel").glob("*.py")):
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

    def system(self, name):
        return mock.patch.object(native_setup.sys, "platform", name)

    def test_macos_opens_with_absolute_open_through_the_bounded_runner(self):
        calls = []

        def runner(argv, **options):
            calls.append((argv, options))
            return ProcessResult(0, b"")

        with (
            on("darwin"),
            self.system("darwin"),
            mac_open(True),
            mock.patch.object(native_open, "run_bounded", runner),
        ):
            result = inspect(None)
            self.assertIs(result["actions"][0]["available"], True)
            self.assertIn("key field on this page", detail(result, "key"))
            opened = act("open_chat_configuration", None)
        self.assertEqual(opened["state"], "completed")
        [(argv, options)] = calls
        self.assertEqual(argv, (MAC_OPEN, CONFIGURATION_URL))
        self.assertEqual(set(options["environment"]), {"PATH", "HOME", "TMPDIR", "LANG"})

    def test_headless_linux_is_identified_and_shows_the_addresses(self):
        first, second = no_processes()
        with on("linux"), self.system("linux"), desktop(), first, second:
            result = inspect(None)
            action = act("open_google_chat", None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertEqual({a["available"] for a in result["actions"]}, {False})
        self.assertIn(CHAT_URL, result["actions"][1]["description"])
        self.assertIn("env:GOOGLE_CHAT_KEY", detail(result, "key"))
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
            self.system("linux"),
            desktop(DISPLAY=":0"),
            mock.patch.object(native_open, "_xdg_open", return_value=XDG_OPEN),
            mock.patch.object(native_open.subprocess, "Popen", popen),
        ):
            self.assertIs(inspect(None)["actions"][1]["available"], True)
            result = act("open_google_chat", None)
        self.assertEqual(result["state"], "completed")
        [(argv, options)] = spawned
        self.assertEqual(argv, (XDG_OPEN, CHAT_URL))
        self.assertIs(options["start_new_session"], True)
        self.assertNotIn("shell", options)

    def test_windows_opens_through_the_shell_without_a_subprocess(self):
        seen = []
        first, second = no_processes()
        with (
            on("win32"),
            self.system("win32"),
            mock.patch.object(os, "startfile", seen.append, create=True),
            first,
            second,
        ):
            result = inspect(None)
            self.assertIs(result["actions"][0]["available"], True)
            self.assertIn("env:GOOGLE_CHAT_KEY", detail(result, "key"))
            opened = act("open_chat_configuration", None)
        self.assertEqual(opened["state"], "completed")
        self.assertEqual(seen, [CONFIGURATION_URL])

    def test_windows_shell_refusal_is_reported_once(self):
        seen = []

        def refuse(target):
            seen.append(target)
            raise OSError(1155, "No application is associated")

        first, second = no_processes()
        with on("win32"), mock.patch.object(os, "startfile", refuse, create=True), first, second:
            result = act("open_google_chat", None)
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "open_unavailable"))
        self.assertEqual(seen, [CHAT_URL])

    def test_unknown_systems_stay_identified_without_an_opener(self):
        first, second = no_processes()
        with on("freebsd14"), self.system("freebsd14"), first, second:
            result = inspect(None)
            action = act("open_google_chat", None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertEqual({a["available"] for a in result["actions"]}, {False})
        self.assertEqual(action["reason_code"], "opener_unavailable")


if __name__ == "__main__":
    unittest.main()
