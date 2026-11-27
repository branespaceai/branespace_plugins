from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from tests.support import PLUGIN_ID, ROOT, VIEW_TYPE_ID

# A Core checkout beside branespace_plugins, or BRANESPACE_CORE_ROOT. Core is only read: Python
# runs isolated (-I -B) without bytecode, and nothing is written into the checkout.
CORE = Path(os.environ.get("BRANESPACE_CORE_ROOT", ROOT.parents[1] / "branespace"))
CORE_PYTHON = CORE / ".venv" / "bin" / "python"
VALIDATE = """
import hashlib, json, sys
from pathlib import Path
from branespace.kernel.domain.extensions.plugins import PluginManifest
from branespace.kernel.domain.extensions.runtime_artifacts import RuntimeArtifactFile
from branespace.app.runtime.plugins.artifacts import PluginRuntimeArtifactSnapshot
from branespace.app.services.extensions.views.assets import validate_plugin_view_artifact_snapshot
root = Path(sys.argv[1])
manifest = PluginManifest.from_mapping(json.loads((root / "plugin.json").read_text(encoding="utf-8")))
contents = tuple((path, (root / path).read_bytes()) for path in manifest.runtime_artifacts)
artifacts = tuple(
    RuntimeArtifactFile(path=path, executable=False, size_bytes=len(data),
                        content_digest="sha256:" + hashlib.sha256(data).hexdigest())
    for path, data in contents
)
snapshot = PluginRuntimeArtifactSnapshot(
    plugin_id=manifest.id, runtime_artifact_revision="sha256:" + "0" * 64, root_path=root,
    artifacts=artifacts, contents=contents,
)
verified = validate_plugin_view_artifact_snapshot(manifest=manifest, snapshot=snapshot)
view = manifest.view_types[0]
print(view.view_type_id, view.bridge_version, ",".join(view.file_access), view.worker_access)
print(";".join(sorted(f"{role}:{path}" for (_, role, _), path in
                      ((key, asset.path) for key, asset in verified.items()))))
"""
# Catalog sidecar schema 2 (preview images) arrived with this Core module.
PREVIEW_MODULE = "branespace/app/services/extensions/management/lifecycle/preview.py"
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
"""


@unittest.skipUnless(CORE_PYTHON.is_file(), "no Core checkout with a .venv beside this repository")
class CoreValidatorTests(unittest.TestCase):
    def test_core_accepts_the_manifest_and_the_built_assets(self) -> None:
        completed = subprocess.run(
            (str(CORE_PYTHON), "-I", "-B", "-c", VALIDATE, str(ROOT)),
            env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": os.environ.get("PATH", "")},
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr[-4000:])
        first, second = completed.stdout.splitlines()
        self.assertEqual(first, f"{VIEW_TYPE_ID} 6 export,open,save True")
        self.assertEqual(
            second,
            # The result card and the file card share the preview bundle.
            "script:web/shumbark-preview.js;script:web/shumbark-preview.js;script:web/shumbark.js;"
            "style:web/shumbark.css;worker:web/compute-worker.js",
        )

    def test_core_serves_the_catalog_preview(self) -> None:
        if not (CORE / PREVIEW_MODULE).is_file():
            self.skipTest("this Core predates catalog preview images (sidecar schema 2)")
        image = (ROOT / "registry" / "preview.webp").read_bytes()
        # A source root that holds only a copy of this plugin's catalog files, as any user's might.
        with tempfile.TemporaryDirectory() as source:
            folder = Path(source) / "shumbark"
            (folder / "registry").mkdir(parents=True)
            for name in ("plugin.json", "catalog.json", "registry/preview.webp"):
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
        self.assertEqual(
            completed.stdout.split(),
            ["registry/preview.webp", "image/webp", hashlib.sha256(image).hexdigest()],
        )


if __name__ == "__main__":
    unittest.main()
