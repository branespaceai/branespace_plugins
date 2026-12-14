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

import perplexity_search_provider
from tests.support import RecordingRegistrationContext

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_ARTIFACTS = ["perplexity_search_provider.py", "branespace_perplexity_http_transport.py"]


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
            self.assertEqual(parsed.id, perplexity_search_provider.PERPLEXITY_PLUGIN_ID)
            self.assertEqual(
                [connection.id for connection in parsed.connection_types],
                [perplexity_search_provider.PERPLEXITY_CONNECTION_TYPE_ID],
            )

    def test_manifest_is_exact_standalone_immutable_candidate(self) -> None:
        manifest = load_manifest()

        self.assertEqual(manifest["id"], perplexity_search_provider.PERPLEXITY_PLUGIN_ID)
        self.assertEqual(manifest["name"], "Perplexity Search")
        self.assertEqual(manifest["version"], "0.2.1")
        self.assertEqual(manifest["type"], "provider")
        self.assertEqual(manifest["entrypoints"], {"python": "perplexity_search_provider:register"})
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
                    "id": perplexity_search_provider.PERPLEXITY_CONNECTION_TYPE_ID,
                    "display_name": "Perplexity Search",
                    "aliases": ["perplexity"],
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
            REPOSITORY_ROOT / "plugin.json", perplexity_search_provider.PERPLEXITY_PLUGIN_ID
        )

        self.assertEqual(raw["schema_version"], 1)
        self.assertEqual(metadata, {"summary": raw["summary"], "description": raw["description"]})

    def test_public_text_states_egress_billing_independence_and_status(self) -> None:
        catalog = json.loads((REPOSITORY_ROOT / "catalog.json").read_text(encoding="utf-8"))
        readme = flowed((REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8"))
        description = catalog["description"]

        for text in (description, readme):
            self.assertIn("api.perplexity.ai", text)
            self.assertIn("not made or endorsed by Perplexity", text)
        # One sentence says a live Perplexity account is not checked yet, in any wording or case.
        pending = r"(?i)\byet\b[^.]*live perplexity account|live perplexity account[^.]*\byet\b"
        self.assertIn("bills each successful search to your Perplexity API account", description)
        self.assertRegex(description, pending)
        self.assertIn("Queries go to Perplexity and are billed to your Perplexity API", readme)
        self.assertRegex(readme, pending)
        self.assertIn("perplexity-search-web-v1", readme)
        self.assertIn("can still follow a search that ran", readme)
        self.assertIn("only the connection's close ended", readme)
        self.assertNotIn("breaks after it was established", readme)
        self.assertNotIn("ran and was billed", readme)
        for citation in (
            "https://docs.perplexity.ai/api-reference/search-post",
            "https://docs.perplexity.ai/docs/search/overview",
            "https://docs.perplexity.ai/docs/getting-started/pricing#search-api-pricing",
        ):
            self.assertIn(citation, readme)

    def test_readme_states_the_install_path_and_known_onboarding_limitation(self) -> None:
        # Shell line continuations are joined so each command reads as one line.
        text = (REPOSITORY_ROOT / "README.md").read_text(encoding="utf-8")
        readme = flowed(text.replace("\\\n", "\n"))
        plugin = 'ai.branespace.search.perplexity --home "$BRANESPACE_DEV_HOME"'
        roots = (
            '--plugin-source-root "$BRANESPACE_CORE/plugins" '
            '--plugin-source-root "$BRANESPACE_PLUGINS"'
        )

        self.assertNotIn("plugin management", readme)
        self.assertNotIn("cannot be installed from the app", readme)
        self.assertIn("[Branespace Registry](https://registry.branespace.ai/plugins)", readme)
        self.assertIn("System > Settings > Plugins Manager", readme)
        self.assertIn(f"branespace plugins install {plugin} {roots}", readme)
        # `enable` takes no source root: activation follows it directly.
        self.assertIn(f"branespace plugins enable {plugin} branespace plugins activate", readme)
        self.assertIn(f"branespace plugins activate {plugin} {roots}", readme)
        self.assertIn("leaves web search out of", readme)
        self.assertNotIn("runtime_composition_unavailable", readme)

    def test_registers_one_exact_high_risk_provider_and_facets(self) -> None:
        context = RecordingRegistrationContext()

        perplexity_search_provider.register(context)

        self.assertEqual(len(context.capabilities), 1)
        capability = context.capabilities[0]
        self.assertEqual(
            {key: value for key, value in capability.items() if key != "handler"},
            {
                "provider_id": perplexity_search_provider.PERPLEXITY_WEB_SEARCH_PROVIDER_ID,
                "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                "risk_class": "high",
            },
        )
        self.assertIs(capability["handler"], perplexity_search_provider.handle_web_search)
        self.assertEqual(
            context.contracts,
            [
                {
                    "provider_id": perplexity_search_provider.PERPLEXITY_WEB_SEARCH_PROVIDER_ID,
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
                    "provider_id": perplexity_search_provider.PERPLEXITY_WEB_SEARCH_PROVIDER_ID,
                    "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                    "provider_class": "cloud_api",
                    "data_egress_class": "external_provider",
                    "connection_type_id": perplexity_search_provider.PERPLEXITY_CONNECTION_TYPE_ID,
                }
            ],
        )
        self.assertEqual(len(context.options), 1)
        self.assertEqual(
            {key: value for key, value in context.options[0].items() if key != "resolver"},
            {
                "provider_id": perplexity_search_provider.PERPLEXITY_WEB_SEARCH_PROVIDER_ID,
                "capability_name": WEB_SEARCH_CAPABILITY_NAME,
            },
        )
        self.assertIs(
            context.options[0]["resolver"],
            perplexity_search_provider.resolve_perplexity_web_search_options,
        )


if __name__ == "__main__":
    unittest.main()
