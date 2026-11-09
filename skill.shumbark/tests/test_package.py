"""The skill's package: what Core requires of it, and that it matches the Studio beside it."""

from __future__ import annotations

import json
import os
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STUDIO = ROOT.parent / "shumbark"
CORE = Path(os.environ.get("BRANESPACE_CORE_ROOT", ROOT.parents[1] / "branespace"))
CORE_PYTHON = CORE / ".venv" / "bin" / "python"
SKILL = ROOT / "skills" / "shumbark-scenes"
VALIDATE = """
import json, sys
from pathlib import Path
from branespace.kernel.domain.extensions._plugin_manifest_shape import is_skill_only_manifest
from branespace.kernel.domain.extensions.plugins import PluginManifest
value = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
print(is_skill_only_manifest(value), PluginManifest.from_mapping(value).skills[0].name)
"""


def manifest() -> dict:
    return json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))


class PackageTests(unittest.TestCase):
    def test_every_artifact_exists_and_nothing_else_is_packaged(self) -> None:
        listed = sorted(manifest()["runtime_artifacts"])
        found = sorted(str(path.relative_to(ROOT)) for path in SKILL.iterdir())
        self.assertEqual(listed, found)

    def test_the_declaration_matches_the_skill_document(self) -> None:
        skill = manifest()["skills"][0]
        document = (ROOT / skill["path"]).read_text(encoding="utf-8")
        self.assertLessEqual(len(document.encode("utf-8")), 64 * 1024)
        self.assertLessEqual(len(skill["description"]), 1024)
        self.assertEqual(
            document.split("---\n", 2)[1],
            f"name: {json.dumps(skill['name'])}\ndescription: {json.dumps(skill['description'])}\n",
        )

    def test_the_links_in_the_document_lead_somewhere(self) -> None:
        document = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        links = re.findall(r"\]\(([^)]+)\)", document)
        self.assertEqual(sorted(links), ["change-sets.md", "parameters.md", "physical-values.md"])
        for link in links:
            self.assertTrue((SKILL / link).is_file(), link)

    def test_it_declares_no_authority(self) -> None:
        value = manifest()
        self.assertEqual(value["entrypoints"], {})
        self.assertEqual(value["capabilities"], {"provides": [], "requires": []})

    def test_it_names_no_third_party_product(self) -> None:
        for path in (
            *SKILL.iterdir(),
            ROOT / "catalog.json",
            ROOT / "README.md",
            ROOT / "plugin.json",
        ):
            text = path.read_text(encoding="utf-8").casefold()
            for mark in ("3ds", "autodesk"):
                self.assertNotIn(mark, text, path.name)

    @unittest.skipUnless((STUDIO / "plugin.json").is_file(), "the Studio is not beside this plugin")
    def test_it_is_at_the_version_of_the_studio_it_describes(self) -> None:
        version = json.loads((STUDIO / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertEqual(manifest()["version"], version)
        self.assertIn(f"Release {version}.", (SKILL / "parameters.md").read_text(encoding="utf-8"))
        self.assertIn(
            f'version = "{version}"', (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        )

    @unittest.skipUnless(CORE_PYTHON.is_file(), "no Core checkout with a .venv")
    def test_core_accepts_it_as_skill_only(self) -> None:
        completed = subprocess.run(
            (str(CORE_PYTHON), "-I", "-B", "-c", VALIDATE, str(ROOT / "plugin.json")),
            env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": os.environ.get("PATH", "")},
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(completed.stdout.strip(), "True shumbark-scenes")


if __name__ == "__main__":
    unittest.main()
