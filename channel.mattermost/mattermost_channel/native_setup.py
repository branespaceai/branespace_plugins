"""Fixed Mattermost setup guidance; never reads messages, handles the token or sends."""

from __future__ import annotations

import json
import threading

from .native_open import open_target, opener_available
from .native_process import ProcessUnavailable
from .routing import TRANSPORT

SETTINGS_JSON = json.dumps({"transport": TRANSPORT}, separators=(",", ":"))
GUIDE_URL = "https://docs.mattermost.com/developers/integrate/reference/bot-accounts"
_ACTION_ID = "open_bot_guide"
_OPENS = (
    "Open Mattermost's bot account guide in your browser. It explains how to create a bot and "
    "its access token on your own server. Nothing is sent from this computer and nothing on "
    "your server changes."
)
_MANUAL = (
    "No browser can be opened from this computer, so open "
    + GUIDE_URL
    + " yourself in a browser for Mattermost's bot account guide."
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
    # Mattermost needs no helper, so setup is identified on every computer. Only
    # the convenience of opening the guide from here depends on the computer.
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
                "The built-in Mattermost client needs no helper installation.",
            ),
            _check(
                "server",
                "Your Mattermost server",
                "unknown",
                "Not checked. Branespace reaches your server only over HTTPS, and its "
                "certificate must be trusted by the computer running Branespace. A system admin "
                "turns on Enable Bot Account Creation (System Console > Integrations > Bot "
                "Accounts) and, because bot tokens use Mattermost's personal access token "
                "feature, Enable Personal Access Tokens (System Console > Integrations > "
                "Integration Management).",
            ),
            _check(
                "bot",
                "Bot account",
                "unknown",
                "Not checked. In Mattermost, open Integrations > Bot Accounts > Add Bot Account "
                "and create a bot for Branespace alone with the Member role. Copy its access "
                "token at once: Mattermost shows it only once. If your server lets you message "
                f"only members of your teams, add the bot to one of them. {guide} each step.",
            ),
            _check(
                "connection",
                "Server and token",
                "unknown",
                "Add a Mattermost Bot connection in System > Settings > Connections with the "
                "address you open Mattermost at (for example https://chat.example.com) and the "
                "bot's access token, and make it the default. Branespace stores the token; this "
                "setup never sees it.",
            ),
            _check(
                "conversation",
                "Your direct message",
                "unknown",
                "Send the bot any message in Mattermost, so your direct message appears in "
                "Choose a conversation; the server and token are checked then. Mattermost runs a "
                "message that starts with / as one of its own commands, so type a space before "
                'each Branespace control, as in " /status".',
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
        "message": "Setup never reads Mattermost messages, handles the token or sends anything. "
        "Messages you exchange with the bot pass through and are stored on your Mattermost "
        "server.",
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
        return _result("failed", "setup_busy", "Another Mattermost setup action is still running.")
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
        "Opened Mattermost's bot account guide. Opening a page grants nothing; create the bot "
        "on your server, then add the connection in Branespace.",
    )
