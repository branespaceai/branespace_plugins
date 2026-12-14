from __future__ import annotations

import ast
import json
import sys
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
RUNTIMES = (
    REPOSITORY_ROOT / "parallel_search_provider.py",
    REPOSITORY_ROOT / "branespace_parallel_http_transport.py",
)
OTHER_SERVICE_HOSTS = (
    "api.tavily.com",
    "api.perplexity.ai",
    "api.exa.ai",
    "api.linkup.so",
    "api.search.brave.com",
    "eu.parallel.ai",
)
LOCAL_ARTIFACT_NOISE = frozenset({"__pycache__", ".ruff_cache", ".pytest_cache", ".DS_Store"})
MAX_DIRECTORY_ENTRIES = 15
MAX_FILE_LINES = 1000


def imported_modules(runtime: Path) -> list[str]:
    modules: list[str] = []
    for node in ast.walk(ast.parse(runtime.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.append(node.module)
    return modules


def source_entries(directory: Path) -> list[Path]:
    return sorted(
        path
        for path in directory.iterdir()
        if path.name not in LOCAL_ARTIFACT_NOISE and path.suffix not in {".pyc", ".pyo"}
    )


class RepositoryContractTests(unittest.TestCase):
    def test_runtime_imports_only_public_core_plugin_api_and_no_other_plugin(self) -> None:
        branespace_imports = [
            module
            for runtime in RUNTIMES
            for module in imported_modules(runtime)
            if module.startswith("branespace.")
        ]

        self.assertEqual(
            branespace_imports,
            [
                "branespace.plugin_api.contracts.tools.web_search_v1",
                "branespace.plugin_api.runtime.provider_failure_v1",
            ],
        )
        source = "\n".join(runtime.read_text(encoding="utf-8") for runtime in RUNTIMES)
        for other in ("ollama", "openai", *OTHER_SERVICE_HOSTS):
            self.assertNotIn(other, source.casefold())

    def test_runtime_has_no_third_party_dependency(self) -> None:
        local_modules = {runtime.stem for runtime in RUNTIMES}
        for runtime in RUNTIMES:
            for module in imported_modules(runtime):
                top_level = module.split(".", 1)[0]
                with self.subTest(runtime=runtime.name, module=module):
                    self.assertTrue(
                        top_level in sys.stdlib_module_names
                        or top_level in local_modules
                        or module.startswith("branespace.plugin_api."),
                        module,
                    )

    def test_no_runtime_string_carries_the_plugin_version(self) -> None:
        # A user agent or other runtime string with a version would go stale on the
        # next bump; the runtime sends Python's default user agent instead.
        version = json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))[
            "version"
        ]
        for runtime in RUNTIMES:
            source = runtime.read_text(encoding="utf-8")
            with self.subTest(runtime=runtime.name):
                self.assertNotIn(version, source)
                self.assertNotIn("user-agent", source.casefold())

    def test_repository_has_exact_agpl_3_only_license_text(self) -> None:
        license_text = (REPOSITORY_ROOT / "LICENSE").read_text(encoding="utf-8")

        self.assertIn("GNU AFFERO GENERAL PUBLIC LICENSE", license_text)
        self.assertIn("Version 3, 19 November 2007", license_text)
        self.assertNotIn("Apache License", license_text)
        self.assertNotIn("MIT License", license_text)
        readme = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("AGPL-3.0-only", readme)

    def test_files_are_printable_ascii_lf_and_bounded(self) -> None:
        directories = [REPOSITORY_ROOT]
        while directories:
            directory = directories.pop()
            entries = source_entries(directory)
            self.assertLessEqual(len(entries), MAX_DIRECTORY_ENTRIES, directory)
            for path in entries:
                if path.is_dir():
                    directories.append(path)
                    continue
                data = path.read_bytes()
                with self.subTest(path=path.relative_to(REPOSITORY_ROOT).as_posix()):
                    self.assertEqual(
                        [byte for byte in data if byte != 0x0A and not 0x20 <= byte <= 0x7E],
                        [],
                    )
                    self.assertTrue(not data or data.endswith(b"\n"))
                    self.assertLessEqual(data.count(b"\n"), MAX_FILE_LINES)


if __name__ == "__main__":
    unittest.main()
