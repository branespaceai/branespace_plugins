from __future__ import annotations

import copy
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.contracts.tools.web_search_v1 import WebSearchResponse
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from native_tools.fixtures import web_provider_response, web_request
from openai_contract_fixtures import ProviderOperationContext, RecordingTransport, stream_event

import openai_provider
import openai_responses_tools
from branespace_openai_http_transport import OpenAIHttpTransportError

INVOCATION = "11111111-1111-4111-8111-111111111111"
DISCARDED = ("failed", "incomplete", "in_progress", "searching")


def mixed_response(statuses=DISCARDED):
    terminal = web_provider_response()
    call, message = terminal["output"]
    terminal["output"] = [
        call | {"id": "ws_completed"},
        *(
            call | {"id": f"ws_private_{index}", "status": status}
            for index, status in enumerate(statuses)
        ),
        message,
    ]
    return terminal


class CompletedWebActionsTests(unittest.TestCase):
    def invoke(self, terminal, *, event_type="response.completed"):
        transport = RecordingTransport(
            chunks=(stream_event({"type": event_type, "response": terminal}),)
        )
        with (
            patch.object(openai_provider, "_run_openai_http_transport_process", new=transport),
            patch.object(openai_responses_tools._LOGGER, "warning") as logger,
        ):
            result = openai_provider.handle_web_search(
                SimpleNamespace(payload=web_request(), invocation_id=INVOCATION),
                ProviderOperationContext(),
            )
        self.assertEqual(len(transport.calls), 1)
        self.assertEqual(transport.calls[0]["body"]["max_tool_calls"], 8)
        return result, [call.args[0] % call.args[1:] for call in logger.call_args_list]

    def test_eight_completed_and_one_searching_preserve_validated_answer_without_replay(self):
        terminal = web_provider_response()
        call, message = terminal["output"]
        kinds = ["search"] * 5 + ["open_page"] * 3 + ["find_in_page"]
        terminal["output"] = [
            call
            | {
                "id": f"ws_private_{index}",
                "status": "searching" if index == 8 else "completed",
                "action": {"type": kind, "url": "https://private.invalid"},
            }
            for index, kind in enumerate(kinds)
        ] + [message]
        terminal["max_tool_calls"] = 8
        original = copy.deepcopy(terminal)
        result, logs = self.invoke(terminal)
        self.assertEqual(
            WebSearchResponse.from_payload(result).answer, message["content"][0]["text"]
        )
        self.assertEqual(terminal, original)
        self.assertIn("calls=9", logs[0])
        self.assertEqual(
            logs[1],
            f"openai_web_search_discarded_actions invocation={INVOCATION} completed=8 "
            "discarded=1 failed=0 incomplete=0 in_progress=0 searching=1",
        )
        self.assertNotIn("private", repr(logs))
        self.assertNotIn("provider_failed", repr(result))

    def test_known_unsuccessful_actions_never_supply_result_sources(self):
        terminal = mixed_response()
        terminal["output"][0]["action"] = {"type": "search", "sources": []}
        for call in terminal["output"][1:-1]:
            call["action"] = {
                "type": "open_page",
                "url": "https://discarded.invalid/open",
                "sources": [{"type": "url", "url": "https://discarded.invalid/source"}],
            }
        result, logs = self.invoke(terminal)
        response = WebSearchResponse.from_payload(result)
        self.assertTrue(response.sources)
        self.assertNotIn("discarded.invalid", repr(response.sources))
        self.assertEqual(
            logs,
            [
                f"openai_web_search_discarded_actions invocation={INVOCATION} completed=1 "
                "discarded=4 failed=1 incomplete=1 in_progress=1 searching=1"
            ],
        )

    def test_only_unsuccessful_sources_cannot_make_an_answer_valid(self):
        terminal = mixed_response()
        terminal["output"][0]["action"] = {"type": "search", "sources": []}
        terminal["output"][-1]["content"][0]["annotations"] = []
        result, logs = self.invoke(terminal)
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertIn("reason=missing_public_sources", logs[0])
        self.assertFalse(any("discarded_actions" in log for log in logs))

    def test_malformed_or_unknown_action_status_remains_failure(self):
        for status in (None, True, 1, [], {}, "unknown", "private provider detail"):
            with self.subTest(status=type(status).__name__):
                result, logs = self.invoke(mixed_response((status,)))
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertIn("reason=search_not_completed", logs[0])
                self.assertFalse(any("discarded_actions" in log for log in logs))
                self.assertNotIn("private provider detail", repr(logs))

    def test_no_completed_action_or_valid_final_answer_remains_failure(self):
        for invalid in ("no_completed", "no_answer", "message", "text", "sources", "envelope"):
            terminal = mixed_response()
            if invalid == "no_completed":
                terminal["output"][0]["status"] = "searching"
            elif invalid == "no_answer":
                terminal["output"].pop()
            elif invalid == "message":
                terminal["output"][-1]["status"] = "incomplete"
            elif invalid == "text":
                terminal["output"][-1]["content"][0]["text"] = None
            elif invalid == "sources":
                terminal["output"][-1]["content"][0]["annotations"] = []
                for call in terminal["output"][:-1]:
                    call["action"] = {"type": "search", "sources": []}
            else:
                terminal["status"] = "incomplete"
            with self.subTest(invalid=invalid):
                result, logs = self.invoke(
                    terminal,
                    event_type="response.incomplete"
                    if invalid == "envelope"
                    else "response.completed",
                )
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertFalse(any("discarded_actions" in log for log in logs))

    def test_incomplete_stream_event_cannot_wrap_a_completed_response(self):
        result, logs = self.invoke(mixed_response(), event_type="response.incomplete")
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertIn("reason=invalid_stream", logs[0])
        self.assertFalse(any("discarded_actions" in log for log in logs))

    def test_timeout_after_response_bytes_is_never_salvaged_or_replayed(self):
        def timeout(_request, *, on_chunk, **_kwargs):
            on_chunk(stream_event({"type": "response.completed", "response": mixed_response()}))
            raise OpenAIHttpTransportError("timeout")

        with (
            patch.object(
                openai_provider, "_run_openai_http_transport_process", side_effect=timeout
            ) as transport,
            patch.object(openai_responses_tools._LOGGER, "warning") as logger,
        ):
            result = openai_provider.handle_web_search(
                SimpleNamespace(payload=web_request()), ProviderOperationContext()
            )
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(result.code.value, "timeout")
        self.assertEqual(transport.call_count, 1)
        self.assertEqual(logger.call_count, 1)
        self.assertEqual(logger.call_args.args[3], "timeout")

    def test_discard_logging_failure_does_not_change_validated_success(self):
        transport = RecordingTransport(
            chunks=(
                stream_event(
                    {
                        "type": "response.completed",
                        "response": mixed_response(),
                    }
                ),
            )
        )
        with (
            patch.object(openai_provider, "_run_openai_http_transport_process", new=transport),
            patch.object(openai_responses_tools._LOGGER, "warning", side_effect=OSError),
        ):
            result = openai_provider.handle_web_search(
                SimpleNamespace(payload=web_request()), ProviderOperationContext()
            )
        WebSearchResponse.from_payload(result)
        self.assertEqual(len(transport.calls), 1)
