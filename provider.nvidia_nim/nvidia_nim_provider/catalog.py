"""Account model listing, secretless options and the documented static claims."""

from branespace.plugin_api.model_context import model_context_facts_payload

from nvidia_nim_provider.api import (
    MODELS_URL,
    PROVIDER_ID,
    NvidiaNimProviderError,
    request_json,
    valid_model_id,
)

# Explicit adapter claims, independent of the model list. The API reference for
# this model documents tools, tool_choice and parallel_tool_calls, image input
# and tool results (read 2026-12-05); no other model documents all of them.
TOOL_MODEL_IDS = frozenset(("nvidia/nemotron-3.5-super-vl-120b-a12b",))
# The API reference for this model admits only text content parts. Images sent
# to it become Core's notice instead of bytes.
TEXT_MODEL_IDS = frozenset(("nvidia/nemotron-3.5-bolt-e4b",))
# The API references for these two models document response_format with
# json_object (read 2026-12-05); no other captured model reference does.
JSON_OBJECT_MODEL_IDS = TOOL_MODEL_IDS | TEXT_MODEL_IDS
# The references for these two models give max_tokens a maximum: the hosted
# function caps completion budgets there (read 2026-12-05). The caps are reported
# as output token limits, so Core's prepared requests never ask for more, and
# dispatch refuses any other request that does. No reference documents a context
# window, so none is reported.
OUTPUT_TOKEN_LIMITS = {
    "nvidia/nemotron-3.5-super-vl-120b-a12b": 131072,
    "nvidia/nemotron-3.5-bolt-e4b": 65536,
}
MAX_CATALOG_ROWS = 1024
CATALOG_QUERY_SCHEMA = "model.provider_account_catalog.query.v1"


def context_facts(model):
    """The documented output cap of one exact model as context facts, or None."""
    limit = OUTPUT_TOKEN_LIMITS.get(model)
    return None if limit is None else model_context_facts_payload(output_token_limit=limit)


def exceeds_output_limit(native):
    """True when a native request asks a capped model for more than its cap."""
    limit = OUTPUT_TOKEN_LIMITS.get(native["model"])
    return limit is not None and native.get("max_tokens", 0) > limit


def model_cards(connection, timeout=10):
    """One content-free GET /v1/models; malformed or duplicate rows fail closed."""
    raw = request_json(
        connection=connection,
        url=MODELS_URL,
        timeout=timeout,
        max_response_bytes=4 * 1024 * 1024,
    )
    rows = raw.get("data")
    if (
        raw.get("object", "list") != "list"
        or type(rows) is not list
        or len(rows) > MAX_CATALOG_ROWS
    ):
        raise NvidiaNimProviderError()
    cards = {}
    for row in rows:
        if type(row) is not dict or not valid_model_id(row.get("id")) or row["id"] in cards:
            raise NvidiaNimProviderError()
        cards[row["id"]] = row
    return cards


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
        raise NvidiaNimProviderError()
    if requested is not None and type(requested) is not str:
        raise NvidiaNimProviderError()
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
        raise NvidiaNimProviderError()
    try:
        cards = model_cards(context.require_bound_connection())
        # Every row is listed, an owner decision. NVIDIA is expected to refuse an
        # embedding model for chat (unverified: only the keyless list was read);
        # guard and translation models answer a chat request with a verdict or a
        # translation, not a general answer. The list documents no context window;
        # one row (kimi-k3.1-pro on 2026-12-05) carried an undocumented
        # context_window, which is ignored. Only a documented output cap becomes a
        # context fact.
        models = []
        for model in sorted(cards):
            row = {
                "model_id": model,
                "classification": "account_available",
                "owned_by": _owner(cards[model]),
                "created_at": _created(cards[model]),
            }
            facts = context_facts(model)
            if facts is not None:
                row["context_facts"] = facts
            models.append(row)
    except Exception:
        # Discovery has no provider-failure result. Never expose a secret,
        # status, body or endpoint diagnostic.
        raise NvidiaNimProviderError() from None
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(models[:limit]),
    }
