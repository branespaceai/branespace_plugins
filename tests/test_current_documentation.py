from __future__ import annotations

import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class CurrentDocumentationTests(unittest.TestCase):
    def test_current_sections_do_not_restore_the_obsolete_handler_free_stage(
        self,
    ) -> None:
        current_sections = {
            "README.md": (PROJECT_ROOT / "README.md").read_text(encoding="utf-8"),
            "LOCAL_EXECUTION_CONTRACT_DECISION.md": (
                PROJECT_ROOT / "LOCAL_EXECUTION_CONTRACT_DECISION.md"
            )
            .read_text(encoding="utf-8")
            .split("# Historical:", 1)[0],
            "NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md": (
                PROJECT_ROOT / "NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md"
            )
            .read_text(encoding="utf-8")
            .split("# Historical:", 1)[0],
            "execution.py": (
                PROJECT_ROOT
                / "plugins"
                / "provider.computer.local_macos"
                / "branespace_computer_local_macos"
                / "execution.py"
            ).read_text(encoding="utf-8"),
        }
        stale_claims = (
            "registers no handler",
            "zero provider handlers",
            "no command can execute through Core",
            "handler registration remains blocked",
            "without Core registration",
            "intentionally absent from ``runtime.register``",
        )
        for document, content in current_sections.items():
            for claim in stale_claims:
                with self.subTest(document=document, claim=claim):
                    self.assertNotIn(claim, content)


if __name__ == "__main__":
    unittest.main()
