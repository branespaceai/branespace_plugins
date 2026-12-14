"""Loaded-instance evidence from LM Studio's own model list; nothing is ever loaded."""

from types import SimpleNamespace

from branespace.plugin_api.model_context import model_context_facts_payload

from lmstudio_provider.api import (
    PROVIDER_ID,
    LmStudioProviderError,
    authentication,
    base_url,
    request_json,
    valid_model_id,
)
from lmstudio_provider.transport import LmStudioHttpTransportError

# "decision" models need LM Studio's separate Decisions endpoint; they are not offered.
SERVED_TYPES = frozenset(("llm", "embedding"))


def _tokens(value, *, required):
    if value is None and not required:
        return None
    if type(value) is not int or not 1 <= value <= 2**53 - 1:
        raise LmStudioProviderError()
    return value


def _llm_capabilities(row):
    capabilities = row.get("capabilities")
    if capabilities is None:
        return False, False
    if type(capabilities) is not dict or type(capabilities.get("vision", False)) is not bool:
        raise LmStudioProviderError()
    return capabilities.get("vision", False), capabilities.get("trained_for_tool_use") is True


def model_instances(connection, timeout=10):
    """Map each currently loaded instance identifier to its model's facts.

    Only `loaded_instances` prove that a model is in memory. A downloaded model
    without a loaded instance is never offered or named, so this plugin never
    sends a request that LM Studio would first have to satisfy by loading one.
    """
    try:
        raw = request_json(connection=connection, path="api/v1/models", timeout=timeout)
    except LmStudioHttpTransportError as error:
        # This content-free read comes before anything is sent. A server that is
        # closed or silent is therefore a definite provider_unavailable, not the
        # uncertain timeout or transport_failed of a request that may have run.
        if error.failure_code in ("timeout", "transport_failed"):
            raise LmStudioHttpTransportError("provider_unavailable") from None
        raise
    rows = raw.get("models")
    if type(rows) is not list or len(rows) > 10000:
        raise LmStudioProviderError()
    keys, instances = set(), {}
    for row in rows:
        if type(row) is not dict or not valid_model_id(row.get("key")) or row["key"] in keys:
            raise LmStudioProviderError()
        keys.add(row["key"])
        kind, loaded = row.get("type"), row.get("loaded_instances")
        if type(kind) is not str or type(loaded) is not list or len(loaded) > 256:
            raise LmStudioProviderError()
        served = kind in SERVED_TYPES
        maximum = _tokens(row.get("max_context_length"), required=False) if served else None
        vision, trained_for_tools = _llm_capabilities(row) if kind == "llm" else (False, False)
        for item in loaded:
            if (
                type(item) is not dict
                or not valid_model_id(item.get("id"))
                or item["id"] in instances
            ):
                raise LmStudioProviderError()
            # Identifiers of every kind stay unique; only served kinds need a config.
            config = item.get("config")
            if served and type(config) is not dict:
                raise LmStudioProviderError()
            length = config.get("context_length") if served else None
            instances[item["id"]] = {
                "key": row["key"],
                "type": kind,
                "vision": vision,
                "trained_for_tools": trained_for_tools,
                "context_length": _tokens(length, required=kind == "llm") if served else None,
                "max_context_length": maximum,
            }
    # An identifier equal to another model's key is ambiguous: LM Studio could
    # resolve that name to the other, unloaded model and load it on demand.
    return {
        name: item
        for name, item in instances.items()
        if item["type"] in SERVED_TYPES and (name == item["key"] or name not in keys)
    }


def require_instance(instances, model, kind, *, tools=False):
    item = instances.get(model) if valid_model_id(model) else None
    if item is None or item["type"] != kind or (tools and not item["trained_for_tools"]):
        # Not loaded, or another kind of model: fail before any content is sent.
        raise LmStudioHttpTransportError("resource_unavailable")
    return item


def context_facts(item):
    # The loaded allocation narrows the model's maximum. LM Studio reports no
    # immutable weight revision here, so the adapter does not claim one.
    return model_context_facts_payload(
        context_window_tokens=item["max_context_length"],
        runtime_context_tokens=item["context_length"],
        requires_runtime_allocation=True,
    )


def response_model_ids(item, requested):
    """A response may name the requested instance or its model key, nothing else."""
    return frozenset((requested, item["key"]))


def _inference_names(instances):
    return sorted(name for name, item in instances.items() if item["type"] == "llm")


def _option(model, item, include_input_support):
    if item is None or item["type"] != "llm":
        return {"model_id": model, "availability": "unavailable", "resolved_target": None}
    option = {
        "model_id": model,
        "availability": "available",
        "resolved_target": context_facts(item),
    }
    if include_input_support:
        option["supports_image_input"] = item["vision"]
    return option


def resolve_model_options(query, context):
    requested, limit = (
        getattr(query, "requested_model_id", None),
        getattr(query, "max_options", None),
    )
    if type(limit) is not int or not 1 <= limit <= 256:
        raise LmStudioProviderError()
    include = getattr(query, "include_input_support", False) is True
    settings = context.require_bound_connection_settings()
    base_url(settings)
    options = []
    if authentication(settings) == "none":
        instances = model_instances(SimpleNamespace(settings=settings))
        names = _inference_names(instances) if requested is None else [requested]
        options = [_option(name, instances.get(name), include) for name in names[:limit]]
    elif requested is not None:
        # An explicit target can be adapter-supported without account proof.
        # Authenticated enumeration belongs exclusively to the scoped facet.
        options.append(
            {
                "model_id": requested,
                "availability": "available" if valid_model_id(requested) else "unavailable",
                "resolved_target": None,
            }
        )
    return {
        "schema_id": "model.provider_options.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "options": tuple(options),
    }


def resolve_account_catalog(query, context):
    limit = getattr(query, "max_models", None)
    if getattr(query, "schema_id", None) != "model.provider_account_catalog.query.v1" or (
        type(limit) is not int or not 1 <= limit <= 256
    ):
        raise LmStudioProviderError()
    instances = model_instances(context.require_bound_connection())
    return {
        "schema_id": "model.provider_account_catalog.v1",
        "provider_id": PROVIDER_ID,
        "capability_name": "model.infer",
        "models": tuple(
            {
                "model_id": name,
                "classification": "account_available",
                "owned_by": None,
                "created_at": None,
                "context_facts": context_facts(instances[name]),
            }
            for name in _inference_names(instances)[:limit]
        ),
    }
