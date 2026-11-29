"""The external record authority: query, read, semantic_snapshot and inspect_action.

Home Assistant is the record authority; nothing is stored, cached or mirrored.
Each call fetches what it needs live, computes rows and forgets everything.
``create``, ``replace`` and ``tombstone`` are refused before any network
request, so the plugin never changes anything in Home Assistant.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from branespace.plugin_api.contracts.domain_records.external_authority_v1 import (
    DOMAIN_RECORD_EXTERNAL_AUTHORITY_REQUEST_SCHEMA_ID,
    DOMAIN_RECORD_EXTERNAL_AUTHORITY_RESPONSE_SCHEMA_ID,
)

from ha_runtime.catalog import Catalog
from ha_runtime.client import Home, HomeAssistantClient, Registries
from ha_runtime.history import (
    day_window,
    history_dates,
    history_day_document,
    recent_block,
    recent_window,
)
from ha_runtime.records import (
    AREA,
    DEVICE,
    ENTITY,
    HISTORY_DAY,
    INSTANCE,
    PLUGIN_ID,
    PROVIDER_ID,
    RECORD_TYPES,
    SECRET_REQUIREMENT,
    RecordValueError,
    canonical_json,
    decode_cursor,
    encode_cursor,
)
from ha_runtime.scope import contains_secret
from ha_runtime.transport import (
    Deadline,
    HomeAssistantError,
    HomeAssistantTransport,
    ResourceMissing,
    SettingsRejected,
    parse_base_url,
)

MUTATIONS = frozenset({"create", "replace", "tombstone"})
DEADLINE_SECONDS = {"query": 10.0, "read": 10.0, "inspect_action": 10.0, "semantic_snapshot": 20.0}
MAX_RESPONSE_RECORD_BYTES = 4 * 1_024 * 1_024 - 64 * 1_024


class AuthorityRejected(HomeAssistantError):
    code = "request_rejected"


class AuthorityUnavailable(HomeAssistantError):
    code = "provider_unavailable"


class HomeAssistantAuthority:
    def __init__(
        self,
        *,
        transport_factory: Callable[..., HomeAssistantTransport] = HomeAssistantTransport,
        clock: Callable[[], float] = time.time,
        transport_options: Mapping[str, Any] | None = None,
    ) -> None:
        self._transport_factory = transport_factory
        self._clock = clock
        self._transport_options = dict(transport_options or {})

    def execute(self, payload: Mapping[str, Any], context: Any) -> dict[str, Any]:
        operation = payload.get("operation")
        if operation in MUTATIONS:
            # Read-only: no write surface exists, so nothing is sent anywhere.
            raise AuthorityRejected("read_only_authority")
        if operation not in DEADLINE_SECONDS:
            raise AuthorityRejected("operation_unsupported")
        declarations = _declarations(context)
        if "record_type_id" in payload and (
            declarations.get(payload["record_type_id"]) != payload.get("declaration_digest")
        ):
            raise AuthorityRejected("declaration_mismatch")
        origin = parse_base_url(_settings(context)["base_url"])
        secret = _secret(context)
        transport = self._transport_factory(
            origin=origin,
            token=secret,
            deadline=Deadline(DEADLINE_SECONDS[operation]),
            **self._transport_options,
        )
        client = HomeAssistantClient(transport)
        observed = int(self._clock())
        if operation == "inspect_action":
            registries = client.registries()
            catalog = Catalog(
                home=Home(observed_seconds=observed, registries=registries),
                origin=origin,
                secret=secret,
            )
            response = _envelope(operation, catalog.corpus_revision) | {
                "action_id": payload["action_id"],
                "inspection_state": "missing",
                "request_digest": payload["request_digest"],
            }
        elif operation == "semantic_snapshot":
            catalog = self._catalog(client, origin, secret, observed, states=True, config=True)
            response = self._snapshot(catalog, declarations, payload["limit"])
        else:
            record_type_id = payload["record_type_id"]
            needs_states = record_type_id in (ENTITY, DEVICE, INSTANCE, HISTORY_DAY)
            if operation == "query" and record_type_id == HISTORY_DAY:
                needs_states = False
            catalog = self._catalog(
                client,
                origin,
                secret,
                observed,
                states=needs_states,
                config=record_type_id == INSTANCE,
            )
            if operation == "query":
                response = self._query(catalog, declarations, payload)
            else:
                response = self._read(catalog, client, declarations, payload)
        if contains_secret(response, secret):
            # Core's own reflection scan would fail the call; fail it here instead.
            raise AuthorityUnavailable("secret_reflection")
        return response

    def _catalog(
        self,
        client: HomeAssistantClient,
        origin: Any,
        secret: str,
        observed: int,
        *,
        states: bool,
        config: bool,
    ) -> Catalog:
        state_values = client.states() if states else ()
        registries: Registries = client.registries()
        config_values = client.config() if config else {}
        home = Home(
            observed_seconds=observed,
            registries=registries,
            states=state_values,
            config=config_values,
        )
        return Catalog(home=home, origin=origin, secret=secret)

    def _query(
        self, catalog: Catalog, declarations: Mapping[str, str], payload: Mapping[str, Any]
    ) -> dict[str, Any]:
        record_type_id = payload["record_type_id"]
        digest = declarations[record_type_id]
        keys = catalog.keys(record_type_id)
        start = 0
        if "cursor" in payload:
            try:
                pinned, last = decode_cursor(payload["cursor"], record_type_id)
            except RecordValueError:
                raise AuthorityRejected("cursor_invalid") from None
            if pinned != catalog.corpus_revision:
                # A continuation must answer the revision its cursor pinned.
                raise AuthorityUnavailable("corpus_changed")
            order = _order(record_type_id)
            start = next(
                (index for index, key in enumerate(keys) if order(key) > order(last)), len(keys)
            )
        rows: list[dict[str, Any]] = []
        last_key: tuple[str, ...] | None = None
        index = start
        while index < len(keys) and len(rows) < payload["limit"]:
            row = catalog.row(record_type_id, keys[index], digest)
            if row is not None:
                rows.append(row)
                last_key = keys[index]
            index += 1
        response = _envelope("query", catalog.corpus_revision) | {
            "declaration_digest": digest,
            "record_type_id": record_type_id,
            "records": rows,
            "truncated": False,
        }
        if index < len(keys) and last_key is not None:
            response["truncated"] = True
            response["cursor"] = encode_cursor(record_type_id, catalog.corpus_revision, last_key)
        return response

    def _read(
        self,
        catalog: Catalog,
        client: HomeAssistantClient,
        declarations: Mapping[str, str],
        payload: Mapping[str, Any],
    ) -> dict[str, Any]:
        record_type_id = payload["record_type_id"]
        digest = declarations[record_type_id]
        dates = history_dates(catalog.observed_seconds)
        key = catalog.candidate_ids(record_type_id, dates).get(payload["record_id"])
        row = None
        if key is not None and record_type_id == HISTORY_DAY:
            row = self._history_day_row(catalog, client, digest, key)
        elif key is not None and record_type_id == ENTITY:
            row = self._entity_row(catalog, client, digest, key)
        elif key is not None:
            row = catalog.row(record_type_id, key, digest)
        response = _envelope("read", catalog.corpus_revision) | {
            "declaration_digest": digest,
            "found": row is not None,
            "record_type_id": record_type_id,
        }
        if row is not None:
            response["record"] = row
        return response

    def _entity_row(
        self, catalog: Catalog, client: HomeAssistantClient, digest: str, key: tuple[str, ...]
    ) -> dict[str, Any] | None:
        document = catalog.document(ENTITY, key)
        facts = catalog.entity(key[0])
        if document is None or facts is None:
            return None
        if not facts.numeric:
            return catalog.row(ENTITY, key, digest)
        start, end = recent_window(catalog.observed_seconds)
        try:
            rows = client.history(facts.entity_id, start_seconds=start, end_seconds=end)
        except HomeAssistantError as failure:
            if isinstance(failure, SettingsRejected):
                raise
            # The live state stays readable; the tile shows no chart. A missing
            # recorder, an oversized or slow history all end here.
            return catalog.row(ENTITY, key, digest)
        block = recent_block(rows, unit=catalog.entity_unit(facts))
        return catalog.row(ENTITY, key, digest, extra={"recent_24h": block})

    def _history_day_row(
        self, catalog: Catalog, client: HomeAssistantClient, digest: str, key: tuple[str, ...]
    ) -> dict[str, Any] | None:
        entity_id, date = key
        facts = catalog.entity(entity_id)
        if facts is None or catalog.document(ENTITY, (entity_id,)) is None:
            return None
        start, end = day_window(date, catalog.observed_seconds)
        try:
            rows = client.history(entity_id, start_seconds=start, end_seconds=end)
        except ResourceMissing:
            raise AuthorityUnavailable("history_unavailable") from None
        document = history_day_document(
            rows,
            name=catalog.entity_name(facts),
            entity_id=entity_id,
            date=date,
            unit=catalog.entity_unit(facts),
        )
        return catalog.row(HISTORY_DAY, key, digest, document=document)

    def _snapshot(
        self, catalog: Catalog, declarations: Mapping[str, str], limit: int
    ) -> dict[str, Any]:
        rows: list[dict[str, Any]] = []
        used = 0
        truncated = False
        for record_type_id, key in catalog.snapshot_keys():
            if len(rows) >= limit:
                truncated = True
                break
            row = catalog.row(record_type_id, key, declarations[record_type_id])
            if row is None:
                continue
            size = len(canonical_json(row).encode("utf-8"))
            if used + size > MAX_RESPONSE_RECORD_BYTES:
                truncated = True
                break
            used += size
            rows.append(row)
        return _envelope("semantic_snapshot", catalog.corpus_revision) | {
            "records": rows,
            "truncated": truncated,
        }


def _envelope(operation: str, corpus_revision: int) -> dict[str, Any]:
    return {
        "corpus_revision": corpus_revision,
        "operation": operation,
        "provider_trace": {
            "provider_id": PROVIDER_ID,
            "provider_plugin_id": PLUGIN_ID,
            "request_schema": DOMAIN_RECORD_EXTERNAL_AUTHORITY_REQUEST_SCHEMA_ID,
            "response_schema": DOMAIN_RECORD_EXTERNAL_AUTHORITY_RESPONSE_SCHEMA_ID,
        },
        "schema_version": 1,
    }


def _order(record_type_id: str) -> Callable[[Sequence[str]], tuple[str, ...]]:
    if record_type_id in (AREA, DEVICE):
        return lambda key: (key[0].casefold(), key[0], key[-1])
    return lambda key: tuple(key)


def _declarations(context: Any) -> dict[str, str]:
    try:
        value = context.record_declarations
    except Exception:
        raise AuthorityRejected("declarations_unavailable") from None
    result: dict[str, str] = {}
    for item in value if isinstance(value, Sequence) else ():
        if isinstance(item, Mapping):
            result[str(item.get("record_type_id"))] = str(item.get("declaration_digest"))
    if tuple(sorted(result)) != RECORD_TYPES:
        raise AuthorityRejected("declarations_invalid")
    return result


def _settings(context: Any) -> Mapping[str, Any]:
    try:
        settings = context.connection_settings
    except Exception:
        raise AuthorityRejected("connection_unavailable") from None
    if not isinstance(settings, Mapping) or set(settings) != {"base_url"}:
        raise AuthorityRejected("connection_invalid")
    return settings


def _secret(context: Any) -> str:
    try:
        secret = context.require_secret(SECRET_REQUIREMENT)
    except Exception:
        raise AuthorityRejected("credential_unavailable") from None
    if type(secret) is not str or not secret:
        raise AuthorityRejected("credential_unavailable")
    return secret


__all__ = (
    "DEADLINE_SECONDS",
    "MUTATIONS",
    "AuthorityRejected",
    "AuthorityUnavailable",
    "HomeAssistantAuthority",
)
