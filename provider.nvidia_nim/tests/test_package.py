"""Package shape: Core-readable metadata, declared artifacts and repository limits."""

import json
import os
import re
import unittest
from pathlib import Path

from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog_metadata
from branespace.kernel.domain.extensions.plugins import PluginManifest
from fixtures import PRIVATE

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "plugin.json").read_text())


def source_files():
    for path in sorted(ROOT.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts and ".ruff_cache" not in path.parts:
            yield path


class PackageTests(unittest.TestCase):
    def test_core_parses_the_manifest_and_catalog_prose(self):
        manifest = PluginManifest.from_source_mapping(MANIFEST)
        self.assertEqual(manifest.id, "ai.branespace.provider.nvidia_nim")
        self.assertEqual(manifest.version, "0.1.1")
        PluginManifest.from_mapping(MANIFEST)
        catalog = json.loads((ROOT / "catalog.json").read_text())
        self.assertEqual(catalog["plugin_id"], MANIFEST["id"])
        self.assertLessEqual(len(catalog["summary"].encode()), 512)
        metadata = read_plugin_catalog_metadata(ROOT / "plugin.json", MANIFEST["id"])
        if not all(hasattr(os, name) for name in ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")):
            self.skipTest("Core's catalog reader needs POSIX no-follow descriptors")
        self.assertEqual(
            metadata, {"summary": catalog["summary"], "description": catalog["description"]}
        )
        for claim in (
            "build.nvidia.com",
            "trial",
            "not made or endorsed by NVIDIA",
            "Not yet run against a live",
        ):
            self.assertIn(claim, catalog["description"])

    def test_public_copy_keeps_each_disclosure_and_no_unsupported_claim(self):
        # Compare with whitespace collapsed, so rewrapping prose cannot break a check.
        readme = " ".join((ROOT / "README.md").read_text().split()).lower()
        for disclosure in (
            "integrate.api.nvidia.com",
            "not been run against a live nvidia account",
            "branespace connections onboard",
            "first-run onboarding does not offer nvidia nim",
            "trial terms",
            "self-hosted nim is not supported",
            "never polls",
            "a verdict or a translation",
            "accepts a reply without `model`",
            "as the output token limit",
            "core's prepared requests never ask for more",
            "only the connection's close ended it",
        ):
            self.assertTrue(disclosure in readme, f"missing disclosure: {disclosure}")
        for text in (readme, (ROOT / "catalog.json").read_text().lower()):
            self.assertNotIn("r&d", text)
            self.assertNotIn("during first-run setup", text)

    def test_runtime_artifacts_are_exactly_the_shipped_modules(self):
        shipped = {
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "nvidia_nim_provider").glob("*.py")
        }
        self.assertEqual(set(MANIFEST["runtime_artifacts"]), shipped)
        self.assertEqual(len(MANIFEST["runtime_artifacts"]), len(shipped))

    def test_files_are_printable_ascii_lf_bounded_and_secret_free(self):
        allowed = set(range(32, 127)) | {10}
        # The captured NVIDIA docs show no key format; nvapi- is an assumed shape.
        key_shape = re.compile(rb"nvapi-[A-Za-z0-9_-]{20,}")
        for path in source_files():
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                data = path.read_bytes()
                self.assertTrue(set(data) <= allowed, "non-printable or non-ASCII byte")
                self.assertNotIn(b"\r", data)
                self.assertTrue(data.endswith(b"\n"))
                self.assertLessEqual(data.count(b"\n"), 1000)
                self.assertIsNone(key_shape.search(data))
                if path.name != "fixtures.py":
                    self.assertNotIn(PRIVATE.encode(), data)

    def test_every_directory_has_at_most_fifteen_entries(self):
        for directory in [ROOT, *(path for path in ROOT.rglob("*") if path.is_dir())]:
            if "__pycache__" in directory.parts or ".ruff_cache" in directory.parts:
                continue
            entries = [
                entry
                for entry in directory.iterdir()
                if entry.name not in ("__pycache__", ".ruff_cache")
            ]
            with self.subTest(directory=directory.relative_to(ROOT).as_posix()):
                self.assertLessEqual(len(entries), 15)


if __name__ == "__main__":
    unittest.main()
