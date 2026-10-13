"""The manifest and catalog sidecar pass Core's real validators."""

from __future__ import annotations

import json
import unittest

from tests.support import (
    CATALOG_JSON,
    PLUGIN_ID,
    PLUGIN_JSON,
    RELEASE_STATUS,
    ROOT,
    SKILL_NAME,
    load_manifest,
    normalized,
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
        self.assertEqual(self.manifest["name"], "Figma (REST)")
        self.assertEqual(self.manifest["version"], "0.1.0")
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

    def test_runtime_artifacts_are_exactly_the_skill_files_including_the_script(self) -> None:
        artifacts = self.manifest["runtime_artifacts"]
        self.assertEqual(artifacts, skill_files())
        self.assertIn("skills/figma/figma_rest.py", artifacts)
        self.assertEqual(len(artifacts), 5)
        for path in artifacts:
            validate_runtime_artifact_path(path)
            self.assertFalse((ROOT / path).is_symlink(), path)

    def test_description_supports_automatic_selection(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        for phrase in (
            "Figma's REST API",
            "bundled Python script",
            "approved computer commands",
            "Use when",
            "PNG render",
            "Never edits, deletes, resolves or reacts to anything in Figma",
            "never posts comments",
            "own terminal",
            "Python 3.9 or later",
        ):
            self.assertIn(phrase, description)

    def test_manifest_is_canonical_json_without_duplicate_keys(self) -> None:
        def reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
            keys = [key for key, _ in pairs]
            self.assertEqual(len(keys), len(set(keys)))
            return dict(pairs)

        json.loads(read_text(PLUGIN_JSON), object_pairs_hook=reject_duplicates)


class CatalogTests(unittest.TestCase):
    def test_core_catalog_reader_accepts_the_sidecar(self) -> None:
        metadata = read_plugin_catalog_metadata(PLUGIN_JSON, PLUGIN_ID)
        self.assertEqual(set(metadata), {"summary", "description"})
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertEqual(metadata["summary"], raw["summary"])
        self.assertEqual(metadata["description"], raw["description"])

    def test_sidecar_is_honest_about_scope_custody_egress_and_platform(self) -> None:
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertIn("(R&D)", raw["summary"])
        description = raw["description"]
        for phrase in (
            "never edits or deletes anything in Figma",
            "never posts comments",
            "Branespace Core does not store it",
            "every file your Figma account can open",
            "any program running as you, and your backups, can read it",
            "your approval of every command",
            "other people's comments",
            "selected model provider",
            "on every later turn of the conversation until newer attachments replace it",
            "Don't use excludes it for one turn at a time",
            "starting a new conversation stops it",
            "With a paid model provider, each of these may be billed as input.",
            "Core's computer resource runs on macOS and Linux, and Windows has none; on Linux this"
            " skill has so far run only its check command, in a test container.",
            "Figma for Government is not supported",
            "View and Collab seats",
            "Starter plan",
            "not yet run against a live Figma account",
            "project folder names and other people's comments with their Figma account ids",
            "Figma's Developer Terms and Acceptable Use Policy apply to your use of the API",
            "a legal reading of how they apply to this skill is still pending",
        ):
            self.assertIn(phrase, description)
        # The terms sentence stands apart, so the release-status sentence changes in one place.
        terms = description.index("Figma's Developer Terms")
        self.assertLess(terms, description.index("Release status"))
        self.assertNotIn("Registry", description[terms : description.index("Release status")])
        # No parity claim with tools that keep tokens in an operating-system keyring.
        self.assertNotIn("keyring", description)
        self.assertNotIn("gog", description)

    def test_release_status_is_one_sentence_in_one_place(self) -> None:
        description = json.loads(read_text(CATALOG_JSON))["description"]
        self.assertEqual(normalized(description).count(RELEASE_STATUS), 1)
        self.assertEqual(description.count("Release status"), 1)
        self.assertEqual(description.count("Registry"), RELEASE_STATUS.count("Registry"))


if __name__ == "__main__":
    unittest.main()
