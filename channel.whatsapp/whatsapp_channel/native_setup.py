"""Provider-owned fixed native setup; no pairing, grants, listening or messages."""

from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path

from . import devices, helper
from .devices import DeviceLock, DeviceUnavailable
from .helper import HelperUnavailable
from .linking import LINK_NOTIFICATIONS, LOGOUT_NOTIFICATIONS, LinkPage, run_link, run_logout
from .native_open import open_target, opener_available
from .native_process import ProcessUnavailable, run_bounded
from .routing import phone_label
from .rpc import RpcClient, RpcUnavailable
from .session import REGISTRY

_ACTIONS = (
    (
        "install_node",
        "Install Node.js",
        "Install Node.js with the existing Homebrew installation (brew install node), on macOS or "
        "on Linux with Homebrew. This downloads and installs software; an existing Node.js is "
        "never upgraded.",
    ),
    (
        "install_helper",
        "Install WhatsApp helper",
        "Download the helper's locked packages (Baileys 7.0.0-rc14, an unofficial WhatsApp client, "
        "and its pinned dependencies) with npm into a private folder. Package install scripts are "
        "disabled. Nothing connects to WhatsApp.",
    ),
    (
        "link_device",
        "Link WhatsApp",
        "Open a private QR code page in your browser, then scan it within about three minutes in "
        "WhatsApp → Settings → Linked devices → Link a device. This computer becomes a linked "
        "device of that WhatsApp account. Nothing is sent.",
    ),
    (
        "unlink_device",
        "Unlink this computer",
        "Connect once to WhatsApp to remove this computer from the account's linked devices, then "
        "delete its local keys. Pause the WhatsApp conversation first.",
    ),
    (
        "forget_device",
        "Delete local WhatsApp keys",
        "Delete this computer's local WhatsApp device keys without contacting WhatsApp. Also remove "
        "the device in WhatsApp → Linked devices on your phone.",
    ),
)
ACTION_IDS = frozenset(item[0] for item in _ACTIONS)
_SETTINGS_KEYS = ("node_path", "node_digest", "helper_digest", "device_id")
_ACTION_LOCK = threading.Lock()
_PLATFORMS = {"darwin": "macOS", "linux": "Linux", "win32": "Windows"}
_NODE_HINTS = {
    "darwin": "Install it from nodejs.org or with Homebrew, then refresh.",
    "linux": "Install it from nodejs.org or with a version manager such as nvm, then refresh. "
    "Distribution packages are often older.",
    "win32": "Install it from nodejs.org or with winget install OpenJS.NodeJS.LTS, then refresh.",
}
_UNCHECKED = "Not checked on this operating system."
_UNSUPPORTED = "WhatsApp setup supports macOS, Linux and Windows only."
_NO_OPENER = (
    "Linking shows a QR code page in a browser on the computer running Branespace, "
    "and no way to open one was found there."
)
_OPENER_HINTS = {
    "linux": " Run the Branespace backend inside a desktop session, where DISPLAY or "
    "WAYLAND_DISPLAY is set and xdg-open is installed, then check setup again.",
}
_FOLDER_KEPT = (
    " The unfinished device folder could not be deleted: use Delete local WhatsApp keys "
    "before linking again."
)


def _system() -> str:
    """The running OS; tests replace this seam to exercise another OS's branch."""
    return sys.platform


def _brew_candidates(system: str) -> tuple[Path, ...]:
    if system == "darwin":
        return Path("/opt/homebrew/bin/brew"), Path("/usr/local/bin/brew")
    if system == "linux":
        # Homebrew on Linux: the shared prefix, then the older per-user one.
        return (
            Path("/home/linuxbrew/.linuxbrew/bin/brew"),
            Path.home() / ".linuxbrew" / "bin" / "brew",
        )
    return ()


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
    """The real computer. Tests substitute this boundary; nothing here sends a message."""

    page_linger = 2.5

    def system(self):
        return _system()

    def supported(self):
        return self.system() in _PLATFORMS

    def node(self):
        return helper.find_node()

    def brew(self):
        for candidate in _brew_candidates(self.system()):
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate.resolve(strict=True))
        return None

    def npm(self, node):
        return helper.npm_cli(node) is not None

    def opener(self):
        return opener_available()

    def identity(self, node):
        return helper.identity(node)

    def devices(self):
        return devices.scan()

    def busy(self):
        return REGISTRY.busy()

    def install_node(self, brew):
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
        return run_bounded((brew, "install", "node"), timeout=240, environment=environment)

    def install_helper(self, node):
        return helper.install(node)

    def helper_client(self, current, mode, device):
        return RpcClient(
            helper.command(current, mode, device),
            cwd=current.helper_dir,
            env=helper.environment(current.node_path),
            notifications=LINK_NOTIFICATIONS if mode == "link" else LOGOUT_NOTIFICATIONS,
        )

    def open_page(self, path):
        # A late or refused opener fails only this attempt: nothing links before a scan.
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

    def read_identity(self, path):
        return devices.read_identity(path)


def _check(identity, title, state, detail):
    return {"id": identity, "title": title, "state": state, "detail": detail}


def _platform_check(system, supported):
    if not supported:
        return _check("platform", "This computer", "unavailable", _UNSUPPORTED)
    detail = f"{_PLATFORMS[system]} detected."
    if system == "win32":
        detail += " Windows support is implemented but not yet tested on a real Windows computer."
    return _check("platform", "This computer", "ready", detail)


def _state(access):
    """One consistent snapshot of platform, Node.js, helper and device facts."""
    system = access.system()
    supported = access.supported()
    node = too_old = current = brew = None
    npm = helper_error = opener = False
    linked, incomplete, device_error = (), (), False
    if supported:
        node, too_old = access.node()
        brew = access.brew()
        opener = access.opener()
        if node is not None:
            npm = access.npm(node)
            try:
                current = access.identity(node)
            except HelperUnavailable:
                helper_error = True
        try:
            linked, incomplete = access.devices()
        except DeviceUnavailable:
            device_error = True
    return {
        "system": system,
        "supported": supported,
        "node": node,
        "too_old": too_old,
        "brew": brew,
        "npm": npm,
        "opener": opener,
        "helper": current,
        "helper_error": helper_error,
        "linked": linked,
        "incomplete": incomplete,
        "device_error": device_error,
        "busy": access.busy(),
    }


def _settings(state):
    node, current = state["node"], state["helper"]
    if node is None:
        return {}
    settings = {"node_path": node.path, "node_digest": node.digest}
    if current is not None:
        settings["helper_digest"] = current.helper_digest
        if len(state["linked"]) == 1 and not state["device_error"]:
            settings["device_id"] = state["linked"][0].device_id
    return settings


def inspect_setup(*, access=None):
    access = access or NativeAccess()
    state = _state(access)
    supported, node, current = state["supported"], state["node"], state["helper"]
    linked, busy = state["linked"], bool(state["busy"])
    device = linked[0] if len(linked) == 1 and not state["device_error"] else None
    settings = _settings(state)
    if not supported:
        helper_state = "unavailable"
    elif node is None and state["too_old"] is not None:
        helper_state = "incompatible"
    elif node is not None and current is not None and device is not None:
        helper_state = "identified"
    else:
        helper_state = "missing"
    hint = _NODE_HINTS.get(state["system"], "")
    if not supported:
        node_check = _check("node", "Node.js", "unavailable", _UNCHECKED)
    elif node is not None:
        node_check = _check(
            "node", "Node.js", "ready", f"Node.js {node.label} found at {node.path}."
        )
    elif state["too_old"] is not None:
        version = ".".join(map(str, state["too_old"]))
        node_check = _check(
            "node",
            "Node.js",
            "action_required",
            f"Node.js {version} is too old; 22.13 or later is required. {hint}",
        )
    else:
        node_check = _check(
            "node",
            "Node.js",
            "action_required",
            "Node.js 22.13 or later is required. "
            + ("Use Install Node.js." if state["brew"] else hint),
        )
    if not supported:
        helper_check = _check("helper", "WhatsApp helper", "unavailable", _UNCHECKED)
    elif current is not None:
        helper_check = _check(
            "helper",
            "WhatsApp helper",
            "ready",
            "Installed and pinned. It connects to WhatsApp only when you link "
            "this computer or a paired conversation is listening.",
        )
    elif node is not None and not state["npm"]:
        helper_check = _check(
            "helper",
            "WhatsApp helper",
            "unavailable",
            "npm was not found beside this Node.js installation."
            + (
                " Some Linux distributions ship it as a separate npm package."
                if state["system"] == "linux"
                else ""
            ),
        )
    elif node is None:
        helper_check = _check(
            "helper",
            "WhatsApp helper",
            "action_required",
            "Not installed for this plugin release. It can be installed once Node.js 22.13 "
            "or later is found.",
        )
    else:
        helper_check = _check(
            "helper",
            "WhatsApp helper",
            "action_required",
            "Not installed for this plugin release. Use Install WhatsApp helper."
            if not state["helper_error"]
            else "The installed helper folder is unreadable. Install the helper again.",
        )
    if not supported:
        device_check = _check("device", "Linked device", "unavailable", _UNCHECKED)
    elif state["device_error"] or len(linked) > 1:
        device_check = _check(
            "device",
            "Linked device",
            "action_required",
            "The local WhatsApp keys are unreadable or ambiguous. Use Delete local "
            "WhatsApp keys, then link this computer again.",
        )
    elif device is not None:
        device_check = _check(
            "device",
            "Linked device",
            "ready",
            f"Linked to {phone_label(device.account)}. Check that this is your "
            "account. Its keys stay in a private folder on this computer.",
        )
    elif not state["opener"]:
        device_check = _check(
            "device",
            "Linked device",
            "unavailable",
            "Not linked. " + _NO_OPENER + _OPENER_HINTS.get(state["system"], ""),
        )
    else:
        device_check = _check(
            "device",
            "Linked device",
            "action_required",
            "Not linked. Use Link WhatsApp, then scan the code with your phone."
            if node is not None and current is not None
            else "Not linked. Link WhatsApp is offered once Node.js and the WhatsApp helper "
            "are ready.",
        )
    connection_check = _check(
        "connection",
        "WhatsApp connection",
        "ready" if busy else "unknown",
        "Connected for a listening conversation."
        if busy
        else "Not checked. Enabling a paired conversation connects this computer and verifies "
        "the account.",
    )
    ready = supported and node is not None
    has_keys = bool(linked or state["incomplete"] or state["device_error"])
    availability = {
        "install_node": supported
        and node is None
        and state["too_old"] is None
        and bool(state["brew"]),
        "install_helper": ready and current is None and state["npm"] and not busy,
        "link_device": ready
        and current is not None
        and state["opener"]
        and not linked
        and not state["device_error"]
        and not busy,
        "unlink_device": ready and current is not None and device is not None and not busy,
        "forget_device": supported and has_keys and not busy,
    }
    return {
        "schema_version": 1,
        "supported": supported,
        "helper_state": helper_state,
        "settings_json": _canonical(settings) if settings else "",
        "checks": [
            _platform_check(state["system"], supported),
            node_check,
            helper_check,
            device_check,
            connection_check,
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
        "message": "Setup never sends messages or enables listening. Baileys is an unofficial "
        "WhatsApp client; WhatsApp may restrict accounts that use one.",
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
        return _result("failed", "unsupported_platform", _UNSUPPORTED)
    if not _ACTION_LOCK.acquire(blocking=False):
        return _result("failed", "setup_busy", "Another WhatsApp setup action is still running.")
    try:
        state = _state(access)
        # The reviewed identity must still describe this computer exactly.
        if settings != _settings(state):
            return _result(
                "failed", "setup_changed", "Setup changed. Check setup again before continuing."
            )
        if state["busy"] and action_id != "install_node":
            return _result(
                "failed",
                "conversation_listening",
                "Pause the WhatsApp conversation first, then try again.",
            )
        return {
            "install_node": _install_node,
            "install_helper": _install_helper,
            "link_device": _link,
            "unlink_device": _unlink,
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
            "failed", "helper_start_failed", "The WhatsApp helper could not start. Check setup."
        )
    except DeviceUnavailable, HelperUnavailable, OSError:
        return _result(
            "failed", "setup_unavailable", "Local WhatsApp setup is unavailable. Check setup again."
        )
    finally:
        _ACTION_LOCK.release()


def _install_node(access, state):
    if state["node"] is not None or state["too_old"] is not None:
        return _result(
            "completed",
            "node_already_present",
            "Node.js is already installed; nothing was installed or upgraded.",
        )
    if state["brew"] is None:
        return _result(
            "failed",
            "homebrew_missing",
            "Install Homebrew or Node.js first, then check setup again.",
        )
    if access.install_node(state["brew"]).returncode:
        return _result(
            "outcome_unknown",
            "installation_incomplete",
            "Homebrew did not complete successfully. Software may have changed; check "
            "setup and Homebrew before attempting installation again.",
        )
    node, _ = access.node()
    if node is None:
        return _result(
            "outcome_unknown",
            "installed_node_unavailable",
            "Homebrew completed, but a supported Node.js cannot be identified. Check setup again.",
        )
    return _result(
        "completed", "node_installed", f"Node.js {node.label} installed. Check setup to continue."
    )


def _install_helper(access, state):
    if state["node"] is None:
        return _result("failed", "node_missing", "Install Node.js 22.13 or later first.")
    if state["helper"] is not None:
        return _result(
            "completed",
            "helper_already_present",
            "The helper for this release is already installed; nothing was changed.",
        )
    outcome, code = access.install_helper(state["node"])
    return _result(
        outcome,
        code,
        {
            "completed": "WhatsApp helper installed and pinned. Next, use Link WhatsApp.",
            "failed": "The helper was not installed. Check setup and try again.",
        }.get(
            outcome,
            "npm did not finish reliably. Packages may have been downloaded; check setup "
            "before installing again.",
        ),
    )


def _saved_identity(access, device):
    try:
        return access.read_identity(device)
    except DeviceUnavailable:
        return None


def _discarded(access, device):
    """Delete an unfinished link's folder; False when its removal is unconfirmed."""
    try:
        access.remove_device(device)
    except DeviceUnavailable, OSError:
        return False
    return True


def _link(access, state):
    current = state["helper"]
    if current is None or state["linked"] or state["device_error"]:
        return _result(
            "failed", "setup_changed", "Setup changed. Check setup again before continuing."
        )
    if not state["opener"]:
        return _result("failed", "link_page_unavailable", _NO_OPENER + " No device was linked.")
    # A folder left by an interrupted link holds no usable account keys.
    for path in state["incomplete"]:
        access.remove_device(path)
    device = access.create_device()
    outcome = None
    try:
        with DeviceLock(device).acquire(timeout=0):
            client = access.helper_client(current, "link", device)
            page = LinkPage(access.open_page)
            try:
                client.open()
                outcome = run_link(client, page)
            finally:
                client.close()
                page.close(linger=access.page_linger)
        if outcome["state"] == "completed" and _saved_identity(access, device) != (
            outcome["account"],
            outcome["lid"],
        ):
            outcome = {
                **outcome,
                "state": "outcome_unknown",
                "reason_code": "linked_identity_unavailable",
                "message": "Linking finished, but the saved device identity could not be "
                "confirmed. Check setup and WhatsApp → Linked devices.",
            }
    finally:
        # An unfinished link keeps no keys. A failed removal is reported beside the
        # link's own outcome, or dropped behind an error already on its way; it
        # never replaces either.
        kept = (outcome is None or outcome["state"] != "completed") and not _discarded(
            access, device
        )
    message = outcome["message"] + (_FOLDER_KEPT if kept else "")
    return _result(outcome["state"], outcome["reason_code"], message)


def _unlink(access, state):
    current, device = state["helper"], state["linked"][0] if len(state["linked"]) == 1 else None
    if current is None or device is None:
        return _result(
            "failed", "setup_changed", "Setup changed. Check setup again before continuing."
        )
    with DeviceLock(device.path).acquire(timeout=0):
        client = access.helper_client(current, "logout", device.path)
        try:
            client.open()
            confirmed = run_logout(client)
        finally:
            client.close()
    if confirmed is not True:
        return _result(
            "outcome_unknown",
            "unlink_unconfirmed",
            "WhatsApp did not confirm the removal. The local keys were kept. Check "
            "WhatsApp → Linked devices before trying again.",
        )
    access.remove_device(device.path)
    return _result(
        "completed",
        "device_unlinked",
        "WhatsApp removed this computer from its linked devices, and the local keys were deleted.",
    )


def _forget(access, state):
    access.forget_all()
    return _result(
        "completed",
        "local_keys_deleted",
        "Local WhatsApp keys were deleted. Remove this computer in WhatsApp → Linked devices "
        "on your phone if it is still listed.",
    )
