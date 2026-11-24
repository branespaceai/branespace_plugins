from __future__ import annotations

import unittest

from branespace.plugin_api.contracts.tools.image_generate_v2 import (
    IMAGE_GENERATE_CAPABILITY_NAME,
)
from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WEB_SEARCH_CAPABILITY_NAME,
)
from openai_contract_fixtures import (
    OPENAI_IMAGE_GENERATION_PROVIDER_ID,
    OPENAI_PLUGIN_ID,
    OPENAI_WEB_SEARCH_PROVIDER_ID,
)

import openai_provider


class OpenAIAgentToolOptionsTests(unittest.TestCase):
    def test_tool_options_preserve_exact_identity_without_claiming_compatibility(self) -> None:
        query = {
            "schema_id": "agent.tool.provider_options.query.v2",
            "schema_version": 2,
            "requested_model_id": None,
            "max_options": 256,
        }
        image_options = openai_provider.resolve_openai_image_generation_options(
            query,
            object(),
        )
        web_options = openai_provider.resolve_openai_web_search_options(query, object())

        for envelope, provider_id, capability_name in (
            (
                image_options,
                OPENAI_IMAGE_GENERATION_PROVIDER_ID,
                IMAGE_GENERATE_CAPABILITY_NAME,
            ),
            (web_options, OPENAI_WEB_SEARCH_PROVIDER_ID, WEB_SEARCH_CAPABILITY_NAME),
        ):
            self.assertEqual(
                {key: value for key, value in envelope.items() if key != "options"},
                {
                    "schema_id": "agent.tool.provider_options.v2",
                    "schema_version": 2,
                    "provider_id": provider_id,
                    "provider_plugin_id": OPENAI_PLUGIN_ID,
                    "capability_name": capability_name,
                },
            )
            self.assertIn(
                {"model_id": "gpt-6.2-sol", "availability": "unverified"}, envelope["options"]
            )
            self.assertTrue(
                all(item["availability"] == "unverified" for item in envelope["options"])
            )
            self.assertNotIn(
                "gpt-image-2.6-sunburst", [item["model_id"] for item in envelope["options"]]
            )

        unverified_query = {
            "schema_id": "agent.tool.provider_options.query.v2",
            "schema_version": 2,
            "requested_model_id": "gpt-5.5",
            "max_options": 1,
        }
        self.assertEqual(
            openai_provider.resolve_openai_web_search_options(
                unverified_query,
                object(),
            )["options"],
            [{"model_id": "gpt-5.5", "availability": "unverified"}],
        )

    def test_malformed_tool_options_queries_fail_closed(self) -> None:
        cases = (
            {
                "schema_id": "wrong.v1",
                "schema_version": 2,
                "requested_model_id": None,
                "max_options": 1,
            },
            {
                "schema_id": "agent.tool.provider_options.query.v2",
                "schema_version": True,
                "requested_model_id": None,
                "max_options": 1,
            },
            {
                "schema_id": "agent.tool.provider_options.query.v2",
                "schema_version": 2,
                "requested_model_id": " gpt-5.6",
                "max_options": 1,
            },
            {
                "schema_id": "agent.tool.provider_options.query.v2",
                "schema_version": 2,
                "requested_model_id": None,
                "max_options": 0,
            },
            {
                "schema_id": "agent.tool.provider_options.query.v2",
                "schema_version": 2,
                "requested_model_id": None,
                "max_options": 1,
                "extra": True,
            },
        )
        for query in cases:
            with (
                self.subTest(query=query),
                self.assertRaises(openai_provider.OpenAIProviderRuntimeError),
            ):
                openai_provider.resolve_openai_image_generation_options(query, object())
