from __future__ import annotations

import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path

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


class ManifestContractTests(unittest.TestCase):
    def test_manifest_has_no_backend_entrypoint_and_exact_sandbox_assets(self) -> None:
        value = manifest()

        self.assertEqual(value["id"], PLUGIN_ID)
        self.assertEqual(value["version"], "0.2.0")
        self.assertEqual(value["type"], "feature")
        self.assertEqual(value["entrypoints"], {})
        self.assertEqual(
            value["runtime_artifacts"],
            ["web/simple_crm.js", "web/simple_crm.css"],
        )
        self.assertEqual(value["capabilities"], {"provides": [], "requires": []})
        self.assertEqual(value["migrations"], [])
        self.assertEqual(value["settings_schema"], {})

    def test_five_record_types_own_all_domain_vocabulary_without_core_names(self) -> None:
        value = manifest()
        declarations = value["domain_record_types"]

        self.assertEqual(
            tuple(item["record_type_id"] for item in declarations),
            RECORD_TYPE_IDS,
        )
        self.assertEqual(len(value["brane_types"]), 10)
        self.assertEqual(len(value["relation_types"]), 18)
        self.assertEqual(len(value["event_types"]), 15)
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

        self.assertEqual(len(presentations), 20)
        self.assertEqual(set(counts), set(RECORD_TYPE_IDS))
        self.assertEqual(set(counts.values()), {4})
        self.assertEqual(len({item["id"] for item in presentations}), 20)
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

        self.assertEqual(view["view_type_id"], "crm.simple.workspace.view.v2")
        self.assertEqual(view["script_path"], "web/simple_crm.js")
        self.assertEqual(view["style_path"], "web/simple_crm.css")
        self.assertEqual(
            tuple(item["record_type_id"] for item in view["record_access"]),
            RECORD_TYPE_IDS,
        )
        expected = [
            "query",
            "read",
            "present_create",
            "present_update",
            "present_delete",
        ]
        for access in view["record_access"]:
            self.assertEqual(access["operations"], expected)

    def test_sandbox_assets_are_bounded_self_contained_and_use_only_closed_bridge(self) -> None:
        script_path = REPOSITORY_ROOT / "web" / "simple_crm.js"
        style_path = REPOSITORY_ROOT / "web" / "simple_crm.css"
        script_bytes = script_path.read_bytes()
        style_bytes = style_path.read_bytes()
        script = script_bytes.decode("utf-8")
        style = style_bytes.decode("utf-8")

        self.assertLessEqual(len(script_bytes), 4 * 1024 * 1024)
        self.assertLessEqual(len(style_bytes), 1024 * 1024)
        self.assertIn("branespace.sandbox_view.bridge.v1", script)
        self.assertIn("crm.simple.workspace.view.v2", script)
        for record_type_id in RECORD_TYPE_IDS:
            self.assertIn(record_type_id, script)
        self.assertIn("RECORD_REQUEST_TIMEOUT_MS = 30000", script)
        self.assertIn("PRESENTATION_REQUEST_TIMEOUT_MS = 31 * 60 * 1000", script)
        for method in (
            "domain_records.query",
            "domain_records.read",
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
        self.assertIn("connected through the bounded branespace record bridge", lowered)
        style_lowered = style.casefold()
        for forbidden in ("@import", "url(", "http://", "https://"):
            self.assertNotIn(forbidden, style_lowered)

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
            "route",
            "handler",
        ):
            self.assertNotIn(forbidden, serialized.casefold())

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
        self.assertEqual(registry_value["trust"], "sandbox-only")
        self.assertIn(registry_manifest, listing)
        self.assertIn("'branespace-simple-crm'", listing)
        self.assertIn(hashlib.sha256(registry_manifest.encode()).hexdigest(), listing)
        sentinel = b"development-unavailable:ai.branespace.crm.simple@0.2.0"
        self.assertIn(hashlib.sha256(sentinel).hexdigest(), listing)
        self.assertIn("development-unavailable/ai.branespace.crm.simple/0.2.0", listing)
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
