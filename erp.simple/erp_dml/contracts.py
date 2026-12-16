"""One plugin-stewarded logical DML contract and its conservative Agent policy."""

from __future__ import annotations

from .language import COUNT_GUIDANCE

PLUGIN_ID = "ai.branespace.erp.simple"
CAPABILITY = "erp.records.dml"
PROVIDER_ID = PLUGIN_ID + ".dml"
CONTRACT_DIGEST = "sha256:078273c689f01a0c6a574c3f56fde36546cccd7e5e65703e6a5996004ed1c98a"
PUBLIC_NAME = "erp_dml"
RECORD_TYPES = (
    "erp.business_partner.v1",
    "erp.item.v1",
    "erp.warehouse.v1",
    "erp.stock_position.v1",
    "erp.order.v1",
    "erp.order_line.v1",
    "erp.invoice.v1",
    "erp.payment.v1",
)
POLICY = {
    "effect_floor": "non_idempotent_write",
    "data_egress_floor": "external_provider",
    "result_custody_class": "typed_private",
    "result_limit_class": "bounded_closed_json",
    "settlement_evidence_class": "contract_typed",
    "retry_class": "none",
    "network_policy_class": "none",
    "approval_class": "persistent_exact_tool",
    "operation_approval_class": "per_operation",
}
DESCRIPTION = (
    "Simple ERP record operations. Pass a JSON statement, not SQL. "
    'Use {"operation":"schema"} to discover types, fields, references and syntax. '
    "Operations include schema, select, insert, update and delete. "
    "Local select offers a read-only chart and table of returned rows in the particles panel. "
    f"{COUNT_GUIDANCE} "
    "Select supports and/or/not, typed comparisons, case/diacritic-folded text and declared "
    "reference dot paths. Ordering applies within each scan window. "
    "Update replaces one complete document using expected_revision. Delete is logical. "
    "Never repeat an uncertain mutation. Quantities and totals are stored fields. "
    "No posting, settlement or accounting engine is implied."
)


def package() -> dict:
    def schema(schema_id, **fields):
        return {
            "schema_id": f"{CAPABILITY}.{schema_id}",
            "schema_language": "branespace.closed_json_schema.v1",
            "schema": {
                "type": "object",
                "properties": {
                    "schema_version": {"type": "integer", "const": 1},
                    **fields,
                },
                "required": ["schema_version", *fields],
                "additionalProperties": False,
            },
        }

    return {
        "contract_id": CAPABILITY + ".v2",
        "capability_name": CAPABILITY,
        "semantic_profile": {
            "profile_id": CAPABILITY + ".semantics.v2",
            "media_type": "text/markdown;charset=utf-8",
            "document": (
                "One bounded logical_record_dml.v1 statement for activated same-plugin records. "
                "Schema discovery exposes declared metadata; select scans at most 50 active "
                "records per window through authoritative reads with exact corpus revision. "
                "Predicates, outgoing reference traversal and window ordering are plugin owned. "
                "Insert, full replacement update and logical deletion use host-owned canonical "
                "CRUD and exact expected revisions. Neither SQL nor raw database access is "
                "supported. All operations carry write-risk per-operation approval. "
                "Never retry a mutation. Incomplete scans and uncertain effects remain explicit. "
                "Only a successful select supplies presentation_json for a read-only local view "
                "of the returned window with its coverage, omitted columns and record labels. "
                "The model receives only result_json. All other operations return an empty "
                "presentation_json string."
            ),
        },
        "request_schema": schema(
            "request.v1",
            statement_json={"type": "string", "minLength": 1, "maxLength": 32_768},
        ),
        "response_schema": schema(
            "response.v2",
            result_json={"type": "string", "minLength": 1, "maxLength": 65_536},
            presentation_json={"type": "string", "maxLength": 32_768},
        ),
    }


def declaration() -> dict:
    return {
        "package": package(),
        "model_authorable_fields": ["statement_json"],
        "model_disclosable_fields": ["result_json"],
        "policy": POLICY,
        "execution_context": {
            "schema_id": "agent.tool.execution_context.v1",
            "schema_version": 1,
            "host_services": [
                {
                    "service_id": "domain.records.service.v1",
                    "scope": {
                        "record_access": [
                            {
                                "record_type_id": record_type,
                                "operations": [
                                    "describe",
                                    "query",
                                    "read",
                                    "create",
                                    "replace",
                                    "tombstone",
                                ],
                            }
                            for record_type in RECORD_TYPES
                        ],
                    },
                }
            ],
        },
    }


def register(context, handler) -> None:
    from branespace.plugin_api.runtime.agent_tool_contributions_v1 import (
        AgentToolContractFamily,
    )

    family = AgentToolContractFamily.from_declaration(declaration(), steward_plugin_id=PLUGIN_ID)
    coordinates = {
        name: family.policy.payload[name]
        for name in (
            "capability_name",
            "contract_steward_plugin_id",
            "contract_id",
            "contract_digest",
        )
    }
    context.declare_agent_tool_contract(family=family)
    context.provide_capability(
        provider_id=PROVIDER_ID,
        capability_name=CAPABILITY,
        risk_class="high",
        handler=handler,
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=PLUGIN_ID,
        contract_id=coordinates["contract_id"],
        contract_digest=coordinates["contract_digest"],
    )
    context.declare_agent_tool_policy(
        declaration=dict(POLICY)
        | coordinates
        | {
            "schema_id": "agent.tool.policy.v1",
            "schema_version": 1,
            "provider_id": PROVIDER_ID,
            "provider_plugin_id": PLUGIN_ID,
            "source_class": "typed_capability",
            "risk_floor": "high",
            "contract_policy_digest": family.policy.digest,
        }
    )
    context.declare_agent_tool_projection(
        declaration=coordinates
        | {
            "projection_id": PROVIDER_ID + ".agent_tool",
            "provider_id": PROVIDER_ID,
            "public_name": PUBLIC_NAME,
            "public_description": DESCRIPTION,
            "request_projection_digest": family.request_projection.digest,
            "response_projection_digest": family.response_projection.digest,
            "agent_tool_contract_policy_digest": family.policy.digest,
        }
    )
