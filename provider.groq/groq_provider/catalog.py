"""Account model evidence, secretless options and the documented static claims."""

from branespace.plugin_api.model_context import model_context_facts_payload

from groq_provider.api import (
    MAX_SAFE_INTEGER,
    MODELS_URL,
    PROVIDER_ID,
    GroqProviderError,
    request_json,
    valid_model_id,
)
from groq_provider.transport import GroqHttpTransportError

# Explicit adapter claims, independent of account discovery: the production models
# that Groq's tool-use guide lists with local tool use. Groq's vision guide lists
# none of them as an image model, so images sent to them become Core's notice.
TOOL_MODEL_IDS = frozenset(
    (
        "llama-3.1-8b-instant",
        "llama-3.3-70b-versatile",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-20b",
    )
)
MAX_CATALOG_ROWS = 1024
CATALOG_QUERY_SCHEMA = "model.provider_account_catalog.query.v1"


def _limit(card, name):
    value = card.get(name)
    if value is not None and (type(value) is not int or not 1 <= value <= MAX_SAFE_INTEGER):
        raise GroqProviderError()
    return value


def context_facts(card):
    # Groq reports a shared context window and a separate completion cap. It
    # exposes no immutable weight revision, so none is claimed.
    return model_context_facts_payload(
        context_window_tokens=_limit(card, "context_window"),
        output_token_limit=_limit(card, "max_completion_tokens"),
    )


def model_cards(connection, timeout=10):
    raw = request_json(
        connection=connection, url=MODELS_URL, timeout=timeout, max_response_bytes=4 * 1024 * 1024
    )
    rows = raw.get("data")
    if (
        raw.get("object", "list") != "list"
        or type(rows) is not list
        or len(rows) > MAX_CATALOG_ROWS
    ):
        raise GroqProviderError()
    cards = {}
    for row in rows:
        if type(row) is not dict or not valid_model_id(row.get("id")) or row["id"] in cards:
            raise GroqProviderError()
        if type(row.get("active", True)) is not bool:
            raise GroqProviderError()
        context_facts(row)
        cards[row["id"]] = row
    return cards


def require_model(connection, model, timeout=10):
    card = model_cards(connection, timeout).get(model)
    if card is None or card.get("active") is False:
        raise GroqHttpTransportError("resource_unavailable")
    return card


def _owner(card):
    value = card.get("owned_by")
    if (
        type(value) is str
        and 1 <= len(value) <= 128
        and value == value.strip()
        and all(32 <= ord(character) <= 126 for character in value)
    ):
        return value
    return None


def _created(card):
    value = card.get("created")
    return value if type(value) is int and 0 <= value <= 9_999_999_999 else None


def resolve_model_options(query, context):
    # Deliberately secretless: no connection, credential or network access.
    del context
    requested = getattr(query, "requested_model_id", None)
    limit = getattr(query, "max_options", None)
    if type(limit) is not int or not 1 <= limit <= 256:
        raise GroqProviderError()
    if requested is not None and type(requested) is not str:
        raise GroqProviderError()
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


def resolve_account_catalog(query, context):
    limit = getattr(query, "max_models", None)
    if getattr(query, "schema_id", None) != CATALOG_QUERY_SCHEMA or (
        type(limit) is not int or not 1 <= limit <= 256
    ):
        raise GroqProviderError()
    try:
        cards = model_cards(context.require_bound_connection())
        models = [
            {
                "model_id": model,
                "classification": "account_available",
                "owned_by": _owner(cards[model]),
                "created_at": _created(cards[model]),
                "context_facts": context_facts(cards[model]),
            }
            for model in sorted(cards)
            if cards[model].get("active") is not False
        ]
    except Exception:
        # Discovery has no provider-failure result. Never expose a secret,
        # status, body or endpoint diagnostic.
        raise GroqProviderError() from None
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(models[:limit]),
    }
