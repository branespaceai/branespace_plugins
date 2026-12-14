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

import searxng_search_provider
from tests.support import RecordingRegistrationContext

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class ManifestAndRegistrationTests(unittest.TestCase):
    def test_manifest_is_exact_standalone_candidate(self) -> None:
        manifest = json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))

        self.assertEqual(manifest["id"], searxng_search_provider.SEARXNG_PLUGIN_ID)
        self.assertEqual(manifest["name"], "SearXNG")
        self.assertEqual(manifest["version"], "0.2.1")
        self.assertEqual(manifest["type"], "provider")
        self.assertEqual(manifest["entrypoints"], {"python": "searxng_search_provider:register"})
        self.assertEqual(
            manifest["runtime_artifacts"],
            ["searxng_search_provider.py", "branespace_searxng_http_transport.py"],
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
        self.assertEqual(connection["id"], searxng_search_provider.SEARXNG_CONNECTION_TYPE_ID)
        self.assertEqual(connection["advertised_roles"], [WEB_SEARCH_CAPABILITY_NAME])
        self.assertEqual(connection["secret_requirements"], {})

    def test_connection_has_only_the_instance_address_setting(self) -> None:
        manifest = json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))
        schema = manifest["connection_types"][0]["settings_schema"]

        self.assertEqual(schema["type"], "object")
        self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(list(schema["properties"]), ["base_url"])
        base_url = schema["properties"]["base_url"]
        self.assertEqual(base_url["type"], "string")
        self.assertEqual(base_url["default"], searxng_search_provider.SEARXNG_DEFAULT_BASE_URL)
        self.assertEqual(
            base_url["maxLength"], searxng_search_provider.SEARXNG_MAX_BASE_URL_CHARACTERS
        )
        self.assertEqual(
            searxng_search_provider.searxng_search_url({"base_url": base_url["default"]}),
            "http://127.0.0.1:8888/search",
        )

    def test_catalog_entry_fits_core_sidecar_bounds(self) -> None:
        raw = (REPOSITORY_ROOT / "catalog.json").read_bytes()
        catalog = json.loads(raw)

        self.assertLessEqual(len(raw), 8192)
        self.assertEqual(set(catalog), {"schema_version", "plugin_id", "summary", "description"})
        self.assertEqual(catalog["schema_version"], 1)
        self.assertEqual(catalog["plugin_id"], searxng_search_provider.SEARXNG_PLUGIN_ID)
        self.assertLessEqual(len(catalog["summary"].encode("utf-8")), 512)
        self.assertLessEqual(len(catalog["description"].encode("utf-8")), 4096)
        self.assertIn("not made or endorsed by the SearXNG project", catalog["description"])
        self.assertIn("not yet run against a real SearXNG instance", catalog["description"])
        self.assertIn("made only from the results' titles and snippets", catalog["description"])

    def test_registers_one_exact_high_risk_provider_and_facets(self) -> None:
        context = RecordingRegistrationContext()

        searxng_search_provider.register(context)

        self.assertEqual(len(context.capabilities), 1)
        capability = context.capabilities[0]
        self.assertEqual(
            {key: value for key, value in capability.items() if key != "handler"},
            {
                "provider_id": searxng_search_provider.SEARXNG_WEB_SEARCH_PROVIDER_ID,
                "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                "risk_class": "high",
            },
        )
        self.assertIs(capability["handler"], searxng_search_provider.handle_web_search)
        self.assertEqual(
            context.contracts,
            [
                {
                    "provider_id": searxng_search_provider.SEARXNG_WEB_SEARCH_PROVIDER_ID,
                    "steward_plugin_id": WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": WEB_SEARCH_CONTRACT_ID,
                    "contract_digest": WEB_SEARCH_CONTRACT_DIGEST,
                }
            ],
        )
        # Every query leaves the computer through the instance's search engines.
        self.assertEqual(
            context.authorities,
            [
                {
                    "provider_id": searxng_search_provider.SEARXNG_WEB_SEARCH_PROVIDER_ID,
                    "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                    "provider_class": "cloud_api",
                    "data_egress_class": "external_provider",
                    "connection_type_id": searxng_search_provider.SEARXNG_CONNECTION_TYPE_ID,
                }
            ],
        )
        self.assertEqual(len(context.options), 1)
        self.assertEqual(
            {key: value for key, value in context.options[0].items() if key != "resolver"},
            {
                "provider_id": searxng_search_provider.SEARXNG_WEB_SEARCH_PROVIDER_ID,
                "capability_name": WEB_SEARCH_CAPABILITY_NAME,
            },
        )
        self.assertIs(
            context.options[0]["resolver"],
            searxng_search_provider.resolve_searxng_web_search_options,
        )


if __name__ == "__main__":
    unittest.main()
