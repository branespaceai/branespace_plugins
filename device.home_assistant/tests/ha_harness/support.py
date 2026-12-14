"""Shared test helpers: Core's own declaration parsing, a host-sealed provider
context (the fake vault), Core-equivalent response checks and a fake record
service with Core's per-call bounds."""

from __future__ import annotations

import hashlib
import json
import os
import socket
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from branespace.kernel.domain.capabilities.contract_encoding import canonical_json_bytes
from branespace.kernel.domain.domain_records.external_authority import (
    DomainRecordExternalAuthorityRequest,
    DomainRecordExternalAuthorityResponse,
    validate_domain_record_external_authority_response_for_request,
)
from branespace.kernel.domain.domain_records.external_authority_provider_context import (
    seal_domain_record_external_authority_provider_context,
)
from branespace.kernel.domain.extensions.domain_records import (
    domain_record_declaration_digest,
    domain_record_declaration_manifest_value,
    parse_domain_record_type_declarations,
    project_domain_record_text,
    validate_domain_record_document,
)
from branespace.kernel.domain.tools.agent.values.json_values import bounded_json_value

from ha_runtime.authority import HomeAssistantAuthority
from ha_runtime.provider import handle_home_assistant_authority
from ha_runtime.records import CONNECTION_TYPE_ID, PLUGIN_ID, PROVIDER_ID
from tests.ha_harness.fixtures import NOW, TOKEN

ROOT = Path(__file__).resolve().parents[2]
CORE = Path(
    os.environ.get("BRANESPACE_CORE_ROOT")
    or os.environ.get("BRANESPACE_CORE")
    or ROOT.parents[1] / "branespace"
)
DIGEST = "sha256:" + "a" * 64


def manifest() -> dict[str, Any]:
    return json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))


def parsed_declarations() -> dict[str, Any]:
    value = manifest()
    parsed = parse_domain_record_type_declarations(
        value["domain_record_types"],
        brane_types=value["brane_types"],
        relation_types=value["relation_types"],
        event_types=value["event_types"],
    )
    return {item.record_type_id: item for item in parsed}


def declarations() -> list[dict[str, str]]:
    return sorted(
        (
            {
                "record_type_id": type_id,
                "declaration_digest": domain_record_declaration_digest(PLUGIN_ID, item),
            }
            for type_id, item in parsed_declarations().items()
        ),
        key=lambda item: item["record_type_id"],
    )


def digest_of(record_type_id: str) -> str:
    return next(
        i["declaration_digest"] for i in declarations() if i["record_type_id"] == record_type_id
    )


@contextmanager
def provider_context(base_url: str, token: str = TOKEN) -> Iterator[Any]:
    """A real host-sealed provider context; the resolver plays the secret vault."""
    revealed: list[str] = []

    def resolver(name: str) -> str:
        if name != "access_token":
            raise KeyError(name)
        revealed.append(name)
        return token

    coordinate = {
        "declaring_plugin_id": PLUGIN_ID,
        "plugin_version": "0.2.0",
        "manifest_digest": DIGEST,
        "runtime_artifact_revision": DIGEST,
        "settings_revision": "1",
        "mode_id": "home_assistant",
        "provider_id": PROVIDER_ID,
        "provider_plugin_id": PLUGIN_ID,
        "data_egress_class": "user_owned_remote",
        "connection_type_id": CONNECTION_TYPE_ID,
        "connection_type_digest": DIGEST,
        "connection_binding_digest": DIGEST,
        "authority_declaration_digest": DIGEST,
        "record_declaration_set_digest": DIGEST,
    }
    control = seal_domain_record_external_authority_provider_context(
        authority_coordinate=coordinate,
        record_declarations=declarations(),
        connection_settings={"base_url": base_url},
        secret_resolver=resolver,
    )
    with control as context:
        yield context


def loopback_resolver(*_args: Any, **_kwargs: Any) -> list[tuple[Any, ...]]:
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 0))]


def authority(**options: Any) -> HomeAssistantAuthority:
    return HomeAssistantAuthority(clock=lambda: float(NOW), transport_options=options)


def request(operation: str, record_type_id: str | None = None, **fields: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"schema_version": 1, "operation": operation}
    if record_type_id is not None:
        payload |= {
            "record_type_id": record_type_id,
            "declaration_digest": digest_of(record_type_id),
        }
    return payload | fields


def call(fake: Any, payload: Mapping[str, Any], **options: Any) -> dict[str, Any]:
    """One authority call through the provider handler, validated as Core validates it."""
    exact = DomainRecordExternalAuthorityRequest.from_payload(payload)
    with provider_context(fake.base_url) as context:
        result = authority(**options).execute(exact.payload, context)
    response = DomainRecordExternalAuthorityResponse.from_payload(result)
    validate_domain_record_external_authority_response_for_request(exact, response)
    core_projections(response.payload)
    return result


def handler_call(base_url: str, payload: Mapping[str, Any], token: str = TOKEN) -> Any:
    exact = DomainRecordExternalAuthorityRequest.from_payload(payload)
    with provider_context(base_url, token) as context:
        return handle_home_assistant_authority(exact, context)


def core_projections(payload: Mapping[str, Any]) -> list[tuple[str, str, str]]:
    """What Core does with every returned document: schema, digest and text projection."""
    parsed = parsed_declarations()
    rows = list(payload.get("records", ()))
    if payload.get("found"):
        rows.append(payload["record"])
    projected = []
    for row in rows:
        declaration = parsed[row["record_type_id"]]
        document = validate_domain_record_document(declaration, json.loads(row["document_json"]))
        envelope = {"record_schema_id": declaration.record_schema_id, "value": document}
        digest = "sha256:" + hashlib.sha256(canonical_json_bytes(envelope)).hexdigest()
        if digest != row["content_digest"]:
            raise AssertionError("content digest differs from Core's canonical digest")
        if canonical_json_bytes(json.loads(row["document_json"])).decode() != row["document_json"]:
            raise AssertionError("document_json is not Core-canonical")
        projected.append(project_domain_record_text(declaration, document))
    return projected


def documents(payload: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = list(payload.get("records", ()))
    if payload.get("found"):
        rows.append(payload["record"])
    return [json.loads(row["document_json"]) for row in rows]


class FakeRecordService:
    """Core's tool service shape for an external source, with Core's call bounds."""

    def __init__(self, fake: Any, **options: Any) -> None:
        self._fake = fake
        self._options = options
        self.calls: list[dict[str, Any]] = []
        self.receipt: Mapping[str, Any] | None = None
        self.largest_reply = 0

    def invoke(self, service_id: str, payload: Mapping[str, Any]) -> Mapping[str, Any]:
        if service_id != "domain.records.service.v1" or len(self.calls) >= 64:
            raise RuntimeError("tool_execution_service_unavailable")
        payload = bounded_json_value(payload, maximum_bytes=65_536)
        self.calls.append(dict(payload))
        result = self._dispatch(payload)
        self.largest_reply = max(self.largest_reply, len(canonical_json_bytes(result)))
        return bounded_json_value(result, maximum_bytes=65_536)

    def complete(self, receipt: Mapping[str, Any]) -> None:
        self.receipt = receipt

    def _dispatch(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        operation = payload["operation"]
        parsed = parsed_declarations()
        if operation == "describe":
            fields = {
                "record_type_id",
                "record_schema_id",
                "record_schema",
                "display",
                "semantic_fields",
            }
            return {
                "record_types": [
                    {"record_references": []}
                    | {
                        k: v
                        for k, v in domain_record_declaration_manifest_value(item).items()
                        if k in fields
                    }
                    for item in parsed.values()
                ]
            }
        record_type_id = payload["record_type_id"]
        extra = {key: payload[key] for key in ("limit", "cursor", "record_id") if key in payload}
        result = call(self._fake, request(operation, record_type_id, **extra), **self._options)
        if operation == "query":
            projected = core_projections(result)
            return {
                "record_type_id": record_type_id,
                "corpus_revision": result["corpus_revision"],
                "records": [
                    {
                        "record_id": row["record_id"],
                        "revision": row["revision"],
                        "lifecycle_state": row["lifecycle_state"],
                        "label": text[0],
                        "summary": text[1],
                    }
                    for row, text in zip(result["records"], projected, strict=True)
                ],
                "next_cursor": result.get("cursor"),
            }
        if not result["found"]:
            return {"record": None}
        row = result["record"]
        label, summary, _semantic = core_projections(result)[0]
        return {
            "record": {
                "record_id": row["record_id"],
                "revision": row["revision"],
                "lifecycle_state": row["lifecycle_state"],
                "label": label,
                "summary": summary,
                "record_type_id": record_type_id,
                "version_brane_id": row["version_brane_id"],
                "document": json.loads(row["document_json"]),
                "corpus_revision": result["corpus_revision"],
            }
        }


class ToolRequest:
    def __init__(self, request_json: str) -> None:
        self.payload = {"schema_version": 1, "request_json": request_json}


def no_network_beyond_loopback() -> Callable[[], None]:
    """An audit hook refusing any socket connection outside loopback during tests."""
    import ipaddress
    import sys

    def hook(event: str, arguments: tuple[Any, ...]) -> None:
        if event != "socket.connect":
            return
        address = arguments[1]
        if isinstance(address, tuple) and address:
            host = str(address[0])
            try:
                if ipaddress.ip_address(host.partition("%")[0]).is_loopback:
                    return
            except ValueError:
                pass
            raise RuntimeError("tests may contact loopback only")

    sys.addaudithook(hook)
    return lambda: None


__all__ = (
    "CORE",
    "ROOT",
    "FakeRecordService",
    "ToolRequest",
    "authority",
    "call",
    "core_projections",
    "declarations",
    "digest_of",
    "documents",
    "handler_call",
    "loopback_resolver",
    "manifest",
    "no_network_beyond_loopback",
    "parsed_declarations",
    "provider_context",
    "request",
)
