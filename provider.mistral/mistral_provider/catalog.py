"""Account-visible model cards and secretless explicit selections stay distinct."""

from branespace.plugin_api.model_context import model_context_facts_payload

from mistral_provider.api import (
    MAX_SAFE_INTEGER,
    MODELS_URL,
    PROVIDER_ID,
    MistralProviderError,
    request_json,
    valid_model_id,
)
from mistral_provider.transport import MistralHttpTransportError

# Capability flags this adapter reads. Mistral documents every flag as a boolean
# that defaults to false, so an absent flag never grants a capability.
CAPABILITY_FLAGS = ("completion_chat", "function_calling", "vision")
CATALOG_TIMEOUT_SECONDS = 10
CATALOG_MAX_RESPONSE_BYTES = 4 * 1024 * 1024


def aliases(card):
    value = card.get("aliases")
    return () if value is None else tuple(value)


def _validate_card(row):
    if (
        type(row) is not dict
        or row.get("object", "model") != "model"
        or not valid_model_id(row.get("id"))
    ):
        raise MistralProviderError()
    capabilities = row.get("capabilities")
    if type(capabilities) is not dict or any(
        type(capabilities.get(name, False)) is not bool for name in CAPABILITY_FLAGS
    ):
        raise MistralProviderError()
    names = row.get("aliases")
    if names is not None and (
        type(names) is not list or len(names) > 64 or not all(valid_model_id(n) for n in names)
    ):
        raise MistralProviderError()
    limit = row.get("max_context_length")
    if limit is not None and (type(limit) is not int or not 1 <= limit <= MAX_SAFE_INTEGER):
        raise MistralProviderError()


def model_cards(connection, timeout=CATALOG_TIMEOUT_SECONDS):
    """One content-free GET /v1/models; malformed or duplicate cards fail closed."""
    try:
        raw = request_json(
            connection=connection,
            url=MODELS_URL,
            timeout=timeout,
            max_response_bytes=CATALOG_MAX_RESPONSE_BYTES,
        )
    except MistralHttpTransportError as error:
        # This read comes before anything is sent. An unreachable or silent Mistral
        # is therefore a definite provider_unavailable, not the uncertain timeout
        # or transport_failed of a request that may have run.
        if error.failure_code in ("timeout", "transport_failed"):
            raise MistralHttpTransportError("provider_unavailable") from None
        raise
    rows = raw.get("data")
    if raw.get("object", "list") != "list" or type(rows) is not list or len(rows) > 4096:
        raise MistralProviderError()
    cards = {}
    for row in rows:
        _validate_card(row)
        if row["id"] in cards:
            raise MistralProviderError()
        cards[row["id"]] = row
    return cards


def resolve_card(cards, model):
    """The exact card, or the one card that lists the selection as an alias."""
    card = cards.get(model)
    if card is None:
        matches = [row for row in cards.values() if model in aliases(row)]
        if len(matches) != 1:
            raise MistralHttpTransportError("resource_unavailable")
        card = matches[0]
    return card


def supports(card, capability):
    return card["capabilities"].get(capability, False) is True


def require_card(connection, model, *, tools=False):
    card = resolve_card(model_cards(connection), model)
    if not supports(card, "completion_chat") or (tools and not supports(card, "function_calling")):
        raise MistralHttpTransportError("resource_unavailable")
    return card


def response_model_ids(card, requested):
    # Operation-scoped account evidence for a response alias. It never replaces
    # the exact requested model in the admitted native request.
    return frozenset((requested, card["id"], *aliases(card)))


def context_facts(card):
    # max_context_length is Mistral's reported total window (input plus output).
    # Mistral exposes no immutable weight revision, so none is claimed.
    return model_context_facts_payload(context_window_tokens=card.get("max_context_length"))


def resolve_model_options(query, context):
    # Deliberately pure: no connection, credential or network access. An exact
    # explicit selection is adapter-supported, not proof of account entitlement.
    del context
    requested = getattr(query, "requested_model_id", None)
    limit = getattr(query, "max_options", None)
    if (
        type(limit) is not int
        or not 1 <= limit <= 256
        or (requested is not None and type(requested) is not str)
    ):
        raise MistralProviderError()
    options = (
        ()
        if requested is None
        else (
            {
                "model_id": requested,
                "availability": "available" if valid_model_id(requested) else "unavailable",
                "resolved_target": None,
            },
        )
    )
    return {
        "schema_id": "model.provider_options.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "options": options,
    }


def resolve_account_catalog(query, context):
    limit = getattr(query, "max_models", None)
    if getattr(query, "schema_id", None) != "model.provider_account_catalog.query.v1" or (
        type(limit) is not int or not 1 <= limit <= 256
    ):
        raise MistralProviderError()
    try:
        cards = model_cards(context.require_bound_connection())
    except Exception:
        # Discovery has no provider-failure result contract. Never expose a
        # credential, response body or endpoint diagnostics; never retry.
        raise MistralProviderError() from None
    models = [
        {
            "model_id": model,
            "classification": "account_available",
            "owned_by": None,
            "created_at": None,
            "context_facts": context_facts(cards[model]),
        }
        for model in sorted(cards)
        if supports(cards[model], "completion_chat")
    ]
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(models[:limit]),
    }
