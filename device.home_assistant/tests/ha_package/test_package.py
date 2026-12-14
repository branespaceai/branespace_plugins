"""Manifest, registration, structure and public-text rules (design 14.1 and 14.8)."""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from branespace.app.services.extensions.runtime.loading.registration import (
    RuntimeRegistrationContext,
)
from branespace.plugin_api.runtime.agent_tool_contributions_v1 import AgentToolContractFamily

from ha_runtime.contracts import CONTRACT_DIGEST, PLUGIN_ID, declaration, package
from ha_runtime.provider import register
from ha_runtime.records import CONNECTION_TYPE_ID, PROVIDER_ID, RECORD_TYPES
from tests.ha_harness.support import CORE, ROOT, manifest

CORE_PYTHON = CORE / ".venv" / "bin" / "python"
DESIGN_SHA256 = "2d53e642c2f415fe93c86e4fda0904252dc11cfbafe568b331bc6658fab6c742"
IGNORED = {"node_modules", "__pycache__", ".ruff_cache", ".git"}
VALIDATE = """
import json, sys
from pathlib import Path
from branespace.kernel.domain.extensions.plugins import PluginManifest
from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog_metadata
path = Path(sys.argv[1]) / "plugin.json"
value = json.loads(path.read_text(encoding="utf-8"))
PluginManifest.from_source_mapping(value)
PluginManifest.from_mapping(value)
catalog = read_plugin_catalog_metadata(path, value["id"])
print(json.dumps({"phases": "ok", "catalog": sorted(catalog)}))
"""


def text_files() -> list[Path]:
    return sorted(
        path
        for path in ROOT.rglob("*")
        if path.is_file() and not IGNORED.intersection(path.relative_to(ROOT).parts)
    )


class ManifestTests(unittest.TestCase):
    def test_manifest_is_generated_output(self) -> None:
        completed = subprocess.run(
            (sys.executable, "-I", "-B", "scripts/build_manifest.py", "--check"),
            cwd=ROOT,
            check=False,
            timeout=60,
        )
        self.assertEqual(completed.returncode, 0)

    @unittest.skipUnless(CORE_PYTHON.is_file(), "no Core checkout with a .venv")
    def test_core_accepts_both_phases_and_the_catalog_from_a_throwaway_process(self) -> None:
        with tempfile.TemporaryDirectory() as scratch:
            completed = subprocess.run(
                (str(CORE_PYTHON), "-I", "-B", "-c", VALIDATE, str(ROOT)),
                cwd=scratch,
                env={"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"},
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr[-4000:])
        result = json.loads(completed.stdout.splitlines()[-1])
        self.assertEqual(result["phases"], "ok")
        if result["catalog"]:  # Core returns {} where O_DIRECTORY/O_NOFOLLOW are missing.
            self.assertEqual(result["catalog"], ["description", "summary"])

    def test_identity_version_and_public_text_agree(self) -> None:
        value = manifest()
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        catalog = json.loads((ROOT / "registry" / "catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(
            (value["id"], value["name"], value["type"]), (PLUGIN_ID, "Home Assistant", "feature")
        )
        self.assertEqual(value["version"], "0.2.0")
        self.assertEqual(project["project"]["version"], value["version"])
        self.assertEqual(project["project"]["license"], "AGPL-3.0-only")
        self.assertIn(f"Version {value['version']}", readme)
        for statement in (
            "not made, endorsed or supported by the\nHome Assistant project",
            "has not been run against a real Home Assistant\ninstance",
            "What leaves this computer",
            "branespace plugins install",
            "--plugin-source-root",
            "dedicated Home Assistant user",
        ):
            self.assertIn(statement, readme)
        for stale in (
            "plugin management",
            "each approval applies to that one command only",
            "10 earlier turns",
            "cannot yet install packages from the Registry",
        ):
            self.assertNotIn(stale, readme)
        self.assertEqual(catalog["plugin_id"], PLUGIN_ID)
        self.assertIn("not made or endorsed by the Home Assistant project", catalog["description"])
        self.assertIn("Not yet run against a real Home Assistant", catalog["description"])

    def test_authority_has_one_local_default_and_one_external_mode(self) -> None:
        value = manifest()
        self.assertEqual(value["entrypoints"], {"python": "ha_runtime.provider:register"})
        self.assertEqual(
            value["domain_record_authority"],
            {
                "selector_setting": "/storage_mode",
                "default_mode": "local",
                "modes": [
                    {"id": "local", "kind": "core_local"},
                    {
                        "id": "home_assistant",
                        "kind": "external_provider",
                        "provider_id": PROVIDER_ID,
                        "connection_type_id": CONNECTION_TYPE_ID,
                    },
                ],
            },
        )
        self.assertEqual(
            value["settings_schema"]["properties"],
            {"storage_mode": {"type": "string", "enum": ["local", "home_assistant"]}},
        )
        self.assertEqual(
            sorted(item["record_type_id"] for item in value["domain_record_types"]),
            list(RECORD_TYPES),
        )
        for key in ("projections", "streams", "migrations"):
            self.assertEqual(value[key], [])

    def test_connection_is_one_closed_address_and_one_bearer_token(self) -> None:
        (connection,) = manifest()["connection_types"]
        self.assertEqual(connection["id"], CONNECTION_TYPE_ID)
        self.assertEqual(
            connection["settings_schema"],
            {
                "type": "object",
                "additionalProperties": False,
                "properties": {"base_url": {"type": "string"}},
                "required": ["base_url"],
            },
        )
        self.assertEqual(set(connection["secret_requirements"]), {"access_token"})
        self.assertEqual(connection["secret_requirements"]["access_token"]["kind"], "bearer_token")
        self.assertIs(connection["secret_requirements"]["access_token"]["required"], True)
        self.assertEqual(connection["advertised_roles"], ["domain.records.external_authority"])
        self.assertIs(connection["default_recommended"], True)

    def test_no_write_surface_anywhere(self) -> None:
        value = manifest()
        presentations = value["domain_record_presentations"]
        self.assertEqual({item["operation"] for item in presentations}, {"read"})
        self.assertEqual(
            sorted(item["domain_record_type_id"] for item in presentations),
            ["ha.area.v1", "ha.device.v1", "ha.instance.v1"],
        )
        (view,) = value["view_types"]
        self.assertEqual(
            view,
            view
            | {
                "view_type_id": "ha.device_tile.contextual.v1",
                "script_path": "web/device_tile.js",
                "style_path": "web/device_tile.css",
                "record_access": [{"record_type_id": "ha.entity.v1", "operations": ["read"]}],
                "bridge_version": 3,
                "placement": "contextual",
                "subject_access": [{"kind": "domain_record", "record_type_id": "ha.entity.v1"}],
            },
        )
        self.assertNotIn("operation_access", view)
        tool = declaration()
        self.assertEqual(tool["policy"]["effect_floor"], "read_only")
        for entry in tool["execution_context"]["host_services"][0]["scope"]["record_access"]:
            self.assertEqual(entry["operations"], ["describe", "query", "read"])
        runtime = "\n".join(path.read_text() for path in (ROOT / "ha_runtime").glob("*.py"))
        for forbidden in ('"POST"', "/api/services", "call_service", 'putrequest("P', "urlopen"):
            self.assertNotIn(forbidden, runtime)
        self.assertEqual(re.findall(r'putrequest\("([A-Z]+)"', runtime), ["GET"])

    def test_runtime_artifacts_are_exactly_the_runtime_files(self) -> None:
        value = manifest()
        modules = sorted(f"ha_runtime/{path.name}" for path in (ROOT / "ha_runtime").glob("*.py"))
        self.assertEqual(
            sorted(value["runtime_artifacts"]),
            sorted([*modules, "web/device_tile.css", "web/device_tile.js"]),
        )
        for path in value["runtime_artifacts"]:
            self.assertTrue((ROOT / path).is_file(), path)

    def test_tool_contract_digest_is_core_computed(self) -> None:
        family = AgentToolContractFamily.from_declaration(
            declaration(), steward_plugin_id=PLUGIN_ID
        )
        self.assertEqual(family.policy.payload["contract_digest"], CONTRACT_DIGEST)
        value = manifest()
        self.assertEqual(value["capabilities"]["contracts"], [package()])
        references = {
            item["name"]: item["contract_references"][0]["contract_digest"]
            for item in value["capabilities"]["provides"]
        }
        self.assertEqual(references["home_assistant.records"], CONTRACT_DIGEST)
        self.assertEqual(
            {item["risk_class"] for item in value["capabilities"]["provides"]}, {"high"}
        )
        self.assertEqual(value["capabilities"]["requires"], [])

    def test_registration_against_core_registration_context(self) -> None:
        context = RuntimeRegistrationContext(plugin_id=PLUGIN_ID)
        register(context)
        self.assertEqual(
            sorted(
                (item.provider_id, item.capability_name, str(item.risk_class))
                for item in context.provider_descriptors
            ),
            [
                (PROVIDER_ID, "domain.records.external_authority", "high"),
                (PLUGIN_ID + ".records", "home_assistant.records", "high"),
            ],
        )
        (authority,) = context.domain_record_external_authorities
        self.assertEqual(
            (
                authority.mode_id,
                authority.provider_id,
                authority.connection_type_id,
                authority.data_egress_class,
            ),
            ("home_assistant", PROVIDER_ID, CONNECTION_TYPE_ID, "user_owned_remote"),
        )
        # Core stages and validates the typed tool's contract, policy and projection here.
        for staged in (
            "_function_tool_contracts",
            "_function_tool_policies",
            "_function_tool_projections",
        ):
            self.assertEqual(len(getattr(context, staged)), 1, staged)


class SourceAndStructureTests(unittest.TestCase):
    def test_runtime_imports_only_stdlib_public_core_facades_and_itself(self) -> None:
        for path in sorted((ROOT / "ha_runtime").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or ""]
                for name in names:
                    root = name.partition(".")[0]
                    if root == "branespace":
                        self.assertTrue(
                            name.startswith("branespace.plugin_api."), (path.name, name)
                        )
                    else:
                        self.assertTrue(
                            root == "ha_runtime" or root in sys.stdlib_module_names,
                            (path.name, name),
                        )

    def test_directories_files_and_text_hygiene(self) -> None:
        for folder in [ROOT, *(p for p in ROOT.rglob("*") if p.is_dir())]:
            if IGNORED.intersection(folder.relative_to(ROOT).parts):
                continue
            entries = [entry for entry in folder.iterdir() if entry.name not in IGNORED]
            self.assertLessEqual(len(entries), 15, folder)
        for path in text_files():
            data = path.read_bytes()
            self.assertLessEqual(data.count(b"\n"), 1_000, path)
            self.assertNotIn(b"\r", data, path)
            self.assertTrue(all(byte == 10 or 32 <= byte <= 126 for byte in data), path)
            self.assertTrue(
                not data or data.endswith(b"\n") or path.suffix in {".js", ".css"}, path
            )

    def test_design_document_is_unchanged(self) -> None:
        digest = hashlib.sha256(
            (ROOT / "docs/design/2026-10-24-design.md").read_bytes()
        ).hexdigest()
        self.assertEqual(digest, DESIGN_SHA256)

    def test_tile_bundle_is_self_contained(self) -> None:
        script = (ROOT / "web/device_tile.js").read_text(encoding="ascii")
        style = (ROOT / "web/device_tile.css").read_text(encoding="ascii")
        self.assertLess(len(script), 4 * 1_024 * 1_024)
        self.assertLess(len(style), 1_024 * 1_024)
        for pattern in (
            r"\bXMLHttpRequest\b",
            r"\bWebSocket\b",
            r"\blocalStorage\b",
            r"\bsessionStorage\b",
            r"\bindexedDB\b",
            r"document\.cookie",
            r"\bBearer\b",
            r"\bsendBeacon\b",
            r"\bimport\(",
        ):
            self.assertIsNone(re.search(pattern, script), pattern)
        self.assertNotIn("@import", style)
        self.assertIsNone(re.search(r"url\(\s*[\"']?(?!data:)", style))
        self.assertIn("branespace.sandbox_view.bridge.v3", script)

    def test_ui_snapshot_pins_every_vendored_file(self) -> None:
        snapshot = json.loads(
            (ROOT / "ui/metadata/uikit-snapshot.json").read_text(encoding="utf-8")
        )
        vendor = ROOT / "ui/vendor/brane_uikit"
        files = sorted(str(p.relative_to(vendor)) for p in vendor.rglob("*") if p.is_file())
        self.assertEqual(sorted(snapshot["files_sha256"]), files)
        for name, digest in snapshot["files_sha256"].items():
            self.assertEqual(hashlib.sha256((vendor / name).read_bytes()).hexdigest(), digest, name)
        lock = json.loads((ROOT / "ui/package-lock.json").read_text(encoding="utf-8"))
        project = json.loads((ROOT / "ui/package.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["packages"][""]["dependencies"], project["dependencies"])
        self.assertEqual(lock["packages"][""]["devDependencies"], project["devDependencies"])

    def test_licence_files_are_present_and_exact(self) -> None:
        self.assertEqual(
            (ROOT / "LICENSE").read_bytes(), (ROOT / "LICENSES/AGPL-3.0-only.txt").read_bytes()
        )
        self.assertIn(b"GNU AFFERO GENERAL PUBLIC LICENSE", (ROOT / "LICENSE").read_bytes())
        notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
        self.assertIn("not made, endorsed or supported by the Home Assistant project", notice)
        self.assertIn("(MIT)", notice)
        self.assertIn(b"MIT License", (ROOT / "LICENSES/MIT.txt").read_bytes())


if __name__ == "__main__":
    unittest.main()
