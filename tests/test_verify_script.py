from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import verify


class VerifyInterpreterCustodyTests(unittest.TestCase):
    def test_selected_venv_symlink_and_sibling_tool_paths_are_not_resolved_away(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            prefix = Path(tmpdir) / "candidate-venv"
            bin_directory = prefix / "bin"
            bin_directory.mkdir(parents=True)
            interpreter = bin_directory / "python"
            interpreter.symlink_to(Path(sys.executable).resolve())
            ruff = bin_directory / "ruff"
            ruff.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            ruff.chmod(0o755)

            selected = verify._selected_interpreter_path(interpreter, prefix=prefix)
            selected_ruff = verify._tool_path(selected, "ruff")
            resolved_interpreter = interpreter.resolve()

        self.assertEqual(selected, interpreter.absolute())
        self.assertNotEqual(selected, resolved_interpreter)
        self.assertEqual(selected_ruff, ruff.absolute())
        self.assertTrue(os.path.isabs(selected))


if __name__ == "__main__":
    unittest.main()
