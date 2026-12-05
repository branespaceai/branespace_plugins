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
        self.assertEqual(self.manifest["name"], "Runway (curl)")
        self.assertEqual(self.manifest["version"], "0.2.0")
        self.assertEqual(self.manifest["type"], "skill")

    def test_project_version_matches_the_manifest(self) -> None:
        pyproject = read_text(ROOT / "pyproject.toml")
        self.assertIn(f'\nversion = "{self.manifest["version"]}"\n', pyproject)
        self.assertIn('\nname = "branespace-skill-runway"\n', pyproject)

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
            "Runway",
            "curl",
            "Use when",
            "own terminal",
            "credits",
            "Every generation shows its exact credit cost",
            "runs only after the user approves it",
            "never repeated when its outcome is unclear",
            "the user's developer API key, which can spend the project's whole credit balance "
            "and delete tasks",
            "never downloads outputs",
            "api.dev.runwayml.com",
        ):
            self.assertIn(phrase, description)
        self.assertNotIn("read-only", description)
        self.assertNotRegex(description, r"(?i)\bfree\b")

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

    def test_sidecar_is_honest_about_scope_spending_and_platform(self) -> None:
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertIn(
            "only after you agree to its exact prompt, image links, settings and credit cost",
            raw["description"],
        )
        for text in (raw["summary"], raw["description"]):
            self.assertEqual(hidden_characters(text), [])
        self.assertIn("Runway", raw["description"])
        for phrase in ("Runway", "curl", "credit"):
            self.assertIn(phrase, raw["description"])
        description = raw["description"]
        for phrase in (
            "credits",
            "never downloads",
            "never downloads outputs, never uploads local files, never changes Runway's "
            "moderation settings and never uses other models or routes",
            "only after you agree to its exact prompt, image links, settings and credit cost, "
            "which it states with your current balance first",
            "never repeats a generation whose outcome is unclear",
            "It cancels a running task only when you ask and agree that a task finishing in "
            "between is deleted with its output.",
            "Runway offers no read-only, scoped or spend-capped key: your key can spend the "
            "project's whole prepaid credit balance and delete tasks",
            "the project's prepaid balance with auto-billing off is the hard stop",
            "Runway charges generations even when moderation blocks their output",
            "its Terms let it use inputs and outputs to train its models",
            "Branespace Core does not store",
            "approval of every command",
            "curl can read and send any local file",
            "selected model provider",
            "which runs on macOS, Linux and Windows; the skill works on macOS and Linux.",
            "Not yet run against the live Runway API",
        ):
            self.assertIn(phrase, description)
        self.assertNotIn("read-only access", description)


if __name__ == "__main__":
    unittest.main()
