from __future__ import annotations

import base64
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.tools.image_generate_v2 import (
    IMAGE_GENERATE_MAX_BASE64_CHUNK_CHARACTERS,
    IMAGE_GENERATE_MAX_CONTENT_BYTES,
    IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES,
    IMAGE_GENERATE_MAX_CONTENT_CHUNKS,
    ImageGenerationRequest,
    ImageGenerationResponse,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from native_tools.fixtures import (
    image_provider_response,
    image_request,
    webp_content,
    webp_content_of_size,
)
from openai_contract_fixtures import (
    NON_SECRET_TEST_VALUE,
    OPENAI_CONNECTION_TYPE_ID,
    OPENAI_IMAGE_GENERATION_PROVIDER_ID,
    OPENAI_PLUGIN_ID,
    ProviderOperationContext,
    RecordingTransport,
    stream_event,
)

import openai_provider
import openai_responses_tools


class OpenAIImageGenerationTests(unittest.TestCase):
    def test_handler_streams_one_webp_call_and_returns_terminal_contract(self) -> None:
        terminal = image_provider_response()
        transport = RecordingTransport(
            chunks=(
                stream_event(
                    {
                        "type": "response.image_generation_call.in_progress",
                        "item_id": "ig_test",
                        "output_index": 0,
                    }
                ),
                stream_event(
                    {
                        "type": "response.image_generation_call.generating",
                        "item_id": "ig_test",
                        "output_index": 0,
                    }
                ),
                stream_event(
                    {
                        "type": "response.output_text.delta",
                        "delta": "must not enter native-tool activity",
                    }
                ),
                stream_event({"type": "response.completed", "response": terminal}),
            )
        )
        context = ProviderOperationContext(settings={"organization_id": "org_tools"})

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            new=transport,
        ):
            payload = openai_provider.handle_image_generate(
                SimpleNamespace(payload=image_request()),
                context,
            )

        response = ImageGenerationResponse.from_payload(payload)
        self.assertEqual(response.content, webp_content())
        self.assertEqual(response.display_name, "portrait.webp")
        self.assertEqual(response.media_type, "image/webp")
        self.assertEqual(
            response.payload["provider_trace"],
            {
                "provider_id": OPENAI_IMAGE_GENERATION_PROVIDER_ID,
                "provider_plugin_id": OPENAI_PLUGIN_ID,
                "request_schema": "image.generate.request.v2",
                "response_schema": "image.generate.response.v2",
            },
        )
        self.assertEqual(context.default_connection_requests, [OPENAI_CONNECTION_TYPE_ID])
        self.assertEqual(context.activity, [])
        self.assertEqual(len(transport.calls), 1)
        call = transport.calls[0]
        self.assertEqual(call["url"], "https://api.openai.com/v1/responses")
        self.assertEqual(call["timeout"], 300)
        self.assertEqual(call["headers"]["openai-organization"], "org_tools")
        self.assertEqual(
            call["body"],
            {
                "model": "gpt-5.6-terra",
                "input": "Create a quiet retro-computing portrait.",
                "instructions": "Use the image generation tool once to create one image from the description.",
                "store": False,
                "tools": [
                    {
                        "type": "image_generation",
                        "action": "generate",
                        "output_format": "webp",
                        "output_compression": 75,
                        "size": "1024x1024",
                    }
                ],
                "tool_choice": {"type": "image_generation"},
                "max_tool_calls": 1,
                "parallel_tool_calls": False,
                "stream": True,
            },
        )
        self.assertNotIn("partial_images", call["body"]["tools"][0])
        self.assertEqual(
            call["max_response_bytes"],
            openai_provider._OPENAI_IMAGE_MAX_STREAM_TOTAL_BYTES,
        )

    def test_image_stream_accepts_realistic_duplicate_maximum_image_events(self) -> None:
        maximum_content = webp_content_of_size(IMAGE_GENERATE_MAX_CONTENT_BYTES)
        conflicting_output_item_content = b"RIFF\x00\x00\x00\x00WEBP" + b"y" * (
            IMAGE_GENERATE_MAX_CONTENT_BYTES - 12
        )
        terminal = image_provider_response(maximum_content)
        output_item_event = stream_event(
            {
                "type": "response.output_item.done",
                "output_index": 0,
                "item": image_provider_response(conflicting_output_item_content)["output"][0],
            }
        )
        completed_event = stream_event({"type": "response.completed", "response": terminal})
        self.assertGreater(
            len(output_item_event) + len(completed_event),
            openai_provider.OPENAI_DEFAULT_MAX_RESPONSE_BYTES,
        )
        self.assertLessEqual(
            len(output_item_event) + len(completed_event),
            openai_provider._OPENAI_IMAGE_MAX_STREAM_TOTAL_BYTES,
        )
        for encoded_event in (output_item_event, completed_event):
            self.assertGreater(len(encoded_event), openai_provider._OPENAI_MAX_STREAM_EVENT_BYTES)
            self.assertLessEqual(
                len(encoded_event),
                openai_provider._OPENAI_IMAGE_MAX_STREAM_EVENT_BYTES,
            )
        transport = RecordingTransport(chunks=(output_item_event, completed_event))

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            new=transport,
        ):
            payload = openai_provider.handle_image_generate(
                SimpleNamespace(payload=image_request()),
                ProviderOperationContext(),
            )

        response = ImageGenerationResponse.from_payload(payload)
        self.assertEqual(response.content, maximum_content)
        chunks = response.payload["image"]["data_base64_chunks"]
        self.assertEqual(len(chunks), IMAGE_GENERATE_MAX_CONTENT_CHUNKS)
        for chunk in chunks:
            decoded = base64.b64decode(chunk, validate=True)
            self.assertLessEqual(len(decoded), IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES)
            self.assertLessEqual(len(chunk), IMAGE_GENERATE_MAX_BASE64_CHUNK_CHARACTERS)
            self.assertEqual(base64.b64encode(decoded).decode("ascii"), chunk)
        self.assertTrue(chunks[-1].endswith("="))
        self.assertEqual(
            transport.calls[0]["max_response_bytes"],
            openai_provider._OPENAI_IMAGE_MAX_STREAM_TOTAL_BYTES,
        )

    def test_image_parser_accepts_exact_16_mib_event_and_rejects_one_byte_more(
        self,
    ) -> None:
        terminal_json = (
            b'data: {"type":"response.completed","response":{"status":"completed","output":[]}}'
        )
        padding = b" " * (openai_provider._OPENAI_IMAGE_MAX_STREAM_EVENT_BYTES - len(terminal_json))
        exact_event = terminal_json + padding
        parser = openai_provider._OpenAIResponsesStreamParser(
            ProviderOperationContext(),
            max_event_bytes=openai_provider._OPENAI_IMAGE_MAX_STREAM_EVENT_BYTES,
        )
        parser.feed(exact_event + b"\n\n")
        self.assertEqual(parser.finish(), {"status": "completed", "output": []})

        oversized = openai_provider._OpenAIResponsesStreamParser(
            ProviderOperationContext(),
            max_event_bytes=openai_provider._OPENAI_IMAGE_MAX_STREAM_EVENT_BYTES,
        )
        with self.assertRaises(openai_provider.OpenAIProviderRuntimeError):
            oversized.feed(exact_event + b" " + b"\n\n")

    def test_image_parser_accepts_split_delimiters_at_exact_event_limit(self) -> None:
        terminal_json = (
            b'data: {"type":"response.completed","response":{"status":"completed","output":[]}}'
        )
        event_limit = len(terminal_json)
        for delimiter in (b"\n\n", b"\r\n\r\n"):
            for split_at in range(1, len(delimiter)):
                parser = openai_provider._OpenAIResponsesStreamParser(
                    ProviderOperationContext(),
                    max_event_bytes=event_limit,
                )
                with self.subTest(delimiter=delimiter, split_at=split_at):
                    parser.feed(terminal_json + delimiter[:split_at])
                    parser.feed(delimiter[split_at:])
                    self.assertEqual(
                        parser.finish(),
                        {"status": "completed", "output": []},
                    )

    def test_requested_extension_selects_exact_provider_output_format(self) -> None:
        cases = {
            "image.png": {
                "type": "image_generation",
                "action": "generate",
                "output_format": "png",
                "size": "1024x1024",
            },
            "image.jpg": {
                "type": "image_generation",
                "action": "generate",
                "output_format": "jpeg",
                "output_compression": 75,
                "size": "1024x1024",
            },
            "image.jpeg": {
                "type": "image_generation",
                "action": "generate",
                "output_format": "jpeg",
                "output_compression": 75,
                "size": "1024x1024",
            },
            "image.webp": {
                "type": "image_generation",
                "action": "generate",
                "output_format": "webp",
                "output_compression": 75,
                "size": "1024x1024",
            },
        }
        for display_name, expected_tool in cases.items():
            with self.subTest(display_name=display_name):
                request = ImageGenerationRequest.from_payload(
                    image_request(display_name=display_name)
                )
                payload = openai_responses_tools.image_generation_request_payload(request)
                self.assertEqual(payload["tools"], [expected_tool])
        for display_name in ("image", "image.svg"):
            with (
                self.subTest(display_name=display_name),
                self.assertRaises(openai_responses_tools.OpenAINativeToolTranslationError),
            ):
                openai_responses_tools.parse_image_generation_request(
                    image_request(display_name=display_name)
                )

    def test_image_response_validation_fails_closed(self) -> None:
        request = ImageGenerationRequest.from_payload(image_request())
        oversized = webp_content_of_size(IMAGE_GENERATE_MAX_CONTENT_BYTES + 1)
        cases = {
            "invalid_base64": {
                "status": "completed",
                "output": [
                    {
                        "type": "image_generation_call",
                        "status": "completed",
                        "result": "not base64!",
                    }
                ],
            },
            "wrong_signature": image_provider_response(b"not a webp"),
            "oversized": image_provider_response(oversized),
            "no_calls": {"status": "completed", "output": []},
            "duplicate_calls": {
                "status": "completed",
                "output": [
                    *image_provider_response()["output"],
                    *image_provider_response()["output"],
                ],
            },
            "incomplete": {"status": "incomplete", "output": []},
        }
        for name, provider_response in cases.items():
            with (
                self.subTest(name=name),
                self.assertRaises(openai_responses_tools.OpenAINativeToolTranslationError),
            ):
                openai_responses_tools.image_generation_response_payload(
                    provider_response,
                    request=request,
                )

    def test_only_one_completed_image_with_distinct_empty_failed_calls_is_usable(self):
        image = dict(image_provider_response()["output"][0], id="ig_image")
        failed = dict(image, id="ig_other", status="failed", result=None)
        request = ImageGenerationRequest.from_payload(image_request())

        def translate(*calls):
            return openai_responses_tools.image_generation_response_payload(
                {"status": "completed", "output": list(calls)}, request=request
            )

        for calls in ((image, failed), (failed, image)):
            self.assertEqual(translate(*calls), translate(image))
        for other in (
            image,
            dict(image, id="ig_2"),
            dict(failed, id=image["id"]),
            dict(failed, id=None),
            dict(failed, id=image["id"] + " "),
            dict(failed, id="a" * 257),
            dict(failed, refusal="private"),
            {"type": "message", "error": {"message": "private"}},
            {"type": "refusal"},
            dict(failed, result=image["result"]),
            dict(failed, result=""),
            dict(failed, status="generating"),
            dict(failed, error={"code": "moderation_blocked"}),
            dict(failed, status="unexpected"),
            {"type": "message", "content": [{"type": "refusal"}]},
            {k: v for k, v in failed.items() if k != "result"},
        ):
            with self.assertRaises(openai_responses_tools.OpenAINativeToolTranslationError):
                translate(image, other)

    def test_image_failures_are_sanitized_and_content_free(self) -> None:
        def fail_transport(*args, **kwargs):
            del args, kwargs
            raise openai_provider.OpenAIHttpTransportError("rate_or_quota_limited")

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            side_effect=fail_transport,
        ):
            result = openai_provider.handle_image_generate(
                SimpleNamespace(payload=image_request(prompt="private image prompt marker")),
                ProviderOperationContext(),
            )
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.RATE_OR_QUOTA_LIMITED)
        self.assertNotIn("private image prompt marker", repr(result))
        self.assertNotIn(NON_SECRET_TEST_VALUE, repr(result))

    def test_image_diagnostics_are_closed_and_never_resubmit(self):
        failed = stream_event({"type": "response.failed", "response": {"error": "private text"}})
        incomplete = stream_event(
            {"type": "response.incomplete", "response": {"status": "incomplete"}}
        )

        def response(*items):
            return stream_event(
                {
                    "type": "response.completed",
                    "response": {"status": "completed", "output": list(items)},
                }
            )

        call = {"type": "image_generation_call", "status": "failed", "result": None}
        error = {"code": "moderation_blocked", "message": "private text"}
        refusal = {"type": "message", "content": [{"type": "refusal", "refusal": "private text"}]}
        bad = stream_event(
            {"type": "response.completed", "response": image_provider_response(b"private")}
        )
        good = dict(image_provider_response()["output"][0], id="ig_image")
        duplicate = response(good, dict(call, id="ig_other")).replace(
            b'"result": null', b'"result": "private", "result": null'
        )
        self.assertIn(b"private", duplicate)
        for chunk, reason in (
            (duplicate, "stream reason=invalid_stream"),
            (failed, "stream reason=provider_reported_failure"),
            (incomplete, "translation reason=response_not_completed"),
            (response(), "translation reason=missing_image_call"),
            (response(refusal), "translation reason=image_refused"),
            (response(call), "translation reason=image_call_failed"),
            (response(dict(call, error=error)), "translation reason=image_moderated"),
            (
                response(dict(call, error={"code": "private"})),
                "translation reason=image_call_error",
            ),
            (
                response(dict(call, status="in_progress")),
                "translation reason=image_call_unfinished",
            ),
            (response(dict(call, status="private")), "translation reason=image_status_invalid"),
            (response(dict(call, status="completed")), "translation reason=missing_image_result"),
            (
                response(dict(call, status="completed"), dict(call, status="completed")),
                "translation reason=multiple_images",
            ),
            (bad, "translation reason=invalid_image"),
            (b"data: {private}\n\n", "stream reason=invalid_stream"),
            (b"", "stream reason=missing_terminal_response"),
        ):

            def send(*args, on_chunk, data=chunk, **kwargs):
                try:
                    if data:
                        on_chunk(data)
                except Exception as error:
                    raise openai_provider.OpenAIHttpTransportError("provider_failed") from error

            with (
                self.subTest(reason=reason),
                patch.object(
                    openai_provider, "_run_openai_http_transport_process", side_effect=send
                ) as transport,
                self.assertLogs("openai_responses_tools", "WARNING") as logs,
            ):
                result = openai_provider.handle_image_generate(
                    SimpleNamespace(
                        payload=image_request(prompt="private prompt"), invocation_id="private"
                    ),
                    ProviderOperationContext(),
                )
            transport.assert_called_once()
            self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
            self.assertEqual(
                [r.getMessage() for r in logs.records],
                ["openai_image_generation_failure invocation=unavailable stage=" + reason],
            )
