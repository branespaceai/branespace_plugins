from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.tools.web_search_v1 import WebSearchResponse
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from native_tools.fixtures import web_provider_response, web_request
from openai_contract_fixtures import ProviderOperationContext, RecordingTransport, stream_event

import openai_provider
import openai_responses_tools


def _response(calls=9):
    terminal = web_provider_response()
    call, message = terminal["output"]
    terminal["output"] = [*(call | {"id": f"ws_{index}"} for index in range(calls)), message]
    return terminal


class WebSearchBudgetTests(unittest.TestCase):
    def test_default_and_configured_budget_use_one_scoped_connection_and_request(self):
        for settings, expected in (
            ({}, 8),
            ({"web_search_action_budget": 1}, 1),
            ({"web_search_action_budget": 4}, 4),
            ({"web_search_action_budget": 32}, 32),
        ):
            context = ProviderOperationContext(settings=settings)
            transport = RecordingTransport(
                chunks=(stream_event({"type": "response.completed", "response": _response(1)}),)
            )
            with (
                self.subTest(expected=expected),
                patch.object(openai_provider, "_run_openai_http_transport_process", new=transport),
            ):
                result = openai_provider.handle_web_search(
                    SimpleNamespace(payload=web_request()), context
                )
            self.assertEqual(len(context.default_connection_requests), 1)
            self.assertEqual(len(transport.calls), 1)
            body = transport.calls[0]["body"]
            self.assertEqual(body["max_tool_calls"], expected)
            self.assertFalse(body["parallel_tool_calls"])
            self.assertFalse(body["store"])
            WebSearchResponse.from_payload(result)

    def test_invalid_setting_fails_before_secret_or_transport(self):
        for value in (None, True, False, 8.0, "8", 0, -1, 33, [], {}):
            context = ProviderOperationContext(settings={"web_search_action_budget": value})
            context.connection.require_secret = Mock(side_effect=AssertionError("secret read"))
            with (
                self.subTest(value=value),
                patch.object(openai_provider, "_run_openai_http_transport_process") as transport,
                self.assertLogs("openai_responses_tools", level="WARNING") as logs,
            ):
                result = openai_provider.handle_web_search(
                    SimpleNamespace(payload=web_request()), context
                )
            self.assertIsInstance(result, CapabilityProviderFailure)
            context.connection.require_secret.assert_not_called()
            transport.assert_not_called()
            self.assertIn("reason=invalid_action_budget", logs.records[0].getMessage())

    def test_budget_is_captured_before_transport_and_not_reread_for_warning(self):
        context = ProviderOperationContext(settings={"web_search_action_budget": 4})
        terminal = _response()
        terminal["max_tool_calls"] = 32  # Echoed metadata never selects the comparison budget.
        transport = RecordingTransport(
            chunks=(stream_event({"type": "response.completed", "response": terminal}),)
        )

        def mutate_settings(request, **kwargs):
            context.connection.settings["web_search_action_budget"] = 32
            return transport(request, **kwargs)

        invocation_id = "11111111-1111-4111-8111-111111111111"
        with (
            patch.object(
                openai_provider, "_run_openai_http_transport_process", new=mutate_settings
            ),
            self.assertLogs("openai_responses_tools", level="WARNING") as logs,
        ):
            result = openai_provider.handle_web_search(
                SimpleNamespace(payload=web_request(), invocation_id=invocation_id), context
            )
        WebSearchResponse.from_payload(result)
        self.assertEqual(transport.calls[0]["body"]["max_tool_calls"], 4)
        self.assertEqual(len(transport.calls), 1)
        self.assertIn(
            f"invocation={invocation_id} requested_max_tool_calls=4 calls=9", logs.output[0]
        )
        self.assertIn("echoed_max_tool_calls=32", logs.output[0])

    def test_within_configured_budget_has_no_overrun_warning(self):
        transport = RecordingTransport(
            chunks=(stream_event({"type": "response.completed", "response": _response()}),)
        )
        with (
            patch.object(openai_provider, "_run_openai_http_transport_process", new=transport),
            self.assertNoLogs("openai_responses_tools", level="WARNING"),
        ):
            result = openai_provider.handle_web_search(
                SimpleNamespace(payload=web_request()),
                ProviderOperationContext(settings={"web_search_action_budget": 16}),
            )
        WebSearchResponse.from_payload(result)
        self.assertEqual(len(transport.calls), 1)

    def test_overrun_never_bypasses_response_item_answer_or_size_validation(self):
        for invalid in ("response", "item", "message", "text", "oversized", "sources"):
            terminal = _response()
            if invalid == "response":
                terminal["status"] = "incomplete"
            elif invalid == "item":
                terminal["output"][0]["status"] = "unknown"
            elif invalid == "message":
                terminal["output"][-1]["status"] = "incomplete"
            elif invalid == "text":
                terminal["output"][-1]["content"][0]["text"] = None
            elif invalid == "oversized":
                terminal["output"][-1]["content"][0]["text"] = "x" * 262145
            else:
                terminal["output"][-1]["content"][0]["annotations"] = []
                for call in terminal["output"][:-1]:
                    call["action"] = {"type": "search", "sources": []}
            transport = RecordingTransport(
                chunks=(
                    stream_event(
                        {
                            "type": "response.incomplete"
                            if invalid == "response"
                            else "response.completed",
                            "response": terminal,
                        }
                    ),
                )
            )
            with (
                self.subTest(invalid=invalid),
                patch.object(openai_provider, "_run_openai_http_transport_process", new=transport),
                self.assertLogs("openai_responses_tools", level="WARNING") as logs,
            ):
                result = openai_provider.handle_web_search(
                    SimpleNamespace(payload=web_request()), ProviderOperationContext()
                )
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertEqual(len(transport.calls), 1)
            self.assertIn("openai_web_search_budget_overrun", logs.records[0].getMessage())
            self.assertIn("openai_web_search_failure", logs.records[1].getMessage())

    def test_optional_logging_failure_does_not_change_success_or_failure(self):
        for logger_error in (RuntimeError, OSError):
            for completed in (True, False):
                terminal = _response()
                if not completed:
                    terminal["output"][0]["status"] = "unknown"
                transport = RecordingTransport(
                    chunks=(stream_event({"type": "response.completed", "response": terminal}),)
                )
                with (
                    self.subTest(logger_error=logger_error, completed=completed),
                    patch.object(
                        openai_provider, "_run_openai_http_transport_process", new=transport
                    ),
                    patch.object(
                        openai_responses_tools._LOGGER, "warning", side_effect=logger_error
                    ),
                ):
                    result = openai_provider.handle_web_search(
                        SimpleNamespace(payload=web_request()), ProviderOperationContext()
                    )
                self.assertEqual(len(transport.calls), 1)
                if completed:
                    WebSearchResponse.from_payload(result)
                else:
                    self.assertIsInstance(result, CapabilityProviderFailure)
