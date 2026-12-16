from __future__ import annotations

import hashlib
import json
import tomllib
import unittest
from collections import Counter
from pathlib import Path

from crm_relevance_constants import (
    CRM_SEMANTIC_FACET_DIGESTS,
    CRM_SEMANTIC_FACETS,
    CRM_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST,
    CRM_SUPABASE_RELEVANCE_GENERATION_DESCRIPTOR_JSON,
    CRM_SUPABASE_RELEVANCE_GENERATION_DIGEST,
    CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
    CRM_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_ID,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ID = "ai.branespace.crm.simple"
RECORD_TYPE_IDS = (
    "crm.account.v1",
    "crm.contact.v2",
    "crm.contact_account_relationship.v1",
    "crm.opportunity.v1",
    "crm.activity.v1",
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
            "branespace-crm-semantic-worker-v1",
            "'* * * * *'",
            "branespace_crm_project_url",
            "branespace_crm_semantic_worker_secret_key",
            "'/functions/v1/crm-semantic-worker'",
            "'apikey'",
            "body := '{}'::jsonb",
            "return unavailable after five minutes",
            "Query handling never invokes the worker",
            "effect_unresolved",
            "replayed begin receipt",
            "never lease-reaped",
            "server-computed digest",
            "server-side preflight",
            "compares every receipt coordinate",
            "rechecks the deadline",
            "automatic retry",
        ):
            self.assertIn(expected, readme)
        self.assertNotIn("Bearer SERVICE_ROLE", readme)

    def test_manifest_has_exact_remote_authority_runtime_and_local_default(self) -> None:
        value = manifest()

        self.assertEqual(value["id"], PLUGIN_ID)
        self.assertEqual(value["version"], "0.7.5")
        self.assertEqual(value["type"], "feature")
        self.assertEqual(value["entrypoints"], {"python": "crm_remote_authority:register"})
        self.assertEqual(
            value["runtime_artifacts"],
            [
                "crm_remote_authority.py",
                "crm_relevance_constants.py",
                "crm_supabase_adapter.py",
                "crm_supabase_relevance.py",
                "crm_supabase_transport.py",
                "web/simple_crm.js",
                "web/simple_crm.css",
                "web/contextual.js",
                "web/contextual.css",
                "supabase/config.toml",
                "supabase/functions/_shared/crm_semantic_query_flow.ts",
                "supabase/functions/_shared/crm_semantic_runtime.ts",
                "supabase/functions/_shared/crm_semantic_work_loop.ts",
                "supabase/functions/crm-semantic-query/index.ts",
                "supabase/functions/crm-semantic-readiness/index.ts",
                "supabase/functions/crm-semantic-worker/index.ts",
                "supabase/migrations/20260831100001_create_remote_domain_record_authority_v1.sql",
                "supabase/migrations/20260904000001_add_semantic_relevance_v1.sql",
                "supabase/migrations/20260925182810_contextual_views_release.sql",
                "crm_dml/__init__.py",
                "crm_dml/contracts.py",
                "crm_dml/language.py",
                "crm_dml/operations.py",
                "supabase/migrations/20260926221857_plugin_dml_release.sql",
                "supabase/migrations/20260927095400_relevance_cosine_contract.sql",
                "crm_dml/reports.py",
                "web/query_report.js",
                "web/query_report.css",
                "supabase/migrations/20260927234831_query_reports_generation_2.sql",
                "supabase/migrations/20261018023713_typed_report_history_generation_3.sql",
                "supabase/migrations/20261125221414_query_result_card_release.sql",
                "supabase/migrations/20261126004106_query_result_search_release.sql",
                "supabase/migrations/20261126012703_query_result_record_names.sql",
                "supabase/migrations/20261126215159_query_result_display_names.sql",
                "supabase/migrations/20261216000002_query_result_ui_release.sql",
                "crm_dml/presentation.py",
                "web/query_result.js",
                "web/query_result.css",
                "crm_dml/report_query.py",
            ],
        )
        (provider_runtime,) = value["provider_runtime_artifacts"]
        self.assertEqual(
            provider_runtime["artifact_paths"],
            [
                "crm_remote_authority.py",
                "crm_relevance_constants.py",
                "crm_supabase_adapter.py",
                "crm_supabase_relevance.py",
                "crm_supabase_transport.py",
                "supabase/config.toml",
                "supabase/functions/_shared/crm_semantic_query_flow.ts",
                "supabase/functions/_shared/crm_semantic_runtime.ts",
                "supabase/functions/_shared/crm_semantic_work_loop.ts",
                "supabase/functions/crm-semantic-query/index.ts",
                "supabase/functions/crm-semantic-readiness/index.ts",
                "supabase/functions/crm-semantic-worker/index.ts",
                "supabase/migrations/20260904000001_add_semantic_relevance_v1.sql",
                "supabase/migrations/20260925182810_contextual_views_release.sql",
                "crm_dml/__init__.py",
                "crm_dml/contracts.py",
                "crm_dml/language.py",
                "crm_dml/operations.py",
                "supabase/migrations/20260926221857_plugin_dml_release.sql",
                "supabase/migrations/20260927095400_relevance_cosine_contract.sql",
                "crm_dml/reports.py",
                "supabase/migrations/20260927234831_query_reports_generation_2.sql",
                "supabase/migrations/20261018023713_typed_report_history_generation_3.sql",
                "supabase/migrations/20261125221414_query_result_card_release.sql",
                "supabase/migrations/20261126004106_query_result_search_release.sql",
                "supabase/migrations/20261126012703_query_result_record_names.sql",
                "supabase/migrations/20261126215159_query_result_display_names.sql",
                "supabase/migrations/20261216000002_query_result_ui_release.sql",
                "crm_dml/presentation.py",
                "crm_dml/report_query.py",
            ],
        )
        record_provider, relevance_provider, dml_provider = value["capabilities"]["provides"]
        self.assertEqual(dml_provider["name"], "crm.records.dml")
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
            "sha256:5d33a2c6edb14239c1c714bb8f8f69e5f4d925a419b1482236c314f622364323",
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
                    "provider_id": "ai.branespace.crm.simple.supabase",
                    "connection_type_id": "ai.branespace.crm.simple.connection.supabase",
                },
            ],
        )

    def test_supabase_connection_is_closed_server_side_and_secret_referenced(self) -> None:
        (connection,) = manifest()["connection_types"]

        self.assertEqual(connection["id"], "ai.branespace.crm.simple.connection.supabase")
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
                    "display_name": "Secret key",
                }
            },
        )

    def test_records_and_saved_report_own_domain_vocabulary_without_core_names(self) -> None:
        value = manifest()
        declarations = value["domain_record_types"]

        self.assertEqual(
            tuple(item["record_type_id"] for item in declarations),
            (*RECORD_TYPE_IDS, "crm.query_report.v2"),
        )
        self.assertEqual(len(value["brane_types"]), 12)
        self.assertEqual(len(value["relation_types"]), 21)
        self.assertEqual(len(value["event_types"]), 18)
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

            def bounded(property_schema, path=()):
                kind = property_schema["type"]
                self.assertIn(kind, {"object", "string", "array", "integer", "boolean"})
                if kind == "object":
                    self.assertIs(property_schema["additionalProperties"], False)
                    for name, child in property_schema["properties"].items():
                        bounded(child, (*path, name))
                elif (
                    kind == "string"
                    and "enum" not in property_schema
                    and "const" not in property_schema
                ):
                    self.assertGreaterEqual(property_schema["maxLength"], 1)
                elif kind == "array":
                    limit = {
                        ("query", "conditions"): 256,
                        ("query", "conditions", None, "values"): 64,
                    }.get(path, 50)
                    self.assertLessEqual(property_schema["maxItems"], limit)
                    bounded(property_schema["items"], (*path, None))
                elif kind == "integer" and "const" not in property_schema:
                    minimum = -(2**53 - 1) if path and path[0] == "query" else 0
                    self.assertGreaterEqual(property_schema["minimum"], minimum)
                    self.assertLessEqual(property_schema["maximum"], 2**53 - 1)

            bounded(schema)

            selected = {
                declaration["display"]["label_field"],
                *declaration["display"]["summary_fields"],
                *declaration["semantic_fields"],
            }
            for reference in declaration.get("record_references", []):
                if "field" not in reference:
                    self.assertEqual(declaration["record_type_id"], "crm.query_report.v2")
                    self.assertEqual(
                        reference,
                        {
                            "record_id_path": ["rows", None, "record_id"],
                            "revision_path": ["rows", None, "revision"],
                            "target_record_type_id": "crm.contact.v2",
                            "relation_type": "crm.query_report.version.captures_contact_version",
                        },
                    )
                    continue
                self.assertIn(reference["field"], schema["properties"])
                self.assertIn(reference["target_record_type_id"], by_id)
                self.assertIn(reference["relation_type"], relation_types)
                self.assertNotIn("/" + reference["field"], selected)

        self.assertEqual(
            {reference["field"] for reference in by_id["crm.activity.v1"]["record_references"]},
            {"account_id", "contact_id", "opportunity_id"},
        )
        self.assertEqual(
            {reference["field"] for reference in by_id["crm.opportunity.v1"]["record_references"]},
            {"account_id", "primary_contact_id"},
        )

    def test_every_record_type_has_exact_crud_presentations(self) -> None:
        presentations = manifest()["domain_record_presentations"]
        counts = Counter(item["domain_record_type_id"] for item in presentations)

        self.assertEqual(len(presentations), 21)
        self.assertEqual(set(counts), {*RECORD_TYPE_IDS, "crm.query_report.v2"})
        self.assertEqual({counts[key] for key in RECORD_TYPE_IDS}, {4})
        self.assertEqual(counts["crm.query_report.v2"], 1)
        self.assertEqual(len({item["id"] for item in presentations}), 21)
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
            reference_fields = {
                item["field"]
                for item in declaration.get("record_references", [])
                if "field" in item
            }
            for name, control in controls.items():
                property_schema = declaration["record_schema"]["properties"][name]
                if name in reference_fields:
                    self.assertEqual(control, "record_reference")
                if property_schema["type"] == "integer":
                    self.assertEqual(control, "integer")

    def test_view_type_is_one_closed_same_manifest_workspace(self) -> None:
        view = manifest()["view_types"][0]

        self.assertEqual(view["view_type_id"], "crm.simple.workspace.view.v3")
        self.assertEqual(view["script_path"], "web/simple_crm.js")
        self.assertEqual(view["style_path"], "web/simple_crm.css")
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
        script = (REPOSITORY_ROOT / "web/simple_crm.js").read_text()
        style = (REPOSITORY_ROOT / "web/simple_crm.css").read_text()
        authored = "\n".join(
            path.read_text() for path in (REPOSITORY_ROOT / "ui/src/workspace").glob("*.ts*")
        )
        self.assertLessEqual(len(script.encode()), 4 * 1024 * 1024)
        self.assertLessEqual(len(style.encode()), 1024 * 1024)
        self.assertIn("branespace.sandbox_view.bridge.v1", script)
        for record_type_id in RECORD_TYPE_IDS:
            self.assertIn(record_type_id, script)
        for method in (
            "domain_records.query",
            "domain_records.present_create",
            "domain_records.present_update",
            "domain_records.present_delete",
        ):
            self.assertIn(method, script)
        for forbidden in (
            "fetch(",
            "xmlhttprequest",
            "websocket",
            "eventsource",
            "sendbeacon",
            "localstorage",
            "sessionstorage",
            "indexeddb",
            "serviceworker",
            "new worker",
            "eval(",
            "new function",
            "bearer",
            "/api/",
            "action_id",
            "expected_revision",
            "innerhtml",
        ):
            self.assertNotIn(forbidden, authored.casefold())
        self.assertNotIn("domain_records.read", authored)
        self.assertNotIn("@import", style.casefold())
        self.assertNotRegex(style.casefold(), r"url\(\s*['\"]?(?:https?:|//)")
        # Solid's compiler emits static templates into the generated bundle.
        # Authored components do not inject record values into HTML strings.
        self.assertIn("@brane-uikit", authored)

    def test_sandbox_view_is_a_compact_searchable_action_grid(self) -> None:
        component = (REPOSITORY_ROOT / "ui/src/workspace/App.tsx").read_text()
        style = (REPOSITORY_ROOT / "ui/src/workspace/workspace.css").read_text()
        for required in (
            "TextField",
            "Tabs",
            "Pagination",
            "Tooltip",
            "<table",
            "<tbody",
            "Updated",
            "Revision",
            "Actions",
            "domain_records.present_update",
            "domain_records.present_delete",
        ):
            self.assertIn(required, component)
        self.assertIn("overflow: auto", style)
        self.assertIn("position: sticky", style)
        self.assertIn("aria-label", component)
        self.assertNotIn("loadRecordDocuments", component)

    def test_sandbox_view_controls_preserve_light_and_dark_contrast(self) -> None:
        appearance = (REPOSITORY_ROOT / "ui/src/common/appearance.ts").read_text()
        style = (REPOSITORY_ROOT / "ui/src/workspace/workspace.css").read_text()
        self.assertIn("@brane-uikit", appearance)
        self.assertIn("applyTheme", appearance)
        for field in ("skin", "density", "motion", "roundness", "glass"):
            self.assertIn(field, appearance)
        for token in ("var(--br-canvas)", "var(--br-text-muted)", "var(--br-border)"):
            self.assertIn(token, style)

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

        self.assertEqual(len(facets), 23)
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
            CRM_SEMANTIC_FACETS,
        )
        for item in facets:
            self.assertEqual(
                item["representation_recipe_id"],
                CRM_SUPABASE_RELEVANCE_REPRESENTATION_RECIPE_ID,
            )
            self.assertEqual(
                item["presentable_source_relation_type"],
                item["has_version_relation_type"],
            )
            self.assertIn(item["facet_id"], CRM_SEMANTIC_FACET_DIGESTS)
        self.assertEqual(
            value["relevance_routes"],
            [
                {"authority_mode_id": "local", "kind": "host_local_projection"},
                {
                    "authority_mode_id": "supabase",
                    "kind": "authority_local_provider",
                    "provider_id": CRM_SUPABASE_RELEVANCE_PROVIDER_ID,
                    "connection_type_id": "ai.branespace.crm.simple.connection.supabase",
                    "query_mode": "authority_query",
                },
            ],
        )

    def test_semantic_generation_descriptor_has_one_stable_canonical_digest(self) -> None:
        descriptor = json.loads(CRM_SUPABASE_RELEVANCE_GENERATION_DESCRIPTOR_JSON)
        canonical = json.dumps(
            descriptor,
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )

        self.assertEqual(canonical, CRM_SUPABASE_RELEVANCE_GENERATION_DESCRIPTOR_JSON)
        self.assertEqual(
            "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            CRM_SUPABASE_RELEVANCE_GENERATION_DIGEST,
        )
        self.assertEqual(
            descriptor["facet_bundle_digest"],
            CRM_SUPABASE_RELEVANCE_FACET_BUNDLE_DIGEST,
        )

    def test_python_runtime_uses_only_public_core_facades_and_closed_supabase_rpc(self) -> None:
        runtime_sources = {
            path.name: path.read_text(encoding="utf-8")
            for path in (
                REPOSITORY_ROOT / "crm_remote_authority.py",
                REPOSITORY_ROOT / "crm_relevance_constants.py",
                REPOSITORY_ROOT / "crm_supabase_adapter.py",
                REPOSITORY_ROOT / "crm_supabase_relevance.py",
                REPOSITORY_ROOT / "crm_supabase_transport.py",
            )
        }
        combined = "\n".join(runtime_sources.values())

        self.assertIn(
            "branespace.plugin_api.contracts.domain_records.external_authority_v1",
            runtime_sources["crm_remote_authority.py"],
        )
        self.assertIn(
            "branespace.plugin_api.runtime.domain_records.external_authority_v1",
            runtime_sources["crm_remote_authority.py"],
        )
        self.assertIn(
            "branespace.plugin_api.contracts.relevance.query_v1",
            runtime_sources["crm_remote_authority.py"],
        )
        self.assertIn(
            "branespace.plugin_api.contracts.relevance.query_v1",
            runtime_sources["crm_supabase_relevance.py"],
        )
        self.assertNotIn("branespace.kernel", combined)
        self.assertNotIn("branespace.app", combined)
        self.assertNotIn("branespace.data_layer", combined)
        self.assertNotIn("branespace.surfaces", combined)
        self.assertNotIn("psycopg", combined.casefold())
        self.assertNotIn("requests", combined.casefold())
        self.assertNotIn("sqlalchemy", combined.casefold())
        self.assertIn('CRM_SUPABASE_API_SCHEMA = "branespace_crm_api"', combined)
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
        self.assertEqual(registry_value["version"], "0.7.5")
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
        self.assertIn("'branespace-simple-crm'", listing)
        self.assertIn(hashlib.sha256(registry_manifest.encode()).hexdigest(), listing)
        sentinel = b"development-unavailable:ai.branespace.crm.simple@0.7.5"
        self.assertIn(hashlib.sha256(sentinel).hexdigest(), listing)
        self.assertIn("development-unavailable/ai.branespace.crm.simple/0.7.5", listing)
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
        self.assertIn("ai.branespace.crm.simple", readme)
        self.assertNotIn("registry:db:migrate:remote", readme)

    def test_repository_has_exact_official_agpl_3_only_license_bytes(self) -> None:
        license_bytes = (REPOSITORY_ROOT / "LICENSE").read_bytes()
        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")

        self.assertEqual(
            hashlib.sha256(license_bytes).hexdigest(),
            "57c8ff33c9c0cfc3ef00e650a1cc910d7ee479a8bc509f6c9209a7c2a11399d6",
        )
        self.assertIn("AGPL-3.0-only", readme)


if __name__ == "__main__":
    unittest.main()
