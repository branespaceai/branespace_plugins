from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_ARTIFACTS = (
    REPOSITORY_ROOT / "openai_provider.py",
    REPOSITORY_ROOT / "openai_responses_tools.py",
    REPOSITORY_ROOT / "branespace_openai_http_transport.py",
    REPOSITORY_ROOT / "openai_function_tools.py",
    REPOSITORY_ROOT / "openai_structured_outputs.py",
)


class RepositoryContractTests(unittest.TestCase):
    def test_manifest_names_the_exact_runtime_artifacts(self) -> None:
        manifest = json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))

        self.assertEqual(
            manifest["runtime_artifacts"],
            [
                "openai_provider.py",
                "openai_responses_tools.py",
                "branespace_openai_http_transport.py",
                "openai_function_tools.py",
                "openai_structured_outputs.py",
            ],
        )
        self.assertEqual(
            manifest["provider_runtime_artifacts"],
            [
                {
                    "provider_id": "ai.branespace.provider.openai.embedding",
                    "capability_name": "model.embed",
                    "artifact_paths": [
                        "openai_provider.py",
                        "branespace_openai_http_transport.py",
                    ],
                }
            ],
        )
        self.assertEqual(manifest["entrypoints"], {"python": "openai_provider:register"})

    def test_runtime_imports_only_standard_library_sibling_and_public_plugin_api(self) -> None:
        forbidden: list[tuple[str, str]] = []
        for path in RUNTIME_ARTIFACTS:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules = tuple(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom):
                    modules = (node.module or "",)
                else:
                    continue
                for module in modules:
                    if module in {
                        "branespace_openai_http_transport",
                        "openai_responses_tools",
                        "openai_function_tools",
                        "openai_structured_outputs",
                    }:
                        continue
                    if module == "branespace" or (
                        module.startswith("branespace.")
                        and not module.startswith("branespace.plugin_api.")
                    ):
                        forbidden.append((path.name, module))

        self.assertEqual(forbidden, [])


if __name__ == "__main__":
    unittest.main()
