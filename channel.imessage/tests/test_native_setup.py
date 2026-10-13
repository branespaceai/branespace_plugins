from __future__ import annotations

import json
import plistlib
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from imessage_channel import native_automation, native_setup
from imessage_channel.native_automation import automation_status, permission
from imessage_channel.native_process import ProcessResult, ProcessUnavailable
from imessage_channel.native_setup import NativeAccess, inspect_setup, perform_setup_action
from imessage_channel.rpc import RpcUnavailable

HELPER = {"helper_path": "/fixture/imsg", "helper_digest": "sha256:" + "a" * 64}


class FakeAccess:
    def __init__(self, helper=HELPER):
        self.current_helper = helper
        self.available_brew = "/fixture/brew"
        self.support = True
        self.calls = []
        self.status = "needs_consent"
        self.install_result = ProcessResult(0, b"")
        self.open_result = ProcessResult(0, b"")

    def supported(self):
        return self.support

    def helper(self):
        return self.current_helper

    def brew(self):
        return self.available_brew

    def require_identity(self, settings):
        self.calls.append(("identity", settings))
        if settings is not None and settings != self.current_helper:
            raise RpcUnavailable("helper_identity_changed")

    def automation(self, *, ask):
        self.calls.append(("automation", ask))
        return self.status

    def open(self, action_id):
        self.calls.append(("open", action_id))
        return self.open_result

    def install(self, brew):
        self.calls.append(("install", brew))
        if isinstance(self.install_result, BaseException):
            raise self.install_result
        self.current_helper = HELPER
        return self.install_result


class SetupTests(unittest.TestCase):
    def test_inspection_has_no_prompt_helper_execution_or_database_read(self):
        access = FakeAccess()
        result = inspect_setup(access=access)
        self.assertEqual(access.calls, [("automation", False)])
        self.assertEqual(json.loads(result["settings_json"]), HELPER)
        self.assertEqual(result["helper_state"], "identified")
        database = next(item for item in result["checks"] if item["id"] == "database")
        self.assertEqual(database["state"], "unknown")
        self.assertNotIn("read_verified", json.dumps(result))

    def test_unsupported_platform_has_no_native_calls(self):
        access = FakeAccess()
        access.support = False
        self.assertFalse(inspect_setup(access=access)["supported"])
        result = perform_setup_action("request_automation", "", access=access)
        self.assertEqual(result["state"], "failed")
        self.assertEqual(access.calls, [])

    def test_missing_helper_offers_install_only_with_homebrew(self):
        access = FakeAccess(None)
        for available in (True, False):
            access.available_brew = "/fixture/brew" if available else None
            result = inspect_setup(access=access)
            self.assertEqual(result["helper_state"], "missing")
            self.assertEqual(result["settings_json"], "")
            install = next(action for action in result["actions"] if action["id"] == "install_helper")
            self.assertEqual(install["available"], available)
        self.assertFalse(any(kind == "install" for kind, _ in access.calls))

    def test_actions_are_fixed_and_settings_closed_before_native_access(self):
        access = FakeAccess()
        for action in ("exec", "sudo", "open_url", "tcc_reset", "install; rm", None, {}):
            result = perform_setup_action(action, "", access=access)
            self.assertEqual(result["state"], "failed")
        for value in ("{}", "null", "[]", '{"helper_path":"a","helper_path":"b"}',
                      json.dumps({**HELPER, "command": "exec"})):
            result = perform_setup_action("open_messages", value, access=access)
            self.assertEqual(result["reason_code"], "invalid_setup_settings")
        self.assertEqual(access.calls, [])

    def test_changed_helper_prevents_action(self):
        access = FakeAccess()
        result = perform_setup_action("request_automation", json.dumps({
            **HELPER, "helper_digest": "sha256:" + "b" * 64,
        }), access=access)
        self.assertEqual(result["reason_code"], "helper_identity_unavailable")
        self.assertEqual(len(access.calls), 1)

    def test_request_is_separate_from_read_and_grants(self):
        access = FakeAccess()
        access.status = "authorized"
        result = perform_setup_action("request_automation", json.dumps(HELPER), access=access)
        self.assertEqual(result["state"], "completed")
        self.assertIn("separate test", result["message"])
        self.assertEqual(access.calls[1:], [("open", "open_messages"), ("automation", True)])

    def test_messages_launch_failure_never_requests_automation(self):
        access = FakeAccess()
        access.open_result = ProcessResult(1, b"private launch diagnostic")
        result = perform_setup_action("request_automation", "", access=access)
        self.assertEqual(result["state"], "failed")
        self.assertEqual(result["reason_code"], "messages_unavailable")
        self.assertIn("could not open Messages", result["message"])
        self.assertNotIn("sign-in", result["message"])
        self.assertNotIn("private launch diagnostic", json.dumps(result))
        self.assertEqual(access.calls, [("identity", None), ("open", "open_messages")])

    def test_denial_is_not_retried_and_timeout_remains_uncertain(self):
        for status, outcome in (("denied", "failed"), ("timed_out", "outcome_unknown"),
                                ("cancelled", "outcome_unknown")):
            access = FakeAccess()
            access.status = status
            result = perform_setup_action("request_automation", "", access=access)
            self.assertEqual(result["state"], outcome)
            self.assertEqual(access.calls.count(("automation", True)), 1)

    def test_opening_privacy_pane_does_not_claim_permission(self):
        access = FakeAccess()
        result = perform_setup_action("open_full_disk_access", "", access=access)
        self.assertEqual(result["reason_code"], "opened")
        self.assertIn("grants no access", result["message"])
        self.assertEqual(access.calls[-1], ("open", "open_full_disk_access"))

    def test_existing_helper_is_never_upgraded(self):
        access = FakeAccess()
        result = perform_setup_action("install_helper", "", access=access)
        self.assertEqual(result["reason_code"], "helper_already_present")
        self.assertFalse(any(kind == "install" for kind, _ in access.calls))

    def test_installation_requires_homebrew_and_captures_possible_effects(self):
        access = FakeAccess(None)
        access.available_brew = None
        result = perform_setup_action("install_helper", "", access=access)
        self.assertEqual(result["reason_code"], "homebrew_missing")
        self.assertFalse(any(kind == "install" for kind, _ in access.calls))
        for operation, outcome in (
            (ProcessResult(0, b""), "completed"),
            (ProcessResult(1, b"private diagnostic"), "outcome_unknown"),
            (ProcessUnavailable("process_timeout", started=True), "outcome_unknown"),
            (ProcessUnavailable("process_unavailable", started=False), "failed"),
        ):
            access = FakeAccess(None)
            access.install_result = operation
            result = perform_setup_action("install_helper", "", access=access)
            self.assertEqual(result["state"], outcome)
            self.assertEqual(access.calls.count(("install", "/fixture/brew")), 1)
            self.assertNotIn("private diagnostic", json.dumps(result))

    def test_concurrent_actions_are_refused(self):
        access = FakeAccess()
        with native_setup._ACTION_LOCK:
            result = perform_setup_action("open_messages", "", access=access)
        self.assertEqual(result["reason_code"], "setup_busy")
        self.assertEqual(access.calls, [])


class NativeAccessTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin", "Requires system Messages app metadata")
    def test_messages_target_matches_supported_macos_system_app(self):
        if not NativeAccess().supported():
            self.skipTest("Requires supported macOS version")
        with Path("/System/Applications/Messages.app/Contents/Info.plist").open("rb") as stream:
            metadata = plistlib.load(stream)
        self.assertEqual(native_automation.MESSAGES_BUNDLE_ID, metadata["CFBundleIdentifier"])

    def test_permission_descriptor_targets_messages_for_status_and_request(self):
        for ask in (False, True):
            with self.subTest(ask=ask):
                objc = Mock()
                objc.objc_getClass.side_effect = lambda value: value
                objc.sel_registerName.side_effect = lambda value: value
                framework = Mock()
                framework.AEDeterminePermissionToAutomateTarget.return_value = 0
                call = Mock(side_effect=[1, 13])
                call_pointer = Mock(return_value=12)
                call_string = Mock(return_value=11)
                call_void = Mock()
                factories = [Mock(return_value=callback) for callback in (
                    call, call_pointer, call_string, call_void,
                )]
                with patch.object(native_automation.sys, "platform", "darwin"), \
                        patch.object(native_automation.ctypes, "CDLL", side_effect=[
                            Mock(), objc, framework,
                        ]), \
                        patch.object(native_automation.ctypes, "CFUNCTYPE", side_effect=factories):
                    self.assertEqual(permission(ask), {"status": "authorized", "code": 0})
                call_string.assert_called_once_with(
                    b"NSString", b"stringWithUTF8String:", b"com.apple.MobileSMS",
                )
                call_pointer.assert_called_once_with(
                    b"NSAppleEventDescriptor", b"descriptorWithBundleIdentifier:", 11,
                )
                wildcard = int.from_bytes(b"****", "big")
                framework.AEDeterminePermissionToAutomateTarget.assert_called_once_with(
                    13, wildcard, wildcard, int(ask),
                )
                call_void.assert_called_once_with(1, b"drain")

    def test_nonmac_permission_worker_never_loads_native_framework(self):
        with patch("imessage_channel.native_automation.sys.platform", "linux"), \
                patch("imessage_channel.native_automation.ctypes.CDLL") as load:
            self.assertEqual(permission(True)["status"], "unsupported")
            load.assert_not_called()

    def test_native_status_codes_and_worker_output_are_validated(self):
        access = NativeAccess()
        for code, expected in ((0, "authorized"), (-1743, "denied"), (-1744, "needs_consent"),
                               (-600, "not_running"), (-1712, "timed_out"), (-128, "cancelled"),
                               (-999, "unknown")):
            self.assertEqual(automation_status(code), expected)
        for stdout, expected in (
            (b'{"status":"authorized","code":0}', "authorized"),
            (b'{"status":"authorized","code":null}', "unavailable"),
            (b'{"status":"authorized","code":-1743}', "unavailable"),
            (b'{"status":"authorized","code":true}', "unavailable"),
            (b'not json', "unavailable"),
        ):
            with patch.object(native_setup, "run_bounded", return_value=ProcessResult(0, stdout)) as run:
                self.assertEqual(access.automation(ask=False), expected)
                self.assertEqual(run.call_args.args[0][-1], "status")
                self.assertEqual(run.call_args.kwargs["timeout"], 8)

    def test_native_request_and_open_use_fixed_argv(self):
        access = NativeAccess()
        with patch.object(native_setup, "run_bounded", return_value=ProcessResult(0, b"{}")) as run:
            access.automation(ask=True)
            self.assertEqual(run.call_args.args[0][-1], "request")
            self.assertEqual(run.call_args.kwargs["timeout"], 120)
            access.open("open_full_disk_access")
            self.assertEqual(run.call_args.args[0], (
                "/usr/bin/open",
                "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles",
            ))
            access.open("open_messages")
            self.assertEqual(run.call_args.args[0], (
                "/usr/bin/open", "-b", "com.apple.MobileSMS",
            ))
            run.reset_mock()
            with self.assertRaises(ValueError):
                access.open("https://untrusted.invalid")
            run.assert_not_called()

    def test_installer_uses_fixed_formula_without_shell_or_privilege_request(self):
        with patch.object(native_setup, "run_bounded", return_value=ProcessResult(0, b"")) as run:
            NativeAccess().install("/fixture/brew")
        self.assertEqual(run.call_args.args, (("/fixture/brew", "install", "steipete/tap/imsg"),))
        self.assertEqual(run.call_args.kwargs["timeout"], 240)
        environment = run.call_args.kwargs["environment"]
        self.assertEqual(environment["HOMEBREW_NO_AUTO_UPDATE"], "1")
        self.assertEqual(environment["NONINTERACTIVE"], "1")
        self.assertEqual(environment["HOMEBREW_NO_INSTALL_UPGRADE"], "1")
        self.assertEqual(environment["HOMEBREW_NO_INSTALL_CLEANUP"], "1")
        self.assertEqual(environment["HOMEBREW_NO_INSTALLED_DEPENDENTS_CHECK"], "1")
        self.assertEqual(environment["HOMEBREW_NO_SUDO"], "1")

    def test_helper_identity_is_rechecked_before_effect(self):
        access = NativeAccess()
        with patch.object(native_setup, "helper_identity", return_value=("/changed", HELPER["helper_digest"])):
            with self.assertRaises(RpcUnavailable):
                access.require_identity(HELPER)
        with patch.object(native_setup, "helper_identity", return_value=tuple(HELPER.values())) as identity:
            access.require_identity(HELPER)
            identity.assert_called_once_with(HELPER["helper_path"])

    def test_diagnostic_response_never_includes_raw_subprocess_errors(self):
        access = FakeAccess()
        access.open = Mock(side_effect=ProcessUnavailable("process_output_limit", started=True))
        result = perform_setup_action("open_messages", "", access=access)
        self.assertEqual(set(result), {"schema_version", "state", "reason_code", "message"})
        self.assertEqual(result["state"], "outcome_unknown")


if __name__ == "__main__":
    unittest.main()
