"""Registered Telegram capabilities. Import and registration perform no network I/O."""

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

from . import bot_api, polling
from .bot_api import TelegramApiError
from .native_setup import SETTINGS_JSON, inspect_setup, perform_setup_action
from .polling import Poller, PollingUnavailable
from .routing import (
    TRANSPORT,
    InvalidEvidence,
    Route,
    admit_message,
    bot_username,
    chat_label,
    outgoing_text,
    private_sender,
    telegram_id,
)

PLUGIN_ID = "ai.branespace.channel.telegram"
CONNECTION_TYPE = PLUGIN_ID + ".connection.bot"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}
_MAX_DESTINATIONS = 50
_START_SECONDS = 30


def _failure():
    return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _token(context):
    """The bot token from Core's connection lifecycle (ADR-170 2026-09-28 amendment)."""
    connection = context.require_default_connection(CONNECTION_TYPE)
    return bot_api.require_token(connection.require_secret("bot_token").reveal())


def _bot_of(token):
    """The bot id every token begins with."""
    return telegram_id(token.partition(":")[0])


def _identity(token):
    """(bot id, username) for a bot free of webhooks; this plugin never changes a webhook."""
    me = bot_api.call(token, "getMe", {})
    if type(me) is not dict or me.get("is_bot") is not True:
        raise ValueError("telegram_bot_required")
    bot = telegram_id(me.get("id"))
    if bot != _bot_of(token):
        raise ValueError("telegram_identity_mismatch")
    hook = bot_api.call(token, "getWebhookInfo", {})
    if type(hook) is not dict or hook.get("url") != "":
        raise ValueError("telegram_webhook_active")
    return bot, bot_username(me.get("username"))


def _route(value):
    return Route.from_route(value, dict(channel_settings(value["settings_json"])))


def inspect_destinations(request, context):
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        if value["settings_json"] != SETTINGS_JSON:
            raise ValueError("telegram_settings_changed")
        if value["direction"] != "incoming":
            # A bot has no chat with itself; you message the bot instead.
            return {"schema_version": 1, "destinations": []}
        token = _token(context)
        bot, _ = _identity(token)
        settings = _settings_json({"bot_id": bot, "transport": TRANSPORT})
        # A peek without an offset confirms nothing. Refused while this bot listens here,
        # because a second reader would end the listener's poll.
        with polling.claim(bot):
            updates = bot_api.call(
                token,
                "getUpdates",
                {"limit": 100, "timeout": 0, "allowed_updates": list(polling.ALLOWED_UPDATES)},
            )
        if type(updates) is not list or len(updates) > 100:
            raise ValueError("telegram_updates_invalid")
        labels = {}
        for update in updates:
            try:
                user, sender = private_sender(
                    update.get("message") if type(update) is dict else None
                )
                labels[user] = chat_label(sender)  # The latest profile wins.
            except InvalidEvidence:
                continue  # Groups, channels, bots and incomplete senders are never pairable.
        destinations = [
            {
                "account_id": bot,
                "chat_id": user,
                "participant_id": user,
                "direction": "incoming",
                "settings_json": settings,
                "label": label,
            }
            for user, label in labels.items()
            if user != bot
        ]
        destinations.sort(key=lambda item: (item["label"], item["chat_id"]))
        return {"schema_version": 1, "destinations": destinations[:_MAX_DESTINATIONS]}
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

    threading.Thread(target=run, name="telegram-start", daemon=True).start()
    deadline = time.monotonic() + _START_SECONDS
    while not done.wait(0.25):
        if active() is not True or time.monotonic() > deadline:
            abandon()
            raise PollingUnavailable("telegram_start_unavailable")
    if not results:
        raise PollingUnavailable("telegram_start_unavailable")
    return results[0]


def receive_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("telegram_receiver_unavailable")
        route = _route(value["route"])
        token = _token(context)
        if _bot_of(token) != route.bot:
            raise ValueError("telegram_bot_changed")
        poller = Poller(
            lambda params, timeout: bot_api.call(token, "getUpdates", params, timeout=timeout)
        )

        def connect():
            bot, username = _identity(token)
            if bot != route.bot:
                raise ValueError("telegram_bot_changed")
            poller.start()
            return username

        with polling.claim(route.bot):
            try:
                username = _start(connect, lambda: receiver.active, poller.stop)
                live_at = datetime.now(UTC)
                while receiver.active:
                    update = poller.take(0.25)
                    if update is None:
                        continue
                    try:
                        admitted = admit_message(
                            update,
                            route=route,
                            username=username,
                            live_at=live_at,
                            now=datetime.now(UTC),
                        )
                    except InvalidEvidence:
                        continue
                    # Exact control parsing, deduplication and action authority belong to Core.
                    receiver.offer(
                        ChannelIncomingText(
                            admitted.message_id,
                            route.bot,
                            route.user,
                            route.user,
                            "incoming",
                            admitted.created_at.isoformat(),
                            admitted.text,
                        )
                    )
            finally:
                poller.stop()  # Before the claim is released, so no later read can follow.
        return {"schema_version": 1, "state": "stopped"}
    except Exception:
        return _failure()


def send_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_SEND_CAPABILITY, request.payload)
        route = _route(value["route"])
        text = outgoing_text(value["text"])
        token = _token(context)
        if _bot_of(token) != route.bot:
            raise ValueError("telegram_bot_changed")
    except Exception:
        return _failure()  # Nothing was dispatched.
    try:
        result = bot_api.call(
            token,
            "sendMessage",
            {
                "chat_id": int(route.user),
                "text": text,
                "link_preview_options": {"is_disabled": True},
            },
        )
    except TelegramApiError:
        return _failure()  # Telegram refused the message; the host still records it as unknown.
    except Exception:
        return {"schema_version": 1, "state": "outcome_unknown"}
    chat = result.get("chat") if type(result) is dict else None
    if (
        type(chat) is not dict
        or chat.get("id") != int(route.user)
        or type(result.get("message_id")) is not int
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
