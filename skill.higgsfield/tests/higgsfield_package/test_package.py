"""The manifest, the catalog sidecar and the skill package pass Core's real validators: identity,
the skill-only shape, the runtime artifacts, the frontmatter, the read budgets and the links."""

from __future__ import annotations

import importlib.util
import json
import unittest
from pathlib import PurePosixPath

from higgsfield_harness import support as S
from higgsfield_harness.support import ROOT, SKILL_DIR, normalized, read_text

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
NEEDS_YAML = unittest.skipUnless(HAVE_YAML, "Core's frontmatter parser needs PyYAML")
_LINK = "]("


def _contents() -> dict[str, bytes]:
    return {path: (ROOT / path).read_bytes() for path in S.load_manifest()["runtime_artifacts"]}


def _links(text: str) -> list[str]:
    found, at = [], text.find(_LINK)
    while at >= 0:
        end = text.find(")", at)
        target = text[at + 2 : end]
        if " " not in target:
            found.append(target)
        at = text.find(_LINK, end)
    return found


class ManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = S.load_manifest()

    def test_core_accepts_the_manifest_at_source_and_activation(self) -> None:
        for manifest in (
            PluginManifest.from_source_mapping(self.manifest),
            PluginManifest.from_mapping(self.manifest),
        ):
            self.assertEqual(manifest.id, S.PLUGIN_ID)
            self.assertEqual([skill.name for skill in manifest.skills], [S.SKILL_NAME])

    def test_identity_and_skill_only_shape(self) -> None:
        identity = {key: self.manifest[key] for key in ("id", "name", "version", "type")}
        expected = {"id": S.PLUGIN_ID, "name": S.DISPLAY_NAME, "version": "0.2.0", "type": "skill"}
        self.assertEqual(identity, expected)
        self.assertTrue(is_skill_only_manifest(self.manifest))
        self.assertEqual((self.manifest["entrypoints"], self.manifest["settings_schema"]), ({}, {}))
        self.assertEqual(self.manifest["capabilities"], {"provides": [], "requires": []})
        for field in ("brane_types", "relation_types", "event_types", "projections", "streams"):
            self.assertEqual(self.manifest[field], [], field)
        self.assertEqual(self.manifest["migrations"], [])
        self.assertIn('version = "0.2.0"', (ROOT / "pyproject.toml").read_text(encoding="ascii"))
        self.assertIn('name = "branespace-skill-higgsfield"', read_text(ROOT / "pyproject.toml"))

    def test_skill_declaration_and_runtime_artifacts(self) -> None:
        artifacts = self.manifest["runtime_artifacts"]
        declarations = parse_skill_declarations(
            self.manifest["skills"], runtime_artifacts=tuple(artifacts)
        )
        found = [(d.name, d.path) for d in declarations]
        self.assertEqual(found, [(S.SKILL_NAME, "skills/higgsfield/SKILL.md")])
        self.assertEqual(artifacts, S.skill_files())
        self.assertEqual(artifacts, sorted("skills/higgsfield/" + name for name in S.SKILL_FILES))
        self.assertEqual(len(artifacts), 14)
        for path in artifacts:
            validate_runtime_artifact_path(path)
            self.assertFalse((ROOT / path).is_symlink(), path)

    def test_description_is_the_designed_text(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertEqual(description, S.SKILL_DESCRIPTION)
        self.assertEqual(len(description), 1014)
        self.assertLessEqual(len(description), 1024)
        self.assertTrue(description.isascii())

    def test_manifest_and_catalog_are_json_without_duplicate_keys(self) -> None:
        def reject_duplicates(pairs):
            keys = [key for key, _ in pairs]
            self.assertEqual(len(keys), len(set(keys)))
            return dict(pairs)

        for path in (S.PLUGIN_JSON, S.CATALOG_JSON):
            json.loads(read_text(path), object_pairs_hook=reject_duplicates)


class CatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.raw = json.loads(read_text(S.CATALOG_JSON))
        self.description = self.raw["description"]

    def test_core_catalog_reader_accepts_the_sidecar(self) -> None:
        metadata = read_plugin_catalog_metadata(S.PLUGIN_JSON, S.PLUGIN_ID)
        self.assertEqual(
            metadata, {"summary": self.raw["summary"], "description": self.description}
        )
        self.assertEqual(
            sorted(self.raw), ["description", "plugin_id", "schema_version", "summary"]
        )
        self.assertEqual((self.raw["schema_version"], self.raw["plugin_id"]), (1, S.PLUGIN_ID))
        self.assertLessEqual(len(S.CATALOG_JSON.read_bytes()), 8192)
        self.assertLessEqual(len(self.raw["summary"].encode()), 512)
        self.assertLessEqual(len(self.description.encode()), 4096)

    def test_summary_and_description_are_the_designed_texts(self) -> None:
        self.assertEqual(self.raw["summary"], S.SUMMARY)
        self.assertEqual(self.description, S.CATALOG_DESCRIPTION)
        self.assertEqual(len(self.description.encode("ascii")), 3717)
        places = [self.description.index(sentence) for sentence in S.SENTENCES]
        self.assertEqual(places, sorted(places), "P1 to P9 in order")
        self.assertTrue(self.description.endswith(S.P9))

    def test_release_status_is_one_sentence_in_one_place(self) -> None:
        # Since the owner's catalog rewrite of 2026-11-30 the README's install sentence is the
        # one place that names the Registry; the catalog names it nowhere.
        readme = normalized(read_text(S.README_MD))
        self.assertEqual(readme.count(S.P8), 1)
        self.assertEqual(readme.count("Registry"), S.P8.count("Registry"))
        for text in (self.description, readme):
            self.assertNotIn("Release status", text)
        self.assertNotIn("Registry", self.description)
        for path in (S.SKILL_MD, S.COMMANDS_MD, S.SAFETY_MD, S.SETUP_MD):
            self.assertNotIn("Registry", read_text(path), path.name)
        self.assertNotIn(S.P8, normalized(read_text(S.AGENTS_MD)))
        self.assertNotIn("Registry", self.raw["summary"], "the summary names no Registry")


class SkillPackageTests(unittest.TestCase):
    def test_frontmatter_matches_the_manifest_byte_for_byte(self) -> None:
        declaration = S.load_manifest()["skills"][0]
        header = "---\nname: " + json.dumps(declaration["name"]) + "\ndescription: "
        header += json.dumps(declaration["description"]) + "\n---\n\n# "
        self.assertTrue(S.SKILL_MD.read_bytes().startswith(header.encode("ascii")))
        lines = read_text(S.SKILL_MD).split("\n")
        self.assertEqual(lines.index("---", 1), 3)
        values = {}
        for line in lines[1:3]:
            key, separator, value = line.partition(": ")
            self.assertEqual(separator, ": ", line)
            values[key] = json.loads(value)
        expected = {"name": declaration["name"], "description": declaration["description"]}
        self.assertEqual(values, expected)

    @NEEDS_YAML
    def test_core_frontmatter_parser_reads_name_and_description(self) -> None:
        declaration = S.load_manifest()["skills"][0]
        found = skill_metadata(S.SKILL_MD.read_bytes())
        self.assertEqual(found, (declaration["name"], declaration["description"]))

    @NEEDS_YAML
    def test_core_validates_the_packaged_skill(self) -> None:
        validate_skill_artifacts(PluginManifest.from_mapping(S.load_manifest()), _contents())

    @NEEDS_YAML
    def test_web_shell_import_folder_wraps_the_same_skill_and_scripts(self) -> None:
        files = {
            f"{S.SKILL_NAME}/{path.name}": path.read_bytes()
            for path in sorted(SKILL_DIR.iterdir())
            if path.name not in S.IGNORED_NAMES
        }
        manifest, wrapped = wrap_skill_files(files, plugin_id="local.skills.htest")
        ours = S.load_manifest()
        self.assertEqual(manifest["skills"], ours["skills"])
        self.assertEqual(manifest["runtime_artifacts"], ours["runtime_artifacts"])
        self.assertEqual(wrapped, _contents())

    def test_every_resource_fits_the_read_budget(self) -> None:
        contents = _contents()
        for path, data in contents.items():
            self.assertLess(len(data), 64 * 1024, path)
        documents = sum(len(data) for path, data in contents.items() if path.endswith(".md"))
        self.assertLessEqual(documents, 128 * 1024)
        self.assertEqual(sum(path.endswith(".md") for path in contents), 4)

    def test_relative_links_resolve_to_declared_files(self) -> None:
        declared = set(S.load_manifest()["runtime_artifacts"])
        for path in declared:
            if path.endswith(".md"):
                for target in _links(read_text(ROOT / path)):
                    if "://" not in target and not target.startswith("#"):
                        resolved = (PurePosixPath(path).parent / target).as_posix()
                        self.assertIn(resolved, declared, f"{path} links to {target}")
        for document in (S.README_MD, S.AGENTS_MD):
            for target in _links(read_text(document)):
                if "://" not in target and not target.startswith("#"):
                    self.assertTrue((ROOT / target).is_file(), f"{document.name} links to {target}")
        for name in ("commands.md", "safety.md", "setup.md"):
            self.assertIn(f"]({name})", read_text(S.SKILL_MD))

    def test_readme_anchors_exist(self) -> None:
        text = read_text(S.README_MD)
        headings = {
            line.lstrip("#").strip().lower().replace(" ", "-")
            for line in text.splitlines()
            if line.startswith("#")
        }
        for target in _links(text):
            if target.startswith("#"):
                self.assertIn(target[1:], headings, target)


if __name__ == "__main__":
    unittest.main()
