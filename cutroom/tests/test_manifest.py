from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tomllib
import unittest

from tests.support import (
    FILE_ACCESS,
    PLUGIN_ID,
    RECORD_OPERATIONS,
    RECORD_TYPE_IDS,
    ROOT,
    RUNTIME_ARTIFACTS,
    SCRIPT_PATH,
    STYLE_PATH,
    VIEW_TYPE_ID,
    WORKER_PATH,
    WORKER_RESOURCE_ID,
    manifest,
)

ALLOWED_SCHEMA_TYPES = {"object", "array", "string", "integer", "boolean", "null"}
CONTROLS = {
    "text",
    "email",
    "tel",
    "multiline_text",
    "select",
    "tags",
    "integer",
    "record_reference",
}
RECIPE = "semantic.text.field_utf8_nfkc.v1"


def walk_schema(schema: dict, seen: list[dict]) -> None:
    seen.append(schema)
    for child in schema.get("properties", {}).values():
        walk_schema(child, seen)
    if "items" in schema:
        walk_schema(schema["items"], seen)


def walk_numbers(value: object, found: list[object]) -> None:
    if isinstance(value, bool):
        return
    if isinstance(value, float):
        found.append(value)
    elif isinstance(value, dict):
        for item in value.values():
            walk_numbers(item, found)
    elif isinstance(value, list):
        for item in value:
            walk_numbers(item, found)


class ManifestTests(unittest.TestCase):
    def test_manifest_is_generated_output(self) -> None:
        completed = subprocess.run(
            (sys.executable, "-I", "-B", "scripts/build_manifest.py", "--check"),
            cwd=ROOT,
            check=False,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0)

    def test_identity_and_version_agree_across_files(self) -> None:
        value = manifest()
        package = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertEqual(value["id"], PLUGIN_ID)
        self.assertEqual(value["name"], "Cutroom Studio")
        self.assertRegex(value["version"], r"^[0-9]+\.[0-9]+\.[0-9]+$")
        self.assertEqual(package["project"]["version"], value["version"])
        self.assertIn(f"Version {value['version']}", readme)

    def test_workspace_declares_app_contracts_without_a_python_runtime(self) -> None:
        value = manifest()
        self.assertEqual(value["entrypoints"], {})
        capabilities = value["capabilities"]
        self.assertEqual(capabilities["provides"], [])
        self.assertEqual(capabilities["requires"], [])
        access = value["view_types"][0]["agent_access"]
        self.assertEqual(set(access), {"describe", "propose"})
        self.assertCountEqual(
            (contract["contract_id"] for contract in capabilities["contracts"]),
            access.values(),
        )
        for key in ("projections", "streams", "migrations"):
            self.assertEqual(value[key], [])
        self.assertEqual(value["settings_schema"], {})
        for key in ("connection_types", "provider_runtime_artifacts", "settings_actions", "skills"):
            self.assertNotIn(key, value)
        self.assertEqual(value["runtime_artifacts"], RUNTIME_ARTIFACTS)
        for path in value["runtime_artifacts"]:
            self.assertTrue((ROOT / path).is_file(), path)

    def test_workspace_view_reads_and_presents_both_record_types(self) -> None:
        views = manifest()["view_types"]
        self.assertEqual(len(views), 4)
        view = views[0]
        self.assertEqual(view["view_type_id"], VIEW_TYPE_ID)
        self.assertRegex(
            view["view_type_id"], r"^[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*\.v[1-9][0-9]*$"
        )
        self.assertEqual(view["script_path"], SCRIPT_PATH)
        self.assertEqual(view["style_path"], STYLE_PATH)
        # The workspace opts in to the Agent and retains its file and worker access.
        self.assertEqual(view["bridge_version"], 6)
        self.assertEqual(view["placement"], "workspace")
        self.assertEqual(view["file_access"], FILE_ACCESS)
        self.assertIs(view["worker_access"], True)
        self.assertEqual(
            view["resources"],
            [{"resource_id": WORKER_RESOURCE_ID, "path": WORKER_PATH, "kind": "worker"}],
        )
        for key in ("operation_access", "subject_access", "tool_result_access"):
            self.assertNotIn(key, view)
        for contextual in views[1:]:
            for key in ("agent_access", "file_access", "worker_access", "resources"):
                self.assertNotIn(key, contextual)
        self.assertLessEqual(len(view["title"].encode()), 128)
        self.assertLessEqual(len(view["description"].encode()), 1024)
        self.assertEqual(
            view["record_access"],
            [
                {"record_type_id": type_id, "operations": RECORD_OPERATIONS}
                for type_id in RECORD_TYPE_IDS
            ],
        )

    def test_view_declarations_keep_the_identity_their_ids_were_published_with(self) -> None:
        # Core fixes a view id's whole declaration for a home's history: title, description,
        # paths, bridge version and every access list. A home that activated an id refuses a
        # release that changes anything under it (activation_declaration_identity_drift), which
        # is how 0.7.1's bridge 6 under cutroom.studio.view.v2 could not replace 0.7.0.
        # A failure here means: give the changed view a new id, retire the old one below and
        # pin the new declaration. Do not re-pin a changed declaration under a published id.
        published = {
            "cutroom.studio.view.v5": (
                "7b24b150bb85ada7c3bd4925f6a228ff6a8864cba9655ba125bfe2ab5b830ce0"
            ),
            "cutroom.project_card.contextual.v1": (
                "9fb7cfd7278a513564fd0f2e1af8e62ae6f855970c926ed0406d0123e8da4885"
            ),
            "cutroom.media_player.contextual.v1": (
                "6e5a1e6ad17ca3aaa7a5f053fd78ef9347cf454595cc15c70e5e2f0d33cc0608"
            ),
            "cutroom.editor.contextual.v1": (
                "f35dacd70358edc5143e62d9ed0c641e61c685cc9053765658eef73c355e9f19"
            ),
        }
        retired = {
            "cutroom.studio.view.v1",
            "cutroom.studio.view.v2",
            "cutroom.studio.view.v3",
            "cutroom.studio.view.v4",
        }
        declared = {
            view["view_type_id"]: hashlib.sha256(
                json.dumps(view, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
            ).hexdigest()
            for view in manifest()["view_types"]
        }
        self.assertEqual(declared, published)
        self.assertFalse(retired & set(declared))

    def test_agent_contracts_keep_the_content_their_ids_were_published_with(self) -> None:
        # A contract id is what the Agent's tool is known by: its description and its schemas
        # are what a model was shown under that id. Core does not refuse a contract whose
        # content changed under an id, so this test does: change either package only together
        # with new contract ids (and so a new view id, see the test above), then pin them here.
        published = {
            "cutroom.document.describe.v2": (
                "f7e573504af1510fc14afeda4a7fa89061102149269ce81b93340d37730fac0a"
            ),
            "cutroom.document.propose.v2": (
                "91292e1379de75c1c0e74028854859fb9788d54546cfc1e13fe48c43f1de8775"
            ),
        }
        retired = {"cutroom.document.describe.v1", "cutroom.document.propose.v1"}
        value = manifest()
        declared = {
            contract["contract_id"]: hashlib.sha256(
                json.dumps(
                    contract, sort_keys=True, separators=(",", ":"), ensure_ascii=True
                ).encode()
            ).hexdigest()
            for contract in value["capabilities"]["contracts"]
        }
        self.assertEqual(declared, published)
        self.assertFalse(retired & set(declared))
        self.assertEqual(set(value["view_types"][0]["agent_access"].values()), set(published))

    def test_the_view_menu_text_stays_as_short_as_its_neighbours(self) -> None:
        # The Shell prints the workspace view's description under its title in "+ View".
        # 0.7.2 put a 543-character paragraph there, beside apps that use 72 to 165 characters.
        # The menu fits about 54 characters a line, so 110 keeps the text to the two lines that
        # Simple CRM and Simple ERP use. The consent card lists records, files and the worker
        # itself, so this text only says what the Studio is. Rewording it needs a new view id
        # (see the test above).
        view = manifest()["view_types"][0]
        self.assertEqual(view["view_type_id"], VIEW_TYPE_ID)
        self.assertEqual(view["placement"], "workspace")
        self.assertLessEqual(len(view["description"]), 110)
        self.assertNotRegex(view["description"], r"[\r\n]")

    def test_record_types_use_closed_integer_only_schemas(self) -> None:
        value = manifest()
        types = {item["record_type_id"]: item for item in value["domain_record_types"]}
        self.assertEqual(tuple(types), RECORD_TYPE_IDS)
        floats: list[object] = []
        walk_numbers(value, floats)
        self.assertEqual(floats, [])
        for type_id, declaration in types.items():
            stem = type_id.split(".")[1]
            schema = declaration["record_schema"]
            self.assertEqual(schema["type"], "object")
            self.assertFalse(schema["additionalProperties"])
            self.assertTrue(set(schema["required"]).issubset(schema["properties"]))
            seen: list[dict] = []
            walk_schema(schema, seen)
            for node in seen:
                self.assertIn(node["type"], ALLOWED_SCHEMA_TYPES)
                if node["type"] == "string" and "enum" not in node:
                    self.assertLessEqual(node["maxLength"], 4096)
                if node["type"] == "object":
                    self.assertFalse(node["additionalProperties"])
            self.assertEqual(declaration["display"]["label_field"], "/name")
            for pointer in (
                declaration["display"]["summary_fields"] + declaration["semantic_fields"]
            ):
                self.assertEqual(schema["properties"][pointer[1:]]["type"], "string", pointer)
            self.assertLessEqual(len(declaration["display"]["summary_fields"]), 8)
            self.assertIn("/yield_text", declaration["semantic_fields"])
            self.assertEqual(schema["properties"]["yield_text"]["maxLength"], 2048)
            self.assertEqual(declaration["stable_brane_type"], f"cutroom.{stem}")
            self.assertEqual(declaration["version_brane_type"], f"cutroom.{stem}.version")
            self.assertIn(declaration["stable_brane_type"], value["brane_types"])
            self.assertIn(declaration["version_brane_type"], value["brane_types"])
            self.assertIn(declaration["has_version_relation_type"], value["relation_types"])
            self.assertIn(declaration["version_content_relation_type"], value["relation_types"])
            for key in ("created_event_type", "replaced_event_type", "tombstoned_event_type"):
                self.assertIn(declaration[key], value["event_types"])
        self.assertNotIn(
            "path", str(sorted(types["cutroom.media.v1"]["record_schema"]["properties"]))
        )

    def test_presentations_cover_crud_with_required_fields_and_closed_controls(self) -> None:
        value = manifest()
        schemas = {
            item["record_type_id"]: item["record_schema"] for item in value["domain_record_types"]
        }
        presentations = value["domain_record_presentations"]
        self.assertEqual(len(presentations), 4 * len(RECORD_TYPE_IDS))
        for type_id in RECORD_TYPE_IDS:
            operations = [
                item["operation"]
                for item in presentations
                if item["domain_record_type_id"] == type_id
            ]
            self.assertEqual(operations, ["create", "read", "update", "delete"])
        for item in presentations:
            schema = schemas[item["domain_record_type_id"]]
            self.assertRegex(item["id"], r"^cutroom\.[a-z_]+\.presentation\.[a-z]+\.v1$")
            if item["operation"] == "delete":
                self.assertNotIn("fields", item)
                self.assertIn("confirmation", item)
                continue
            names = [field["name"] for field in item["fields"]]
            self.assertEqual(len(names), len(set(names)))
            for field in item["fields"]:
                self.assertIn(field["control"], CONTROLS)
                self.assertIn(field["name"], schema["properties"])
                self.assertLessEqual(len(field["label"].encode()), 128)
                property_schema = schema["properties"][field["name"]]
                if field["control"] == "integer":
                    self.assertEqual(property_schema["type"], "integer")
                if field["control"] == "select":
                    self.assertIn("enum", property_schema)
                if field["control"] == "tags":
                    self.assertEqual(property_schema["type"], "array")
            if item["operation"] in {"create", "update"}:
                self.assertTrue(set(schema["required"]).issubset(names))
            self.assertNotIn("yield_text", names)
            self.assertNotIn("marks", names)

    def test_text_facets_follow_declared_semantic_fields_on_the_local_route(self) -> None:
        value = manifest()
        semantic = {
            item["record_type_id"]: set(item["semantic_fields"])
            for item in value["domain_record_types"]
        }
        self.assertEqual(
            value["relevance_routes"],
            [{"authority_mode_id": "local", "kind": "host_local_projection"}],
        )
        facets = value["semantic_facets"]
        self.assertEqual(len(facets), sum(len(fields) for fields in semantic.values()))
        for facet in facets:
            stem = facet["stable_brane_type"].split(".")[1]
            self.assertEqual(facet["material_kind"], "text")
            self.assertEqual(facet["representation_recipe_id"], RECIPE)
            self.assertIn(facet["material_selector"], semantic[f"cutroom.{stem}.v1"])
            self.assertEqual(
                facet["facet_id"], f"cutroom.{stem}.{facet['material_selector'][1:]}.text.v1"
            )
            self.assertEqual(
                facet["presentable_source_relation_type"], f"cutroom.{stem}.has_version"
            )
        self.assertEqual(len({facet["facet_id"] for facet in facets}), len(facets))
        self.assertTrue(
            re.fullmatch(r"[\x00-\x7f]*", (ROOT / "plugin.json").read_text(encoding="utf-8"))
        )


if __name__ == "__main__":
    unittest.main()
