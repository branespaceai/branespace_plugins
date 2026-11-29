"""Fixed Discord setup guidance; never reads messages, handles the token or sends."""

from __future__ import annotations

import json
import threading

from .native_open import open_target, opener_available
from .native_process import ProcessUnavailable
from .routing import TRANSPORT

SETTINGS_JSON = json.dumps({"transport": TRANSPORT}, separators=(",", ":"))
PORTAL_URL = "https://discord.com/developers/applications"
_ACTION_ID = "open_developer_portal"
_CREATE = (
    "Choose New Application and name it. On its Bot page, use Reset Token and copy the token, "
    "and turn off Public Bot so only you can add the bot to a server."
)
_OPENS = (
    "Open the Discord Developer Portal in your browser. "
    + _CREATE
    + " Nothing is sent from this computer."
)
_MANUAL = (
    "No browser can be opened from this computer, so open "
    + PORTAL_URL
    + " yourself in a browser. "
    + _CREATE
)
_NOT_OPENED = "The browser could not be opened. Open " + PORTAL_URL + " in a browser yourself."
ACTION_IDS = frozenset((_ACTION_ID,))
_ACTION_LOCK = threading.Lock()


class NativeAccess:
    """The computer running Branespace. Tests substitute this boundary."""

    def can_open(self):
        """Whether open_target has an opener here. Probing starts no process."""
        return opener_available()

    def open(self, url):
        return open_target(url)


def _check(identity, title, state, detail):
    return {"id": identity, "title": title, "state": state, "detail": detail}


def inspect_setup(*, access=None):
    # Discord needs no helper, so setup is identified on every computer. Only the
    # convenience of opening the Developer Portal from here depends on the computer.
    access = access or NativeAccess()
    can_open = access.can_open() is True
    create = "Use Open Developer Portal" if can_open else f"Open {PORTAL_URL} yourself"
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
                "The built-in Discord client needs no helper installation.",
            ),
            _check(
                "application",
                "Discord application",
                "unknown",
                f"Not checked. {create} to create an application for Branespace alone, and use "
                "its bot on this computer only: another program or computer using the same bot "
                "would receive the same messages. No privileged intent is needed. Nothing here "
                "changes the application.",
            ),
            _check(
                "token",
                "Bot token",
                "unknown",
                "Paste the bot token into the token field on this page. Branespace stores it as "
                "a connection secret; this setup never sees it.",
            ),
            _check(
                "server",
                "Shared server",
                "unknown",
                "Discord delivers direct messages between you and the bot only when you share a "
                "server. Add the bot to a server you own, for example a new private one, with the "
                "install link on the application's Installation page. Branespace listens only to "
                "direct messages.",
            ),
            _check(
                "conversation",
                "Your direct message",
                "unknown",
                "Choose a conversation lists only the application's owner, so it shows you alone; "
                "an application owned by a team shows nobody. Choosing it opens your direct "
                "message channel with the bot without sending a message. The token is checked "
                "then.",
            ),
        ],
        "actions": [
            {
                "id": _ACTION_ID,
                "title": "Open Developer Portal",
                "description": _OPENS if can_open else _MANUAL,
                "available": can_open,
            }
        ],
        "message": "Setup never reads Discord messages, handles the token or sends anything. "
        "Messages you exchange with the bot pass through Discord's servers.",
    }


def _result(state, code, message):
    return {"schema_version": 1, "state": state, "reason_code": code, "message": message}


def perform_setup_action(action_id, settings_json, *, access=None):
    access = access or NativeAccess()
    if type(action_id) is not str or action_id not in ACTION_IDS:
        return _result("failed", "unsupported_setup_action", "This setup action is unavailable.")
    if settings_json != SETTINGS_JSON:
        return _result("failed", "setup_changed", "Check setup again before continuing.")
    if access.can_open() is not True:
        return _result(
            "failed",
            "opener_unavailable",
            f"No browser can be opened from this computer. Open {PORTAL_URL} yourself.",
        )
    if not _ACTION_LOCK.acquire(blocking=False):
        return _result("failed", "setup_busy", "Another Discord setup action is still running.")
    try:
        opened = access.open(PORTAL_URL)
    except ProcessUnavailable as exc:
        if not exc.started:
            return _result("failed", exc.code, _NOT_OPENED)
        return _result(
            "outcome_unknown",
            exc.code,
            f"The Developer Portal may or may not have opened. If no page appeared, open "
            f"{PORTAL_URL} yourself.",
        )
    finally:
        _ACTION_LOCK.release()
    if opened is not True:
        return _result("failed", "open_unavailable", _NOT_OPENED)
    return _result(
        "completed",
        "opened",
        "Opened the Developer Portal. Opening a page grants nothing; create the application "
        "there, then paste its bot token in Branespace.",
    )
