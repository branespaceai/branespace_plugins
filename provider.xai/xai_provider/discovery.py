"""Secretless exact-model options and one bounded, scoped account catalog read."""

from xai_provider.api import PROVIDER_ID, XaiProviderError, request_json, valid_model_id
from xai_provider.evidence import documented_image_model, image_model_ids

CATALOG_MAX_RESPONSE_BYTES = 4 * 1024 * 1024
CATALOG_TIMEOUT_SECONDS = 10


def resolve_model_options(query, context):
    # Deliberately pure: no connection, credential or network access.
    del context
    try:
        model, limit = query.requested_model_id, query.max_options
    except AttributeError:
        raise XaiProviderError() from None
    if type(limit) is not int or not 1 <= limit <= 256:
        raise XaiProviderError()
    if model is not None and not valid_model_id(model):
        raise XaiProviderError()
    options = (
        ()
        if model is None
        else (
            {
                "model_id": model,
                # A documented image-generation model is not a text inference target.
                "availability": "unavailable" if documented_image_model(model) else "available",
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


def catalog_records(raw, *, limit):
    models = raw.get("models")
    if type(models) is not list or len(models) > 1000:
        raise XaiProviderError()
    seen = set()
    for item in models:
        if type(item) is not dict or not valid_model_id(item.get("id")) or item["id"] in seen:
            raise XaiProviderError()
        seen.add(item["id"])
    # Documented image targets are adapter-maintained, not account-confirmed. They
    # stay first so a bounded catalogue keeps them; each remains unverified until
    # the explicit synthetic image check succeeds.
    records = [
        {
            "model_id": model,
            "classification": "adapter_supported",
            "owned_by": None,
            "created_at": None,
        }
        for model in image_model_ids()
        if model not in seen
    ]
    records.extend(
        {
            "model_id": model,
            "classification": "account_available",
            "owned_by": None,
            "created_at": None,
        }
        for model in sorted(seen)
    )
    return tuple(records[:limit])


def resolve_account_catalog(query, context):
    limit = getattr(query, "max_models", None)
    if getattr(query, "schema_id", None) != "model.provider_account_catalog.query.v1" or (
        type(limit) is not int or not 1 <= limit <= 256
    ):
        raise XaiProviderError()
    try:
        raw = request_json(
            connection=context.require_bound_connection(),
            path="/language-models",
            timeout=CATALOG_TIMEOUT_SECONDS,
            max_response_bytes=CATALOG_MAX_RESPONSE_BYTES,
        )
        models = catalog_records(raw, limit=limit)
    except Exception:
        # Discovery has no provider-failure result. Never expose a credential,
        # HTTP body, URL or native diagnostic; the outcome is simply unavailable.
        raise XaiProviderError() from None
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": models,
    }
