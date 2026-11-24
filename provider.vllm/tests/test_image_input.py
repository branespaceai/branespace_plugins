import json
import unittest
from contextlib import ExitStack
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

from branespace.app.services.governance.connection_context.native_model import (
    NativeModelRequestCustody,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from test_protocol import MODEL, artifact, request, response
from test_runtime import context

from vllm_provider import context as accounting
from vllm_provider import discovery, runtime, transport
from vllm_provider.protocol import native_request


def vision_request():
    payload = request()
    payload["input"].insert(1, artifact())
    return SimpleNamespace(payload=payload)


class ImageInputTests(unittest.TestCase):
    def exercise(self, *, reject=None):
        invocation, ctx = vision_request(), context()
        encoded = next(
            part["data"] for part in invocation.payload["input"] if part["type"] == "artifact"
        )
        counts, sent = [], []

        def exchange(*, path, payload=None, **kwargs):
            if path == "v1/models":
                return {"data": [{"id": MODEL, "root": "fixture", "max_model_len": 65536}]}
            has_image = encoded in json.dumps(payload)
            if path == "tokenize":
                counts.append(has_image)
                if has_image and reject == "count":
                    raise transport.VllmImageInputUnsupported("request_rejected")
                tokens = 120 if has_image else 12
                return {"count": tokens, "max_model_len": 65536}
            sent.append(payload)
            if has_image and reject == "generation":
                raise transport.VllmImageInputUnsupported("request_rejected")
            if has_image and reject == "bad_image":
                raise transport.VllmHttpTransportError("request_rejected")
            return response()

        with ExitStack() as stack:
            stack.enter_context(patch.object(runtime, "request_json", side_effect=exchange))
            stack.enter_context(patch.object(discovery, "request_json", side_effect=exchange))
            stack.enter_context(patch.object(accounting, "request_json", side_effect=exchange))
            prepared = runtime.prepare_model_request(invocation, ctx)
            custody = NativeModelRequestCustody(prepared)
            ctx.model_request_prepared = True
            ctx.consume_prepared_model_request = custody.consume
            ctx.consume_prepared_image_fallback = custody.consume_image_fallback
            result = runtime.handle_model_infer(invocation, ctx)
            custody.require_consumed()
        bodies = [json.dumps(body) for body in sent]
        return counts, bodies, encoded, result

    def test_supported_image_reaches_the_model_once(self):
        counts, sent, encoded, result = self.exercise()
        self.assertEqual(len(sent), 1)
        self.assertIn(encoded, sent[0])
        self.assertTrue(result["output"][0]["text"])
        self.assertEqual(
            result["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )

    def test_only_a_definitive_generation_refusal_uses_the_measured_text(self):
        counts, sent, encoded, result = self.exercise(reject="generation")
        self.assertEqual(len(sent), 2)
        self.assertIn(encoded, sent[0])
        self.assertNotIn(encoded, sent[1])
        self.assertIn("[Image input unavailable for this model.]", sent[1])
        self.assertTrue(result["output"][0]["text"])
        self.assertEqual(counts, [True, False])

        _, sent, _, result = self.exercise(reject="bad_image")
        self.assertEqual(len(sent), 1)
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertEqual(result.code.value, "request_rejected")

    def test_a_definitive_counter_refusal_selects_text_before_the_first_inference(self):
        counts, sent, encoded, result = self.exercise(reject="count")
        self.assertEqual(counts, [True, False])
        self.assertEqual(len(sent), 1)
        self.assertNotIn(encoded, sent[0])
        self.assertTrue(result["output"][0]["text"])


class NativeImageErrorTests(unittest.TestCase):
    path = "/v1/chat/completions"
    refusal = {
        "object": "error",
        "type": "BadRequestError",
        "code": 400,
        "message": "This model does not support multi-modal inputs",
    }

    def test_child_returns_only_a_typed_refusal_for_this_image_request(self):
        from test_transport import server

        raw = json.dumps(self.refusal).encode()
        native = native_request(vision_request().payload)[1]
        with server(status=400, body=raw) as peer:
            url = peer.url(self.path)
            request = Request(url, data=json.dumps(native).encode())
            with self.assertRaises(transport.VllmImageInputUnsupported) as raised:
                transport.run_vllm_http_transport_process(request, timeout=3)
        self.assertEqual(raised.exception.failure_code, "request_rejected")
        self.assertNotIn("image", str(raised.exception).lower())
        self.assertEqual(len(peer.requests), 1)

    def test_malformed_images_and_unrelated_errors_cannot_authorize_fallback(self):
        namespace = {}
        program = transport._HTTP_TRANSPORT_CHILD_PROGRAM.replace("raise SystemExit(main())", "")
        exec(compile(program, "transport_child", "exec"), namespace)
        classify = namespace["rejects_model_image_input"]
        url = "https://example.invalid" + self.path
        native = native_request(vision_request().payload)[1]
        accepted = json.dumps(self.refusal).encode()
        for code, target, body, error_body in (
            (403, url, native, accepted),
            (429, url, native, accepted),
            (400, url + "/generate-image", native, accepted),
            (400, url, {}, accepted),
            (400, url, native, b"private response"),
            (400, url, native, accepted + b" " * 4096),
            (
                400,
                url,
                native,
                accepted.replace(b"does not support", b"could not decode")
                .replace(b"only supported", b"invalid")
                .replace(b"is not enabled", b"is malformed"),
            ),
        ):
            with self.subTest(status=code, endpoint=target):
                request = Request(target, data=json.dumps(body).encode())
                with HTTPError(target, code, "", {}, BytesIO(error_body)) as error:
                    self.assertFalse(classify(error, request, request.data))
