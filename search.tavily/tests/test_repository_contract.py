from __future__ import annotations

import ast
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
RUNTIMES = (
    REPOSITORY_ROOT / "tavily_search_provider.py",
    REPOSITORY_ROOT / "branespace_tavily_http_transport.py",
)
GENERATED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".pytest_cache", ".DS_Store"})


def plugin_entries(directory: Path) -> list[Path]:
    return sorted(path for path in directory.iterdir() if path.name not in GENERATED_NAMES)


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
        for other_provider in ("ollama", "openai", "brave"):
            self.assertNotIn(other_provider, source.casefold())

    def test_repository_has_exact_agpl_3_only_license_text(self) -> None:
        license_text = (REPOSITORY_ROOT / "LICENSE").read_text(encoding="utf-8")

        self.assertIn("GNU AFFERO GENERAL PUBLIC LICENSE", license_text)
        self.assertIn("Version 3, 19 November 2007", license_text)
        self.assertNotIn("Apache License", license_text)
        self.assertNotIn("MIT License", license_text)
        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("AGPL-3.0-only", readme)

    def test_sources_are_printable_ascii_lf_and_structurally_bounded(self) -> None:
        directories = [REPOSITORY_ROOT]
        while directories:
            directory = directories.pop()
            entries = plugin_entries(directory)
            self.assertLessEqual(len(entries), 15, directory.name)
            for path in entries:
                if path.is_dir():
                    directories.append(path)
                    continue
                data = path.read_bytes()
                with self.subTest(path=path.relative_to(REPOSITORY_ROOT).as_posix()):
                    self.assertTrue(
                        all(byte == 0x0A or 0x20 <= byte <= 0x7E for byte in data),
                        "only printable ASCII and LF are allowed",
                    )
                    self.assertLessEqual(data.count(b"\n"), 1000)
                    if data:
                        self.assertTrue(data.endswith(b"\n"))

    def test_public_text_states_scope_egress_independence_and_verification(self) -> None:
        readme = " ".join((REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8").split())

        for statement in (
            "https://api.tavily.com/search",
            "not made or endorsed by Tavily",
            "spends Tavily API credits",
            "has not been run against a live Tavily account",
            "never requests Tavily's generated answer",
            "never requests raw page content",
            "https://docs.tavily.com/documentation/api-reference/endpoint/search",
            "https://docs.tavily.com/documentation/api-credits",
            "https://docs.tavily.com/documentation/rate-limits",
            "https://docs.tavily.com/documentation/best-practices/best-practices-search",
            "[Branespace Registry](https://registry.branespace.ai/plugins)",
            "System > Settings > Plugins Manager",
            "docs/development/plugin-workspace-and-local-registry.md",
            'branespace plugins enable ai.branespace.search.tavily --home "$BRANESPACE_DEV_HOME"',
            "leaves Web search out of",
            "select it explicitly in a custom Profile",
            "can still follow a search that ran",
            "only the connection's close ended",
        ):
            self.assertIn(statement, readme)
        self.assertNotIn("plugin management", readme)
        self.assertNotIn("breaks after it was established", readme)
        self.assertNotIn("cannot be installed from the app", readme)
        agents = " ".join((REPOSITORY_ROOT / "AGENTS.md").read_text(encoding="utf-8").split())
        self.assertIn("accepted by the owner on 2026-11-28", agents)
        self.assertIn("the chat model's own provider has no search", agents)


if __name__ == "__main__":
    unittest.main()
