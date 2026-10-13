"""Fixed Telegram setup guidance; never reads messages, handles the token or sends."""

from __future__ import annotations

import json
import threading

from .native_open import open_target, opener_available
from .native_process import ProcessUnavailable
from .routing import TRANSPORT

SETTINGS_JSON = json.dumps({"transport": TRANSPORT}, separators=(",", ":"))
BOTFATHER_URL = "https://t.me/BotFather"
_ACTION_ID = "open_botfather"
_NEW_BOT = (
    "Send it /newbot, choose a name and a username ending in bot, and copy the token it gives you."
)
_OPENS = (
    "Open Telegram's BotFather in your browser or the Telegram app. "
    + _NEW_BOT
    + " Nothing is sent from this computer."
)
_MANUAL = (
    "No browser can be opened from this computer, so open "
    + BOTFATHER_URL
    + " yourself in a browser or the Telegram app. "
    + _NEW_BOT
)
_NOT_OPENED = (
    "The browser could not be opened. Open " + BOTFATHER_URL + " in a browser or the Telegram "
    "app yourself."
)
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
    # Telegram needs no helper, so setup is identified on every computer. Only
    # the convenience of opening BotFather from here depends on the computer.
    access = access or NativeAccess()
    can_open = access.can_open() is True
    create = "Use Open BotFather" if can_open else f"Open {BOTFATHER_URL} yourself"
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
                "The built-in Telegram client needs no helper installation.",
            ),
            _check(
                "bot",
                "Telegram bot",
                "unknown",
                f"Not checked. {create} to create a bot for Branespace alone. A bot with a "
                "webhook, or one another program is reading, cannot be used; nothing here "
                "changes that bot.",
            ),
            _check(
                "token",
                "Bot token",
                "unknown",
                "Paste the token from BotFather into the token field on this page. Branespace "
                "stores it as a connection secret; this setup never sees it.",
            ),
            _check(
                "conversation",
                "Your private chat",
                "unknown",
                "Open your bot in Telegram, tap Start or send it any message, then choose a "
                "conversation within a day. Anyone can message a bot under any name: choose by "
                "your own @username, and choose none if two look alike. Pause any listening "
                "Telegram conversation first: reading the bot's chats would end it. The token "
                "is checked then.",
            ),
        ],
        "actions": [
            {
                "id": _ACTION_ID,
                "title": "Open BotFather",
                "description": _OPENS if can_open else _MANUAL,
                "available": can_open,
            }
        ],
        "message": "Setup never reads Telegram messages, handles the token or sends anything. "
        "Bot chats are not end-to-end encrypted: messages you exchange with the bot pass "
        "through Telegram's cloud.",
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
            f"No browser can be opened from this computer. Open {BOTFATHER_URL} yourself.",
        )
    if not _ACTION_LOCK.acquire(blocking=False):
        return _result("failed", "setup_busy", "Another Telegram setup action is still running.")
    try:
        opened = access.open(BOTFATHER_URL)
    except ProcessUnavailable as exc:
        if not exc.started:
            return _result("failed", exc.code, _NOT_OPENED)
        return _result(
            "outcome_unknown",
            exc.code,
            f"BotFather may or may not have opened. If no page appeared, open {BOTFATHER_URL} "
            "yourself.",
        )
    finally:
        _ACTION_LOCK.release()
    if opened is not True:
        return _result("failed", "open_unavailable", _NOT_OPENED)
    return _result(
        "completed",
        "opened",
        "Opened BotFather. Opening a page grants nothing; create the bot there, then paste "
        "its token in Branespace.",
    )
