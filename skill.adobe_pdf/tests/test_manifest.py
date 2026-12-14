"""The manifest and catalog sidecar pass Core's real validators."""

from __future__ import annotations

import json
import unittest

from tests.support import (
    CATALOG_JSON,
    PLUGIN_ID,
    PLUGIN_JSON,
    ROOT,
    SKILL_NAME,
    load_manifest,
    read_text,
    skill_files,
)

from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog_metadata
from branespace.kernel.domain.extensions._plugin_manifest_shape import is_skill_only_manifest
from branespace.kernel.domain.extensions.plugins import PluginManifest
from branespace.kernel.domain.extensions.runtime_artifacts import validate_runtime_artifact_path
from branespace.kernel.domain.extensions.skills import parse_skill_declarations


class ManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()

    def test_core_accepts_the_manifest_at_source_and_activation(self) -> None:
        source = PluginManifest.from_source_mapping(self.manifest)
        activated = PluginManifest.from_mapping(self.manifest)
        for manifest in (source, activated):
            self.assertEqual(manifest.id, PLUGIN_ID)
            self.assertEqual([skill.name for skill in manifest.skills], [SKILL_NAME])

    def test_identity_follows_first_party_conventions(self) -> None:
        self.assertEqual(self.manifest["id"], PLUGIN_ID)
        self.assertEqual(self.manifest["name"], "Adobe PDF Services (bundled script)")
        self.assertEqual(self.manifest["version"], "0.2.0")
        self.assertEqual(self.manifest["type"], "skill")

    def test_manifest_is_skill_only_and_declares_no_authority(self) -> None:
        self.assertTrue(is_skill_only_manifest(self.manifest))
        self.assertEqual(self.manifest["entrypoints"], {})
        self.assertEqual(self.manifest["capabilities"], {"provides": [], "requires": []})
        self.assertEqual(self.manifest["settings_schema"], {})
        for field in (
            "brane_types",
            "relation_types",
            "event_types",
            "projections",
            "streams",
            "migrations",
        ):
            self.assertEqual(self.manifest[field], [], field)

    def test_skill_declaration_parses(self) -> None:
        declarations = parse_skill_declarations(
            self.manifest["skills"], runtime_artifacts=tuple(self.manifest["runtime_artifacts"])
        )
        self.assertEqual(len(declarations), 1)
        self.assertEqual(declarations[0].name, SKILL_NAME)
        self.assertEqual(declarations[0].path, f"skills/{SKILL_NAME}/SKILL.md")

    def test_runtime_artifacts_are_exactly_the_skill_files(self) -> None:
        artifacts = self.manifest["runtime_artifacts"]
        self.assertEqual(artifacts, skill_files())
        self.assertEqual(artifacts, sorted(artifacts))
        self.assertEqual(len(artifacts), 5)
        for path in artifacts:
            validate_runtime_artifact_path(path)
            self.assertFalse((ROOT / path).is_symlink(), path)

    def test_description_supports_automatic_selection(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        for phrase in (
            "Adobe PDF Services",
            "bundled Python script",
            "approved computer commands",
            "Use when",
            "uploads the whole PDF to Adobe",
            "Document Transactions",
            "Never runs other Adobe operations",
            "never reads or prints the Adobe credential file",
            "never chooses where files are written",
            "outcome is uncertain",
            "/usr/bin/python3 3.9 or later",
        ):
            self.assertIn(phrase, description)

    def test_manifest_is_canonical_json_without_duplicate_keys(self) -> None:
        def reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
            keys = [key for key, _ in pairs]
            self.assertEqual(len(keys), len(set(keys)))
            return dict(pairs)

        json.loads(read_text(PLUGIN_JSON), object_pairs_hook=reject_duplicates)
        json.loads(read_text(CATALOG_JSON), object_pairs_hook=reject_duplicates)


class CatalogTests(unittest.TestCase):
    def test_core_catalog_reader_accepts_the_sidecar(self) -> None:
        metadata = read_plugin_catalog_metadata(PLUGIN_JSON, PLUGIN_ID)
        self.assertEqual(set(metadata), {"summary", "description"})
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertEqual(metadata["summary"], raw["summary"])
        self.assertEqual(metadata["description"], raw["description"])

    def test_sidecar_is_honest_about_scope_egress_and_platform(self) -> None:
        raw = json.loads(read_text(CATALOG_JSON))
        for job in ("PDF properties", "extract text and tables", "compress", "Adobe PDF Services"):
            self.assertIn(job, raw["summary"])
        description = raw["description"]
        # Core accepts 4,096 bytes; the owner's release-status wording needs more than the
        # design's first bound of 1,604 characters.
        self.assertLessEqual(len(description.encode("utf-8")), 2048)
        for phrase in (
            "never to",
            "Branespace Core does not store it",
            "approval of every command",
            "uploads the whole PDF to Adobe",
            "uses your Adobe Document Transactions",
            "for up to 24 hours unless the script deletes them",
            "other people's",
            "selected model provider",
            "Powered by Adobe Document Cloud",
            "not made or endorsed by Adobe",
            "which Core provides on macOS, Linux and Windows, but on Windows a conversation"
            " may run only Windows PowerShell commands, so the skill cannot run there; on Linux"
            " the script needs the distribution's /usr/bin/python3 and is untested",
            "Live testing with Adobe PDF Services is pending",
        ):
            self.assertIn(phrase, description)


if __name__ == "__main__":
    unittest.main()
