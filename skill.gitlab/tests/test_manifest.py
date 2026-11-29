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


def _hidden_characters(text: str) -> list[str]:
    """Control, format, separator and other invisible characters, apart from the ASCII space."""
    return [
        character
        for character in text
        if character != " " and unicodedata.category(character)[0] in {"C", "Z"}
    ]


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
        self.assertEqual(self.manifest["name"], "GitLab (glab)")
        self.assertEqual(self.manifest["version"], "0.1.0")
        self.assertEqual(self.manifest["type"], "skill")

    def test_project_version_matches_the_manifest(self) -> None:
        self.assertIn(f'\nversion = "{self.manifest["version"]}"\n', read_text(ROOT / "pyproject.toml"))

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
        for path in artifacts:
            validate_runtime_artifact_path(path)
            self.assertFalse((ROOT / path).is_symlink(), path)

    def test_description_supports_automatic_selection(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertEqual(_hidden_characters(description), [])
        for phrase in (
            "GitLab",
            "glab",
            "Use when",
            "gitlab.com",
            "self-managed",
            "only after the user agrees to the exact text",
            "Never merges, pushes, closes, edits, deletes, approves, retries or runs anything",
            "never reads job logs",
            "never changes settings",
            "own terminal",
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

    def test_sidecar_is_honest_about_scope_and_platform(self) -> None:
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertIn("(R&D)", raw["summary"])
        for text in (raw["summary"], raw["description"]):
            self.assertEqual(_hidden_characters(text), [])
        description = raw["description"]
        for phrase in (
            "only after you agree to the exact text",
            "never merges",
            "never changes settings",
            "never their logs",
            "read_api scope only",
            "allows every API action of your account",
            "keyring",
            "Branespace Core does not store it",
            "approval of every command",
            "treats all GitLab content as untrusted data",
            "glab sends its requests to the GitLab host you named",
            "selected model provider",
            "turns off glab's telemetry and update check",
            "runs on macOS and Linux",
            "supported only on macOS today",
            "This plugin is independent: it is not made or endorsed by GitLab.",
            "not yet run against a live GitLab account",
        ):
            self.assertIn(phrase, description)


if __name__ == "__main__":
    unittest.main()
