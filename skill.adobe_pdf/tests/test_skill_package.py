"""The skill package passes Core's skill validators, fits the read budget and pins the script."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import unittest
from pathlib import PurePosixPath

from tests.support import (
    IGNORED_NAMES,
    README_MD,
    ROOT,
    SCRIPT,
    SKILL_DIR,
    SKILL_FILES,
    SKILL_MD,
    SKILL_NAME,
    load_manifest,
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
    def test_web_shell_import_folder_wraps_the_same_skill_and_keeps_the_script(self) -> None:
        files = {
            f"{SKILL_NAME}/{path.name}": path.read_bytes()
            for path in sorted(SKILL_DIR.iterdir())
            if path.name not in IGNORED_NAMES
        }
        manifest, wrapped = wrap_skill_files(files, plugin_id="local.skills.stest")
        ours = load_manifest()
        self.assertEqual(manifest["skills"], ours["skills"])
        self.assertEqual(manifest["runtime_artifacts"], ours["runtime_artifacts"])
        self.assertEqual(wrapped, _contents())
        self.assertEqual(wrapped[f"skills/{SKILL_NAME}/adobe_pdf.py"], SCRIPT.read_bytes())


class BudgetTests(unittest.TestCase):
    def test_every_resource_fits_one_run_read_budget(self) -> None:
        contents = _contents()
        self.assertEqual(sorted(PurePosixPath(p).name for p in contents), sorted(SKILL_FILES))
        self.assertLessEqual(sum(map(len, contents.values())), 256 * 1024)
        for path, data in contents.items():
            self.assertLessEqual(len(data), 64 * 1024, path)
        self.assertLessEqual(len(contents[f"skills/{SKILL_NAME}/SKILL.md"]), 32 * 1024)

    def test_relative_links_resolve_to_declared_files(self) -> None:
        declared = set(load_manifest()["runtime_artifacts"])
        for path in declared:
            if not path.endswith(".md"):
                continue
            for target in _LINK.findall(read_text(ROOT / path)):
                if "://" in target or target.startswith("#"):
                    continue
                resolved = (PurePosixPath(path).parent / target).as_posix()
                self.assertIn(resolved, declared, f"{path} links to {target}")
        for target in _LINK.findall(read_text(README_MD)):
            if "://" not in target and not target.startswith("#"):
                self.assertTrue((ROOT / target).is_file(), f"README links to {target}")

    def test_skill_md_names_each_reference_page(self) -> None:
        text = read_text(SKILL_MD)
        for name in ("commands.md", "safety.md", "setup.md"):
            self.assertIn(f"]({name})", text)


class ScriptPinTests(unittest.TestCase):
    def test_readme_pins_the_shipped_script_digest(self) -> None:
        (line,) = [
            line
            for line in read_text(README_MD).splitlines()
            if line.startswith("Script SHA-256: ")
        ]
        self.assertEqual(line, "Script SHA-256: " + hashlib.sha256(SCRIPT.read_bytes()).hexdigest())

    def test_script_version_is_the_plugin_version(self) -> None:
        self.assertIn(f'VERSION = "{load_manifest()["version"]}"', read_text(SCRIPT))


if __name__ == "__main__":
    unittest.main()
