"""The manifest, the catalog sidecar and the skill package pass Core's real validators, fit the Run
read budget, and say honestly what they do."""

from __future__ import annotations

import importlib.util
import json
import re
import unittest
from pathlib import PurePosixPath

from tests.support import (
    CATALOG_JSON,
    HELPER,
    IGNORED_NAMES,
    PLUGIN_ID,
    PLUGIN_JSON,
    README_MD,
    ROOT,
    SKILL_DIR,
    SKILL_MD,
    SKILL_NAME,
    load_manifest,
    normalized,
    read_text,
    skill_files,
)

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
NEEDS_YAML = unittest.skipUnless(
    HAVE_YAML, "Core parses skill frontmatter with PyYAML, not installed here"
)
_LINK = re.compile(r"\]\(([^)\s]+)\)")


def _reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise AssertionError(f"duplicate keys: {keys}")
    return dict(pairs)


def _contents() -> dict[str, bytes]:
    return {path: (ROOT / path).read_bytes() for path in load_manifest()["runtime_artifacts"]}


class ManifestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = load_manifest()

    def test_core_accepts_the_manifest_at_source_and_activation(self) -> None:
        for manifest in (PluginManifest.from_source_mapping(self.manifest),
                         PluginManifest.from_mapping(self.manifest)):
            self.assertEqual(manifest.id, PLUGIN_ID)
            self.assertEqual([skill.name for skill in manifest.skills], [SKILL_NAME])

    def test_identity_follows_first_party_conventions(self) -> None:
        self.assertEqual(self.manifest["id"], PLUGIN_ID)
        self.assertEqual(self.manifest["name"], "QuickBooks Online (curl)")
        self.assertEqual(self.manifest["version"], "0.2.0")
        self.assertEqual(self.manifest["type"], "skill")
        pyproject = read_text(ROOT / "pyproject.toml")
        self.assertIn(f'\nversion = "{self.manifest["version"]}"\n', pyproject)
        self.assertIn('\nname = "branespace-skill-quickbooks"\n', pyproject)
        self.assertIn('"tools/*.py" = "py39"', pyproject)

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

    def test_runtime_artifacts_are_exactly_the_skill_files_and_not_the_helper(self) -> None:
        artifacts = self.manifest["runtime_artifacts"]
        self.assertEqual(artifacts, skill_files())
        for path in artifacts:
            validate_runtime_artifact_path(path)
            self.assertFalse((ROOT / path).is_symlink(), path)
        helper = HELPER.relative_to(ROOT).as_posix()
        self.assertTrue(HELPER.is_file())
        self.assertNotIn(helper, artifacts)
        self.assertNotIn("qbo_session", json.dumps(self.manifest))

    def test_description_supports_automatic_selection(self) -> None:
        description = self.manifest["skills"][0]["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertTrue(description.isascii() and description.isprintable())
        for phrase in (
            "QuickBooks", "curl", "Use when", "own terminal", "records", "summary reports",
            "create or edit estimates only in sandbox companies after the user agrees to the "
            "exact change",
            "Never sends, invoices, voids, deletes or moves money",
            "never writes to a production company",
            "an access token that can do everything in the company",
            "the user renews the one-hour sign-in with the bundled helper in their own "
            "terminal",
            "or to create an estimate or change its message to the customer, private note or "
            "expiration date in a sandbox company.",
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
        self.assertEqual((metadata["summary"], metadata["description"]),
                         (raw["summary"], raw["description"]))

    def test_sidecar_is_honest_about_scope_terms_and_platform(self) -> None:
        raw = json.loads(read_text(CATALOG_JSON))
        self.assertIn("Only in sandbox companies, and only after you agree to the exact change", raw["description"])
        for text in (raw["summary"], raw["description"]):
            self.assertTrue(text.isascii() and text.isprintable())
        self.assertIn("QuickBooks", raw["description"])
        for phrase in ("QuickBooks", "curl", "sandbox"):
            self.assertIn(phrase, raw["description"])
        description = raw["description"]
        for phrase in (
            "never sends", "Intuit's Developer Terms", "Branespace Core does not store",
            "approval of every command", "selected model provider",
            "which runs on macOS, Linux and Windows; the skill works on macOS and Linux.",
            "Not yet run against Intuit",
            "It never sends or emails anything, never creates invoices or payments, never voids "
            "or deletes anything, never moves money and never writes to a production company.",
            "Only in sandbox companies, and only after you agree to the exact change",
            "it never repeats a write whose outcome is unclear",
            "Intuit offers no read-only scope, so the token can do everything in the company",
            "section 3.1(j)", "or substantially similar direct-access interface",
            "without Intuit's prior written permission", "section 8.2(h) makes you answer for",
            "section 3.1(e) forbids training AI models on the data",
            "section 3.1(i) requires your own app",
            "8.2(f) asks for User Data to be deleted within 30 days after a disconnect",
            "Using this skill with a production company is your decision and responsibility",
            "the skill makes no claim that any use complies with Intuit's terms",
            "whether sandbox sample data counts as User Data is not settled",
            "curl can read and send any local file",
        ):
            self.assertIn(phrase, description)
        self.assertNotIn("read-only access", description)
        for field in ("summary", "description"):
            self.assertNotRegex(raw[field], r"(?i)\bfree\b")


class PackageTests(unittest.TestCase):
    def test_frontmatter_matches_the_manifest_byte_for_byte(self) -> None:
        declaration = load_manifest()["skills"][0]
        lines = read_text(SKILL_MD).split("\n")
        self.assertEqual(lines[0], "---")
        end = lines.index("---", 1)
        header = {}
        for line in lines[1:end]:
            key, separator, value = line.partition(": ")
            self.assertEqual(separator, ": ", line)
            self.assertNotIn(key, header)
            header[key] = json.loads(value)
        self.assertEqual(
            header, {"name": declaration["name"], "description": declaration["description"]}
        )
        self.assertTrue(lines[end + 1] == "" and lines[end + 2].startswith("# "))

    @NEEDS_YAML
    def test_core_frontmatter_parser_reads_name_and_description(self) -> None:
        declaration = load_manifest()["skills"][0]
        self.assertEqual(skill_metadata(SKILL_MD.read_bytes()),
                         (declaration["name"], declaration["description"]))

    @NEEDS_YAML
    def test_core_validates_the_packaged_skill(self) -> None:
        validate_skill_artifacts(PluginManifest.from_mapping(load_manifest()), _contents())

    @NEEDS_YAML
    def test_web_shell_import_folder_wraps_the_same_skill(self) -> None:
        files = {
            f"{SKILL_NAME}/{path.name}": path.read_bytes()
            for path in sorted(SKILL_DIR.iterdir())
            if path.name not in IGNORED_NAMES
        }
        manifest, wrapped = wrap_skill_files(files, plugin_id="local.skills.qbotest")
        ours = load_manifest()
        self.assertEqual(manifest["skills"], ours["skills"])
        self.assertEqual(manifest["runtime_artifacts"], ours["runtime_artifacts"])
        self.assertEqual(wrapped, _contents())

    def test_every_resource_fits_one_run_read_budget(self) -> None:
        contents = _contents()
        self.assertLessEqual(len(contents), 32)
        self.assertLessEqual(sum(map(len, contents.values())), 256 * 1024)
        for path, data in contents.items():
            self.assertLessEqual(len(data), 64 * 1024, path)

    def test_relative_links_resolve_to_declared_files(self) -> None:
        declared = set(load_manifest()["runtime_artifacts"])
        for path in declared:
            for target in _LINK.findall(read_text(ROOT / path)):
                if "://" in target or target.startswith("#"):
                    continue
                resolved = (PurePosixPath(path).parent / target).as_posix()
                self.assertIn(resolved, declared, f"{path} links to {target}")
        for target in _LINK.findall(read_text(README_MD)):
            if "://" not in target and not target.startswith("#"):
                self.assertTrue((ROOT / target).is_file(), f"README links to {target}")

    def test_readme_anchors_name_its_own_headings(self) -> None:
        text = read_text(README_MD)
        anchors = {
            re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")
            for heading in re.findall(r"^#{2,3} (.+)$", text, re.MULTILINE)
        }
        targets = [target for target in _LINK.findall(text) if target.startswith("#")]
        self.assertTrue(targets)
        for target in targets:
            self.assertIn(target[1:], anchors, target)

    def test_skill_md_names_each_reference_page_and_never_the_helper_as_a_command(self) -> None:
        text = read_text(SKILL_MD)
        for name in ("commands.md", "safety.md", "setup.md"):
            self.assertIn(f"]({name})", text)
        self.assertNotIn("qbo_session", text)
        self.assertIn("Never run, read or change the helper", normalized(text))


if __name__ == "__main__":
    unittest.main()
