from __future__ import annotations

import json
import unittest
import urllib.error
import urllib.request

from branespace.plugin_api.contracts.models.embed_v1 import MODEL_EMBED_CAPABILITY_NAME
from branespace.plugin_api.contracts.models.infer_contextual_tools_v4 import (
    MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_DIGEST,
    MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_ID,
)
from branespace.plugin_api.contracts.models.infer_v1 import (
    MODEL_INFER_CAPABILITY_NAME,
)
from tests.support import (
    MANIFEST_PATH,
    OLLAMA_CONNECTION_TYPE_ID,
    OLLAMA_PLUGIN_ID,
    OLLAMA_PROVIDER_ID,
    FakeModelInferRequest,
    FakeOllamaContext,
    RecordingOllamaHTTP,
    RecordingOllamaOpener,
    load_ollama_provider_module,
    model_request_payload,
)


class OllamaRegistrationTests(unittest.TestCase):
    def test_ollama_manifest_declares_runtime_entrypoint_capability_and_settings(self) -> None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], OLLAMA_PLUGIN_ID)
        self.assertEqual(manifest["version"], "0.1.24")
        self.assertEqual(manifest["entrypoints"], {"python": "ollama_provider:register"})
        self.assertEqual(
            manifest["runtime_artifacts"],
            [
                "ollama_provider.py",
                "branespace_ollama_http_transport.py",
                "ollama_function_tools.py",
                "ollama_token_usage.py",
                "ollama_protocol.py",
                "ollama_structured_outputs.py",
                "ollama_embedding.py",
            ],
        )
        self.assertEqual(
            manifest["capabilities"],
            {
                "provides": [
                    {
                        "name": MODEL_INFER_CAPABILITY_NAME,
                        "risk_class": "high",
                        "contract_references": [
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": "model.infer.v1",
                                "contract_digest": (
                                    "sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6"
                                    "715c4a36d4fbb58cf9118391"
                                ),
                            },
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": "model.infer.contextual.v1",
                                "contract_digest": (
                                    "sha256:6cadc1b2f7db6451593a402008fe328fcd31ca18"
                                    "c38fe78d6fbdb3d21d07e397"
                                ),
                            },
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": "model.infer.tools.v1",
                                "contract_digest": (
                                    "sha256:cf4eb3448dec1a4c23c96311733add8a2a9dc3a6394f871d246eb3f6e7c52556"
                                ),
                            },
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": "model.infer.contextual_tools.v1",
                                "contract_digest": (
                                    "sha256:9c55a29be9de091c987d096ae9e27c4912dfbe85f786b15ba4bb1e25131f7abd"
                                ),
                            },
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": "model.infer.contextual_tools.v3",
                                "contract_digest": (
                                    "sha256:bc67f8a7cd97b373c82e499cbefd9c70ee39f04e65a74a031f0b2a16bad8687b"
                                ),
                            },
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_ID,
                                "contract_digest": MODEL_INFER_CONTEXTUAL_TOOLS_V4_CONTRACT_DIGEST,
                            },
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": "model.infer.structured.v1",
                                "contract_digest": (
                                    "sha256:2c5d1b99ef9d226fbaeb719efacbc54fd"
                                    "c8b8e38b7f28b095417c531cd8b854d"
                                ),
                            },
                        ],
                    },
                    {
                        "name": MODEL_EMBED_CAPABILITY_NAME,
                        "risk_class": "high",
                        "contract_references": [
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": "model.embed.v1",
                                "contract_digest": (
                                    "sha256:1d47e3947e2c1b0e077af3d49fd68eb038c8cfc"
                                    "cf9ec02b948c89a9776a1cc33"
                                ),
                            }
                        ],
                    },
                ],
                "requires": [],
            },
        )
        self.assertEqual(manifest["settings_schema"], {})
        self.assertEqual(len(manifest["connection_types"]), 1)
        connection_type = manifest["connection_types"][0]
        self.assertEqual(connection_type["id"], OLLAMA_CONNECTION_TYPE_ID)
        self.assertEqual(connection_type["secret_requirements"], {})
        self.assertEqual(connection_type["advertised_roles"], [MODEL_INFER_CAPABILITY_NAME])
        self.assertTrue(connection_type["default_recommended"])
        self.assertEqual(
            connection_type["settings_schema"],
            {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "base_url": {"type": "string"},
                    "temperature": {"type": "number"},
                    "top_p": {"type": "number"},
                },
                "required": [],
            },
        )

    def test_ollama_handler_posts_generate_request_and_returns_model_response(self) -> None:
        module = load_ollama_provider_module()
        fake_http = RecordingOllamaHTTP(
            {
                "model": "llama3.2:test",
                "response": "local handler answer",
                "done": True,
                "done_reason": "stop",
            }
        )
        fake_context = FakeOllamaContext(settings={"temperature": 0.7, "top_p": 0.9})
        original_build_opener = urllib.request.build_opener
        urllib.request.build_opener = lambda *handlers: RecordingOllamaOpener(fake_http)
        try:
            result = module.handle_model_infer(
                FakeModelInferRequest(
                    model_request_payload(
                        ("Hello", "local runtime"),
                        model_id="llama3.2:test",
                        max_output_tokens=64,
                    )
                ),
                fake_context,
            )
        finally:
            urllib.request.build_opener = original_build_opener

        self.assertEqual(fake_context.requested_connection_type_ids, [OLLAMA_CONNECTION_TYPE_ID])
        self.assertEqual(
            result,
            {
                "schema_version": 1,
                "output": [{"type": "text", "text": "local handler answer"}],
                "stop_reason": "complete",
                "usage": {},
                "provider_trace": {
                    "provider_id": OLLAMA_PROVIDER_ID,
                    "provider_plugin_id": OLLAMA_PLUGIN_ID,
                    "request_schema": "model.infer.request.v1",
                    "response_schema": "model.infer.response.v1",
                },
            },
        )
        self.assertEqual(
            [(call["method"], call["url"]) for call in fake_http.calls],
            [
                ("GET", "http://localhost:11434/api/tags"),
                ("POST", "http://localhost:11434/api/show"),
                ("GET", "http://localhost:11434/api/tags"),
                ("POST", "http://localhost:11434/api/generate"),
            ],
        )
        call = fake_http.calls[-1]
        self.assertEqual(call["url"], "http://localhost:11434/api/generate")
        self.assertEqual(call["method"], "POST")
        self.assertEqual(call["timeout"], 180)
        self.assertEqual(call["headers"]["content-type"], "application/json")
        self.assertNotIn("authorization", call["headers"])
        self.assertEqual(
            call["body"],
            {
                "model": "llama3.2:test",
                "prompt": "Hello\n\nlocal runtime",
                "stream": False,
                "think": False,
                "options": {
                    "num_predict": 64,
                    "temperature": 0.7,
                    "top_p": 0.9,
                },
            },
        )
