from __future__ import annotations

import ast
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
RUNTIMES = (
    REPOSITORY_ROOT / "searxng_search_provider.py",
    REPOSITORY_ROOT / "branespace_searxng_http_transport.py",
)
# Local tool state named in .gitignore is not part of the plugin source.
IGNORED_NAMES = frozenset((".DS_Store", ".venv", "__pycache__", ".ruff_cache", ".pytest_cache"))
MAX_DIRECTORY_ENTRIES = 15
MAX_FILE_LINES = 1000


def source_files():
    pending = [REPOSITORY_ROOT]
    while pending:
        directory = pending.pop()
        entries = sorted(path for path in directory.iterdir() if path.name not in IGNORED_NAMES)
        yield directory, entries
        pending.extend(path for path in entries if path.is_dir() and not path.is_symlink())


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
        source = "\n".join(runtime.read_text(encoding="utf-8") for runtime in RUNTIMES).casefold()
        for other in ("brave", "ollama", "openai", "vllm"):
            self.assertNotIn(other, source)

    def test_repository_has_exact_agpl_3_only_license_text(self) -> None:
        license_text = (REPOSITORY_ROOT / "LICENSE").read_text(encoding="utf-8")

        self.assertIn("GNU AFFERO GENERAL PUBLIC LICENSE", license_text)
        self.assertIn("Version 3, 19 November 2007", license_text)
        self.assertNotIn("Apache License", license_text)
        self.assertNotIn("MIT License", license_text)
        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("AGPL-3.0-only", readme)

    def test_public_text_states_independence_egress_and_verification_status(self) -> None:
        readme = " ".join((REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8").split())

        self.assertIn("not made or endorsed by the SearXNG project", readme)
        self.assertIn("has not been run against a real SearXNG instance", readme)
        self.assertIn("search engines", readme)
        self.assertIn("can still follow a search that ran", readme)
        self.assertIn("only the connection's close ended", readme)
        self.assertNotIn("broke after it was established", readme)
        self.assertIn("https://docs.searxng.org/dev/search_api.html", readme)
        self.assertIn("https://docs.searxng.org/admin/settings/settings_search.html", readme)
        self.assertIn("2026.11.26+b5605b8f2", readme)
        agents = (REPOSITORY_ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("accepted by the owner on 2026-11-28", agents)
        self.assertNotIn("proposed 2026-11-27, awaiting", agents)
        self.assertIn("the chat model's own provider has no search", " ".join(agents.split()))

    def test_readme_names_the_real_install_routes_and_known_core_limitation(self) -> None:
        readme = " ".join((REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8").split())

        self.assertNotIn("plugin management", readme)
        self.assertNotIn("cannot be installed from the app", readme)
        self.assertIn("[Branespace Registry](https://registry.branespace.ai/plugins)", readme)
        self.assertIn("System > Settings > Plugins Manager", readme)
        self.assertIn('--plugin-source-root "$BRANESPACE_CORE/plugins"', readme)
        self.assertIn('--plugin-source-root "$BRANESPACE_PLUGINS"', readme)
        self.assertIn("select it explicitly in a custom Profile", readme)

    def test_every_file_is_printable_ascii_with_lf_and_bounded(self) -> None:
        for directory, entries in source_files():
            with self.subTest(directory=str(directory.relative_to(REPOSITORY_ROOT))):
                self.assertLessEqual(len(entries), MAX_DIRECTORY_ENTRIES)
            for path in entries:
                if path.is_dir():
                    continue
                relative = str(path.relative_to(REPOSITORY_ROOT))
                with self.subTest(file=relative):
                    self.assertFalse(path.is_symlink())
                    data = path.read_bytes()
                    self.assertTrue(
                        all(byte == 0x0A or 0x20 <= byte <= 0x7E for byte in data),
                        "only printable ASCII and LF are allowed",
                    )
                    if data:
                        self.assertTrue(data.endswith(b"\n"))
                    self.assertLessEqual(data.count(b"\n"), MAX_FILE_LINES)


if __name__ == "__main__":
    unittest.main()
