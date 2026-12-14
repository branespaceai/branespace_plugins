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
        self.assertEqual(self.manifest["name"], "Hostinger Email (curl)")
        self.assertEqual(self.manifest["version"], "0.2.1")
        self.assertEqual(self.manifest["type"], "skill")

    def test_project_version_matches_the_manifest(self) -> None:
        pyproject = read_text(ROOT / "pyproject.toml")
        self.assertIn(f'\nversion = "{self.manifest["version"]}"\n', pyproject)
        self.assertIn('\nname = "branespace-skill-hostinger-mail"\n', pyproject)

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
            "Hostinger",
            "curl",
            "Use when",
            "own terminal",
            "Mail API token, which can do everything in the chosen mailboxes, including sending "
            "and permanently deleting mail",
            "never deletes, moves or flags mail itself",
            "never repeats a send whose outcome is unclear",
            "sends an email only after the user agrees to the exact recipients, subject and text",
            "api.mail.hostinger.com",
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
        self.assertIn("only after you agree to the exact recipients, subject and text", raw["description"])
        for text in (raw["summary"], raw["description"]):
            self.assertEqual(hidden_characters(text), [])
        self.assertIn("Hostinger", raw["description"])
        for phrase in ("Hostinger", "curl"):
            self.assertIn(phrase, raw["description"])
        description = raw["description"]
        for phrase in (
            "never deletes",
            "It never deletes, moves or flags mail",
            "Hostinger marks the original of a reply answered",
            "It sends an email only after you agree to the exact recipients, subject and text",
            "never repeats a send whose outcome is unclear",
            "only when you agree that the message will be marked read",
            "Hostinger offers no read-only token",
            "a Mail API token can do everything in the mailboxes you choose for it, including "
            "sending and permanently deleting mail",
            "whose effect on sends through the API is not verified",
            "Branespace Core does not store",
            "approval of every command",
            "curl can read and send any local file",
            "treats it as untrusted data",
            "sent mail cannot be recalled",
            "selected model provider",
            "runs on macOS, Linux and Windows",
            "on Windows, where a conversation may run only Windows PowerShell commands",
            "Not yet run against a live Hostinger mailbox",
        ):
            self.assertIn(phrase, description)
        self.assertNotIn("read-only access", description)


if __name__ == "__main__":
    unittest.main()
