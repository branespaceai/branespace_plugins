"""The manifest, catalog sidecar and skill package pass Core's real validators."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import unittest
from pathlib import PurePosixPath

from tests.support import (
    CATALOG_JSON,
    IGNORED_NAMES,
    MODEL,
    PLUGIN_ID,
    PLUGIN_JSON,
    README_MD,
    RELEASE_STATUS,
    ROOT,
    SCRIPT,
    SKILL_DIR,
    SKILL_MD,
    SKILL_NAME,
    load_manifest,
    normalized,
    read_text,
    skill_files,
)

from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog_metadata
from branespace.app.services.extensions.management.skills.packages import (
    skill_metadata,
    validate_skill_artifacts,
    wrap_skill_files,
)
from branespace.kernel.domain.extensions._plugin_manifest_shape import is_skill_only_manifest
from branespace.kernel.domain.extensions.plugins import PluginManifest
from branespace.kernel.domain.extensions.runtime_artifacts import validate_runtime_artifact_path
from branespace.kernel.domain.extensions.skills import parse_skill_declarations

HAVE_YAML = importlib.util.find_spec("yaml") is not None
NEEDS_YAML = unittest.skipUnless(
    HAVE_YAML, "Core parses skill frontmatter with PyYAML, not installed"
)
_LINK = re.compile(r"\]\(([^)\s]+)\)")


def _contents() -> dict[str, bytes]:
    return {path: (ROOT / path).read_bytes() for path in load_manifest()["runtime_artifacts"]}


class ManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()

    def test_core_accepts_the_manifest_at_source_and_activation(self) -> None:
        for manifest in (
            PluginManifest.from_source_mapping(self.manifest),
            PluginManifest.from_mapping(self.manifest),
        ):
            self.assertEqual(manifest.id, PLUGIN_ID)
            self.assertEqual([skill.name for skill in manifest.skills], [SKILL_NAME])

    def test_identity_and_skill_only_shape(self) -> None:
        self.assertEqual(
            {key: self.manifest[key] for key in ("id", "name", "version", "type")},
            {"id": PLUGIN_ID, "name": "Shopify (Admin API)", "version": "0.2.0", "type": "skill"},
        )
        self.assertTrue(is_skill_only_manifest(self.manifest))
        self.assertEqual(self.manifest["entrypoints"], {})
        self.assertEqual(self.manifest["capabilities"], {"provides": [], "requires": []})
        self.assertEqual(self.manifest["settings_schema"], {})
        for field in ("brane_types", "relation_types", "event_types", "projections", "streams"):
            self.assertEqual(self.manifest[field], [], field)
        self.assertEqual(self.manifest["migrations"], [])

    def test_skill_declaration_and_runtime_artifacts(self) -> None:
        artifacts = self.manifest["runtime_artifacts"]
        declarations = parse_skill_declarations(
            self.manifest["skills"], runtime_artifacts=tuple(artifacts)
        )
        self.assertEqual(
            [(d.name, d.path) for d in declarations], [(SKILL_NAME, "skills/shopify/SKILL.md")]
        )
        self.assertEqual(artifacts, skill_files())
        self.assertIn("skills/shopify/shopify_admin.py", artifacts)
        self.assertIn("skills/shopify/shopify_model.py", artifacts)
        self.assertEqual(len(artifacts), 6)
        for path in artifacts:
            validate_runtime_artifact_path(path)
            self.assertFalse((ROOT / path).is_symlink(), path)

    def test_description_supports_automatic_selection(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        for phrase in (
            "Shopify Admin GraphQL API",
            "bundled Python script",
            "approved computer commands",
            "Use when",
            "orders from the last 60 days without customer details",
            "Never changes anything in Shopify, never reads customer records and never runs other GraphQL.",
            "in their own terminal",
            "/usr/bin/python3 3.9 or later",
        ):
            self.assertIn(phrase, description)

    def test_manifest_is_json_without_duplicate_keys(self) -> None:
        def reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
            keys = [key for key, _ in pairs]
            self.assertEqual(len(keys), len(set(keys)))
            return dict(pairs)

        for path in (PLUGIN_JSON, CATALOG_JSON):
            json.loads(read_text(path), object_pairs_hook=reject_duplicates)


class CatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.description = json.loads(read_text(CATALOG_JSON))["description"]

    def test_core_catalog_reader_accepts_the_sidecar(self) -> None:
        metadata = read_plugin_catalog_metadata(PLUGIN_JSON, PLUGIN_ID)
        self.assertEqual(set(metadata), {"summary", "description"})
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertEqual(
            (metadata["summary"], metadata["description"]), (raw["summary"], raw["description"])
        )

    def test_sidecar_is_honest_about_scope_custody_egress_and_platform(self) -> None:
        for phrase in (
            "It never changes anything in Shopify, never reads customer records and never runs any other GraphQL.",
            "You create your own app in your store's Dev Dashboard",
            "Branespace Core does not store it.",
            "any program running as you, and your backups, can read it",
            "The app may hold only the four read scopes read_products, read_inventory, read_locations and"
            " read_orders; the script refuses a broader credential.",
            "contacts only your store's own myshopify.com address, on two fixed paths, and never retries",
            "your approval of every command is the real safeguard",
            "Everything a command prints, including customer-related order data, goes to the Agent's"
            " selected model provider",
            "can reach any web search, image generation, run-delegated tool or Memory in the same Profile"
            " without another approval, so a separate Shopify Profile without them is recommended.",
            "Order reads will likely need custom distribution and protected customer data configuration in"
            " Shopify, and the distribution choice cannot be undone.",
            "Core's computer resource runs on macOS, Linux and Windows, but on Windows a"
            " conversation may run only Windows PowerShell commands, so the skill cannot run"
            " there.",
            "On Linux the skill is untested: Core's Linux computer resource starts only where",
            "starts only where Branespace runs on a Python build it has verified",
            "Shopify's API Terms bind you as the developer of your own custom app, and a legal reading of how"
            " they apply to this skill is still pending.",
            "Not made or endorsed by Shopify.",
            "Not yet run against a live Shopify store",
        ):
            self.assertIn(phrase, self.description)
        self.assertNotIn("keyring", self.description)

    def test_release_status_is_one_sentence_in_one_place(self) -> None:
        # Since the owner's catalog rewrite of 2026-11-30 the README's install sentence is the
        # one place that names the Registry; the catalog names it nowhere.
        readme = normalized(read_text(README_MD))
        self.assertEqual(readme.count(RELEASE_STATUS), 1)
        self.assertEqual(readme.count("Registry"), RELEASE_STATUS.count("Registry"))
        for text in (self.description, readme):
            self.assertNotIn("Release status", text)
        self.assertNotIn("Registry", self.description)
        self.assertNotIn("Registry", json.loads(read_text(CATALOG_JSON))["summary"])


class SkillPackageTests(unittest.TestCase):
    def test_frontmatter_matches_the_manifest_byte_for_byte(self) -> None:
        declaration = load_manifest()["skills"][0]
        lines = read_text(SKILL_MD).split("\n")
        self.assertEqual(lines[0], "---")
        end = lines.index("---", 1)
        header = {}
        for line in lines[1:end]:
            key, separator, value = line.partition(": ")
            self.assertEqual(separator, ": ", line)
            self.assertNotIn(key, header)
            header[key] = json.loads(value)
        self.assertEqual(
            header, {"name": declaration["name"], "description": declaration["description"]}
        )
        self.assertTrue(lines[end + 1] == "" and lines[end + 2].startswith("# "))

    @NEEDS_YAML
    def test_core_frontmatter_parser_reads_name_and_description(self) -> None:
        declaration = load_manifest()["skills"][0]
        self.assertEqual(
            skill_metadata(SKILL_MD.read_bytes()), (declaration["name"], declaration["description"])
        )

    @NEEDS_YAML
    def test_core_validates_the_packaged_skill(self) -> None:
        validate_skill_artifacts(PluginManifest.from_mapping(load_manifest()), _contents())

    @NEEDS_YAML
    def test_web_shell_import_folder_wraps_the_same_skill_and_scripts(self) -> None:
        files = {
            f"{SKILL_NAME}/{path.name}": path.read_bytes()
            for path in sorted(SKILL_DIR.iterdir())
            if path.name not in IGNORED_NAMES
        }
        manifest, wrapped = wrap_skill_files(files, plugin_id="local.skills.stest")
        ours = load_manifest()
        self.assertEqual(manifest["skills"], ours["skills"])
        self.assertEqual(manifest["runtime_artifacts"], ours["runtime_artifacts"])
        self.assertEqual(wrapped, _contents())

    def test_every_resource_fits_one_run_read_budget(self) -> None:
        contents = _contents()
        self.assertLessEqual(sum(map(len, contents.values())), 256 * 1024)
        for path, data in contents.items():
            self.assertLess(len(data), 64 * 1024, path)

    def test_relative_links_resolve_to_declared_files(self) -> None:
        declared = set(load_manifest()["runtime_artifacts"])
        for path in declared:
            if path.endswith(".md"):
                for target in _LINK.findall(read_text(ROOT / path)):
                    if "://" not in target and not target.startswith("#"):
                        resolved = (PurePosixPath(path).parent / target).as_posix()
                        self.assertIn(resolved, declared, f"{path} links to {target}")
        for target in _LINK.findall(read_text(README_MD)):
            if "://" not in target and not target.startswith("#"):
                self.assertTrue((ROOT / target).is_file(), f"README links to {target}")
        for name in ("commands.md", "safety.md", "setup.md"):
            self.assertIn(f"]({name})", read_text(SKILL_MD))


class ScriptPinTests(unittest.TestCase):
    def test_readme_pins_the_shipped_script_and_model_digests(self) -> None:
        lines = read_text(README_MD).splitlines()
        for label, path in (("Script SHA-256: ", SCRIPT), ("Model SHA-256: ", MODEL)):
            (line,) = [line for line in lines if line.startswith(label)]
            self.assertEqual(line, label + hashlib.sha256(path.read_bytes()).hexdigest())

    def test_script_version_is_the_plugin_version(self) -> None:
        self.assertIn(f'VERSION, SCHEMA = "{load_manifest()["version"]}"', read_text(SCRIPT))
        self.assertIn(
            'USER_AGENT, API_VERSION = "BranespaceShopifySkill/" + VERSION', read_text(SCRIPT)
        )


if __name__ == "__main__":
    unittest.main()
