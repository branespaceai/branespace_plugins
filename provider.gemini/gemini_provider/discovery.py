"""Separate secretless target options and bounded authenticated account discovery."""

from branespace.plugin_api.model_context import model_context_facts_payload

from gemini_provider.api import (
    BASE_URL,
    PROVIDER_ID,
    GeminiProviderError,
    credential,
    request_json,
    valid_model_id,
)


def resolve_model_options(query, context):
    del context
    model = getattr(query, "requested_model_id", None)
    limit = getattr(query, "max_options", None)
    if type(limit) is not int or not 1 <= limit <= 256:
        raise GeminiProviderError()
    if model is not None and (type(model) is not str or not model or model != model.strip()):
        raise GeminiProviderError()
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
        raise GeminiProviderError()
    connection = context.require_bound_connection()
    key = credential(connection)
    response = request_json(
        url=BASE_URL + "/models?pageSize=1000",
        api_key=key,
        timeout=10,
        max_response_bytes=4 * 1024 * 1024,
    )
    if type(response) is not dict or "error" in response:
        raise GeminiProviderError()
    models = response.get("models", [])
    if type(models) is not list or len(models) > 1000:
        raise GeminiProviderError()
    token = response.get("nextPageToken")
    if token is not None and (type(token) is not str or len(token) > 4096):
        raise GeminiProviderError()
    records, seen = [], set()
    for model in models:
        if type(model) is not dict:
            raise GeminiProviderError()
        name = model.get("name")
        methods = model.get("supportedGenerationMethods", [])
        if (
            type(name) is not str
            or not name.startswith("models/")
            or not valid_model_id(name[7:])
            or name in seen
            or type(methods) is not list
            or any(type(item) is not str for item in methods)
        ):
            raise GeminiProviderError()
        seen.add(name)
        if "generateContent" in methods:
            records.append(
                {
                    "model_id": name[7:],
                    "classification": "account_available",
                    "owned_by": None,
                    "created_at": None,
                    "context_facts": model_context_facts_payload(
                        input_token_limit=model.get("inputTokenLimit"),
                        output_token_limit=model.get("outputTokenLimit"),
                    ),
                }
            )
    from gemini_provider.images import configured_image_models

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
    # Explicit targets survive a bounded catalogue ahead of incidental account entries.
    records.sort(key=lambda value: (value["model_id"] not in configured, value["model_id"]))
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(records[:limit]),
    }
