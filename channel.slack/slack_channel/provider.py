"""Registered Slack capabilities. Import and registration perform no network I/O."""

from __future__ import annotations

import json
import threading
import time
from datetime import UTC, datetime

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_ACTION_CAPABILITY,
    CHANNEL_SETUP_CONTRACT_DIGESTS,
    CHANNEL_SETUP_INSPECT_CAPABILITY,
    CHANNEL_SETUP_RISKS,
    validate_channel_setup_payload,
)
from branespace.plugin_api.contracts.channels.text_v1 import (
    CHANNEL_CONTRACT_DIGESTS,
    CHANNEL_CONTRACT_STEWARD,
    CHANNEL_INSPECT_CAPABILITY,
    CHANNEL_RECEIVE_CAPABILITY,
    CHANNEL_SEND_CAPABILITY,
    channel_settings,
    validate_channel_payload,
)
from branespace.plugin_api.runtime.channel_receive_v1 import (
    CHANNEL_RECEIVER_CONTEXT_ID,
    ChannelIncomingText,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from . import socket_mode, web_api, websocket
from .native_setup import SETTINGS_JSON, inspect_setup, perform_setup_action
from .routing import (
    TRANSPORT,
    InvalidEvidence,
    Route,
    account_id,
    admit_command,
    admit_event,
    outgoing_text,
    slack_id,
    user_label,
)
from .socket_mode import SocketModeSession, SocketModeUnavailable
from .web_api import SlackApiError

PLUGIN_ID = "ai.branespace.channel.slack"
CONNECTION_TYPE = PLUGIN_ID + ".connection.workspace"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}
_MAX_DESTINATIONS = 50
_START_SECONDS = 30
_LABEL_SECONDS = 300
_labels: dict[tuple[str, str], tuple[float, str]] = {}
_labels_guard = threading.Lock()


def _failure():
    return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _tokens(context, *requirements):
    """Tokens from Core's connection lifecycle (ADR-170 2026-09-28 amendment)."""
    connection = context.require_default_connection(CONNECTION_TYPE)
    values = []
    for name, prefix in requirements:
        value = connection.require_secret(name).reveal()
        if type(value) is not str or not value.startswith(prefix):
            raise ValueError("slack_token_invalid")
        values.append(value)
    return values


def _identity(bot_token):
    """The workspace bot behind a token; org-wide installations are not supported."""
    value = web_api.call("auth.test", bot_token, {})
    if value.get("is_enterprise_install") is True:
        raise ValueError("slack_enterprise_install")
    return (
        slack_id(value.get("team_id"), "T"),
        slack_id(value.get("user_id"), "UW"),
        slack_id(value.get("bot_id"), "B"),
    )


def _app_id(bot_token, bot):
    value = web_api.call("bots.info", bot_token, {"bot": bot})
    info = value.get("bot")
    if type(info) is not dict or info.get("id") != bot:
        raise ValueError("slack_bot_unavailable")
    return slack_id(info.get("app_id"), "A")


def _label(bot_token, team, user):
    """A human user's name, cached briefly so repeated reviews list identical choices."""
    now = time.monotonic()
    with _labels_guard:
        cached = _labels.get((team, user))
    if cached is not None and cached[0] > now:
        return cached[1]
    info = web_api.call("users.info", bot_token, {"user": user}).get("user")
    if (
        type(info) is not dict
        or info.get("id") != user
        or info.get("team_id", team) != team
        or info.get("deleted") is not False
        or info.get("is_bot") is not False
        or info.get("is_app_user") is True
    ):
        return None
    label = user_label(info)
    with _labels_guard:
        if len(_labels) > 512:
            _labels.clear()
        _labels[(team, user)] = (now + _LABEL_SECONDS, label)
    return label


def _route(value):
    return Route.from_route(value, dict(channel_settings(value["settings_json"])))


def inspect_destinations(request, context):
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        if value["settings_json"] != SETTINGS_JSON:
            raise ValueError("slack_settings_changed")
        if value["direction"] != "incoming":
            # A bot cannot read your own self-DM; you message the bot instead.
            return {"schema_version": 1, "destinations": []}
        [bot_token] = _tokens(context, ("bot_token", "xoxb-"))
        team, bot_user, bot = _identity(bot_token)
        app = _app_id(bot_token, bot)
        if socket_mode.claimed(app):
            # Refused while this app listens in this process: a second route could not listen.
            raise ValueError("slack_app_busy")
        settings = _settings_json(
            {
                "app_id": app,
                "bot_id": bot,
                "bot_user_id": bot_user,
                "team_id": team,
                "transport": TRANSPORT,
            }
        )
        listed = web_api.call(
            "conversations.list",
            bot_token,
            {"types": "im", "exclude_archived": "true", "limit": 200},
        )
        channels = listed.get("channels")
        if type(channels) is not list or len(channels) > 200:
            raise ValueError("slack_channels_invalid")
        destinations, seen = [], set()
        for channel in channels:
            if type(channel) is not dict or channel.get("is_im") is not True:
                continue
            try:
                chat, user = slack_id(channel.get("id"), "D"), slack_id(channel.get("user"), "UW")
            except InvalidEvidence:
                continue  # Incomplete metadata is never pairable, and never inferred.
            if channel.get("is_user_deleted") is True or user in (bot_user, "USLACKBOT"):
                continue
            label = _label(bot_token, team, user)
            if label is None:
                continue
            if (chat, user) in seen:
                raise ValueError("ambiguous_slack_route")
            seen.add((chat, user))
            destinations.append(
                {
                    "account_id": account_id(team, bot_user),
                    "chat_id": chat,
                    "participant_id": user,
                    "direction": "incoming",
                    "settings_json": settings,
                    "label": label,
                }
            )
            if len(destinations) == _MAX_DESTINATIONS:
                break
        destinations.sort(key=lambda item: (item["label"], item["chat_id"]))
        return {"schema_version": 1, "destinations": destinations}
    except Exception:
        return _failure()


def _socket_url(app_token):
    url = web_api.call("apps.connections.open", app_token, {}).get("url")
    websocket.slack_endpoint(url)
    return url


def _start(session, active, hold):
    """Connect off-thread, so revocation or shutdown never waits on the network.

    The start thread holds the app's claim until it ends. If this gives up first, the
    thread closes any socket it still opens before it ends, so no other listener in this
    process can claim the app while that socket is open.
    """
    done, failed = threading.Event(), []
    release = hold()

    def run():
        try:
            session.start()
        except BaseException:
            failed.append(True)
        finally:
            done.set()
            release()

    try:
        threading.Thread(target=run, name="slack-socket-start", daemon=True).start()
    except BaseException:
        release()
        raise
    deadline = time.monotonic() + _START_SECONDS
    while not done.wait(0.25):
        if active() is not True or time.monotonic() > deadline:
            session.abandon()
            raise SocketModeUnavailable("session_start_unavailable")
    if failed:
        raise SocketModeUnavailable("session_start_unavailable")


def _listen(session, receiver, route, hold):
    _start(session, lambda: receiver.active, hold)
    live_at = datetime.now(UTC)
    while receiver.active:
        item = session.receive(timeout=0.25)
        if item is None:
            continue
        now = datetime.now(UTC)
        try:
            if item["type"] == "events_api":
                admitted = admit_event(item["payload"], route=route, live_at=live_at, now=now)
            elif item["type"] == "slash_commands":
                admitted = admit_command(item["payload"], route=route, now=now)
            else:
                continue
        except InvalidEvidence:
            continue
        # Exact control parsing, deduplication and action authority belong to Core.
        receiver.offer(
            ChannelIncomingText(
                admitted.message_id,
                route.account,
                route.chat,
                route.user,
                "incoming",
                admitted.created_at.isoformat(),
                admitted.text,
            )
        )


def receive_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("slack_receiver_unavailable")
        route = _route(value["route"])
        bot_token, app_token = _tokens(context, ("bot_token", "xoxb-"), ("app_token", "xapp-"))
        if _identity(bot_token) != (route.team, route.bot_user, route.bot):
            raise ValueError("slack_identity_changed")
        with socket_mode.claim(route.app) as hold:
            session = SocketModeSession(
                open_url=lambda: _socket_url(app_token), connect=websocket.connect, app_id=route.app
            )
            try:
                _listen(session, receiver, route, hold)
            finally:
                # Before the claim is released; a start still connecting holds it until it
                # ends, so no second connection in this process overlaps this one.
                session.close()
        return {"schema_version": 1, "state": "stopped"}
    except Exception:
        return _failure()


def send_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_SEND_CAPABILITY, request.payload)
        route = _route(value["route"])
        text = outgoing_text(value["text"])
        [bot_token] = _tokens(context, ("bot_token", "xoxb-"))
    except Exception:
        return _failure()  # Nothing was dispatched.
    try:
        result = web_api.call(
            "chat.postMessage",
            bot_token,
            {
                "channel": route.chat,
                "text": text,
                "mrkdwn": False,
                "parse": "none",
                "unfurl_links": False,
                "unfurl_media": False,
            },
            json_body=True,
        )
    except SlackApiError:
        return _failure()  # Slack refused the post; the host still records it as unknown.
    except Exception:
        return {"schema_version": 1, "state": "outcome_unknown"}
    if result.get("channel") != route.chat or type(result.get("ts")) is not str:
        return {"schema_version": 1, "state": "outcome_unknown"}
    return {"schema_version": 1, "state": "accepted"}


def setup_inspect(request, context):
    try:
        validate_channel_setup_payload(CHANNEL_SETUP_INSPECT_CAPABILITY, request.payload)
        result = inspect_setup()
        validate_channel_setup_payload(CHANNEL_SETUP_INSPECT_CAPABILITY, result, response=True)
        return result
    except Exception:
        return _failure()


def setup_action(request, context):
    try:
        value = validate_channel_setup_payload(CHANNEL_SETUP_ACTION_CAPABILITY, request.payload)
        result = perform_setup_action(value["action_id"], value["settings_json"])
        validate_channel_setup_payload(CHANNEL_SETUP_ACTION_CAPABILITY, result, response=True)
        return result
    except Exception:
        # The host committed the setup dispatch; a lost result cannot prove nothing opened.
        return _failure()


def register(context):
    for name, handler in (
        (CHANNEL_INSPECT_CAPABILITY, inspect_destinations),
        (CHANNEL_RECEIVE_CAPABILITY, receive_text),
        (CHANNEL_SEND_CAPABILITY, send_text),
        (CHANNEL_SETUP_INSPECT_CAPABILITY, setup_inspect),
        (CHANNEL_SETUP_ACTION_CAPABILITY, setup_action),
    ):
        context.provide_capability(
            provider_id=PROVIDERS[name],
            capability_name=name,
            risk_class=CHANNEL_SETUP_RISKS.get(name, "high"),
            handler=handler,
        )
        context.declare_provider_contract(
            provider_id=PROVIDERS[name],
            steward_plugin_id=CHANNEL_CONTRACT_STEWARD,
            contract_id=name + ".v1",
            contract_digest={**CHANNEL_CONTRACT_DIGESTS, **CHANNEL_SETUP_CONTRACT_DIGESTS}[name],
        )
