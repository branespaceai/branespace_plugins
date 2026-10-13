"""Registered iMessage capabilities. Import and registration perform no native I/O."""
from __future__ import annotations

import json
import re
from pathlib import Path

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

from .native_setup import inspect_setup, perform_setup_action
from .routing import COMMAND_PREFIX, InvalidEvidence, Route
from .transport import DirectTextTransport, SendOutcomeUnknown, open_native_helper

PLUGIN_ID = "ai.branespace.channel.imessage"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}


def _helper_settings(value):
    if set(value) != {"helper_path", "helper_digest"}:
        raise ValueError("invalid_imessage_settings")
    path, digest = value["helper_path"], value["helper_digest"]
    if (
        type(path) is not str or not Path(path).is_absolute() or "\0" in path
        or type(digest) is not str or re.fullmatch(r"sha256:[0-9a-f]{64}", digest) is None
    ):
        raise ValueError("invalid_imessage_settings")
    return path, digest


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _route(value):
    settings = dict(channel_settings(value["settings_json"]))
    if set(settings) != {"helper_path", "helper_digest", "chat_rowid", "account_login"}:
        raise ValueError("invalid_imessage_settings")
    rowid = settings.pop("chat_rowid")
    account_login = settings.pop("account_login")
    helper = _helper_settings(settings)
    route = Route.from_chat({
        "id": rowid, "guid": value["chat_id"], "identifier": value["participant_id"],
        "service": "iMessage", "is_group": False, "participants": [value["participant_id"]],
        "account_id": value["account_id"], "account_login": account_login,
    }, mode=value["direction"])
    return route, helper


def inspect_destinations(request, context):
    client = None
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        settings = dict(channel_settings(value["settings_json"]))
        client = open_native_helper(*_helper_settings(settings))
        destinations = []
        identities = set()
        for chat in DirectTextTransport.destinations(client):
            guid = chat.get("guid", "")
            if chat.get("service") == "SMS" or (
                type(guid) is str and guid.startswith("SMS;")
            ):
                continue
            if chat.get("is_group") is True or (
                type(guid) is str and guid.startswith("iMessage;+;")
            ):
                continue
            try:
                route = Route.from_chat(chat, mode=value["direction"])
            except InvalidEvidence:
                # Native catalogs can contain incomplete individual chats (for
                # example, absent account metadata). They are not pairable, but
                # must not hide other chats with complete, exact route evidence.
                continue
            identity = (route.account_id, route.chat_guid, route.participant)
            if identity in identities:
                raise ValueError("ambiguous_imessage_route")
            identities.add(identity)
            destinations.append({
                "account_id": route.account_id, "chat_id": route.chat_guid,
                "participant_id": route.participant, "direction": route.mode,
                "settings_json": _settings_json({
                    **settings, "chat_rowid": route.chat_id, "account_login": route.account_login,
                }),
                "label": route.participant,
            })
            if len(destinations) == 50:
                break
        return {"schema_version": 1, "destinations": destinations}
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    finally:
        if client is not None:
            client.close()


def receive_text(request, context):
    client = None
    try:
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("imessage_receiver_unavailable")
        route, helper = _route(value["route"])
        client = open_native_helper(*helper)
        transport = DirectTextTransport(client, route)
        transport.start()
        while receiver.active:
            message = transport.receive(timeout=0.25)
            if message is None:
                continue
            text = message.text
            if route.mode == "self":
                text = text.removeprefix(COMMAND_PREFIX + " ").strip()
            # Exact control parsing, deduplication and action authority belong to
            # Core. The plugin offers only validated native transport evidence.
            receiver.offer(ChannelIncomingText(
                message.message_guid, route.account_id, route.chat_guid, route.participant,
                route.mode, message.created_at.isoformat(), text,
            ))
        return {"schema_version": 1, "state": "stopped"}
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    finally:
        if client is not None:
            client.close()


def send_text(request, context):
    client = None
    try:
        value = validate_channel_payload(CHANNEL_SEND_CAPABILITY, request.payload)
        route, helper = _route(value["route"])
        client = open_native_helper(*helper)
        state = DirectTextTransport(client, route).send(value["text"])
        return {"schema_version": 1, "state": state}
    except SendOutcomeUnknown:
        return {"schema_version": 1, "state": "outcome_unknown"}
    except Exception:
        # The host has already committed a dispatch intent. It preserves an
        # uncertain result even if the provider cannot prove dispatch began.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    finally:
        if client is not None:
            client.close()


def setup_inspect(request, context):
    try:
        validate_channel_setup_payload(CHANNEL_SETUP_INSPECT_CAPABILITY, request.payload)
        result = inspect_setup()
        validate_channel_setup_payload(CHANNEL_SETUP_INSPECT_CAPABILITY, result, response=True)
        return result
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def setup_action(request, context):
    try:
        value = validate_channel_setup_payload(CHANNEL_SETUP_ACTION_CAPABILITY, request.payload)
        result = perform_setup_action(value["action_id"], value["settings_json"])
        validate_channel_setup_payload(CHANNEL_SETUP_ACTION_CAPABILITY, result, response=True)
        return result
    except Exception:
        # The host has committed the setup dispatch. A malformed/lost result
        # cannot prove that the OS/package operation did not happen.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def register(context):
    for name, handler in (
        (CHANNEL_INSPECT_CAPABILITY, inspect_destinations),
        (CHANNEL_RECEIVE_CAPABILITY, receive_text),
        (CHANNEL_SEND_CAPABILITY, send_text),
        (CHANNEL_SETUP_INSPECT_CAPABILITY, setup_inspect),
        (CHANNEL_SETUP_ACTION_CAPABILITY, setup_action),
    ):
        context.provide_capability(
            provider_id=PROVIDERS[name], capability_name=name,
            risk_class=CHANNEL_SETUP_RISKS.get(name, "high"), handler=handler
        )
        context.declare_provider_contract(
            provider_id=PROVIDERS[name], steward_plugin_id=CHANNEL_CONTRACT_STEWARD,
            contract_id=name + ".v1",
            contract_digest={**CHANNEL_CONTRACT_DIGESTS, **CHANNEL_SETUP_CONTRACT_DIGESTS}[name],
        )
