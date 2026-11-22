from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import PLUGIN_ID, ROOT

# A Core checkout beside branespace_plugins, or BRANESPACE_CORE_ROOT. Core is only read: Python
# runs isolated (-I -B) without bytecode, and nothing is written into the checkout.
CORE = Path(os.environ.get("BRANESPACE_CORE_ROOT", ROOT.parents[1] / "branespace"))
CORE_PYTHON = CORE / ".venv" / "bin" / "python"
# Catalog sidecar schema 2 (preview images) arrived with this Core module.
PREVIEW_MODULE = "branespace/app/services/extensions/management/lifecycle/preview.py"
CATALOG_FILES = ("plugin.json", "registry/catalog.json", "registry/preview.webp")
# Core's catalog reader, then the same descriptor-bound, still-image read the Shell's dialog uses.
PREVIEW = """
import hashlib, sys
from pathlib import Path
from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog
from branespace.app.runtime.plugins.sources import discover_source_plugins
from branespace.app.services.extensions.management.lifecycle.preview import (
    plugin_preview_descriptor, read_plugin_preview)
from branespace.kernel.services.extensions.plugins.activation import manifest_contract_digest
source, plugin_id = sys.argv[1], sys.argv[2]
(record,) = discover_source_plugins([source]).records
catalog = read_plugin_catalog(Path(record.manifest_path), plugin_id)
descriptor = plugin_preview_descriptor(
    plugin_id=plugin_id, manifest_path=record.manifest_path,
    source_manifest_digest=manifest_contract_digest(record.manifest), preview=catalog.preview)
image = read_plugin_preview(
    plugin_source_roots=[source], plugin_id=plugin_id, descriptor_digest=descriptor.descriptor_digest)
print(catalog.preview.path, image.media_type, hashlib.sha256(image.content).hexdigest())
print(hashlib.sha256(catalog.summary.encode()).hexdigest(), descriptor.alt)
"""


@unittest.skipUnless(CORE_PYTHON.is_file(), "no Core checkout with a .venv beside this repository")
class CoreCatalogTests(unittest.TestCase):
    def test_core_serves_the_catalog_text_and_preview_from_registry(self) -> None:
        if not (CORE / PREVIEW_MODULE).is_file():
            self.skipTest("this Core predates catalog preview images (sidecar schema 2)")
        sidecar = json.loads((ROOT / "registry" / "catalog.json").read_text(encoding="utf-8"))
        image = (ROOT / "registry" / "preview.webp").read_bytes()
        # A source root that holds only a copy of this plugin's catalog files, as any user's might.
        with tempfile.TemporaryDirectory() as source:
            folder = Path(source) / "cutroom"
            (folder / "registry").mkdir(parents=True)
            for name in CATALOG_FILES:
                shutil.copyfile(ROOT / name, folder / name)
            completed = subprocess.run(
                (str(CORE_PYTHON), "-I", "-B", "-c", PREVIEW, source, PLUGIN_ID),
                env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": os.environ.get("PATH", "")},
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr[-4000:])
        first, second = completed.stdout.splitlines()
        self.assertEqual(
            first.split(),
            ["registry/preview.webp", "image/webp", hashlib.sha256(image).hexdigest()],
        )
        summary_digest, _, alt = second.partition(" ")
        self.assertEqual(summary_digest, hashlib.sha256(sidecar["summary"].encode()).hexdigest())
        self.assertEqual(alt, sidecar["preview"]["alt"])


if __name__ == "__main__":
    unittest.main()
