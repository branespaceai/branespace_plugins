from __future__ import annotations

import json
import unittest
from pathlib import Path

from branespace.plugin_api.contracts.model_infer_tools_v1 import (
    MODEL_INFER_CONTEXTUAL_TOOLS_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_TOOLS_CONTRACT_ID,
    MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_ID,
    MODEL_INFER_TOOLS_CONTRACT_DIGEST,
    MODEL_INFER_TOOLS_CONTRACT_ID,
)
from branespace.plugin_api.contracts.models.embed_v1 import (
    MODEL_EMBED_CAPABILITY_NAME,
    MODEL_EMBED_CONTRACT_DIGEST,
    MODEL_EMBED_CONTRACT_ID,
    MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
)
from branespace.plugin_api.contracts.models.infer_contextual_tools_v2 import (
    MODEL_INFER_CONTEXTUAL_TOOLS_V2_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_TOOLS_V2_CONTRACT_ID,
)
from branespace.plugin_api.contracts.models.infer_contextual_tools_v4 import (
    MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_ID,
)
from branespace.plugin_api.contracts.models.infer_contextual_v1 import (
    MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_CONTRACT_ID,
)
from branespace.plugin_api.contracts.models.infer_structured_v1 import (
    MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
    MODEL_INFER_STRUCTURED_CONTRACT_ID,
)
from branespace.plugin_api.contracts.models.infer_v1 import (
    MODEL_INFER_CAPABILITY_NAME,
    MODEL_INFER_CONTRACT_DIGEST,
    MODEL_INFER_CONTRACT_ID,
    MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
)
from branespace.plugin_api.contracts.tools.image_generate_v2 import (
    IMAGE_GENERATE_CAPABILITY_NAME,
    IMAGE_GENERATE_CONTRACT_DIGEST,
    IMAGE_GENERATE_CONTRACT_ID,
    IMAGE_GENERATE_CONTRACT_STEWARD_PLUGIN_ID,
)
from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WEB_SEARCH_CAPABILITY_NAME,
    WEB_SEARCH_CONTRACT_DIGEST,
    WEB_SEARCH_CONTRACT_ID,
    WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
)
from openai_contract_fixtures import (
    OPENAI_CONNECTION_TYPE_ID,
    OPENAI_EMBEDDING_PROVIDER_ID,
    OPENAI_IMAGE_GENERATION_PROVIDER_ID,
    OPENAI_INFERENCE_PROVIDER_ID,
    OPENAI_PLUGIN_ID,
    OPENAI_WEB_SEARCH_PROVIDER_ID,
    RecordingRegistrationContext,
)

import openai_provider

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class ManifestConformanceTests(unittest.TestCase):
    def test_manifest_declares_exact_provider_contracts_and_account_connection(self) -> None:
        manifest = json.loads((REPOSITORY_ROOT / "plugin.json").read_text(encoding="utf-8"))

        self.assertEqual(manifest["id"], OPENAI_PLUGIN_ID)
        self.assertEqual(manifest["version"], "0.1.52")
        self.assertEqual(
            manifest["capabilities"]["provides"],
            [
                {
                    "name": MODEL_INFER_CAPABILITY_NAME,
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_INFER_CONTRACT_ID,
                            "contract_digest": MODEL_INFER_CONTRACT_DIGEST,
                        },
                        {
                            "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_INFER_CONTEXTUAL_CONTRACT_ID,
                            "contract_digest": MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST,
                        },
                        {
                            "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_INFER_TOOLS_CONTRACT_ID,
                            "contract_digest": MODEL_INFER_TOOLS_CONTRACT_DIGEST,
                        },
                        {
                            "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_INFER_CONTEXTUAL_TOOLS_CONTRACT_ID,
                            "contract_digest": MODEL_INFER_CONTEXTUAL_TOOLS_CONTRACT_DIGEST,
                        },
                        {
                            "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_INFER_CONTEXTUAL_TOOLS_V2_CONTRACT_ID,
                            "contract_digest": MODEL_INFER_CONTEXTUAL_TOOLS_V2_CONTRACT_DIGEST,
                        },
                        {
                            "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_ID,
                            "contract_digest": MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_DIGEST,
                        },
                        {
                            "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_ID,
                            "contract_digest": MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_DIGEST,
                        },
                        {
                            "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_INFER_STRUCTURED_CONTRACT_ID,
                            "contract_digest": MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
                        },
                    ],
                },
                {
                    "name": MODEL_EMBED_CAPABILITY_NAME,
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": MODEL_EMBED_CONTRACT_ID,
                            "contract_digest": MODEL_EMBED_CONTRACT_DIGEST,
                        }
                    ],
                },
                {
                    "name": IMAGE_GENERATE_CAPABILITY_NAME,
                    "risk_class": "high",
                    "contract_references": [
                        {
                            "steward_plugin_id": IMAGE_GENERATE_CONTRACT_STEWARD_PLUGIN_ID,
                            "contract_id": IMAGE_GENERATE_CONTRACT_ID,
                            "contract_digest": IMAGE_GENERATE_CONTRACT_DIGEST,
                        }
                    ],
                },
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
                },
            ],
        )
        self.assertEqual(
            manifest["connection_types"],
            [
                {
                    "id": OPENAI_CONNECTION_TYPE_ID,
                    "display_name": "OpenAI",
                    "aliases": ["openai"],
                    "settings_schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "properties": {
                            "reasoning_effort": {
                                "default": "default",
                                "description": "Default for profiles using this connection. The model uses its own "
                                "default when a level is unavailable.",
                                "enum": [
                                    "default",
                                    "none",
                                    "minimal",
                                    "low",
                                    "medium",
                                    "high",
                                    "xhigh",
                                    "max",
                                ],
                                "title": "Reasoning effort",
                                "type": "string",
                            },
                            "organization_id": {"type": "string", "title": "Organization ID"},
                            "web_search_action_budget": {
                                "type": "integer",
                                "minimum": 1,
                                "maximum": 32,
                                "default": 8,
                                "title": "Web search action budget",
                                "description": (
                                    "Requested maximum searches, page opens, and find-in-page actions "
                                    "per Web search invocation (default 8, range 1–32). This is a requested "
                                    "cost control, not a guaranteed execution limit."
                                ),
                            },
                        },
                        "required": [],
                    },
                    "secret_requirements": {
                        "api_key": {
                            "kind": "api_key",
                            "required": True,
                            "display_name": "API key",
                        }
                    },
                    "advertised_roles": [
                        MODEL_INFER_CAPABILITY_NAME,
                        IMAGE_GENERATE_CAPABILITY_NAME,
                        WEB_SEARCH_CAPABILITY_NAME,
                    ],
                    "default_recommended": True,
                }
            ],
        )


class RuntimeRegistrationConformanceTests(unittest.TestCase):
    def test_static_discovery_matches_native_accounting(self) -> None:
        from unittest.mock import Mock

        from openai_provider.context import ACCOUNTING_METHOD, CONTEXT_FACTS

        context = RecordingRegistrationContext()
        context.declare_static_model_context = Mock()
        openai_provider.register(context)
        context.declare_static_model_context.assert_called_once_with(
            provider_id=openai_provider.OPENAI_PROVIDER_ID,
            facts=CONTEXT_FACTS,
            accounting_method=ACCOUNTING_METHOD,
        )

    def test_register_declares_exact_handlers_contracts_authorities_and_resolvers(self) -> None:
        context = RecordingRegistrationContext()

        from openai_provider.context import prepare_model_request

        openai_provider.register(context)

        self.assertEqual(
            [
                {key: value for key, value in call.items() if key != "handler"}
                for call in context.capabilities
            ],
            [
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "capability_name": MODEL_INFER_CAPABILITY_NAME,
                    "risk_class": "high",
                    "model_request_preparer": prepare_model_request,
                },
                {
                    "provider_id": OPENAI_EMBEDDING_PROVIDER_ID,
                    "capability_name": MODEL_EMBED_CAPABILITY_NAME,
                    "risk_class": "high",
                },
                {
                    "provider_id": OPENAI_IMAGE_GENERATION_PROVIDER_ID,
                    "capability_name": IMAGE_GENERATE_CAPABILITY_NAME,
                    "risk_class": "high",
                },
                {
                    "provider_id": OPENAI_WEB_SEARCH_PROVIDER_ID,
                    "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                    "risk_class": "high",
                },
            ],
        )
        self.assertIs(context.capabilities[0]["handler"], openai_provider.handle_model_infer)
        self.assertIs(context.capabilities[1]["handler"], openai_provider.handle_model_embed)
        self.assertIs(context.capabilities[2]["handler"], openai_provider.handle_image_generate)
        self.assertIs(context.capabilities[3]["handler"], openai_provider.handle_web_search)
        self.assertEqual(
            context.contracts,
            [
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": MODEL_INFER_CONTRACT_ID,
                    "contract_digest": MODEL_INFER_CONTRACT_DIGEST,
                },
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": MODEL_INFER_CONTEXTUAL_CONTRACT_ID,
                    "contract_digest": MODEL_INFER_CONTEXTUAL_CONTRACT_DIGEST,
                },
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": MODEL_INFER_TOOLS_CONTRACT_ID,
                    "contract_digest": MODEL_INFER_TOOLS_CONTRACT_DIGEST,
                },
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": MODEL_INFER_CONTEXTUAL_TOOLS_CONTRACT_ID,
                    "contract_digest": MODEL_INFER_CONTEXTUAL_TOOLS_CONTRACT_DIGEST,
                },
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": MODEL_INFER_CONTEXTUAL_TOOLS_V2_CONTRACT_ID,
                    "contract_digest": MODEL_INFER_CONTEXTUAL_TOOLS_V2_CONTRACT_DIGEST,
                },
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_ID,
                    "contract_digest": MODEL_INFER_CONTEXTUAL_TOOLS_V3_CONTRACT_DIGEST,
                },
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_ID,
                    "contract_digest": MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_DIGEST,
                },
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "steward_plugin_id": MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": MODEL_INFER_STRUCTURED_CONTRACT_ID,
                    "contract_digest": MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
                },
                {
                    "provider_id": OPENAI_EMBEDDING_PROVIDER_ID,
                    "steward_plugin_id": MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": MODEL_EMBED_CONTRACT_ID,
                    "contract_digest": MODEL_EMBED_CONTRACT_DIGEST,
                },
                {
                    "provider_id": OPENAI_IMAGE_GENERATION_PROVIDER_ID,
                    "steward_plugin_id": IMAGE_GENERATE_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": IMAGE_GENERATE_CONTRACT_ID,
                    "contract_digest": IMAGE_GENERATE_CONTRACT_DIGEST,
                },
                {
                    "provider_id": OPENAI_WEB_SEARCH_PROVIDER_ID,
                    "steward_plugin_id": WEB_SEARCH_CONTRACT_STEWARD_PLUGIN_ID,
                    "contract_id": WEB_SEARCH_CONTRACT_ID,
                    "contract_digest": WEB_SEARCH_CONTRACT_DIGEST,
                },
            ],
        )
        self.assertEqual(
            context.inference_authorities,
            [
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "provider_class": "cloud_api",
                    "data_egress_class": "external_provider",
                    "connection_type_id": OPENAI_CONNECTION_TYPE_ID,
                }
            ],
        )
        self.assertEqual(
            context.embedding_authorities,
            [
                {
                    "provider_id": OPENAI_EMBEDDING_PROVIDER_ID,
                    "provider_class": "cloud_api",
                    "data_egress_class": "external_provider",
                    "connection_type_id": OPENAI_CONNECTION_TYPE_ID,
                }
            ],
        )
        self.assertEqual(
            [call["provider_id"] for call in context.options],
            [OPENAI_INFERENCE_PROVIDER_ID, OPENAI_EMBEDDING_PROVIDER_ID],
        )
        self.assertIs(
            context.options[0]["resolver"],
            openai_provider.resolve_openai_inference_options,
        )
        self.assertIs(
            context.options[1]["resolver"],
            openai_provider.resolve_openai_embedding_options,
        )
        self.assertEqual(
            context.agent_tool_authorities,
            [
                {
                    "provider_id": OPENAI_IMAGE_GENERATION_PROVIDER_ID,
                    "capability_name": IMAGE_GENERATE_CAPABILITY_NAME,
                    "provider_class": "cloud_api",
                    "data_egress_class": "external_provider",
                    "connection_type_id": OPENAI_CONNECTION_TYPE_ID,
                },
                {
                    "provider_id": OPENAI_WEB_SEARCH_PROVIDER_ID,
                    "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                    "provider_class": "cloud_api",
                    "data_egress_class": "external_provider",
                    "connection_type_id": OPENAI_CONNECTION_TYPE_ID,
                },
            ],
        )
        self.assertEqual(
            [
                {key: value for key, value in call.items() if key != "resolver"}
                for call in context.agent_tool_options
            ],
            [
                {
                    "provider_id": OPENAI_IMAGE_GENERATION_PROVIDER_ID,
                    "capability_name": IMAGE_GENERATE_CAPABILITY_NAME,
                    "catalog_provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                },
                {
                    "provider_id": OPENAI_WEB_SEARCH_PROVIDER_ID,
                    "capability_name": WEB_SEARCH_CAPABILITY_NAME,
                    "catalog_provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                },
            ],
        )
        self.assertIs(
            context.agent_tool_options[0]["resolver"],
            openai_provider.resolve_openai_image_generation_options,
        )
        self.assertIs(
            context.agent_tool_options[1]["resolver"],
            openai_provider.resolve_openai_web_search_options,
        )
        self.assertEqual(
            context.account_catalogs,
            [
                {
                    "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                    "resolver": openai_provider.resolve_openai_account_catalog,
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()
