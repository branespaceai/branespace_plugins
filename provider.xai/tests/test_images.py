"""One-image generation through image.generate.v2 with synthetic xAI-shaped replies."""

import base64
import builtins
import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.tools.image_generate_v2 import ImageGenerationResponse
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from fixtures import IMAGE_MODEL, MODEL, UNLISTED, connection, context, image_response, raster
from PIL import Image

from xai_provider import api, images, transport
from xai_provider.api import IMAGE_PROVIDER_ID


def generation(suffix="png", model=IMAGE_MODEL):
    return SimpleNamespace(
        payload={
            "schema_version": 2,
            "prompt": "A blue circle",
            "display_name": "private-circle." + suffix,
            "model": {"requested_model_id": model},
        }
    )


def query(model):
    return {
        "schema_id": "agent.tool.provider_options.query.v2",
        "schema_version": 2,
        "requested_model_id": model,
        "max_options": 1,
    }


class GenerationTests(unittest.TestCase):
    def generate(self, raw, *, request=None, ctx=None):
        with patch.object(images, "request_json", return_value=raw) as send:
            result = images.handle_image_generate(
                generation() if request is None else request, context() if ctx is None else ctx
            )
        return result, send

    def test_one_inline_square_image_is_requested_and_converted_to_the_named_format(self):
        for suffix, media, codec in (
            ("png", "image/png", "PNG"),
            ("jpg", "image/jpeg", "JPEG"),
            ("webp", "image/webp", "WEBP"),
        ):
            with self.subTest(suffix=suffix):
                result, send = self.generate(image_response(), request=generation(suffix))
                parsed = ImageGenerationResponse.from_payload(result)
                self.assertEqual(parsed.media_type, media)
                self.assertEqual(parsed.display_name, "private-circle." + suffix)
                with Image.open(io.BytesIO(parsed.content)) as image:
                    self.assertEqual(image.format, codec)
                self.assertEqual(result["provider_trace"]["provider_id"], IMAGE_PROVIDER_ID)
                send.assert_called_once()
                self.assertEqual(send.call_args.kwargs["path"], "/images/generations")
                self.assertEqual(
                    send.call_args.kwargs["payload"],
                    {
                        "model": IMAGE_MODEL,
                        "prompt": "A blue circle",
                        "n": 1,
                        "response_format": "b64_json",
                        "aspect_ratio": "1:1",
                        "resolution": "1k",
                    },
                )
                self.assertNotIn("private-circle", json.dumps(send.call_args.kwargs["payload"]))

    def test_every_name_core_accepts_settles_its_format_before_the_request(self):
        for name, media, codec in (
            (".png", "image/png", "PNG"),
            ("Photo.JPG", "image/jpeg", "JPEG"),
            ("..webp", "image/webp", "WEBP"),
            ("x..JPEG", "image/jpeg", "JPEG"),
        ):
            with self.subTest(name=name):
                request = generation()
                request.payload["display_name"] = name
                result, send = self.generate(image_response(), request=request)
                parsed = ImageGenerationResponse.from_payload(result)
                self.assertEqual((parsed.display_name, parsed.media_type), (name, media))
                with Image.open(io.BytesIO(parsed.content)) as image:
                    self.assertEqual(image.format, codec)
                send.assert_called_once()
        for name in ("x.gif", "png", "x.png.txt"):
            with self.subTest(name=name), self.assertRaises(api.XaiProviderError):
                images.output_format(name)

    def test_transparent_png_output_is_flattened_only_for_a_jpeg_request(self):
        content = raster("PNG", color=(0, 0, 255, 0), mode="RGBA")
        result, _ = self.generate(
            image_response(content, mime_type="image/png"), request=generation("jpg")
        )
        self.assertEqual(ImageGenerationResponse.from_payload(result).media_type, "image/jpeg")
        kept, _ = self.generate(image_response(content, mime_type="image/png"))
        self.assertEqual(ImageGenerationResponse.from_payload(kept).content, content)

    def test_bad_generation_never_succeeds_or_retries(self):
        jpeg = raster()
        cases = [
            {},
            {"data": []},
            {"data": [image_response()["data"][0]] * 2},
            {"data": [{"url": "https://private.invalid/image.jpg"}]},
            {"data": [{"b64_json": "not base64!"}]},
            {"data": [{"b64_json": base64.b64encode(jpeg).decode() + "=="}]},
            image_response(b"not-a-raster"),
            image_response(jpeg[:30]),
            image_response(jpeg, mime_type="image/png"),
            image_response(raster("GIF"), mime_type=None),
            {"error": {"code": "private"}, "data": image_response()["data"]},
        ]
        for raw in cases:
            with self.subTest(raw=str(raw)[:60]):
                result, send = self.generate(raw)
                self.assertIsInstance(result, CapabilityProviderFailure)
                self.assertEqual(result.code.value, "provider_failed")
                self.assertNotIn("private", str(result))
                send.assert_called_once()

    def test_documented_text_models_and_invalid_requests_are_rejected_before_access(self):
        ctx = context()
        for request in (
            generation(model=MODEL),
            generation(model="grok-4.20"),
            generation(model="bad/model"),
            generation(suffix="gif"),
            SimpleNamespace(payload={"prompt": "x"}),
        ):
            with (
                self.subTest(payload=request.payload),
                patch.object(images, "request_json") as send,
            ):
                result = images.handle_image_generate(request, ctx)
            self.assertEqual(result.code.value, "request_rejected")
            send.assert_not_called()
        ctx.require_default_connection.assert_not_called()

    def test_transport_and_credential_failures_are_typed_without_dispatch_repeat(self):
        for code in (
            "rate_or_quota_limited",
            "timeout",
            "provider_unavailable",
            "request_rejected",
        ):
            with (
                self.subTest(code=code),
                patch.object(
                    transport,
                    "run_xai_http_transport_process",
                    side_effect=transport.XaiHttpTransportError(code),
                ) as send,
            ):
                result = images.handle_image_generate(generation(), context())
            self.assertEqual(result.code.value, code)
            send.assert_called_once()
        revoked = connection()
        revoked.require_secret.side_effect = RuntimeError("private")
        with patch.object(transport, "run_xai_http_transport_process") as send:
            result = images.handle_image_generate(generation(), context(revoked))
        self.assertEqual(result.code.value, "access_denied")
        send.assert_not_called()
        missing = SimpleNamespace(require_default_connection=Mock(side_effect=RuntimeError("x")))
        self.assertEqual(
            images.handle_image_generate(generation(), missing).code.value, "access_denied"
        )

    def test_missing_decoder_fails_before_account_access_or_billable_generation(self):
        original = builtins.__import__

        def without_codec(name, *args, **kwargs):
            if name == "PIL" or name.startswith("PIL."):
                raise ImportError("optional codec not installed")
            return original(name, *args, **kwargs)

        ctx = context()
        with (
            patch("builtins.__import__", without_codec),
            patch.object(images, "request_json") as send,
        ):
            result = images.handle_image_generate(generation(), ctx)
        self.assertEqual(result.code.value, "provider_failed")
        ctx.require_default_connection.assert_not_called()
        send.assert_not_called()


class OptionTests(unittest.TestCase):
    def test_candidates_stay_unverified_until_the_explicit_check(self):
        context = Mock()
        with patch.object(api, "request_json") as send:
            for model in (IMAGE_MODEL, "grok-imagine-image-2.0", UNLISTED):
                with self.subTest(model=model):
                    result = images.resolve_image_options(query(model), context)
                    self.assertEqual(
                        result["options"], [{"model_id": model, "availability": "unverified"}]
                    )
            self.assertEqual(images.resolve_image_options(query(None), context)["options"], [])
        send.assert_not_called()
        self.assertEqual(context.mock_calls, [])

    def test_documented_text_models_are_explicitly_unavailable(self):
        for model in (MODEL, "grok-4.20", "grok-4.3-latest"):
            with self.subTest(model=model):
                result = images.resolve_image_options(query(model), Mock())
                self.assertEqual(result["options"][0]["availability"], "unavailable")

    def test_malformed_option_queries_are_rejected(self):
        for value in (
            query(IMAGE_MODEL) | {"schema_version": 1},
            query(IMAGE_MODEL) | {"schema_id": "agent.tool.provider_options.query.v1"},
            query(IMAGE_MODEL) | {"max_options": 0},
            query("bad/model"),
            query(IMAGE_MODEL) | {"extra": True},
            SimpleNamespace(**query(IMAGE_MODEL)),
        ):
            with self.subTest(value=value), self.assertRaises(api.XaiProviderError):
                images.resolve_image_options(value, Mock())


if __name__ == "__main__":
    unittest.main()
