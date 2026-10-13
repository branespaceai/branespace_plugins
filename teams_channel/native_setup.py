"""Fixed Teams setup guidance; never reads messages, handles the secret or sends.

Setup needs nothing native: the listener is plain Python, so setup is identified on
every system. Only opening the Developer Portal depends on the computer, as
native_open.opener_available() reports; where there is no opener, the guidance
names the address instead.
"""

from __future__ import annotations

import json
import sys
import threading

from .ingress import PORT
from .native_open import open_target, opener_available
from .native_process import ProcessUnavailable
from .routing import TRANSPORT

SETTINGS_JSON = json.dumps({"transport": TRANSPORT}, separators=(",", ":"))
DEVELOPER_PORTAL_URL = "https://dev.teams.microsoft.com/bots"
DEV_TUNNEL_DOCS_URL = "https://learn.microsoft.com/azure/developer/dev-tunnels/get-started"
# Microsoft's documented installers, from the Dev Tunnels quickstart on Microsoft Learn.
DEV_TUNNEL_INSTALL = {
    "darwin": ("macOS", "brew install --cask devtunnel"),
    "win32": ("Windows", "winget install Microsoft.devtunnel"),
    "linux": ("Linux", "curl -sL https://aka.ms/DevTunnelCliInstall | bash"),
}
_ACTIONS = (
    (
        "open_developer_portal",
        "Open Teams Developer Portal",
        f"Open the Teams Developer Portal's bot management ({DEVELOPER_PORTAL_URL}) in your "
        "browser to create a bot for your organization only, add a client secret and set its "
        "messaging endpoint. Nothing is sent from this computer.",
    ),
)
ACTION_IDS = frozenset(item[0] for item in _ACTIONS)
_ACTION_LOCK = threading.Lock()


class NativeAccess:
    """This computer. Tests substitute this boundary."""

    def system(self):
        return sys.platform

    def can_open(self):
        """Whether native_open has an opener here; starts nothing. Nothing else is native."""
        return opener_available()

    def open(self, url):
        return open_target(url)


def _check(identity, title, state, detail):
    return {"id": identity, "title": title, "state": state, "detail": detail}


def _install_hint(system):
    if system not in DEV_TUNNEL_INSTALL:
        return f"see {DEV_TUNNEL_DOCS_URL}"
    name, command = DEV_TUNNEL_INSTALL[system]
    return f"on {name}: {command}"


def _manual_open(system):
    hint = f"Open {DEVELOPER_PORTAL_URL} in your browser."
    if system == "linux":
        hint += (
            " On Linux, Branespace opens pages only with xdg-open within a graphical desktop "
            "session."
        )
    return hint


def inspect_setup(*, access=None):
    access = access or NativeAccess()
    system, opener = access.system(), access.can_open()
    return {
        "schema_version": 1,
        "supported": True,
        "helper_state": "identified",
        "settings_json": SETTINGS_JSON,
        "checks": [
            _check(
                "platform",
                "This computer",
                "ready",
                "The built-in Teams listener needs no helper installation."
                + (
                    ""
                    if opener
                    else " Branespace cannot open a browser here. " + _manual_open(system)
                ),
            ),
            _check(
                "bot",
                "Teams bot",
                "unknown",
                f"Not checked. In the Developer Portal ({DEVELOPER_PORTAL_URL}), create a bot for "
                "your organization only (single tenant) and add a client secret. Set its endpoint "
                "to your tunnel URL followed by /api/messages, add the bot to a Teams app with the "
                "personal scope, and install the app for yourself. Your tenant may require an "
                "administrator.",
            ),
            _check(
                "tunnel",
                "Dev Tunnel",
                "unknown",
                f"Install Microsoft's devtunnel tool ({_install_hint(system)}), then run once "
                "in a terminal on this computer: devtunnel user login, devtunnel create -a, "
                f"devtunnel port create -p {PORT}. Keep devtunnel host "
                "running while you use Teams. Anyone who learns its URL can reach the listener "
                "on this computer, which exists only while inspecting or listening and accepts "
                "only Microsoft-signed requests.",
            ),
            _check(
                "connection",
                "Teams Bot connection",
                "unknown",
                "Add a Teams Bot connection in System → Settings → Connections with the "
                "directory (tenant) ID, the bot's app (client) ID and the client secret value, "
                "and make it the default. Branespace stores the secret; setup never sees it.",
            ),
            _check(
                "conversation",
                "Your personal chat",
                "unknown",
                "Choose a conversation and confirm, then send your bot any message in Teams "
                "within 45 seconds. Only your personal chat with the bot can be paired.",
            ),
        ],
        "actions": [
            {"id": identity, "title": title, "description": detail, "available": opener}
            for identity, title, detail in _ACTIONS
        ],
        "message": "Setup never reads Teams messages, handles the client secret or sends "
        "anything. Messages you exchange with the bot pass through Microsoft's cloud and "
        "your Dev Tunnel.",
    }


def _result(state, code, message):
    return {"schema_version": 1, "state": state, "reason_code": code, "message": message}


def perform_setup_action(action_id, settings_json, *, access=None):
    access = access or NativeAccess()
    if type(action_id) is not str or action_id not in ACTION_IDS:
        return _result("failed", "unsupported_setup_action", "This setup action is unavailable.")
    if settings_json != SETTINGS_JSON:
        return _result("failed", "setup_changed", "Check setup again before continuing.")
    system = access.system()
    if not access.can_open():
        return _result(
            "failed",
            "opener_unavailable",
            "Branespace cannot open a browser on this computer. " + _manual_open(system),
        )
    if not _ACTION_LOCK.acquire(blocking=False):
        return _result("failed", "setup_busy", "Another Teams setup action is still running.")
    try:
        opened = access.open(DEVELOPER_PORTAL_URL)
    except ProcessUnavailable as exc:
        return _result(
            "outcome_unknown" if exc.started else "failed",
            exc.code,
            "The browser could not be opened reliably. " + _manual_open(system),
        )
    finally:
        _ACTION_LOCK.release()
    if not opened:
        return _result("failed", "open_unavailable", "No browser opened. " + _manual_open(system))
    return _result(
        "completed",
        "opened",
        "Opened the Teams Developer Portal. Opening a page grants nothing; create the bot "
        "there, then add its connection in Branespace.",
    )
