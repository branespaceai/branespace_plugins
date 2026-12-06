"""The served model's image evidence decides image handling before any disclosure."""

import json
import unittest
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import artifact, invocation, reads, request, response, server, text_server

from llamacpp_provider import catalog as discovery
from llamacpp_provider import runtime

NOTICE = "[Image input unavailable for this model.]"


def vision_request(*, text=True, media_type="image/png"):
    payload = request()
    if not text:
        payload["input"] = [{"type": "text", "text": " "}]
    payload["input"].insert(1, artifact(media_type))
    return SimpleNamespace(payload=payload)


class ImageInputTests(unittest.TestCase):
    def exercise(self, invocation_request, *, at_preparation, at_dispatch):
        ctx = invocation()
        state = dict(at_preparation)
        sent = []

        def chat(*, path, payload=None, **_kwargs):
            sent.append(json.dumps(payload))
            return response(model=payload["model"])

        with ExitStack() as stack:
            stack.enter_context(patch.object(discovery, "request_json", side_effect=reads(state)))
            stack.enter_context(patch.object(runtime, "request_json", side_effect=chat))
            prepared = runtime.prepare_model_request(invocation_request, ctx)
            state.update(at_dispatch)
            custody = NativeModelRequestCustody(prepared)
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = custody.consume
            ctx.consume_prepared_image_fallback = custody.consume_image_fallback
            result = runtime.handle_model_infer(invocation_request, ctx)
            custody.require_consumed()
        return sent, artifact()["data"], result

    def test_vision_model_receives_the_image_once(self):
        sent, encoded, result = self.exercise(
            vision_request(), at_preparation=server(), at_dispatch=server()
        )
        self.assertEqual(len(sent), 1)
        self.assertIn(encoded, sent[0])
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )

    def test_gif_is_sent_and_webp_is_refused_before_any_read(self):
        sent, _, result = self.exercise(
            vision_request(media_type="image/gif"), at_preparation=server(), at_dispatch=server()
        )
        self.assertIn("data:image/gif;base64,", sent[0])
        with (
            patch.object(discovery, "request_json") as listed,
            patch.object(runtime, "request_json") as send,
        ):
            refused = runtime.handle_model_infer(
                vision_request(media_type="image/webp"), invocation()
            )
        self.assertIsInstance(refused, CapabilityProviderFailure)
        self.assertEqual(refused.code.value, "request_rejected")
        listed.assert_not_called()
        send.assert_not_called()

    def test_model_without_image_input_receives_text_and_notice_only(self):
        sent, encoded, result = self.exercise(
            vision_request(), at_preparation=text_server(), at_dispatch=text_server()
        )
        self.assertEqual(len(sent), 1)
        self.assertNotIn(encoded, sent[0])
        self.assertIn(NOTICE, sent[0])
        self.assertEqual(result["output"][0]["text"], "answer")

    def test_vision_lost_after_preparation_uses_only_the_committed_text_alternative(self):
        sent, encoded, result = self.exercise(
            vision_request(), at_preparation=server(), at_dispatch=text_server()
        )
        self.assertEqual(len(sent), 1)
        self.assertNotIn(encoded, sent[0])
        self.assertIn(NOTICE, sent[0])
        self.assertEqual(result["output"][0]["text"], "answer")

    def test_image_only_input_for_a_model_without_vision_is_rejected_unsent(self):
        sent, _, result = self.exercise(
            vision_request(text=False), at_preparation=text_server(), at_dispatch=text_server()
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
            patch.object(discovery, "request_json", side_effect=reads(text_server())),
            patch.object(runtime, "request_json", side_effect=chat),
        ):
            result = runtime.handle_model_infer(vision_request(), invocation())
        self.assertEqual(result["output"][0]["text"], "answer")
        self.assertNotIn(artifact()["data"], sent[0])
        self.assertIn(NOTICE, sent[0])


if __name__ == "__main__":
    unittest.main()
