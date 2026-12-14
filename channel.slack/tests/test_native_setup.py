"""Fixed setup guidance with an injected browser opener; nothing is opened."""

from __future__ import annotations

import json
import os
import re
import sys
import unittest
import urllib.parse
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_ACTION_CAPABILITY,
    CHANNEL_SETUP_INSPECT_CAPABILITY,
    validate_channel_setup_payload,
)

from slack_channel import native_open, native_process, native_setup, provider
from slack_channel.native_process import ProcessResult, ProcessUnavailable
from slack_channel.native_setup import (
    APPS_URL,
    SETTINGS_JSON,
    NativeAccess,
    create_app_url,
    inspect_setup,
    perform_setup_action,
)
from tests.doubles import APP_TOKEN, BOT_TOKEN

MANUAL = ("https://api.slack.com/apps", "Create New App", "From a manifest", "app_manifest.json")


class Access:
    def __init__(self, *, supported=True, can_open=True, opens=True, error=None):
        self._supported, self._can_open = supported, can_open
        self._opens, self._error, self.opened = opens, error, []

    def supported(self):
        return self._supported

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


def no_subprocess():
    return (
        mock.patch.object(native_open.subprocess, "Popen", side_effect=AssertionError),
        mock.patch.object(native_process.subprocess, "Popen", side_effect=AssertionError),
    )


class SetupTests(unittest.TestCase):
    def test_setup_is_always_identified_and_only_actions_follow_the_opener(self):
        for supported in (True, False):
            for can_open in (True, False):
                with self.subTest(supported=supported, can_open=can_open):
                    result = inspect(Access(supported=supported, can_open=can_open))
                    self.assertIs(result["supported"], True)
                    self.assertEqual(result["helper_state"], "identified")
                    self.assertEqual(result["settings_json"], SETTINGS_JSON)
                    self.assertEqual({a["available"] for a in result["actions"]}, {can_open})
                    self.assertEqual(
                        [a["id"] for a in result["actions"]], ["create_app", "open_app_settings"]
                    )
                    text = json.dumps(result)
                    for token in (BOT_TOKEN, APP_TOKEN, "xoxb-fixture", "xapp-fixture"):
                        self.assertNotIn(token, text)

    def test_without_an_opener_the_checks_give_the_manual_path(self):
        result = inspect(Access(can_open=False))
        app = check(result, "app")["detail"]
        for part in MANUAL:
            self.assertIn(part, app)
        self.assertIn(f"found at {native_setup.manifest_path()} on the computer", app)
        self.assertIn("cannot open a browser", check(result, "platform")["detail"])
        self.assertEqual(check(result, "platform")["state"], "ready")
        opened = inspect(Access())
        self.assertIn("Use Create Slack app,", check(opened, "app")["detail"])
        self.assertNotIn("From a manifest", check(opened, "app")["detail"])
        self.assertNotIn("cannot open", check(opened, "platform")["detail"])

    def test_an_untested_system_is_reported_but_never_blocks(self):
        result = inspect(Access(supported=False, can_open=False))
        platform = check(result, "platform")
        self.assertEqual((platform["title"], platform["state"]), ("This computer", "unknown"))
        self.assertIn("untested", platform["detail"])
        self.assertEqual(result["helper_state"], "identified")

    def test_the_conversation_check_says_a_listening_conversation_must_pause_first(self):
        # Choosing a conversation is refused while this app listens in this backend.
        detail = check(inspect(Access()), "conversation")["detail"].lower()
        self.assertIn("listening", detail)
        self.assertIn("refused", detail)
        self.assertIn("pause it first", detail)

    def test_wording_never_assumes_a_mac(self):
        texts = []
        for supported in (True, False):
            for can_open in (True, False):
                texts.append(json.dumps(inspect(Access(supported=supported, can_open=can_open))))
        for access in (
            Access(),
            Access(can_open=False),
            Access(opens=False),
            Access(error=ProcessUnavailable("process_timeout", started=True)),
            Access(error=ProcessUnavailable("process_unavailable", started=False)),
        ):
            for action_id in sorted(native_setup.ACTION_IDS):
                texts.append(json.dumps(act(action_id, access)))
        source = Path(native_setup.__file__).read_text()
        for text in (*texts, source):
            self.assertIsNone(re.search(r"\bMac\b|requires macOS|macOS only", text), text[:80])

    def test_create_app_prefills_exactly_the_bundled_manifest(self):
        url = create_app_url()
        prefix = APPS_URL + "?new_app=1&manifest_json="
        self.assertTrue(url.startswith(prefix))
        manifest = json.loads(urllib.parse.unquote(url.removeprefix(prefix)))
        bundled = json.loads(Path(native_setup.__file__).with_name("app_manifest.json").read_text())
        self.assertEqual(manifest, bundled)
        self.assertEqual(
            set(manifest["oauth_config"]["scopes"]["bot"]),
            {"chat:write", "commands", "im:history", "im:read", "users:read"},
        )
        self.assertIs(manifest["settings"]["socket_mode_enabled"], True)
        self.assertEqual(manifest["settings"]["event_subscriptions"]["bot_events"], ["message.im"])
        self.assertEqual([c["command"] for c in manifest["features"]["slash_commands"]], ["/brane"])

    def test_actions_open_only_fixed_slack_pages(self):
        access = Access()
        self.assertEqual(act("create_app", access)["state"], "completed")
        self.assertEqual(act("open_app_settings", access)["state"], "completed")
        self.assertEqual(access.opened, [create_app_url(), APPS_URL])

    def test_without_an_opener_actions_try_nothing_and_give_the_manual_path(self):
        access = Access(can_open=False)
        create = act("create_app", access)
        self.assertEqual((create["state"], create["reason_code"]), ("failed", "opener_unavailable"))
        for part in MANUAL:
            self.assertIn(part, create["message"])
        settings = act("open_app_settings", access)
        self.assertEqual(settings["reason_code"], "opener_unavailable")
        self.assertIn(APPS_URL, settings["message"])
        self.assertEqual(access.opened, [])

    def test_changed_setup_unknown_actions_and_failures_are_explicit(self):
        access = Access()
        self.assertEqual(act("run_shell", access)["reason_code"], "unsupported_setup_action")
        changed = act("create_app", access, '{"transport":"other"}')
        self.assertEqual(changed["reason_code"], "setup_changed")
        refused = act("create_app", Access(opens=False))
        self.assertEqual((refused["state"], refused["reason_code"]), ("failed", "open_unavailable"))
        self.assertIn("From a manifest", refused["message"])
        never_started = Access(error=ProcessUnavailable("process_unavailable", started=False))
        never = act("create_app", never_started)
        self.assertEqual((never["state"], never["reason_code"]), ("failed", "process_unavailable"))
        uncertain = Access(error=ProcessUnavailable("process_timeout", started=True))
        unknown = act("create_app", uncertain)
        self.assertEqual(
            (unknown["state"], unknown["reason_code"]), ("outcome_unknown", "process_timeout")
        )
        self.assertIn("may or may not", unknown["message"])
        self.assertEqual(len(uncertain.opened), 1, "an uncertain open is never repeated")
        self.assertTrue(native_setup._ACTION_LOCK.acquire(blocking=False))
        try:
            self.assertEqual(act("create_app", access)["reason_code"], "setup_busy")
        finally:
            native_setup._ACTION_LOCK.release()
        self.assertEqual(access.opened, [])


def located(file):
    """Pretend native_setup.py lives at `file`; nothing there is read or created."""
    return mock.patch.object(native_setup, "__file__", file)


def located_at_length(length):
    """A location whose manifest path is exactly `length` characters, under no real folder."""
    head = "/nonexistent-branespace-test"
    body = length - len(head) - len("/" + native_setup.MANIFEST_NAME)
    folder = head + "x" * (body % 100) + ("/" + "d" * 99) * (body // 100)
    return located(folder + "/native_setup.py")


class ManualPathTests(unittest.TestCase):
    def texts(self):
        """Every text carrying the manual path, each validated against Core's setup contract."""
        texts = [check(inspect(Access(can_open=False)), "app")["detail"]]
        # The doubles ignore the URL, so the relocated module needs no manifest file.
        with mock.patch.object(native_setup, "create_app_url", return_value=APPS_URL):
            for access in (
                Access(can_open=False),
                Access(opens=False),
                Access(error=ProcessUnavailable("process_timeout", started=True)),
                Access(error=ProcessUnavailable("process_unavailable", started=False)),
            ):
                texts.append(act("create_app", access)["message"])
        return texts

    def test_the_manual_path_names_the_bundled_manifest_file(self):
        path = native_setup.manifest_path()
        expected = Path(native_setup.__file__).resolve().parent / "app_manifest.json"
        self.assertEqual(path, str(expected))
        self.assertTrue(Path(path).is_absolute())
        self.assertTrue(Path(path).is_file())
        for text in self.texts():
            self.assertIn(f"found at {path} on the computer running Branespace", text)
        # Staged with the package, so the path also exists in an installed copy.
        manifest = json.loads((Path(__file__).parents[1] / "plugin.json").read_text("utf-8"))
        self.assertIn("slack_channel/app_manifest.json", manifest["runtime_artifacts"])

    # Windows resolves a rooted path onto the current drive, adding characters.
    @unittest.skipIf(os.name != "posix", "exact lengths of rooted POSIX paths")
    def test_the_longest_shown_path_stays_within_core_limits(self):
        limit = native_setup._MANIFEST_PATH_LIMIT
        with located_at_length(limit):
            path = native_setup.manifest_path()
            texts = self.texts()
        self.assertEqual(len(path), limit)
        for text in texts:
            self.assertIn(path, text)
            self.assertLessEqual(len(text), 2048)
        with located_at_length(limit + 1):
            self.assertIsNone(native_setup.manifest_path())
            texts = self.texts()
        for text in texts:
            self.assertIn("found in its slack_channel folder on the computer", text)
            self.assertNotIn("/nonexistent-branespace-test", text)

    def test_a_path_that_cannot_be_shown_as_plain_text_names_the_file(self):
        for folder in (
            "/nonexistent-branespace-test/evil\u202egpj.exe",  # bidi override
            "/nonexistent-branespace-test/line\nbreak",  # control character
            "/nonexistent-branespace-test/bad\udcffbyte",  # undecodable byte; Core rejects it
        ):
            with self.subTest(folder=ascii(folder)), located(folder + "/native_setup.py"):
                self.assertIsNone(native_setup.manifest_path())
                for text in self.texts():
                    self.assertIn("this plugin's app_manifest.json file, found in its", text)
                    self.assertNotIn("nonexistent-branespace-test", text)

    def test_an_unresolvable_location_names_the_file(self):
        for error in (OSError(40, "Too many levels of symbolic links"), RuntimeError("loop")):
            with (
                self.subTest(error=type(error).__name__),
                mock.patch.object(native_setup.Path, "resolve", side_effect=error),
            ):
                self.assertIsNone(native_setup.manifest_path())
                self.assertIn("found in its slack_channel folder", self.texts()[0])

    def test_unavailable_buttons_point_to_the_manual_steps(self):
        ready = {a["id"]: a["description"] for a in inspect(Access())["actions"]}
        status = inspect(Access(can_open=False))
        manual = {a["id"]: a["description"] for a in status["actions"]}
        for identity in native_setup.ACTION_IDS:
            with self.subTest(action=identity):
                self.assertTrue(ready[identity].startswith("Open api.slack.com"))
                self.assertTrue(
                    manual[identity].startswith(
                        "Unavailable. Setup cannot open a browser on the computer running "
                        "Branespace. "
                    )
                )
                self.assertNotIn("in your browser", manual[identity])
                self.assertNotIn("Open api.slack.com", manual[identity])
        self.assertIn("by following the manual steps under Slack app", manual["create_app"])
        self.assertIn("app_manifest.json", manual["create_app"])
        self.assertEqual(check(status, "app")["title"], "Slack app")
        self.assertIn(native_setup.MANUAL_SETTINGS, manual["open_app_settings"])
        self.assertIn("connections:write", manual["open_app_settings"])


class NativeAccessTests(unittest.TestCase):
    def test_supported_systems_are_macos_linux_and_windows(self):
        for platform, expected in (
            ("darwin", True),
            ("linux", True),
            ("win32", True),
            ("freebsd14", False),
            ("cygwin", False),
        ):
            with (
                self.subTest(platform=platform),
                mock.patch.object(native_setup, "sys", SimpleNamespace(platform=platform)),
            ):
                self.assertIs(NativeAccess().supported(), expected)
        self.assertIs(NativeAccess().supported(), sys.platform in native_setup.SYSTEMS)

    def test_the_real_boundary_delegates_to_the_portable_opener(self):
        with (
            mock.patch.object(native_setup, "opener_available", return_value=False),
            mock.patch.object(native_setup, "open_target", return_value=True) as opened,
        ):
            self.assertIs(NativeAccess().can_open(), False)
            self.assertIs(NativeAccess().open(APPS_URL), True)
        opened.assert_called_once_with(APPS_URL)

    def test_windows_opens_through_the_shell_without_a_subprocess(self):
        seen = []
        first, second = no_subprocess()
        with (
            mock.patch.object(native_open, "_system", return_value="win32"),
            mock.patch.object(native_open.os, "startfile", seen.append, create=True),
            first,
            second,
        ):
            status = inspect(NativeAccess())
            self.assertEqual({a["available"] for a in status["actions"]}, {True})
            self.assertEqual(act("create_app", NativeAccess())["state"], "completed")
            self.assertEqual(act("open_app_settings", NativeAccess())["state"], "completed")
        self.assertEqual(seen, [create_app_url(), APPS_URL])

    def test_windows_shell_refusal_gives_the_manual_path(self):
        def refuse(target):
            raise OSError(1155, "No application is associated")

        with (
            mock.patch.object(native_open, "_system", return_value="win32"),
            mock.patch.object(native_open.os, "startfile", refuse, create=True),
        ):
            result = act("create_app", NativeAccess())
        self.assertEqual((result["state"], result["reason_code"]), ("failed", "open_unavailable"))
        self.assertIn("From a manifest", result["message"])

    def test_headless_linux_is_identified_with_the_manual_path(self):
        first, second = no_subprocess()
        with (
            mock.patch.object(native_open, "_system", return_value="linux"),
            mock.patch.dict(os.environ, {"PATH": "/usr/bin:/bin"}, clear=True),
            first,
            second,
        ):
            status = inspect(NativeAccess())
            result = act("create_app", NativeAccess())
        self.assertEqual(status["helper_state"], "identified")
        self.assertEqual({a["available"] for a in status["actions"]}, {False})
        self.assertIn("From a manifest", check(status, "app")["detail"])
        self.assertEqual(result["reason_code"], "opener_unavailable")

    def test_macos_uses_the_bounded_system_open(self):
        calls = []

        def runner(argv, **kwargs):
            calls.append((argv, kwargs))
            return ProcessResult(0, b"")

        with (
            mock.patch.object(native_open, "_system", return_value="darwin"),
            mock.patch.object(native_setup, "opener_available", return_value=True),
            mock.patch.object(native_open, "run_bounded", runner),
        ):
            self.assertEqual(act("open_app_settings", NativeAccess())["state"], "completed")
        ((argv, options),) = calls
        self.assertEqual(argv, ("/usr/bin/open", APPS_URL))
        self.assertEqual(set(options["environment"]), {"PATH", "HOME", "TMPDIR", "LANG"})

    def test_provider_inspection_on_this_computer_starts_nothing(self):
        first, second = no_subprocess()
        with first, second:
            result = provider.setup_inspect(SimpleNamespace(payload={"schema_version": 1}), None)
        self.assertEqual(result["helper_state"], "identified")
        self.assertEqual(result["settings_json"], SETTINGS_JSON)


if __name__ == "__main__":
    unittest.main()
