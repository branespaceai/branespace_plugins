"""Registered Mattermost capabilities. Import and registration perform no network I/O."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Mapping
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

from . import events, rest_api, websocket
from .events import EventStream, EventStreamUnavailable
from .native_setup import SETTINGS_JSON, inspect_setup, perform_setup_action
from .rest_api import MattermostApiError
from .routing import (
    TRANSPORT,
    InvalidEvidence,
    Route,
    admit_event,
    direct_peer,
    mattermost_id,
    outgoing_message,
    person_label,
    require_token,
    server_url,
)

PLUGIN_ID = "ai.branespace.channel.mattermost"
CONNECTION_TYPE = PLUGIN_ID + ".connection.bot"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}
_MAX_DESTINATIONS = 50
_MAX_CHANNELS = 10_000
_START_SECONDS = 30


def _failure():
    return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _connection(context):
    """Server and bot token from Core's connection lifecycle (ADR-170 2026-09-28 amendment)."""
    connection = context.require_default_connection(CONNECTION_TYPE)
    settings = connection.settings
    if not isinstance(settings, Mapping):
        raise ValueError("mattermost_settings_invalid")
    server = server_url(settings.get("server_url"))
    return server, require_token(connection.require_secret("bot_token").reveal())


def _identity(server, token):
    """The bot account behind a token. A person's own access token is never used."""
    me = rest_api.call(server, token, "GET", "users/me")
    if (
        type(me) is not dict
        or me.get("is_bot") is not True
        or type(me.get("delete_at")) is not int
        or me["delete_at"] != 0
    ):
        raise ValueError("mattermost_bot_required")
    return mattermost_id(me.get("id"))


def _posted(result, route):
    """Whether the server's answer is the paired bot's new post in the paired channel."""
    if (
        type(result) is not dict
        or result.get("channel_id") != route.chat
        or result.get("user_id") != route.bot_user
    ):
        return False
    try:
        mattermost_id(result.get("id"))
    except InvalidEvidence:
        return False
    return True


def _route(value):
    return Route.from_route(value, dict(channel_settings(value["settings_json"])))


def _paired(context, route):
    """The connection's server and token, refused before any request if the server changed."""
    server, token = _connection(context)
    if server != route.server:
        raise ValueError("mattermost_server_changed")
    return token


def inspect_destinations(request, context):
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        if value["settings_json"] != SETTINGS_JSON:
            raise ValueError("mattermost_settings_changed")
        if value["direction"] != "incoming":
            # A bot has no direct message with itself; you message the bot instead.
            return {"schema_version": 1, "destinations": []}
        server, token = _connection(context)
        bot = _identity(server, token)
        settings = _settings_json(
            {"bot_user_id": bot, "server_url": server, "transport": TRANSPORT}
        )
        channels = rest_api.call(server, token, "GET", "users/me/channels")
        if type(channels) is not list or len(channels) > _MAX_CHANNELS:
            raise ValueError("mattermost_channels_invalid")
        peers = {}
        for channel in channels:
            try:
                chat, user, last_post = direct_peer(channel, bot)
            except InvalidEvidence:
                continue  # Channels, groups and incomplete records are never pairable.
            if user in peers:
                raise ValueError("ambiguous_mattermost_route")
            peers[user] = (last_post, chat)
        # Core lists at most 50, so the most recently active direct messages come first.
        chosen = sorted(peers.items(), key=lambda item: (-item[1][0], item[0]))
        chosen = chosen[:_MAX_DESTINATIONS]
        if not chosen:
            return {"schema_version": 1, "destinations": []}
        people = rest_api.call(server, token, "POST", "users/ids", [user for user, _ in chosen])
        if type(people) is not list or len(people) > len(chosen):
            raise ValueError("mattermost_users_invalid")
        found = {}
        for person in people:
            identity = person.get("id") if type(person) is dict else None
            if identity in found:
                raise ValueError("ambiguous_mattermost_user")
            found[identity] = person
        destinations = []
        for user, (_, chat) in chosen:
            try:
                label = person_label(found.get(user), user)
            except InvalidEvidence:
                continue  # Bots, deactivated, remote and incomplete accounts are never pairable.
            destinations.append(
                {
                    "account_id": bot,
                    "chat_id": chat,
                    "participant_id": user,
                    "direction": "incoming",
                    "settings_json": settings,
                    "label": label,
                }
            )
        destinations.sort(key=lambda item: (item["label"], item["chat_id"]))
        return {"schema_version": 1, "destinations": destinations}
    except Exception:
        return _failure()


def _start(work, active, abandon):
    """Connect off-thread, so revocation or shutdown never waits on the network."""
    done, results = threading.Event(), []

    def run():
        try:
            results.append(work())
        except BaseException:
            pass
        finally:
            done.set()

    threading.Thread(target=run, name="mattermost-start", daemon=True).start()
    deadline = time.monotonic() + _START_SECONDS
    while not done.wait(0.25):
        if active() is not True or time.monotonic() > deadline:
            abandon()
            raise EventStreamUnavailable("mattermost_start_unavailable")
    if not results:
        raise EventStreamUnavailable("mattermost_start_unavailable")
    return results[0]


def receive_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("mattermost_receiver_unavailable")
        route = _route(value["route"])
        token = _paired(context, route)
        stream = EventStream(
            connect=lambda: websocket.connect(route.server, token), bot_user=route.bot_user
        )

        def connect():
            if _identity(route.server, token) != route.bot_user:
                raise ValueError("mattermost_bot_changed")
            stream.start()
            return True

        with events.claim(route.server, route.bot_user):
            try:
                _start(connect, lambda: receiver.active, stream.abandon)
                live_at = datetime.now(UTC)
                while receiver.active:
                    event = stream.receive(timeout=0.25)
                    if event is None:
                        continue
                    try:
                        admitted = admit_event(
                            event, route=route, live_at=live_at, now=datetime.now(UTC)
                        )
                    except InvalidEvidence:
                        continue
                    # Exact control parsing, deduplication and action authority belong to Core.
                    receiver.offer(
                        ChannelIncomingText(
                            admitted.message_id,
                            route.bot_user,
                            route.chat,
                            route.user,
                            "incoming",
                            admitted.created_at.isoformat(),
                            admitted.text,
                        )
                    )
            finally:
                stream.close()  # Before the claim is released, so no second socket overlaps.
        return {"schema_version": 1, "state": "stopped"}
    except Exception:
        return _failure()


def send_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_SEND_CAPABILITY, request.payload)
        route = _route(value["route"])
        message = outgoing_message(value["text"])
        token = _paired(context, route)
        # A read, before anything is posted: only the paired bot may post this reply.
        if _identity(route.server, token) != route.bot_user:
            raise ValueError("mattermost_bot_changed")
    except Exception:
        return _failure()  # Nothing was dispatched.
    try:
        result = rest_api.call(
            route.server, token, "POST", "posts", {"channel_id": route.chat, "message": message}
        )
    except MattermostApiError:
        return _failure()  # The server refused the post; the host still records it as unknown.
    except Exception:
        return {"schema_version": 1, "state": "outcome_unknown"}
    if not _posted(result, route):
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
