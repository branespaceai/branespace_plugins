from __future__ import annotations

import json
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from tests.provider.support import (
    DIGEST_A,
    DIGEST_B,
    OLLAMA_PLUGIN_ID,
    OLLAMA_PROVIDER_ID,
    FakeModelInferRequest,
    FakeOllamaContext,
    RecordingOllamaHTTP,
    RecordingOllamaOpener,
    SequencedTagsOllamaHTTP,
    load_ollama_provider_module,
    model_request_payload,
    show_model,
    tag_model,
)


class OllamaProviderRuntimeTests(unittest.TestCase):
    def test_native_preparation_distinguishes_architecture_and_pinned_allocation(self):
        import ollama_provider.protocol
        import ollama_provider.runtime

        details = {
            "model_info": {"general.architecture": "test", "test.context_length": 131072},
            "template": "model template",
        }
        request = FakeModelInferRequest(model_request_payload(("héllo",), model_id="custom:test"))
        for settings, requested, expected in (
            ({}, None, 8192),
            ({}, 16000, 16000),
            ({"num_ctx": 4096}, 16000, 4096),
        ):
            ctx = FakeOllamaContext(settings=settings)
            ctx.requested_model_context_tokens = requested
            with (
                self.subTest(settings=settings, requested=requested),
                patch.object(
                    ollama_provider.runtime,
                    "_require_current_ollama_local_model",
                    return_value=(DIGEST_A, details),
                ),
                patch.object(
                    ollama_provider.runtime,
                    "_get_ollama_json",
                    return_value={
                        "models": [
                            {"name": "custom:test", "digest": DIGEST_A, "context_length": 8192}
                        ]
                    },
                ),
            ):
                prepared = ollama_provider.protocol.prepare_model_request(request, ctx)
            self.assertEqual(prepared.facts.context_window_tokens, 131072)
            self.assertEqual(prepared.facts.runtime_context_tokens, expected)
            self.assertEqual(prepared.facts.model_revision, DIGEST_A)
            self.assertEqual(prepared.native_request["options"]["num_ctx"], expected)
            self.assertEqual(prepared.measurement.kind.value, "estimated")
            prepared.require_core_request(request.payload)

    def test_prepared_revision_change_prevents_all_inference_dispatch(self):
        import ollama_provider.protocol
        import ollama_provider.runtime
        from branespace.app.services.governance.connection_context.native_model import (
            NativeModelRequestCustody,
        )
        from tests.provider.test_function_tools import request_payload as tools_payload
        from tests.provider.test_structured_outputs import request_payload as structured_payload

        details = {
            "capabilities": ["completion", "tools"],
            "model_info": {"general.architecture": "test", "test.context_length": 8192},
            "template": "model template",
        }
        for payload in (
            model_request_payload(("fixture",), model_id="custom:test"),
            structured_payload(),
            tools_payload(),
        ):
            with self.subTest(schema=payload.get("schema_id")):
                request = FakeModelInferRequest(payload)
                ctx = FakeOllamaContext(settings={"num_ctx": 8192})
                with (
                    patch.object(
                        ollama_provider.runtime,
                        "_require_current_ollama_local_model",
                        return_value=(DIGEST_A, details),
                    ),
                    patch.object(
                        ollama_provider.runtime, "_get_ollama_json", return_value={"models": []}
                    ),
                ):
                    prepared = ollama_provider.protocol.prepare_model_request(request, ctx)
                custody = NativeModelRequestCustody(prepared)
                ctx.model_request_prepared = True
                ctx.consume_prepared_model_request = custody.consume
                with (
                    patch.object(
                        ollama_provider.runtime,
                        "_require_current_ollama_local_model",
                        return_value=(DIGEST_B, details),
                    ),
                    patch.object(ollama_provider.runtime, "_post_ollama_json") as plain,
                    patch.object(
                        ollama_provider.runtime, "_run_ollama_http_transport_process"
                    ) as chat,
                ):
                    result = ollama_provider.runtime.handle_model_infer(request, ctx)
                self.assertIsInstance(result, CapabilityProviderFailure)
                plain.assert_not_called()
                chat.assert_not_called()
                self.assertFalse(custody.consumed)

    def test_ollama_handler_rejects_remote_model_before_disclosing_prompt(self) -> None:
        module = load_ollama_provider_module()
        prompt_sentinel = "prompt must not reach a remote Ollama model"
        remote_sentinel = "https://remote.private.example/models/llama"
        show_response = {
            "capabilities": ["completion"],
            "model_info": {},
            "remote_host": remote_sentinel,
        }
        fake_http = RecordingOllamaHTTP(
            {
                "response": "must not be returned",
                "done": True,
                "done_reason": "stop",
            },
            show_response=show_response,
        )

        with patch(
            "urllib.request.build_opener",
            return_value=RecordingOllamaOpener(fake_http),
        ):
            result = module.handle_model_infer(
                FakeModelInferRequest(
                    model_request_payload(
                        (prompt_sentinel,),
                        model_id="llama3.2:test",
                    )
                ),
                FakeOllamaContext(settings={}),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertNotIn(remote_sentinel, repr(result))
        self.assertEqual(
            [call["method"] for call in fake_http.calls],
            ["GET", "POST"],
        )
        self.assertNotIn(prompt_sentinel, json.dumps(fake_http.calls, sort_keys=True))

    def test_ollama_handler_rejects_explicit_cloud_model_before_disclosing_prompt(
        self,
    ) -> None:
        module = load_ollama_provider_module()
        model_id = "gpt-oss:120b-cloud"
        prompt_sentinel = "explicit cloud prompt must remain local"
        fake_http = RecordingOllamaHTTP(
            {
                "model": model_id,
                "response": "must not be returned",
                "done": True,
                "done_reason": "stop",
            },
            tags_response={
                "models": [
                    {
                        "name": model_id,
                        "model": model_id,
                        "digest": "a" * 64,
                    }
                ]
            },
        )

        with patch(
            "urllib.request.build_opener",
            return_value=RecordingOllamaOpener(fake_http),
        ):
            result = module.handle_model_infer(
                FakeModelInferRequest(
                    model_request_payload(
                        (prompt_sentinel,),
                        model_id=model_id,
                    )
                ),
                FakeOllamaContext(settings={}),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(
            result.code,
            CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE,
        )
        self.assertEqual([call["method"] for call in fake_http.calls], ["GET"])
        self.assertNotIn(prompt_sentinel, json.dumps(fake_http.calls, sort_keys=True))

    def test_ollama_handler_rejects_digest_drift_before_disclosing_prompt(self) -> None:
        module = load_ollama_provider_module()
        prompt_sentinel = "digest drift prompt must remain undisclosed"
        model_id = "llama3.2:test"
        http = SequencedTagsOllamaHTTP(
            tag_responses=(
                {"models": [tag_model(model_id, DIGEST_A)]},
                {"models": [tag_model(model_id, DIGEST_B)]},
            ),
            show_responses={model_id: show_model(capabilities=["completion"])},
        )

        with patch("urllib.request.build_opener", return_value=http):
            result = module.handle_model_infer(
                FakeModelInferRequest(model_request_payload((prompt_sentinel,), model_id=model_id)),
                FakeOllamaContext(settings={}),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(
            result.code,
            CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE,
        )
        self.assertEqual(
            [(call["method"], call["url"].rsplit("/", 1)[-1]) for call in http.calls],
            [("GET", "tags"), ("POST", "show"), ("GET", "tags")],
        )
        self.assertNotIn(prompt_sentinel, json.dumps(http.calls, sort_keys=True))

    def test_ollama_handler_rejects_wrong_or_remote_generate_response(self) -> None:
        module = load_ollama_provider_module()
        prompt_sentinel = "local prompt response-validation sentinel"
        remote_sentinel = "https://remote.private.example/models/llama"
        cases = {
            "wrong_model": {
                "model": "other-model:latest",
                "response": "wrong model response",
                "done": True,
                "done_reason": "stop",
            },
            "remote_marker": {
                "model": "llama3.2:test",
                "remote_host": remote_sentinel,
                "response": "remote response",
                "done": True,
                "done_reason": "stop",
            },
        }

        for name, provider_response in cases.items():
            fake_http = RecordingOllamaHTTP(provider_response)
            with (
                self.subTest(name=name),
                patch(
                    "urllib.request.build_opener",
                    return_value=RecordingOllamaOpener(fake_http),
                ),
                self.assertRaises(module.OllamaProviderRuntimeError) as raised,
            ):
                module.handle_model_infer(
                    FakeModelInferRequest(
                        model_request_payload(
                            (prompt_sentinel,),
                            model_id="llama3.2:test",
                        )
                    ),
                    FakeOllamaContext(settings={}),
                )

            self.assertEqual(str(raised.exception), "provider response model was invalid")
            self.assertNotIn(prompt_sentinel, str(raised.exception))
            self.assertNotIn(remote_sentinel, str(raised.exception))
            self.assertEqual(
                [call["method"] for call in fake_http.calls],
                ["GET", "POST", "GET", "POST"],
            )

    def test_ollama_handler_invalid_json_failure_is_sanitized(self) -> None:
        module = load_ollama_provider_module()
        fake_http = RecordingOllamaHTTP(b"{not json")
        original_build_opener = urllib.request.build_opener
        urllib.request.build_opener = lambda *handlers: RecordingOllamaOpener(fake_http)
        prompt_text = "do not leak this prompt"
        try:
            with self.assertRaisesRegex(
                module.OllamaProviderRuntimeError,
                "provider returned invalid JSON",
            ) as raised:
                module.handle_model_infer(
                    FakeModelInferRequest(
                        model_request_payload(
                            (prompt_text,),
                            model_id="llama3.2:test",
                        )
                    ),
                    FakeOllamaContext(settings={}),
                )
        finally:
            urllib.request.build_opener = original_build_opener

        self.assertNotIn(prompt_text, str(raised.exception))

        for activity_available, post_name in (
            (False, "_post_ollama_json"),
            (True, "_post_ollama_streaming_json"),
        ):
            context = FakeOllamaContext(settings={})
            context.activity_available = activity_available
            with (
                self.subTest(activity_available=activity_available),
                patch.object(
                    module, "_require_current_ollama_local_model", return_value=(DIGEST_A, {})
                ),
                patch.object(
                    module,
                    post_name,
                    side_effect=module.OllamaProviderRuntimeError("provider timeout"),
                ) as post_generate,
                self.assertRaisesRegex(
                    module.OllamaProviderRuntimeError,
                    "^provider timeout$",
                ),
            ):
                module.handle_model_infer(
                    FakeModelInferRequest(
                        model_request_payload(
                            (prompt_text,),
                            model_id="llama3.2:test",
                        )
                    ),
                    context,
                )
            self.assertTrue(post_generate.call_args.kwargs["url"].endswith("/generate"))

    def test_ollama_response_mapping_returns_model_infer_response(self) -> None:
        module = load_ollama_provider_module()
        model_id = "llama3.2:test"
        request = FakeModelInferRequest(
            model_request_payload(("Reply briefly.",), model_id=model_id, max_output_tokens=2)
        )
        for native_reason, expected in (
            ("stop", "complete"),
            ("length", "max_output_tokens"),
            ("unload", "provider_stopped"),
            ("unknown", "provider_stopped"),
        ):
            http = RecordingOllamaHTTP(
                {
                    "model": model_id,
                    "response": "local answer",
                    "done": True,
                    "done_reason": native_reason,
                }
            )
            with (
                self.subTest(native_reason=native_reason),
                patch.object(
                    urllib.request, "build_opener", return_value=RecordingOllamaOpener(http)
                ),
            ):
                payload = module.handle_model_infer(request, FakeOllamaContext(settings={}))
                sent = [call["body"] for call in http.calls if call["url"].endswith("/generate")]
                self.assertEqual([body["options"]["num_predict"] for body in sent], [2])
                self.assertEqual(
                    payload,
                    {
                        "schema_version": 1,
                        "output": [{"type": "text", "text": "local answer"}],
                        "stop_reason": expected,
                        "usage": {},
                        "provider_trace": {
                            "provider_id": OLLAMA_PROVIDER_ID,
                            "provider_plugin_id": OLLAMA_PLUGIN_ID,
                            "request_schema": "model.infer.request.v1",
                            "response_schema": "model.infer.response.v1",
                        },
                    },
                )

    def test_ollama_response_mapping_requires_terminal_done_and_exact_reason(self) -> None:
        module = load_ollama_provider_module()

        provider_stopped = module._model_response_from_ollama_response(
            {
                "model": "llama3.2:test",
                "response": "provider stopped response",
                "done": True,
                "done_reason": "unload",
            },
            expected_model_id="llama3.2:test",
        )
        self.assertEqual(provider_stopped["stop_reason"], "provider_stopped")

        for response in (
            {"model": "llama3.2:test", "response": "partial"},
            {
                "model": "llama3.2:test",
                "response": "partial",
                "done": False,
                "done_reason": "stop",
            },
            {
                "model": "llama3.2:test",
                "response": "partial",
                "done": 1,
                "done_reason": "stop",
            },
        ):
            with (
                self.subTest(response=response),
                self.assertRaisesRegex(
                    module.OllamaProviderRuntimeError,
                    "provider response was not terminal",
                ),
            ):
                module._model_response_from_ollama_response(
                    response,
                    expected_model_id="llama3.2:test",
                )

        for done_reason in (None, "", " stop", "stop ", 3):
            with (
                self.subTest(done_reason=done_reason),
                self.assertRaisesRegex(
                    module.OllamaProviderRuntimeError,
                    "provider response stop reason was invalid",
                ),
            ):
                module._model_response_from_ollama_response(
                    {
                        "model": "llama3.2:test",
                        "response": "terminal",
                        "done": True,
                        "done_reason": done_reason,
                    },
                    expected_model_id="llama3.2:test",
                )

    def test_ollama_response_mapping_rejects_missing_or_empty_text(self) -> None:
        module = load_ollama_provider_module()

        for response in (
            {"model": "llama3.2:test", "done": True, "done_reason": "stop"},
            {
                "model": "llama3.2:test",
                "response": "",
                "done": True,
                "done_reason": "stop",
            },
            {
                "model": "llama3.2:test",
                "response": 3,
                "done": True,
                "done_reason": "stop",
            },
        ):
            with (
                self.subTest(response=response),
                self.assertRaisesRegex(
                    module.OllamaProviderRuntimeError,
                    "provider response contained no output text",
                ),
            ):
                module._model_response_from_ollama_response(
                    response,
                    expected_model_id="llama3.2:test",
                )


if __name__ == "__main__":
    unittest.main()
