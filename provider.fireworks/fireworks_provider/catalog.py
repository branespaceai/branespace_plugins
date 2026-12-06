"""Fireworks model evidence: one Get Model card per request, the serverless list for
the account catalog, secretless options and the documented static tool claims."""

from collections import Counter
from datetime import datetime

from branespace.plugin_api.model_context import model_context_facts_payload

from fireworks_provider.api import (
    CATALOG_URL,
    MAX_SAFE_INTEGER,
    PROVIDER_ID,
    FireworksProviderError,
    model_url,
    request_json,
    valid_model_id,
)
from fireworks_provider.transport import FireworksHttpTransportError

# Explicit adapter claims, independent of account discovery: the "AI agents with
# tool use" row of Fireworks' recommended-models guide, read 2026-12-05. A tool
# round still needs the model's own card to say supportsTools.
TOOL_MODEL_IDS = frozenset(
    (
        "accounts/fireworks/models/deepseek-v4p1-flash-1017",
        "accounts/fireworks/models/glm-5p3",
        "accounts/fireworks/models/kimi-k3p1-pro",
        "accounts/fireworks/models/minimax-m3",
    )
)
# Get Model's state enum. A model that is uploading, validating or failed is not
# ready to serve; an omitted state is the enum default, STATE_UNSPECIFIED.
SERVABLE_STATES = frozenset((None, "READY", "STATE_UNSPECIFIED"))
CARD_FLAGS = ("supportsImageInput", "supportsTools", "supportsServerless")
CARD_MAX_RESPONSE_BYTES = 4 * 1024 * 1024
CARD_TIMEOUT_SECONDS = 10
# One page of List Models holds at most 200 models.
MAX_CATALOG_ROWS = 200
CATALOG_MAX_RESPONSE_BYTES = 16 * 1024 * 1024
CATALOG_TIMEOUT_SECONDS = 20
CATALOG_QUERY_SCHEMA = "model.provider_account_catalog.query.v1"


def _context_length(card):
    value = card.get("contextLength")
    if value is None or (type(value) is int and value == 0):
        # Omitted or zero: Fireworks reported no window for this model.
        return None
    if type(value) is not int or not 1 <= value <= MAX_SAFE_INTEGER:
        raise FireworksProviderError()
    return value


def context_facts(card):
    # contextLength is the model's maximum context, shared by the prompt and
    # max_tokens. Fireworks reports no separate completion cap and no revision.
    return model_context_facts_payload(
        context_window_tokens=_context_length(card), output_token_limit=None
    )


def validated_card(card, expected=None):
    """Check every field this plugin reads; nothing else in the card is used."""
    if type(card) is not dict or not valid_model_id(card.get("name")):
        raise FireworksProviderError()
    if expected is not None and card["name"] != expected:
        raise FireworksProviderError()
    state = card.get("state")
    if state is not None and type(state) is not str:
        raise FireworksProviderError()
    if any(card.get(flag) is not None and type(card[flag]) is not bool for flag in CARD_FLAGS):
        raise FireworksProviderError()
    conversation = card.get("conversationConfig")
    if conversation is not None and type(conversation) is not dict:
        raise FireworksProviderError()
    context_facts(card)
    return card


def servable(card):
    return card.get("state") in SERVABLE_STATES


def image_support(card):
    # Only an explicit true sends image bytes; an omitted flag is not a claim.
    return card.get("supportsImageInput") is True


def model_card(connection, model, timeout=CARD_TIMEOUT_SECONDS, *, tools=False):
    """One content-free Get Model read for the exact selected resource."""
    try:
        raw = request_json(
            connection=connection,
            url=model_url(model),
            timeout=timeout,
            max_response_bytes=CARD_MAX_RESPONSE_BYTES,
        )
    except FireworksHttpTransportError as error:
        # This read comes before anything is sent. An unreachable or silent
        # Fireworks is therefore a definite provider_unavailable, not the
        # uncertain timeout or transport_failed of a request that may have run.
        if error.failure_code in ("timeout", "transport_failed"):
            raise FireworksHttpTransportError("provider_unavailable") from None
        raise
    card = validated_card(raw, model)
    if not servable(card):
        raise FireworksHttpTransportError("resource_unavailable")
    if tools and card.get("supportsTools") is not True:
        # Fireworks' function-calling guide: check the model's supportsTools.
        raise FireworksHttpTransportError("request_rejected")
    return card


def _owner(card):
    # The account segment of accounts/<account>/models/<model>.
    return card["name"].split("/")[1]


def _created(card):
    value = card.get("createTime")
    if type(value) is not str or not 20 <= len(value) <= 40:
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    seconds = int(moment.timestamp())
    return seconds if 0 <= seconds <= 9_999_999_999 else None


def catalog_page(connection, timeout=CATALOG_TIMEOUT_SECONDS):
    """The first List Models page of serverless models: its rows, each unchecked.

    Only the page's shape and size are checked here; catalog_cards checks each row.
    """
    raw = request_json(
        connection=connection,
        url=CATALOG_URL,
        timeout=timeout,
        max_response_bytes=CATALOG_MAX_RESPONSE_BYTES,
    )
    # proto3 JSON omits an empty repeated field, so no "models" key is no models.
    rows = raw.get("models", [])
    token, total = raw.get("nextPageToken"), raw.get("totalSize")
    if (
        type(rows) is not list
        or len(rows) > MAX_CATALOG_ROWS
        or (token is not None and type(token) is not str)
        or (total is not None and (type(total) is not int or not 0 <= total <= MAX_SAFE_INTEGER))
    ):
        raise FireworksProviderError()
    return rows


def catalog_cards(rows):
    """Every well-formed row whose name is listed once; other rows are left out.

    The catalog only fills the model selector. Inference never reads it: each
    request reads the selected model's own Get Model card (model_card), checked
    strictly, so one unexpected row must not hide every other model.
    """
    counts = Counter(
        row["name"] for row in rows if type(row) is dict and type(row.get("name")) is str
    )
    cards = {}
    for row in rows:
        try:
            card = validated_card(row)
        except FireworksProviderError:
            continue
        if counts[card["name"]] == 1:
            cards[card["name"]] = card
    return cards


def resolve_model_options(query, context):
    # Deliberately secretless: no connection, credential or network access.
    del context
    requested = getattr(query, "requested_model_id", None)
    limit = getattr(query, "max_options", None)
    if type(limit) is not int or not 1 <= limit <= 256:
        raise FireworksProviderError()
    if requested is not None and type(requested) is not str:
        raise FireworksProviderError()
    options = ()
    if requested is not None:
        # An explicitly entered model is adapter-recognized, never account-confirmed.
        options = (
            {
                "model_id": requested,
                "availability": "available" if valid_model_id(requested) else "unavailable",
                "resolved_target": None,
            },
        )
    return {
        "schema_id": "model.provider_options.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "options": options,
    }


def offered(card):
    # Chat-enabled (conversationConfig set), servable and not marked off serverless.
    return (
        type(card.get("conversationConfig")) is dict
        and servable(card)
        and card.get("supportsServerless") is not False
    )


def resolve_account_catalog(query, context):
    limit = getattr(query, "max_models", None)
    if getattr(query, "schema_id", None) != CATALOG_QUERY_SCHEMA or (
        type(limit) is not int or not 1 <= limit <= 256
    ):
        raise FireworksProviderError()
    try:
        # A malformed or repeated row is left out; only an invalid document, or a
        # page of the wrong shape or size, fails them all (see catalog_page).
        cards = catalog_cards(catalog_page(context.require_bound_connection()))
        models = [
            {
                "model_id": model,
                "classification": "account_available",
                "owned_by": _owner(cards[model]),
                "created_at": _created(cards[model]),
                "context_facts": context_facts(cards[model]),
            }
            for model in sorted(cards)
            if offered(cards[model])
        ]
    except Exception:
        # Discovery has no provider-failure result. Never expose a secret,
        # status, body or endpoint diagnostic.
        raise FireworksProviderError() from None
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(models[:limit]),
    }
