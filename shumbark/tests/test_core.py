from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path

from tests.support import ROOT, VIEW_TYPE_ID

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
        self.assertEqual(first, f"{VIEW_TYPE_ID} 5 export,open,save True")
        self.assertEqual(
            second, "script:web/shumbark.js;style:web/shumbark.css;worker:web/compute-worker.js"
        )


if __name__ == "__main__":
    unittest.main()
