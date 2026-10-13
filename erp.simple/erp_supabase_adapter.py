from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from erp_supabase_transport import SupabaseRpcTransport

ERP_PLUGIN_ID = "ai.branespace.erp.simple"
ERP_SUPABASE_PROVIDER_ID = "ai.branespace.erp.simple.supabase"
ERP_SUPABASE_CONNECTION_TYPE_ID = "ai.branespace.erp.simple.connection.supabase"
ERP_SUPABASE_SECRET_REQUIREMENT = "secret_key"
ERP_EXTERNAL_AUTHORITY_CONTRACT_ID = "domain.records.external_authority.v1"

_READ_OPERATIONS = frozenset(("query", "read", "semantic_snapshot", "inspect_action"))
_MUTATION_OPERATIONS = frozenset(("create", "replace", "tombstone"))
_RPC_BY_OPERATION = {
    "query": "query_records",
    "read": "read_record",
    "semantic_snapshot": "semantic_snapshot",
    "create": "apply_record_command",
    "replace": "apply_record_command",
    "tombstone": "apply_record_command",
    "inspect_action": "inspect_action",
}
_REQUEST_FIELDS_BY_OPERATION = {
    "query": frozenset(
        ("schema_version", "operation", "record_type_id", "declaration_digest", "limit")
    ),
    "read": frozenset(
        ("schema_version", "operation", "record_type_id", "declaration_digest", "record_id")
    ),
    "semantic_snapshot": frozenset(("schema_version", "operation", "limit")),
    "create": frozenset(
        (
            "schema_version",
            "operation",
            "record_type_id",
            "declaration_digest",
            "action_id",
            "request_digest",
            "document_json",
        )
    ),
    "replace": frozenset(
        (
            "schema_version",
            "operation",
            "record_type_id",
            "declaration_digest",
            "action_id",
            "request_digest",
            "record_id",
            "expected_revision",
            "document_json",
        )
    ),
    "tombstone": frozenset(
        (
            "schema_version",
            "operation",
            "record_type_id",
            "declaration_digest",
            "action_id",
            "request_digest",
            "record_id",
            "expected_revision",
        )
    ),
    "inspect_action": frozenset(("schema_version", "operation", "action_id", "request_digest")),
}
_STATUS_FIELDS = frozenset(
    (
        "schema_version",
        "ready",
        "contract_id",
        "contract_digest",
        "plugin_id",
        "authority_declaration_digest",
        "record_declaration_set_digest",
        "record_declarations",
        "corpus_revision",
    )
)
_DECLARATION_FIELDS = frozenset(("record_type_id", "declaration_digest"))


class ErpSupabaseAdapterError(RuntimeError):
    """Fixed, content-free failure at the ERP remote-authority boundary."""


class ErpSupabaseAdapterRejected(ErpSupabaseAdapterError, ValueError):
    pass


class ErpSupabaseAuthorityUnavailable(ErpSupabaseAdapterError):
    pass


class ErpSupabaseAdapter:
    def __init__(
        self,
        *,
        contract_digest: str,
        transport_factory: Callable[..., SupabaseRpcTransport] = SupabaseRpcTransport,
    ) -> None:
        self._contract_digest = _digest("contract_digest", contract_digest)
        self._transport_factory = transport_factory

    def execute(
        self,
        *,
        payload: Mapping[str, Any],
        context: Any,
    ) -> Mapping[str, Any]:
        operation = _operation(payload)
        coordinate = _authority_coordinate(context)
        declarations = _record_declarations(context)
        settings = _connection_settings(context)
        secret_key = _required_secret(context)
        transport = self._transport_factory(
            project_url=settings["project_url"],
            secret_key=secret_key,
        )
        fence = {
            "p_authority_declaration_digest": coordinate["authority_declaration_digest"],
            "p_record_declaration_set_digest": coordinate["record_declaration_set_digest"],
        }
        status = transport.post_rpc("authority_status", fence, mutation=False)
        _validate_status(
            status,
            contract_digest=self._contract_digest,
            authority_coordinate=coordinate,
            declarations=declarations,
        )
        response = transport.post_rpc(
            _RPC_BY_OPERATION[operation],
            {**fence, "p_request": _exact_contract_request(payload, operation=operation)},
            mutation=operation in _MUTATION_OPERATIONS,
        )
        if not isinstance(response, Mapping):
            raise ErpSupabaseAuthorityUnavailable(
                "The ERP remote authority returned an invalid response."
            )
        return response


def _operation(payload: Mapping[str, Any]) -> str:
    if not isinstance(payload, Mapping):
        raise ErpSupabaseAdapterRejected("The ERP authority request is invalid.")
    operation = payload.get("operation")
    if type(operation) is not str or operation not in _READ_OPERATIONS | _MUTATION_OPERATIONS:
        raise ErpSupabaseAdapterRejected("The ERP authority request is invalid.")
    return operation


def _exact_contract_request(
    payload: Mapping[str, Any],
    *,
    operation: str,
) -> dict[str, Any]:
    expected = _REQUEST_FIELDS_BY_OPERATION[operation]
    allowed = expected | (frozenset(("cursor",)) if operation == "query" else frozenset())
    if frozenset(payload) - allowed or expected - frozenset(payload):
        raise ErpSupabaseAdapterRejected("The ERP authority request is invalid.")
    # Construct a fresh exact envelope so a remote RPC never receives an
    # implementation-only or future contract field by accidental pass-through.
    return {name: payload[name] for name in payload}


def _authority_coordinate(context: Any) -> Mapping[str, str]:
    try:
        value = context.authority_coordinate
    except Exception:
        raise ErpSupabaseAdapterRejected("The ERP authority context is unavailable.") from None
    if not isinstance(value, Mapping):
        raise ErpSupabaseAdapterRejected("The ERP authority context is invalid.")
    required = ("authority_declaration_digest", "record_declaration_set_digest")
    result: dict[str, str] = {}
    for name in required:
        result[name] = _digest(name, value.get(name))
    return result


def _record_declarations(context: Any) -> tuple[dict[str, str], ...]:
    try:
        value = context.record_declarations
    except Exception:
        raise ErpSupabaseAdapterRejected("The ERP record declarations are unavailable.") from None
    if (
        isinstance(value, str | bytes | bytearray)
        or not isinstance(value, Sequence)
        or not 1 <= len(value) <= 64
    ):
        raise ErpSupabaseAdapterRejected("The ERP record declarations are invalid.")
    declarations: list[dict[str, str]] = []
    for item in value:
        if not isinstance(item, Mapping):
            raise ErpSupabaseAdapterRejected("The ERP record declarations are invalid.")
        record_type_id = item.get("record_type_id")
        if type(record_type_id) is not str or not record_type_id:
            raise ErpSupabaseAdapterRejected("The ERP record declarations are invalid.")
        declarations.append(
            {
                "record_type_id": record_type_id,
                "declaration_digest": _digest("declaration_digest", item.get("declaration_digest")),
            }
        )
    if len({item["record_type_id"] for item in declarations}) != len(declarations):
        raise ErpSupabaseAdapterRejected("The ERP record declarations are invalid.")
    return tuple(declarations)


def _connection_settings(context: Any) -> Mapping[str, str]:
    try:
        settings = context.connection_settings
    except Exception:
        raise ErpSupabaseAdapterRejected("The ERP Supabase connection is unavailable.") from None
    if not isinstance(settings, Mapping) or frozenset(settings) != {"project_url"}:
        raise ErpSupabaseAdapterRejected("The ERP Supabase connection is invalid.")
    project_url = settings["project_url"]
    if type(project_url) is not str:
        raise ErpSupabaseAdapterRejected("The ERP Supabase connection is invalid.")
    return {"project_url": project_url}


def _required_secret(context: Any) -> str:
    try:
        secret = context.require_secret(ERP_SUPABASE_SECRET_REQUIREMENT)
    except Exception:
        raise ErpSupabaseAdapterRejected("The ERP Supabase credential is unavailable.") from None
    if type(secret) is not str:
        raise ErpSupabaseAdapterRejected("The ERP Supabase credential is invalid.")
    return secret


def _validate_status(
    value: Mapping[str, Any],
    *,
    contract_digest: str,
    authority_coordinate: Mapping[str, str],
    declarations: tuple[dict[str, str], ...],
) -> None:
    if not isinstance(value, Mapping) or frozenset(value) != _STATUS_FIELDS:
        raise ErpSupabaseAuthorityUnavailable(
            "The ERP remote schema is unavailable or incompatible."
        )
    if (
        value["schema_version"] != 1
        or value["ready"] is not True
        or value["contract_id"] != ERP_EXTERNAL_AUTHORITY_CONTRACT_ID
        or value["contract_digest"] != contract_digest
        or value["plugin_id"] != ERP_PLUGIN_ID
        or value["authority_declaration_digest"]
        != authority_coordinate["authority_declaration_digest"]
        or value["record_declaration_set_digest"]
        != authority_coordinate["record_declaration_set_digest"]
        or type(value["corpus_revision"]) is not int
        or not 1 <= value["corpus_revision"] <= 9_007_199_254_740_991
    ):
        raise ErpSupabaseAuthorityUnavailable(
            "The ERP remote schema is unavailable or incompatible."
        )
    remote_declarations = value["record_declarations"]
    if (
        not isinstance(remote_declarations, Sequence)
        or isinstance(remote_declarations, str | bytes | bytearray)
        or len(remote_declarations) != len(declarations)
    ):
        raise ErpSupabaseAuthorityUnavailable(
            "The ERP remote schema is unavailable or incompatible."
        )
    normalized: list[dict[str, str]] = []
    for item in remote_declarations:
        if not isinstance(item, Mapping) or frozenset(item) != _DECLARATION_FIELDS:
            raise ErpSupabaseAuthorityUnavailable(
                "The ERP remote schema is unavailable or incompatible."
            )
        if type(item["record_type_id"]) is not str or type(item["declaration_digest"]) is not str:
            raise ErpSupabaseAuthorityUnavailable(
                "The ERP remote schema is unavailable or incompatible."
            )
        normalized.append(dict(item))
    if tuple(normalized) != declarations:
        raise ErpSupabaseAuthorityUnavailable(
            "The ERP remote schema is unavailable or incompatible."
        )


def _digest(field_name: str, value: Any) -> str:
    if (
        type(value) is not str
        or len(value) != 71
        or not value.startswith("sha256:")
        or any(character not in "0123456789abcdef" for character in value[7:])
    ):
        raise ErpSupabaseAdapterRejected(f"{field_name} is invalid.")
    return value


__all__ = (
    "ERP_EXTERNAL_AUTHORITY_CONTRACT_ID",
    "ERP_PLUGIN_ID",
    "ERP_SUPABASE_CONNECTION_TYPE_ID",
    "ERP_SUPABASE_PROVIDER_ID",
    "ERP_SUPABASE_SECRET_REQUIREMENT",
    "ErpSupabaseAdapter",
    "ErpSupabaseAdapterError",
    "ErpSupabaseAdapterRejected",
    "ErpSupabaseAuthorityUnavailable",
)
