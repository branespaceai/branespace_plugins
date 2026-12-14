"""Router model evidence: the providers that may serve a request, their reported
limits and features, secretless options and the documented static tool claim."""

from collections import Counter

from branespace.plugin_api.model_context import model_context_facts_payload

from huggingface_provider.api import (
    MAX_SAFE_INTEGER,
    MODELS_URL,
    PROVIDER_ID,
    ROUTING_POLICIES,
    HuggingFaceProviderError,
    request_json,
    split_model_id,
    valid_model_id,
    valid_provider_id,
    valid_repository_id,
)
from huggingface_provider.transport import HuggingFaceHttpTransportError

# Explicit adapter claim, independent of discovery: the model Hugging Face's
# function-calling guide uses in every example, read 2026-12-05. A tool round
# still needs every provider that may serve it to report supports_tools.
TOOL_MODEL_IDS = frozenset(("deepseek-ai/DeepSeek-V4.1-Flash",))
LIVE = "live"
LIMIT_FIELDS = ("context_length", "max_completion_tokens")
FEATURE_FIELDS = ("supports_tools", "supports_structured_output")
MAX_CATALOG_ROWS = 4096
MAX_ROUTE_PROVIDERS = 256
CATALOG_MAX_RESPONSE_BYTES = 16 * 1024 * 1024
CATALOG_TIMEOUT_SECONDS = 15
CATALOG_QUERY_SCHEMA = "model.provider_account_catalog.query.v1"


def _validated_entry(entry):
    """Check every provider-entry field this plugin reads; the rest is ignored."""
    if (
        type(entry) is not dict
        or not valid_provider_id(entry.get("provider"))
        or type(entry.get("status")) is not str
    ):
        raise HuggingFaceProviderError()
    for name in LIMIT_FIELDS:
        value = entry.get(name)
        if value is not None and (type(value) is not int or not 0 <= value <= MAX_SAFE_INTEGER):
            raise HuggingFaceProviderError()
    if any(
        entry.get(name) is not None and type(entry[name]) is not bool for name in FEATURE_FIELDS
    ):
        raise HuggingFaceProviderError()
    return entry


def _validated_row(row):
    if (
        type(row) is not dict
        or not valid_repository_id(row.get("id"))
        or row.get("object", "model") != "model"
        or type(row.get("providers")) is not list
        or len(row["providers"]) > MAX_ROUTE_PROVIDERS
    ):
        raise HuggingFaceProviderError()
    architecture = row.get("architecture", {})
    modalities = architecture.get("input_modalities", []) if type(architecture) is dict else None
    if type(modalities) is not list or any(type(value) is not str for value in modalities):
        raise HuggingFaceProviderError()
    names = [_validated_entry(entry)["provider"] for entry in row["providers"]]
    if len(set(names)) != len(names):
        raise HuggingFaceProviderError()
    return row


def model_list(connection, timeout=CATALOG_TIMEOUT_SECONDS):
    """One content-free GET /v1/models: the bounded list of rows, each unchecked.

    Only the envelope and the row count are checked here. The selected model's
    own row is checked strictly when it is used; see selected_row and
    catalog_rows.
    """
    try:
        raw = request_json(
            connection=connection,
            url=MODELS_URL,
            timeout=timeout,
            max_response_bytes=CATALOG_MAX_RESPONSE_BYTES,
        )
    except HuggingFaceHttpTransportError as error:
        # This read comes before anything is sent. An unreachable or silent
        # router is therefore a definite provider_unavailable, not the uncertain
        # timeout or transport_failed of a request that may have run.
        if error.failure_code in ("timeout", "transport_failed"):
            raise HuggingFaceHttpTransportError("provider_unavailable") from None
        raise
    rows = raw.get("data")
    if raw.get("object", "list") != "list" or type(rows) is not list:
        raise HuggingFaceProviderError()
    if len(rows) > MAX_CATALOG_ROWS:
        raise HuggingFaceProviderError()
    return rows


def selected_row(rows, repository):
    """The selected model's own row, checked strictly; other rows are not read.

    The router's list spans many third-party providers, so one unexpected row
    for another model must not block this one. The selected ID listed twice, or
    a malformed row for it, still fails closed.
    """
    matches = [row for row in rows if type(row) is dict and row.get("id") == repository]
    if not matches:
        # Not in the router's list: nothing is sent.
        raise HuggingFaceHttpTransportError("resource_unavailable")
    if len(matches) != 1:
        raise HuggingFaceProviderError()
    return _validated_row(matches[0])


def catalog_rows(rows):
    """Every well-formed row whose ID is listed once; other rows are left out."""
    counts = Counter(row["id"] for row in rows if type(row) is dict and type(row.get("id")) is str)
    result = {}
    for row in rows:
        try:
            row = _validated_row(row)
        except HuggingFaceProviderError:
            continue
        if counts[row["id"]] == 1:
            result[row["id"]] = row
    return result


def live_entries(row):
    # Documented statuses are "live" and "error"; anything else is not live.
    return [entry for entry in row["providers"] if entry["status"] == LIVE]


def route(row, suffix):
    """The providers that may serve a request for this row and suffix.

    Without a suffix, or with ":fastest" or ":cheapest", the router may pick or
    fail over to any provider listed for the model by the time the request runs,
    including one that was in error when it was prepared. Every listed provider is
    therefore in the route, whatever its status, but one must be live now. A
    provider suffix reaches that provider only, so it must be listed and live.
    Limits and features are judged over the route, so a status change never moves
    them; the catalog, preparation and direct calls all take it from here.
    """
    if suffix is None or suffix in ROUTING_POLICIES:
        if not live_entries(row):
            raise HuggingFaceHttpTransportError("provider_unavailable")
        return row["providers"]
    chosen = [entry for entry in row["providers"] if entry["provider"] == suffix]
    if not chosen:
        # Not a provider of this model in the router's list: never sent.
        raise HuggingFaceHttpTransportError("resource_unavailable")
    if chosen[0]["status"] != LIVE:
        raise HuggingFaceHttpTransportError("provider_unavailable")
    return chosen


def model_route(connection, model, timeout=CATALOG_TIMEOUT_SECONDS):
    """Read the list once and return the selected model's row and route."""
    parts = split_model_id(model)
    if parts is None:
        raise HuggingFaceProviderError()
    row = selected_row(model_list(connection, timeout), parts[0])
    return row, route(row, parts[1])


def _smallest(entries, name):
    # A provider that reports no limit (omitted, null or 0) is not counted; the
    # limit is unknown only when no counted provider reports one.
    reported = [
        entry[name] for entry in entries if type(entry.get(name)) is int and entry[name] >= 1
    ]
    return min(reported) if reported else None


def context_facts(entries):
    # The smallest window and completion cap any provider in the route reports, so
    # a request fits every one that reports them. Nothing reports an immutable
    # revision.
    return model_context_facts_payload(
        context_window_tokens=_smallest(entries, "context_length"),
        output_token_limit=_smallest(entries, "max_completion_tokens"),
    )


def image_input(row):
    # architecture.input_modalities is per model; an omitted list is not a claim.
    return "image" in row.get("architecture", {}).get("input_modalities", [])


def route_supports(entries, name):
    # Only an explicit true from every provider in the route counts.
    return bool(entries) and all(entry.get(name) is True for entry in entries)


def _owner(row):
    value = row.get("owned_by")
    if (
        type(value) is str
        and 1 <= len(value) <= 128
        and value == value.strip()
        and all(32 <= ord(character) <= 126 for character in value)
    ):
        return value
    return None


def _created(row):
    value = row.get("created")
    return value if type(value) is int and 0 <= value <= 9_999_999_999 else None


def resolve_model_options(query, context):
    # Deliberately secretless: no connection, credential or network access.
    del context
    requested = getattr(query, "requested_model_id", None)
    limit = getattr(query, "max_options", None)
    if type(limit) is not int or not 1 <= limit <= 256:
        raise HuggingFaceProviderError()
    if requested is not None and type(requested) is not str:
        raise HuggingFaceProviderError()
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
        raise HuggingFaceProviderError()
    try:
        # A bad row for another model is left out; only an invalid document, or a
        # list of the wrong shape or size, fails them all (see model_list).
        rows = catalog_rows(model_list(context.require_bound_connection()))
        models = []
        for model in sorted(rows):
            # The unpinned ID, offered while a live provider can route it, with
            # the same route, and so the same facts, as its preparation.
            if live_entries(rows[model]):
                models.append(
                    {
                        "model_id": model,
                        "classification": "account_available",
                        "owned_by": _owner(rows[model]),
                        "created_at": _created(rows[model]),
                        "context_facts": context_facts(route(rows[model], None)),
                    }
                )
    except Exception:
        # Discovery has no provider-failure result. Never expose a secret,
        # status, body or endpoint diagnostic.
        raise HuggingFaceProviderError() from None
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(models[:limit]),
    }
