from __future__ import annotations

import base64
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.tools.image_generate_v2 import (
    IMAGE_GENERATE_CAPABILITY_NAME,
    IMAGE_GENERATE_MAX_BASE64_CHUNK_CHARACTERS,
    IMAGE_GENERATE_MAX_CONTENT_BYTES,
    IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES,
    IMAGE_GENERATE_MAX_CONTENT_CHUNKS,
    ImageGenerationRequest,
    ImageGenerationResponse,
)
from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WEB_SEARCH_CAPABILITY_NAME,
    WebSearchRequest,
    WebSearchResponse,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from openai_contract_fixtures import (
    NON_SECRET_TEST_VALUE,
    OPENAI_CONNECTION_TYPE_ID,
    OPENAI_IMAGE_GENERATION_PROVIDER_ID,
    OPENAI_PLUGIN_ID,
    OPENAI_WEB_SEARCH_PROVIDER_ID,
    ProviderOperationContext,
    RecordingTransport,
    stream_event,
)

import openai_provider
import openai_responses_tools


def image_request(
    *,
    display_name: str = "portrait.webp",
    model_id: str = "gpt-5.6-terra",
    prompt: str = "Create a quiet retro-computing portrait.",
) -> dict[str, object]:
    return {
        "schema_version": 2,
        "prompt": prompt,
        "display_name": display_name,
        "model": {"requested_model_id": model_id},
        "generation": {},
        "metadata": {},
    }


def web_request(
    *,
    model_id: str = "gpt-5.6-terra",
    query: str = "When did the Eiffel Tower open to the public?",
    max_sources: int = 3,
) -> dict[str, object]:
    return {
        "schema_version": 1,
        "query": query,
        "model": {"requested_model_id": model_id},
        "search": {"max_sources": max_sources},
        "metadata": {},
    }


def webp_content() -> bytes:
    return b"RIFF\x04\x00\x00\x00WEBP"


def webp_content_of_size(size_bytes: int) -> bytes:
    if size_bytes < 12:
        raise ValueError("WebP fixture size must be at least 12 bytes")
    return b"RIFF\x00\x00\x00\x00WEBP" + b"x" * (size_bytes - 12)


def image_provider_response(content: bytes | None = None) -> dict[str, object]:
    if content is None:
        content = webp_content()
    return {
        "status": "completed",
        "output": [
            {
                "type": "image_generation_call",
                "status": "completed",
                "result": base64.b64encode(content).decode("ascii"),
            }
        ],
    }


def web_provider_response() -> dict[str, object]:
    return {
        "status": "completed",
        "output": [
            {
                "type": "web_search_call",
                "status": "completed",
                "action": {
                    "type": "search",
                    "query": "Eiffel Tower opening",
                    "sources": [
                        {
                            "type": "url",
                            "url": "https://example.org/history",
                            "title": "History source",
                        },
                        {
                            "type": "url",
                            "url": "https://second.example/news",
                            "title": "Second source",
                        },
                    ],
                },
            },
            {
                "type": "message",
                "status": "completed",
                "role": "assistant",
                "content": [
                    {
                        "type": "output_text",
                        "text": "It opened to the public in 1889.",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://EXAMPLE.org/history",
                                "title": "Eiffel Tower history",
                                "start_index": 0,
                                "end_index": 33,
                            }
                        ],
                    }
                ],
            },
        ],
    }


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
                "store": False,
                "tools": [
                    {
                        "type": "image_generation",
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
                "output_format": "png",
                "size": "1024x1024",
            },
            "image.jpg": {
                "type": "image_generation",
                "output_format": "jpeg",
                "output_compression": 75,
                "size": "1024x1024",
            },
            "image.jpeg": {
                "type": "image_generation",
                "output_format": "jpeg",
                "output_compression": 75,
                "size": "1024x1024",
            },
            "image.webp": {
                "type": "image_generation",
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


class OpenAIWebSearchTests(unittest.TestCase):
    def test_handler_streams_agentic_search_and_returns_bounded_sources(self) -> None:
        query = "  Ostrava počasí — zítra?\nKeep this line unchanged.  "
        terminal = web_provider_response()
        terminal["output"].insert(
            1,
            {
                "type": "web_search_call",
                "status": "completed",
                "action": {
                    "type": "search",
                    "queries": ["Eiffel Tower official history"],
                    "sources": [
                        {"type": "url", "url": "https://third.example/official"},
                        {"type": "url", "url": "https://example.org/history"},
                    ],
                },
            },
        )
        transport = RecordingTransport(
            chunks=(
                stream_event(
                    {
                        "type": "response.web_search_call.searching",
                        "item_id": "ws_test",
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
        context = ProviderOperationContext(settings={"organization_id": "org_search"})

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            new=transport,
        ):
            payload = openai_provider.handle_web_search(
                SimpleNamespace(payload=web_request(query=query)),
                context,
            )

        response = WebSearchResponse.from_payload(payload)
        self.assertEqual(response.answer, "It opened to the public in 1889.")
        self.assertEqual(
            response.sources,
            (
                {
                    "url": "https://example.org/history",
                    "title": "Eiffel Tower history",
                },
                {
                    "url": "https://second.example/news",
                    "title": "Second source",
                },
                {
                    "url": "https://third.example/official",
                    "title": "https://third.example/official",
                },
            ),
        )
        self.assertEqual(
            response.payload["provider_trace"],
            {
                "provider_id": OPENAI_WEB_SEARCH_PROVIDER_ID,
                "provider_plugin_id": OPENAI_PLUGIN_ID,
                "request_schema": "web.search.request.v1",
                "response_schema": "web.search.response.v1",
            },
        )
        self.assertEqual(context.activity, [])
        call = transport.calls[0]
        self.assertEqual(call["timeout"], 300)
        self.assertEqual(
            call["body"],
            {
                "model": "gpt-5.6-terra",
                "input": query,
                "instructions": (
                    "Use public HTTP(S) webpages as evidence for the answer. Search the web and "
                    "include at least one valid URL citation in the final answer. Specialized "
                    "real-time or proprietary API feeds may supplement, but must not replace, "
                    "cited public webpages. Never fabricate a URL or citation."
                ),
                "store": False,
                "tools": [{"type": "web_search"}],
                "tool_choice": "required",
                "max_tool_calls": 8,
                "include": ["web_search_call.action.sources"],
                "parallel_tool_calls": False,
                "stream": True,
            },
        )

    def test_nested_citations_are_normalized_deduplicated_and_limited(self) -> None:
        request = WebSearchRequest.from_payload(web_request(max_sources=1))
        provider_response = web_provider_response()
        content = provider_response["output"][1]["content"][0]
        content["annotations"] = [
            {
                "type": "url_citation",
                "url_citation": {
                    "url": "https://EXAMPLE.org/#use-web-search",
                    "title": "  A   useful   source  ",
                },
            },
            {
                "type": "url_citation",
                "url": "https://ignored.example/",
                "title": "Limit excludes this source",
            },
        ]

        payload = openai_responses_tools.web_search_response_payload(
            provider_response,
            request=request,
        )

        self.assertEqual(
            payload["sources"],
            ({"url": "https://example.org/", "title": "A useful source"},),
        )

    def test_web_answer_uses_only_completed_assistant_messages(self) -> None:
        request = WebSearchRequest.from_payload(web_request())
        provider_response = web_provider_response()
        provider_response["output"].insert(
            1,
            {
                "type": "reasoning",
                "status": "completed",
                "content": [
                    {
                        "type": "output_text",
                        "text": "Unrelated output must not enter the answer.",
                        "annotations": [],
                    }
                ],
            },
        )

        payload = openai_responses_tools.web_search_response_payload(
            provider_response,
            request=request,
        )

        self.assertEqual(payload["answer"], "It opened to the public in 1889.")

    def test_api_source_plus_citation_uses_only_public_urls(self) -> None:
        request = WebSearchRequest.from_payload(web_request())
        provider_response = web_provider_response()
        provider_response["output"][0]["action"]["sources"].insert(
            0,
            {
                "type": "api",
                "name": "oai-weather",
            },
        )

        payload = openai_responses_tools.web_search_response_payload(
            provider_response,
            request=request,
        )

        self.assertEqual(payload["answer"], "It opened to the public in 1889.")
        self.assertEqual(
            payload["sources"],
            (
                {
                    "url": "https://example.org/history",
                    "title": "Eiffel Tower history",
                },
                {
                    "url": "https://second.example/news",
                    "title": "Second source",
                },
            ),
        )
        self.assertNotIn("oai-weather", repr(payload))

    def test_completed_search_without_action_uses_cited_sources(self) -> None:
        request = WebSearchRequest.from_payload(web_request())
        provider_response = web_provider_response()
        provider_response["output"][0]["action"] = None

        payload = openai_responses_tools.web_search_response_payload(
            provider_response,
            request=request,
        )

        self.assertEqual(payload["answer"], "It opened to the public in 1889.")
        self.assertEqual(
            payload["sources"],
            (
                {
                    "url": "https://example.org/history",
                    "title": "Eiffel Tower history",
                },
            ),
        )

    def test_api_only_weather_source_fails_closed(self) -> None:
        query = "private weather query marker"
        provider_response = web_provider_response()
        provider_response["output"][0]["action"]["sources"] = [
            {"type": "api", "name": "oai-weather"}
        ]
        provider_response["output"][1]["content"][0]["annotations"] = []
        transport = RecordingTransport(
            chunks=(stream_event({"type": "response.completed", "response": provider_response}),)
        )

        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            new=transport,
        ):
            result = openai_provider.handle_web_search(
                SimpleNamespace(payload=web_request(query=query)),
                ProviderOperationContext(),
            )

        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertNotIn(query, repr(result))
        self.assertNotIn("oai-weather", repr(result))
        self.assertNotIn(NON_SECRET_TEST_VALUE, repr(result))

    def test_missing_title_uses_a_contract_bounded_url_fallback(self) -> None:
        request = WebSearchRequest.from_payload(web_request(max_sources=1))
        long_url = "https://example.org/" + "a" * 1_000
        provider_response = web_provider_response()
        provider_response["output"][0]["action"]["sources"] = [{"type": "url", "url": long_url}]
        provider_response["output"][1]["content"][0]["annotations"] = []

        payload = openai_responses_tools.web_search_response_payload(
            provider_response,
            request=request,
        )

        source = payload["sources"][0]
        self.assertEqual(source["url"], long_url)
        self.assertEqual(source["title"], long_url[:512])
        self.assertLessEqual(len(source["title"].encode("utf-8")), 2_048)

    def test_lone_surrogates_fail_as_bounded_translation_errors(self) -> None:
        request = WebSearchRequest.from_payload(web_request())
        cases = {}

        surrogate_answer = web_provider_response()
        surrogate_answer["output"][1]["content"][0]["text"] = "unsafe \ud800 answer"
        cases["answer"] = surrogate_answer

        surrogate_title = web_provider_response()
        surrogate_title["output"][1]["content"][0]["annotations"][0]["title"] = (
            "unsafe \ud800 title"
        )
        cases["title"] = surrogate_title

        for field_name, provider_response in cases.items():
            with (
                self.subTest(field_name=field_name),
                self.assertRaises(openai_responses_tools.OpenAINativeToolTranslationError),
            ):
                openai_responses_tools.web_search_response_payload(
                    provider_response,
                    request=request,
                )

    def test_web_response_validation_fails_closed(self) -> None:
        request = WebSearchRequest.from_payload(web_request())
        cases = {
            "no_search_call": {
                "status": "completed",
                "output": web_provider_response()["output"][1:],
            },
            "all_search_calls_failed": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0] | {"status": "failed"},
                    web_provider_response()["output"][1],
                ],
            },
            "searching_search_call": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0] | {"status": "searching"},
                    web_provider_response()["output"][1],
                ],
            },
            "unknown_search_call_state": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0] | {"status": "unknown"},
                    web_provider_response()["output"][1],
                ],
            },
            "incomplete_search_call": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0] | {"status": "incomplete"},
                    web_provider_response()["output"][1],
                ],
            },
            "mixed_failed_search_calls": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0],
                    web_provider_response()["output"][0] | {"status": "failed"},
                    web_provider_response()["output"][1],
                ],
            },
            "mixed_searching_search_calls": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0],
                    web_provider_response()["output"][0] | {"status": "searching"},
                    web_provider_response()["output"][1],
                ],
            },
            "mixed_unknown_search_call_state": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0],
                    web_provider_response()["output"][0] | {"status": "unknown"},
                    web_provider_response()["output"][1],
                ],
            },
            "too_many_search_calls": {
                "status": "completed",
                "output": [
                    *[web_provider_response()["output"][0] for _index in range(9)],
                    web_provider_response()["output"][1],
                ],
            },
            "no_answer": {
                "status": "completed",
                "output": web_provider_response()["output"][:1],
            },
            "non_assistant_message": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0],
                    web_provider_response()["output"][1] | {"role": "user"},
                ],
            },
            "incomplete_message": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0],
                    web_provider_response()["output"][1] | {"status": "incomplete"},
                ],
            },
            "non_text_message_part": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0],
                    web_provider_response()["output"][1]
                    | {
                        "content": [
                            {
                                "type": "refusal",
                                "refusal": "No answer",
                            }
                        ]
                    },
                ],
            },
            "no_valid_sources": {
                "status": "completed",
                "output": [
                    {
                        "type": "web_search_call",
                        "status": "completed",
                        "action": {
                            "type": "search",
                            "sources": [{"url": "file:///private/path", "title": "Private"}],
                        },
                    },
                    web_provider_response()["output"][1]
                    | {"content": [{"type": "output_text", "text": "Answer", "annotations": []}]},
                ],
            },
            "incomplete_top_level_with_valid_cited_output": (
                web_provider_response() | {"status": "incomplete"}
            ),
        }
        for name, provider_response in cases.items():
            with (
                self.subTest(name=name),
                self.assertRaises(openai_responses_tools.OpenAINativeToolTranslationError),
            ):
                openai_responses_tools.web_search_response_payload(
                    provider_response,
                    request=request,
                )

    def test_web_failures_are_sanitized_and_content_free(self) -> None:
        with patch.object(
            openai_provider,
            "_run_openai_http_transport_process",
            return_value=b"{invalid-json",
        ):
            result = openai_provider.handle_web_search(
                SimpleNamespace(payload=web_request(query="private search marker")),
                ProviderOperationContext(),
            )
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
        self.assertNotIn("private search marker", repr(result))
        self.assertNotIn(NON_SECRET_TEST_VALUE, repr(result))


class OpenAIAgentToolOptionsTests(unittest.TestCase):
    def test_unsupported_tool_models_fail_before_connection_or_transport(self) -> None:
        cases = (
            (openai_provider.handle_image_generate, image_request(model_id="gpt-5.5")),
            (openai_provider.handle_web_search, web_request(model_id="gpt-5.5")),
        )
        for handler, payload in cases:
            context = ProviderOperationContext()
            with (
                self.subTest(handler=handler.__name__),
                patch.object(openai_provider, "_run_openai_http_transport_process") as transport,
            ):
                result = handler(SimpleNamespace(payload=payload), context)

            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
            self.assertEqual(context.default_connection_requests, [])
            transport.assert_not_called()

    def test_tool_options_are_provider_owned_separate_and_closed(self) -> None:
        query = {
            "schema_id": "agent.tool.provider_options.query.v1",
            "schema_version": 1,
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
                    "schema_id": "agent.tool.provider_options.v1",
                    "schema_version": 1,
                    "provider_id": provider_id,
                    "provider_plugin_id": OPENAI_PLUGIN_ID,
                    "capability_name": capability_name,
                },
            )
            self.assertEqual(
                envelope["options"],
                [
                    {"model_id": "gpt-5.6", "availability": "available"},
                    {"model_id": "gpt-5.6-luna", "availability": "available"},
                    {"model_id": "gpt-5.6-sol", "availability": "available"},
                    {"model_id": "gpt-5.6-terra", "availability": "available"},
                ],
            )

        unavailable_query = {
            "schema_id": "agent.tool.provider_options.query.v1",
            "schema_version": 1,
            "requested_model_id": "gpt-5.5",
            "max_options": 1,
        }
        self.assertEqual(
            openai_provider.resolve_openai_web_search_options(
                unavailable_query,
                object(),
            )["options"],
            [{"model_id": "gpt-5.5", "availability": "unavailable"}],
        )

    def test_malformed_tool_options_queries_fail_closed(self) -> None:
        cases = (
            {
                "schema_id": "wrong.v1",
                "schema_version": 1,
                "requested_model_id": None,
                "max_options": 1,
            },
            {
                "schema_id": "agent.tool.provider_options.query.v1",
                "schema_version": True,
                "requested_model_id": None,
                "max_options": 1,
            },
            {
                "schema_id": "agent.tool.provider_options.query.v1",
                "schema_version": 1,
                "requested_model_id": " gpt-5.6",
                "max_options": 1,
            },
            {
                "schema_id": "agent.tool.provider_options.query.v1",
                "schema_version": 1,
                "requested_model_id": None,
                "max_options": 0,
            },
            {
                "schema_id": "agent.tool.provider_options.query.v1",
                "schema_version": 1,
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


if __name__ == "__main__":
    unittest.main()
