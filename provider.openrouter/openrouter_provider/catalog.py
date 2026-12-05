"""One exact model card, secretless options and the bounded account catalogue."""

from collections.abc import Mapping

from branespace.plugin_api.model_context import model_context_facts_payload

from openrouter_provider import api
from openrouter_provider.api import (
    MAX_INTEGER,
    PROVIDER_ID,
    OpenRouterProviderError,
    base_model_id,
    routable_model_id,
)
from openrouter_provider.transport import OpenRouterHttpTransportError

CHAT_PATH = "/api/v1/chat/completions"
CATALOG_QUERY_SCHEMA = "model.provider_account_catalog.query.v1"


def valid_slug(value):
    return type(value) is str and 1 <= len(value) <= 255 and all(33 <= ord(c) <= 126 for c in value)


def context_facts(card):
    # OpenRouter's model context_length is the public envelope of a routed
    # model. The endpoint actually chosen may be smaller; that request then
    # fails explicitly because prompt compression is disabled. No output
    # limit is claimed: top_provider describes one endpoint, not the route.
    limit = card.get("context_length")
    if limit is not None and (type(limit) is not int or not 1 <= limit <= MAX_INTEGER):
        raise OpenRouterProviderError()
    revision = card.get("canonical_slug")
    if revision is not None and not valid_slug(revision):
        raise OpenRouterProviderError()
    return model_context_facts_payload(context_window_tokens=limit, model_revision=revision)


def is_router(card):
    """Documented router evidence: tokenizer "Router" or the "-1" price sentinel."""
    architecture = card.get("architecture")
    pricing = card.get("pricing")
    return (isinstance(architecture, Mapping) and architecture.get("tokenizer") == "Router") or (
        isinstance(pricing, Mapping) and "-1" in (pricing.get("prompt"), pricing.get("completion"))
    )


def serves_chat(card):
    """Refuse only on clear evidence: a list of path strings without Chat Completions."""
    paths = card.get("endpoints")
    if type(paths) is not list or not paths or any(type(path) is not str for path in paths):
        return True
    return any(path.endswith("/chat/completions") for path in paths)


def refused(card):
    # Web search is not inferred from the card: web_search_options and a
    # web_search price describe an optional search that is never requested.
    # Models that always search are refused by author (api.REFUSED_AUTHORS).
    return is_router(card) or not serves_chat(card)


def image_support(card):
    """True or False only from the card's declared input modalities, else unknown."""
    architecture = card.get("architecture")
    modalities = architecture.get("input_modalities") if isinstance(architecture, Mapping) else None
    if type(modalities) is not list or any(type(item) is not str for item in modalities):
        return None
    return "image" in modalities


def model_card(connection, model, timeout=10, *, tools=False):
    """OpenRouter's own lookup and alias resolution for the exact selected id."""
    try:
        raw = api.request_json(
            connection=connection,
            url=api.model_url(model),
            timeout=timeout,
            max_response_bytes=1024 * 1024,
        )
    except OpenRouterHttpTransportError as error:
        # This content-free read comes before anything is sent. An unreachable or
        # silent OpenRouter is therefore a definite provider_unavailable, not the
        # uncertain timeout or transport_failed of a request that may have run.
        if error.failure_code in ("timeout", "transport_failed"):
            raise OpenRouterHttpTransportError("provider_unavailable") from None
        raise
    card = raw.get("data")
    if type(card) is not dict or not routable_model_id(card.get("id")):
        raise OpenRouterProviderError()
    context_facts(card)
    parameters = card.get("supported_parameters")
    if refused(card) or (tools and (type(parameters) is not list or "tools" not in parameters)):
        raise OpenRouterHttpTransportError("request_rejected")
    return card


def response_model_ids(card, requested):
    """Names a response may carry for this selection, from this operation's card.

    They never replace the requested id, which is always sent unchanged.
    """
    names = {requested, card["id"]}
    if valid_slug(card.get("canonical_slug")):
        names.add(card["canonical_slug"])
    return frozenset(names | {base_model_id(name) for name in names})


def apply_effort(native, card, effort):
    """Send an effort only when the card explicitly lists that exact level."""
    if effort is None:
        return
    reasoning = card.get("reasoning")
    efforts = reasoning.get("supported_efforts") if isinstance(reasoning, Mapping) else None
    if type(efforts) is list and effort in efforts:
        native["reasoning"] = {"effort": effort}


def resolve_model_options(query, context):
    # Deliberately pure: no connection, credential or network access. There is
    # no bundled model list and no guessed default; an explicit id is accepted
    # when this adapter can route it, and OpenRouter checks it at invocation.
    del context
    try:
        requested, limit = query.requested_model_id, query.max_options
    except AttributeError:
        raise OpenRouterProviderError() from None
    if type(limit) is not int or not 1 <= limit <= 256:
        raise OpenRouterProviderError()
    if requested is not None and type(requested) is not str:
        raise OpenRouterProviderError()
    options = ()
    if requested is not None:
        options = (
            {
                "model_id": requested,
                "availability": "available" if routable_model_id(requested) else "unavailable",
                "resolved_target": None,
            },
        )
    return {
        "schema_id": "model.provider_options.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "options": options,
    }


def catalog_payload(raw, *, maximum):
    rows = raw.get("data")
    if type(rows) is not list or len(rows) > 1000:
        raise OpenRouterProviderError()
    models, seen = [], set()
    for row in rows:
        # Structural damage fails the whole listing; an entry this adapter
        # cannot route is only left out.
        if type(row) is not dict or type(row.get("id")) is not str or row["id"] in seen:
            raise OpenRouterProviderError()
        seen.add(row["id"])
        if len(models) >= maximum or not routable_model_id(row["id"]) or refused(row):
            continue
        try:
            facts = context_facts(row)
        except OpenRouterProviderError:
            continue
        created = row.get("created")
        models.append(
            {
                "model_id": row["id"],
                "classification": "account_available",
                "owned_by": None,
                "created_at": (
                    created if type(created) is int and 0 <= created <= 9_999_999_999 else None
                ),
                "context_facts": facts,
            }
        )
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(models),
    }


def resolve_account_catalog(query, context):
    limit = getattr(query, "max_models", None)
    if getattr(query, "schema_id", None) != CATALOG_QUERY_SCHEMA or (
        type(limit) is not int or not 1 <= limit <= 256
    ):
        raise OpenRouterProviderError()
    try:
        # One content-free GET of the account-filtered list, 10 s and 4 MiB.
        raw = api.request_json(
            connection=context.require_bound_connection(),
            url=api.CATALOG_URL,
            timeout=10,
            max_response_bytes=4 * 1024 * 1024,
        )
        return catalog_payload(raw, maximum=limit)
    except Exception:
        # Discovery has no provider-failure result contract. Never expose a
        # secret reference, response body or native diagnostics.
        raise OpenRouterProviderError() from None
