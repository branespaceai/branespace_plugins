"""Explicit targets and account-visible models remain separate claims."""

from cloudflare_provider.api import (
    PROVIDER_ID,
    CloudflareProviderError,
    request_json,
    valid_model_id,
)


def resolve_model_options(query, context):
    del context
    model, limit = getattr(query, "requested_model_id", None), getattr(query, "max_options", None)
    if type(limit) is not int or not 1 <= limit <= 256:
        raise CloudflareProviderError()
    return {
        "schema_id": "model.provider_options.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "options": ()
        if model is None
        else (
            {
                "model_id": model,
                "availability": "available" if valid_model_id(model) else "unavailable",
                "resolved_target": None,
            },
        ),
    }


def resolve_account_catalog(query, context):
    limit = getattr(query, "max_models", None)
    if (
        getattr(query, "schema_id", None) != "model.provider_account_catalog.query.v1"
        or type(limit) is not int
        or not 1 <= limit <= 256
    ):
        raise CloudflareProviderError()
    connection = context.require_bound_connection()
    raw = request_json(connection=connection, path="models/search?per_page=1000")
    rows = raw.get("result")
    if type(rows) is not list or len(rows) > 1000 or any(type(row) is not dict for row in rows):
        raise CloudflareProviderError()
    models = [
        row.get("name")
        for row in rows
        if isinstance(row.get("task"), dict)
        and row["task"].get("name")
        in ("Text Generation", "text-generation", "Text-to-Image", "text-to-image")
    ]
    records = []
    seen = set()
    for model in models:
        if not valid_model_id(model) or model in seen:
            raise CloudflareProviderError()
        seen.add(model)
        records.append(
            {
                "model_id": model,
                "classification": "account_available",
                "owned_by": None,
                "created_at": None,
            }
        )
    from cloudflare_provider.images import configured_image_models

    configured = set(configured_image_models(connection.settings))
    recorded = {row["model_id"] for row in records}
    for model in configured:
        if model not in recorded:
            records.append(
                {
                    "model_id": model,
                    "classification": "adapter_supported",
                    "owned_by": None,
                    "created_at": None,
                }
            )
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(
            sorted(records, key=lambda row: (row["model_id"] not in configured, row["model_id"]))[
                :limit
            ]
        ),
    }
