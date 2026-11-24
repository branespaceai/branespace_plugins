"""Explicit targets and account-visible models remain separate claims."""

from urllib.parse import quote

from bedrock_provider.api import PROVIDER_ID, BedrockProviderError, request_json, valid_model_id
from bedrock_provider.transport import BedrockHttpTransportError


def supports_image_input(connection, model):
    """Only the exact foundation model can supply an authoritative list of inputs."""
    try:
        response = request_json(
            connection=connection, path="foundation-models/" + quote(model, safe=""), timeout=10
        )
    except BedrockHttpTransportError:
        # Deployments may permit Converse without permitting model metadata reads.
        return None
    detail = response.get("modelDetails")
    if not isinstance(detail, dict) or model not in (detail.get("modelId"), detail.get("modelArn")):
        return None
    inputs = detail.get("inputModalities")
    if not isinstance(inputs, list) or not inputs or not all(type(m) is str and m for m in inputs):
        return None
    if "IMAGE" in inputs:
        return True
    if "TEXT" in inputs and all(
        m in {"TEXT", "AUDIO", "VIDEO", "EMBEDDING", "SPEECH"} for m in inputs
    ):
        return False
    return None


def resolve_model_options(query, context):
    del context
    model, limit = getattr(query, "requested_model_id", None), getattr(query, "max_options", None)
    if type(limit) is not int or not 1 <= limit <= 256:
        raise BedrockProviderError()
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
        raise BedrockProviderError()
    connection = context.require_bound_connection()
    raw = request_json(connection=connection, path="foundation-models")
    rows = raw.get("modelSummaries")
    if type(rows) is not list or len(rows) > 1000 or any(type(row) is not dict for row in rows):
        raise BedrockProviderError()
    models = [
        row.get("modelId")
        for row in rows
        if set(row.get("outputModalities", ())) & {"TEXT", "IMAGE"}
    ]
    records = []
    seen = set()
    for model in models:
        if not valid_model_id(model) or model in seen:
            raise BedrockProviderError()
        seen.add(model)
        records.append(
            {
                "model_id": model,
                "classification": "account_available",
                "owned_by": None,
                "created_at": None,
            }
        )
    from bedrock_provider.images import configured_image_models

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
