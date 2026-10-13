from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from support.system_compiler import run_system_compiler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_ROOT = PROJECT_ROOT / "tests" / "fixtures"


class NativeFixtureBuildTests(unittest.TestCase):
    def test_every_native_fixture_translation_unit_compiles_with_warnings_fatal(self) -> None:
        sources = sorted(FIXTURE_ROOT.rglob("*.c"))
        self.assertTrue(sources)
        with tempfile.TemporaryDirectory() as directory:
            build_dir = Path(directory)
            for index, source in enumerate(sources):
                output = build_dir / f"native-fixture-{index}"
                completed = run_system_compiler(
                    (
                        "-std=c17",
                        "-O2",
                        "-Wall",
                        "-Wextra",
                        "-Werror",
                        "-o",
                        os.fspath(output),
                        os.fspath(source),
                    )
                )
                self.assertEqual(
                    0,
                    completed.returncode,
                    msg=f"{source.name} failed to compile:\n{completed.stderr}",
                )


if __name__ == "__main__":
    unittest.main()
