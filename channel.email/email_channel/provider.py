"""Registered email capabilities. Import and registration perform no network I/O."""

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

from . import mail_api, polling
from .mail_api import MailRefused
from .native_setup import SETTINGS_JSON, inspect_setup, perform_setup_action
from .polling import Poller, PollingUnavailable
from .routing import (
    TRANSPORT,
    InvalidEvidence,
    Route,
    admit_message,
    app_password,
    destination_of,
    new_message_id,
    outgoing_message,
    server_settings,
)

PLUGIN_ID = "ai.branespace.channel.email"
CONNECTION_TYPE = PLUGIN_ID + ".connection.account"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}
_MAX_DESTINATIONS = 50
_INSPECT_MESSAGES = 100
_INSPECT_SECONDS = 86_400
_START_SECONDS = 30
_MAX_THREADS = 64
# The latest admitted message per route, which replies thread to. Process memory only.
_threads: dict[tuple, object] = {}
_threads_guard = threading.Lock()


def _failure():
    return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _account(context):
    """Settings and app password from Core's connection lifecycle (ADR-170 2026-09-28)."""
    connection = context.require_default_connection(CONNECTION_TYPE)
    server = server_settings(connection.settings)
    return server, app_password(connection.require_secret("app_password").reveal())


def _route(value):
    return Route.from_route(value, dict(channel_settings(value["settings_json"])))


def inspect_destinations(request, context):
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        if value["settings_json"] != SETTINGS_JSON:
            raise ValueError("email_settings_changed")
        if value["direction"] != "incoming":
            # The account never pairs with itself; you write to it from your own address.
            return {"schema_version": 1, "destinations": []}
        server, password = _account(context)
        settings = _settings_json({**server, "transport": TRANSPORT})
        mailbox = mail_api.Mailbox(server, password)
        try:
            recent = mailbox.recent_headers(_INSPECT_MESSAGES)
        finally:
            mailbox.close()
        now, labels = datetime.now(UTC), {}
        for item in sorted(recent, key=lambda found: found.uid):
            if not -30 <= (now - item.received).total_seconds() <= _INSPECT_SECONDS:
                continue
            try:
                sender, label = destination_of(item.raw, server=server)
            except InvalidEvidence:
                continue  # Unauthenticated, indirect or automatic mail is never pairable.
            labels[sender] = label  # The latest display name wins.
        destinations = [
            {
                "account_id": server["address"],
                "chat_id": sender,
                "participant_id": sender,
                "direction": "incoming",
                "settings_json": settings,
                "label": label,
            }
            for sender, label in labels.items()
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
            work()
            results.append(True)
        except BaseException:
            pass
        finally:
            done.set()

    threading.Thread(target=run, name="email-start", daemon=True).start()
    deadline = time.monotonic() + _START_SECONDS
    while not done.wait(0.25):
        if active() is not True or time.monotonic() > deadline:
            abandon()
            raise PollingUnavailable("email_start_unavailable")
    if not results:
        raise PollingUnavailable("email_start_unavailable")


def _remember(route, parent):
    with _threads_guard:
        if route.key not in _threads and len(_threads) >= _MAX_THREADS:
            _threads.clear()
        _threads[route.key] = parent


def _parent(route):
    with _threads_guard:
        return _threads.get(route.key)


def receive_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("email_receiver_unavailable")
        route = _route(value["route"])
        server, password = _account(context)
        if server != route.server:
            raise ValueError("email_connection_changed")
        poller = Poller(lambda: mail_api.Mailbox(server, password))
        with polling.claim(route.key):
            try:
                _start(poller.start, lambda: receiver.active, poller.stop)
                live_at = datetime.now(UTC)
                while receiver.active:
                    item = poller.take(0.25)
                    if item is None:
                        continue
                    try:
                        admitted = admit_message(
                            item.raw,
                            size=item.size,
                            route=route,
                            received=item.received,
                            live_at=live_at,
                            now=datetime.now(UTC),
                        )
                    except InvalidEvidence:
                        continue
                    _remember(route, admitted.parent)
                    # Exact control parsing, deduplication and action authority belong to Core.
                    receiver.offer(
                        ChannelIncomingText(
                            admitted.message_id,
                            route.account,
                            route.sender,
                            route.sender,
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
        server, password = _account(context)
        if server != route.server:
            raise ValueError("email_connection_changed")
        payload = outgoing_message(
            value["text"],
            route=route,
            parent=_parent(route),
            now=datetime.now(UTC),
            message_id=new_message_id(route.account),
        )
    except Exception:
        return _failure()  # Nothing was dispatched.
    try:
        mail_api.submit(server, password, route.account, route.sender, payload)
    except MailRefused:
        return _failure()  # Nothing was accepted; the host still records it as unknown.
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
