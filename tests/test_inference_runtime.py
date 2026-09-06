from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

from branespace.plugin_api.contracts.models.embed_v1 import MODEL_EMBED_CAPABILITY_NAME
from branespace.plugin_api.contracts.models.infer_contextual_v1 import (
    MAX_CONTEXTUAL_ARTIFACT_AGGREGATE_BYTES,
    MAX_CONTEXTUAL_ARTIFACTS,
    ContextualModelInferenceRequest,
)
from branespace.plugin_api.contracts.models.infer_v1 import (
    MODEL_INFER_CAPABILITY_NAME,
    ModelInferenceRequest,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from tests.support import (
    MANIFEST_PATH,
    OLLAMA_CONNECTION_TYPE_ID,
    OLLAMA_PLUGIN_ID,
    OLLAMA_PROVIDER_ID,
    ClosableOllamaHTTPResponse,
    FailOnOpenOllamaHTTP,
    FakeModelInferRequest,
    FakeOllamaContext,
    RaisingOllamaOpener,
    RecordingOllamaHTTP,
    RecordingOllamaOpener,
    RedirectResponse,
    SizedOllamaHTTPResponse,
    StaticOllamaOpener,
    TrackingOllamaHTTPError,
    load_ollama_provider_module,
    load_ollama_transport_module,
    model_request_payload,
    running_json_server,
)


class _RecordingActivityContext:
    def __init__(self) -> None:
        self.activity: list[tuple[str, dict[str, object]]] = []

    def emit_activity(self, kind: str, payload: dict[str, object]) -> None:
        self.activity.append((kind, payload))


class OllamaProviderRuntimeTests(unittest.TestCase):
    def test_ollama_manifest_declares_runtime_entrypoint_capability_and_settings(self) -> None:
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], OLLAMA_PLUGIN_ID)
        self.assertEqual(manifest["version"], "0.1.12")
        self.assertEqual(manifest["entrypoints"], {"python": "ollama_provider:register"})
        self.assertEqual(
            manifest["runtime_artifacts"],
            [
                "ollama_provider.py",
                "branespace_ollama_http_transport.py",
                "ollama_function_tools.py",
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

    def test_ollama_request_payload_maps_text_model_generation_and_connection_options(
        self,
    ) -> None:
        module = load_ollama_provider_module()
        model_request = ModelInferenceRequest.from_payload(
            model_request_payload(
                ("Hello", "Ollama"),
                model_id="llama3.2:test",
                max_output_tokens=64,
            )
        )

        payload = module._ollama_request_payload(
            model_request,
            settings={"temperature": 0.7, "top_p": 0.9},
        )

        self.assertEqual(
            payload,
            {
                "model": "llama3.2:test",
                "prompt": "Hello\n\nOllama",
                "stream": False,
                "think": False,
                "options": {
                    "num_predict": 64,
                    "temperature": 0.7,
                    "top_p": 0.9,
                },
            },
        )

    def test_ollama_contextual_request_maps_mixed_text_and_images_without_persisting_a_copy(
        self,
    ) -> None:
        module = load_ollama_provider_module()
        first_image = b"\x89PNG\r\n\x1a\nfirst-image"
        second_image = b"\x89PNG\r\n\x1a\nsecond-image"
        text_content = b"exact notes\r\n"
        first_encoded = base64.b64encode(first_image).decode("ascii")
        second_encoded = base64.b64encode(second_image).decode("ascii")
        model_request = module._model_inference_request(
            {
                "schema_version": 1,
                "input": [
                    {"type": "text", "text": "Describe the image."},
                    {
                        "type": "artifact",
                        "artifact_id": "11111111-1111-4111-8111-111111111111",
                        "artifact_version_id": "22222222-2222-4222-8222-222222222222",
                        "content_object_id": hashlib.sha256(first_image).hexdigest(),
                        "display_name": "first.png",
                        "media_type": "image/png",
                        "size_bytes": len(first_image),
                        "encoding": "base64",
                        "data": first_encoded,
                    },
                    {
                        "type": "artifact",
                        "artifact_id": "33333333-3333-4333-8333-333333333333",
                        "artifact_version_id": "44444444-4444-4444-8444-444444444444",
                        "content_object_id": hashlib.sha256(text_content).hexdigest(),
                        "display_name": "notes.txt",
                        "media_type": "text/plain",
                        "size_bytes": len(text_content),
                        "encoding": "base64",
                        "data": base64.b64encode(text_content).decode("ascii"),
                    },
                    {
                        "type": "artifact",
                        "artifact_id": "55555555-5555-4555-8555-555555555555",
                        "artifact_version_id": "66666666-6666-4666-8666-666666666666",
                        "content_object_id": hashlib.sha256(second_image).hexdigest(),
                        "display_name": "second.png",
                        "media_type": "image/png",
                        "size_bytes": len(second_image),
                        "encoding": "base64",
                        "data": second_encoded,
                    },
                    {"type": "text", "text": "Compare both images with the notes."},
                ],
                "generation": {"max_output_tokens": 64},
                "model": {"requested_model_id": "llava:test"},
                "metadata": {},
            }
        )

        payload = module._ollama_request_payload(model_request, settings={})
        expected_prompt = "\n\n".join(
            (
                "Describe the image.",
                "\n".join(
                    (
                        "----- BEGIN BRANESPACE UTF-8 ARTIFACT -----",
                        'display_name: "notes.txt"',
                        'media_type: "text/plain"',
                        f"content_utf8_bytes: {len(text_content)}",
                        "content:",
                        text_content.decode("utf-8"),
                        "----- END BRANESPACE UTF-8 ARTIFACT -----",
                    )
                ),
                "Compare both images with the notes.",
            )
        )

        self.assertEqual(
            payload,
            {
                "model": "llava:test",
                "prompt": expected_prompt,
                "stream": False,
                "think": False,
                "images": [first_encoded, second_encoded],
                "options": {"num_predict": 64},
            },
        )

        with (
            patch.object(module, "_require_current_ollama_local_model") as require_model,
            patch.object(
                module,
                "_post_ollama_json",
                return_value={
                    "model": "llava:test",
                    "response": "image described",
                    "done": True,
                    "done_reason": "stop",
                },
            ) as post_generate,
        ):
            module.handle_model_infer(
                FakeModelInferRequest(dict(model_request.payload)),
                FakeOllamaContext(settings={}),
            )

        self.assertEqual(
            [call.kwargs["required_capability"] for call in require_model.call_args_list],
            ["completion", "vision"],
        )
        self.assertEqual(post_generate.call_args.kwargs["payload"], payload)

    def test_ollama_contextual_request_maps_utf8_text_artifacts_without_vision(self) -> None:
        module = load_ollama_provider_module()
        c_content = b"// caf\xc3\xa9\r\nint main(void) {\r\n    return 0;\r\n}\r\n"
        cpp_content = b"int helper() { return 1; }\n"
        request_payload = {
            "schema_version": 1,
            "input": [
                {"type": "text", "text": "Read these files."},
                {
                    "type": "artifact",
                    "artifact_id": "11111111-1111-4111-8111-111111111111",
                    "artifact_version_id": "22222222-2222-4222-8222-222222222222",
                    "content_object_id": hashlib.sha256(c_content).hexdigest(),
                    "display_name": "héllo.c",
                    "media_type": "text/x-c",
                    "size_bytes": len(c_content),
                    "encoding": "base64",
                    "data": base64.b64encode(c_content).decode("ascii"),
                },
                {"type": "text", "text": "Compare it with this one."},
                {
                    "type": "artifact",
                    "artifact_id": "33333333-3333-4333-8333-333333333333",
                    "artifact_version_id": "44444444-4444-4444-8444-444444444444",
                    "content_object_id": hashlib.sha256(cpp_content).hexdigest(),
                    "display_name": "helper.cpp",
                    "media_type": "text/x-c++",
                    "size_bytes": len(cpp_content),
                    "encoding": "base64",
                    "data": base64.b64encode(cpp_content).decode("ascii"),
                },
                {"type": "text", "text": "Explain both return values."},
            ],
            "model": {"requested_model_id": "llama3.2:test"},
            "metadata": {},
        }
        model_request = ContextualModelInferenceRequest.from_payload(request_payload)

        def artifact_frame(*, display_name: str, media_type: str, content: bytes) -> str:
            return "\n".join(
                (
                    "----- BEGIN BRANESPACE UTF-8 ARTIFACT -----",
                    f"display_name: {json.dumps(display_name, ensure_ascii=False)}",
                    f"media_type: {json.dumps(media_type, ensure_ascii=False)}",
                    f"content_utf8_bytes: {len(content)}",
                    "content:",
                    content.decode("utf-8"),
                    "----- END BRANESPACE UTF-8 ARTIFACT -----",
                )
            )

        expected_prompt = "\n\n".join(
            (
                "Read these files.",
                artifact_frame(
                    display_name="héllo.c",
                    media_type="text/x-c",
                    content=c_content,
                ),
                "Compare it with this one.",
                artifact_frame(
                    display_name="helper.cpp",
                    media_type="text/x-c++",
                    content=cpp_content,
                ),
                "Explain both return values.",
            )
        )

        self.assertEqual(
            module._ollama_request_payload(model_request, settings={}),
            {
                "model": "llama3.2:test",
                "prompt": expected_prompt,
                "stream": False,
                "think": False,
            },
        )

        fake_context = FakeOllamaContext(settings={})
        with (
            patch.object(module, "_require_current_ollama_local_model") as require_model,
            patch.object(
                module,
                "_post_ollama_json",
                return_value={
                    "model": "llama3.2:test",
                    "response": "returns zero",
                    "done": True,
                    "done_reason": "stop",
                },
            ) as post_generate,
        ):
            result = module.handle_model_infer(
                FakeModelInferRequest(request_payload),
                fake_context,
            )

        self.assertEqual(
            [call.kwargs["required_capability"] for call in require_model.call_args_list],
            ["completion"],
        )
        self.assertEqual(post_generate.call_args.kwargs["payload"]["prompt"], expected_prompt)
        self.assertNotIn("images", post_generate.call_args.kwargs["payload"])
        self.assertEqual(
            result["provider_trace"]["request_schema"],
            "model.infer.request.contextual.v1",
        )

    def test_ollama_contextual_request_rejects_unsupported_or_invalid_text_before_access(
        self,
    ) -> None:
        module = load_ollama_provider_module()
        cases = (
            ("unsupported", "application/pdf", b"valid UTF-8 but still binary media"),
            ("invalid_utf8", "text/plain", b"\xff\xfe"),
        )
        for name, media_type, content in cases:
            request_payload = {
                "schema_version": 1,
                "input": [
                    {"type": "text", "text": "Read this file."},
                    {
                        "type": "artifact",
                        "artifact_id": "11111111-1111-4111-8111-111111111111",
                        "artifact_version_id": "22222222-2222-4222-8222-222222222222",
                        "content_object_id": hashlib.sha256(content).hexdigest(),
                        "display_name": "attachment.bin",
                        "media_type": media_type,
                        "size_bytes": len(content),
                        "encoding": "base64",
                        "data": base64.b64encode(content).decode("ascii"),
                    },
                ],
                "model": {"requested_model_id": "llama3.2:test"},
                "metadata": {},
            }
            ContextualModelInferenceRequest.from_payload(request_payload)
            fake_context = FakeOllamaContext(settings={})

            with self.subTest(name=name):
                result = module.handle_model_infer(
                    FakeModelInferRequest(request_payload),
                    fake_context,
                )
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertIs(result.code, CapabilityProviderFailureCode.REQUEST_REJECTED)
                self.assertEqual(fake_context.requested_connection_type_ids, [])

        invalid_result = module.handle_model_infer(
            FakeModelInferRequest({"schema_version": 1}),
            FakeOllamaContext(settings={}),
        )
        self.assertIs(type(invalid_result), CapabilityProviderFailure)
        self.assertIs(
            invalid_result.code,
            CapabilityProviderFailureCode.REQUEST_REJECTED,
        )

        oversized_generation_context = FakeOllamaContext(settings={})
        oversized_generation_result = module.handle_model_infer(
            FakeModelInferRequest(
                model_request_payload(
                    ("Hello",),
                    model_id="llama3.2:test",
                    max_output_tokens=module._OLLAMA_MAX_OUTPUT_TOKENS + 1,
                )
            ),
            oversized_generation_context,
        )
        self.assertIs(type(oversized_generation_result), CapabilityProviderFailure)
        self.assertIs(
            oversized_generation_result.code,
            CapabilityProviderFailureCode.REQUEST_REJECTED,
        )
        self.assertEqual(
            oversized_generation_context.requested_connection_type_ids,
            [],
        )

    def test_ollama_contextual_text_prompt_bound_is_exact_and_transport_safe(self) -> None:
        module = load_ollama_provider_module()
        content = b"x"

        def contextual_payload(prompt_text: str) -> dict[str, object]:
            return {
                "schema_version": 1,
                "input": [
                    {"type": "text", "text": prompt_text},
                    {
                        "type": "artifact",
                        "artifact_id": "11111111-1111-4111-8111-111111111111",
                        "artifact_version_id": "22222222-2222-4222-8222-222222222222",
                        "content_object_id": hashlib.sha256(content).hexdigest(),
                        "display_name": "context.txt",
                        "media_type": "text/plain",
                        "size_bytes": len(content),
                        "encoding": "base64",
                        "data": base64.b64encode(content).decode("ascii"),
                    },
                ],
                "model": {"requested_model_id": "llama3.2:test"},
                "metadata": {},
            }

        baseline_request = ContextualModelInferenceRequest.from_payload(contextual_payload("x"))
        baseline_prompt = module._ollama_model_input(baseline_request).prompt
        framing_bytes = len(baseline_prompt.encode("utf-8")) - 1
        boundary_text_bytes = module._OLLAMA_CONTEXTUAL_TEXT_PROMPT_MAX_UTF8_BYTES - framing_bytes
        boundary_request = ContextualModelInferenceRequest.from_payload(
            contextual_payload("\0" * boundary_text_bytes)
        )
        boundary_input = module._ollama_model_input(boundary_request)
        self.assertEqual(
            len(boundary_input.prompt.encode("utf-8")),
            module._OLLAMA_CONTEXTUAL_TEXT_PROMPT_MAX_UTF8_BYTES,
        )

        oversized_context = FakeOllamaContext(settings={})
        oversized_result = module.handle_model_infer(
            FakeModelInferRequest(contextual_payload("\0" * (boundary_text_bytes + 1))),
            oversized_context,
        )
        self.assertIs(type(oversized_result), CapabilityProviderFailure)
        self.assertIs(
            oversized_result.code,
            CapabilityProviderFailureCode.REQUEST_REJECTED,
        )
        self.assertEqual(oversized_context.requested_connection_type_ids, [])

        unbounded_plain_input = module._ollama_model_input(
            ModelInferenceRequest.from_payload(
                model_request_payload(
                    ("x" * (module._OLLAMA_CONTEXTUAL_TEXT_PROMPT_MAX_UTF8_BYTES + 1),),
                    model_id="llama3.2:test",
                )
            )
        )
        self.assertGreater(
            len(unbounded_plain_input.prompt.encode("utf-8")),
            module._OLLAMA_CONTEXTUAL_TEXT_PROMPT_MAX_UTF8_BYTES,
        )

        image_artifact_count = MAX_CONTEXTUAL_ARTIFACTS - 1
        aggregate_image_bytes = MAX_CONTEXTUAL_ARTIFACT_AGGREGATE_BYTES - 1
        residue_one_image_size = aggregate_image_bytes // image_artifact_count
        residue_one_image_size -= (residue_one_image_size - 1) % 3
        image_sizes = [residue_one_image_size] * (image_artifact_count - 1)
        image_sizes.append(aggregate_image_bytes - sum(image_sizes))
        self.assertTrue(all(size % 3 == 1 for size in image_sizes[:-1]))
        self.assertEqual(image_sizes[-1] % 3, 0)
        self.assertEqual(sum(image_sizes) + 1, MAX_CONTEXTUAL_ARTIFACT_AGGREGATE_BYTES)
        worst_case_payload = {
            "model": "😀" * 255,
            "prompt": "\0" * module._OLLAMA_CONTEXTUAL_TEXT_PROMPT_MAX_UTF8_BYTES,
            "stream": False,
            "think": False,
            "images": [base64.b64encode(bytes(size)).decode("ascii") for size in image_sizes],
            "options": {
                "num_predict": 9_223_372_036_854_775_807,
                "temperature": 2,
                "top_p": 1,
            },
        }
        request_body = json.dumps(
            worst_case_payload,
            separators=(",", ":"),
        ).encode("utf-8")
        transport = load_ollama_transport_module()
        input_frame = transport._input_frame(
            urllib.request.Request(
                "http://localhost:11434/api/generate",
                data=request_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            ),
            timeout_seconds=module.OLLAMA_GENERATE_TIMEOUT_SECONDS,
            stream_response=False,
        )
        framed_payload_size = len(input_frame) - transport._HTTP_TRANSPORT_INPUT_LENGTH.size
        self.assertLessEqual(
            framed_payload_size,
            transport._HTTP_TRANSPORT_MAX_INPUT_BYTES,
        )

    def test_ollama_handler_maps_known_failures_without_generate_dispatch(
        self,
    ) -> None:
        module = load_ollama_provider_module()
        image_content = b"\x89PNG\r\n\x1a\nexact-image"
        cases = (
            (
                "missing_model",
                model_request_payload(("Hello",), model_id="llama3.2:test"),
                {"models": []},
                {"capabilities": ["completion"], "model_info": {}},
                CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE,
            ),
            (
                "missing_vision",
                {
                    "schema_version": 1,
                    "input": [
                        {"type": "text", "text": "Describe the image."},
                        {
                            "type": "artifact",
                            "artifact_id": "11111111-1111-4111-8111-111111111111",
                            "artifact_version_id": "22222222-2222-4222-8222-222222222222",
                            "content_object_id": hashlib.sha256(image_content).hexdigest(),
                            "display_name": "image.png",
                            "media_type": "image/png",
                            "size_bytes": len(image_content),
                            "encoding": "base64",
                            "data": base64.b64encode(image_content).decode("ascii"),
                        },
                    ],
                    "model": {"requested_model_id": "llama3.2:test"},
                    "metadata": {},
                },
                None,
                {"capabilities": ["completion"], "model_info": {}},
                CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE,
            ),
            (
                "invalid_metadata",
                model_request_payload(("Hello",), model_id="llama3.2:test"),
                {"unexpected": []},
                {"capabilities": ["completion"], "model_info": {}},
                CapabilityProviderFailureCode.PROVIDER_FAILED,
            ),
        )

        for name, request_payload, tags_response, show_response, expected_code in cases:
            fake_http = RecordingOllamaHTTP(
                {},
                tags_response=tags_response,
                show_response=show_response,
            )
            with (
                self.subTest(name=name),
                patch.object(
                    module.urllib.request,
                    "build_opener",
                    return_value=RecordingOllamaOpener(fake_http),
                ),
            ):
                result = module.handle_model_infer(
                    FakeModelInferRequest(request_payload),
                    FakeOllamaContext(settings={}),
                )

            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)
            self.assertFalse(any(call["url"].endswith("/generate") for call in fake_http.calls))

    def test_ollama_generate_stream_parser_relays_only_real_text_fragments(self) -> None:
        module = load_ollama_provider_module()
        context = _RecordingActivityContext()
        parser = module._OllamaGenerateStreamParser(context, expected_model_id="local")
        stream = b"".join(
            (
                b'{"model":"local","response":"Hello","done":false}\n',
                b'{"model":"local","response":" world","done":false}\n',
                b'{"model":"local","response":"","done":true,"done_reason":"stop"}\n',
            )
        )

        parser.feed(stream[:29])
        parser.feed(stream[29:81])
        parser.feed(stream[81:])

        self.assertEqual(
            parser.finish(),
            {
                "model": "local",
                "response": "Hello world",
                "done": True,
                "done_reason": "stop",
            },
        )
        self.assertEqual(
            context.activity,
            [
                ("output_text_delta", {"text": "Hello"}),
                ("output_text_delta", {"text": " world"}),
            ],
        )

    def test_ollama_generate_stream_parser_rejects_invalid_streams_before_delta(self) -> None:
        module = load_ollama_provider_module()
        cases = {
            "malformed": ((b"{not-json}\n",), "invalid event stream"),
            "oversized": (
                (b"x" * (module._OLLAMA_MAX_STREAM_LINE_BYTES + 1),),
                "invalid event stream",
            ),
            "no_terminal": ((), "no terminal response"),
            "post_terminal": (
                (
                    b'{"model":"local","response":"","done":true,"done_reason":"stop"}\n',
                    b'{"model":"local","response":"late","done":false}\n',
                ),
                "invalid event stream",
            ),
            "wrong_model": (
                (b'{"model":"other","response":"wrong","done":false}\n',),
                "response model was invalid",
            ),
            "remote_marker": (
                (
                    b'{"model":"local","remote_host":"https://remote.invalid",'
                    b'"response":"remote","done":false}\n',
                ),
                "response model was invalid",
            ),
        }

        for name, (chunks, expected) in cases.items():
            context = _RecordingActivityContext()
            parser = module._OllamaGenerateStreamParser(
                context,
                expected_model_id="local",
            )
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(module.OllamaProviderRuntimeError, expected),
            ):
                for chunk in chunks:
                    parser.feed(chunk)
                parser.finish()
            self.assertEqual(context.activity, [])

    def test_ollama_request_payload_omits_options_when_not_supplied(self) -> None:
        module = load_ollama_provider_module()
        model_request = ModelInferenceRequest.from_payload(
            model_request_payload(("Hello Ollama",), model_id="llama3.2:test")
        )

        payload = module._ollama_request_payload(model_request, settings={})

        self.assertEqual(
            payload,
            {
                "model": "llama3.2:test",
                "prompt": "Hello Ollama",
                "stream": False,
                "think": False,
            },
        )
        self.assertNotIn("options", payload)

    def test_ollama_request_payload_rejects_invalid_numeric_connection_options(
        self,
    ) -> None:
        module = load_ollama_provider_module()
        model_request = ModelInferenceRequest.from_payload(
            model_request_payload(("Hello Ollama",), model_id="llama3.2:test")
        )

        for settings in (
            {"temperature": -0.1},
            {"temperature": 2.1},
            {"temperature": math.nan},
            {"temperature": math.inf},
            {"temperature": -math.inf},
            {"top_p": 0},
            {"top_p": 1.1},
            {"top_p": math.nan},
            {"top_p": math.inf},
            {"top_p": -math.inf},
        ):
            with (
                self.subTest(settings=settings),
                self.assertRaisesRegex(
                    module.OllamaProviderRuntimeError,
                    "invalid provider option",
                ),
            ):
                module._ollama_request_payload(model_request, settings=settings)

        fake_http = FailOnOpenOllamaHTTP()
        with patch.object(
            module.urllib.request,
            "build_opener",
            return_value=fake_http,
        ):
            result = module.handle_model_infer(
                FakeModelInferRequest(model_request_payload(("Hello",), model_id="llama3.2:test")),
                FakeOllamaContext(settings={"top_p": 0}),
            )
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertEqual(fake_http.calls, 0)

    def test_ollama_base_url_normalization_accepts_loopback_api_roots(self) -> None:
        module = load_ollama_provider_module()

        self.assertIs(urllib.request.Request, module.urllib.request.Request)
        cases = {
            None: "http://localhost:11434/api",
            "http://localhost:11434": "http://localhost:11434/api",
            "http://localhost:11434/": "http://localhost:11434/api",
            "http://localhost:11434/api": "http://localhost:11434/api",
            "http://127.0.0.1:11434": "http://127.0.0.1:11434/api",
            "http://127.0.0.1:11434/": "http://127.0.0.1:11434/api",
            "http://127.0.0.1:11434/api": "http://127.0.0.1:11434/api",
            "http://[::1]:11434": "http://[::1]:11434/api",
            "http://[::1]:11434/": "http://[::1]:11434/api",
            "http://[::1]:11434/api": "http://[::1]:11434/api",
        }
        for raw_url, expected_url in cases.items():
            with self.subTest(raw_url=raw_url):
                settings = {} if raw_url is None else {"base_url": raw_url}
                self.assertEqual(module._ollama_base_url(settings), expected_url)

    def test_ollama_base_url_rejects_cloud_remote_and_ambiguous_urls(self) -> None:
        module = load_ollama_provider_module()

        rejected_urls = (
            "https://ollama.com/api",
            "https://localhost:11434/api",
            "http://ollama.com/api",
            "http://localhost/api",
            "http://127.0.0.1/api",
            "http://[::1]/api",
            "http://192.168.1.10:11434/api",
            "http://10.0.0.2:11434/api",
            "http://example.test:11434/api",
            "http://user:pass@localhost:11434/api",
            "http://localhost:11434/api/generate",
            "http://localhost:11434/api?x=1",
            "http://localhost:11434/api#fragment",
            "http://localhost:0/api",
            "http://localhost:notaport/api",
            "http://localhost:65536/api",
        )
        for raw_url in rejected_urls:
            with (
                self.subTest(raw_url=raw_url),
                self.assertRaisesRegex(
                    module.OllamaProviderRuntimeError,
                    "invalid local Ollama base URL",
                ),
            ):
                module._ollama_base_url({"base_url": raw_url})

    def test_ollama_http_uses_direct_opener_without_ambient_proxies(self) -> None:
        module = load_ollama_provider_module()
        fake_http = RecordingOllamaHTTP({"response": "direct local response"})
        captured_handlers: list[object] = []
        original_build_opener = urllib.request.build_opener
        original_urlopen = urllib.request.urlopen

        def build_direct_opener(*handlers):
            captured_handlers.extend(handlers)
            return RecordingOllamaOpener(fake_http)

        def reject_ambient_urlopen(*args, **kwargs):
            raise AssertionError("Ollama must not use the process-global URL opener")

        urllib.request.build_opener = build_direct_opener
        urllib.request.urlopen = reject_ambient_urlopen
        try:
            response = module._post_ollama_json(
                url="http://127.0.0.1:11434/api/generate",
                payload={"prompt": "local only"},
                timeout=30,
            )
        finally:
            urllib.request.build_opener = original_build_opener
            urllib.request.urlopen = original_urlopen

        self.assertEqual(response, {"response": "direct local response"})
        self.assertEqual(len(captured_handlers), 2)
        proxy_handler = next(
            handler for handler in captured_handlers if type(handler) is urllib.request.ProxyHandler
        )
        self.assertIsInstance(proxy_handler, urllib.request.ProxyHandler)
        self.assertEqual(proxy_handler.proxies, {})
        self.assertEqual(
            len(
                [
                    handler
                    for handler in captured_handlers
                    if isinstance(handler, module._RejectOllamaRedirects)
                ]
            ),
            1,
        )
        self.assertEqual(len(fake_http.calls), 1)

    def test_ollama_http_bypasses_ambient_proxy_end_to_end(self) -> None:
        module = load_ollama_provider_module()
        with (
            running_json_server({"response": "proxied response"}) as proxy,
            running_json_server({"response": "direct response"}) as target,
            patch.dict(
                os.environ,
                {
                    "HTTP_PROXY": proxy.url,
                    "http_proxy": proxy.url,
                    "HTTPS_PROXY": proxy.url,
                    "https_proxy": proxy.url,
                    "ALL_PROXY": proxy.url,
                    "all_proxy": proxy.url,
                    "NO_PROXY": "",
                    "no_proxy": "",
                },
            ),
        ):
            negative_body = b'{"prompt":"negative control"}'
            negative_request = urllib.request.Request(
                f"{target.url}/api/generate",
                data=negative_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.build_opener().open(negative_request, timeout=5) as response:
                response.read()

            self.assertEqual(proxy.request_bodies, [negative_body])
            self.assertEqual(target.request_bodies, [])
            proxy.request_bodies.clear()

            result = module._post_ollama_json(
                url=f"{target.url}/api/generate",
                payload={"prompt": "local only"},
                timeout=5,
            )

        self.assertEqual(result, {"response": "direct response"})
        self.assertEqual(proxy.request_bodies, [])
        self.assertEqual(
            target.request_bodies,
            [b'{"prompt":"local only"}'],
        )

    def test_ollama_response_body_limit_is_independent_of_content_length(self) -> None:
        module = load_ollama_provider_module()
        exact = SizedOllamaHTTPResponse(b"x" * 8, headers={"Content-Length": "8"})
        absent_length = SizedOllamaHTTPResponse(b"x" * 8, headers={})
        oversized = SizedOllamaHTTPResponse(b"x" * 9, headers={"Content-Length": "1"})
        chunked_oversized = SizedOllamaHTTPResponse(
            b"x" * 9,
            headers={"Transfer-Encoding": "chunked"},
        )

        self.assertEqual(module._read_ollama_response_body(exact, max_bytes=8), b"x" * 8)
        self.assertEqual(module._read_ollama_response_body(absent_length, max_bytes=8), b"x" * 8)
        for response in (oversized, chunked_oversized):
            with self.assertRaisesRegex(
                module.OllamaProviderRuntimeError,
                "provider response exceeded size limit",
            ):
                module._read_ollama_response_body(response, max_bytes=8)

        self.assertEqual(exact.read_amounts, [9])
        self.assertEqual(absent_length.read_amounts, [9])
        self.assertEqual(oversized.read_amounts, [9])
        self.assertEqual(chunked_oversized.read_amounts, [9])

    def test_ollama_post_closes_normal_oversized_and_http_error_responses(self) -> None:
        module = load_ollama_provider_module()
        normal = ClosableOllamaHTTPResponse(b"{}")
        oversized = ClosableOllamaHTTPResponse(b"x" * 9)
        http_errors = [TrackingOllamaHTTPError() for _ in range(3)]
        original_build_opener = urllib.request.build_opener
        original_limit = module.OLLAMA_MAX_RESPONSE_BYTES
        try:
            module.OLLAMA_MAX_RESPONSE_BYTES = 8
            urllib.request.build_opener = lambda *handlers: StaticOllamaOpener(normal)
            self.assertEqual(
                module._post_ollama_json(
                    url="http://127.0.0.1:11434/api/generate",
                    payload={"prompt": "local only"},
                    timeout=30,
                ),
                {},
            )

            urllib.request.build_opener = lambda *handlers: StaticOllamaOpener(oversized)
            with self.assertRaisesRegex(
                module.OllamaProviderRuntimeError,
                "provider response exceeded size limit",
            ):
                module._post_ollama_json(
                    url="http://127.0.0.1:11434/api/generate",
                    payload={"prompt": "local only"},
                    timeout=30,
                )

            for http_error in http_errors:
                urllib.request.build_opener = lambda *handlers, error=http_error: (
                    RaisingOllamaOpener(error)
                )
                with self.assertRaisesRegex(
                    module.OllamaProviderRuntimeError,
                    "provider HTTP failure",
                ):
                    module._post_ollama_json(
                        url="http://127.0.0.1:11434/api/generate",
                        payload={"prompt": "local only"},
                        timeout=30,
                    )
        finally:
            module.OLLAMA_MAX_RESPONSE_BYTES = original_limit
            urllib.request.build_opener = original_build_opener

        self.assertTrue(normal.closed)
        self.assertTrue(oversized.closed)
        self.assertTrue(all(http_error.was_closed for http_error in http_errors))

    def test_ollama_timeout_is_bounded_sanitized_and_not_retried(self) -> None:
        module = load_ollama_provider_module()
        sentinel = "private provider timeout detail"
        attempts: list[tuple[str, int]] = []

        class TimeoutOpener:
            def open(self, request, *, timeout: int):
                attempts.append((request.full_url, timeout))
                raise TimeoutError(sentinel)

        with (
            patch.object(
                module.urllib.request,
                "build_opener",
                return_value=TimeoutOpener(),
            ),
            self.assertRaisesRegex(
                module.OllamaProviderRuntimeError,
                "^provider timeout$",
            ) as raised,
        ):
            module._post_ollama_json(
                url="http://127.0.0.1:11434/api/generate",
                payload={"prompt": "local only"},
                timeout=module.OLLAMA_GENERATE_TIMEOUT_SECONDS,
            )

        self.assertEqual(
            attempts,
            [
                (
                    "http://127.0.0.1:11434/api/generate",
                    module.OLLAMA_GENERATE_TIMEOUT_SECONDS,
                )
            ],
        )
        self.assertNotIn(sentinel, str(raised.exception))

    def test_ollama_redirect_handler_fails_closed_and_closes_response(self) -> None:
        module = load_ollama_provider_module()
        response = RedirectResponse()

        with self.assertRaisesRegex(
            module.OllamaProviderRuntimeError,
            "provider HTTP failure",
        ):
            module._RejectOllamaRedirects().redirect_request(
                None,
                response,
                302,
                "Found",
                {},
                "https://attacker.invalid/collect",
            )

        self.assertTrue(response.closed)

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


if __name__ == "__main__":
    unittest.main()
