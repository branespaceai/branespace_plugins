"""The manifest and catalog sidecar pass Core's real validators."""

from __future__ import annotations

import json
import unicodedata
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

VERSION = "0.1.0"
# The public catalog's closing statement, required for plugins that work with a vendor.
VENDOR_NOTICE = (
    "This plugin works with DeepL. It is not made or endorsed by DeepL. "
    "Not yet run against a live DeepL account."
)


def _hidden_characters(text: str) -> list[str]:
    """Control, format, separator and other invisible characters, apart from the ASCII space."""
    return [
        character
        for character in text
        if character != " " and unicodedata.category(character)[0] in {"C", "Z"}
    ]


def _reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise AssertionError(f"duplicate keys: {keys}")
    return dict(pairs)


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
        self.assertEqual(self.manifest["name"], "DeepL")
        self.assertEqual(self.manifest["version"], VERSION)
        self.assertEqual(self.manifest["type"], "skill")
        self.assertEqual(ROOT.name, "skill.deepl")

    def test_project_version_matches_the_manifest(self) -> None:
        pyproject = read_text(ROOT / "pyproject.toml")
        self.assertIn(f'\nversion = "{self.manifest["version"]}"\n', pyproject)
        self.assertIn('\nname = "branespace-skill-deepl"\n', pyproject)
        self.assertNotIn("R&D", pyproject)

    def test_manifest_is_skill_only_and_declares_no_authority(self) -> None:
        self.assertTrue(is_skill_only_manifest(self.manifest))
        self.assertEqual(self.manifest["entrypoints"], {})
        self.assertEqual(self.manifest["capabilities"], {"provides": [], "requires": []})
        self.assertEqual(self.manifest["settings_schema"], {})
        for field in (
            "brane_types", "relation_types", "event_types", "projections", "streams", "migrations",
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
        for path in artifacts:
            validate_runtime_artifact_path(path)
            self.assertFalse((ROOT / path).is_symlink(), path)

    def test_description_supports_automatic_selection_and_discloses_storage(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertEqual(_hidden_characters(description), [])
        # Short facts; test_disclosures checks that the storage clauses stay affirmative and
        # that the personal-data rule is not stated as a guarantee.
        for fact in (
            "curl", "Use when", "own DeepL API key", "its own approval", "free key",
            "permanently", "training", "recognises personal data", "api-free.deepl.com",
            "api.deepl.com", "never uploads documents", "glossaries", "DeepL Write",
            "never changes the account", "own terminal",
        ):
            self.assertIn(fact, description)

    def test_manifest_and_catalog_are_json_without_duplicate_keys(self) -> None:
        for path in (PLUGIN_JSON, CATALOG_JSON):
            json.loads(read_text(path), object_pairs_hook=_reject_duplicates)


class CatalogTests(unittest.TestCase):
    def test_core_catalog_reader_accepts_the_sidecar(self) -> None:
        metadata = read_plugin_catalog_metadata(PLUGIN_JSON, PLUGIN_ID)
        self.assertEqual(set(metadata), {"summary", "description"})
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertEqual(metadata["summary"], raw["summary"])
        self.assertEqual(metadata["description"], raw["description"])

    def test_sidecar_fits_with_headroom(self) -> None:
        # Core's limits: 512 bytes of summary, 4,096 of description and 8,192 for the file.
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertLessEqual(len(raw["summary"].encode("utf-8")), 400)
        self.assertLessEqual(len(raw["description"].encode("utf-8")), 3500)
        self.assertLessEqual(len(CATALOG_JSON.read_bytes()), 6000)

    def test_sidecar_is_honest_about_scope_storage_and_platform(self) -> None:
        raw = json.loads(read_text(CATALOG_JSON))
        for text in (raw["summary"], raw["description"]):
            self.assertEqual(_hidden_characters(text), [])
            self.assertNotIn("R&D", text)
        description = raw["description"]
        self.assertTrue(description.endswith(" " + VENDOR_NOTICE), description[-200:])
        # Short facts, not sentences, so that the catalog's wording can change; test_disclosures
        # checks the storage clauses and the personal-data rule.
        for fact in (
            "own DeepL API key", "2,000 characters", "approval", "August 2026",
            "October 2026", "permanently", "training", "temporarily", "personal data",
            ":fx", "api-free.deepl.com", "api.deepl.com", "never uploads documents",
            "glossaries", "DeepL Write", "does not store it", "untrusted", "model provider",
            "macOS, Linux and Windows", "not on Windows",
        ):
            self.assertIn(fact, description)
        # The key file's name decides the host: the free host comes with the free key.
        self.assertRegex(description, r":fx[^.]*api-free\.deepl\.com[^.]*any other key[^.]*"
                                      r"api\.deepl\.com")


if __name__ == "__main__":
    unittest.main()
