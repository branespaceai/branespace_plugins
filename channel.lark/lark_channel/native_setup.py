"""Fixed Lark and Feishu setup guidance; never reads messages, handles the secret or sends."""

from __future__ import annotations

import json
import threading

from .native_open import open_target, opener_available
from .native_process import ProcessUnavailable
from .routing import TRANSPORT

SETTINGS_JSON = json.dumps({"transport": TRANSPORT}, separators=(",", ":"))
# Each platform's developer console, where a custom app is created and configured.
CONSOLES = {
    "open_lark_console": ("Lark", "https://open.larksuite.com/app"),
    "open_feishu_console": ("Feishu", "https://open.feishu.cn/app"),
}
ACTION_IDS = frozenset(CONSOLES)
SCOPES = (
    "im:message.p2p_msg:readonly, im:message:send_as_bot and application:application:self_manage"
)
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


def _action(identity, can_open):
    name, url = CONSOLES[identity]
    if can_open:
        description = (
            f"Open the {name} developer console in your browser, where you create and "
            "configure the custom app. Nothing is sent from this computer and nothing in "
            "your tenant changes."
        )
    else:
        description = f"No browser can be opened from this computer, so open {url} yourself."
    return {
        "id": identity,
        "title": f"Open {name} developer console",
        "description": description,
        "available": can_open,
    }


def inspect_setup(*, access=None):
    # The plugin needs no helper, so setup is identified on every computer. Only the
    # convenience of opening a console from here depends on the computer.
    access = access or NativeAccess()
    can_open = access.can_open() is True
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
                "The built-in Lark client needs no helper installation.",
            ),
            _check(
                "app",
                "Custom app",
                "unknown",
                "Not checked. In the developer console (https://open.larksuite.com/app for "
                "Lark, https://open.feishu.cn/app for Feishu), create a custom app for "
                "Branespace alone, add the Bot feature, add only the scopes " + SCOPES + ", "
                "set its availability to yourself, then create and publish a version; your "
                "tenant's administrators may need to approve it. Only the app's creator can "
                "pair with it.",
            ),
            _check(
                "connection",
                "Platform, App ID and App Secret",
                "unknown",
                "Add a Lark or Feishu App connection in System > Settings > Connections with "
                "the platform, the App ID and the App Secret from the app's Credentials & "
                "Basic Info page, and make it the default. Branespace stores the secret; this "
                "setup never sees it.",
            ),
            _check(
                "conversation",
                "Your one-to-one chat with the bot",
                "unknown",
                "Choose a conversation lists the app's creator; the App ID and App Secret are "
                "checked then. After pairing, enable listening: the console saves the event "
                "setting only while a long connection is open.",
            ),
            _check(
                "events",
                "Event delivery",
                "unknown",
                "Not checked. While Branespace listens, open Events & Callbacks, choose to "
                "receive events through a persistent connection, add the event "
                "im.message.receive_v1 and publish a new version. Then message the bot.",
            ),
        ],
        "actions": [_action(identity, can_open) for identity in CONSOLES],
        "message": "Setup never reads Lark messages, handles the App Secret or sends anything. "
        "Messages you exchange with the bot pass through and are stored by Lark or Feishu.",
    }


def _result(state, code, message):
    return {"schema_version": 1, "state": state, "reason_code": code, "message": message}


def perform_setup_action(action_id, settings_json, *, access=None):
    access = access or NativeAccess()
    if type(action_id) is not str or action_id not in ACTION_IDS:
        return _result("failed", "unsupported_setup_action", "This setup action is unavailable.")
    if settings_json != SETTINGS_JSON:
        return _result("failed", "setup_changed", "Check setup again before continuing.")
    name, url = CONSOLES[action_id]
    if access.can_open() is not True:
        return _result(
            "failed",
            "opener_unavailable",
            f"No browser can be opened from this computer. Open {url} yourself.",
        )
    if not _ACTION_LOCK.acquire(blocking=False):
        return _result("failed", "setup_busy", "Another Lark setup action is still running.")
    try:
        opened = access.open(url)
    except ProcessUnavailable as exc:
        if not exc.started:
            return _result("failed", exc.code, f"The browser could not be opened. Open {url}.")
        return _result(
            "outcome_unknown",
            exc.code,
            f"The console may or may not have opened. If no page appeared, open {url} yourself.",
        )
    finally:
        _ACTION_LOCK.release()
    if opened is not True:
        return _result(
            "failed", "open_unavailable", f"The browser could not be opened. Open {url}."
        )
    return _result(
        "completed",
        "opened",
        f"Opened the {name} developer console. Opening a page grants nothing; set up the app "
        "there, then add the connection in Branespace.",
    )
