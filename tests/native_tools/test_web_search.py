from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.tools.web_search_v1 import (
    WebSearchRequest,
    WebSearchResponse,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)
from native_tools.fixtures import (
    web_provider_response,
    web_request,
)
from openai_contract_fixtures import (
    NON_SECRET_TEST_VALUE,
    OPENAI_PLUGIN_ID,
    OPENAI_WEB_SEARCH_PROVIDER_ID,
    ProviderOperationContext,
    RecordingTransport,
    stream_event,
)

import openai_provider
import openai_responses_tools
from branespace_openai_http_transport import OpenAIHttpTransportError


class OpenAIWebSearchTests(unittest.TestCase):
    def test_completed_overrun_has_numeric_shape_evidence_without_retry(self) -> None:
        terminal = web_provider_response()
        kinds = ["search"] * 4 + ["open_page"] * 4 + ["find_in_page"] * 2 + ["private"] * 2
        calls = [
            {
                "type": "web_search_call",
                "id": f"ws_{index % 11}",
                "status": "completed",
                "action": {
                    "type": kind,
                    "query": "private query",
                    "url": "https://private.invalid",
                },
            }
            for index, kind in enumerate(kinds)
        ]
        terminal["output"] = [*calls, terminal["output"][1]]
        transport = RecordingTransport(
            chunks=(stream_event({"type": "response.completed", "response": terminal}),)
        )
        with (
            patch.object(openai_provider, "_run_openai_http_transport_process", new=transport),
            self.assertLogs("openai_responses_tools", level="WARNING") as logs,
        ):
            result = openai_provider.handle_web_search(
                SimpleNamespace(payload=web_request(query="private query")),
                ProviderOperationContext(),
            )
        self.assertEqual(
            WebSearchResponse.from_payload(result).answer, "It opened to the public in 1889."
        )
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(transport.calls[0]["body"]["max_tool_calls"], 8)
        self.assertEqual(
            logs.records[0].getMessage(),
            "openai_web_search_budget_overrun invocation=unavailable "
            "requested_max_tool_calls=8 calls=12 unique_ids=11 search=4 open_page=4 "
            "find_in_page=2 other=2 status_completed=12 status_failed=0 status_incomplete=0 "
            "status_in_progress=0 status_searching=0 status_other=0 echoed_max_tool_calls=unavailable",
        )
        self.assertNotIn("private", repr(logs.output))
        self.assertNotIn("ws_", repr(logs.output))

    def test_malformed_native_ids_and_actions_never_enter_diagnostics(self) -> None:
        for identifier in (None, [], {}, 42, True, "", "private\nvalue", "x" * 257):
            terminal = web_provider_response()
            call = terminal["output"][0]
            terminal["output"] = [
                *[call | {"id": f"ws_{index}"} for index in range(8)],
                call | {"id": identifier, "action": {"type": ["private action"]}},
                terminal["output"][1],
            ]
            with (
                self.subTest(identifier=type(identifier).__name__),
                self.assertLogs("openai_responses_tools", level="WARNING") as logs,
            ):
                openai_responses_tools.report_web_search_budget_overrun(
                    object(), terminal, requested_max_tool_calls=8
                )
            self.assertEqual(
                logs.records[0].getMessage(),
                "openai_web_search_budget_overrun invocation=unavailable "
                "requested_max_tool_calls=8 calls=9 unique_ids=unavailable search=8 "
                "open_page=0 find_in_page=0 other=1 status_completed=9 status_failed=0 "
                "status_incomplete=0 status_in_progress=0 status_searching=0 status_other=0 "
                "echoed_max_tool_calls=unavailable",
            )

    def test_overrun_diagnostics_distinguish_completed_failed_and_incomplete_items(self):
        for last_status in ("completed", "failed", "incomplete", "in_progress", "searching"):
            terminal = web_provider_response()
            call = terminal["output"][0]
            terminal["output"] = [
                *[call | {"id": f"ws_{index}"} for index in range(8)],
                call | {"id": "ws_8", "status": last_status},
                terminal["output"][1],
            ]
            terminal["max_tool_calls"] = 8
            transport = RecordingTransport(
                chunks=(stream_event({"type": "response.completed", "response": terminal}),)
            )
            with (
                self.subTest(last_status=last_status),
                patch.object(openai_provider, "_run_openai_http_transport_process", new=transport),
                self.assertLogs("openai_responses_tools", level="WARNING") as logs,
            ):
                result = openai_provider.handle_web_search(
                    SimpleNamespace(payload=web_request()), ProviderOperationContext()
                )
            WebSearchResponse.from_payload(result)
            self.assertEqual(len(logs.records), 1 if last_status == "completed" else 2)
            if last_status != "completed":
                self.assertIn("openai_web_search_discarded_actions", logs.records[1].getMessage())
            self.assertEqual(len(transport.calls), 1)
            self.assertEqual(transport.calls[0]["body"]["max_tool_calls"], 8)
            message = logs.records[0].getMessage()
            self.assertIn("requested_max_tool_calls=8 calls=9 unique_ids=9", message)
            for status in ("completed", "failed", "incomplete", "in_progress", "searching"):
                expected = (8 if status == "completed" else 0) + int(status == last_status)
                self.assertIn(f" status_{status}={expected}", message)
            self.assertTrue(message.endswith("status_other=0 echoed_max_tool_calls=8"))

    def test_malformed_status_and_echoed_limit_are_never_reflected(self):
        private = "private query URL credential marker"
        malformed_statuses = (None, [], {}, 42, True, private, "x" * 4096)
        limits = (None, [], {"secret": private}, private, True, 8.0, -1, 1_000_001, 0, 8, 1_000_000)
        for status in malformed_statuses:
            for limit in limits:
                terminal = web_provider_response()
                call = terminal["output"][0]
                terminal["output"] = [
                    *[call | {"id": f"ws_{index}"} for index in range(8)],
                    call | {"id": private, "status": status},
                    terminal["output"][1],
                ]
                terminal["max_tool_calls"] = limit
                with (
                    self.subTest(
                        status_type=type(status).__name__, limit_type=type(limit).__name__
                    ),
                    self.assertLogs("openai_responses_tools", level="WARNING") as logs,
                ):
                    openai_responses_tools.report_web_search_budget_overrun(
                        object(), terminal, requested_max_tool_calls=8
                    )
                message = logs.records[0].getMessage()
                expected = (
                    limit if type(limit) is int and 0 <= limit <= 1_000_000 else "unavailable"
                )
                self.assertIn("unique_ids=unavailable", message)
                self.assertIn("status_completed=8", message)
                self.assertTrue(
                    message.endswith(f"status_other=1 echoed_max_tool_calls={expected}")
                )
                self.assertNotIn(private, message)
                self.assertNotIn("x" * 100, message)

    def test_poisoned_status_or_limit_evidence_is_suppressed(self):
        calls = [{"status": "completed", "action": {"type": "search"}} for _ in range(9)]
        for attribute, value in (
            ("status_counts", {"private": "content"}),
            ("status_counts", (9, 0, 0, 0, 0)),
            ("status_counts", ("private", 0, 0, 0, 0, 0)),
            ("status_counts", (True, 8, 0, 0, 0, 0)),
            ("status_counts", (8, 0, 0, 0, 0, 0)),
            ("status_counts", (9, 0, -1, 0, 0, 1)),
            ("echoed_max_tool_calls", "private"),
            ("echoed_max_tool_calls", True),
            ("echoed_max_tool_calls", 1_000_001),
        ):
            evidence = openai_responses_tools._WebSearchBudgetEvidence(
                calls, requested_max_tool_calls=8
            )
            setattr(evidence, attribute, value)
            with self.subTest(attribute=attribute, value_type=type(value).__name__):
                self.assertEqual(openai_responses_tools._web_search_budget_counts(evidence), "")

    def test_poisoned_count_metadata_cannot_escape_closed_log_fields(self) -> None:
        for counts in (
            {"query": "private"},
            (9, "private", 9, 0, 0, 0),
            (True, None, 1, 0, 0, 0),
            (9, None, "private", 0, 0, 0),
            (9, 10, 9, 0, 0, 0),
            (9, 9, 8, 0, 0, 0),
            (1_000_001, None, 1_000_001, 0, 0, 0),
        ):
            evidence = openai_responses_tools._WebSearchBudgetEvidence(
                [], requested_max_tool_calls=8
            )
            evidence.counts = counts
            with self.subTest(counts_type=type(counts).__name__):
                self.assertEqual(openai_responses_tools._web_search_budget_counts(evidence), "")

    def test_web_diagnostics_are_content_free_and_correlated(self) -> None:
        invocation_id = "11111111-1111-4111-8111-111111111111"
        private = "private query, response, URL and credential marker"
        no_sources = web_provider_response()
        no_sources["output"][0]["action"]["sources"] = [{"url": "file:///" + private}]
        no_sources["output"][1]["content"][0].update(text=private, annotations=[])
        cases = (
            (web_provider_response() | {"status": "incomplete"}, "response_not_completed"),
            (web_provider_response() | {"output": []}, "missing_search_call"),
            (no_sources, "missing_public_sources"),
        )
        for terminal, reason in cases:
            transport = RecordingTransport(
                chunks=(
                    stream_event({"type": f"response.{terminal['status']}", "response": terminal}),
                )
            )
            with (
                self.subTest(reason=reason),
                self.assertLogs("openai_responses_tools", level="WARNING") as logs,
                patch.object(openai_provider, "_run_openai_http_transport_process", new=transport),
            ):
                result = openai_provider.handle_web_search(
                    SimpleNamespace(
                        invocation_id=invocation_id, payload=web_request(query=private)
                    ),
                    ProviderOperationContext(),
                )
            self.assertIs(result.code, CapabilityProviderFailureCode.PROVIDER_FAILED)
            self.assertEqual(len(transport.calls), 1)
            self.assertEqual(
                [record.getMessage() for record in logs.records],
                [
                    f"openai_web_search_failure invocation={invocation_id} stage=translation reason={reason}"
                ],
            )
            self.assertNotIn(private, repr(result) + repr(logs.output))

    def test_diagnostics_preserve_typed_transport_failure(self) -> None:
        request = SimpleNamespace(invocation_id="private-id", payload=web_request())
        with (
            patch.object(
                openai_provider,
                "_run_openai_http_transport_process",
                side_effect=OpenAIHttpTransportError("rate_or_quota_limited"),
            ) as transport,
            self.assertLogs("openai_responses_tools", level="WARNING") as logs,
        ):
            result = openai_provider.handle_web_search(request, ProviderOperationContext())
        self.assertIs(result.code, CapabilityProviderFailureCode.RATE_OR_QUOTA_LIMITED)
        self.assertEqual(transport.call_count, 1)
        self.assertEqual(
            logs.records[0].getMessage(),
            "openai_web_search_failure invocation=unavailable stage=transport "
            "reason=rate_or_quota_limited",
        )
        with patch.object(openai_responses_tools._LOGGER, "warning", side_effect=RuntimeError):
            openai_responses_tools.report_web_search_failure(request, ValueError("private body"))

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
            "mixed_unknown_search_call_state": {
                "status": "completed",
                "output": [
                    web_provider_response()["output"][0],
                    web_provider_response()["output"][0] | {"status": "unknown"},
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
