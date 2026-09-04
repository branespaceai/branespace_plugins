from __future__ import annotations

import hashlib
import json
import tomllib
import unittest
from collections import Counter
from pathlib import Path

from erp_relevance_constants import (
    ERP_SEMANTIC_FACET_DIGESTS,
    ERP_SEMANTIC_FACETS,
    ERP_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST,
    ERP_SUPABASE_RELEVANCE_GENERATION_DESCRIPTOR_JSON,
    ERP_SUPABASE_RELEVANCE_GENERATION_DIGEST,
    ERP_SUPABASE_RELEVANCE_PROVIDER_ID,
    ERP_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_ID,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ID = "ai.branespace.erp.simple"
RECORD_TYPE_IDS = (
    "erp.business_partner.v1",
    "erp.item.v1",
    "erp.warehouse.v1",
    "erp.stock_position.v1",
    "erp.order.v1",
    "erp.order_line.v1",
    "erp.invoice.v1",
    "erp.payment.v1",
)
CRUD_OPERATIONS = {"create", "read", "update", "delete"}


def manifest() -> dict[str, object]:
    return json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))


def contrast_ratio(first: str, second: str) -> float:
    def luminance(value: str) -> float:
        channels = [int(value[index : index + 2], 16) / 255 for index in (1, 3, 5)]
        linear = [
            channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4
            for channel in channels
        ]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    lighter, darker = sorted((luminance(first), luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


class ManifestContractTests(unittest.TestCase):
    def test_release_version_is_consistent_across_package_and_documentation(self) -> None:
        value = manifest()
        package = tomllib.loads((REPOSITORY_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")

        self.assertEqual(package["project"]["version"], value["version"])
        self.assertIn(f"Version {value['version']}", readme)

    def test_worker_maintenance_has_exact_supabase_cron_and_vault_recipe(self) -> None:
        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")

        for expected in (
            "branespace-erp-semantic-worker-v1",
            "'* * * * *'",
            "branespace_erp_project_url",
            "branespace_erp_semantic_worker_secret_key",
            "'/functions/v1/erp-semantic-worker'",
            "'apikey'",
            "body := '{}'::jsonb",
            "return unavailable after five minutes",
            "Query handling never invokes the worker",
        ):
            self.assertIn(expected, readme)
        self.assertNotIn("Bearer SERVICE_ROLE", readme)

    def test_manifest_has_exact_remote_authority_runtime_and_local_default(self) -> None:
        value = manifest()

        self.assertEqual(value["id"], PLUGIN_ID)
        self.assertEqual(value["version"], "0.2.0")
        self.assertEqual(value["type"], "feature")
        self.assertEqual(value["entrypoints"], {"python": "erp_remote_authority:register"})
        self.assertEqual(
            value["runtime_artifacts"],
            [
                "erp_remote_authority.py",
                "erp_relevance_constants.py",
                "erp_supabase_adapter.py",
                "erp_supabase_relevance.py",
                "erp_supabase_transport.py",
                "web/simple_erp.js",
                "web/simple_erp.css",
                "supabase/config.toml",
                "supabase/functions/_shared/erp_semantic_runtime.ts",
                "supabase/functions/_shared/erp_semantic_query_loop.ts",
                "supabase/functions/_shared/erp_semantic_work_loop.ts",
                "supabase/functions/erp-semantic-query/index.ts",
                "supabase/functions/erp-semantic-readiness/index.ts",
                "supabase/functions/erp-semantic-worker/index.ts",
                "supabase/migrations/20260901100001_create_remote_domain_record_authority_v1.sql",
                "supabase/migrations/20260904000001_add_semantic_relevance_v1.sql",
            ],
        )
        self.assertEqual(
            value["provider_runtime_artifacts"],
            [
                {
                    "provider_id": ERP_SUPABASE_RELEVANCE_PROVIDER_ID,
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
                    ],
                }
            ],
        )
        record_provider, relevance_provider = value["capabilities"]["provides"]
        self.assertEqual(record_provider["name"], "domain.records.external_authority")
        self.assertEqual(record_provider["risk_class"], "high")
        self.assertEqual(relevance_provider["name"], "relevance.query")
        self.assertEqual(relevance_provider["risk_class"], "high")
        self.assertEqual(value["capabilities"]["requires"], [])
        (reference,) = record_provider["contract_references"]
        self.assertEqual(reference["steward_plugin_id"], "ai.branespace.core.domain_records")
        self.assertEqual(reference["contract_id"], "domain.records.external_authority.v1")
        self.assertEqual(
            reference["contract_digest"],
            "sha256:cd4afa70d0d3e3e1216df2231a26f78f43e919317a11c953b27edcd7077100b8",
        )
        (reference,) = relevance_provider["contract_references"]
        self.assertEqual(reference["steward_plugin_id"], "ai.branespace.core.relevance")
        self.assertEqual(reference["contract_id"], "relevance.query.v1")
        self.assertEqual(
            reference["contract_digest"],
            "sha256:8eb345326571fa669fed6f2c7fc12a6bae2bb333453e53a21daed10397ebf078",
        )
        self.assertEqual(value["migrations"], [])
        settings = value["settings_schema"]
        self.assertIs(settings["additionalProperties"], False)
        self.assertEqual(settings["required"], ["storage_mode"])
        self.assertEqual(
            settings["properties"]["storage_mode"],
            {"type": "string", "enum": ["local", "supabase"]},
        )
        authority = value["domain_record_authority"]
        self.assertEqual(authority["selector_setting"], "/storage_mode")
        self.assertEqual(authority["default_mode"], "local")
        self.assertEqual(
            authority["modes"],
            [
                {"id": "local", "kind": "core_local"},
                {
                    "id": "supabase",
                    "kind": "external_provider",
                    "provider_id": "ai.branespace.erp.simple.supabase",
                    "connection_type_id": "ai.branespace.erp.simple.connection.supabase",
                },
            ],
        )

    def test_supabase_connection_is_closed_server_side_and_secret_referenced(self) -> None:
        (connection,) = manifest()["connection_types"]

        self.assertEqual(connection["id"], "ai.branespace.erp.simple.connection.supabase")
        self.assertEqual(
            connection["advertised_roles"],
            ["domain.records.external_authority", "relevance.query"],
        )
        self.assertTrue(connection["default_recommended"])
        self.assertEqual(
            connection["settings_schema"],
            {
                "type": "object",
                "additionalProperties": False,
                "properties": {"project_url": {"type": "string"}},
                "required": ["project_url"],
            },
        )
        self.assertEqual(
            connection["secret_requirements"],
            {
                "secret_key": {
                    "kind": "api_key",
                    "required": True,
                    "display_name": "Secret API key",
                }
            },
        )

    def test_eight_record_types_own_all_domain_vocabulary_without_core_names(self) -> None:
        value = manifest()
        declarations = value["domain_record_types"]

        self.assertEqual(
            tuple(item["record_type_id"] for item in declarations),
            RECORD_TYPE_IDS,
        )
        self.assertEqual(len(value["brane_types"]), 16)
        self.assertEqual(len(value["relation_types"]), 25)
        self.assertEqual(len(value["event_types"]), 24)
        self.assertEqual(len(set(value["brane_types"])), len(value["brane_types"]))
        self.assertEqual(len(set(value["relation_types"])), len(value["relation_types"]))
        self.assertEqual(len(set(value["event_types"])), len(value["event_types"]))
        self.assertEqual(value["projections"], [])
        self.assertEqual(value["streams"], [])

        declared_branes = {
            role
            for declaration in declarations
            for role in (
                declaration["stable_brane_type"],
                declaration["version_brane_type"],
            )
        }
        declared_relations = {
            role
            for declaration in declarations
            for role in (
                declaration["has_version_relation_type"],
                declaration["version_content_relation_type"],
                *(
                    reference["relation_type"]
                    for reference in declaration.get("record_references", [])
                ),
            )
        }
        declared_events = {
            role
            for declaration in declarations
            for role in (
                declaration["created_event_type"],
                declaration["replaced_event_type"],
                declaration["tombstoned_event_type"],
            )
        }
        self.assertEqual(declared_branes, set(value["brane_types"]))
        self.assertEqual(declared_relations, set(value["relation_types"]))
        self.assertEqual(declared_events, set(value["event_types"]))

    def test_schemas_are_closed_bounded_and_references_are_same_manifest(self) -> None:
        declarations = manifest()["domain_record_types"]
        by_id = {item["record_type_id"]: item for item in declarations}
        relation_types = set(manifest()["relation_types"])

        for declaration in declarations:
            schema = declaration["record_schema"]
            self.assertEqual(schema["type"], "object")
            self.assertIs(schema["additionalProperties"], False)
            self.assertTrue(set(schema["required"]).issubset(schema["properties"]))
            self.assertGreaterEqual(len(schema["required"]), 1)
            for property_schema in schema["properties"].values():
                self.assertIn(property_schema["type"], {"string", "array", "integer"})
                if property_schema["type"] == "string" and "enum" not in property_schema:
                    self.assertGreaterEqual(property_schema["maxLength"], 1)
                if property_schema["type"] == "array":
                    self.assertLessEqual(property_schema["maxItems"], 16)
                    self.assertLessEqual(property_schema["items"]["maxLength"], 64)
                if property_schema["type"] == "integer":
                    self.assertGreaterEqual(property_schema["minimum"], 0)
                    self.assertLessEqual(property_schema["maximum"], 2**53 - 1)

            selected = {
                declaration["display"]["label_field"],
                *declaration["display"]["summary_fields"],
                *declaration["semantic_fields"],
            }
            for reference in declaration.get("record_references", []):
                self.assertIn(reference["field"], schema["properties"])
                self.assertIn(reference["target_record_type_id"], by_id)
                self.assertIn(reference["relation_type"], relation_types)
                self.assertNotIn("/" + reference["field"], selected)

        self.assertEqual(
            {reference["field"] for reference in by_id["erp.order_line.v1"]["record_references"]},
            {"order_id", "item_id", "warehouse_id"},
        )
        self.assertEqual(
            {reference["field"] for reference in by_id["erp.invoice.v1"]["record_references"]},
            {"partner_id", "order_id"},
        )

    def test_every_record_type_has_exact_crud_presentations(self) -> None:
        presentations = manifest()["domain_record_presentations"]
        counts = Counter(item["domain_record_type_id"] for item in presentations)

        self.assertEqual(len(presentations), 32)
        self.assertEqual(set(counts), set(RECORD_TYPE_IDS))
        self.assertEqual(set(counts.values()), {4})
        self.assertEqual(len({item["id"] for item in presentations}), 32)
        for record_type_id in RECORD_TYPE_IDS:
            operations = {
                item["operation"]
                for item in presentations
                if item["domain_record_type_id"] == record_type_id
            }
            self.assertEqual(operations, CRUD_OPERATIONS)

    def test_presentations_cover_required_fields_and_use_typed_controls(self) -> None:
        value = manifest()
        declarations = {item["record_type_id"]: item for item in value["domain_record_types"]}
        presentations = value["domain_record_presentations"]

        for presentation in presentations:
            declaration = declarations[presentation["domain_record_type_id"]]
            operation = presentation["operation"]
            if operation == "delete":
                self.assertNotIn("fields", presentation)
                self.assertIn("confirmation", presentation)
                continue
            fields = presentation["fields"]
            controls = {item["name"]: item["control"] for item in fields}
            self.assertEqual(len(controls), len(fields))
            self.assertTrue(set(controls).issubset(declaration["record_schema"]["properties"]))
            if operation in {"create", "update"}:
                self.assertTrue(set(declaration["record_schema"]["required"]).issubset(controls))
            reference_fields = {item["field"] for item in declaration.get("record_references", [])}
            for name, control in controls.items():
                property_schema = declaration["record_schema"]["properties"][name]
                if name in reference_fields:
                    self.assertEqual(control, "record_reference")
                if property_schema["type"] == "integer":
                    self.assertEqual(control, "integer")

    def test_view_type_is_one_closed_same_manifest_workspace(self) -> None:
        (view,) = manifest()["view_types"]

        self.assertEqual(view["view_type_id"], "erp.simple.workspace.view.v1")
        self.assertEqual(view["script_path"], "web/simple_erp.js")
        self.assertEqual(view["style_path"], "web/simple_erp.css")
        self.assertEqual(
            tuple(item["record_type_id"] for item in view["record_access"]),
            RECORD_TYPE_IDS,
        )
        expected = [
            "query",
            "present_create",
            "present_update",
            "present_delete",
        ]
        for access in view["record_access"]:
            self.assertEqual(access["operations"], expected)

    def test_sandbox_assets_are_bounded_self_contained_and_use_only_closed_bridge(self) -> None:
        script_path = REPOSITORY_ROOT / "web" / "simple_erp.js"
        style_path = REPOSITORY_ROOT / "web" / "simple_erp.css"
        script_bytes = script_path.read_bytes()
        style_bytes = style_path.read_bytes()
        script = script_bytes.decode("utf-8")
        style = style_bytes.decode("utf-8")

        self.assertLessEqual(len(script_bytes), 4 * 1024 * 1024)
        self.assertLessEqual(len(style_bytes), 1024 * 1024)
        self.assertIn("branespace.sandbox_view.bridge.v1", script)
        self.assertIn("erp.simple.workspace.view.v1", script)
        for record_type_id in RECORD_TYPE_IDS:
            self.assertIn(record_type_id, script)
        self.assertIn("RECORD_REQUEST_TIMEOUT_MS = 31000", script)
        self.assertIn("PRESENTATION_REQUEST_TIMEOUT_MS = 31 * 60 * 1000", script)
        for method in (
            "domain_records.query",
            "domain_records.present_create",
            "domain_records.present_update",
            "domain_records.present_delete",
        ):
            self.assertIn(method, script)
        lowered = script.casefold()
        for forbidden in (
            "fetch(",
            "xmlhttprequest",
            "websocket",
            "eventsource",
            "navigator.sendbeacon",
            "localstorage",
            "sessionstorage",
            "indexeddb",
            "serviceworker",
            "new worker",
            "eval(",
            "new function",
            "authorization",
            "bearer",
            "/api/",
            "action_id",
            "expected_revision",
        ):
            self.assertNotIn(forbidden, lowered)
        self.assertIn('setstatus("ready.", false)', lowered)
        self.assertNotIn("domain_records.read", lowered)
        style_lowered = style.casefold()
        for forbidden in ("@import", "url(", "http://", "https://"):
            self.assertNotIn(forbidden, style_lowered)

    def test_sandbox_view_is_a_compact_searchable_action_grid(self) -> None:
        script = (REPOSITORY_ROOT / "web" / "simple_erp.js").read_text(encoding="utf-8")
        style = (REPOSITORY_ROOT / "web" / "simple_erp.css").read_text(encoding="utf-8")
        lowered = script.casefold()

        self.assertIn('searchinput.type = "search"', lowered)
        self.assertIn('element("table", "erp-data-grid")', script)
        self.assertIn('element("tbody", "")', script)
        self.assertIn('gridCaption.textContent = typeValue.plural + " records"', script)
        self.assertIn('"Updated"', script)
        self.assertIn('"Revision"', script)
        self.assertIn('"Actions"', script)
        for heading in (
            "Code, role, status & country",
            "SKU, kind, category & status",
            "Code, city, country & status",
            "Bin, status & count date",
            "Kind, dates, status & currency",
            "Status",
            "Dates, status & currency",
            "Date, method & status",
        ):
            self.assertIn(f'summaryColumn: "{heading}"', script)
        self.assertNotIn("loadRecordDocuments", script)
        self.assertNotIn("READ_BATCH_SIZE", script)
        self.assertNotIn("gridColumnValue", script)
        self.assertIn('button("Edit", "erp-row-action erp-row-action--primary"', script)
        self.assertIn('button("Remove", "erp-row-action erp-row-action--danger"', script)
        self.assertIn("No loaded records match this search.", script)
        self.assertIn('visibleRecords.length + " of " + records.length', script)
        self.assertNotIn("trusted", lowered)
        self.assertNotIn("erp-detail-panel", lowered)
        self.assertNotIn("erp-record-button", lowered)
        self.assertIn(".erp-grid-scroll", style)
        self.assertIn('gridscroll.setattribute("role", "region")', lowered)
        self.assertIn('gridscroll.setattribute("aria-label", "scrollable erp records")', lowered)
        self.assertIn("gridscroll.tabindex = 0", lowered)
        self.assertNotIn("loadRecords(currentCursor", script)
        self.assertNotIn("loadRecords(previousCursors.pop()", script)
        self.assertIn("var departureCursor = currentCursor", script)
        self.assertIn('typeof commitHistory === "function"', script)
        self.assertIn("function restoreKeyboardFocus", script)
        self.assertIn("target = gridScroll", script)
        self.assertIn("loadRecords(null, true, refreshButton)", script)
        self.assertIn("overflow: auto", style)
        self.assertIn(".erp-grid-scroll:focus-visible", style)
        self.assertIn("height: 100dvh", style)
        self.assertIn("@media (max-width: 30rem)", style)
        self.assertIn("position: sticky", style)
        self.assertIn(".erp-row-actions", style)
        self.assertIn(".erp-row-action-group", style)

    def test_sandbox_view_controls_preserve_light_and_dark_contrast(self) -> None:
        style = (REPOSITORY_ROOT / "web" / "simple_erp.css").read_text(encoding="utf-8")
        required_pairs = (
            ("#087f8c", "#ffffff", 4.5),
            ("#718894", "#ffffff", 3.0),
            ("#0a6972", "#ffffff", 4.5),
            ("#688694", "#10232d", 3.0),
            ("#73dfe2", "#10232d", 3.0),
        )
        for foreground, background, minimum in required_pairs:
            self.assertIn(foreground, style)
            self.assertIn(background, style)
            self.assertGreaterEqual(contrast_ratio(foreground, background), minimum)

    def test_manifest_contains_no_inline_executable_or_transport_material(self) -> None:
        serialized = (REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8")

        for forbidden in (
            "javascript",
            "typescript",
            "<script",
            "<iframe",
            "http://",
            "https://",
            "component_url",
            "html",
            "handler",
        ):
            self.assertNotIn(forbidden, serialized.casefold())

    def test_semantic_facets_are_mode_independent_and_routes_are_exhaustive(self) -> None:
        value = manifest()
        facets = value["semantic_facets"]

        self.assertEqual(len(facets), 47)
        self.assertEqual(
            tuple(
                (
                    item["facet_id"],
                    item["stable_brane_type"],
                    item["version_brane_type"],
                    item["material_selector"],
                )
                for item in facets
            ),
            ERP_SEMANTIC_FACETS,
        )
        for item in facets:
            self.assertEqual(
                item["representation_recipe_id"],
                ERP_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_ID,
            )
            self.assertEqual(
                item["presentable_source_relation_type"],
                item["has_version_relation_type"],
            )
            self.assertIn(item["facet_id"], ERP_SEMANTIC_FACET_DIGESTS)
        self.assertEqual(
            value["relevance_routes"],
            [
                {"authority_mode_id": "local", "kind": "host_local_projection"},
                {
                    "authority_mode_id": "supabase",
                    "kind": "authority_local_provider",
                    "provider_id": ERP_SUPABASE_RELEVANCE_PROVIDER_ID,
                    "connection_type_id": "ai.branespace.erp.simple.connection.supabase",
                    "query_mode": "authority_query",
                },
            ],
        )

    def test_semantic_generation_descriptor_has_one_stable_canonical_digest(self) -> None:
        descriptor = json.loads(ERP_SUPABASE_RELEVANCE_GENERATION_DESCRIPTOR_JSON)
        canonical = json.dumps(
            descriptor,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )

        self.assertEqual(canonical, ERP_SUPABASE_RELEVANCE_GENERATION_DESCRIPTOR_JSON)
        self.assertEqual(
            "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            ERP_SUPABASE_RELEVANCE_GENERATION_DIGEST,
        )
        self.assertEqual(
            descriptor["facet_bundle_digest"],
            ERP_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST,
        )

    def test_python_runtime_uses_only_public_core_facades_and_closed_supabase_rpc(self) -> None:
        runtime_sources = {
            path.name: path.read_text(encoding="utf-8")
            for path in (
                REPOSITORY_ROOT / "erp_remote_authority.py",
                REPOSITORY_ROOT / "erp_relevance_constants.py",
                REPOSITORY_ROOT / "erp_supabase_adapter.py",
                REPOSITORY_ROOT / "erp_supabase_relevance.py",
                REPOSITORY_ROOT / "erp_supabase_transport.py",
            )
        }
        combined = "\n".join(runtime_sources.values())

        self.assertIn(
            "branespace.plugin_api.contracts.domain_records.external_authority_v1",
            runtime_sources["erp_remote_authority.py"],
        )
        self.assertIn(
            "branespace.plugin_api.contracts.relevance.query_v1",
            runtime_sources["erp_remote_authority.py"],
        )
        self.assertIn(
            "branespace.plugin_api.contracts.relevance.query_v1",
            runtime_sources["erp_supabase_relevance.py"],
        )
        self.assertIn(
            "branespace.plugin_api.runtime.domain_records.external_authority_v1",
            runtime_sources["erp_remote_authority.py"],
        )
        self.assertNotIn("branespace.kernel", combined)
        self.assertNotIn("branespace.app", combined)
        self.assertNotIn("branespace.data_layer", combined)
        self.assertNotIn("branespace.surfaces", combined)
        self.assertNotIn("psycopg", combined.casefold())
        self.assertNotIn("requests", combined.casefold())
        self.assertNotIn("sqlalchemy", combined.casefold())
        self.assertIn('ERP_SUPABASE_API_SCHEMA = "branespace_erp_api"', combined)
        for rpc in (
            "authority_status",
            "query_records",
            "read_record",
            "apply_record_command",
            "inspect_action",
            "semantic_snapshot",
        ):
            self.assertIn(f'"{rpc}"', combined)

    def test_local_registry_listing_is_metadata_only_and_exact(self) -> None:
        registry_manifest = (
            (REPOSITORY_ROOT / "registry" / "development-registry-manifest.json")
            .read_text(encoding="utf-8")
            .removesuffix("\n")
        )
        listing = (REPOSITORY_ROOT / "registry" / "development-listing.sql").read_text(
            encoding="utf-8"
        )
        registry_value = json.loads(registry_manifest)

        self.assertEqual(registry_value["id"], PLUGIN_ID)
        self.assertEqual(registry_value["version"], "0.2.0")
        self.assertEqual(registry_value["publisher"], "ai.branespace")
        self.assertEqual(registry_value["license"], "AGPL-3.0-only")
        self.assertEqual(registry_value["trust"], "trusted-native")
        self.assertEqual(
            registry_value["permissions"],
            [
                "backend.trusted-native",
                "domain.records.external-authority",
                "network.configured-supabase",
                "relevance.query.remote",
                "secrets.supabase",
            ],
        )
        self.assertIn(registry_manifest, listing)
        self.assertIn("'branespace-simple-erp'", listing)
        self.assertIn("'/icons/erp.svg'", listing)
        icon = (REPOSITORY_ROOT / "registry" / "erp.svg").read_text(encoding="utf-8")
        self.assertTrue(icon.startswith('<svg xmlns="http://www.w3.org/2000/svg"'))
        self.assertIn('viewBox="0 0 64 64"', icon)
        self.assertNotIn("<script", icon.casefold())
        self.assertIn(hashlib.sha256(registry_manifest.encode()).hexdigest(), listing)
        sentinel = b"development-unavailable:ai.branespace.erp.simple@0.2.0"
        self.assertIn(hashlib.sha256(sentinel).hexdigest(), listing)
        self.assertIn("development-unavailable/ai.branespace.erp.simple/0.2.0", listing)
        self.assertIn("'trusted-native'", listing)
        for permission in registry_value["permissions"]:
            self.assertIn(f"'{permission}'", listing)
        self.assertIn("Registry acquisition is unavailable", listing)
        self.assertIn("'prototype-unsigned'", listing)
        self.assertNotIn("'registry-signed'", listing)
        self.assertNotIn("'publisher-and-registry-signed'", listing)
        self.assertNotIn("BEGIN", listing)
        self.assertNotIn("COMMIT", listing)

        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("registry/development-listing.sql", readme)
        self.assertIn(
            "--plugin-source-root /Users/ivansivak/dev/projects/branespace_plugins",
            readme,
        )
        self.assertIn("ai.branespace.erp.simple", readme)
        self.assertNotIn("registry:db:migrate:remote", readme)

    def test_repository_has_exact_official_agpl_3_only_license_bytes(self) -> None:
        license_bytes = (REPOSITORY_ROOT / "LICENSE").read_bytes()
        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")

        self.assertEqual(
            hashlib.sha256(license_bytes).hexdigest(),
            "57c8ff33c9c0cfc3ef00e650a1cc910d7ee479a8bc509f6c9209a7c2a11399d6",
        )
        self.assertIn("AGPL-3.0-only", readme)
        expected = {
            "COPYRIGHT": "c1e3e4911dd6d7218257bb156f9f54d7b0ad80103217eb83144d002a797cd579",
            "LICENSING.md": "b44d754120b72103cbc92d7c1e8a8b413ea58f605ff065e981bcdd968c5bfde6",
            "NOTICE": "666ae43416381478c1aff5835178eb6bce932b82c66285886a669add436afc91",
            "LICENSES/AGPL-3.0-only.txt": "57c8ff33c9c0cfc3ef00e650a1cc910d7ee479a8bc509f6c9209a7c2a11399d6",
            "LICENSES/Apache-2.0.txt": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
        }
        for name, digest in expected.items():
            self.assertEqual(
                hashlib.sha256((REPOSITORY_ROOT / name).read_bytes()).hexdigest(),
                digest,
            )


if __name__ == "__main__":
    unittest.main()
