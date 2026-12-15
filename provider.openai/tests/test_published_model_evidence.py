from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from openai_contract_fixtures import RecordingRegistrationContext, model_request
from test_function_tools import native_call, native_response, tool_fields

import openai_provider
from openai_function_tools import TOOL_CONTRACTS, decode_response, parse_request
from openai_provider import model_evidence
from scripts.refresh_model_cards import card_facts, generate

CARD = b"""# Finch
Model ID: `finch`
The `daily` alias routes requests to Finch.
Reasoning.effort supports: none, low, and medium.

## Model details
- Default snapshot: `finch-r2`
- Input modalities: text, image
- Output modalities: text

## Endpoints
| Responses | `v1/responses` | Supported |

## Snapshots
- `finch-r1`
- `finch-r2`

## Supported features
- function_calling
- structured_outputs

## Supported tools
- web_search
"""
QUERY = {
    "schema_id": "agent.tool.provider_options.query.v2",
    "schema_version": 2,
    "requested_model_id": None,
    "max_options": 256,
}


class PublishedModelEvidenceTests(unittest.TestCase):
    def install_card(self, content: bytes):
        index = b"- [Finch](/api/docs/models/finch.md)"
        cards = generate({"all": index, "finch": content}.__getitem__)
        self.assertEqual(cards["finch"]["source_sha256"], hashlib.sha256(content).hexdigest())
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        package = Path(directory.name)
        (package / "model_cards.json").write_text(json.dumps(cards))
        self.enterContext(patch.object(model_evidence, "files", return_value=package))
        model_evidence.model_cards.cache_clear()
        self.addCleanup(model_evidence.model_cards.cache_clear)

    def test_input_support_uses_the_published_card_for_the_exact_requested_model(self):
        def option(model):
            query = SimpleNamespace(
                requested_model_id=model, max_options=1, include_input_support=True
            )
            return openai_provider.resolve_openai_inference_options(query, object())["options"][0]

        self.install_card(CARD)
        self.assertIs(option("daily")["supports_image_input"], True)
        self.assertNotIn("supports_image_input", option("unverified-model"))
        self.install_card(CARD.replace(b"Input modalities: text, image", b"Input modalities: text"))
        self.assertIs(option("daily")["supports_image_input"], False)

    def test_new_published_model_drives_registration_selection_and_exact_response_validation(self):
        self.assertEqual(model_evidence.connected_response_ids("daily", contextual=True), ())
        self.install_card(CARD)
        context = RecordingRegistrationContext()
        openai_provider.register(context)
        self.assertEqual(
            {
                (f.payload["model_id"], f.payload["contract_id"])
                for f in context.tool_compatibilities
            },
            {
                (name, contract)
                for name in ("finch", "daily", "finch-r2")
                for contract, _ in TOOL_CONTRACTS
            },
        )
        query = openai_provider.resolve_openai_web_search_options(QUERY, object())
        self.assertEqual(
            {item["model_id"] for item in query["options"] if item["availability"] == "unverified"},
            {"finch", "daily", "finch-r2"},
        )
        self.assertFalse(
            openai_provider.resolve_openai_image_generation_options(QUERY, object())["options"]
        )
        payload = model_request("Hello", model_id="daily") | tool_fields()
        self.assertEqual(parse_request(payload)[0]["model"]["requested_model_id"], "daily")
        for returned, allowed in (("finch-r2", True), ("finch-r1", False), ("daily-latest", False)):
            raw = json.dumps(native_response([native_call()]) | {"model": returned}).encode()
            self.assertEqual(
                decode_response(raw, expected_model_id="daily").payload["response_kind"],
                "tool_proposal" if allowed else "malformed_proposal",
            )
        self.assertEqual(
            model_evidence.connected_response_ids("finch-r2", contextual=True), ("finch-r2",)
        )

    def test_incomplete_or_contradictory_card_cannot_confirm_the_connected_contract(self):
        for content in (
            CARD.replace(b"- structured_outputs", b""),
            CARD.replace(b"- function_calling", b""),
        ):
            facts = card_facts("finch", content)
            with (
                self.subTest(facts=facts),
                patch.object(
                    model_evidence, "model_cards", return_value={"finch": ("finch", facts)}
                ),
            ):
                self.assertFalse(model_evidence.connected_response_ids("finch", contextual=False))
                self.assertFalse(
                    model_evidence.connected_response_ids("finch", contextual=False, prepared=True)
                )
        self.install_card(CARD.replace(b"Reasoning.effort supports: none, low, and medium.", b""))
        self.assertTrue(model_evidence.connected_response_ids("finch", contextual=True))
        self.assertEqual(model_evidence.reasoning_options("finch", "none"), {})
        self.install_card(CARD.replace(b"Input modalities: text, image", b"Input modalities: text"))
        self.assertTrue(model_evidence.connected_response_ids("finch", contextual=False))
        self.assertFalse(model_evidence.connected_response_ids("finch", contextual=True))
        self.assertFalse(
            model_evidence.connected_response_ids("finch", contextual=True, prepared=True)
        )

    def test_only_explicit_endpoint_exclusion_removes_an_account_candidate(self):
        known = CARD.replace(b"| Supported |", b"| Not supported |")
        facts = card_facts("finch", known)
        with patch.object(model_evidence, "model_cards", return_value={"finch": ("finch", facts)}):
            for read in (
                openai_provider.resolve_openai_image_generation_options,
                openai_provider.resolve_openai_web_search_options,
            ):
                self.assertEqual(
                    read(QUERY | {"requested_model_id": "finch"}, None)["options"][0][
                        "availability"
                    ],
                    "unavailable",
                )
                self.assertEqual(
                    read(QUERY | {"requested_model_id": "brand-new"}, None)["options"][0][
                        "availability"
                    ],
                    "unverified",
                )
        self.assertIsNone(card_facts("finch", CARD.replace(b"| Supported |", b"| Unknown |")))
        self.assertIsNone(card_facts("other", CARD))
