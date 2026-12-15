from __future__ import annotations

import base64
import json
import unittest
from collections.abc import Mapping
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.models.infer_contextual_v1 import (
    MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID,
    ContextualModelInferenceRequest,
)
from branespace.plugin_api.contracts.models.infer_v1 import (
    MODEL_INFER_REQUEST_SCHEMA_ID,
    ModelInferenceResponse,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from openai_contract_fixtures import (
    NON_SECRET_TEST_VALUE,
    OPENAI_CONNECTION_TYPE_ID,
    OPENAI_INFERENCE_PROVIDER_ID,
    OPENAI_PLUGIN_ID,
    ProviderOperationContext,
    RecordingActivityContext,
    RecordingTransport,
    contextual_request,
    model_request,
    stream_event,
)

import openai_provider


def completed_response(text: str = "OpenAI translated response.") -> dict[str, object]:
    return {
        "id": "resp_test",
        "status": "completed",
        "output": [
            {
                "type": "message",
                "role": "assistant",
                "content": [
                    {
                        "type": "output_text",
                        "text": text,
                        "annotations": [],
                    }
                ],
            }
        ],
    }


class OpenAIResponsesStreamParserTests(unittest.TestCase):
    def test_relays_only_text_deltas_and_returns_completed_terminal_response(self) -> None:
        context = RecordingActivityContext()
        parser = openai_provider._OpenAIResponsesStreamParser(context)
        terminal = completed_response("Hello world")
        stream = b"".join(
            (
                b'data: {"type":"response.output_text.delta","delta":"Hello"}\n\n',
                b'data: {"type":"response.output_text.delta","delta":" "}\n\n',
                b'data: {"type":"response.output_text.delta","delta":"world"}\n\n',
                stream_event({"type": "response.completed", "response": terminal}),
            )
        )

        parser.feed(stream[:37])
        parser.feed(stream[37:91])
        parser.feed(stream[91:])

        self.assertEqual(parser.finish(), terminal)
        self.assertEqual(
            context.activity,
            [
                ("output_text_delta", {"text": "Hello"}),
                ("output_text_delta", {"text": " world"}),
            ],
        )

    def test_received_delta_burst_has_one_authority_checked_release(self) -> None:
        context = RecordingActivityContext()
        parser = openai_provider._OpenAIResponsesStreamParser(context)
        parser.feed(
            b"".join(
                stream_event({"type": "response.output_text.delta", "delta": "x"})
                for _ in range(100)
            )
        )
        self.assertEqual(context.activity, [("output_text_delta", {"text": "x" * 100})])
        # A partial next event never delays the already complete first delta.
        parser.feed(
            stream_event({"type": "response.output_text.delta", "delta": "now"}) + b"data: {"
        )
        self.assertEqual(context.activity[-1], ("output_text_delta", {"text": "now"}))

    def test_revocation_between_bounded_batches_stops_later_text_without_retry(self) -> None:
        delivered, checks = [], []

        def emit(kind, payload):
            checks.append(kind)
            if len(checks) == 2:
                raise RuntimeError("authority revoked")
            delivered.append(payload["text"])

        parser = openai_provider._OpenAIResponsesStreamParser(SimpleNamespace(emit_activity=emit))
        piece = "é" * 3000
        with self.assertRaisesRegex(RuntimeError, "authority revoked"):
            parser.feed(
                b"".join(
                    stream_event({"type": "response.output_text.delta", "delta": piece})
                    for _ in range(3)
                )
            )
        self.assertEqual(checks, ["output_text_delta", "output_text_delta"])
        self.assertEqual(delivered, [piece])

    def test_returns_incomplete_terminal_response(self) -> None:
        terminal = {
            "id": "resp_incomplete",
            "status": "incomplete",
            "incomplete_details": {"reason": "max_output_tokens"},
            "output": [],
        }
        parser = openai_provider._OpenAIResponsesStreamParser(RecordingActivityContext())

        parser.feed(stream_event({"type": "response.incomplete", "response": terminal}))

        self.assertEqual(parser.finish(), terminal)

    def test_rejects_every_event_after_terminal(self) -> None:
        terminal_events = (
            {
                "type": "response.completed",
                "response": completed_response(),
            },
            {
                "type": "response.incomplete",
                "response": {
                    "status": "incomplete",
                    "incomplete_details": {"reason": "max_output_tokens"},
                    "output": [],
                },
            },
        )
        later_events = (
            {"type": "response.output_text.delta", "delta": "late text"},
            {"type": "response.completed", "response": completed_response("duplicate")},
            {"type": "response.failed", "response": {"status": "failed"}},
        )

        for terminal_event in terminal_events:
            for later_event in later_events:
                parser = openai_provider._OpenAIResponsesStreamParser(RecordingActivityContext())
                parser.feed(stream_event(terminal_event))
                with (
                    self.subTest(
                        terminal=terminal_event["type"],
                        later=later_event["type"],
                    ),
                    self.assertRaisesRegex(
                        openai_provider.OpenAIProviderRuntimeError,
                        "provider returned invalid event stream",
                    ),
                ):
                    parser.feed(stream_event(later_event))

    def test_failed_terminal_events_are_content_free(self) -> None:
        private_detail = "private-provider-detail"

        for event_type in ("error", "response.failed"):
            parser = openai_provider._OpenAIResponsesStreamParser(RecordingActivityContext())
            with (
                self.subTest(event_type=event_type),
                self.assertRaisesRegex(
                    openai_provider.OpenAIProviderRuntimeError,
                    "provider response was not successful",
                ) as raised,
            ):
                parser.feed(
                    stream_event(
                        {
                            "type": event_type,
                            "error": {"message": private_detail},
                            "response": {"error": {"message": private_detail}},
                        }
                    )
                )
            self.assertNotIn(private_detail, str(raised.exception))

    def test_rejects_unterminated_malformed_and_oversized_events(self) -> None:
        parser = openai_provider._OpenAIResponsesStreamParser(RecordingActivityContext())
        parser.feed(b"data: {}")
        with self.assertRaisesRegex(
            openai_provider.OpenAIProviderRuntimeError,
            "provider returned invalid event stream",
        ):
            parser.finish()

        malformed = openai_provider._OpenAIResponsesStreamParser(RecordingActivityContext())
        with self.assertRaisesRegex(
            openai_provider.OpenAIProviderRuntimeError,
            "provider returned invalid event stream",
        ):
            malformed.feed(b"data: {invalid-json}\n\n")

        oversized = openai_provider._OpenAIResponsesStreamParser(RecordingActivityContext())
        with self.assertRaisesRegex(
            openai_provider.OpenAIProviderRuntimeError,
            "provider returned invalid event stream",
        ):
            oversized.feed(b"x" * (openai_provider._OPENAI_MAX_STREAM_EVENT_BYTES + 1))

        delimited = openai_provider._OpenAIResponsesStreamParser(
            RecordingActivityContext(),
            max_event_bytes=32,
        )
        with self.assertRaisesRegex(
            openai_provider.OpenAIProviderRuntimeError,
            "provider returned invalid event stream",
        ):
            delimited.feed(b"data: " + b"x" * 33 + b"\n\n")

        fragmented = openai_provider._OpenAIResponsesStreamParser(
            RecordingActivityContext(),
            max_event_bytes=32,
        )
        fragmented.feed(b"data: " + b"x" * 26)
        with self.assertRaisesRegex(
            openai_provider.OpenAIProviderRuntimeError,
            "provider returned invalid event stream",
        ):
            fragmented.feed(b"x" * 7 + b"\n\n")

    def test_rejects_stream_without_a_terminal_response(self) -> None:
        parser = openai_provider._OpenAIResponsesStreamParser(RecordingActivityContext())
        parser.feed(b'data: {"type":"response.output_text.delta","delta":"partial"}\n\n')

        with self.assertRaisesRegex(
            openai_provider.OpenAIProviderRuntimeError,
            "provider stream had no terminal response",
        ):
            parser.finish()

    def test_delta_activity_is_segmented_on_utf8_boundaries_under_the_byte_limit(self) -> None:
        context = RecordingActivityContext()
        text = "é" * 5_000

        openai_provider._emit_output_text_delta(context, text)

        pieces = [payload["text"] for _kind, payload in context.activity]
        self.assertEqual("".join(pieces), text)
        self.assertGreater(len(pieces), 1)
        self.assertTrue(
            all(
                len(piece.encode("utf-8")) <= openai_provider._ACTIVITY_TEXT_DELTA_BYTES
                for piece in pieces
            )
        )


class OpenAIInferenceTranslationTests(unittest.TestCase):
    def test_text_request_maps_to_exact_responses_api_payload(self) -> None:
        request = openai_provider._model_inference_request(
            model_request("first block", model_id="gpt-5.6")
        )

        payload = openai_provider._openai_request_payload(request)

        self.assertEqual(
            payload,
            {
                "model": "gpt-5.6",
                "input": "first block",
                "store": False,
                "max_output_tokens": 64,
            },
        )

    def test_contextual_payload_maps_images_and_files_to_explicit_user_content(self) -> None:
        image = b"\x89PNG\r\n\x1a\nexact-image"
        document = b"exact document"
        request = ContextualModelInferenceRequest.from_payload(
            contextual_request(image=image, document=document)
        )

        payload = openai_provider._openai_request_payload(request)

        self.assertEqual(
            payload["input"],
            [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": "Use both selected attachments.",
                        },
                        {
                            "type": "input_image",
                            "image_url": (
                                "data:image/png;base64," + base64.b64encode(image).decode("ascii")
                            ),
                        },
                        {
                            "type": "input_file",
                            "filename": "notes.txt",
                            "file_data": (
                                "data:text/plain;base64,"
                                + base64.b64encode(document).decode("ascii")
                            ),
                        },
                    ],
                }
            ],
        )

    def test_contextual_payload_preserves_svg_as_text_instead_of_native_image(self) -> None:
        svg = b'<svg xmlns="http://www.w3.org/2000/svg"><text>prior result</text></svg>'
        request_payload = contextual_request(image=svg, document=b"exact document")
        request_payload["input"][1]["display_name"] = "prior-result.svg"
        request_payload["input"][1]["media_type"] = "image/svg+xml"
        request = ContextualModelInferenceRequest.from_payload(request_payload)

        payload = openai_provider._openai_request_payload(request)

        svg_part = payload["input"][0]["content"][1]
        self.assertEqual(svg_part["type"], "input_text")
        self.assertEqual(
            svg_part["text"],
            "Attached artifact prior-result.svg (image/svg+xml). "
            "Its complete UTF-8 SVG source follows:\n\n" + svg.decode("utf-8"),
        )

    def test_contextual_payload_rejects_unsupported_image_before_http_translation(self) -> None:
        request_payload = contextual_request(image=b"MM\x00*", document=b"exact document")
        request_payload["input"][1]["display_name"] = "scan.tiff"
        request_payload["input"][1]["media_type"] = "image/tiff"
        request = ContextualModelInferenceRequest.from_payload(request_payload)

        with self.assertRaisesRegex(
            openai_provider.OpenAIProviderRuntimeError,
            "contextual image media type is unsupported",
        ):
            openai_provider._openai_request_payload(request)

    def test_response_mapping_requires_successful_terminal_status(self) -> None:
        output = completed_response("bounded partial response")["output"]
        max_tokens = openai_provider._model_response_from_openai_response(
            {
                "status": "incomplete",
                "incomplete_details": {"reason": "max_output_tokens"},
                "output": output,
            }
        )
        content_filter = openai_provider._model_response_from_openai_response(
            {
                "status": "incomplete",
                "incomplete_details": {"reason": "content_filter"},
                "output": output,
            }
        )

        self.assertEqual(max_tokens["stop_reason"], "max_output_tokens")
        self.assertEqual(content_filter["stop_reason"], "provider_stopped")
        for status in (None, "queued", "in_progress", "failed", "cancelled"):
            with (
                self.subTest(status=status),
                self.assertRaisesRegex(
                    openai_provider.OpenAIProviderRuntimeError,
                    "provider response status was not successful",
                ),
            ):
                openai_provider._model_response_from_openai_response(
                    {"status": status, "output": output}
                )
        for details in (None, {}, {"reason": "unknown"}):
            with (
                self.subTest(details=details),
                self.assertRaisesRegex(
                    openai_provider.OpenAIProviderRuntimeError,
                    "provider response status was not successful",
                ),
            ):
                openai_provider._model_response_from_openai_response(
                    {
                        "status": "incomplete",
                        "incomplete_details": details,
                        "output": output,
                    }
                )

    def test_response_mapping_preserves_empty_incomplete_outcomes_only(self) -> None:
        for reason, expected_stop_reason in (
            ("max_output_tokens", "max_output_tokens"),
            ("content_filter", "provider_stopped"),
        ):
            with self.subTest(reason=reason):
                response = openai_provider._model_response_from_openai_response(
                    {
                        "status": "incomplete",
                        "incomplete_details": {"reason": reason},
                        "output": [],
                    }
                )
                self.assertEqual(response["output"], [{"type": "text", "text": ""}])
                self.assertEqual(response["stop_reason"], expected_stop_reason)

        with self.assertRaisesRegex(
            openai_provider.OpenAIProviderRuntimeError,
            "provider response contained no output text",
        ):
            openai_provider._model_response_from_openai_response(
                {"status": "completed", "output": []}
            )

    def test_completed_response_is_a_valid_public_contract_value(self) -> None:
        payload = openai_provider._model_response_from_openai_response(
            completed_response("first\nsecond")
        )

        response = ModelInferenceResponse.from_payload(payload)

        self.assertEqual(response.text_outputs, ("first\nsecond",))
        self.assertEqual(response.payload["stop_reason"], "complete")
        self.assertEqual(
            response.payload["provider_trace"],
            {
                "provider_id": OPENAI_INFERENCE_PROVIDER_ID,
                "provider_plugin_id": OPENAI_PLUGIN_ID,
                "request_schema": MODEL_INFER_REQUEST_SCHEMA_ID,
                "response_schema": "model.infer.response.v1",
            },
        )


class OpenAIInferenceHandlerTests(unittest.TestCase):
    def test_nonstreaming_handler_uses_exact_connection_request_and_response(self) -> None:
        transport = RecordingTransport(json.dumps(completed_response()).encode("utf-8"))
        context = ProviderOperationContext(settings={"organization_id": "org_test"})

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            new=transport,
        ):
            response = openai_provider.handle_model_infer(
                SimpleNamespace(payload=model_request("Hello OpenAI", model_id="gpt-5.6")),
                context,
            )

        self.assertEqual(
            context.default_connection_requests,
            [OPENAI_CONNECTION_TYPE_ID],
        )
        self.assertEqual(response["output"][0]["text"], "OpenAI translated response.")
        self.assertEqual(len(transport.calls), 1)
        call = transport.calls[0]
        self.assertEqual(call["url"], "https://api.openai.com/v1/responses")
        self.assertEqual(call["method"], "POST")
        self.assertEqual(call["timeout"], 300)
        self.assertEqual(call["headers"]["authorization"], f"Bearer {NON_SECRET_TEST_VALUE}")
        self.assertEqual(call["headers"]["openai-organization"], "org_test")
        self.assertEqual(
            call["body"],
            {
                "model": "gpt-5.6",
                "input": "Hello OpenAI",
                "store": False,
                "max_output_tokens": 64,
            },
        )

    def test_sol_sends_image_and_preserves_the_document_on_a_specific_modality_rejection(self):
        from branespace_openai_http_transport import (
            OpenAIHttpTransportError,
            OpenAIImageInputUnsupported,
        )

        request = SimpleNamespace(
            payload=contextual_request(
                image=b"synthetic image",
                document=b"keep this document",
                model_id="gpt-6.2-sol",
            )
        )
        for failure, attempts in (
            (None, 1),
            (OpenAIImageInputUnsupported("request_rejected"), 2),
            (OpenAIHttpTransportError("request_rejected"), 1),
            (OpenAIHttpTransportError("timeout"), 1),
        ):
            with self.subTest(failure=type(failure).__name__):
                bodies = []

                def post(*, bodies=bodies, failure=failure, **kwargs):
                    bodies.append(kwargs["payload"])
                    if len(bodies) == 1 and failure is not None:
                        raise failure
                    return completed_response()

                with patch.object(openai_provider, "_post_openai_json", side_effect=post):
                    outcome = openai_provider.handle_model_infer(
                        request, ProviderOperationContext()
                    )
                self.assertEqual(len(bodies), attempts)
                full = bodies[0]["input"][0]["content"]
                self.assertEqual(
                    [part["type"] for part in full], ["input_text", "input_image", "input_file"]
                )
                if attempts == 2:
                    reduced = bodies[1]["input"][0]["content"]
                    self.assertEqual(reduced[:2], [full[0], full[2]])
                    self.assertIn("unavailable", reduced[2]["text"])
                    self.assertEqual(bodies[1]["model"], "gpt-6.2-sol")
                if attempts == 2 or failure is None:
                    self.assertEqual(outcome["output"][0]["text"], "OpenAI translated response.")
                else:
                    self.assertIs(type(outcome), CapabilityProviderFailure)

    def test_count_endpoint_modality_refusal_seals_the_same_reduced_input_for_generation(self):
        from branespace_openai_http_transport import OpenAIImageInputUnsupported
        from openai_provider.context import prepare_model_request

        request = SimpleNamespace(
            payload=contextual_request(image=b"image", document=b"notes", model_id="gpt-6.2-sol")
        )
        bodies = []

        def count(**kwargs):
            bodies.append(kwargs["payload"])
            if len(bodies) == 1:
                raise OpenAIImageInputUnsupported("request_rejected")
            return {"input_tokens": 21}

        with patch.object(openai_provider, "_post_openai_json", side_effect=count):
            prepared = prepare_model_request(request, ProviderOperationContext())
        self.assertEqual(prepared.measurement.input_tokens, 21)
        self.assertIsNone(prepared.image_fallback_digest)
        self.assertEqual(
            [part["type"] for part in prepared.native_request["input"][0]["content"]],
            ["input_text", "input_file", "input_text"],
        )
        self.assertEqual(len(bodies), 2)

    def test_streaming_contextual_handler_relays_deltas_and_maps_terminal_response(self) -> None:
        image = b"\x89PNG\r\n\x1a\nstream-image"
        document = b"stream document"
        terminal = completed_response("Attachment stream complete.")
        transport = RecordingTransport(
            chunks=(
                b'data: {"type":"response.output_text.delta","delta":"Attachment "}\n\n',
                b'data: {"type":"response.output_text.delta","delta":"stream complete."}\n\n',
                stream_event({"type": "response.completed", "response": terminal}),
            )
        )
        context = ProviderOperationContext(activity_available=True)

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            new=transport,
        ):
            response = openai_provider.handle_model_infer(
                SimpleNamespace(payload=contextual_request(image=image, document=document)),
                context,
            )

        self.assertEqual(
            context.activity,
            [
                ("output_text_delta", {"text": "Attachment "}),
                ("output_text_delta", {"text": "stream complete."}),
            ],
        )
        self.assertEqual(response["output"][0]["text"], "Attachment stream complete.")
        self.assertEqual(
            response["provider_trace"]["request_schema"],
            MODEL_INFER_CONTEXTUAL_REQUEST_SCHEMA_ID,
        )
        self.assertTrue(transport.calls[0]["body"]["stream"])
        self.assertEqual(
            transport.calls[0]["body"]["input"][0]["content"][1]["image_url"],
            "data:image/png;base64," + base64.b64encode(image).decode("ascii"),
        )

    def test_transport_failures_return_exact_content_free_public_outcomes(self) -> None:
        cases = (
            ("request_rejected", CapabilityProviderFailureCode.REQUEST_REJECTED),
            ("authentication_failed", CapabilityProviderFailureCode.AUTHENTICATION_FAILED),
            ("access_denied", CapabilityProviderFailureCode.ACCESS_DENIED),
            ("resource_unavailable", CapabilityProviderFailureCode.RESOURCE_UNAVAILABLE),
            ("rate_or_quota_limited", CapabilityProviderFailureCode.RATE_OR_QUOTA_LIMITED),
            ("provider_unavailable", CapabilityProviderFailureCode.PROVIDER_UNAVAILABLE),
            ("timeout", CapabilityProviderFailureCode.TIMEOUT),
            ("transport_failed", CapabilityProviderFailureCode.TRANSPORT_FAILED),
            ("provider_failed", CapabilityProviderFailureCode.PROVIDER_FAILED),
        )

        for transport_code, expected_code in cases:

            def fail_transport(*args, exact_code=transport_code, **kwargs):
                del args, kwargs
                raise openai_provider.OpenAIHttpTransportError(exact_code)

            with (
                self.subTest(transport_code=transport_code),
                patch.object(
                    openai_provider,
                    "_run_openai_http_transport_process",
                    side_effect=fail_transport,
                ),
            ):
                result = openai_provider.handle_model_infer(
                    SimpleNamespace(payload=model_request("private prompt marker")),
                    ProviderOperationContext(),
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, expected_code)
            self.assertNotIn("private prompt marker", repr(result))
            self.assertNotIn(NON_SECRET_TEST_VALUE, repr(result))

    def test_invalid_json_and_missing_output_collapse_to_provider_failed(self) -> None:
        cases = (
            b"{invalid-json",
            json.dumps({"status": "completed", "output": []}).encode("utf-8"),
        )

        for raw_response in cases:
            with (
                self.subTest(raw_response=raw_response[:16]),
                patch.object(
                    openai_provider,
                    "_run_openai_http_transport_process",
                    return_value=raw_response,
                ),
            ):
                result = openai_provider.handle_model_infer(
                    SimpleNamespace(payload=model_request("private request")),
                    ProviderOperationContext(),
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
            self.assertNotIn("private request", repr(result))


class OpenAIAccountCatalogTests(unittest.TestCase):
    def test_lists_and_classifies_bounded_account_visible_models(self) -> None:
        transport = RecordingTransport(
            json.dumps(
                {
                    "object": "list",
                    "data": [
                        {
                            "object": "model",
                            "id": "text-embedding-3-small",
                            "owned_by": "openai",
                            "created": 121,
                        },
                        {
                            "object": "model",
                            "id": "gpt-5.2-2025-12-11",
                            "owned_by": "openai",
                            "created": 122,
                        },
                        {
                            "object": "model",
                            "id": "gpt-4.1",
                            "owned_by": "openai",
                            "created": 122,
                        },
                        {
                            "object": "model",
                            "id": "gpt-5.6",
                            "owned_by": "openai",
                            "created": 123,
                        },
                    ],
                }
            ).encode("utf-8")
        )
        context = ProviderOperationContext(settings={"organization_id": "org_catalog"})

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            new=transport,
        ):
            envelope = openai_provider.resolve_openai_account_catalog(
                SimpleNamespace(
                    schema_id="model.provider_account_catalog.query.v1",
                    max_models=4,
                ),
                context,
            )

        self.assertEqual(context.bound_connection_requests, 1)
        self.assertEqual(
            tuple((model["model_id"], model["classification"]) for model in envelope["models"]),
            (
                ("gpt-5.6", "recommended"),
                ("gpt-5.2-2025-12-11", "adapter_supported"),
                ("gpt-4.1", "account_available"),
                ("text-embedding-3-small", "account_available"),
            ),
        )
        self.assertEqual(transport.calls[0]["url"], "https://api.openai.com/v1/models")
        self.assertEqual(transport.calls[0]["method"], "GET")
        self.assertEqual(transport.calls[0]["timeout"], 10)
        self.assertEqual(transport.calls[0]["max_response_bytes"], 4 * 1024 * 1024)
        self.assertEqual(
            transport.calls[0]["headers"]["authorization"],
            f"Bearer {NON_SECRET_TEST_VALUE}",
        )
        self.assertEqual(
            transport.calls[0]["headers"]["openai-organization"],
            "org_catalog",
        )

    def test_rejects_duplicate_or_malformed_catalog_entries_without_details(self) -> None:
        private_detail = "private provider catalog detail"
        cases: tuple[Mapping[str, object], ...] = (
            {"object": "invalid", "data": []},
            {"object": "list", "data": private_detail},
            {
                "object": "list",
                "data": [
                    {"object": "model", "id": "gpt-5.6"},
                    {"object": "model", "id": "gpt-5.6"},
                ],
            },
            {
                "object": "list",
                "data": [
                    {
                        "object": "model",
                        "id": "gpt-5.6",
                        "owned_by": "padded owner ",
                    }
                ],
            },
        )

        for response in cases:
            with (
                self.subTest(response=response),
                self.assertRaisesRegex(
                    openai_provider.OpenAIProviderRuntimeError,
                    "provider model catalog was invalid",
                ) as raised,
            ):
                openai_provider._openai_account_catalog_envelope(
                    response,
                    max_models=3,
                )
            self.assertNotIn(private_detail, str(raised.exception))


class OpenAIInputAndEndpointValidationTests(unittest.TestCase):
    def test_organization_id_rejects_header_injection_and_padding(self) -> None:
        self.assertIsNone(openai_provider._openai_organization_id({}))
        self.assertEqual(
            openai_provider._openai_organization_id({"organization_id": "org_test-123"}),
            "org_test-123",
        )
        for invalid in ("", " org_test", "org_test ", "org\r\nInjected: yes", 3):
            with (
                self.subTest(invalid=invalid),
                self.assertRaisesRegex(
                    openai_provider.OpenAIProviderRuntimeError,
                    "invalid OpenAI organization id",
                ),
            ):
                openai_provider._openai_organization_id({"organization_id": invalid})

    def test_endpoint_validation_accepts_only_exact_pinned_openai_urls(self) -> None:
        for allowed in (
            openai_provider.OPENAI_RESPONSES_URL,
            openai_provider.OPENAI_EMBEDDINGS_URL,
            openai_provider.OPENAI_MODELS_URL,
        ):
            openai_provider._require_openai_endpoint_url(allowed)

        for rejected in (
            "http://api.openai.com/v1/responses",
            "https://api.openai.com:443/v1/responses",
            "https://api.openai.com/v1/responses?copy=1",
            "https://user@api.openai.com/v1/responses",
            "https://attacker.invalid/v1/responses",
            3,
        ):
            with (
                self.subTest(rejected=rejected),
                self.assertRaises(openai_provider.OpenAIHttpTransportError) as raised,
            ):
                openai_provider._require_openai_endpoint_url(rejected)
            self.assertEqual(raised.exception.failure_code, "transport_failed")
            self.assertNotIn(str(rejected), str(raised.exception))

    def test_response_body_limit_ignores_content_length_metadata(self) -> None:
        class Response:
            def __init__(self, body: bytes) -> None:
                self.body = body
                self.read_amounts: list[int] = []

            def read(self, amount: int) -> bytes:
                self.read_amounts.append(amount)
                return self.body[:amount]

        exact = Response(b"x" * 8)
        oversized = Response(b"x" * 9)
        self.assertEqual(
            openai_provider._read_openai_response_body(exact, max_bytes=8),
            b"x" * 8,
        )
        with self.assertRaisesRegex(
            openai_provider.OpenAIProviderRuntimeError,
            "provider response exceeded size limit",
        ):
            openai_provider._read_openai_response_body(oversized, max_bytes=8)
        self.assertEqual(exact.read_amounts, [9])
        self.assertEqual(oversized.read_amounts, [9])


if __name__ == "__main__":
    unittest.main()


class OpenAIContextPreparationTests(unittest.TestCase):
    def test_oversized_counter_body_is_not_disclosed_or_claimed_as_counted(self):
        from openai_provider.context import prepare_model_request

        payload = model_request()
        payload["input"] = [{"type": "text", "text": "long context " * 1000}]
        ctx = ProviderOperationContext()
        with (
            patch("branespace_openai_http_transport._HTTP_TRANSPORT_MAX_INPUT_BYTES", 90000),
            patch.object(openai_provider, "_post_openai_json") as count,
        ):
            prepared = prepare_model_request(SimpleNamespace(payload=payload), ctx)
        count.assert_not_called()
        self.assertIsNone(prepared.measurement.input_tokens)
        self.assertEqual(prepared.measurement.kind, "unsupported")
        self.assertGreater(prepared.measurement.request_bytes, 10000)
        self.assertIsNone(prepared.facts.context_window_tokens)

    def test_count_commits_complete_native_request_and_disables_truncation(self):
        from openai_provider.context import COUNT_URL, prepare_model_request

        request = SimpleNamespace(payload=model_request())
        ctx = ProviderOperationContext()
        with patch.object(
            openai_provider, "_post_openai_json", return_value={"input_tokens": 123}
        ) as count:
            prepared = prepare_model_request(request, ctx)
        self.assertEqual(count.call_args.kwargs["url"], COUNT_URL)
        self.assertEqual(
            count.call_args.kwargs["payload"]["input"], prepared.native_request["input"]
        )
        self.assertEqual(prepared.native_request["truncation"], "disabled")
        self.assertNotIn("store", count.call_args.kwargs["payload"])
        self.assertIsNone(prepared.facts.context_window_tokens)
        self.assertEqual(prepared.measurement.input_tokens, 123)
