"""Explicit targets and account-visible models remain separate claims."""

from azure_provider.api import PROVIDER_ID, AzureProviderError, valid_model_id


def resolve_model_options(query, context):
    del context
    model, limit = getattr(query, "requested_model_id", None), getattr(query, "max_options", None)
    if type(limit) is not int or not 1 <= limit <= 256:
        raise AzureProviderError()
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
        raise AzureProviderError()
    connection = context.require_bound_connection()
    # Deployment names belong to the user's Azure resource. The inference
    # model list does not prove those names; ARM discovery needs separate auth.
    from azure_provider.images import configured_image_models

    models = configured_image_models(connection.settings)
    records = []
    seen = set()
    for model in models:
        if not valid_model_id(model) or model in seen:
            raise AzureProviderError()
        seen.add(model)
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
        "models": tuple(sorted(records, key=lambda row: row["model_id"])[:limit]),
    }
