from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
PLUGIN_ID = "ai.branespace.crm.simple"
RECORD_TYPE_ID = "crm.contact.v1"
FIELD_NAMES = (
    "full_name",
    "email",
    "phone",
    "organization",
    "job_title",
    "lifecycle_stage",
    "notes",
    "tags",
)


def manifest() -> dict[str, object]:
    return json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))


class ManifestContractTests(unittest.TestCase):
    def test_manifest_has_no_backend_entrypoint_and_exact_sandbox_assets(self) -> None:
        value = manifest()

        self.assertEqual(value["id"], PLUGIN_ID)
        self.assertEqual(value["version"], "0.1.1")
        self.assertEqual(value["type"], "feature")
        self.assertEqual(value["entrypoints"], {})
        self.assertEqual(
            value["runtime_artifacts"],
            ["web/simple_crm.js", "web/simple_crm.css"],
        )
        self.assertEqual(value["capabilities"], {"provides": [], "requires": []})

    def test_domain_record_owns_exact_canonical_vocabulary(self) -> None:
        value = manifest()
        declaration = value["domain_record_types"][0]

        self.assertEqual(value["brane_types"], ["crm.contact", "crm.contact.version"])
        self.assertEqual(
            value["relation_types"],
            ["crm.contact.has_version", "crm.contact.version.has_content_object"],
        )
        self.assertEqual(
            value["event_types"],
            ["crm.contact.created", "crm.contact.replaced", "crm.contact.tombstoned"],
        )
        self.assertEqual(value["projections"], [])
        self.assertEqual(
            {
                declaration["stable_brane_type"],
                declaration["version_brane_type"],
            },
            set(value["brane_types"]),
        )
        self.assertEqual(
            {
                declaration["has_version_relation_type"],
                declaration["version_content_relation_type"],
            },
            set(value["relation_types"]),
        )
        self.assertEqual(
            {
                declaration["created_event_type"],
                declaration["replaced_event_type"],
                declaration["tombstoned_event_type"],
            },
            set(value["event_types"]),
        )

    def test_contact_schema_is_closed_bounded_and_requires_only_full_name(self) -> None:
        schema = manifest()["domain_record_types"][0]["record_schema"]

        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(tuple(schema["properties"]), FIELD_NAMES)
        self.assertEqual(schema["required"], ["full_name"])
        for name, field in schema["properties"].items():
            if name == "lifecycle_stage":
                self.assertEqual(
                    field,
                    {
                        "type": "string",
                        "enum": ["lead", "opportunity", "customer", "other"],
                    },
                )
            elif name == "tags":
                self.assertEqual(field["type"], "array")
                self.assertLessEqual(field["maxItems"], 16)
                self.assertLessEqual(field["items"]["maxLength"], 64)
            else:
                self.assertEqual(field["type"], "string")
                self.assertGreaterEqual(field["minLength"], 1)
                self.assertLessEqual(field["maxLength"], 4096)

    def test_display_and_semantic_selectors_minimize_contact_disclosure(self) -> None:
        declaration = manifest()["domain_record_types"][0]
        expected = ["/full_name", "/organization", "/job_title", "/lifecycle_stage"]

        self.assertEqual(declaration["display"]["label_field"], "/full_name")
        self.assertEqual(declaration["display"]["summary_fields"], expected[1:])
        self.assertEqual(declaration["semantic_fields"], expected)
        selected = json.dumps(
            {
                "display": declaration["display"],
                "semantic_fields": declaration["semantic_fields"],
            }
        )
        for private_field in ("email", "phone", "notes", "tags"):
            self.assertNotIn(private_field, selected)

    def test_four_presentations_cover_crud_exactly_once(self) -> None:
        presentations = manifest()["domain_record_presentations"]

        self.assertEqual(len(presentations), 4)
        self.assertEqual(
            {presentation["operation"] for presentation in presentations},
            {"create", "read", "update", "delete"},
        )
        self.assertEqual(
            {presentation["domain_record_type_id"] for presentation in presentations},
            {RECORD_TYPE_ID},
        )
        self.assertEqual(len({presentation["id"] for presentation in presentations}), 4)

    def test_presentation_shapes_and_controls_are_closed(self) -> None:
        presentations = {
            item["operation"]: item for item in manifest()["domain_record_presentations"]
        }
        expected_fields = {
            "full_name": "text",
            "email": "email",
            "phone": "tel",
            "organization": "text",
            "job_title": "text",
            "lifecycle_stage": "select",
            "notes": "multiline_text",
            "tags": "tags",
        }

        for operation in ("create", "read", "update"):
            fields = presentations[operation]["fields"]
            self.assertEqual(
                {field["name"]: field["control"] for field in fields},
                expected_fields,
            )
            for field in fields:
                self.assertEqual(set(field), {"name", "label", "control"})
        self.assertEqual(
            set(presentations["create"]),
            {
                "id",
                "domain_record_type_id",
                "operation",
                "title",
                "description",
                "fields",
                "action_label",
            },
        )
        self.assertEqual(
            set(presentations["read"]),
            {
                "id",
                "domain_record_type_id",
                "operation",
                "title",
                "description",
                "fields",
            },
        )
        self.assertEqual(set(presentations["update"]), set(presentations["create"]))
        self.assertEqual(
            set(presentations["delete"]),
            {
                "id",
                "domain_record_type_id",
                "operation",
                "title",
                "description",
                "action_label",
                "confirmation",
            },
        )

    def test_view_type_is_one_closed_same_manifest_contact_application(self) -> None:
        value = manifest()

        self.assertEqual(
            value["view_types"],
            [
                {
                    "view_type_id": "crm.simple.contacts.view.v1",
                    "title": "Simple CRM",
                    "description": "Browse local contacts and open trusted CRUD forms.",
                    "script_path": "web/simple_crm.js",
                    "style_path": "web/simple_crm.css",
                    "record_access": [
                        {
                            "record_type_id": RECORD_TYPE_ID,
                            "operations": [
                                "query",
                                "read",
                                "present_create",
                                "present_update",
                                "present_delete",
                            ],
                        }
                    ],
                }
            ],
        )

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
        self.assertIn("crm.simple.contacts.view.v1", script)
        self.assertIn(RECORD_TYPE_ID, script)
        self.assertIn("RECORD_REQUEST_TIMEOUT_MS = 30000", script)
        self.assertIn("PRESENTATION_REQUEST_TIMEOUT_MS = 31 * 60 * 1000", script)
        self.assertIn('method === "domain_records.query"', script)
        self.assertIn('method === "domain_records.read"', script)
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
        self.assertNotIn("contact data stays on this local branespace node", lowered)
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
        self.assertEqual(registry_value["version"], "0.1.1")
        self.assertEqual(registry_value["publisher"], "ai.branespace")
        self.assertEqual(registry_value["license"], "AGPL-3.0-only")
        self.assertEqual(registry_value["trust"], "sandbox-only")
        self.assertIn(registry_manifest, listing)
        self.assertIn("'branespace-simple-crm'", listing)
        self.assertIn(hashlib.sha256(registry_manifest.encode()).hexdigest(), listing)
        sentinel = b"development-unavailable:ai.branespace.crm.simple@0.1.1"
        self.assertIn(hashlib.sha256(sentinel).hexdigest(), listing)
        self.assertIn("development-unavailable/ai.branespace.crm.simple/0.1.1", listing)
        self.assertIn("Registry acquisition is unavailable", listing)
        self.assertIn("'prototype-unsigned'", listing)
        self.assertNotIn("'registry-signed'", listing)
        self.assertNotIn("'publisher-and-registry-signed'", listing)
        self.assertNotIn("BEGIN", listing)
        self.assertNotIn("COMMIT", listing)

        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("registry/development-listing.sql", readme)
        self.assertIn(
            "--plugin-source-root /Users/ivansivak/dev/projects/branespace_plugins", readme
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
