"""Manifest, catalog and source-folder rules, checked with Core's own readers."""

import ast
import json
import sys
import unittest
from pathlib import Path

from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog
from branespace.kernel.domain.extensions.plugins import PluginManifest

ROOT = Path(__file__).resolve().parents[1]
GENERATED = frozenset({"__pycache__", ".ruff_cache", ".pytest_cache", ".DS_Store"})


def generated(path):
    return bool(GENERATED.intersection(path.relative_to(ROOT).parts))


class PackageTests(unittest.TestCase):
    def test_manifest_is_valid_core_source_and_declares_every_runtime_module(self):
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="ascii"))
        parsed = PluginManifest.from_source_mapping(manifest)
        self.assertEqual((parsed.id, parsed.version), ("ai.branespace.provider.mistral", "0.2.0"))
        self.assertEqual(manifest["name"], "Mistral AI")
        modules = sorted(
            path.relative_to(ROOT).as_posix() for path in (ROOT / "mistral_provider").glob("*.py")
        )
        self.assertEqual(sorted(manifest["runtime_artifacts"]), modules)

    def test_catalog_is_accepted_by_core_and_states_egress_and_independence(self):
        catalog = read_plugin_catalog(ROOT / "plugin.json", "ai.branespace.provider.mistral")
        self.assertIsNotNone(catalog)
        for phrase in (
            "api.mistral.ai",
            "not made or endorsed by Mistral AI",
            "Not yet run against a live Mistral account",
        ):
            self.assertIn(phrase, catalog.description)

    def test_runtime_imports_only_the_standard_library_core_facade_and_itself(self):
        for path in sorted((ROOT / "mistral_provider").glob("*.py")):
            tree = ast.parse(path.read_text(encoding="ascii"))
            names = [
                alias.name
                for node in ast.walk(tree)
                if isinstance(node, ast.Import)
                for alias in node.names
            ]
            names += [node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
            for name in names:
                with self.subTest(module=path.name, imported=name):
                    self.assertTrue(
                        name.split(".")[0] in sys.stdlib_module_names
                        or name == "mistral_provider"
                        or name.startswith(("mistral_provider.", "branespace.plugin_api."))
                    )

    def test_sources_are_printable_ascii_lf_and_within_structural_limits(self):
        for path in sorted(ROOT.rglob("*")):
            if path.is_dir() or generated(path):
                continue
            data = path.read_bytes()
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                self.assertTrue(all(32 <= byte <= 126 or byte == 10 for byte in data))
                self.assertTrue(data.endswith(b"\n"))
                self.assertLessEqual(data.count(b"\n"), 1000)
        for folder in [ROOT, *(path for path in ROOT.rglob("*") if path.is_dir())]:
            if folder != ROOT and generated(folder):
                continue
            entries = [entry for entry in folder.iterdir() if entry.name not in GENERATED]
            with self.subTest(folder=folder.relative_to(ROOT).as_posix()):
                self.assertLessEqual(len(entries), 15)


if __name__ == "__main__":
    unittest.main()
