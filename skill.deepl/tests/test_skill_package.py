"""The skill package passes Core's skill validators and fits the Run read budget."""

from __future__ import annotations

import importlib.util
import json
import re
import unittest
from pathlib import PurePosixPath

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    IGNORED_NAMES,
    README_MD,
    ROOT,
    SAFETY_MD,
    SETUP_MD,
    SKILL_DIR,
    SKILL_MD,
    SKILL_NAME,
    load_manifest,
    normalized,
    read_text,
)

from branespace.app.services.extensions.management.skills.packages import (
    skill_metadata,
    validate_skill_artifacts,
    wrap_skill_files,
)
from branespace.kernel.domain.extensions.plugins import PluginManifest

HAVE_YAML = importlib.util.find_spec("yaml") is not None
NEEDS_YAML = unittest.skipUnless(
    HAVE_YAML, "Core parses skill frontmatter with PyYAML, not installed here"
)
_LINK = re.compile(r"\]\(([^)\s]+)\)")
_COST_CLAIM = re.compile(
    r"\b(no charge|costs? nothing|free of charge|not billed|not counted|counted nothing"
    r"|nothing was counted|nothing was translated or counted)\b"
)
# What may back a claim that something costs nothing: a marked inference, a marked open point,
# or the DeepL page that says so.
_EVIDENCE = ("(not verified)", "(inferred", "DeepL's translate reference")


def _unsupported_cost_claims(text: str) -> list[str]:
    """Sentences that say something costs or counts nothing without naming their evidence."""
    return [
        sentence
        for sentence in re.split(r"(?<=[.!?])\s+", normalized(text))
        if _COST_CLAIM.search(sentence) and not any(mark in sentence for mark in _EVIDENCE)
    ]


def _contents() -> dict[str, bytes]:
    return {path: (ROOT / path).read_bytes() for path in load_manifest()["runtime_artifacts"]}


class FrontmatterTests(unittest.TestCase):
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
            # Double-quoted JSON strings are also plain YAML scalars.
            header[key] = json.loads(value)
        self.assertEqual(
            header, {"name": declaration["name"], "description": declaration["description"]}
        )
        self.assertTrue(lines[end + 1] == "" and lines[end + 2].startswith("# "))

    @NEEDS_YAML
    def test_core_frontmatter_parser_reads_name_and_description(self) -> None:
        declaration = load_manifest()["skills"][0]
        self.assertEqual(
            skill_metadata(SKILL_MD.read_bytes()), (declaration["name"], declaration["description"])
        )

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
        manifest, wrapped = wrap_skill_files(files, plugin_id="local.skills.dtest")
        ours = load_manifest()
        self.assertEqual(manifest["skills"], ours["skills"])
        self.assertEqual(manifest["runtime_artifacts"], ours["runtime_artifacts"])
        self.assertEqual(wrapped, _contents())


class BudgetTests(unittest.TestCase):
    def test_every_resource_fits_one_run_read_budget(self) -> None:
        contents = _contents()
        self.assertLessEqual(len(contents), 32)
        self.assertLessEqual(sum(map(len, contents.values())), 256 * 1024)
        for path, data in contents.items():
            # Core reads at most 64 KiB per resource; keep a quarter free for later wording.
            self.assertLessEqual(len(data), 48 * 1024, path)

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

    def test_no_document_states_an_unverified_cost_as_fact(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SETUP_MD, SAFETY_MD, README_MD, AGENTS_MD,
                     CATALOG_JSON):
            self.assertEqual(_unsupported_cost_claims(read_text(path)), [], path.name)
        for text in ("The usage check costs nothing.", "DeepL lists no charge for it.",
                     "A refused request is not counted."):
            self.assertTrue(_unsupported_cost_claims(text), text)
        for text in ("DeepL lists no charge for it (not verified).",
                     "Nothing was translated or counted (inferred).",
                     "DeepL's translate reference says that it is not billed."):
            self.assertEqual(_unsupported_cost_claims(text), [], text)

    def test_skill_md_names_each_reference_page(self) -> None:
        text = read_text(SKILL_MD)
        for name in ("commands.md", "safety.md", "setup.md"):
            self.assertIn(f"]({name})", text)


if __name__ == "__main__":
    unittest.main()
