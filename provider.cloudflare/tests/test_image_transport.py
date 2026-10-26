"""Actual provider handler, HTTP subprocess and bounded image contract; synthetic loopback peer."""

import base64
import json
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from branespace.plugin_api.contracts.tools.image_generate_v2 import ImageGenerationResponse
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from test_http_transport_child import (
    ResponseServer,
    capture_transport_processes,
    loopback_child_program,
)
from test_images import context, generated_response, generation_request, png, vision_request

from cloudflare_provider import api, images, runtime, transport


class ImageTransportTests(unittest.TestCase):
    def test_generation_roundtrip_through_real_child_and_exact_output_contract(self):
        with (
            ResponseServer(body=json.dumps(generated_response()).encode()) as peer,
            ExitStack() as stack,
        ):
            url = peer.url("/image")
            self.configure(stack, url)
            with capture_transport_processes() as processes:
                result = images.handle_image_generate(generation_request("webp"), context())
        parsed = ImageGenerationResponse.from_payload(result)
        self.assertEqual(parsed.payload["image"]["media_type"], "image/webp")
        self.assertEqual(peer.requests, ["/image"])
        body = json.loads(peer.bodies[0])
        self.assertIn("A blue circle", json.dumps(body))
        self.assertNotIn("synthetic", peer.bodies[0].decode())
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())

    def test_vision_roundtrip_sends_material_once_and_does_not_leak_artifact_identity(self):
        raw = {
            "choices": [
                {
                    "message": {"role": "assistant", "content": "Saw the image"},
                    "finish_reason": "stop",
                }
            ]
        }
        request = vision_request()
        with ResponseServer(body=json.dumps(raw).encode()) as peer, ExitStack() as stack:
            url = peer.url("/vision")
            self.configure(stack, url)
            result = runtime.handle_model_infer(request, context())
        self.assertEqual(result["output"][0]["text"], "Saw the image")
        self.assertEqual(peer.requests, ["/vision"])
        self.assertIn(request.payload["input"][1]["data"].encode(), peer.bodies[0])
        self.assertNotIn(request.payload["input"][1]["artifact_id"].encode(), peer.bodies[0])
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )

    def test_redirect_is_not_followed_and_generation_is_not_retried(self):
        with ResponseServer(redirect_path="/private") as peer, ExitStack() as stack:
            self.configure(stack, peer.url("/image"))
            result = images.handle_image_generate(generation_request(), context())
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(peer.requests, ["/image"])

    def configure(self, stack, url):
        guarded = transport._HTTP_TRANSPORT_CHILD_PROGRAM.replace(
            "def require_url(value):\n",
            "def require_url(value):\n    raise ValueError('unsubstituted test destination')\n",
        )
        stack.enter_context(patch.object(transport, "_HTTP_TRANSPORT_CHILD_PROGRAM", guarded))
        stack.enter_context(loopback_child_program(url))
        stack.enter_context(patch.object(api, "endpoint", return_value=url))

    def test_native_binary_image_is_published_as_the_requested_format(self):
        with ResponseServer(body=png()) as peer, ExitStack() as stack:
            self.configure(stack, peer.url("/image"))
            result = images.handle_image_generate(generation_request("jpeg"), context())
        self.assertEqual(result["image"]["media_type"], "image/jpeg")
        self.assertTrue(
            base64.b64decode(result["image"]["data_base64_chunks"][0]).startswith(b"\xff\xd8\xff")
        )
        self.assertEqual(json.loads(peer.bodies[0]), {"prompt": "A blue circle"})
