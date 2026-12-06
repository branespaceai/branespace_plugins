"""Account model evidence, secretless options and the documented static claims."""

from collections import Counter

from branespace.plugin_api.model_context import model_context_facts_payload

from together_provider.api import (
    MAX_SAFE_INTEGER,
    MODELS_URL,
    PROVIDER_ID,
    TogetherProviderError,
    request_json,
    valid_model_id,
)
from together_provider.transport import TogetherHttpTransportError

# Explicit adapter claims, independent of account discovery: the models Together's
# function-calling guidance names (recommended-models table, function-calling best
# practices and the single-call guide's example model), read 2026-12-05. The
# serverless chat table marks every chat model as function-calling; those other
# models qualify through Core's reviewed check instead of a static claim.
TOOL_MODEL_IDS = frozenset(
    (
        "Qwen/Qwen3.5-9B",
        "deepseek-ai/DeepSeek-V4.1-Flash-1017",
        "zai-org/GLM-5.3",
        "zai-org/GLM-5.3-Flash",
    )
)
# Of these, only Qwen/Qwen3.5-9B is in the vision-model table on Together's
# serverless models page. Images sent to the other three become Core's notice
# before dispatch.
TEXT_ONLY_MODEL_IDS = TOOL_MODEL_IDS - {"Qwen/Qwen3.5-9B"}
CHAT_MODEL_TYPE = "chat"
MAX_CATALOG_ROWS = 4096
CATALOG_MAX_RESPONSE_BYTES = 8 * 1024 * 1024
CATALOG_TIMEOUT_SECONDS = 10
CATALOG_QUERY_SCHEMA = "model.provider_account_catalog.query.v1"


def _context_length(card):
    value = card.get("context_length")
    if value is None or (type(value) is int and value == 0):
        # Missing, null or zero: Together reported no window for this model.
        return None
    if type(value) is not int or not 1 <= value <= MAX_SAFE_INTEGER:
        raise TogetherProviderError()
    return value


def context_facts(card):
    # Together reports one context length shared by the prompt and max_tokens.
    # It reports no separate completion cap and no immutable weight revision.
    return model_context_facts_payload(
        context_window_tokens=_context_length(card), output_token_limit=None
    )


def _validated_rows(raw):
    # The legacy Together SDK reads the list as a bare JSON array; an OpenAI-style
    # {"object": "list", "data": [...]} envelope is accepted as well.
    if type(raw) is list:
        return raw
    rows = raw.get("data")
    if raw.get("object", "list") != "list" or type(rows) is not list:
        raise TogetherProviderError()
    return rows


def validated_card(row):
    """Check every field this plugin reads from one row; the rest is ignored."""
    if type(row) is not dict or not valid_model_id(row.get("id")):
        raise TogetherProviderError()
    if row.get("object", "model") != "model":
        raise TogetherProviderError()
    kind = row.get("type")
    if kind is not None and type(kind) is not str:
        raise TogetherProviderError()
    context_facts(row)
    return row


def model_list(connection, timeout=CATALOG_TIMEOUT_SECONDS):
    """One content-free GET /v1/models: the bounded list of rows, each unchecked.

    Only the list's shape and size are checked here. A row is checked strictly
    when it is used; see require_model and catalog_cards.
    """
    try:
        raw = request_json(
            connection=connection,
            url=MODELS_URL,
            timeout=timeout,
            max_response_bytes=CATALOG_MAX_RESPONSE_BYTES,
            allow_array=True,
        )
    except TogetherHttpTransportError as error:
        # This read comes before anything is sent. An unreachable or silent
        # Together is therefore a definite provider_unavailable, not the uncertain
        # timeout or transport_failed of a request that may have run.
        if error.failure_code in ("timeout", "transport_failed"):
            raise TogetherHttpTransportError("provider_unavailable") from None
        raise
    rows = _validated_rows(raw)
    if len(rows) > MAX_CATALOG_ROWS:
        raise TogetherProviderError()
    return rows


def require_model(connection, model, timeout=CATALOG_TIMEOUT_SECONDS):
    """The selected model's own row, checked strictly; other rows are not read.

    Together's list covers every model type, so one unexpected row for another
    model must not block this one. The selected ID listed twice, or a malformed
    row for it, still fails closed. Listing proves account availability only;
    Together returns its own error if the model cannot serve chat completions.
    """
    matches = [
        row
        for row in model_list(connection, timeout)
        if type(row) is dict and row.get("id") == model
    ]
    if not matches:
        raise TogetherHttpTransportError("resource_unavailable")
    if len(matches) != 1:
        raise TogetherProviderError()
    return validated_card(matches[0])


def catalog_cards(rows):
    """Every well-formed row whose ID is listed once; other rows are left out."""
    counts = Counter(row["id"] for row in rows if type(row) is dict and type(row.get("id")) is str)
    cards = {}
    for row in rows:
        try:
            card = validated_card(row)
        except TogetherProviderError:
            continue
        if counts[card["id"]] == 1:
            cards[card["id"]] = card
    return cards


def _owner(card):
    value = card.get("organization")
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
        raise TogetherProviderError()
    if requested is not None and type(requested) is not str:
        raise TogetherProviderError()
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
        raise TogetherProviderError()
    try:
        # A bad row for another model is left out; only an invalid document, or a
        # list of the wrong shape or size, fails them all (see model_list).
        cards = catalog_cards(model_list(context.require_bound_connection()))
        # Only rows Together types as chat models are offered for model.infer.
        models = [
            {
                "model_id": model,
                "classification": "account_available",
                "owned_by": _owner(cards[model]),
                "created_at": _created(cards[model]),
                "context_facts": context_facts(cards[model]),
            }
            for model in sorted(cards)
            if cards[model].get("type") == CHAT_MODEL_TYPE
        ]
    except Exception:
        # Discovery has no provider-failure result. Never expose a secret,
        # status, body or endpoint diagnostic.
        raise TogetherProviderError() from None
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(models[:limit]),
    }
