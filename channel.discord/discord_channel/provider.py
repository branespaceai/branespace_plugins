"""Registered Discord capabilities. Import and registration perform no network I/O."""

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

from . import gateway, rest, websocket
from .gateway import GatewaySession, GatewayUnavailable
from .native_setup import SETTINGS_JSON, inspect_setup, perform_setup_action
from .rest import DiscordApiError
from .routing import (
    DM_CHANNEL,
    SUPPRESS_EMBEDS,
    TEAM_PSEUDO_USER,
    TRANSPORT,
    InvalidEvidence,
    Route,
    admit_message,
    outgoing_text,
    snowflake,
    user_label,
)

PLUGIN_ID = "ai.branespace.channel.discord"
CONNECTION_TYPE = PLUGIN_ID + ".connection.bot"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}
_START_SECONDS = 45
_HOLD_SECONDS = 5.0


def _failure():
    return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _token(context):
    """The bot token from Core's connection lifecycle (ADR-170 2026-09-28 amendment)."""
    connection = context.require_default_connection(CONNECTION_TYPE)
    return rest.require_token(connection.require_secret("bot_token").reveal())


def _identity(token):
    """The bot user behind a token."""
    me = rest.call(token, "GET", "/users/@me").value
    if me.get("bot") is not True:
        raise ValueError("discord_bot_required")
    return snowflake(me.get("id"))


def _application(token, bot):
    """(application id, owner) of this bot's own application; a team's has no owner here."""
    app = rest.call(token, "GET", "/applications/@me").value
    application = snowflake(app.get("id"))
    linked = app.get("bot")
    if linked is not None and (type(linked) is not dict or linked.get("id") != bot):
        raise ValueError("discord_application_mismatch")
    owner = app.get("owner")
    if app.get("team") is not None:
        return application, None
    flags = owner.get("flags", 0) if type(owner) is dict else None
    if type(flags) is not int or owner.get("bot", False) is not False:
        raise ValueError("discord_owner_invalid")
    return application, None if flags & TEAM_PSEUDO_USER else owner


def _direct_channel(value, user, bot):
    """The DM channel id from Create DM, which returns the existing channel when one exists."""
    recipients = value.get("recipients", [{"id": user}])
    if (
        value.get("type") != DM_CHANNEL
        or type(value.get("type")) is not int
        or type(recipients) is not list
        or len(recipients) != 1
        or type(recipients[0]) is not dict
        or recipients[0].get("id") != user
        or snowflake(value.get("id")) in (user, bot)
    ):
        raise ValueError("discord_dm_invalid")
    return value["id"]


def _route(value):
    return Route.from_route(value, dict(channel_settings(value["settings_json"])))


def inspect_destinations(request, context):
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        if value["settings_json"] != SETTINGS_JSON:
            raise ValueError("discord_settings_changed")
        if value["direction"] != "incoming":
            # A bot has no chat with itself; you message the bot instead.
            return {"schema_version": 1, "destinations": []}
        token = _token(context)
        bot = _identity(token)
        application, owner = _application(token, bot)
        if owner is None:
            return {"schema_version": 1, "destinations": []}
        user = snowflake(owner.get("id"))
        if user == bot:
            raise ValueError("discord_owner_invalid")
        label = user_label(owner)
        # Discord keeps no queue a peek could read without listening, so the one person
        # offered is the application's owner. Create DM sends nothing and is idempotent.
        found = rest.call(token, "POST", "/users/@me/channels", {"recipient_id": user}).value
        settings = _settings_json(
            {"application_id": application, "bot_id": bot, "transport": TRANSPORT}
        )
        return {
            "schema_version": 1,
            "destinations": [
                {
                    "account_id": bot,
                    "chat_id": _direct_channel(found, user, bot),
                    "participant_id": user,
                    "direction": "incoming",
                    "settings_json": settings,
                    "label": label,
                }
            ],
        }
    except Exception:
        return _failure()


def _gateway_url(token):
    info = rest.call(token, "GET", "/gateway/bot").value
    limit = info.get("session_start_limit")
    remaining = limit.get("remaining") if type(limit) is dict else None
    # Exceeding the daily Identify limit makes Discord reset the token; never try.
    if type(remaining) is not int or remaining < 1:
        raise ValueError("discord_identify_limit")
    url = info.get("url")
    websocket.gateway_endpoint(url)
    return url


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

    threading.Thread(target=run, name="discord-start", daemon=True).start()
    deadline = time.monotonic() + _START_SECONDS
    while not done.wait(0.25):
        if active() is not True or time.monotonic() > deadline:
            abandon()
            raise GatewayUnavailable("discord_start_unavailable")
    if not results:
        raise GatewayUnavailable("discord_start_unavailable")
    return results[0]


def receive_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("discord_receiver_unavailable")
        route = _route(value["route"])
        token = _token(context)
        session = GatewaySession(
            token=token,
            bot=route.bot,
            application=route.application,
            connect=websocket.connect,
            active=lambda: receiver.active,
        )

        def connect():
            # After each step an abandoned start stops: no later request uses the token.
            if _identity(token) != route.bot:
                raise ValueError("discord_bot_changed")
            session.require_open()
            url = _gateway_url(token)
            session.require_open()
            live_at = datetime.now(UTC)  # The Gateway delivers nothing sent before Identify.
            session.start(url)
            return live_at

        with gateway.claim(route.bot):
            try:
                live_at = _start(connect, lambda: receiver.active, session.abandon)
                while receiver.active:
                    message = session.receive(timeout=0.25)
                    if message is None:
                        continue
                    try:
                        admitted = admit_message(
                            message, route=route, live_at=live_at, now=datetime.now(UTC)
                        )
                    except InvalidEvidence:
                        continue
                    # Exact control parsing, deduplication and action authority belong to Core.
                    receiver.offer(
                        ChannelIncomingText(
                            admitted.message_id,
                            route.bot,
                            route.chat,
                            route.user,
                            "incoming",
                            admitted.created_at.isoformat(),
                            admitted.text,
                        )
                    )
            finally:
                session.close()  # Before the claim is released, so no two sessions overlap.
        return {"schema_version": 1, "state": "stopped"}
    except Exception:
        return _failure()


def send_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_SEND_CAPABILITY, request.payload)
        route = _route(value["route"])
        text = outgoing_text(value["text"])
        token = _token(context)
        rest.HOLDS.wait(route.bot, limit=_HOLD_SECONDS)
    except Exception:
        return _failure()  # Nothing was dispatched.
    try:
        answer = rest.call(
            token,
            "POST",
            f"/channels/{route.chat}/messages",
            {"content": text, "allowed_mentions": {"parse": []}, "flags": SUPPRESS_EMBEDS},
        )
    except DiscordApiError as refusal:
        rest.HOLDS.note(route.bot, refusal.retry_after)
        return _failure()  # Discord refused the message; the host still records it as unknown.
    except Exception:
        return {"schema_version": 1, "state": "outcome_unknown"}
    rest.HOLDS.note(route.bot, answer.hold)
    message, author = answer.value, answer.value.get("author")
    try:
        snowflake(message.get("id"))
    except InvalidEvidence:
        return {"schema_version": 1, "state": "outcome_unknown"}
    if (
        message.get("channel_id") != route.chat
        or type(author) is not dict
        or author.get("id") != route.bot
    ):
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
