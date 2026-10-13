"""Provider-owned fixed native setup; no pairing, grants, listening or messages."""

from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path

from . import devices, qr, signal_cli
from .devices import DeviceLock, DeviceUnavailable
from .linking import LinkPage, run_link
from .native_open import open_target, opener_available
from .native_process import ProcessUnavailable, run_bounded
from .routing import note_to_self_label
from .rpc import RpcClient, RpcUnavailable
from .session import REGISTRY
from .signal_cli import DEVICE_NAME, JAVA_MINIMUM, RELEASES, SignalCliUnavailable

_ACTIONS = (
    (
        "install_signal_cli",
        "Install signal-cli",
        "Install signal-cli, an unofficial Signal client, with the existing Homebrew "
        "installation (brew install signal-cli). This downloads and installs software; an "
        "existing signal-cli is never upgraded.",
    ),
    (
        "link_device",
        "Link Signal",
        "Open a private QR code page in your browser, then scan it within about three minutes "
        "in Signal → Settings → Linked devices → Link new device. This computer becomes a "
        "linked device of that Signal account and can read its new messages. Nothing is sent.",
    ),
    (
        "forget_device",
        "Delete local Signal keys",
        "Delete this computer's local Signal keys and data without contacting Signal. Also remove "
        f"{DEVICE_NAME} in Signal → Settings → Linked devices on your phone.",
    ),
)
ACTION_IDS = frozenset(item[0] for item in _ACTIONS)
_SETTINGS_KEYS = ("cli_path", "cli_digest", "device_id")
_ACTION_LOCK = threading.Lock()
_PLATFORMS = {"darwin": "macOS", "linux": "Linux", "win32": "Windows"}
# Homebrew's own prefixes: Apple silicon, Intel, then Linuxbrew's default prefix.
_BREW = {
    "darwin": ("/opt/homebrew/bin/brew", "/usr/local/bin/brew"),
    "linux": ("/home/linuxbrew/.linuxbrew/bin/brew",),
}


def _canonical(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _pairs(values):
    result = {}
    for key, value in values:
        if key in result:
            raise ValueError("invalid_setup_settings")
        result[key] = value
    return result


def parse_settings(value: str) -> dict:
    if value == "":
        return {}
    if type(value) is not str or len(value.encode("utf-8")) > 8192:
        raise ValueError("invalid_setup_settings")
    result = json.loads(value, object_pairs_hook=_pairs)
    if (
        type(result) is not dict
        or not set(result) <= set(_SETTINGS_KEYS)
        or any(type(item) is not str or not item for item in result.values())
        or _canonical(result) != value
    ):
        raise ValueError("invalid_setup_settings")
    return result


class NativeAccess:
    """The computer running Branespace. Tests substitute this boundary; nothing here sends."""

    page_linger = 2.5

    def system(self):
        return sys.platform

    def supported(self):
        return self.system() in _PLATFORMS

    def cli(self):
        return signal_cli.find()

    def brew(self):
        for candidate in _BREW.get(self.system(), ()):
            if Path(candidate).is_file() and os.access(candidate, os.X_OK):
                return str(Path(candidate).resolve(strict=True))
        return None

    def java(self):
        # Only Windows runs java.exe itself; elsewhere signal-cli's own launcher finds Java.
        return signal_cli.find_java() if self.system() == "win32" else None

    def devices(self):
        return devices.scan()

    def busy(self):
        return REGISTRY.busy()

    def install_signal_cli(self, brew):
        environment = dict(os.environ)
        environment.update(
            {
                "HOMEBREW_NO_AUTO_UPDATE": "1",
                "HOMEBREW_NO_ANALYTICS": "1",
                "HOMEBREW_NO_ENV_HINTS": "1",
                "NONINTERACTIVE": "1",
                "HOMEBREW_NO_INSTALL_UPGRADE": "1",
                "HOMEBREW_NO_INSTALL_CLEANUP": "1",
                "HOMEBREW_NO_INSTALLED_DEPENDENTS_CHECK": "1",
                "HOMEBREW_NO_SUDO": "1",
            }
        )
        return run_bounded((brew, "install", "signal-cli"), timeout=240, environment=environment)

    def link_client(self, cli, device):
        return RpcClient(
            signal_cli.link_command(cli, device),
            cwd=str(device),
            env=signal_cli.environment(cli.executable),
            notifications=frozenset(),
        )

    def render_qr(self, uri):
        return qr.png_data_url(uri)

    def opener_available(self):
        return opener_available()

    def open_page(self, path):
        try:
            return open_target(str(path))
        except ProcessUnavailable, ValueError:
            return False

    def create_device(self):
        return devices.create_device()

    def remove_device(self, path):
        # The keys go while the lock is held; the emptied folder and its lock file
        # go after release, since Windows cannot delete a file that is still open.
        with DeviceLock(path).acquire(timeout=0):
            devices.clear_device(path)
        devices.remove_device(path)

    def forget_all(self):
        devices.remove_all()

    def write_identity(self, path, aci, number):
        devices.write_identity(path, aci, number)

    def read_identity(self, path):
        return devices.read_identity(path)


def _check(identity, title, state, detail):
    return {"id": identity, "title": title, "state": state, "detail": detail}


def _state(access):
    """One consistent snapshot of platform, signal-cli and device facts."""
    system, supported = access.system(), access.supported()
    cli = too_old = brew = java = None
    linked, incomplete, device_error, mixed_release, opener = (), (), False, False, False
    if supported:
        try:
            cli, too_old = access.cli()
        except SignalCliUnavailable:
            # Discovery refuses only a Windows release whose lib folder mixes releases.
            mixed_release = True
        brew = access.brew()
        java = access.java()
        try:
            linked, incomplete = access.devices()
        except DeviceUnavailable:
            device_error = True
        opener = access.opener_available()
    return {
        "system": system,
        "supported": supported,
        "cli": cli,
        "too_old": too_old,
        "mixed_release": mixed_release,
        "brew": brew,
        "java": java,
        "linked": linked,
        "incomplete": incomplete,
        "device_error": device_error,
        "opener": opener,
        "busy": access.busy(),
    }


def _settings(state):
    cli = state["cli"]
    if cli is None:
        return {}
    settings = {"cli_path": cli.path, "cli_digest": cli.digest}
    if len(state["linked"]) == 1 and not state["device_error"]:
        settings["device_id"] = state["linked"][0].device_id
    return settings


def _install_hint(state):
    """How to get signal-cli here; nothing is ever installed without the reviewed action."""
    if state["brew"]:
        return "Use Install signal-cli."
    if state["system"] == "darwin":
        return "Install it with Homebrew (brew install signal-cli), then refresh."
    if state["system"] == "linux":
        return (
            f"Install it from {RELEASES} as signal-cli's README describes (the Linux native "
            f"build, or the JVM build with Java {JAVA_MINIMUM} or later), or from your "
            "distribution's packages, then refresh."
        )
    missing = "" if state["java"] else " No Java runtime was found in JAVA_HOME or PATH."
    return (
        f"Download the JVM build (signal-cli-0.14.x.tar.gz or later) from {RELEASES}, "
        f"extract it, add its bin folder to PATH and install Java {JAVA_MINIMUM} or later, "
        f"then refresh.{missing}"
    )


def _update_hint(state):
    if state["brew"]:
        return "(brew upgrade signal-cli)"
    return f"from {RELEASES}"


def _no_opener(state):
    text = (
        "Link Signal is unavailable: setup cannot open the QR code page in a browser on the "
        "computer running Branespace."
    )
    if state["system"] == "linux":
        text += (
            " On Linux that needs a desktop session: start the Core backend with DISPLAY or "
            "WAYLAND_DISPLAY set and xdg-open installed, then refresh."
        )
    return text


def _platform_check(state):
    if not state["supported"]:
        return _check(
            "platform", "This computer", "unavailable", "Signal supports macOS, Linux and Windows."
        )
    detail = f"{_PLATFORMS.get(state['system'], 'This system')} detected."
    if state["system"] == "win32":
        detail += (
            " Windows support is implemented but not yet tested on real Windows. The private "
            "key folder there relies on this user's profile permissions."
        )
    return _check("platform", "This computer", "ready", detail)


def inspect_setup(*, access=None):
    access = access or NativeAccess()
    state = _state(access)
    supported, cli, linked = state["supported"], state["cli"], state["linked"]
    busy = bool(state["busy"])
    device = linked[0] if len(linked) == 1 and not state["device_error"] else None
    settings = _settings(state)
    minimum = ".".join(map(str, signal_cli.MINIMUM))
    if not supported:
        helper_state = "unavailable"
    elif cli is None and (state["too_old"] is not None or state["mixed_release"]):
        helper_state = "incompatible"
    elif cli is not None and device is not None:
        helper_state = "identified"
    else:
        helper_state = "missing"
    if cli is not None:
        java = f" It runs with Java at {cli.executable}." if cli.launcher else ""
        cli_check = _check(
            "signal_cli",
            "signal-cli",
            "ready",
            f"signal-cli {cli.label} found at {cli.path}.{java} Keep it updated; Signal stops "
            "serving old clients. After an update, pair the conversation again.",
        )
    elif state["mixed_release"]:
        cli_check = _check(
            "signal_cli",
            "signal-cli",
            "action_required",
            "A signal-cli release on PATH has more than one signal-cli jar in its lib "
            "folder: releases were extracted over each other, and Java would load a mix of "
            "them. Extract each release into its own folder, keep only one release's bin "
            "folder on PATH, then refresh.",
        )
    elif state["too_old"] is not None:
        found = ".".join(map(str, state["too_old"]))
        cli_check = _check(
            "signal_cli",
            "signal-cli",
            "action_required",
            f"signal-cli {found} is too old. Update to {minimum} or later "
            f"{_update_hint(state)}, then refresh.",
        )
    else:
        cli_check = _check(
            "signal_cli",
            "signal-cli",
            "action_required" if supported else "unavailable",
            f"signal-cli {minimum} or later is required."
            + (" " + _install_hint(state) if supported else ""),
        )
    if state["device_error"] or len(linked) > 1:
        device_check = _check(
            "device",
            "Linked device",
            "action_required",
            "The local Signal keys are unreadable or ambiguous. Use Delete local Signal keys, "
            "then link this computer again.",
        )
    elif device is not None:
        device_check = _check(
            "device",
            "Linked device",
            "ready",
            f"Linked as {DEVICE_NAME} to {device.number or 'a Signal account without a number'}."
            " Check that this is your account. Its keys stay in a private folder on this "
            "computer.",
        )
    else:
        device_check = _check(
            "device",
            "Linked device",
            "action_required" if supported else "unavailable",
            "Not linked. "
            + (
                "Use Link Signal, then scan the code with your phone."
                if state["opener"] or not supported
                else _no_opener(state)
            ),
        )
    connection_check = _check(
        "connection",
        "Signal connection",
        "ready" if busy else "unknown",
        "Connected for a listening conversation."
        if busy
        else "Not checked. Enabling a paired conversation starts signal-cli for this account.",
    )
    conversation_check = _check(
        "conversation",
        note_to_self_label(device.number if device else None),
        "unknown",
        "Pair Note to Self. Start each request there with !brane, and keep disappearing "
        "messages off in Note to Self: disappearing messages are ignored.",
    )
    ready = supported and cli is not None
    has_keys = bool(linked or state["incomplete"] or state["device_error"])
    availability = {
        "install_signal_cli": supported
        and cli is None
        and state["too_old"] is None
        and not state["mixed_release"]
        and bool(state["brew"]),
        "link_device": ready
        and state["opener"]
        and not linked
        and not state["device_error"]
        and not busy,
        "forget_device": supported and has_keys and not busy,
    }
    return {
        "schema_version": 1,
        "supported": supported,
        "helper_state": helper_state,
        "settings_json": _canonical(settings) if settings else "",
        "checks": [
            _platform_check(state),
            cli_check,
            device_check,
            connection_check,
            conversation_check,
        ],
        "actions": [
            {
                "id": identity,
                "title": title,
                "description": detail,
                "available": availability[identity],
            }
            for identity, title, detail in _ACTIONS
        ],
        "message": "Setup never sends messages or enables listening. signal-cli is an unofficial "
        "Signal client; linking lets this computer read the account's new messages.",
    }


def _result(state, code, message):
    return {"schema_version": 1, "state": state, "reason_code": code, "message": message}


def perform_setup_action(action_id, settings_json, *, access=None):
    access = access or NativeAccess()
    if type(action_id) is not str or action_id not in ACTION_IDS:
        return _result("failed", "unsupported_setup_action", "This setup action is unavailable.")
    try:
        settings = parse_settings(settings_json)
    except ValueError, TypeError, UnicodeError:
        return _result("failed", "invalid_setup_settings", "Check setup again before continuing.")
    if not access.supported():
        return _result(
            "failed", "unsupported_platform", "Signal setup requires macOS, Linux or Windows."
        )
    if not _ACTION_LOCK.acquire(blocking=False):
        return _result("failed", "setup_busy", "Another Signal setup action is still running.")
    try:
        state = _state(access)
        # The reviewed identity must still describe this computer exactly.
        if settings != _settings(state):
            return _result(
                "failed", "setup_changed", "Setup changed. Check setup again before continuing."
            )
        if state["busy"] and action_id != "install_signal_cli":
            return _result(
                "failed",
                "conversation_listening",
                "Pause the Signal conversation first, then try again.",
            )
        return {
            "install_signal_cli": _install,
            "link_device": _link,
            "forget_device": _forget,
        }[action_id](access, state)
    except ProcessUnavailable as exc:
        return _result(
            "outcome_unknown" if exc.started else "failed",
            exc.code,
            "The setup operation did not complete reliably. It may already have changed "
            "local software or state. Check setup before retrying.",
        )
    except RpcUnavailable:
        return _result(
            "failed", "signal_cli_start_failed", "signal-cli could not start. Check setup."
        )
    except DeviceUnavailable, SignalCliUnavailable, OSError:
        return _result(
            "failed", "setup_unavailable", "Local Signal setup is unavailable. Check setup again."
        )
    finally:
        _ACTION_LOCK.release()


def _install(access, state):
    if state["cli"] is not None or state["too_old"] is not None:
        return _result(
            "completed",
            "signal_cli_already_present",
            "signal-cli is already installed; nothing was installed or upgraded.",
        )
    if state["brew"] is None:
        return _result(
            "failed",
            "homebrew_missing",
            "Install Homebrew first, then check setup again."
            if state["system"] == "darwin"
            else "Nothing was installed. " + _install_hint(state),
        )
    if access.install_signal_cli(state["brew"]).returncode:
        return _result(
            "outcome_unknown",
            "installation_incomplete",
            "Homebrew did not complete successfully. Software may have changed; check "
            "setup and Homebrew before attempting installation again.",
        )
    cli, _ = access.cli()
    if cli is None:
        return _result(
            "outcome_unknown",
            "installed_signal_cli_unavailable",
            "Homebrew completed, but a supported signal-cli cannot be identified. Check setup.",
        )
    return _result(
        "completed",
        "signal_cli_installed",
        f"signal-cli {cli.label} installed. Next, use Link Signal.",
    )


def _link(access, state):
    cli = state["cli"]
    if cli is None or state["linked"] or state["device_error"]:
        return _result(
            "failed", "setup_changed", "Setup changed. Check setup again before continuing."
        )
    if not state["opener"]:
        return _result("failed", "opener_unavailable", _no_opener(state) + " Nothing was linked.")
    # A folder left by an interrupted link holds no usable account keys.
    for path in state["incomplete"]:
        access.remove_device(path)
    device = access.create_device()
    outcome = None
    try:
        with DeviceLock(device).acquire(timeout=0):
            client = access.link_client(cli, device)
            page = LinkPage(access.open_page)
            try:
                client.open()
                outcome = run_link(client, page, render=access.render_qr)
            finally:
                client.close()
                page.close(linger=access.page_linger)
            if outcome["state"] == "completed":
                try:
                    access.write_identity(device, outcome["aci"], outcome["number"])
                    saved = access.read_identity(device)
                except DeviceUnavailable:
                    saved = None
                if saved != (outcome["aci"], outcome["number"]):
                    outcome = {
                        **outcome,
                        "state": "outcome_unknown",
                        "reason_code": "linked_identity_unavailable",
                        "message": "Linking finished, but the saved identity could not be "
                        "confirmed. Check setup and Signal → Settings → Linked devices.",
                    }
    finally:
        # Only a confirmed link keeps its keys; the phone may still list an uncertain one.
        # A failed cleanup never replaces the link's own outcome, returned or raised.
        kept = outcome is not None and outcome["state"] == "completed"
        removed = kept or _discard(access, device)
    message = outcome["message"]
    if not removed:
        message += " The local link folder could not be deleted; use Delete local Signal keys."
    return _result(outcome["state"], outcome["reason_code"], message)


def _discard(access, device):
    """Delete an unconfirmed link's folder; False when it stays behind.

    Any failure counts: a folder left behind shows in setup, and Delete local
    Signal keys deletes it.
    """
    try:
        access.remove_device(device)
    except Exception:
        return False
    return True


def _forget(access, state):
    access.forget_all()
    return _result(
        "completed",
        "local_keys_deleted",
        f"Local Signal keys were deleted. Remove {DEVICE_NAME} in Signal → Settings → Linked "
        "devices on your phone if it is still listed.",
    )
