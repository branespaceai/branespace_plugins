"""Fixed Google Chat setup guidance; never reads messages, handles the key or sends.

Setup needs nothing native: the transport is plain Python, so setup is identified
on every computer. Only opening Google's pages depends on the computer, as
native_open.opener_available() reports; without an opener the guidance names
the addresses instead.
"""

from __future__ import annotations

import json
import sys
import threading

from .native_open import open_target, opener_available
from .native_process import ProcessUnavailable
from .routing import SUBSCRIPTION, TRANSPORT

SETTINGS_JSON = json.dumps({"transport": TRANSPORT}, separators=(",", ":"))
CONFIGURATION_URL = "https://console.cloud.google.com/apis/api/chat.googleapis.com/hangouts-chat"
CHAT_URL = "https://chat.google.com/"
PUBLISHER = "chat-api-push@system.gserviceaccount.com"
ACCOUNT = f"{SUBSCRIPTION}@PROJECT_ID.iam.gserviceaccount.com"
_PAGES = {
    "open_chat_configuration": (
        "Open Chat API configuration",
        CONFIGURATION_URL,
        "the Google Chat API configuration page",
        "to set up the Chat app as described in the checks",
    ),
    "open_google_chat": (
        "Open Google Chat",
        CHAT_URL,
        "Google Chat",
        "to send your Chat app its first message",
    ),
}
ACTION_IDS = frozenset(_PAGES)
_ACTION_LOCK = threading.Lock()
_COMMANDS = (
    "gcloud config set project PROJECT_ID; "
    "gcloud services enable chat.googleapis.com pubsub.googleapis.com; "
    f"gcloud iam service-accounts create {SUBSCRIPTION}; "
    f"gcloud pubsub topics create {SUBSCRIPTION}; "
    f"gcloud pubsub topics add-iam-policy-binding {SUBSCRIPTION} "
    f"--member=serviceAccount:{PUBLISHER} --role=roles/pubsub.publisher; "
    f"gcloud pubsub subscriptions create {SUBSCRIPTION} --topic={SUBSCRIPTION} "
    "--ack-deadline=10 --message-retention-duration=10m --expiration-period=never; "
    f"gcloud pubsub subscriptions add-iam-policy-binding {SUBSCRIPTION} "
    f"--member=serviceAccount:{ACCOUNT} --role=roles/pubsub.subscriber; "
    "and the same command again with --role=roles/pubsub.viewer."
)


class NativeAccess:
    """The computer running Branespace. Tests substitute this boundary."""

    def system(self):
        return sys.platform

    def can_open(self):
        """Whether open_target has an opener here. Probing starts no process."""
        return opener_available()

    def open(self, url):
        return open_target(url)


def _check(identity, title, state, detail):
    return {"id": identity, "title": title, "state": state, "detail": detail}


def _use(action_id, can_open):
    title, url, _, _ = _PAGES[action_id]
    return f"use {title}" if can_open else f"open {url} yourself"


_PASTE = (
    "Open the downloaded file, copy all of it and paste it into the key field on this page; "
    "Branespace stores it as the default Google Chat connection secret"
)
_CLEAR = (
    "delete the file and clear the clipboard. Clipboard history and clipboard sync to other "
    "devices keep copies, so turn them off or clear them as well."
)
# Where Core's credential vault keeps the key, after _PASTE. Core has a writable vault only on
# these systems, and on Linux only under the conditions named here.
_VAULTS = {
    "darwin": ".",
    "win32": " in its credential vault, which Windows encrypts for your account.",
    "linux": (
        " in the Secret Service of the desktop session that the Branespace backend runs in. "
        "That service must already be running with its default collection unlocked, and "
        "libsecret must be installed; Branespace never starts or unlocks it."
    ),
}
_WINDOWS_LAUNCHER = (
    "keep the downloaded file where only your account can read it, start the Branespace "
    "backend from a PowerShell launcher that sets $env:GOOGLE_CHAT_KEY = "
    "(Get-Content -Raw FILE).Trim() in that one process, and add env:GOOGLE_CHAT_KEY under "
    "System > Settings > Connections. Never use setx, System Properties or a profile script."
)
_POSIX_LAUNCHER = (
    "keep the downloaded file where only you can read it (chmod 600 FILE), start the "
    'Branespace backend from a launcher that runs export GOOGLE_CHAT_KEY="$(cat FILE)" and '
    "then execs only the backend, and add env:GOOGLE_CHAT_KEY under System > Settings > "
    "Connections. Never use a systemd Environment= line (systemd shows it to other local "
    "users), user scope or a shell profile."
)
_ENVIRONMENT = (
    "Delete every other copy. Programs running as your user, and helpers Branespace starts, "
    "can read that environment: weaker custody than"
)


def _key_storage(system):
    if system == "darwin":
        return f"{_PASTE}{_VAULTS[system]} Then {_CLEAR}"
    launcher = _WINDOWS_LAUNCHER if system == "win32" else _POSIX_LAUNCHER
    vault = _VAULTS.get("linux" if system.startswith("linux") else system)
    if vault is None:
        return (
            f"Branespace has no writable credential vault on this system yet, so {launcher} "
            f"{_ENVIRONMENT} a credential vault."
        )
    return (
        f"{_PASTE}{vault} Once the key is saved, {_CLEAR} If the field cannot save the key, "
        "clear the clipboard anyway, as it still holds the key; clear its history and synced "
        f"copies too. Then {launcher} {_ENVIRONMENT} the vault."
    )


def _platform(can_open):
    detail = "The built-in Google Chat client needs no helper installation."
    if not can_open:
        detail += " No browser can be opened from this computer; open the addresses named here "
        detail += "yourself."
    return detail


def inspect_setup(*, access=None):
    access = access or NativeAccess()
    system, can_open = access.system(), access.can_open() is True
    return {
        "schema_version": 1,
        "supported": True,
        "helper_state": "identified",
        "settings_json": SETTINGS_JSON,
        "checks": [
            _check("platform", "This computer", "ready", _platform(can_open)),
            _check(
                "requirements",
                "Workspace and Cloud project",
                "unknown",
                "Not checked. You need a Business or Enterprise Google Workspace account "
                "(personal Gmail accounts cannot use a private Chat app), permission to install "
                "Chat apps, and a Google Cloud project with billing enabled that is dedicated to "
                "Branespace alone. Google's setup links no service account to the app, so "
                "assume every service account in that project can act as it. Anyone who can "
                "publish to its topic can send messages that look like yours, and anyone who "
                "can attach a subscription to it reads them, so keep the project's owners, "
                "editors, publishers and subscribers to yourself.",
            ),
            _check(
                "organization_policy",
                "Organization policies",
                "unknown",
                "Not checked. Cloud organizations created on or after 3 May 2024 enforce two "
                "default policies that this setup needs relaxed for the dedicated project: "
                "domain-restricted sharing (iam.allowedPolicyMemberDomains) refuses the "
                f"publisher grant to Google Chat's own account {PUBLISHER}, and service-account "
                "key creation is turned off (iam.managed.disableServiceAccountKeyCreation). If "
                "a command fails with a policy error, ask your organization policy "
                "administrator to allow these for that one project. Branespace never changes "
                "these policies.",
            ),
            _check(
                "cloud",
                "Topic and subscription",
                "unknown",
                "Not checked. In Cloud Shell (recommended: it works the same from any computer) "
                "or with the gcloud CLI, replace PROJECT_ID with your dedicated project's ID and "
                f"run in order: {_COMMANDS} The service account needs nothing else, and never "
                "the publisher role.",
            ),
            _check(
                "key",
                "Service-account key",
                "unknown",
                "Not checked. Create one JSON key and keep exactly one: gcloud iam "
                f"service-accounts keys create key.json --iam-account={ACCOUNT}. In Cloud "
                "Shell, save it to this computer with cloudshell download key.json, then run "
                f"rm key.json there. {_key_storage(system)} Setup never sees the key.",
            ),
            _check(
                "chat_app",
                "Chat app",
                "unknown",
                f"Not checked. To configure it, {_use('open_chat_configuration', can_open)}. "
                "First clear Build this Chat app as a Google Workspace add-on and choose Disable "
                "in the dialog that opens: converting an app to an add-on cannot be undone, and "
                "this plugin reads only classic Chat app events. Enter the app's name, avatar "
                "URL and description, and turn Enable interactive features on. Under Connection "
                "settings choose Cloud Pub/Sub and enter the topic "
                f"projects/PROJECT_ID/topics/{SUBSCRIPTION}. Under Visibility make it available "
                "to specific people and add only yourself, by your own email address, never a "
                "Google Group. Leave Join spaces and group conversations off. Under Logs, "
                "choose Log errors to Logging, then save.",
            ),
            _check(
                "conversation",
                "Your direct message",
                "unknown",
                f"Not checked. To message the app, {_use('open_google_chat', can_open)}. Start "
                "a new chat with the app by its name and send it any message: a direct message "
                "is listed only after its first message. Then choose the conversation, listed "
                "by name and users/ id; the key is checked then. The name is whatever that "
                "person chose and proves nothing. If anyone else has a direct message with the "
                "app, nothing is listed and Branespace reports that the conversation list "
                "could not be read: restrict the app's visibility to yourself and have them "
                "remove the app. Use Send test message after pairing: if it does not reach "
                "your own chat, remove the route. One subscription serves one listening "
                "conversation on one computer; never let another program read it.",
            ),
        ],
        "actions": [
            {
                "id": action_id,
                "title": title,
                "description": (
                    f"Open {name} ({url}) in your browser {purpose}. Nothing is sent from this "
                    "computer."
                    if can_open
                    else f"No browser can be opened from this computer, so open {url} yourself "
                    f"in a browser signed in to your Workspace account {purpose}."
                ),
                "available": can_open,
            }
            for action_id, (title, url, name, purpose) in _PAGES.items()
        ],
        "message": "Setup never reads Google Chat messages, handles the key or sends anything. "
        "Messages you exchange with the app pass through Google's cloud. Pub/Sub events carry "
        "no Google signature: anyone who can publish to the topic can make a message look like "
        "yours or stop listening, and anyone who can read the topic sees your messages. No one "
        "can approve an action without the code shown in your direct message, but a topic "
        "reader also sees that code in your reply.",
    }


def _result(state, code, message):
    return {"schema_version": 1, "state": state, "reason_code": code, "message": message}


def perform_setup_action(action_id, settings_json, *, access=None):
    access = access or NativeAccess()
    if type(action_id) is not str or action_id not in ACTION_IDS:
        return _result("failed", "unsupported_setup_action", "This setup action is unavailable.")
    if settings_json != SETTINGS_JSON:
        return _result("failed", "setup_changed", "Check setup again before continuing.")
    _, url, name, _ = _PAGES[action_id]
    manual = f"Open {url} in a browser yourself."
    if access.can_open() is not True:
        return _result(
            "failed",
            "opener_unavailable",
            f"No browser can be opened from this computer. Open {url} yourself.",
        )
    if not _ACTION_LOCK.acquire(blocking=False):
        return _result("failed", "setup_busy", "Another Google Chat setup action is still running.")
    try:
        opened = access.open(url)
    except ProcessUnavailable as exc:
        if not exc.started:
            return _result("failed", exc.code, "The browser could not be opened. " + manual)
        return _result(
            "outcome_unknown",
            exc.code,
            f"The page may or may not have opened. If none appeared, open {url} yourself.",
        )
    finally:
        _ACTION_LOCK.release()
    if opened is not True:
        return _result("failed", "open_unavailable", "The browser could not be opened. " + manual)
    return _result(
        "completed",
        "opened",
        f"Opened {name}. Opening a page grants nothing; Branespace changes nothing at Google.",
    )
