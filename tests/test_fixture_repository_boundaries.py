from __future__ import annotations

import re
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_CORE_PIN = "ec13156926164922ad0b42b2cdce408e085ce6c8"


class FixtureRepositoryBoundaryTests(unittest.TestCase):
    def test_core_pin_remains_exact_and_read_only(self) -> None:
        pin = (PROJECT_ROOT / "CORE_PIN").read_text(encoding="utf-8")
        self.assertIn(f"commit: {EXPECTED_CORE_PIN}", pin)
        self.assertIn("policy: read-only", pin)

    def test_no_production_or_public_plugin_scaffold_exists(self) -> None:
        forbidden_names = {
            "plugin.json",
            "pyproject.toml",
            "setup.py",
            "setup.cfg",
            "MANIFEST.in",
        }
        found = {
            path.relative_to(PROJECT_ROOT).as_posix()
            for path in PROJECT_ROOT.rglob("*")
            if path.is_file()
            and (
                path.name in forbidden_names
                or ".codex-plugin" in path.parts
                or path.name == "__init__.py"
            )
        }
        self.assertEqual(set(), found)

    def test_executable_sources_are_confined_to_fixture_and_verify_paths(self) -> None:
        allowed_roots = (
            PROJECT_ROOT / "tests" / "fixtures",
            PROJECT_ROOT / "tests",
            PROJECT_ROOT / "scripts" / "verify.py",
        )
        executable_suffixes = {".py", ".c", ".h", ".sh", ".service"}
        unexpected: list[str] = []
        for path in PROJECT_ROOT.rglob("*"):
            if not path.is_file() or path.suffix not in executable_suffixes:
                continue
            if path == allowed_roots[2]:
                continue
            if path.is_relative_to(allowed_roots[0]):
                continue
            if path.parent == allowed_roots[1] and path.name.startswith("test_"):
                continue
            unexpected.append(path.relative_to(PROJECT_ROOT).as_posix())
        self.assertEqual([], unexpected)

    def test_fixture_python_has_no_core_or_agent_engine_import(self) -> None:
        import_pattern = re.compile(
            r"^\s*(?:from|import)\s+(?:branespace|agentic_engine|plugins)(?:\.|\s|$)",
            re.MULTILINE,
        )
        offenders: list[str] = []
        for path in (PROJECT_ROOT / "tests" / "fixtures").rglob("*.py"):
            if import_pattern.search(path.read_text(encoding="utf-8")):
                offenders.append(path.relative_to(PROJECT_ROOT).as_posix())
        self.assertEqual([], offenders)

    def test_fixture_python_never_requests_a_shell_subprocess(self) -> None:
        offenders: list[str] = []
        for path in (PROJECT_ROOT / "tests" / "fixtures").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            if "shell=True" in text or "os.system(" in text:
                offenders.append(path.relative_to(PROJECT_ROOT).as_posix())
        self.assertEqual([], offenders)


if __name__ == "__main__":
    unittest.main()
