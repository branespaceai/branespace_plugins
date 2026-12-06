"""Estimate-only preparation binds the exact routed request; no Hugging Face request is made."""

import base64
import hashlib
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from branespace.plugin_api.model_context import (
    TokenCountKind,
    native_request_bytes,
    parse_model_context_facts,
)
from fixtures import (
    MIXED_MODEL,
    MODEL,
    MODELS_URL,
    TEXT_MODEL,
    TOOL_MODEL,
    artifact,
    connection,
    context,
    entry,
    listed,
    models,
    request,
    row,
    tool_request,
    transport_answer,
)
from test_structured import request as structured_request

from huggingface_provider import api, catalog
from huggingface_provider import context as accounting
from huggingface_provider.api import HuggingFaceProviderError
from huggingface_provider.transport import HuggingFaceHttpTransportError

NOTICE = {"type": "text", "text": "[Image input unavailable for this model.]"}
QUERY = SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=256)


def prepare(payload=None, *, value=None, **settings):
    payload = request() if payload is None else payload
    with patch.object(
        api,
        "run_huggingface_http_transport_process",
        return_value=transport_answer(listed() if value is None else value),
    ) as send:
        prepared = accounting.prepare_model_request(
            SimpleNamespace(payload=payload), context(connection(**settings))
        )
    return prepared, send


def catalog_listing(value):
    with patch.object(
        api, "run_huggingface_http_transport_process", return_value=transport_answer(value)
    ):
        return catalog.resolve_account_catalog(QUERY, context())["models"]


def with_image(model, *, text=True):
    # Core requires a text block; a blank one leaves nothing for a text-only model.
    payload = request(model=model) if text else request((" ",), model=model)
    image = artifact()
    payload["input"].append(image)
    return payload, image


def structured_for(model):
    payload = structured_request()
    payload["model"] = {"requested_model_id": model}
    return payload


class ContextTests(unittest.TestCase):
    def test_text_estimate_is_native_byte_size_with_the_smallest_listed_limits(self):
        prepared, send = prepare()
        self.assertEqual(send.call_count, 1)
        outgoing = send.call_args.args[0]
        self.assertEqual((outgoing.get_method(), outgoing.full_url), ("GET", MODELS_URL))
        native = native_request_bytes(prepared.native_request)
        self.assertEqual(prepared.measurement.kind, TokenCountKind.ESTIMATED)
        self.assertEqual(prepared.measurement.input_tokens, len(native))
        self.assertEqual(prepared.measurement.method, accounting.ACCOUNTING_METHOD)
        self.assertEqual(prepared.facts.context_window_tokens, 262144)
        self.assertEqual(prepared.facts.output_token_limit, 65536)
        self.assertIsNone(prepared.facts.model_revision)
        prepared.measurement.require_request(native)
        prepared.require_core_request(request())

    def test_a_pin_prepares_with_that_providers_limits_and_keeps_the_suffix(self):
        for model, limits in (
            (MIXED_MODEL, (24000, 8192)),
            (MIXED_MODEL + ":fastest", (24000, 8192)),
            (MIXED_MODEL + ":akashml", (131072, 128000)),
        ):
            with self.subTest(model=model):
                prepared, _ = prepare(request(model=model))
                self.assertEqual(
                    (prepared.facts.context_window_tokens, prepared.facts.output_token_limit),
                    limits,
                )
                self.assertEqual(prepared.native_request["model"], model)

    def test_the_catalog_and_preparation_count_every_listed_providers_limits(self):
        # A provider in error now may serve the request once it recovers, so its
        # smaller limits count for an unpinned ID; a pinned live one keeps its own.
        value = models(
            row(
                MODEL,
                entry("fast", context_length=200000, max_completion_tokens=50000),
                entry("down", status="error", context_length=24000, max_completion_tokens=8192),
            )
        )
        listing = catalog_listing(value)
        self.assertEqual([item["model_id"] for item in listing], [MODEL])
        for model, limits in (
            (MODEL, (24000, 8192)),
            (MODEL + ":cheapest", (24000, 8192)),
            (MODEL + ":fast", (200000, 50000)),
        ):
            with self.subTest(model=model):
                prepared, _ = prepare(request(model=model), value=value)
                self.assertEqual(
                    (prepared.facts.context_window_tokens, prepared.facts.output_token_limit),
                    limits,
                )
        # The catalog reports exactly the facts the unpinned ID prepares with...
        unpinned, _ = prepare(request(), value=value)
        self.assertEqual(parse_model_context_facts(listing[0]["context_facts"]), unpinned.facts)
        # ...and which provider is live does not move them.
        swapped = models(
            row(
                MODEL,
                entry("fast", status="error", context_length=200000, max_completion_tokens=50000),
                entry("down", context_length=24000, max_completion_tokens=8192),
            )
        )
        flipped, _ = prepare(request(), value=swapped)
        self.assertEqual(flipped.facts, unpinned.facts)
        self.assertEqual(catalog_listing(swapped), listing)
        # An unpinned ID still needs a live provider to be listed or prepared.
        nothing_live = models(row(MODEL, entry("down", status="error")))
        self.assertEqual(catalog_listing(nothing_live), ())
        with self.assertRaises(HuggingFaceHttpTransportError) as raised:
            prepare(request(), value=nothing_live)
        self.assertEqual(raised.exception.failure_code, "provider_unavailable")

    def test_image_bytes_stay_in_the_request_and_only_the_reserve_is_counted(self):
        payload, image = with_image(MODEL)
        first, _ = prepare(payload)
        second, _ = prepare(payload, image_token_estimate=3000)
        override, _ = prepare(payload, image_token_estimates=json.dumps({MODEL: 50}))
        self.assertIn(image["data"], native_request_bytes(first.native_request).decode())
        self.assertEqual(
            second.measurement.input_tokens - first.measurement.input_tokens, 3000 - 10549
        )
        self.assertEqual(
            first.measurement.input_tokens - override.measurement.input_tokens, 10549 - 50
        )
        self.assertEqual(first.native_request, second.native_request)
        # Overrides match the exact ID, suffix included.
        pinned, _ = with_image(TOOL_MODEL + ":together")
        exact, _ = prepare(pinned, image_token_estimates=json.dumps({TOOL_MODEL: 50}))
        default, _ = prepare(pinned)
        self.assertEqual(exact.measurement.input_tokens, default.measurement.input_tokens)
        # Encoded image size is transport bytes, not image tokens.
        content = b"synthetic-image-bytes" * 2000
        large = artifact() | {
            "content_object_id": hashlib.sha256(content).hexdigest(),
            "size_bytes": len(content),
            "data": base64.b64encode(content).decode(),
        }
        bigger = request()
        bigger["input"].append(large)
        heavy, _ = prepare(bigger)
        self.assertEqual(heavy.measurement.input_tokens, first.measurement.input_tokens)
        self.assertGreater(
            len(native_request_bytes(heavy.native_request)),
            len(native_request_bytes(first.native_request)) + 40000,
        )

    def test_a_model_listed_without_image_input_gets_the_notice_and_no_image_bytes(self):
        for model in (TEXT_MODEL, MIXED_MODEL):
            payload, image = with_image(model)
            with self.subTest(model=model):
                prepared, _ = prepare(payload)
                sent = native_request_bytes(prepared.native_request)
                self.assertNotIn(image["data"].encode(), sent)
                parts = prepared.native_request["messages"][0]["content"]
                self.assertEqual(parts[-1], NOTICE)
                self.assertEqual(prepared.measurement.input_tokens, len(sent))
                prepared.measurement.require_request(sent)
        # With no text left, nothing is prepared and nothing is sent.
        payload, _ = with_image(TEXT_MODEL, text=False)
        with self.assertRaises(HuggingFaceHttpTransportError) as raised:
            prepare(payload)
        self.assertEqual(raised.exception.failure_code, "request_rejected")

    def test_tool_preparation_needs_every_provider_in_the_route_to_report_tools(self):
        prepared, _ = prepare(tool_request())
        self.assertEqual(prepared.native_request["tools"][0]["function"]["name"], "tool_0001")
        # Two of the seven live providers report no tool support.
        with self.assertRaises(HuggingFaceHttpTransportError) as raised:
            prepare(tool_request(model=MIXED_MODEL))
        self.assertEqual(raised.exception.failure_code, "request_rejected")
        pinned, _ = prepare(tool_request(model=MIXED_MODEL + ":akashml"))
        self.assertEqual(pinned.native_request["tool_choice"], "auto")

    def test_structured_format_stays_only_if_the_whole_route_reports_structured_output(self):
        kept, _ = prepare(structured_for(TOOL_MODEL))
        self.assertEqual(kept.native_request["response_format"]["type"], "json_schema")
        # Qwen/Qwen3-32B: tenstorrent reports no structured output; deepinfra does.
        dropped, _ = prepare(structured_for("Qwen/Qwen3-32B"))
        self.assertNotIn("response_format", dropped.native_request)
        self.assertEqual(dropped.native_request["messages"][0]["role"], "system")
        self.assertEqual(
            dropped.measurement.input_tokens, len(native_request_bytes(dropped.native_request))
        )
        pinned, _ = prepare(structured_for("Qwen/Qwen3-32B:deepinfra"))
        self.assertIn("response_format", pinned.native_request)

    def test_features_count_every_listed_provider_and_a_pin_keeps_its_own(self):
        # A provider in error now may serve the round once it recovers, so its
        # missing tool and structured-output support counts for an unpinned ID.
        def listing(able, lacking):
            return models(
                row(
                    MODEL,
                    entry("able", status=able),
                    entry(
                        "lacking",
                        status=lacking,
                        supports_tools=False,
                        supports_structured_output=None,
                    ),
                )
            )

        # Swapping which provider is live changes nothing.
        for able, lacking in (("live", "error"), ("error", "live")):
            for model in (MODEL, MODEL + ":fastest"):
                with self.subTest(model=model, able=able, lacking=lacking):
                    with self.assertRaises(HuggingFaceHttpTransportError) as raised:
                        prepare(tool_request(model=model), value=listing(able, lacking))
                    self.assertEqual(raised.exception.failure_code, "request_rejected")
                    dropped, _ = prepare(structured_for(model), value=listing(able, lacking))
                    self.assertNotIn("response_format", dropped.native_request)
        # A pinned provider keeps its own features.
        value = listing("live", "error")
        pinned, _ = prepare(tool_request(model=MODEL + ":able"), value=value)
        self.assertEqual(pinned.native_request["tool_choice"], "auto")
        kept, _ = prepare(structured_for(MODEL + ":able"), value=value)
        self.assertEqual(kept.native_request["response_format"]["type"], "json_schema")
        with self.assertRaises(HuggingFaceHttpTransportError) as raised:
            prepare(tool_request(model=MODEL + ":lacking"), value=listing("error", "live"))
        self.assertEqual(raised.exception.failure_code, "request_rejected")

    def test_missing_model_invalid_settings_and_transport_failures_never_downgrade(self):
        for model, code in (
            ("unlisted-lab/model", "resource_unavailable"),
            (MODEL + ":absent", "resource_unavailable"),
        ):
            with (
                self.subTest(model=model),
                self.assertRaises(HuggingFaceHttpTransportError) as raised,
            ):
                prepare(request(model=model))
            self.assertEqual(raised.exception.failure_code, code)
        with (
            patch.object(
                api,
                "run_huggingface_http_transport_process",
                side_effect=HuggingFaceHttpTransportError("authentication_failed"),
            ),
            self.assertRaises(HuggingFaceHttpTransportError) as raised,
        ):
            accounting.prepare_model_request(SimpleNamespace(payload=request()), context())
        self.assertEqual(raised.exception.failure_code, "authentication_failed")
        payload, _ = with_image(MODEL)
        for settings in (
            {"image_token_estimate": 0},
            {"image_token_estimate": True},
            {"image_token_estimates": "[]"},
            {"image_token_estimates": '{"a":1,"a":2}'},
            {"image_token_estimates": json.dumps({MODEL: -1})},
        ):
            with self.subTest(settings=settings), self.assertRaises(HuggingFaceProviderError):
                prepare(payload, **settings)
        with self.assertRaises(HuggingFaceProviderError):
            prepare(base_url="https://proxy.invalid")

    def test_an_unanswered_list_read_during_preparation_is_unavailable(self):
        # Nothing has been dispatched, so the outcome is definite, never timeout.
        for failure in ("timeout", "transport_failed"):
            with (
                self.subTest(failure=failure),
                patch.object(
                    catalog, "request_json", side_effect=HuggingFaceHttpTransportError(failure)
                ),
                self.assertRaises(HuggingFaceHttpTransportError) as raised,
            ):
                accounting.prepare_model_request(SimpleNamespace(payload=request()), context())
            self.assertEqual(raised.exception.failure_code, "provider_unavailable")

    def test_a_list_that_does_not_decode_is_unavailable_unless_framing_proved_its_end(self):
        # A list that only the connection's close ended may have been cut. It is
        # read before anything is sent, so that is provider_unavailable. A framed
        # list that does not decode fails closed; a whole unframed list is used.
        whole = json.dumps(listed()).encode()
        core = SimpleNamespace(payload=request())
        for answer, failure in (
            (transport_answer(whole[:-1], end_proven=False), HuggingFaceHttpTransportError),
            (transport_answer(whole[:-1]), HuggingFaceProviderError),
        ):
            with (
                self.subTest(end_proven=answer.end_proven),
                patch.object(api, "run_huggingface_http_transport_process", return_value=answer),
                self.assertRaises(failure) as raised,
            ):
                accounting.prepare_model_request(core, context())
            if failure is HuggingFaceHttpTransportError:
                self.assertEqual(raised.exception.failure_code, "provider_unavailable")
        answer = transport_answer(whole, end_proven=False)
        with patch.object(api, "run_huggingface_http_transport_process", return_value=answer):
            prepared = accounting.prepare_model_request(core, context())
        framed, _ = prepare()
        self.assertEqual(
            (prepared.native_request, prepared.facts), (framed.native_request, framed.facts)
        )


if __name__ == "__main__":
    unittest.main()
