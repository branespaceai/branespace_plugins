"""Fixed Slack setup guidance; never reads messages, handles tokens or sends."""

from __future__ import annotations

import json
import sys
import threading
import urllib.parse
from pathlib import Path

from .native_open import open_target, opener_available
from .native_process import ProcessUnavailable
from .routing import TRANSPORT

SETTINGS_JSON = json.dumps({"transport": TRANSPORT}, separators=(",", ":"))
APPS_URL = "https://api.slack.com/apps"
# The systems this release is built for. Setup installs no helper, so it never gates on them.
SYSTEMS = frozenset(("darwin", "linux", "win32"))
MANIFEST_NAME = "app_manifest.json"
# The longest manifest path shown. The manual text around it then stays well within Core's
# 2,048-character limit for check details, action descriptions and result messages.
_MANIFEST_PATH_LIMIT = 1024
MANUAL_SETTINGS = f"Open {APPS_URL} in a browser and choose the Branespace app."
_NO_OPENER = "Setup cannot open a browser on the computer running Branespace."
# (id, title, description with an opener, description without one)
_ACTIONS = (
    (
        "create_app",
        "Create Slack app",
        "Open api.slack.com in your browser with this plugin's app manifest filled in: Socket Mode, "
        "the /brane command and the bot scopes chat:write, commands, im:history, im:read and "
        "users:read. Choose your workspace and create the app there. Branespace itself sends "
        "nothing to Slack; only your browser loads the page.",
        f"Unavailable. {_NO_OPENER} Create the app yourself instead by following the manual "
        f"steps under Slack app, which name the page to open and where to find this plugin's "
        f"{MANIFEST_NAME}.",
    ),
    (
        "open_app_settings",
        "Open Slack app settings",
        "Open api.slack.com/apps to install the app to your workspace, copy its bot token (xoxb-) "
        "and create an app-level token (xapp-) with the connections:write scope.",
        f"Unavailable. {_NO_OPENER} {MANUAL_SETTINGS} Then install the app to your workspace, "
        "copy its bot token (xoxb-) and create an app-level token (xapp-) with the "
        "connections:write scope.",
    ),
)
ACTION_IDS = frozenset(item[0] for item in _ACTIONS)
_ACTION_LOCK = threading.Lock()


def manifest_json() -> str:
    """This release's verified app manifest, compact and stable."""
    value = json.loads(Path(__file__).with_name(MANIFEST_NAME).read_text("utf-8"))
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def manifest_path() -> str | None:
    """The bundled manifest's absolute path, or None when it cannot be shown as plain text."""
    try:
        path = str(Path(__file__).resolve().parent / MANIFEST_NAME)
    except OSError, RuntimeError:
        return None
    # Core rejects surrogates (undecodable bytes); control and bidi marks could disguise a path.
    if len(path) > _MANIFEST_PATH_LIMIT or not path.isprintable():
        return None
    return path


def manual_create() -> str:
    """The manual path whenever no browser opener exists, so setup can always continue."""
    path = manifest_path()
    where = f"at {path}" if path else "in its slack_channel folder"
    return (
        f"Open {APPS_URL} in a browser, choose Create New App and then From a manifest, and paste "
        f"the contents of this plugin's {MANIFEST_NAME} file, found {where} on the computer "
        "running Branespace."
    )


def create_app_url() -> str:
    return APPS_URL + "?new_app=1&manifest_json=" + urllib.parse.quote(manifest_json(), safe="")


class NativeAccess:
    """The computer running Branespace. Tests substitute this boundary."""

    def supported(self):
        return sys.platform in SYSTEMS

    def can_open(self):
        return opener_available()

    def open(self, url):
        return open_target(url)


def _check(identity, title, state, detail):
    return {"id": identity, "title": title, "state": state, "detail": detail}


def _computer_detail(supported, can_open):
    detail = "The built-in Slack client needs no helper installation."
    if not supported:
        detail += " This system is untested; this release is built for macOS, Linux and Windows."
    if can_open:
        return detail + " Setup can open the Slack pages in your browser."
    return (
        f"{detail} {_NO_OPENER} That needs a desktop session and a browser opener (xdg-open "
        "on Linux), so open the Slack pages yourself as described below."
    )


def _app_detail(can_open):
    if can_open:
        return (
            "Not checked. Use Create Slack app, install it to your workspace and keep its "
            "Messages tab enabled so you can message it."
        )
    return (
        f"Not checked. {manual_create()} Then install the app to your workspace and keep its "
        "Messages tab enabled so you can message it."
    )


def inspect_setup(*, access=None):
    """Always identified: there is no helper. Only the browser actions depend on the computer."""
    access = access or NativeAccess()
    supported, can_open = access.supported(), access.can_open()
    return {
        "schema_version": 1,
        "supported": True,
        "helper_state": "identified",
        "settings_json": SETTINGS_JSON,
        "checks": [
            _check(
                "platform",
                "This computer",
                "ready" if supported else "unknown",
                _computer_detail(supported, can_open),
            ),
            _check("app", "Slack app", "unknown", _app_detail(can_open)),
            _check(
                "tokens",
                "Slack tokens",
                "unknown",
                "Add a Slack Workspace connection in System → Settings → Connections with the "
                "bot token (xoxb-) and the app-level token (xapp-, scope connections:write), "
                "and make it the default. The token fields on this page can replace either "
                "later. Branespace stores them; this setup never sees them.",
            ),
            _check(
                "conversation",
                "Your direct message",
                "unknown",
                "Send the Branespace app any message in Slack, so your direct message appears "
                "in Choose a conversation. The tokens are checked then. While a conversation "
                "with this Slack app is listening here, choosing one is refused: pause it first.",
            ),
        ],
        "actions": [
            {
                "id": identity,
                "title": title,
                # An unavailable button must not promise to open anything.
                "description": ready if can_open else unavailable,
                "available": can_open,
            }
            for identity, title, ready, unavailable in _ACTIONS
        ],
        "message": "Setup never reads Slack messages, handles tokens or sends anything. Messages "
        "you exchange with the app pass through Slack's cloud.",
    }


def _result(state, code, message):
    return {"schema_version": 1, "state": state, "reason_code": code, "message": message}


def perform_setup_action(action_id, settings_json, *, access=None):
    access = access or NativeAccess()
    if type(action_id) is not str or action_id not in ACTION_IDS:
        return _result("failed", "unsupported_setup_action", "This setup action is unavailable.")
    if settings_json != SETTINGS_JSON:
        return _result("failed", "setup_changed", "Check setup again before continuing.")
    manual = manual_create() if action_id == "create_app" else MANUAL_SETTINGS
    if not access.can_open():
        return _result("failed", "opener_unavailable", f"{_NO_OPENER} {manual}")
    if not _ACTION_LOCK.acquire(blocking=False):
        return _result("failed", "setup_busy", "Another Slack setup action is still running.")
    try:
        opened = access.open(create_app_url() if action_id == "create_app" else APPS_URL)
    except ProcessUnavailable as exc:
        if exc.started:
            # Perhaps a browser is showing the page already; never reopen it automatically.
            return _result(
                "outcome_unknown",
                exc.code,
                "The browser may or may not have opened. Check it before trying again. If no "
                f"Slack page appeared: {manual}",
            )
        return _result("failed", exc.code, f"The browser could not be opened. {manual}")
    finally:
        _ACTION_LOCK.release()
    if not opened:
        return _result("failed", "open_unavailable", f"The browser could not be opened. {manual}")
    return _result(
        "completed",
        "opened",
        "Opened Slack in your browser. Opening a page grants "
        "nothing; finish the steps there, then add the tokens in Branespace.",
    )
