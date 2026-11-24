"""Served-model evidence and secretless adapter compatibility stay distinct."""

from types import SimpleNamespace

from branespace.plugin_api.model_context import model_context_facts_payload

from vllm_provider.api import (
    PROVIDER_ID,
    VllmProviderError,
    authentication,
    base_url,
    request_json,
    valid_model_id,
)


def context_facts(card):
    limit = card.get("max_model_len")
    if limit is not None and (type(limit) is not int or not 1 <= limit <= 2**53 - 1):
        raise VllmProviderError()
    # vLLM exposes a configured serving limit, not an immutable weight revision.
    # Catalogue timestamps and random permission IDs are not identity evidence.
    return model_context_facts_payload(context_window_tokens=limit)


def model_cards(connection, timeout=10):
    raw = request_json(connection=connection, path="v1/models", timeout=timeout)
    rows = raw.get("data")
    if type(rows) is not list or len(rows) > 10000:
        raise VllmProviderError()
    cards = {}
    for row in rows:
        if type(row) is not dict or not valid_model_id(row.get("id")) or row["id"] in cards:
            raise VllmProviderError()
        context_facts(row)
        cards[row["id"]] = row
    return cards


def require_model(connection, model):
    cards = model_cards(connection)
    if model not in cards:
        raise VllmProviderError()
    return cards[model]


def response_model_ids(cards, requested):
    """Prove only advertised base aliases of this deployment, never LoRA relatives.

    vLLM responses name the first served alias even when another alias was
    requested. Preserve the user's exact selection and validate that narrow
    response alias against current, operation-scoped catalogue evidence.
    """
    selected = cards.get(requested)
    if selected is None:
        raise VllmProviderError()
    root = selected.get("root")
    if type(root) is not str or not root or selected.get("parent") is not None:
        return frozenset((requested,))
    return frozenset(
        model
        for model, card in cards.items()
        if card.get("root") == root
        and card.get("parent") is None
        and card.get("max_model_len") == selected.get("max_model_len")
    )


def resolve_model_options(query, context):
    requested, limit = (
        getattr(query, "requested_model_id", None),
        getattr(query, "max_options", None),
    )
    if type(limit) is not int or not 1 <= limit <= 256:
        raise VllmProviderError()
    settings = context.require_bound_connection_settings()
    base_url(settings)
    options = []
    if authentication(settings) == "none":
        cards = model_cards(SimpleNamespace(settings=settings))
        candidates = sorted(cards) if requested is None else [requested]
        for model in candidates[:limit]:
            card = cards.get(model)
            options.append(
                {
                    "model_id": model,
                    "availability": "available" if card is not None else "unavailable",
                    "resolved_target": context_facts(card) if card is not None else None,
                }
            )
    elif requested is not None:
        # An explicit target can be adapter-supported without account proof.
        # Authenticated enumeration belongs exclusively to the scoped facet.
        options.append(
            {
                "model_id": requested,
                "availability": "available" if valid_model_id(requested) else "unavailable",
                "resolved_target": None,
            }
        )
    return {
        "schema_id": "model.provider_options.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "options": tuple(options),
    }


def resolve_account_catalog(query, context):
    limit = getattr(query, "max_models", None)
    if getattr(query, "schema_id", None) != "model.provider_account_catalog.query.v1" or (
        type(limit) is not int or not 1 <= limit <= 256
    ):
        raise VllmProviderError()
    connection = context.require_bound_connection()
    cards = model_cards(connection)
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(
            {
                "model_id": model,
                "classification": "account_available",
                "owned_by": None,
                "created_at": None,
                "context_facts": context_facts(cards[model]),
            }
            for model in sorted(cards)[:limit]
        ),
    }
