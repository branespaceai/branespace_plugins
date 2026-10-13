"""Registered Google Chat capabilities. Import and registration perform no network I/O."""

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

from . import google_api, pubsub, service_account
from .google_api import CHAT_SCOPE, PUBSUB_SCOPE, GoogleApiError, GoogleIdle, GoogleUnavailable
from .native_setup import SETTINGS_JSON, inspect_setup, perform_setup_action
from .pubsub import Puller, PullingUnavailable
from .routing import (
    MESSAGE,
    SUBSCRIPTION,
    TRANSPORT,
    USER,
    InvalidEvidence,
    Route,
    admit_event,
    chat_label,
    direct_space,
    display_name,
    identity,
    outgoing_text,
    removed_from,
    subscription_path,
    topic_path,
)

PLUGIN_ID = "ai.branespace.channel.googlechat"
CONNECTION_TYPE = PLUGIN_ID + ".connection.service_account"
PROVIDERS = {
    CHANNEL_INSPECT_CAPABILITY: PLUGIN_ID + ".inspect",
    CHANNEL_RECEIVE_CAPABILITY: PLUGIN_ID + ".receive_text",
    CHANNEL_SEND_CAPABILITY: PLUGIN_ID + ".send_text",
    CHANNEL_SETUP_INSPECT_CAPABILITY: PLUGIN_ID + ".setup.inspect",
    CHANNEL_SETUP_ACTION_CAPABILITY: PLUGIN_ID + ".setup.action",
}
_START_SECONDS = 30
_LABEL_SECONDS = 300
SEND_SPACING_SECONDS = 1.1  # Chat allows one message a second per space.
_labels: dict[tuple[str, str], tuple[float, str]] = {}
_labels_guard = threading.Lock()
_send_lock = threading.Lock()  # Sends are serialized, so each space's pacing holds.
_last_send: dict[str, float] = {}


def _failure():
    return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def _settings_json(settings):
    return json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _account(context):
    """The key from Core's connection lifecycle (ADR-170 2026-09-28 amendment)."""
    connection = context.require_default_connection(CONNECTION_TYPE)
    return service_account.parse_key(connection.require_secret("service_account_key").reveal())


def _route(value):
    return Route.from_route(value, dict(channel_settings(value["settings_json"])))


def _same_account(account, route):
    """The key still belongs to the route's service account and project."""
    if (account.email, account.project) != (route.account, route.project):
        raise ValueError("googlechat_account_changed")


def _verify_subscription(token, project):
    """Metadata only: nothing is pulled, acknowledged or returned to the backlog."""
    subscription = subscription_path(project)
    pubsub.check_subscription(google_api.get_subscription(token, subscription), project)
    if not pubsub.granted(
        google_api.permissions(token, subscription, [pubsub.CONSUME]), pubsub.CONSUME
    ):
        raise PullingUnavailable("googlechat_subscription_denied")
    # Advisory: a key that can also publish could forge its own inbound events. The
    # answer may fail open, which only refuses falsely; it proves nothing about others.
    if pubsub.granted(
        google_api.permissions(token, topic_path(project), [pubsub.PUBLISH]), pubsub.PUBLISH
    ):
        raise PullingUnavailable("googlechat_key_can_publish")


def _human(listed):
    """The one person in a direct message: (users/N, display name)."""
    members = listed.get("memberships", []) if type(listed) is dict else None
    if type(members) is not list or listed.get("nextPageToken") or len(members) != 1:
        raise InvalidEvidence("single_person_required")
    [membership] = members
    member = membership.get("member") if type(membership) is dict else None
    if (
        type(member) is not dict
        or member.get("type") != "HUMAN"
        or member.get("isAnonymous") is True
        or membership.get("state", "JOINED") != "JOINED"
    ):
        raise InvalidEvidence("single_person_required")
    return identity(member.get("name"), USER), display_name(member.get("displayName"))


def _cached_name(account, user, name):
    """The first name seen, for a while, so Core's three inspections list identical labels."""
    now = time.monotonic()
    with _labels_guard:
        cached = _labels.get((account, user))
        if cached is not None and cached[0] > now:
            return cached[1]
        if len(_labels) > 512:
            _labels.clear()
        _labels[(account, user)] = (now + _LABEL_SECONDS, name)
    return name


def _direct_messages(token, account):
    """(space, user, name) of the app's direct message with one person, if there is one.

    Direct messages with more than one person mean the app is visible beyond you.
    Names cannot be compared reliably (look-alike letters from other scripts pass
    any standard-library comparison), so nothing is listed until only one remains.
    """
    listed = google_api.direct_messages(token)
    spaces = listed.get("spaces", [])
    if type(spaces) is not list or len(spaces) > 100 or listed.get("nextPageToken"):
        raise ValueError("googlechat_spaces_invalid")
    names = []
    for space in spaces:
        try:
            if type(space) is not dict or space.get("singleUserBotDm") is not True:
                raise InvalidEvidence("direct_message_required")
            if space.get("spaceType") != "DIRECT_MESSAGE":
                raise InvalidEvidence("direct_message_required")
            names.append(direct_space(space))
        except InvalidEvidence:
            continue  # Spaces, group chats and incomplete metadata are never pairable.
    if len(names) > 1:
        raise ValueError("googlechat_restrict_visibility")
    found = []
    for name in names:
        try:
            user, display = _human(google_api.human_members(token, name))
        except InvalidEvidence:
            continue
        found.append((name, user, _cached_name(account, user, display)))
    return found


def _destinations(account, found):
    settings = _settings_json(
        {"project": account.project, "subscription": SUBSCRIPTION, "transport": TRANSPORT}
    )
    return [
        {
            "account_id": account.email,
            "chat_id": space,
            "participant_id": user,
            "direction": "incoming",
            "settings_json": settings,
            "label": chat_label(name, user),
        }
        for space, user, name in found
    ]


def inspect_destinations(request, context):
    try:
        value = validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, request.payload)
        if value["settings_json"] != SETTINGS_JSON:
            raise ValueError("googlechat_settings_changed")
        if value["direction"] != "incoming":
            # An app has no chat with itself; you message the app instead.
            return {"schema_version": 1, "destinations": []}
        account = _account(context)
        pubsub_token = service_account.access_token(account, PUBSUB_SCOPE)
        chat_token = service_account.access_token(account, CHAT_SCOPE)
        _verify_subscription(pubsub_token, account.project)
        destinations = _destinations(account, _direct_messages(chat_token, account.email))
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

    threading.Thread(target=run, name="googlechat-start", daemon=True).start()
    deadline = time.monotonic() + _START_SECONDS
    while not done.wait(0.25):
        if active() is not True or time.monotonic() > deadline:
            abandon()
            raise PullingUnavailable("googlechat_start_unavailable")
    if not results:
        raise PullingUnavailable("googlechat_start_unavailable")
    return results[0]


def _not_fresh(error):
    """Core's own freshness recheck refused this message; it is dropped, not fatal."""
    return isinstance(error, RuntimeError) and error.args[:1] == ("channel_message_not_fresh",)


def _handle(received, *, route, live_at, seen, receiver):
    """True when intake must end after this batch is acknowledged."""
    try:
        event, published = pubsub.decode_event(received.message)
        now = datetime.now(UTC)
        if removed_from(event, route=route, published=published, live_at=live_at, now=now):
            return True  # You removed the app from this direct message.
        admitted = admit_event(event, route=route, published=published, live_at=live_at, now=now)
        incoming = ChannelIncomingText(
            admitted.message_id,
            route.account,
            route.chat,
            route.user,
            "incoming",
            admitted.created_at.isoformat(),
            admitted.text,
        )
    except Exception:
        return False  # Malformed, foreign, stale or unsupported: acknowledged and dropped.
    if not seen.add(admitted.message_id):
        return False  # Pub/Sub delivered it again.
    try:
        # Exact control parsing, durable deduplication and authority belong to Core.
        receiver.offer(incoming)
    except Exception as error:
        if _not_fresh(error):
            return False
        raise  # Revoked or overflowing: stop without acknowledging this message.
    return False


def receive_text(request, context):
    try:
        live_at = datetime.now(UTC)
        value = validate_channel_payload(CHANNEL_RECEIVE_CAPABILITY, request.payload)
        receiver = context.channel_receive
        if receiver.context_id != CHANNEL_RECEIVER_CONTEXT_ID or receiver.active is not True:
            raise ValueError("googlechat_receiver_unavailable")
        route = _route(value["route"])
        # Revealed once and kept for the listener's life; dropped when it stops.
        account = _account(context)
        _same_account(account, route)
        credentials = service_account.Credentials(account)
        del account
        try:
            with pubsub.claim(route.subscription):
                _listen(credentials, route, live_at, receiver)
        finally:
            credentials.close()
        return {"schema_version": 1, "state": "stopped"}
    except Exception:
        return _failure()


def _listen(credentials, route, live_at, receiver):
    def pull(timeout):
        try:
            token = credentials.token(PUBSUB_SCOPE, before_mint=puller.require_live)
        except GoogleIdle:
            # Only the long pull itself may idle; a stalled token grant is a failed pull.
            raise GoogleUnavailable("google_unreachable") from None
        return pubsub.parse_batch(
            google_api.pull(
                token, route.subscription, max_messages=pubsub.MAX_MESSAGES, timeout=timeout
            )
        )

    def ack(ack_ids):
        token = credentials.token(PUBSUB_SCOPE, before_mint=puller.require_live)
        google_api.acknowledge(token, route.subscription, ack_ids)

    def alive():
        if receiver.active is not True:
            return False
        puller.confirm_active()  # The receiver answers only on this thread.
        return True

    def connect():
        _verify_subscription(credentials.token(PUBSUB_SCOPE), route.project)
        puller.start()

    puller = Puller(pull, ack)
    try:
        if not alive():
            return
        _start(connect, alive, puller.stop)
        seen = pubsub.Seen()
        while alive():
            batch = puller.take(0.25)
            if batch is None:
                continue
            ack_ids, end = [], False
            for received in batch:
                end = _handle(received, route=route, live_at=live_at, seen=seen, receiver=receiver)
                ack_ids.append(received.ack_id)
                if end:
                    break
            puller.handled(ack_ids, end=end)
    finally:
        puller.stop()  # Before the claim is released, so no later pull can follow.


def _pace(space):
    """Waits out Chat's per-space write rate; a delay before the one attempt, never a retry."""
    last = _last_send.get(space)
    if last is not None:
        rest = SEND_SPACING_SECONDS - (time.monotonic() - last)
        if rest > 0:
            time.sleep(rest)


def _sent(space):
    now = time.monotonic()
    if len(_last_send) > 64:
        for key in [key for key, at in _last_send.items() if now - at > SEND_SPACING_SECONDS]:
            del _last_send[key]
    _last_send[space] = now


def send_text(request, context):
    try:
        value = validate_channel_payload(CHANNEL_SEND_CAPABILITY, request.payload)
        route = _route(value["route"])
        text = outgoing_text(value["text"])
    except Exception:
        return _failure()  # Nothing was dispatched.
    with _send_lock:
        try:
            _pace(route.chat)
            # Resolving the secret is Core's authority recheck, so it follows the pause:
            # a Stop or Disable meanwhile fences the POST. A token grant takes time too,
            # so a new grant is followed by the same recheck before the POST.
            account = _account(context)
            _same_account(account, route)
            token = service_account.access_token(
                account, CHAT_SCOPE, after_mint=lambda: _same_account(_account(context), route)
            )
        except Exception:
            return _failure()  # Nothing was dispatched.
        try:
            result = google_api.create_message(token, route.chat, text)
        except GoogleApiError:
            return _failure()  # Chat refused the message; the host still records it as unknown.
        except Exception:
            return {"schema_version": 1, "state": "outcome_unknown"}
        finally:
            _sent(route.chat)
    name = result.get("name")
    if (
        type(name) is not str
        or MESSAGE.fullmatch(name) is None
        or not name.startswith(route.chat + "/messages/")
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
