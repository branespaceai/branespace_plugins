from __future__ import annotations

import ast
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
RUNTIMES = (
    REPOSITORY_ROOT / "brave_search_provider.py",
    REPOSITORY_ROOT / "branespace_brave_http_transport.py",
)


class RepositoryContractTests(unittest.TestCase):
    def test_runtime_imports_only_public_core_plugin_api_and_no_other_plugin(self) -> None:
        branespace_imports: list[str] = []
        for runtime in RUNTIMES:
            tree = ast.parse(runtime.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    branespace_imports.extend(
                        alias.name for alias in node.names if alias.name.startswith("branespace.")
                    )
                elif (
                    isinstance(node, ast.ImportFrom)
                    and node.module
                    and node.module.startswith("branespace.")
                ):
                    branespace_imports.append(node.module)

        self.assertEqual(
            branespace_imports,
            [
                "branespace.plugin_api.contracts.tools.web_search_v1",
                "branespace.plugin_api.runtime.provider_failure_v1",
            ],
        )
        source = "\n".join(runtime.read_text(encoding="utf-8") for runtime in RUNTIMES)
        self.assertNotIn("ollama", source.casefold())
        self.assertNotIn("openai", source.casefold())

    def test_repository_has_exact_agpl_3_only_license_text(self) -> None:
        license_text = (REPOSITORY_ROOT / "LICENSE").read_text(encoding="utf-8")

        self.assertIn("GNU AFFERO GENERAL PUBLIC LICENSE", license_text)
        self.assertIn("Version 3, 19 November 2007", license_text)
        self.assertNotIn("Apache License", license_text)
        self.assertNotIn("MIT License", license_text)
        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("AGPL-3.0-only", readme)


if __name__ == "__main__":
    unittest.main()
