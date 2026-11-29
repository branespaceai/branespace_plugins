"""Fixed email setup guidance; never reads mail, handles the password or sends.

Mail providers have no fixed setup page in common, so there are no setup actions.
"""

from __future__ import annotations

import json

from .routing import TRANSPORT

SETTINGS_JSON = json.dumps({"transport": TRANSPORT}, separators=(",", ":"))
ACTION_IDS = frozenset()


def _check(identity, title, state, detail):
    return {"id": identity, "title": title, "state": state, "detail": detail}


def inspect_setup():
    # Standard-library IMAP and SMTP need no helper, so setup is identified on every computer.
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
                "The built-in mail client needs no helper installation. It reads one folder "
                "over IMAP and sends over SMTP, both only with verified TLS.",
            ),
            _check(
                "account",
                "Mail account",
                "unknown",
                "Not checked. Use a mail account or mailbox for Branespace alone. In System > "
                "Settings > Connections, add an Email Account connection with its IMAP and SMTP "
                "servers, its address, the one folder to read and your provider's authserv-id, "
                "and make it the default. Plain IMAP or SMTP and certificates this computer "
                "does not trust are refused.",
            ),
            _check(
                "password",
                "App password",
                "unknown",
                "Create an app password for that account at your mail provider and enter it "
                "in the connection; the password field on this page can replace it later. "
                "Branespace stores it as a connection secret; this setup never sees it.",
            ),
            _check(
                "authentication",
                "Sender authentication",
                "unknown",
                "A message counts only when the topmost Authentication-Results field with "
                "your provider's authserv-id shows a DMARC pass for your address's domain, or "
                "a DKIM pass signed by that exact domain. To find the id, open the source of "
                "a message the account received: it is the name before the first semicolon "
                "of the topmost Authentication-Results line.",
            ),
            _check(
                "conversation",
                "Your address",
                "unknown",
                "From your own address, send the account a message addressed to it alone, "
                "then choose a conversation within a day. Only senders that pass "
                "authentication are listed: choose your exact address, and choose none if two "
                "look alike. The connection is checked then.",
            ),
        ],
        "actions": [],
        "message": "Setup never reads mail, handles the password or sends anything. Email "
        "passes through your mail providers and is usually not end-to-end encrypted.",
    }


def _result(state, code, message):
    return {"schema_version": 1, "state": state, "reason_code": code, "message": message}


def perform_setup_action(action_id, settings_json):
    if type(action_id) is not str or action_id not in ACTION_IDS:
        return _result("failed", "unsupported_setup_action", "This setup action is unavailable.")
    if settings_json != SETTINGS_JSON:
        return _result("failed", "setup_changed", "Check setup again before continuing.")
    return _result("failed", "unsupported_setup_action", "This setup action is unavailable.")
