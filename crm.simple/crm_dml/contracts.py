"""One plugin-stewarded logical DML contract and its conservative Agent policy."""

from __future__ import annotations

PLUGIN_ID = "ai.branespace.crm.simple"
CAPABILITY = "crm.records.dml"
PROVIDER_ID = PLUGIN_ID + ".dml"
CONTRACT_DIGEST = "sha256:194128b44423cf3f6a23f10b54b0d6193d5fe9feb9f698b02475e581e6363d1b"
PUBLIC_NAME = "crm_dml"
RECORD_TYPES = (
    "crm.account.v1",
    "crm.contact.v2",
    "crm.contact_account_relationship.v1",
    "crm.opportunity.v1",
    "crm.activity.v1",
    "crm.query_report.v2",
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
    "General Simple CRM logical-record data operations. Pass a JSON statement, not SQL. "
    'Start with {"operation":"schema"} to discover declared types, fields, references and syntax. '
    "Operations: schema/select/insert/update/delete/report. Use report when the user explicitly "
    "asks to save an interactive CRM contact report or chart; this writes a historical snapshot "
    "of a bounded contact selection. Plain select stays read-only and automatically offers "
    "an interactive chart/table of its returned window in the particles panel. Report supports contacts only; "
    'example: {"operation":"report","title":"Contact cohort","query_description":"Requested '
    'contacts","select":{"record_type_id":"crm.contact.v2","limit":50}}. '
    "Select supports and/or/not, typed comparisons, "
    "case/diacritic-folded text and declared-reference dot paths. Follow next continuations before "
    "claiming exhaustive results; ordering is within each bounded scan window. Update replaces "
    "one complete document using expected_revision; delete is logical. Never repeat an uncertain "
    "mutation. Account billing city describes the organization, not a contact's hometown."
)


def package() -> dict:
    def schema(role, name, maximum):
        return {
            "schema_id": f"{CAPABILITY}.{role}.v1",
            "schema_language": "branespace.closed_json_schema.v1",
            "schema": {
                "type": "object",
                "properties": {
                    "schema_version": {"type": "integer", "const": 1},
                    name: {"type": "string", "minLength": 1, "maxLength": maximum},
                },
                "required": ["schema_version", name],
                "additionalProperties": False,
            },
        }

    return {
        "contract_id": CAPABILITY + ".v4",
        "capability_name": CAPABILITY,
        "semantic_profile": {
            "profile_id": CAPABILITY + ".semantics.v4",
            "media_type": "text/markdown;charset=utf-8",
            "document": (
                "One bounded logical_record_dml.v1 statement for activated same-plugin records. "
                "Schema discovery exposes declared metadata; select scans at most 50 active "
                "records per window through authoritative reads with exact corpus revision. "
                "Predicates, outgoing reference traversal and window ordering are plugin owned. "
                "Insert, full replacement update and logical deletion use host-owned canonical "
                "CRUD and exact expected revisions. Neither SQL nor raw database access is "
                "supported. All operations carry write-risk per-operation approval. "
                "No mutation is retried; incomplete scans and uncertain effects remain explicit. "
                "An explicit report operation saves one bounded historical contact selection "
                "as crm.query_report.v2 with typed query facts and exact retained-version references "
                "using canonical create; ordinary select has no effect. "
                "Captured coverage and source revisions are historical, not an atomic live query. "
                "Reports cannot be inserted or replaced directly by this tool. "
                "Successful SELECT also returns a bounded presentation_json snapshot for an "
                "opt-in installed tool-result view; empty string for other operations. This "
                "changes no CRM records. Snapshot coverage and omitted columns are explicit."
            ),
        },
        "request_schema": schema("request", "statement_json", 32_768),
        "response_schema": {
            **schema("response", "result_json", 65_536),
            "schema_id": CAPABILITY + ".response.v2",
            "schema": {
                "type": "object",
                "properties": {
                    "schema_version": {"type": "integer", "const": 1},
                    "result_json": {"type": "string", "minLength": 1, "maxLength": 65_536},
                    "presentation_json": {"type": "string", "maxLength": 32_768},
                },
                "required": ["schema_version", "result_json", "presentation_json"],
                "additionalProperties": False,
            },
        },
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
                                "operations": (
                                    ["describe", "query", "read", "create", "tombstone"]
                                    if record_type == "crm.query_report.v2"
                                    else [
                                        "describe",
                                        "query",
                                        "read",
                                        "create",
                                        "replace",
                                        "tombstone",
                                    ]
                                ),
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
