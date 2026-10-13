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

import brave_search_provider
from tests.support import RecordingRegistrationContext

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class ManifestAndRegistrationTests(unittest.TestCase):
    def test_manifest_is_exact_standalone_immutable_candidate(self) -> None:
        manifest = json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))

        self.assertEqual(manifest["id"], brave_search_provider.BRAVE_PLUGIN_ID)
        self.assertEqual(manifest["version"], "0.1.2")
        self.assertEqual(manifest["entrypoints"], {"python": "brave_search_provider:register"})
        self.assertEqual(
            manifest["runtime_artifacts"],
            ["brave_search_provider.py", "branespace_brave_http_transport.py"],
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
        self.assertEqual(len(manifest["connection_types"]), 1)
        connection = manifest["connection_types"][0]
        self.assertEqual(connection["id"], brave_search_provider.BRAVE_CONNECTION_TYPE_ID)
        self.assertEqual(connection["advertised_roles"], [WEB_SEARCH_CAPABILITY_NAME])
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

    def test_registers_one_exact_high_risk_provider_and_facets(self) -> None:
        context = RecordingRegistrationContext()

        brave_search_provider.register(context)

        self.assertEqual(len(context.capabilities), 1)
        capability = context.capabilities[0]
        self.assertEqual(
            {key: value for key, value in capability.items() if key != "handler"},
            {
                "provider_id": brave_search_provider.BRAVE_WEB_SEARCH_PROVIDER_ID,
                "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                "risk_class": "high",
            },
        )
        self.assertIs(capability["handler"], brave_search_provider.handle_web_search)
        self.assertEqual(
            context.contracts,
            [
                {
                    "provider_id": brave_search_provider.BRAVE_WEB_SEARCH_PROVIDER_ID,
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
                    "provider_id": brave_search_provider.BRAVE_WEB_SEARCH_PROVIDER_ID,
                    "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                    "provider_class": "cloud_api",
                    "data_egress_class": "external_provider",
                    "connection_type_id": brave_search_provider.BRAVE_CONNECTION_TYPE_ID,
                }
            ],
        )
        self.assertEqual(len(context.options), 1)
        self.assertEqual(
            {key: value for key, value in context.options[0].items() if key != "resolver"},
            {
                "provider_id": brave_search_provider.BRAVE_WEB_SEARCH_PROVIDER_ID,
                "capability_name": WEB_SEARCH_CAPABILITY_NAME,
            },
        )
        self.assertIs(
            context.options[0]["resolver"],
            brave_search_provider.resolve_brave_web_search_options,
        )


if __name__ == "__main__":
    unittest.main()
