from __future__ import annotations

import json
import unittest
from pathlib import Path

from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WEB_SEARCH_CAPABILITY_NAME,
    WEB_SEARCH_CONTRACT_DIGEST,
    WEB_SEARCH_CONTRACT_ID,
    WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
)

import tavily_search_provider
from tests.support import RecordingRegistrationContext

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class ManifestAndRegistrationTests(unittest.TestCase):
    def test_manifest_is_exact_standalone_candidate(self) -> None:
        manifest = json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))

        self.assertEqual(manifest["id"], tavily_search_provider.TAVILY_PLUGIN_ID)
        self.assertEqual(manifest["name"], "Tavily Search")
        self.assertEqual(manifest["version"], "0.2.1")
        self.assertEqual(manifest["type"], "provider")
        self.assertEqual(manifest["entrypoints"], {"python": "tavily_search_provider:register"})
        self.assertEqual(
            manifest["runtime_artifacts"],
            ["tavily_search_provider.py", "branespace_tavily_http_transport.py"],
        )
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
        self.assertEqual(manifest["settings_schema"], {})
        self.assertEqual(len(manifest["connection_types"]), 1)
        connection = manifest["connection_types"][0]
        self.assertEqual(connection["id"], tavily_search_provider.TAVILY_CONNECTION_TYPE_ID)
        self.assertEqual(connection["aliases"], ["tavily"])
        self.assertEqual(connection["advertised_roles"], [WEB_SEARCH_CAPABILITY_NAME])
        self.assertEqual(connection["settings_schema"]["properties"], {})
        self.assertIs(connection["settings_schema"]["additionalProperties"], False)
        self.assertEqual(
            connection["secret_requirements"],
            {
                "api_key": {
                    "kind": "api_key",
                    "required": True,
                    "display_name": "API key",
                }
            },
        )

    def test_catalog_entry_names_the_plugin_and_its_disclosures(self) -> None:
        catalog = json.loads((REPOSITORY_ROOT / "catalog.json").read_text(encoding="utf-8"))

        self.assertEqual(set(catalog), {"schema_version", "plugin_id", "summary", "description"})
        self.assertEqual(catalog["schema_version"], 1)
        self.assertEqual(catalog["plugin_id"], tavily_search_provider.TAVILY_PLUGIN_ID)
        self.assertLessEqual(len(catalog["summary"]), 512)
        self.assertLessEqual(len(catalog["description"]), 4096)
        for disclosure in (
            "not made or endorsed by Tavily",
            "api.tavily.com",
            "credits",
        ):
            self.assertIn(disclosure, catalog["description"])
        # One sentence says a live Tavily account is not checked yet, in any wording or case.
        self.assertRegex(
            catalog["description"],
            r"(?i)\byet\b[^.]*live tavily account|live tavily account[^.]*\byet\b",
        )

    def test_registers_one_exact_high_risk_provider_and_facets(self) -> None:
        context = RecordingRegistrationContext()

        tavily_search_provider.register(context)

        self.assertEqual(len(context.capabilities), 1)
        capability = context.capabilities[0]
        self.assertEqual(
            {key: value for key, value in capability.items() if key != "handler"},
            {
                "provider_id": tavily_search_provider.TAVILY_WEB_SEARCH_PROVIDER_ID,
                "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                "risk_class": "high",
            },
        )
        self.assertIs(capability["handler"], tavily_search_provider.handle_web_search)
        self.assertEqual(
            context.contracts,
            [
                {
                    "provider_id": tavily_search_provider.TAVILY_WEB_SEARCH_PROVIDER_ID,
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
                    "provider_id": tavily_search_provider.TAVILY_WEB_SEARCH_PROVIDER_ID,
                    "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                    "provider_class": "cloud_api",
                    "data_egress_class": "external_provider",
                    "connection_type_id": tavily_search_provider.TAVILY_CONNECTION_TYPE_ID,
                }
            ],
        )
        self.assertEqual(len(context.options), 1)
        self.assertEqual(
            {key: value for key, value in context.options[0].items() if key != "resolver"},
            {
                "provider_id": tavily_search_provider.TAVILY_WEB_SEARCH_PROVIDER_ID,
                "capability_name": WEB_SEARCH_CAPABILITY_NAME,
            },
        )
        self.assertIs(
            context.options[0]["resolver"],
            tavily_search_provider.resolve_tavily_web_search_options,
        )


if __name__ == "__main__":
    unittest.main()
