"""The manifest and catalog sidecar pass Core's real validators."""

from __future__ import annotations

import json
import re
import unicodedata
import unittest

from tests.support import (
    CATALOG_JSON,
    DISPLAY_NAME,
    DUCKDB_VERSION,
    MAX_FILES,
    MAX_LIMIT,
    MAXROWS,
    MAXWIDTH,
    PLUGIN_ID,
    PLUGIN_JSON,
    PLUGIN_VERSION,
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

_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}


def _stated_figures(text: str) -> dict[str, set[str]]:
    """The row caps, widths, file counts and versions a public text states, if any."""
    return {
        "rows": {figure.replace(",", "") for figure in re.findall(r"(\d[\d,]*) rows", text)},
        "characters": {figure for figure in re.findall(r"(\d+) characters", text)},
        "files": {
            str(_NUMBER_WORDS.get(word, word))
            for word in re.findall(r"(\w+) files", text)
            if word in _NUMBER_WORDS or word.isdigit()
        },
        "versions": set(re.findall(r"\b\d+\.\d+\.\d+\b", text)),
    }


# The policy's figures (the print cap and the load limit for rows): a public text may leave any of
# them out, but never states another one.
_POLICY_FIGURES = {
    "rows": {MAXROWS.split()[1], str(MAX_LIMIT)},
    "characters": {MAXWIDTH.split()[1]},
    "files": {str(MAX_FILES)},
    "versions": {DUCKDB_VERSION},
}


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
        self.assertEqual(self.manifest["name"], DISPLAY_NAME)
        self.assertEqual(self.manifest["version"], PLUGIN_VERSION)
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

    def test_description_supports_selection_and_states_the_limits(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertEqual(_hidden_characters(description), [])
        lowered = description.lower()
        # What it does and when, so that the Agent can select it.
        for word in ("csv", "parquet", "json", "duckdb", "use when", "sql"):
            self.assertIn(word, lowered)
        # The disclosures, by their key words: where output goes, file text as data, the
        # version, and that the user installs DuckDB. Any cap or version it states is the policy's.
        for token in ("model provider", "instructions", DUCKDB_VERSION, "terminal"):
            self.assertIn(token, lowered)
        for kind, figures in _stated_figures(lowered).items():
            self.assertLessEqual(figures, _POLICY_FIGURES[kind], kind)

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

    def test_sidecar_is_honest_about_scope_data_and_independence(self) -> None:
        raw = json.loads(read_text(CATALOG_JSON))
        for text in (raw["summary"], raw["description"]):
            self.assertEqual(_hidden_characters(text), [])
        self.assertIn("read-only", raw["summary"])
        description = normalized(raw["description"]).lower()
        # The disclosures, by their key words: where output goes, untrusted file text, who
        # installs which version, the Windows limit, independence and the untested state.
        for token in ("model provider", "untrusted", DUCKDB_VERSION, "yourself", "powershell",
                      "endorsed", "not yet run"):
            self.assertIn(token, description)
        for kind, figures in _stated_figures(description).items():
            self.assertLessEqual(figures, _POLICY_FIGURES[kind], kind)


if __name__ == "__main__":
    unittest.main()
