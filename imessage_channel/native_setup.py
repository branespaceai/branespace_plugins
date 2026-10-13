"""Provider-owned fixed native setup; no pairing, grants, listening, or messages."""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import sys
import threading
from pathlib import Path

from .native_automation import MESSAGES_BUNDLE_ID, automation_status
from .native_process import ProcessUnavailable, run_bounded
from .rpc import RpcUnavailable
from .transport import helper_identity

_SETTINGS = {
    "open_full_disk_access":
        "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles",
    "open_automation":
        "x-apple.systempreferences:com.apple.preference.security?Privacy_Automation",
}
_ACTIONS = (
    ("install_helper", "Install iMessage helper",
     "Install steipete/tap/imsg with the existing Homebrew installation. "
     "This downloads and installs software; an existing helper is never upgraded."),
    ("open_full_disk_access", "Open Full Disk Access",
     "Open macOS privacy settings. Enable access for the actual Branespace launcher, "
     "then fully quit and reopen that launcher."),
    ("request_automation", "Allow Messages automation",
     "Open Messages and request macOS permission for this launch context. Nothing is sent."),
    ("open_automation", "Open Automation settings",
     "Review Messages automation permission for the actual requesting application."),
    ("open_messages", "Open Messages",
     "Open Messages to check sign-in and create a direct conversation. Nothing is sent."),
)
ACTION_IDS = frozenset(item[0] for item in _ACTIONS)
_ACTION_LOCK = threading.Lock()


def _canonical(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _pairs(values):
    result = {}
    for key, value in values:
        if key in result:
            raise ValueError("invalid_setup_settings")
        result[key] = value
    return result


def _settings(value):
    if value == "":
        return None
    if type(value) is not str or len(value.encode("utf-8")) > 8192:
        raise ValueError("invalid_setup_settings")
    result = json.loads(value, object_pairs_hook=_pairs)
    if (
        type(result) is not dict or set(result) != {"helper_path", "helper_digest"}
        or type(result["helper_path"]) is not str
        or not Path(result["helper_path"]).is_absolute() or "\0" in result["helper_path"]
        or type(result["helper_digest"]) is not str
        or re.fullmatch(r"sha256:[0-9a-f]{64}", result["helper_digest"]) is None
    ):
        raise ValueError("invalid_setup_settings")
    return result


class NativeAccess:
    def supported(self):
        version = platform.mac_ver()[0]
        return sys.platform == "darwin" and bool(version) and version.split(".")[0].isdigit() \
            and int(version.split(".")[0]) >= 14

    def helper(self):
        for candidate in (
            "/opt/homebrew/bin/imsg", "/usr/local/bin/imsg", shutil.which("imsg"),
        ):
            if candidate and Path(candidate).exists():
                path, digest = helper_identity(candidate)
                return {"helper_path": path, "helper_digest": digest}
        return None

    def brew(self):
        for candidate in ("/opt/homebrew/bin/brew", "/usr/local/bin/brew"):
            if Path(candidate).is_file() and os.access(candidate, os.X_OK):
                return str(Path(candidate).resolve(strict=True))
        return None

    def require_identity(self, settings):
        if settings is not None:
            path, digest = helper_identity(settings["helper_path"])
            if path != settings["helper_path"] or digest != settings["helper_digest"]:
                raise RpcUnavailable("helper_identity_changed")

    def automation(self, *, ask):
        result = run_bounded((
            sys.executable, "-B", str(Path(__file__).with_name("native_automation.py")),
            "request" if ask else "status",
        ), timeout=120 if ask else 8, limit=4096)
        try:
            value = json.loads(result.stdout)
            if (
                result.returncode != 0 or type(value) is not dict
                or set(value) != {"status", "code"}
                or not (value["code"] is None or type(value["code"]) is int)
                or value["status"] not in {
                    "authorized", "denied", "needs_consent", "not_running", "timed_out",
                    "cancelled", "unknown", "unsupported", "unavailable",
                }
                or (value["code"] is not None
                    and value["status"] != automation_status(value["code"]))
                or (value["code"] is None
                    and value["status"] not in {"unsupported", "unavailable"})
            ):
                raise ValueError
            return value["status"]
        except (UnicodeError, ValueError, TypeError):
            return "unavailable"

    def open(self, action_id):
        if action_id == "open_messages":
            argv = ("/usr/bin/open", "-b", MESSAGES_BUNDLE_ID)
        elif action_id in _SETTINGS:
            argv = ("/usr/bin/open", _SETTINGS[action_id])
        else:
            raise ValueError("unsupported_setup_action")
        return run_bounded(argv)

    def install(self, brew):
        # No auto update or analytics; stdin is closed and no privilege escalation
        # or shell command is used. Homebrew/formula remain trusted same-user code.
        environment = dict(os.environ)
        environment.update({
            "HOMEBREW_NO_AUTO_UPDATE": "1", "HOMEBREW_NO_ANALYTICS": "1",
            "HOMEBREW_NO_ENV_HINTS": "1", "NONINTERACTIVE": "1",
            "HOMEBREW_NO_INSTALL_UPGRADE": "1", "HOMEBREW_NO_INSTALL_CLEANUP": "1",
            "HOMEBREW_NO_INSTALLED_DEPENDENTS_CHECK": "1", "HOMEBREW_NO_SUDO": "1",
        })
        return run_bounded(
            (brew, "install", "steipete/tap/imsg"), timeout=240, environment=environment,
        )


def _check(identity, title, state, detail):
    return {"id": identity, "title": title, "state": state, "detail": detail}


def inspect_setup(*, access=None):
    access = access or NativeAccess()
    supported = access.supported()
    helper, helper_state, brew, automation = None, "unavailable", None, "unavailable"
    if supported:
        try:
            helper = access.helper()
            helper_state = "identified" if helper else "missing"
            brew = access.brew()
        except (OSError, RpcUnavailable):
            helper_state = "unavailable"
        try:
            automation = access.automation(ask=False)
        except ProcessUnavailable:
            automation = "unavailable"
    automated = automation == "authorized"
    checks = [
        _check("platform", "This Mac", "ready" if supported else "unavailable",
               "macOS 14 or later detected." if supported else "iMessage requires macOS 14 or later."),
        _check("helper", "iMessage helper", "ready" if helper else (
                   "action_required" if supported else "unavailable"
               ),
               "Helper identified and pinned. Conversation compatibility has not been checked."
               if helper else "The helper is missing or cannot be identified."
               + (" Install Homebrew first to enable installation here." if not brew else "")),
        _check("database", "Messages read access", "unknown",
               "Not checked. Choosing a conversation will read bounded chat metadata "
               "through the pinned helper; no history is imported."),
        _check("automation", "Messages automation", "ready" if automated else "action_required",
               "This launch context is authorized. The actual helper send remains a separate test."
               if automated else {
                   "denied": "macOS denied access. Review Automation settings; do not retry blindly.",
                   "needs_consent": "Use Allow Messages automation to request permission.",
                   "not_running": "Open Messages, check sign-in, then request permission.",
               }.get(automation, "Authorization is not verified for this launch context.")),
    ]
    return {
        "schema_version": 1, "supported": supported, "helper_state": helper_state,
        "settings_json": _canonical(helper) if helper else "", "checks": checks,
        "actions": [
            {"id": identity, "title": title, "description": detail,
             "available": supported and (identity != "install_helper" or (
                 helper_state == "missing" and brew is not None
             ))}
            for identity, title, detail in _ACTIONS
        ],
        "message": "Setup does not send messages or enable listening. "
                   "macOS access, conversation selection, and Branespace grants are separate.",
    }


def _result(state, code, message):
    return {"schema_version": 1, "state": state, "reason_code": code, "message": message}


def perform_setup_action(action_id, settings_json, *, access=None):
    access = access or NativeAccess()
    if type(action_id) is not str or action_id not in ACTION_IDS:
        return _result("failed", "unsupported_setup_action", "This setup action is unavailable.")
    try:
        settings = _settings(settings_json)
    except (ValueError, TypeError, UnicodeError):
        return _result("failed", "invalid_setup_settings", "Check setup again before continuing.")
    if not access.supported():
        return _result("failed", "unsupported_platform", "This setup action requires macOS 14 or later.")
    if not _ACTION_LOCK.acquire(blocking=False):
        return _result("failed", "setup_busy", "Another native setup action is still running.")
    try:
        access.require_identity(settings)
        if action_id == "install_helper":
            return _install(access)
        if action_id == "request_automation":
            if access.open("open_messages").returncode:
                return _result("failed", "messages_unavailable",
                               "macOS could not open Messages. Open Messages from Applications, "
                               "then try again. No automation permission was requested.")
            status = access.automation(ask=True)
            if status == "authorized":
                return _result("completed", "automation_authorized",
                               "This launch context can automate Messages. No message was sent; "
                               "the actual helper send remains a separate test.")
            uncertain = status in {"timed_out", "cancelled", "unknown", "unavailable"}
            return _result("outcome_unknown" if uncertain else "failed", "automation_" + status,
                           "Messages automation is not verified. Check the Mac screen and "
                           "Automation settings before checking setup again. Nothing was sent.")
        if access.open(action_id).returncode:
            return _result("failed", "open_unavailable", "Open the requested app or privacy pane manually.")
        return _result("completed", "opened",
                       "Opened the requested app or privacy pane. Opening it grants no access. "
                       "After changing Full Disk Access, fully quit and reopen the actual launcher.")
    except ProcessUnavailable as exc:
        return _result("outcome_unknown" if exc.started else "failed", exc.code,
                       "The setup operation did not complete reliably. It may already have "
                       "changed local software or permission state. Check setup before retrying.")
    except (OSError, RpcUnavailable):
        return _result("failed", "helper_identity_unavailable",
                       "The selected helper changed or is unavailable. Check setup again.")
    finally:
        _ACTION_LOCK.release()


def _install(access):
    if access.helper() is not None:
        return _result("completed", "helper_already_present",
                       "A helper already exists; no installation or upgrade was performed.")
    brew = access.brew()
    if brew is None:
        return _result("failed", "homebrew_missing", "Install Homebrew first, then check setup again.")
    result = access.install(brew)
    if result.returncode:
        return _result("outcome_unknown", "installation_incomplete",
                       "Homebrew did not complete successfully. Software may have changed; "
                       "check setup and Homebrew before attempting installation again.")
    try:
        installed = access.helper()
    except (OSError, RpcUnavailable):
        installed = None
    if installed is None:
        return _result("outcome_unknown", "installed_helper_unavailable",
                       "Homebrew completed, but the helper cannot be identified. Check setup again.")
    return _result("completed", "helper_installed",
                   "Helper installed. Check setup to identify its exact executable before "
                   "selecting a conversation; live compatibility has not yet been verified.")
