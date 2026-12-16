from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from erp_dml.contracts import CONTRACT_DIGEST  # noqa: E402
from erp_dml.contracts import package as dml_package  # noqa: E402

MANIFEST_PATH = ROOT / "plugin.json"
VERSION = "0.4.1"
PLUGIN_ID = "ai.branespace.erp.simple"
MAX_SAFE_INTEGER = 9_007_199_254_740_991


def text(*, minimum: int = 0, maximum: int) -> dict[str, Any]:
    value: dict[str, Any] = {"type": "string", "maxLength": maximum}
    if minimum:
        value["minLength"] = minimum
    return value


def choice(*values: str) -> dict[str, Any]:
    return {"type": "string", "enum": list(values)}


def integer(*, minimum: int = 0, maximum: int = MAX_SAFE_INTEGER) -> dict[str, Any]:
    return {"type": "integer", "minimum": minimum, "maximum": maximum}


def tags() -> dict[str, Any]:
    return {
        "type": "array",
        "items": {"type": "string", "minLength": 1, "maxLength": 64},
        "maxItems": 16,
    }


def reference() -> dict[str, Any]:
    return {"type": "string", "minLength": 36, "maxLength": 36}


RECORDS: tuple[dict[str, Any], ...] = (
    {
        "stem": "business_partner",
        "singular": "business partner",
        "plural": "Business partners",
        "description": "A customer, supplier, or dual-role trading partner.",
        "label": "name",
        "summary": ("partner_code", "role", "status", "country"),
        "semantic": (
            "name",
            "partner_code",
            "role",
            "status",
            "country",
            "payment_terms",
            "notes",
        ),
        "properties": {
            "name": text(minimum=1, maximum=160),
            "partner_code": text(minimum=1, maximum=64),
            "role": choice("customer", "supplier", "both"),
            "status": choice("active", "on_hold", "inactive"),
            "country": text(maximum=120),
            "email": text(maximum=254),
            "phone": text(maximum=64),
            "payment_terms": text(maximum=160),
            "notes": text(maximum=4096),
            "tags": tags(),
        },
        "required": ("name", "partner_code", "role", "status"),
        "controls": {
            "name": ("Partner name", "text"),
            "partner_code": ("Partner code", "text"),
            "role": ("Partner role", "select"),
            "status": ("Status", "select"),
            "country": ("Country", "text"),
            "email": ("Email", "email"),
            "phone": ("Phone", "tel"),
            "payment_terms": ("Payment terms", "text"),
            "notes": ("Notes", "multiline_text"),
            "tags": ("Tags", "tags"),
        },
        "references": (),
    },
    {
        "stem": "item",
        "singular": "item",
        "plural": "Items",
        "description": "A stocked product or service offered or purchased by the business.",
        "label": "name",
        "summary": ("sku", "item_kind", "category", "status"),
        "semantic": (
            "name",
            "sku",
            "item_kind",
            "unit_of_measure",
            "category",
            "status",
            "notes",
        ),
        "properties": {
            "name": text(minimum=1, maximum=160),
            "sku": text(minimum=1, maximum=64),
            "item_kind": choice("stock", "service"),
            "unit_of_measure": choice("each", "hour", "kilogram", "meter", "liter"),
            "category": text(maximum=120),
            "status": choice("active", "on_hold", "discontinued"),
            "currency": text(minimum=3, maximum=3),
            "standard_cost_minor": integer(),
            "sales_price_minor": integer(),
            "reorder_point": integer(maximum=1_000_000_000),
            "notes": text(maximum=4096),
            "tags": tags(),
        },
        "required": (
            "name",
            "sku",
            "item_kind",
            "unit_of_measure",
            "status",
            "currency",
            "standard_cost_minor",
            "sales_price_minor",
            "reorder_point",
        ),
        "controls": {
            "name": ("Item name", "text"),
            "sku": ("SKU", "text"),
            "item_kind": ("Item kind", "select"),
            "unit_of_measure": ("Unit of measure", "select"),
            "category": ("Category", "text"),
            "status": ("Status", "select"),
            "currency": ("Currency code", "text"),
            "standard_cost_minor": ("Standard cost (minor units)", "integer"),
            "sales_price_minor": ("Sales price (minor units)", "integer"),
            "reorder_point": ("Reorder point", "integer"),
            "notes": ("Notes", "multiline_text"),
            "tags": ("Tags", "tags"),
        },
        "references": (),
    },
    {
        "stem": "warehouse",
        "singular": "warehouse",
        "plural": "Warehouses",
        "description": "A physical or logical inventory location.",
        "label": "name",
        "summary": ("warehouse_code", "city", "country", "status"),
        "semantic": ("name", "warehouse_code", "city", "country", "status", "notes"),
        "properties": {
            "name": text(minimum=1, maximum=160),
            "warehouse_code": text(minimum=1, maximum=64),
            "city": text(maximum=120),
            "country": text(maximum=120),
            "status": choice("active", "on_hold", "inactive"),
            "notes": text(maximum=4096),
        },
        "required": ("name", "warehouse_code", "status"),
        "controls": {
            "name": ("Warehouse name", "text"),
            "warehouse_code": ("Warehouse code", "text"),
            "city": ("City", "text"),
            "country": ("Country", "text"),
            "status": ("Status", "select"),
            "notes": ("Notes", "multiline_text"),
        },
        "references": (),
    },
    {
        "stem": "stock_position",
        "singular": "stock position",
        "plural": "Inventory",
        "description": "The recorded quantity of one item at one warehouse.",
        "label": "position_name",
        "summary": ("bin_code", "status", "last_count_date"),
        "semantic": ("position_name", "bin_code", "status", "last_count_date", "notes"),
        "properties": {
            "position_name": text(minimum=1, maximum=160),
            "item_id": reference(),
            "warehouse_id": reference(),
            "bin_code": text(maximum=64),
            "quantity_on_hand": integer(maximum=1_000_000_000),
            "reorder_point": integer(maximum=1_000_000_000),
            "status": choice("available", "on_hold", "inactive"),
            "last_count_date": text(maximum=10),
            "notes": text(maximum=4096),
        },
        "required": (
            "position_name",
            "item_id",
            "warehouse_id",
            "quantity_on_hand",
            "reorder_point",
            "status",
        ),
        "controls": {
            "position_name": ("Position name", "text"),
            "item_id": ("Item", "record_reference"),
            "warehouse_id": ("Warehouse", "record_reference"),
            "bin_code": ("Bin code", "text"),
            "quantity_on_hand": ("Quantity on hand", "integer"),
            "reorder_point": ("Reorder point", "integer"),
            "status": ("Status", "select"),
            "last_count_date": ("Last count date (YYYY-MM-DD)", "text"),
            "notes": ("Notes", "multiline_text"),
        },
        "references": (
            ("item_id", "erp.item.v1", "erp.stock_position.version.has_item"),
            (
                "warehouse_id",
                "erp.warehouse.v1",
                "erp.stock_position.version.has_warehouse",
            ),
        ),
    },
    {
        "stem": "order",
        "singular": "order",
        "plural": "Orders",
        "description": "A purchase or sales order header for one business partner.",
        "label": "order_number",
        "summary": ("order_kind", "order_date", "due_date", "status", "currency"),
        "semantic": (
            "order_number",
            "order_kind",
            "order_date",
            "due_date",
            "status",
            "currency",
            "owner",
            "notes",
        ),
        "properties": {
            "order_number": text(minimum=1, maximum=64),
            "partner_id": reference(),
            "order_kind": choice("purchase", "sales"),
            "order_date": text(minimum=1, maximum=10),
            "due_date": text(maximum=10),
            "status": choice("draft", "approved", "in_progress", "fulfilled", "cancelled"),
            "currency": text(minimum=3, maximum=3),
            "owner": text(maximum=160),
            "notes": text(maximum=4096),
            "tags": tags(),
        },
        "required": (
            "order_number",
            "partner_id",
            "order_kind",
            "order_date",
            "status",
            "currency",
        ),
        "controls": {
            "order_number": ("Order number", "text"),
            "partner_id": ("Business partner", "record_reference"),
            "order_kind": ("Order kind", "select"),
            "order_date": ("Order date (YYYY-MM-DD)", "text"),
            "due_date": ("Due date (YYYY-MM-DD)", "text"),
            "status": ("Status", "select"),
            "currency": ("Currency code", "text"),
            "owner": ("Owner", "text"),
            "notes": ("Notes", "multiline_text"),
            "tags": ("Tags", "tags"),
        },
        "references": (
            (
                "partner_id",
                "erp.business_partner.v1",
                "erp.order.version.has_business_partner",
            ),
        ),
    },
    {
        "stem": "order_line",
        "singular": "order line",
        "plural": "Order lines",
        "description": "One item and quantity belonging to an order.",
        "label": "description",
        "summary": ("status",),
        "semantic": ("description", "status", "notes"),
        "properties": {
            "description": text(minimum=1, maximum=240),
            "order_id": reference(),
            "item_id": reference(),
            "warehouse_id": reference(),
            "line_number": integer(minimum=1, maximum=1_000_000),
            "quantity": integer(minimum=1, maximum=1_000_000_000),
            "unit_price_minor": integer(),
            "status": choice("open", "fulfilled", "cancelled"),
            "notes": text(maximum=4096),
        },
        "required": (
            "description",
            "order_id",
            "item_id",
            "line_number",
            "quantity",
            "unit_price_minor",
            "status",
        ),
        "controls": {
            "description": ("Description", "text"),
            "order_id": ("Order", "record_reference"),
            "item_id": ("Item", "record_reference"),
            "warehouse_id": ("Warehouse", "record_reference"),
            "line_number": ("Line number", "integer"),
            "quantity": ("Quantity", "integer"),
            "unit_price_minor": ("Unit price (minor units)", "integer"),
            "status": ("Status", "select"),
            "notes": ("Notes", "multiline_text"),
        },
        "references": (
            ("order_id", "erp.order.v1", "erp.order_line.version.has_order"),
            ("item_id", "erp.item.v1", "erp.order_line.version.has_item"),
            (
                "warehouse_id",
                "erp.warehouse.v1",
                "erp.order_line.version.has_warehouse",
            ),
        ),
    },
    {
        "stem": "invoice",
        "singular": "invoice",
        "plural": "Invoices",
        "description": "An issued or draft amount due from a business partner.",
        "label": "invoice_number",
        "summary": ("invoice_date", "due_date", "status", "currency"),
        "semantic": (
            "invoice_number",
            "invoice_date",
            "due_date",
            "status",
            "currency",
            "notes",
        ),
        "properties": {
            "invoice_number": text(minimum=1, maximum=64),
            "partner_id": reference(),
            "order_id": reference(),
            "invoice_date": text(minimum=1, maximum=10),
            "due_date": text(maximum=10),
            "status": choice("draft", "issued", "part_paid", "paid", "void"),
            "currency": text(minimum=3, maximum=3),
            "total_minor": integer(),
            "notes": text(maximum=4096),
        },
        "required": (
            "invoice_number",
            "partner_id",
            "invoice_date",
            "status",
            "currency",
            "total_minor",
        ),
        "controls": {
            "invoice_number": ("Invoice number", "text"),
            "partner_id": ("Business partner", "record_reference"),
            "order_id": ("Order", "record_reference"),
            "invoice_date": ("Invoice date (YYYY-MM-DD)", "text"),
            "due_date": ("Due date (YYYY-MM-DD)", "text"),
            "status": ("Status", "select"),
            "currency": ("Currency code", "text"),
            "total_minor": ("Total (minor units)", "integer"),
            "notes": ("Notes", "multiline_text"),
        },
        "references": (
            (
                "partner_id",
                "erp.business_partner.v1",
                "erp.invoice.version.has_business_partner",
            ),
            ("order_id", "erp.order.v1", "erp.invoice.version.has_order"),
        ),
    },
    {
        "stem": "payment",
        "singular": "payment",
        "plural": "Payments",
        "description": "A payment recorded against one invoice.",
        "label": "payment_reference",
        "summary": ("payment_date", "method", "status"),
        "semantic": ("payment_reference", "payment_date", "method", "status", "notes"),
        "properties": {
            "payment_reference": text(minimum=1, maximum=96),
            "invoice_id": reference(),
            "payment_date": text(minimum=1, maximum=10),
            "amount_minor": integer(),
            "method": choice("transfer", "card", "cash", "other"),
            "status": choice("pending", "settled", "reversed"),
            "notes": text(maximum=4096),
        },
        "required": (
            "payment_reference",
            "invoice_id",
            "payment_date",
            "amount_minor",
            "method",
            "status",
        ),
        "controls": {
            "payment_reference": ("Payment reference", "text"),
            "invoice_id": ("Invoice", "record_reference"),
            "payment_date": ("Payment date (YYYY-MM-DD)", "text"),
            "amount_minor": ("Amount (minor units)", "integer"),
            "method": ("Method", "select"),
            "status": ("Status", "select"),
            "notes": ("Notes", "multiline_text"),
        },
        "references": (("invoice_id", "erp.invoice.v1", "erp.payment.version.has_invoice"),),
    },
)


def declaration(record: dict[str, Any]) -> dict[str, Any]:
    stem = record["stem"]
    value: dict[str, Any] = {
        "record_type_id": f"erp.{stem}.v1",
        "stable_brane_type": f"erp.{stem}",
        "version_brane_type": f"erp.{stem}.version",
        "has_version_relation_type": f"erp.{stem}.has_version",
        "version_content_relation_type": f"erp.{stem}.version.has_content_object",
        "created_event_type": f"erp.{stem}.created",
        "replaced_event_type": f"erp.{stem}.replaced",
        "tombstoned_event_type": f"erp.{stem}.tombstoned",
        "record_schema_id": f"erp.{stem}.record.v1",
        "record_schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": record["properties"],
            "required": list(record["required"]),
        },
        "display": {
            "label_field": f"/{record['label']}",
            "summary_fields": [f"/{item}" for item in record["summary"]],
        },
        "semantic_fields": [f"/{item}" for item in record["semantic"]],
    }
    if record["references"]:
        value["record_references"] = [
            {
                "field": field,
                "target_record_type_id": target,
                "relation_type": relation,
            }
            for field, target, relation in record["references"]
        ]
    return value


def presentations(record: dict[str, Any]) -> list[dict[str, Any]]:
    record_type_id = f"erp.{record['stem']}.v1"
    presentation_id = f"erp.{record['stem']}.presentation"
    fields = [
        {"name": name, "label": label, "control": control}
        for name, (label, control) in record["controls"].items()
    ]
    singular = record["singular"]
    return [
        {
            "id": f"{presentation_id}.create.v1",
            "domain_record_type_id": record_type_id,
            "operation": "create",
            "title": f"Create {singular}",
            "description": record["description"],
            "fields": fields,
            "action_label": f"Create {singular}",
        },
        {
            "id": f"{presentation_id}.read.v1",
            "domain_record_type_id": record_type_id,
            "operation": "read",
            "title": f"{singular.capitalize()} details",
            "description": f"Review the current {singular} record.",
            "fields": fields,
        },
        {
            "id": f"{presentation_id}.update.v1",
            "domain_record_type_id": record_type_id,
            "operation": "update",
            "title": f"Update {singular}",
            "description": f"Replace the current {singular} fields.",
            "fields": fields,
            "action_label": f"Save {singular}",
        },
        {
            "id": f"{presentation_id}.delete.v1",
            "domain_record_type_id": record_type_id,
            "operation": "delete",
            "title": f"Remove {singular}",
            "description": f"Remove this {singular} from active ERP results.",
            "action_label": f"Remove {singular}",
            "confirmation": (
                f"Remove this {singular} from active ERP results? "
                "Its append-only history remains for integrity."
            ),
        },
    ]


def build_manifest() -> dict[str, Any]:
    declarations = [declaration(record) for record in RECORDS]
    brane_types = [
        identity
        for item in declarations
        for identity in (item["stable_brane_type"], item["version_brane_type"])
    ]
    relation_types = [
        identity
        for item in declarations
        for identity in (
            item["has_version_relation_type"],
            item["version_content_relation_type"],
            *(reference["relation_type"] for reference in item.get("record_references", ())),
        )
    ]
    event_types = [
        identity
        for item in declarations
        for identity in (
            item["created_event_type"],
            item["replaced_event_type"],
            item["tombstoned_event_type"],
        )
    ]
    all_presentations = [item for record in RECORDS for item in presentations(record)]
    semantic_facets = [
        {
            "facet_id": f"erp.{record['stem']}.{field}.text.v1",
            "stable_brane_type": f"erp.{record['stem']}",
            "version_brane_type": f"erp.{record['stem']}.version",
            "has_version_relation_type": f"erp.{record['stem']}.has_version",
            "material_kind": "text",
            "material_selector": f"/{field}",
            "representation_recipe_id": "semantic.text.field_utf8_nfkc.v1",
            "presentable_source_relation_type": f"erp.{record['stem']}.has_version",
        }
        for record in RECORDS
        for field in record["semantic"]
    ]
    runtime_artifacts = [
        "erp_remote_authority.py",
        "erp_relevance_constants.py",
        "erp_supabase_adapter.py",
        "erp_supabase_relevance.py",
        "erp_supabase_transport.py",
        "web/simple_erp.js",
        "web/simple_erp.css",
        "web/contextual.js",
        "web/contextual.css",
        "web/query_result.js",
        "web/query_result.css",
        "supabase/config.toml",
        "supabase/functions/_shared/erp_semantic_runtime.ts",
        "supabase/functions/_shared/erp_semantic_query_loop.ts",
        "supabase/functions/_shared/erp_semantic_work_loop.ts",
        "supabase/functions/erp-semantic-query/index.ts",
        "supabase/functions/erp-semantic-readiness/index.ts",
        "supabase/functions/erp-semantic-worker/index.ts",
        "supabase/migrations/20260901100001_create_remote_domain_record_authority_v1.sql",
        "supabase/migrations/20260904000001_add_semantic_relevance_v1.sql",
        "supabase/migrations/20260925182810_contextual_views_release.sql",
    ]
    manifest = {
        "id": PLUGIN_ID,
        "name": "Simple ERP",
        "version": VERSION,
        "type": "feature",
        "entrypoints": {"python": "erp_remote_authority:register"},
        "capabilities": {
            "provides": [
                {
                    "name": "domain.records.external_authority",
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": "ai.branespace.core.domain_records",
                            "contract_id": "domain.records.external_authority.v1",
                            "contract_digest": (
                                "sha256:cd4afa70d0d3e3e1216df2231a26f78f43e919317a11c953b27edcd7077100b8"
                            ),
                        }
                    ],
                },
                {
                    "name": "relevance.query",
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": "ai.branespace.core.relevance",
                            "contract_id": "relevance.query.v1",
                            "contract_digest": (
                                "sha256:5d33a2c6edb14239c1c714bb8f8f69e5f4d925a419b1482236c314f622364323"
                            ),
                        }
                    ],
                },
            ],
            "requires": [],
        },
        "brane_types": brane_types,
        "relation_types": relation_types,
        "event_types": event_types,
        "projections": [],
        "streams": [],
        "migrations": [],
        "settings_schema": {
            "type": "object",
            "additionalProperties": False,
            "properties": {"storage_mode": {"type": "string", "enum": ["local", "supabase"]}},
            "required": ["storage_mode"],
        },
        "connection_types": [
            {
                "id": "ai.branespace.erp.simple.connection.supabase",
                "display_name": "Simple ERP Supabase",
                "aliases": ["erp_supabase"],
                "settings_schema": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {"project_url": {"type": "string"}},
                    "required": ["project_url"],
                },
                "secret_requirements": {
                    "secret_key": {
                        "kind": "api_key",
                        "required": True,
                        "display_name": "Secret API key",
                    }
                },
                "advertised_roles": ["domain.records.external_authority", "relevance.query"],
                "default_recommended": True,
            }
        ],
        "runtime_artifacts": runtime_artifacts,
        "provider_runtime_artifacts": [
            {
                "provider_id": "ai.branespace.erp.simple.supabase_relevance",
                "capability_name": "relevance.query",
                "artifact_paths": [
                    "erp_remote_authority.py",
                    "erp_relevance_constants.py",
                    "erp_supabase_adapter.py",
                    "erp_supabase_relevance.py",
                    "erp_supabase_transport.py",
                    "supabase/config.toml",
                    "supabase/functions/_shared/erp_semantic_runtime.ts",
                    "supabase/functions/_shared/erp_semantic_query_loop.ts",
                    "supabase/functions/_shared/erp_semantic_work_loop.ts",
                    "supabase/functions/erp-semantic-query/index.ts",
                    "supabase/functions/erp-semantic-readiness/index.ts",
                    "supabase/functions/erp-semantic-worker/index.ts",
                    "supabase/migrations/20260904000001_add_semantic_relevance_v1.sql",
                    "supabase/migrations/20260925182810_contextual_views_release.sql",
                ],
            }
        ],
        "semantic_facets": semantic_facets,
        "relevance_routes": [
            {"authority_mode_id": "local", "kind": "host_local_projection"},
            {
                "authority_mode_id": "supabase",
                "kind": "authority_local_provider",
                "provider_id": "ai.branespace.erp.simple.supabase_relevance",
                "connection_type_id": "ai.branespace.erp.simple.connection.supabase",
                "query_mode": "authority_query",
            },
        ],
        "domain_record_authority": {
            "selector_setting": "/storage_mode",
            "default_mode": "local",
            "modes": [
                {"id": "local", "kind": "core_local"},
                {
                    "id": "supabase",
                    "kind": "external_provider",
                    "provider_id": "ai.branespace.erp.simple.supabase",
                    "connection_type_id": "ai.branespace.erp.simple.connection.supabase",
                },
            ],
        },
        "domain_record_types": declarations,
        "domain_record_presentations": all_presentations,
        "view_types": [
            {
                "view_type_id": "erp.simple.workspace.view.v1",
                "title": "Simple ERP",
                "description": (
                    "Manage partners, items, warehouses, inventory, orders, invoices, and payments."
                ),
                "script_path": "web/simple_erp.js",
                "style_path": "web/simple_erp.css",
                "record_access": [
                    {
                        "record_type_id": f"erp.{record['stem']}.v1",
                        "operations": [
                            "query",
                            "present_create",
                            "present_update",
                            "present_delete",
                        ],
                    }
                    for record in RECORDS
                ],
            },
            {
                "view_type_id": "erp.simple.stock_position.contextual.v1",
                "title": "Inventory planning",
                "description": "Review stock availability and replenishment estimates.",
                "script_path": "web/contextual.js",
                "style_path": "web/contextual.css",
                "record_access": [
                    {
                        "record_type_id": "erp.stock_position.v1",
                        "operations": ["read", "propose_update"],
                    }
                ],
                "bridge_version": 3,
                "placement": "contextual",
                "subject_access": [
                    {"kind": "domain_record", "record_type_id": "erp.stock_position.v1"}
                ],
            },
        ],
    }

    artifacts = [
        "erp_dml/__init__.py",
        "erp_dml/contracts.py",
        "erp_dml/language.py",
        "erp_dml/operations.py",
        "erp_dml/presentation.py",
        "supabase/migrations/20260926221900_plugin_dml_release.sql",
        "supabase/migrations/20260927095401_relevance_cosine_contract.sql",
        "supabase/migrations/20261216000001_query_result_release.sql",
    ]
    manifest["runtime_artifacts"].extend(artifacts)
    manifest["provider_runtime_artifacts"][0]["artifact_paths"].extend(artifacts)
    contract = dml_package()
    reference = {
        "steward_plugin_id": PLUGIN_ID,
        "contract_id": contract["contract_id"],
        "contract_digest": CONTRACT_DIGEST,
    }
    manifest["capabilities"]["contracts"] = [contract]
    manifest["capabilities"]["provides"].append(
        {
            "name": contract["capability_name"],
            "risk_class": "high",
            "contract_references": [reference],
        }
    )
    manifest["view_types"].append(
        {
            "view_type_id": "erp.simple.query_result.contextual.v1",
            "title": "ERP query chart",
            "description": "Explore the returned ERP rows in an interactive chart and sortable table.",
            "script_path": "web/query_result.js",
            "style_path": "web/query_result.css",
            "bridge_version": 4,
            "placement": "contextual",
            "record_access": [],
            "operation_access": [],
            "tool_result_access": {
                "provider_id": PLUGIN_ID + ".dml",
                "capability_name": contract["capability_name"],
                "contract_reference": reference,
                "response_field": "presentation_json",
            },
        }
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(build_manifest(), indent=2, ensure_ascii=False) + "\n"
    if args.check:
        return 0 if MANIFEST_PATH.read_text(encoding="utf-8") == rendered else 1
    MANIFEST_PATH.write_text(rendered, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
