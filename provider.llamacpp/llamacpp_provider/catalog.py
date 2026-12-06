"""The one model a single-model llama-server serves; model management stays unreachable."""

from types import SimpleNamespace

from branespace.plugin_api.model_context import model_context_facts_payload

from llamacpp_provider.api import (
    PROVIDER_ID,
    LlamaCppProviderError,
    authentication,
    base_url,
    request_json,
    valid_model_id,
)
from llamacpp_provider.transport import LlamaCppHttpTransportError

MAX_LISTED_MODELS = 10000
# Output modalities that mean another endpoint serves the model: native decision
# models use /v1/systemone (documented 2026-12-05). Unknown values are tolerated.
NOT_CHAT_OUTPUTS = frozenset(("decisions",))


def _read(connection, path, server, timeout):
    try:
        return request_json(connection=connection, path=path, timeout=timeout, server=server)
    except LlamaCppHttpTransportError as error:
        # These content-free reads come before anything is sent. A server that is
        # closed or silent, or an answer that may have been cut, is therefore a
        # definite provider_unavailable, not the uncertain timeout or
        # transport_failed of a request that may have run.
        if error.failure_code in ("timeout", "transport_failed"):
            raise LlamaCppHttpTransportError("provider_unavailable") from None
        raise


def _tokens(value, *, required):
    if value is None and not required:
        return None
    if type(value) is not int or not 1 <= value <= 2**53 - 1:
        raise LlamaCppProviderError()
    return value


def _modalities(architecture, name):
    values = architecture.get(name)
    if (
        type(values) is not list
        or len(values) > 64
        or any(type(value) is not str or not 1 <= len(value) <= 64 for value in values)
    ):
        raise LlamaCppProviderError()
    return frozenset(values)


def _single_card(connection, server, timeout):
    """The only row of a single-model server's GET /v1/models, or None.

    A single-model server lists exactly one model. Router mode lists models with
    a `status` and loads a named model on demand, so it is not used: no model is
    offered and every request is refused before content is sent.
    """
    raw = _read(connection, "v1/models", server, timeout)
    rows = raw.get("data")
    if (
        raw.get("object", "list") != "list"
        or type(rows) is not list
        or len(rows) > MAX_LISTED_MODELS
    ):
        raise LlamaCppProviderError()
    if any(type(row) is not dict for row in rows):
        raise LlamaCppProviderError()
    if len(rows) != 1 or "status" in rows[0]:
        return None
    card = rows[0]
    if not valid_model_id(card.get("id")):
        raise LlamaCppProviderError()
    return card


def served_model(connection, timeout=10):
    """The served model's identifier and documented facts, or None."""
    card = _single_card(connection, "inference", timeout)
    if card is None:
        return None
    props = _read(connection, "props", "inference", timeout)
    settings = props.get("default_generation_settings")
    if type(settings) is not dict:
        raise LlamaCppProviderError()
    meta = card.get("meta")
    if meta is not None and type(meta) is not dict:
        raise LlamaCppProviderError()
    trained = _tokens((meta or {}).get("n_ctx_train"), required=False)
    # Image support needs every present report to agree: the model's input
    # modalities and the server's projector flag. Neither present means none.
    reports = []
    chat = True
    architecture = card.get("architecture")
    if architecture is not None:
        if type(architecture) is not dict:
            raise LlamaCppProviderError()
        reports.append("image" in _modalities(architecture, "input_modalities"))
        outputs = _modalities(architecture, "output_modalities")
        chat = "text" in outputs and outputs.isdisjoint(NOT_CHAT_OUTPUTS)
    modalities = props.get("modalities")
    if modalities is not None:
        if type(modalities) is not dict or type(modalities.get("vision", False)) is not bool:
            raise LlamaCppProviderError()
        reports.append(modalities.get("vision", False))
    return {
        "id": card["id"],
        "chat": chat,
        "vision": bool(reports) and all(reports),
        "context_length": _tokens(settings.get("n_ctx"), required=True),
        "max_context_length": trained,
    }


def require_model(served, model):
    if served is None or not served["chat"] or served["id"] != model:
        # Not the served chat model: fail before any content is sent.
        raise LlamaCppHttpTransportError("resource_unavailable")
    return served


def embedding_model_id(connection, timeout=10):
    """The embedding server's single served model identifier, or None."""
    card = _single_card(connection, "embedding", timeout)
    return None if card is None else card["id"]


def context_facts(served):
    # The server's slot context narrows the model's training context. llama.cpp
    # reports no immutable weight revision here, so the adapter claims none.
    return model_context_facts_payload(
        context_window_tokens=served["max_context_length"],
        runtime_context_tokens=served["context_length"],
        requires_runtime_allocation=True,
    )


def response_model_ids(served, requested):
    """A response may name the requested model, which is the served one."""
    return frozenset((requested, served["id"]))


def _option(model, served, include_input_support):
    if served is None or not served["chat"] or served["id"] != model:
        return {"model_id": model, "availability": "unavailable", "resolved_target": None}
    option = {
        "model_id": model,
        "availability": "available",
        "resolved_target": context_facts(served),
    }
    if include_input_support:
        option["supports_image_input"] = served["vision"]
    return option


def _served_names(served):
    return [] if served is None or not served["chat"] else [served["id"]]


def resolve_model_options(query, context):
    requested, limit = (
        getattr(query, "requested_model_id", None),
        getattr(query, "max_options", None),
    )
    if type(limit) is not int or not 1 <= limit <= 256:
        raise LlamaCppProviderError()
    include = getattr(query, "include_input_support", False) is True
    settings = context.require_bound_connection_settings()
    base_url(settings)
    options = []
    if authentication(settings) == "none":
        served = served_model(SimpleNamespace(settings=settings))
        names = _served_names(served) if requested is None else [requested]
        options = [_option(name, served, include) for name in names[:limit]]
    elif requested is not None:
        # An explicit target can be adapter-supported without server proof.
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
        raise LlamaCppProviderError()
    served = served_model(context.require_bound_connection())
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
                "context_facts": context_facts(served),
            }
            for name in _served_names(served)[:limit]
        ),
    }
