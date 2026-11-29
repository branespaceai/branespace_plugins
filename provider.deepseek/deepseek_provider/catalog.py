"""Documented model evidence, secretless options and the scoped account catalog."""

from branespace.plugin_api.model_context import model_context_facts_payload

from deepseek_provider.api import (
    CATALOG_MAX_RESPONSE_BYTES,
    CATALOG_TIMEOUT_SECONDS,
    MODELS_URL,
    PROVIDER_ID,
    DeepSeekProviderError,
    require_model_id,
    send_json,
    valid_model_id,
)

# Current model IDs from https://api-docs.deepseek.com/quick_start/pricing
# (read 2026-11-27). Both list Tool Calls; only these exact IDs are declared
# tool-compatible. Retired legacy aliases are accepted by DeepSeek but not claimed.
DOCUMENTED_MODELS = ("deepseek-flash", "deepseek-v4-pro")
MAX_LISTED_MODELS = 1024
MAX_TOKENS = 2**53 - 1


def _positive_integer(value):
    if value is not None and (type(value) is not int or not 1 <= value <= MAX_TOKENS):
        raise DeepSeekProviderError()
    return value


def _strings(value):
    if type(value) is not list or len(value) > 64 or any(type(item) is not str for item in value):
        raise DeepSeekProviderError()
    return value


def _card(row):
    if type(row) is not dict or row.get("object") != "model" or not valid_model_id(row.get("id")):
        raise DeepSeekProviderError()
    _positive_integer(row.get("context_window"))
    _positive_integer(row.get("max_output_tokens"))
    if "input_modalities" in row:
        _strings(row["input_modalities"])
    if "effort" in row:
        effort = row["effort"]
        if type(effort) is not dict or "supported_levels" not in effort:
            raise DeepSeekProviderError()
        _strings(effort["supported_levels"])
        if "default_level" in effort and type(effort["default_level"]) is not str:
            raise DeepSeekProviderError()
    return row


def model_cards(connection, timeout=CATALOG_TIMEOUT_SECONDS):
    raw = send_json(
        connection,
        url=MODELS_URL,
        timeout=timeout,
        max_response_bytes=CATALOG_MAX_RESPONSE_BYTES,
    )
    rows = raw.get("data")
    if raw.get("object") != "list" or type(rows) is not list or len(rows) > MAX_LISTED_MODELS:
        raise DeepSeekProviderError()
    cards = {}
    for row in rows:
        card = _card(row)
        if card["id"] in cards:
            raise DeepSeekProviderError()
        cards[card["id"]] = card
    return cards


def context_facts(card):
    # The list reports capacity, not an immutable weight revision.
    if card is None:
        return None
    return model_context_facts_payload(
        context_window_tokens=card.get("context_window"),
        output_token_limit=card.get("max_output_tokens"),
    )


def image_support(card):
    """True or False only when the account's model list states input modalities."""
    if card is None or "input_modalities" not in card:
        return None
    return "image" in card["input_modalities"]


def effort_fields(model, card, effort):
    """Native thinking fields, only where evidence covers the exact model and level.

    DeepSeek's models page documents both thinking modes for the documented
    models, and a listed effort object marks a model with thinking mode, whose
    levels never include none because none turns thinking off. A level itself
    is sent only when the account's listing reports it for the model.
    """
    if effort is None:
        return {}
    listed = card is not None and "effort" in card
    if effort == "none":
        if model in DOCUMENTED_MODELS or listed:
            return {"thinking": {"type": "disabled"}}
        return {}
    if listed and effort in card["effort"]["supported_levels"]:
        return {"reasoning_effort": effort}
    return {}


def resolve_model_options(query, context):
    # Deliberately pure: secretless options never read the connection or vault.
    del context
    try:
        requested, maximum = query.requested_model_id, query.max_options
    except AttributeError:
        raise DeepSeekProviderError("invalid model options query") from None
    if type(maximum) is not int or not 1 <= maximum <= 256:
        raise DeepSeekProviderError("invalid model options query")
    candidates = DOCUMENTED_MODELS if requested is None else (require_model_id(requested),)
    return {
        "schema_id": "model.provider_options.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "options": tuple(
            {"model_id": model, "availability": "available", "resolved_target": None}
            for model in candidates[:maximum]
        ),
    }


def catalog_payload(cards, *, maximum):
    ordered = sorted(cards, key=lambda model: (model not in DOCUMENTED_MODELS, model))
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(
            {
                "model_id": model,
                "classification": (
                    "recommended" if model in DOCUMENTED_MODELS else "account_available"
                ),
                "owned_by": None,
                "created_at": None,
                "context_facts": context_facts(cards[model]),
            }
            for model in ordered[:maximum]
        ),
    }


def resolve_account_catalog(query, context):
    try:
        schema, maximum = query.schema_id, query.max_models
    except AttributeError:
        raise DeepSeekProviderError("invalid model catalog query") from None
    if (
        schema != "model.provider_account_catalog.query.v1"
        or type(maximum) is not int
        or not 1 <= maximum <= 256
    ):
        raise DeepSeekProviderError("invalid model catalog query")
    try:
        return catalog_payload(model_cards(context.require_bound_connection()), maximum=maximum)
    except Exception:
        # Discovery has no provider-failure result contract. Never expose a
        # credential, an HTTP error body or native endpoint diagnostics.
        raise DeepSeekProviderError("provider catalog unavailable") from None
