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
from tests.provider.support import (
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
        self.assertEqual(manifest["version"], "0.1.37")
        self.assertEqual(manifest["entrypoints"], {"python": "ollama_provider.runtime:register"})
        self.assertEqual(
            manifest["runtime_artifacts"],
            [
                "ollama_provider/__init__.py",
                "ollama_provider/embedding.py",
                "ollama_provider/function_tools.py",
                "ollama_provider/protocol.py",
                "ollama_provider/runtime.py",
                "ollama_provider/sizing.py",
                "ollama_provider/structured_outputs.py",
                "ollama_provider/token_usage.py",
                "ollama_provider/transport.py",
                "ollama_setup/__init__.py",
                "ollama_setup/contracts.py",
                "ollama_setup/inspection.py",
                "ollama_setup/network.py",
                "ollama_setup/platforms.py",
                "ollama_setup/process.py",
                "ollama_setup/workflow.py",
                "ollama_provider/image_accounting.py",
            ],
        )
        self.assertEqual(
            {
                "provides": [
                    p
                    for p in manifest["capabilities"]["provides"]
                    if p["name"].startswith("model.")
                ],
                "requires": manifest["capabilities"]["requires"],
            },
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
                                    "sha256:40b02e8518d103cf3fd3a879f8c52c6f96093ef61f065347c6bcd4f871df1147"
                                ),
                            },
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": "model.infer.tools.v1",
                                "contract_digest": (
                                    "sha256:51f863ff7ef23c0546abf6cd3f93819a2f17127be81246a84ad484fe7f1ddda9"
                                ),
                            },
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": "model.infer.contextual_tools.v1",
                                "contract_digest": (
                                    "sha256:8499261f12bc32761f27a67db60dc0542bc8bc7c5c2065eb37e10c69016ed6af"
                                ),
                            },
                            {
                                "steward_plugin_id": "ai.branespace.core.models",
                                "contract_id": "model.infer.contextual_tools.v3",
                                "contract_digest": (
                                    "sha256:a01c4d6cb891ce07fa2bf996c912d76832b580a9ffb710b216a865e5a06edc28"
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
                    "base_url": {
                        "type": "string",
                        "title": "Ollama base URL",
                        "default": "http://127.0.0.1:11434",
                    },
                    "reasoning_effort": {
                        "type": "string",
                        "title": "Reasoning effort",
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
                        "default": "default",
                        "description": (
                            "Default for profiles using this connection. "
                            "The model uses its own default when a level is unavailable."
                        ),
                    },
                    "temperature": {"type": "number"},
                    "top_p": {"type": "number"},
                    "num_ctx": {
                        "type": "integer",
                        "minimum": 1,
                        "title": "Runtime context tokens",
                        "description": (
                            "Explicit Ollama context allocation for inference. "
                            "Leave unset to use the runtime allocation reported by Ollama."
                        ),
                    },
                    "image_token_estimate": {
                        "type": "integer",
                        "title": "Estimated tokens per image",
                        "description": "Reserve used when no native image token counter is available. This is "
                        "an estimate, not the model context limit. Increase it for models with "
                        "higher image token costs.",
                        "minimum": 1,
                        "maximum": 9007199254740991,
                        "default": 4096,
                    },
                    "image_token_estimates": {
                        "type": "string",
                        "title": "Image token estimates by model",
                        "description": "Optional JSON object of exact model or deployment IDs to estimated "
                        'tokens per image, for example {"my-vision-model": 8192}. Overrides '
                        "the default estimate.",
                        "default": "{}",
                        "maxLength": 65536,
                    },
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
                "options": {
                    "num_predict": 64,
                    "temperature": 0.7,
                    "top_p": 0.9,
                },
            },
        )
