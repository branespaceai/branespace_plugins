from __future__ import annotations

import subprocess
import unittest

from tests.support import ROOT

UI = ROOT / "ui"


class UiSuiteTests(unittest.TestCase):
    def run_npm(self, *arguments: str) -> None:
        self.assertTrue((UI / "node_modules").is_dir(), "run npm ci in ui/ first")
        completed = subprocess.run(
            ("npm", "run", *arguments),
            cwd=UI,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=300,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stdout[-4000:])

    def test_checked_in_assets_match_a_fresh_build(self) -> None:
        self.run_npm("build:check")

    def test_browser_component_suite_passes(self) -> None:
        self.run_npm("test", "--silent")


if __name__ == "__main__":
    unittest.main()
