"""Secretless exact-model options and scoped live account discovery."""

from __future__ import annotations

from datetime import datetime

from branespace.plugin_api.model_context import model_context_facts_payload

from anthropic_messages import PROVIDER_ID, AnthropicProviderError, require_model_id

OPTIONS_SCHEMA = "model.provider_options.v1"
CATALOG_QUERY_SCHEMA = "model.provider_account_catalog.query.v1"
CATALOG_SCHEMA = "model.provider_account_catalog.v1"


def resolve_options(query, context):
    # This facet is deliberately pure: no connection or credential access.
    del context
    try:
        model_id = query.requested_model_id
        maximum = query.max_options
    except AttributeError:
        raise AnthropicProviderError("invalid model options query") from None
    if type(maximum) is not int or not 1 <= maximum <= 256:
        raise AnthropicProviderError("invalid model options query")
    options = (
        ()
        if model_id is None
        else (
            {
                "model_id": require_model_id(model_id),
                "availability": "available",
                "resolved_target": None,
            },
        )
    )
    return {
        "schema_id": OPTIONS_SCHEMA,
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "options": options,
    }


def catalog_maximum(query) -> int:
    try:
        schema, maximum = query.schema_id, query.max_models
    except AttributeError:
        raise AnthropicProviderError("invalid model catalog query") from None
    if schema != CATALOG_QUERY_SCHEMA or type(maximum) is not int or not 1 <= maximum <= 256:
        raise AnthropicProviderError("invalid model catalog query")
    return maximum


def catalog_payload(response, *, maximum):
    data = response.get("data")
    if type(data) is not list or len(data) > 256 or type(response.get("has_more")) is not bool:
        raise AnthropicProviderError("provider catalog was invalid")
    records = []
    seen = set()
    for item in data:
        if type(item) is not dict or item.get("type") != "model":
            raise AnthropicProviderError("provider catalog was invalid")
        model_id = require_model_id(item.get("id"))
        if model_id in seen:
            raise AnthropicProviderError("provider catalog was invalid")
        seen.add(model_id)
        created = item.get("created_at")
        if type(created) is not str:
            raise AnthropicProviderError("provider catalog was invalid")
        try:
            instant = datetime.fromisoformat(created.replace("Z", "+00:00"))
            if instant.tzinfo is None:
                raise ValueError
            timestamp = int(instant.timestamp())
            if not 0 <= timestamp <= 9_999_999_999:
                raise ValueError
        except ValueError, OverflowError, OSError:
            raise AnthropicProviderError("provider catalog was invalid") from None
        records.append(
            {
                "model_id": model_id,
                "classification": "account_available",
                "owned_by": None,
                "created_at": timestamp,
                "context_facts": model_context_facts_payload(
                    input_token_limit=item.get("max_input_tokens"),
                    output_token_limit=item.get("max_tokens"),
                ),
            }
        )
    return {
        "schema_id": CATALOG_SCHEMA,
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(records[:maximum]),
    }
