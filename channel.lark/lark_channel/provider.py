"""Registered Lark and Feishu capabilities. Import and registration perform no network I/O."""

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
from .api import Credentials, LarkApiError
from .events import LongConnection, LongConnectionUnavailable
from .native_setup import SETTINGS_JSON, inspect_setup, perform_setup_action
from .routing import (
    TRANSPORT,
    InvalidEvidence,
    Route,
    admit_event,
    app_id,
    message_body,
    message_id,
    open_id,
    owner_label,
)

PLUGIN_ID = "ai.branespace.channel.lark"
CONNECTION_TYPE = PLUGIN_ID + ".connection.app"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}
ENABLED = 2  # bot/v3/info activate_status: enabled in the tenant.
CUSTOM_APP = 0  # application/v6 scene_type: a custom (self-built) app.
# Send refusals Lark documents with HTTP 400 for POST /open-apis/im/v1/messages. Any
# other answer, including 230049 ("The message is being sent"), leaves the outcome unknown.
REFUSED = frozenset(
    (
        230001, 230002, 230006, 230013, 230015, 230017, 230018, 230019, 230020, 230022,
        230025, 230027, 230028, 230029, 230034, 230035, 230036, 230038, 230053, 230054,
        230055, 230075, 230099,
    )
)  # fmt: skip
_START_SECONDS = 30


def _failure():
    return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _connection(context):
    """The app's credentials through Core's connection lifecycle.

    ADR-170's 2026-09-28 amendment: only this plugin's own default connection.
    """
    connection = context.require_default_connection(CONNECTION_TYPE)
    settings = connection.settings
    if not isinstance(settings, Mapping):
        raise ValueError("lark_settings_invalid")
    secret = connection.require_secret("app_secret").reveal()
    return Credentials(settings.get("platform"), settings.get("app_id"), secret)


def _bot(credentials, token):
    """The app's bot, enabled in the tenant: its open_id."""
    bot = api.call(credentials, api.BOT, token=token).get("bot")
    if type(bot) is not dict or type(bot.get("activate_status")) is not int:
        raise ValueError("lark_bot_unavailable")
    if bot["activate_status"] != ENABLED:
        raise ValueError("lark_bot_unavailable")
    return open_id(bot.get("open_id"))


def _owner(credentials, token):
    """(creator's open_id, app name) of this custom app, read with the app's own token."""
    data = api.call(credentials, api.APP, token=token).get("data")
    app = data.get("app") if type(data) is dict else None
    if (
        type(app) is not dict
        or app.get("app_id") != credentials.app_id
        or type(app.get("scene_type")) is not int
        or app["scene_type"] != CUSTOM_APP
    ):
        raise ValueError("lark_custom_app_required")
    return open_id(app.get("creator_id")), app.get("app_name")


def _sent(answer):
    """Whether the answer names the new message's id."""
    data = answer.get("data")
    try:
        message_id(data.get("message_id") if type(data) is dict else None)
    except InvalidEvidence:
        return False
    return True


def _route(value):
    return Route.from_route(value, dict(channel_settings(value["settings_json"])))


def _paired(context, route):
    """The connection's credentials, refused before any request if the app changed."""
    credentials = _connection(context)
    if (credentials.platform, credentials.app_id) != (route.platform, route.app_id):
        raise ValueError("lark_app_changed")
    return credentials


def inspect_destinations(request, context):
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        if value["settings_json"] != SETTINGS_JSON:
            raise ValueError("lark_settings_changed")
        if value["direction"] != "incoming":
            # A bot has no chat with itself; you message the bot instead.
            return {"schema_version": 1, "destinations": []}
        credentials = _connection(context)
        token = api.tenant_token(credentials)
        bot = _bot(credentials, token)
        # Only the app's creator is offered. Lark's chat list leaves out one-to-one chats,
        # and finding everyone who wrote to the bot would mean listening, which
        # inspection never does.
        owner, name = _owner(credentials, token)
        if owner == bot:
            return {"schema_version": 1, "destinations": []}
        settings = _settings_json(
            {
                "app_id": app_id(credentials.app_id),
                "bot_open_id": bot,
                "platform": credentials.platform,
                "transport": TRANSPORT,
            }
        )
        destination = {
            "account_id": credentials.app_id,
            "chat_id": owner,
            "participant_id": owner,
            "direction": "incoming",
            "settings_json": settings,
            "label": owner_label(name, owner, credentials.platform),
        }
        return {"schema_version": 1, "destinations": [destination]}
    except Exception:
        return _failure()


def _open(connection, credentials, route):
    """On the start thread: check the app is still the paired one, then connect.

    Before each request it checks that intake was not abandoned, so no request
    starts after `_start` abandons it, within 0.25 seconds of Core revoking or the
    start deadline passing; a request already under way finishes, and its answer is
    dropped.
    """
    connection.require_open()
    token = api.tenant_token(credentials)
    connection.require_open()
    if _bot(credentials, token) != route.bot:
        raise ValueError("lark_app_changed")  # Not the paired bot.
    connection.require_open()
    if _owner(credentials, token)[0] != route.user:
        raise ValueError("lark_app_changed")  # No longer the paired person's app.
    connection.require_open()
    url, config = api.endpoint(credentials)
    connection.start(route.platform, url, config)  # Checks again before and after connecting.
    return True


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

    threading.Thread(target=run, name="lark-start", daemon=True).start()
    deadline = time.monotonic() + _START_SECONDS
    while not done.wait(0.25):
        if active() is not True or time.monotonic() > deadline:
            abandon()
            raise LongConnectionUnavailable("lark_start_unavailable")
    if not results:
        raise LongConnectionUnavailable("lark_start_unavailable")
    return results[0]


def receive_text(request, context):
    try:
        # Core records the moment it started listening before this call and ends intake
        # for any older message; this later moment is the plugin's own live tail.
        live_at = datetime.now(UTC)
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("lark_receiver_unavailable")
        route = _route(value["route"])
        credentials = _paired(context, route)
        connection = LongConnection()
        with events.claim(route.platform, route.app_id):
            try:
                _start(
                    lambda: _open(connection, credentials, route),
                    lambda: receiver.active,
                    connection.abandon,
                )
                while receiver.active:
                    delivery = connection.receive(timeout=0.25)
                    if delivery is None:
                        continue
                    try:
                        admitted = admit_event(
                            delivery.event, route=route, live_at=live_at, now=datetime.now(UTC)
                        )
                    except InvalidEvidence:
                        connection.ack(delivery)  # Refused for good: no push again.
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
                    connection.ack(delivery)  # Only after Core took the message.
            finally:
                connection.close()  # Before the claim is released, so no second socket overlaps.
        return {"schema_version": 1, "state": "stopped"}
    except Exception:
        return _failure()


def send_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_SEND_CAPABILITY, request.payload)
        route = _route(value["route"])
        body = message_body(route.user, value["text"])
        credentials = _paired(context, route)
        token = api.tenant_token(credentials)
        # A read, before anything is sent: only the paired app's bot may send this reply.
        if _bot(credentials, token) != route.bot:
            raise ValueError("lark_app_changed")
    except Exception:
        return _failure()  # Nothing was dispatched.
    try:
        answer = api.call(credentials, api.SEND, body, token=token)
    except LarkApiError as error:
        if error.status == 400 and error.code in REFUSED:
            return _failure()  # Lark refused the message; the host still records it as unknown.
        return {"schema_version": 1, "state": "outcome_unknown"}
    except Exception:
        return {"schema_version": 1, "state": "outcome_unknown"}
    if not _sent(answer):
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
