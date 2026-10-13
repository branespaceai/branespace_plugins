"""Registered WhatsApp capabilities. Import and registration perform no native I/O."""

from __future__ import annotations

import json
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

from . import devices, helper
from .native_setup import inspect_setup, perform_setup_action
from .routing import InvalidEvidence, Route, admit_text, phone_label
from .session import REGISTRY, SendOutcomeUnknown, SessionKey

PLUGIN_ID = "ai.branespace.channel.whatsapp"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}
_INSPECT_KEYS = frozenset(("node_path", "node_digest", "helper_digest", "device_id"))
_ROUTE_KEYS = _INSPECT_KEYS | {"account_lid"}
# Covers a listener restart, such as /new replacing the route's transport.
_SEND_WAIT_SECONDS = 20


def _failure():
    return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _settings(value, keys):
    settings = dict(channel_settings(value))
    if set(settings) != keys or any(type(item) is not str for item in settings.values()):
        raise ValueError("invalid_whatsapp_settings")
    return settings


def _route(value):
    settings = _settings(value["settings_json"], _ROUTE_KEYS)
    route = Route.from_route(value, lid=settings["account_lid"])
    key = SessionKey(
        settings["device_id"],
        settings["node_path"],
        settings["node_digest"],
        settings["helper_digest"],
    )
    return route, key, settings


def inspect_destinations(request, context):
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        settings = _settings(value["settings_json"], _INSPECT_KEYS)
        helper.require_identity(settings)
        device = devices.linked_device(settings["device_id"])
        if device is None:
            raise ValueError("whatsapp_device_unavailable")
        if value["direction"] != "self":
            # This release pairs only the account's own "Message yourself" chat.
            return {"schema_version": 1, "destinations": []}
        return {
            "schema_version": 1,
            "destinations": [
                {
                    "account_id": device.account,
                    "chat_id": device.account,
                    "participant_id": device.account,
                    "direction": "self",
                    "settings_json": _settings_json({**settings, "account_lid": device.lid}),
                    "label": f"Message yourself ({phone_label(device.account)})",
                }
            ],
        }
    except Exception:
        return _failure()


def receive_text(request, context):
    session = None
    try:
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("whatsapp_receiver_unavailable")
        route, key, settings = _route(value["route"])
        current = helper.require_identity(settings)
        device = devices.linked_device(key.device_id)
        if device is None or (device.account, device.lid) != (route.account, route.lid):
            raise ValueError("whatsapp_device_changed")
        session = REGISTRY.open(
            key,
            route,
            device=device.path,
            command=helper.command(current, "session", device.path),
            env=helper.environment(current.node_path),
            cwd=current.helper_dir,
            active=lambda: receiver.active,
        )
        while receiver.active:
            message = session.receive(timeout=0.25)
            if message is None:
                continue
            try:
                admitted = admit_text(
                    message, route=route, live_at=session.live_at, now=datetime.now(UTC)
                )
            except InvalidEvidence:
                continue
            # Exact control parsing, deduplication and action authority belong to
            # Core. The plugin offers only validated transport evidence.
            receiver.offer(
                ChannelIncomingText(
                    admitted.message_id,
                    route.account,
                    route.account,
                    route.account,
                    "self",
                    admitted.created_at.isoformat(),
                    admitted.text,
                )
            )
        return {"schema_version": 1, "state": "stopped"}
    except Exception:
        return _failure()
    finally:
        if session is not None:
            REGISTRY.release(session)


def send_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_SEND_CAPABILITY, request.payload)
        route, key, _ = _route(value["route"])
        session = REGISTRY.find(key, route, timeout=_SEND_WAIT_SECONDS)
        if session is None:
            raise ValueError("whatsapp_session_unavailable")
        return {"schema_version": 1, "state": session.send(value["text"])}
    except SendOutcomeUnknown:
        return {"schema_version": 1, "state": "outcome_unknown"}
    except Exception:
        # The host has already committed a dispatch intent. It preserves an
        # uncertain result even when this call provably dispatched nothing.
        return _failure()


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
        # The host has committed the setup dispatch. A malformed or lost result
        # cannot prove that the package, device or OS operation did not happen.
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
