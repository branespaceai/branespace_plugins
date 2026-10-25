"""User-visible policy. Defaults live in this plugin, never in Core."""

import json
from collections.abc import Mapping
from hashlib import sha256

from branespace.plugin_api.model_context import (
    ContextBudgetPolicy,
    ModelContextOverride,
)

DEFAULT_SETTINGS = {
    "fallback_context_tokens": 32_000,
    "output_reserve_tokens": 4_096,
    "output_reserve_percent": 50,
    "estimation_margin_percent": 15,
    "compact_to_percent": 70,
    "preparation_source_bytes": 33_554_432,
    "model_overrides": [],
}


def budget_policy(settings):
    if not isinstance(settings, Mapping) or set(settings) - set(DEFAULT_SETTINGS):
        raise ValueError("Compaction settings are invalid.")
    values = DEFAULT_SETTINGS | dict(settings)
    rows = values.pop("model_overrides")
    if not isinstance(rows, list | tuple):
        raise ValueError("Model overrides must be a list.")
    overrides = []
    for item in rows:
        if (
            not isinstance(item, Mapping)
            or set(item)
            - {"provider_id", "connection_id", "model_id", "context_window_tokens"}
            or not {"provider_id", "model_id", "context_window_tokens"}.issubset(item)
        ):
            raise ValueError("Model override fields are invalid.")
        overrides.append(ModelContextOverride(**({"connection_id": None} | dict(item))))
    revision = sha256(
        json.dumps(
            DEFAULT_SETTINGS | dict(settings),
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()
    return ContextBudgetPolicy(revision=revision, overrides=tuple(overrides), **values)
