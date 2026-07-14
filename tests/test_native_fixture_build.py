from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_ROOT = PROJECT_ROOT / "tests" / "fixtures"


class NativeFixtureBuildTests(unittest.TestCase):
    def test_every_native_fixture_translation_unit_compiles_with_warnings_fatal(self) -> None:
        compiler = shutil.which(os.environ.get("CC", "cc"))
        if compiler is None:
            self.skipTest("C compiler unavailable; this is not conformance PASS")
        sources = sorted(FIXTURE_ROOT.rglob("*.c"))
        self.assertTrue(sources)
        with tempfile.TemporaryDirectory() as directory:
            build_dir = Path(directory)
            for index, source in enumerate(sources):
                output = build_dir / f"native-fixture-{index}"
                completed = subprocess.run(
                    [
                        compiler,
                        "-std=c17",
                        "-O2",
                        "-Wall",
                        "-Wextra",
                        "-Werror",
                        "-o",
                        os.fspath(output),
                        os.fspath(source),
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(
                    0,
                    completed.returncode,
                    msg=f"{source.name} failed to compile:\n{completed.stderr}",
                )


if __name__ == "__main__":
    unittest.main()
