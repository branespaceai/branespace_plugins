from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog_metadata
from branespace.kernel.domain.extensions.plugins import PluginManifest
from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WEB_SEARCH_CAPABILITY_NAME,
    WEB_SEARCH_CONTRACT_DIGEST,
    WEB_SEARCH_CONTRACT_ID,
    WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
)

import exa_search_provider
from tests.support import RecordingRegistrationContext

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_ARTIFACTS = ["exa_search_provider.py", "branespace_exa_http_transport.py"]
# One sentence says a live Exa account is not checked yet, in any wording or case.
NOT_YET_LIVE = r"(?i)\byet\b[^.]*live exa account|live exa account[^.]*\byet\b"


def load_manifest() -> dict[str, object]:
    return json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))


def flowed(text: str) -> str:
    return " ".join(text.split())


class ManifestAndRegistrationTests(unittest.TestCase):
    def test_core_accepts_the_manifest_at_source_and_activation(self) -> None:
        manifest = load_manifest()
        for parsed in (
            PluginManifest.from_source_mapping(manifest),
            PluginManifest.from_mapping(manifest),
        ):
            self.assertEqual(parsed.id, exa_search_provider.EXA_PLUGIN_ID)
            self.assertEqual(
                [connection.id for connection in parsed.connection_types],
                [exa_search_provider.EXA_CONNECTION_TYPE_ID],
            )

    def test_manifest_is_exact_standalone_candidate(self) -> None:
        manifest = load_manifest()

        self.assertEqual(manifest["id"], exa_search_provider.EXA_PLUGIN_ID)
        self.assertEqual(manifest["name"], "Exa Search")
        self.assertEqual(manifest["version"], "0.1.1")
        self.assertEqual(manifest["type"], "provider")
        self.assertEqual(manifest["entrypoints"], {"python": "exa_search_provider:register"})
        self.assertEqual(manifest["runtime_artifacts"], RUNTIME_ARTIFACTS)
        self.assertEqual(manifest["settings_schema"], {})
        self.assertEqual(
            manifest["capabilities"],
            {
                "provides": [
                    {
                        "name": WEB_SEARCH_CAPABILITY_NAME,
                        "risk_class": "high",
                        "contract_references": [
                            {
                                "steward_plugin_id": WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
                                "contract_id": WEB_SEARCH_CONTRACT_ID,
                                "contract_digest": WEB_SEARCH_CONTRACT_DIGEST,
                            }
                        ],
                    }
                ],
                "requires": [],
            },
        )
        self.assertEqual(
            manifest["connection_types"],
            [
                {
                    "id": exa_search_provider.EXA_CONNECTION_TYPE_ID,
                    "display_name": "Exa Search",
                    "aliases": ["exa"],
                    "settings_schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {},
                        "required": [],
                    },
                    "secret_requirements": {
                        "api_key": {
                            "kind": "api_key",
                            "required": True,
                            "display_name": "API key",
                        }
                    },
                    "advertised_roles": [WEB_SEARCH_CAPABILITY_NAME],
                    "default_recommended": True,
                }
            ],
        )

    def test_runtime_artifacts_are_exactly_the_top_level_python_modules(self) -> None:
        top_level_modules = sorted(path.name for path in REPOSITORY_ROOT.glob("*.py"))

        self.assertEqual(top_level_modules, sorted(RUNTIME_ARTIFACTS))

    @unittest.skipUnless(
        all(hasattr(os, name) for name in ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")),
        "Core's catalog reader needs POSIX open flags",
    )
    def test_core_catalog_reader_accepts_the_sidecar(self) -> None:
        raw = json.loads((REPOSITORY_ROOT / "catalog.json").read_text(encoding="utf-8"))
        metadata = read_plugin_catalog_metadata(
            REPOSITORY_ROOT / "plugin.json", exa_search_provider.EXA_PLUGIN_ID
        )

        self.assertEqual(raw["schema_version"], 1)
        self.assertEqual(metadata, {"summary": raw["summary"], "description": raw["description"]})

    def test_catalog_states_egress_cost_independence_and_status(self) -> None:
        description = json.loads((REPOSITORY_ROOT / "catalog.json").read_text(encoding="utf-8"))[
            "description"
        ]

        for disclosure in (
            "api.exa.ai",
            "API key",
            "$7 per 1,000 requests",
            "not made or endorsed by Exa",
            "does not require an inference provider",
        ):
            self.assertIn(disclosure, description)
        self.assertRegex(description, NOT_YET_LIVE)
        self.assertNotIn("R&D", description)

    def test_readme_states_egress_cost_sources_and_status(self) -> None:
        readme = flowed((REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8"))

        for disclosure in (
            "https://api.exa.ai/search",
            "x-api-key",
            "not made or endorsed by Exa",
            "exa-search-auto-v1",
            "$0.007 per search",
            "never requests full page text",
            "synthetic responses",
            "never retried",
            "can still follow a search that ran",
            "only the connection's close ended",
            "training and fine-tuning",
        ):
            self.assertIn(disclosure, readme)
        self.assertNotIn("breaks after it was established", readme)
        self.assertRegex(readme, NOT_YET_LIVE)
        for citation in (
            "https://exa.ai/docs/reference/search.md",
            "https://exa.ai/docs/search/highlights.md",
            "https://exa.ai/docs/admin/pricing.md",
            "https://exa.ai/docs/admin/error-codes.md",
            "https://exa.ai/docs/admin/billing.md",
            "https://exa.ai/privacy-policy",
        ):
            self.assertIn(citation, readme)
        self.assertIn("2026-12-05", readme)
        for label in ("R&D candidate", "(R&D)"):
            self.assertNotIn(label, readme)

    def test_readme_states_the_install_path(self) -> None:
        # Shell line continuations are joined so each command reads as one line.
        text = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
        readme = flowed(text.replace("\\\n", "\n"))
        plugin = 'ai.branespace.search.exa --home "$BRANESPACE_DEV_HOME"'
        roots = (
            '--plugin-source-root "$BRANESPACE_CORE/plugins" '
            '--plugin-source-root "$BRANESPACE_PLUGINS"'
        )

        self.assertNotIn("cannot be installed from the app", readme)
        self.assertIn("[Branespace Registry](https://registry.branespace.ai/plugins)", readme)
        self.assertIn("System > Settings > Plugins Manager", readme)
        self.assertIn("docs/development/plugin-workspace-and-local-registry.md", readme)
        self.assertIn(f"branespace plugins install {plugin} {roots}", readme)
        self.assertIn(f"branespace plugins enable {plugin} branespace plugins activate", readme)
        self.assertIn(f"branespace plugins activate {plugin} {roots}", readme)

    def test_registers_one_exact_high_risk_provider_and_facets(self) -> None:
        context = RecordingRegistrationContext()

        exa_search_provider.register(context)

        self.assertEqual(len(context.capabilities), 1)
        capability = context.capabilities[0]
        self.assertEqual(
            {key: value for key, value in capability.items() if key != "handler"},
            {
                "provider_id": exa_search_provider.EXA_WEB_SEARCH_PROVIDER_ID,
                "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                "risk_class": "high",
            },
        )
        self.assertIs(capability["handler"], exa_search_provider.handle_web_search)
        self.assertEqual(
            context.contracts,
            [
                {
                    "provider_id": exa_search_provider.EXA_WEB_SEARCH_PROVIDER_ID,
                    "steward_plugin_id": WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": WEB_SEARCH_CONTRACT_ID,
                    "contract_digest": WEB_SEARCH_CONTRACT_DIGEST,
                }
            ],
        )
        self.assertEqual(
            context.authorities,
            [
                {
                    "provider_id": exa_search_provider.EXA_WEB_SEARCH_PROVIDER_ID,
                    "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                    "provider_class": "cloud_api",
                    "data_egress_class": "external_provider",
                    "connection_type_id": exa_search_provider.EXA_CONNECTION_TYPE_ID,
                }
            ],
        )
        self.assertEqual(len(context.options), 1)
        self.assertEqual(
            {key: value for key, value in context.options[0].items() if key != "resolver"},
            {
                "provider_id": exa_search_provider.EXA_WEB_SEARCH_PROVIDER_ID,
                "capability_name": WEB_SEARCH_CAPABILITY_NAME,
            },
        )
        self.assertIs(
            context.options[0]["resolver"],
            exa_search_provider.resolve_exa_web_search_options,
        )


if __name__ == "__main__":
    unittest.main()
