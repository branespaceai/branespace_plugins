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
        self.assertEqual(manifest.id, "ai.branespace.provider.huggingface")
        self.assertRegex(manifest.version, r"^0\.1\.[0-9]+$")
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
        # Honesty invariants, not sentences: destination, onward routing through
        # another company, independence, live status.
        for claim in (
            "router.huggingface.co",
            "OpenRouter",
            "separate company",
            "provider",
            "not made or endorsed by Hugging Face",
            "Not yet run against a live",
        ):
            self.assertIn(claim, catalog["description"])
        self.assertNotIn("R&D", catalog["description"] + catalog["summary"])

    def test_runtime_artifacts_are_exactly_the_shipped_modules(self):
        shipped = {
            path.relative_to(ROOT).as_posix()
            for path in (ROOT / "huggingface_provider").glob("*.py")
        }
        self.assertEqual(set(MANIFEST["runtime_artifacts"]), shipped)
        self.assertEqual(len(MANIFEST["runtime_artifacts"]), len(shipped))

    def test_files_are_printable_ascii_lf_bounded_and_secret_free(self):
        allowed = set(range(32, 127)) | {10}
        # Hugging Face user access tokens start with "hf_"; a long literal bearer
        # value would also look like a pasted credential.
        token_shapes = (
            re.compile(rb"hf_[A-Za-z0-9]{30,}"),
            re.compile(rb"Bearer [A-Za-z0-9._~+/-]{32,}"),
        )
        for path in source_files():
            with self.subTest(path=path.relative_to(ROOT).as_posix()):
                data = path.read_bytes()
                self.assertTrue(set(data) <= allowed, "non-printable or non-ASCII byte")
                self.assertNotIn(b"\r", data)
                self.assertTrue(data.endswith(b"\n"))
                self.assertLessEqual(data.count(b"\n"), 1000)
                for shape in token_shapes:
                    self.assertIsNone(shape.search(data))
                if path.name != "fixtures.py":
                    self.assertNotIn(PRIVATE.encode(), data)

    def test_public_copy_has_no_release_labels_or_first_run_claim(self):
        readme = (ROOT / "README.md").read_text()
        for text in (readme, (ROOT / "AGENTS.md").read_text()):
            self.assertNotIn("R&D candidate", text)
            self.assertNotIn("(R&D)", text)
        flat = " ".join(readme.split())
        self.assertNotIn("during first-run setup", flat)
        # Disclosures, not sentences: the owner may reword any of them.
        for disclosure in (
            r"(?i)not (?:yet )?(?:been )?run against a live",
            r"(?i)synthetic",
            r"(?i)not yet verified|unverified",
            r"read (?:on )?20\d\d-\d\d-\d\d",
            r"branespace connections onboard",
            r"(?i)first-run",
            # Who receives the prompt, whose terms apply, how to pin or exclude.
            r"OpenRouter",
            r"(?i)separate company",
            r"(?i)OpenRouter's own retention",
            r"(?i)each provider's own",
            r"settings/inference-providers",
            r":fastest",
            r"[A-Za-z0-9.-]+/[A-Za-z0-9.-]+:[a-z0-9-]+",
            r"(?i)make calls to inference providers",
        ):
            self.assertRegex(flat, disclosure)
        # A reply that may have been cut is transport_failed: both documents say so.
        agents = " ".join((ROOT / "AGENTS.md").read_text().split())
        for text in (flat, agents):
            self.assertRegex(text, r"(?i)only the connection's close ended")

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
