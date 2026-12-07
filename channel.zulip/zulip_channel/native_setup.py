"""Fixed Zulip setup guidance; never reads messages, handles the API key or sends."""

from __future__ import annotations

import json
import threading

from .native_open import open_target, opener_available
from .native_process import ProcessUnavailable
from .routing import TRANSPORT

SETTINGS_JSON = json.dumps({"transport": TRANSPORT}, separators=(",", ":"))
GUIDE_URL = "https://zulip.com/help/add-a-bot-or-integration"
_ACTION_ID = "open_bot_guide"
_OPENS = (
    "Open Zulip's guide to adding a bot in your browser. It explains where to add a bot "
    "in your organization. Nothing is sent from this computer and nothing in your "
    "organization changes."
)
_MANUAL = (
    "No browser can be opened from this computer, so open "
    + GUIDE_URL
    + " yourself in a browser for Zulip's guide to adding a bot."
)
_NOT_OPENED = "The browser could not be opened. Open " + GUIDE_URL + " in a browser yourself."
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
    # Zulip needs no helper, so setup is identified on every computer. Only the
    # convenience of opening the guide from here depends on the computer.
    access = access or NativeAccess()
    can_open = access.can_open() is True
    guide = "Open bot guide shows" if can_open else f"{GUIDE_URL} shows"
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
                "The built-in Zulip client needs no helper installation.",
            ),
            _check(
                "server",
                "Your Zulip organization",
                "unknown",
                "Not checked. Branespace reaches your organization only over HTTPS at the "
                "address you open it at (on Zulip Cloud, https://your-organization.zulipchat.com), "
                "and its certificate must be trusted by the computer running Branespace. A "
                "self-hosted server needs Zulip 7.0 or later.",
            ),
            _check(
                "bot",
                "Bot",
                "unknown",
                "Not checked. In Zulip, open Personal settings > Bots > Add a new bot and add "
                "a Generic bot for Branespace alone; your organization may let only some people "
                "add bots. Only the bot's owner can pair with it, and only an organization "
                "administrator can change a bot's owner. Under manage bot, copy the bot's API "
                f"key and note its email. {guide} each step.",
            ),
            _check(
                "connection",
                "Address, bot email and API key",
                "unknown",
                "Add a Zulip Bot connection in System > Settings > Connections with your "
                "organization's address, the bot's email and its API key, and make it the "
                "default. Branespace stores the key; this setup never sees it.",
            ),
            _check(
                "conversation",
                "Your direct messages",
                "unknown",
                "Choose a conversation lists the bot's owner; the address, email and key are "
                "checked then. After pairing, send the bot direct messages in Zulip. Zulip's web "
                "app sends /status, /cancel, /new, /approve and /deny as ordinary messages, so "
                "type them as they are.",
            ),
        ],
        "actions": [
            {
                "id": _ACTION_ID,
                "title": "Open bot guide",
                "description": _OPENS if can_open else _MANUAL,
                "available": can_open,
            }
        ],
        "message": "Setup never reads Zulip messages, handles the API key or sends anything. "
        "Messages you exchange with the bot pass through and are stored on your Zulip server.",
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
            f"No browser can be opened from this computer. Open {GUIDE_URL} yourself.",
        )
    if not _ACTION_LOCK.acquire(blocking=False):
        return _result("failed", "setup_busy", "Another Zulip setup action is still running.")
    try:
        opened = access.open(GUIDE_URL)
    except ProcessUnavailable as exc:
        if not exc.started:
            return _result("failed", exc.code, _NOT_OPENED)
        return _result(
            "outcome_unknown",
            exc.code,
            f"The guide may or may not have opened. If no page appeared, open {GUIDE_URL} "
            "yourself.",
        )
    finally:
        _ACTION_LOCK.release()
    if opened is not True:
        return _result("failed", "open_unavailable", _NOT_OPENED)
    return _result(
        "completed",
        "opened",
        "Opened Zulip's guide to adding a bot. Opening a page grants nothing; add the bot in "
        "Zulip, then add the connection in Branespace.",
    )
