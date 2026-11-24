from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_ARTIFACTS = (
    REPOSITORY_ROOT / "openai_provider/__init__.py",
    REPOSITORY_ROOT / "openai_provider/discovery.py",
    REPOSITORY_ROOT / "openai_provider/registration.py",
    REPOSITORY_ROOT / "openai_provider/tool_schemas.py",
    REPOSITORY_ROOT / "openai_provider/web_search.py",
    REPOSITORY_ROOT / "openai_responses_tools.py",
    REPOSITORY_ROOT / "branespace_openai_http_transport.py",
    REPOSITORY_ROOT / "openai_function_tools.py",
    REPOSITORY_ROOT / "openai_structured_outputs.py",
    REPOSITORY_ROOT / "openai_token_usage.py",
    REPOSITORY_ROOT / "openai_provider/context.py",
    REPOSITORY_ROOT / "openai_provider/streaming.py",
    REPOSITORY_ROOT / "openai_provider/model_evidence.py",
)


class RepositoryContractTests(unittest.TestCase):
    def test_manifest_names_the_exact_runtime_artifacts(self) -> None:
        manifest = json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))

        self.assertEqual(
            manifest["runtime_artifacts"],
            [
                "openai_provider/__init__.py",
                "openai_provider/discovery.py",
                "openai_provider/registration.py",
                "openai_provider/tool_schemas.py",
                "openai_provider/web_search.py",
                "openai_responses_tools.py",
                "branespace_openai_http_transport.py",
                "openai_function_tools.py",
                "openai_structured_outputs.py",
                "openai_token_usage.py",
                "openai_provider/context.py",
                "openai_provider/streaming.py",
                "openai_provider/model_evidence.py",
                "openai_provider/model_cards.json",
            ],
        )
        self.assertEqual(
            manifest["provider_runtime_artifacts"],
            [
                {
                    "provider_id": "ai.branespace.provider.openai.embedding",
                    "capability_name": "model.embed",
                    "artifact_paths": [
                        "openai_provider/__init__.py",
                        "openai_provider/discovery.py",
                        "openai_provider/registration.py",
                        "branespace_openai_http_transport.py",
                        "openai_token_usage.py",
                        "openai_provider/context.py",
                        "openai_provider/streaming.py",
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
