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
        self.assertEqual(self.manifest["name"], "Outlook Calendar")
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

    def test_runtime_artifacts_are_exactly_the_skill_files(self) -> None:
        artifacts = self.manifest["runtime_artifacts"]
        self.assertEqual(artifacts, skill_files())
        for path in artifacts:
            validate_runtime_artifact_path(path)
            self.assertFalse((ROOT / path).is_symlink(), path)

    def test_description_supports_automatic_selection(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        for phrase in (
            "Outlook",
            "Microsoft Graph",
            "curl",
            "Use when",
            "Never invites anyone",
            "own terminal",
        ):
            self.assertIn(phrase, description)
        self.assertEqual(hidden_characters(description), [])

    def test_hidden_character_check_sees_json_escapes(self) -> None:
        decoded = json.loads('"a\\u2028b\\u00adc\\td\\u00a0e f"')
        self.assertEqual(hidden_characters(decoded), ["\u2028", "\u00ad", "\t", "\u00a0"])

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

    def test_sidecar_is_honest_about_scope_egress_and_platform(self) -> None:
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertIn("(R&D)", raw["summary"])
        description = raw["description"]
        for phrase in (
            "never to invite anyone",
            "never to answer, change, move, cancel or delete events",
            "only after you agree to its exact subject, time, place and note",
            "your own Microsoft Entra app",
            "keyring",
            "Branespace Core does not store any token",
            "the Agent never opens",
            "can also change and delete events",
            "Microsoft sends an invitation to every guest of a new event",
            "approval of every command",
            "Each command sends its request to Microsoft",
            "selected model provider",
            "treats all calendar content as untrusted data",
            "runs on macOS and Linux",
            "the skill works on both",
            "not made or endorsed by Microsoft",
            # The curl skills' caveat: the token files are protected only by shapes and approval.
            "curl can read and send any local file, so the exact command shapes, the pinned API "
            "host and your approval of every command are what protect your calendar and the token "
            "files.",
            "This plugin has not been published to a Registry yet, so for now it is installed from "
            "a local folder.",
            "R&D candidate: not yet run against a live Microsoft account or a real Ortie binary.",
        ):
            self.assertIn(phrase, description)
        # Core installs signed Registry packages since ADR-176.
        self.assertNotIn("Core cannot yet install", description)
        self.assertTrue(description.endswith("or a real Ortie binary."))
        for field in ("summary", "description"):
            self.assertEqual(hidden_characters(raw[field]), [], field)


if __name__ == "__main__":
    unittest.main()
