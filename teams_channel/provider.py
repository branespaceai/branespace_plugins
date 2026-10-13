"""Registered Teams capabilities. Import and registration perform no network I/O."""

from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass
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

from . import bot_api, ingress
from .bot_api import TeamsApiError
from .ingress import Ingress
from .native_setup import SETTINGS_JSON, inspect_setup, perform_setup_action
from .routing import TRANSPORT, InvalidEvidence, Route, admit_activity, guid, pairable

PLUGIN_ID = "ai.branespace.channel.teams"
CONNECTION_TYPE = PLUGIN_ID + ".connection.bot"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}
INSPECT_SECONDS = 45
_KEY_REFRESH_SECONDS = 24 * 3600
_KEY_RETRY_SECONDS = 300


@dataclass(frozen=True, repr=False)
class Bot:
    tenant: str
    client: str
    secret: str


def _failure():
    return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _bot(context, *, secret=False) -> Bot:
    """The bot's identity from Core's connection lifecycle (ADR-170 2026-09-28 amendment)."""
    connection = context.require_default_connection(CONNECTION_TYPE)
    settings = connection.settings
    tenant, client = guid(settings.get("tenant_id")), guid(settings.get("client_id"))
    value = connection.require_secret("client_secret").reveal() if secret else ""
    if secret and (type(value) is not str or not 0 < len(value) <= 1024):
        raise ValueError("teams_secret_invalid")
    return Bot(tenant, client, value)


def _route(value):
    return Route.from_route(value, dict(channel_settings(value["settings_json"])))


def _listen(bot: Bot, port: int, *, active, handle, seconds: float | None = None):
    """Run the isolated listener while active; each verified activity goes to handle."""
    keys = bot_api.signing_keys()
    with ingress.claim(port):
        listener = Ingress(port=port, audience=bot.client, keys=keys)
        listener.start()
        refreshed, refreshing = time.monotonic(), []
        deadline = None if seconds is None else time.monotonic() + seconds
        try:
            live_at = datetime.now(UTC)
            while active() and (deadline is None or time.monotonic() < deadline):
                activity = listener.take(0.25)
                now = time.monotonic()
                stale = now - refreshed > _KEY_REFRESH_SECONDS
                rotated = listener.key_refresh_wanted() and now - refreshed > _KEY_RETRY_SECONDS
                if (stale or rotated) and not refreshing:
                    refreshed = now
                    refreshing.append(_refresh(listener, refreshing))
                if activity is not None and handle(activity, live_at) is True:
                    return True
        finally:
            listener.close()
    return False


def _refresh(listener, refreshing):
    """Fetch rotated keys off the listening thread; a failure keeps the current set."""

    def run():
        try:
            listener.update_keys(bot_api.signing_keys())
        except Exception:
            pass
        finally:
            refreshing.clear()

    thread = threading.Thread(target=run, name="teams-keys", daemon=True)
    thread.start()
    return thread


def inspect_destinations(request, context):
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        if value["settings_json"] != SETTINGS_JSON:
            raise ValueError("teams_settings_changed")
        if value["direction"] != "incoming":
            # A bot has no chat with itself; you message the bot instead.
            return {"schema_version": 1, "destinations": []}
        bot = _bot(context)
        found = []

        def handle(activity, live_at):
            try:
                found.append(pairable(activity, tenant=bot.tenant, client=bot.client))
                return True
            except InvalidEvidence:
                return False  # Only a personal chat with this bot can be paired.

        _listen(bot, ingress.PORT, active=lambda: True, handle=handle, seconds=INSPECT_SECONDS)
        destinations = [
            {
                "account_id": f"{bot.tenant}:{bot.client}",
                "chat_id": item["chat"],
                "participant_id": item["user"],
                "direction": "incoming",
                "settings_json": _settings_json(
                    {
                        "client_id": bot.client,
                        "service_url": item["service_url"],
                        "tenant_id": bot.tenant,
                        "transport": TRANSPORT,
                    }
                ),
                "label": item["label"],
            }
            for item in found
        ]
        return {"schema_version": 1, "destinations": destinations}
    except Exception:
        return _failure()


def receive_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("teams_receiver_unavailable")
        route = _route(value["route"])
        bot = _bot(context)
        if (bot.tenant, bot.client) != (route.tenant, route.client):
            raise ValueError("teams_bot_changed")

        def handle(activity, live_at):
            try:
                admitted = admit_activity(
                    activity, route=route, live_at=live_at, now=datetime.now(UTC)
                )
            except InvalidEvidence:
                return False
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
            return False

        _listen(bot, ingress.PORT, active=lambda: receiver.active, handle=handle)
        return {"schema_version": 1, "state": "stopped"}
    except Exception:
        return _failure()


def send_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_SEND_CAPABILITY, request.payload)
        route = _route(value["route"])
        bot = _bot(context, secret=True)
        if (bot.tenant, bot.client) != (route.tenant, route.client):
            raise ValueError("teams_bot_changed")
        token = bot_api.access_token(bot.tenant, bot.client, bot.secret)
    except Exception:
        return _failure()  # Nothing was dispatched.
    try:
        bot_api.send_text(route.service_url, route.chat, token, value["text"])
    except TeamsApiError:
        return _failure()  # Teams refused the message; the host still records it as unknown.
    except Exception:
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
