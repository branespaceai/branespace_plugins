"""Registered Zulip capabilities. Import and registration perform no network I/O."""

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

from . import api, events
from .api import Credentials, ZulipApiError
from .events import EventQueue, EventQueueUnavailable
from .native_setup import SETTINGS_JSON, inspect_setup, perform_setup_action
from .routing import (
    GENERIC_BOT,
    TRANSPORT,
    InvalidEvidence,
    Route,
    admit_event,
    outgoing_message,
    owner_label,
    server_url,
    zulip_id,
)

PLUGIN_ID = "ai.branespace.channel.zulip"
CONNECTION_TYPE = PLUGIN_ID + ".connection.bot"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}
_START_SECONDS = 30


def _failure():
    return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _connection(context):
    """Server and bot credentials through Core's connection lifecycle.

    ADR-170's 2026-09-28 amendment: only this plugin's own default connection.
    """
    connection = context.require_default_connection(CONNECTION_TYPE)
    settings = connection.settings
    if not isinstance(settings, Mapping):
        raise ValueError("zulip_settings_invalid")
    server = server_url(settings.get("server_url"))
    secret = connection.require_secret("api_key").reveal()
    return server, Credentials(settings.get("bot_email"), secret)


def _identity(server, credentials):
    """The active bot account behind a key. A person's own API key is never used."""
    me = api.call(server, credentials, "GET", "users/me")
    if me.get("is_bot") is not True or me.get("is_active") is not True:
        raise ValueError("zulip_bot_required")
    return zulip_id(me.get("user_id"))


def _generic_bot(server, credentials):
    """(bot id, owner id or None) for a generic bot; other bot types are refused."""
    bot = _identity(server, credentials)
    user = api.call(server, credentials, "GET", f"users/{bot}").get("user")
    if (
        type(user) is not dict
        or type(user.get("user_id")) is not int
        or user["user_id"] != bot
        or user.get("is_bot") is not True
        or user.get("is_active") is not True
        or type(user.get("bot_type")) is not int
        or user["bot_type"] != GENERIC_BOT
    ):
        raise ValueError("zulip_generic_bot_required")
    owner = user.get("bot_owner_id")
    if owner is None:
        return bot, None  # A legacy bot without an owner pairs with no one.
    owner = zulip_id(owner)
    if owner == bot:
        raise ValueError("zulip_owner_invalid")
    return bot, owner


def _sent(result):
    """Whether the server's answer names the new message's id."""
    try:
        zulip_id(result.get("id"))
    except InvalidEvidence:
        return False
    return True


def _route(value):
    return Route.from_route(value, dict(channel_settings(value["settings_json"])))


def _paired(context, route):
    """The connection's credentials, refused before any request if the server changed."""
    server, credentials = _connection(context)
    if server != route.server:
        raise ValueError("zulip_server_changed")
    return credentials


def inspect_destinations(request, context):
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        if value["settings_json"] != SETTINGS_JSON:
            raise ValueError("zulip_settings_changed")
        if value["direction"] != "incoming":
            # A bot has no direct message with itself; you message the bot instead.
            return {"schema_version": 1, "destinations": []}
        server, credentials = _connection(context)
        bot, owner = _generic_bot(server, credentials)
        if owner is None:
            return {"schema_version": 1, "destinations": []}
        # Only the bot's owner is offered. Listing everyone who wrote to the bot would
        # mean reading its messages or opening an event queue, and inspection does neither.
        person = api.call(server, credentials, "GET", f"users/{owner}").get("user")
        try:
            label = owner_label(person, owner)
        except InvalidEvidence:
            return {"schema_version": 1, "destinations": []}  # Inactive, bot or stub owners.
        settings = _settings_json(
            {"bot_user_id": bot, "server_url": server, "transport": TRANSPORT}
        )
        destination = {
            "account_id": str(bot),
            "chat_id": str(owner),
            "participant_id": str(owner),
            "direction": "incoming",
            "settings_json": settings,
            "label": label,
        }
        return {"schema_version": 1, "destinations": [destination]}
    except Exception:
        return _failure()


def _start(work, active, abandon):
    """Register off-thread, so revocation or shutdown never waits on the network."""
    done, results = threading.Event(), []

    def run():
        try:
            results.append(work())
        except BaseException:
            pass
        finally:
            done.set()

    threading.Thread(target=run, name="zulip-start", daemon=True).start()
    deadline = time.monotonic() + _START_SECONDS
    while not done.wait(0.25):
        if active() is not True or time.monotonic() > deadline:
            abandon()
            raise EventQueueUnavailable("zulip_start_unavailable")
    if not results:
        raise EventQueueUnavailable("zulip_start_unavailable")
    return results[0]


def receive_text(request, context):
    try:
        # Core records the moment it started listening before this call and ends intake
        # for any older message. Zulip floors message times to whole seconds, so one sent
        # in the second listening started may look older: it is dropped here instead.
        live_at = datetime.now(UTC)
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("zulip_receiver_unavailable")
        route = _route(value["route"])
        credentials = _paired(context, route)

        def call(method, path, params, timeout):
            return api.call(route.server, credentials, method, path, params, timeout=timeout)

        queue = EventQueue(call)

        def start():
            # The key must still be the paired generic bot's, still owned by the paired person.
            if _generic_bot(route.server, credentials) != (route.bot_user, route.user):
                raise ValueError("zulip_bot_changed")
            queue.start()
            return True

        with events.claim(route.server, route.bot_user):
            try:
                _start(start, lambda: receiver.active, queue.stop)
                while receiver.active:
                    event = queue.take(timeout=0.25)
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
                            route.account,
                            route.chat,
                            route.chat,
                            "incoming",
                            admitted.created_at.isoformat(),
                            admitted.text,
                        )
                    )
            finally:
                queue.stop()  # Before the claim is released, so no second reader overlaps.
        return {"schema_version": 1, "state": "stopped"}
    except Exception:
        return _failure()


def send_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_SEND_CAPABILITY, request.payload)
        route = _route(value["route"])
        message = outgoing_message(value["text"])
        credentials = _paired(context, route)
        # A read, before anything is sent: only the paired bot may send this reply.
        if _identity(route.server, credentials) != route.bot_user:
            raise ValueError("zulip_bot_changed")
    except Exception:
        return _failure()  # Nothing was dispatched.
    fields = {"type": "direct", "to": json.dumps([route.user]), "content": message}
    try:
        result = api.call(route.server, credentials, "POST", "messages", fields)
    except ZulipApiError:
        return _failure()  # The server refused the message; the host still records it as unknown.
    except Exception:
        return {"schema_version": 1, "state": "outcome_unknown"}
    if not _sent(result):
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
