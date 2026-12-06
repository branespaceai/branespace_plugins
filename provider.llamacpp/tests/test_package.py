"""Package shape: Core-readable metadata, declared artifacts and repository limits."""

import json
import os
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
        self.assertEqual(manifest.id, "ai.branespace.provider.llamacpp")
        self.assertEqual(manifest.version, "0.1.0")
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
            "loopback",
            "router mode is not supported",
            "never calls its model load, unload or download endpoints",
            "not made or endorsed by the llama.cpp project",
            "Not yet run against a live",
        ):
            self.assertIn(claim, catalog["description"])

    def test_public_copy_keeps_each_disclosure_and_no_unsupported_claim(self):
        # Compare with whitespace collapsed, so rewrapping prose cannot break a check.
        readme = " ".join((ROOT / "README.md").read_text().split()).lower()
        for disclosure in (
            "not been run against a live llama.cpp server",
            "branespace connections onboard",
            "first-run onboarding does not offer llama.cpp",
            "router mode is not supported",
            "no request ends with an assistant message",
            "never inherits the chat server's address or key",
            "never sends one",
            "/tools",
            "ssh tunnel",
            "read 2026-12-05",
            "never calls llama-server's model load, unload or download endpoints",
            "restarts in router mode",
            "unload its least recently used one",
            "`?autoload=false`",
            "fails as access denied",
            "strict user and assistant alternation",
            # A reply that may have been cut is uncertain, but not before sending.
            "only the connection's close ended it",
            "one that may have been cut, nothing has been sent",
        ):
            self.assertTrue(disclosure in readme, f"missing disclosure: {disclosure}")
        for text in (readme, (ROOT / "catalog.json").read_text().lower()):
            self.assertNotIn("r&d", text)
            self.assertNotIn("during first-run setup", text)

    def test_runtime_artifacts_are_exactly_the_shipped_modules(self):
        shipped = {
            path.relative_to(ROOT).as_posix() for path in (ROOT / "llamacpp_provider").glob("*.py")
        }
        self.assertEqual(set(MANIFEST["runtime_artifacts"]), shipped)
        self.assertEqual(len(MANIFEST["runtime_artifacts"]), len(shipped))

    def test_files_are_printable_ascii_lf_bounded_and_marker_free(self):
        allowed = set(range(32, 127)) | {10}
        for path in source_files():
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                data = path.read_bytes()
                self.assertTrue(set(data) <= allowed, "non-printable or non-ASCII byte")
                self.assertNotIn(b"\r", data)
                self.assertTrue(data.endswith(b"\n"))
                self.assertLessEqual(data.count(b"\n"), 1000)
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
