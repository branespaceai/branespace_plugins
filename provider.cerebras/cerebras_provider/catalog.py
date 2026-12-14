"""Account model evidence, secretless options and the documented static claims."""

from cerebras_provider.api import (
    MODELS_URL,
    PROVIDER_ID,
    CerebrasProviderError,
    request_json,
    valid_model_id,
)
from cerebras_provider.transport import CerebrasHttpTransportError

# Explicit adapter claims, independent of account discovery. Cerebras's tool
# calling guide lists these two Shared Inference models (read 2026-12-05). Its
# Dedicated Inference tool models are addressed by endpoint ID and are not claimed.
TOOL_MODEL_IDS = frozenset(("gpt-oss-120b", "qwen-3.8-27b"))
# The image input guide names qwen-3.8-27b as the only Shared Inference image
# model. Images sent to gpt-oss-120b become Core's notice instead of bytes.
TEXT_MODEL_IDS = frozenset(("gpt-oss-120b",))
# The structured outputs guide lists json_object support for exactly these.
JSON_OBJECT_MODEL_IDS = frozenset(("gpt-oss-120b", "qwen-3.8-27b"))
MAX_CATALOG_ROWS = 1024
CATALOG_QUERY_SCHEMA = "model.provider_account_catalog.query.v1"


def model_cards(connection, timeout=10):
    """One content-free GET /v1/models; malformed or duplicate rows fail closed."""
    try:
        raw = request_json(
            connection=connection,
            url=MODELS_URL,
            timeout=timeout,
            max_response_bytes=4 * 1024 * 1024,
        )
    except CerebrasHttpTransportError as error:
        # This read comes before anything is sent. An unreachable or silent
        # Cerebras, or a list that may have been cut, is a definite
        # provider_unavailable, not the uncertain timeout or transport_failed of
        # a request that may have run.
        if error.failure_code in ("timeout", "transport_failed"):
            raise CerebrasHttpTransportError("provider_unavailable") from None
        raise
    rows = raw.get("data")
    if (
        raw.get("object", "list") != "list"
        or type(rows) is not list
        or len(rows) > MAX_CATALOG_ROWS
    ):
        raise CerebrasProviderError()
    cards = {}
    for row in rows:
        if type(row) is not dict or not valid_model_id(row.get("id")) or row["id"] in cards:
            raise CerebrasProviderError()
        cards[row["id"]] = row
    return cards


def require_model(connection, model, timeout=10):
    # The documented list carries only id, object, created and owned_by: it
    # confirms availability for this key and reports no context window.
    if model not in model_cards(connection, timeout):
        raise CerebrasHttpTransportError("resource_unavailable")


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
        raise CerebrasProviderError()
    if requested is not None and type(requested) is not str:
        raise CerebrasProviderError()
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
        raise CerebrasProviderError()
    try:
        cards = model_cards(context.require_bound_connection())
        # No context facts are reported: the authenticated list carries none.
        models = [
            {
                "model_id": model,
                "classification": "account_available",
                "owned_by": _owner(cards[model]),
                "created_at": _created(cards[model]),
            }
            for model in sorted(cards)
        ]
    except Exception:
        # Discovery has no provider-failure result. Never expose a secret,
        # status, body or endpoint diagnostic.
        raise CerebrasProviderError() from None
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(models[:limit]),
    }
