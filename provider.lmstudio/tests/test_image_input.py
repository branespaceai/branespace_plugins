"""Catalogue vision evidence decides image handling before any disclosure."""

import json
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import MODEL, TEXT_MODEL, artifact, catalog, invocation, llm, request, response

from lmstudio_provider import catalog as discovery
from lmstudio_provider import runtime

NOTICE = "[Image input unavailable for this model.]"


def vision_request(model=MODEL, *, text=True):
    payload = request() | {"model": {"requested_model_id": model}}
    if not text:
        payload["input"] = [{"type": "text", "text": " "}]
    payload["input"].insert(1, artifact())
    return SimpleNamespace(payload=payload)


class ImageInputTests(unittest.TestCase):
    def exercise(self, invocation_request, *, at_preparation, at_dispatch):
        ctx = invocation()
        listings = iter((at_preparation, at_dispatch))
        sent = []

        def chat(*, path, payload=None, **_kwargs):
            sent.append(json.dumps(payload))
            return response(model=payload["model"])

        with ExitStack() as stack:
            stack.enter_context(
                patch.object(discovery, "request_json", side_effect=lambda **_: next(listings))
            )
            stack.enter_context(patch.object(runtime, "request_json", side_effect=chat))
            prepared = runtime.prepare_model_request(invocation_request, ctx)
            custody = NativeModelRequestCustody(prepared)
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = custody.consume
            ctx.consume_prepared_image_fallback = custody.consume_image_fallback
            result = runtime.handle_model_infer(invocation_request, ctx)
            custody.require_consumed()
        encoded = artifact()["data"]
        return sent, encoded, result

    def test_vision_model_receives_the_image_once(self):
        sent, encoded, result = self.exercise(
            vision_request(), at_preparation=catalog(), at_dispatch=catalog()
        )
        self.assertEqual(len(sent), 1)
        self.assertIn(encoded, sent[0])
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )

    def test_model_without_reported_vision_receives_text_and_notice_only(self):
        sent, encoded, result = self.exercise(
            vision_request(TEXT_MODEL), at_preparation=catalog(), at_dispatch=catalog()
        )
        self.assertEqual(len(sent), 1)
        self.assertNotIn(encoded, sent[0])
        self.assertIn(NOTICE, sent[0])
        self.assertEqual(result["output"][0]["text"], "answer")

    def test_vision_lost_after_preparation_uses_only_the_committed_text_alternative(self):
        reloaded = {"models": [llm(vision=False)]}
        sent, encoded, result = self.exercise(
            vision_request(), at_preparation=catalog(), at_dispatch=reloaded
        )
        self.assertEqual(len(sent), 1)
        self.assertNotIn(encoded, sent[0])
        self.assertIn(NOTICE, sent[0])
        self.assertEqual(result["output"][0]["text"], "answer")

    def test_image_only_input_for_a_model_without_vision_is_rejected_unsent(self):
        sent, _, result = self.exercise(
            vision_request(TEXT_MODEL, text=False), at_preparation=catalog(), at_dispatch=catalog()
        )
        self.assertEqual(sent, [])
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(result.code.value, "request_rejected")

    def test_direct_invocation_without_preparation_applies_the_same_evidence(self):
        sent = []

        def chat(*, path, payload=None, **_kwargs):
            sent.append(json.dumps(payload))
            return response(model=payload["model"])

        with (
            patch.object(discovery, "request_json", return_value=catalog()),
            patch.object(runtime, "request_json", side_effect=chat),
        ):
            result = runtime.handle_model_infer(vision_request(TEXT_MODEL), invocation())
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertNotIn(artifact()["data"], sent[0])
        self.assertIn(NOTICE, sent[0])
