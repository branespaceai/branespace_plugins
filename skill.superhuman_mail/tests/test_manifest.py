"""The manifest and catalog sidecar pass Core's real validators and say honestly what they do."""

from __future__ import annotations

import json
import unittest

from tests.support import (
    CATALOG_JSON,
    PLUGIN_ID,
    PLUGIN_JSON,
    ROOT,
    SKILL_NAME,
    hidden_characters,
    load_manifest,
    read_text,
    skill_files,
)

from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog_metadata
from branespace.kernel.domain.extensions._plugin_manifest_shape import is_skill_only_manifest
from branespace.kernel.domain.extensions.plugins import PluginManifest
from branespace.kernel.domain.extensions.runtime_artifacts import validate_runtime_artifact_path
from branespace.kernel.domain.extensions.skills import parse_skill_declarations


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
        self.assertEqual(self.manifest["name"], "Superhuman Mail (mcporter)")
        self.assertEqual(self.manifest["version"], "0.2.0")
        self.assertEqual(self.manifest["type"], "skill")

    def test_project_version_matches_the_manifest(self) -> None:
        pyproject = read_text(ROOT / "pyproject.toml")
        self.assertIn(f'\nversion = "{self.manifest["version"]}"\n', pyproject)
        self.assertIn('\nname = "branespace-skill-superhuman-mail"\n', pyproject)

    def test_manifest_is_skill_only_and_declares_no_authority(self) -> None:
        self.assertTrue(is_skill_only_manifest(self.manifest))
        self.assertEqual(self.manifest["entrypoints"], {})
        self.assertEqual(self.manifest["capabilities"], {"provides": [], "requires": []})
        self.assertEqual(self.manifest["settings_schema"], {})
        for field in ("brane_types", "relation_types", "event_types", "projections", "streams",
                      "migrations"):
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

    def test_description_supports_automatic_selection(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertEqual(hidden_characters(description), [])
        for phrase in (
            "Superhuman",
            "mcporter",
            "Use when",
            "own terminal",
            "Never sends, updates or discards anything",
            "creates a draft only after the user agrees to the exact recipients or thread, "
            "subject and text",
            "The sign-in can do everything the user can do in Superhuman, including sending",
            "the user's approval of each command",
        ):
            self.assertIn(phrase, description)
        self.assertNotIn("read-only", description)

    def test_manifest_and_sidecar_are_json_without_duplicate_keys(self) -> None:
        json.loads(read_text(PLUGIN_JSON), object_pairs_hook=_reject_duplicates)
        json.loads(read_text(CATALOG_JSON), object_pairs_hook=_reject_duplicates)


class CatalogTests(unittest.TestCase):
    def test_core_catalog_reader_accepts_the_sidecar(self) -> None:
        metadata = read_plugin_catalog_metadata(PLUGIN_JSON, PLUGIN_ID)
        self.assertEqual(set(metadata), {"summary", "description"})
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertEqual(metadata["summary"], raw["summary"])
        self.assertEqual(metadata["description"], raw["description"])

    def test_sidecar_is_honest_about_scope_and_platform(self) -> None:
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertIn("It never sends", raw["description"])
        for text in (raw["summary"], raw["description"]):
            self.assertEqual(hidden_characters(text), [])
        self.assertIn("Superhuman", raw["description"])
        for phrase in ("Superhuman", "mcporter"):
            self.assertIn(phrase, raw["description"])
        description = raw["description"]
        for phrase in (
            "Only after you agree to the exact recipients or thread, subject and text",
            "It never sends, updates or discards anything",
            "you send every draft from Superhuman yourself",
            "only when you ask a question that needs it",
            "AI subprocessors",
            "plaintext",
            "not in your operating system's keyring",
            "Branespace Core does not store them",
            "the sign-in can do everything you can do in Superhuman, including sending",
            "Superhuman documents no way to revoke it on its side",
            "approval of every command",
            "treats all of it as untrusted data",
            "selected model provider",
            "runs on macOS, Linux and Windows",
            "on Windows a conversation may run only Windows PowerShell commands",
            "supported only on macOS today",
            "Not yet run against a live Superhuman account",
            "every tool argument name is unconfirmed until your first live check",
        ):
            self.assertIn(phrase, description)
        self.assertNotIn("read-only access", description)


if __name__ == "__main__":
    unittest.main()
