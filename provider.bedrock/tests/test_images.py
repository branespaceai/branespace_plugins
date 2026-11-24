import base64
import hashlib
import io
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from uuid import uuid4

from branespace.plugin_api.contracts.tools.image_generate_v2 import ImageGenerationResponse
from branespace.plugin_api.model_context import native_request_bytes
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure
from PIL import Image

from bedrock_provider import api, discovery, images, runtime, transport
from bedrock_provider.protocol import native_request

MODEL = "fixture.vision-v1"
SETTINGS = {"region": "us-east-1"}


def png(compress_level=6):
    with io.BytesIO() as buffer:
        Image.new("RGB", (24, 24), "blue").save(buffer, format="PNG", compress_level=compress_level)
        return buffer.getvalue()


def artifact(content=None, media_type="image/png"):
    content = png() if content is None else content
    return {
        "type": "artifact",
        "artifact_id": str(uuid4()),
        "artifact_version_id": str(uuid4()),
        "content_object_id": hashlib.sha256(content).hexdigest(),
        "display_name": "private-name.png",
        "media_type": media_type,
        "size_bytes": len(content),
        "encoding": "base64",
        "data": base64.b64encode(content).decode(),
    }


def vision_request(content=None):
    return SimpleNamespace(
        payload={
            "schema_version": 1,
            "input": [
                {"type": "text", "text": "before"},
                artifact(content),
                {"type": "text", "text": "after"},
            ],
            "model": {"requested_model_id": MODEL},
            "generation": {"max_output_tokens": 64},
        }
    )


def generation_request(suffix="png"):
    return SimpleNamespace(
        payload={
            "schema_version": 2,
            "prompt": "A blue circle",
            "display_name": "circle." + suffix,
            "model": {"requested_model_id": "stability.stable-image-core-v1:1"},
        }
    )


def context():
    return SimpleNamespace(
        require_default_connection=Mock(
            return_value=SimpleNamespace(
                settings=dict(SETTINGS),
                require_secret=Mock(return_value=SimpleNamespace(reveal=lambda: "synthetic")),
            )
        ),
        record_native_stats=Mock(),
    )


def generated_response(data=None):
    encoded = base64.b64encode(png() if data is None else data).decode()
    return {"images": [encoded]}


class ImageTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(runtime, "supports_image_input", return_value=None))

    def test_image_input_is_native_ordered_and_has_exact_contextual_trace(self):
        request = vision_request()
        result = native_request(request.payload)
        native = result[1]
        wire = json.dumps(native)
        self.assertIn(request.payload["input"][1]["data"], wire)
        self.assertLess(wire.index("before"), wire.index(request.payload["input"][1]["data"]))
        self.assertLess(wire.index(request.payload["input"][1]["data"]), wire.index("after"))
        self.assertNotIn("private-name", wire)
        self.assertNotIn(request.payload["input"][1]["artifact_id"], wire)
        self.assertIn("bytes", wire)
        with patch.object(
            runtime,
            "request_json",
            return_value={
                "output": {"message": {"role": "assistant", "content": [{"text": "Answer"}]}},
                "stopReason": "end_turn",
            },
        ) as send:
            response = runtime.handle_model_infer(request, context())
        self.assertEqual(
            response["provider_trace"]["request_schema"], "model.infer.request.contextual.v1"
        )
        send.assert_called_once()

    def test_unsupported_media_and_corrupt_digest_never_access_account(self):
        for change in ({"media_type": "application/x-unknown"}, {"content_object_id": "0" * 64}):
            request = vision_request()
            request.payload["input"][1].update(change)
            ctx = context()
            with patch.object(runtime, "request_json") as send:
                response = runtime.handle_model_infer(request, ctx)
            self.assertIsInstance(response, CapabilityProviderFailure)
            send.assert_not_called()
            ctx.require_default_connection.assert_not_called()

    def test_image_preparation_binds_complete_material_without_claiming_capacity(self):
        from bedrock_provider import runtime as preparer

        request = vision_request()
        ctx = context()
        with patch.object(preparer, "request_json", side_effect=[{"inputTokens": 42}]) as count:
            prepared = preparer.prepare_model_request(request, ctx)
        prepared.require_core_request(request.payload)
        serialized = native_request_bytes(prepared.native_request).decode()
        self.assertIn(request.payload["input"][1]["data"], serialized)
        ctx.require_default_connection.assert_called_once_with(api.CONNECTION_TYPE)
        self.assertEqual(prepared.measurement.input_tokens, 42)
        self.assertIn(
            request.payload["input"][1]["data"], json.dumps(count.call_args.kwargs["payload"])
        )
        self.assertTrue(count.call_args.kwargs["path"].endswith("/count-tokens"))

    def test_single_generation_uses_exact_model_and_closed_image_result(self):
        for suffix, media in (("png", "image/png"), ("jpg", "image/jpeg"), ("webp", "image/webp")):
            with (
                self.subTest(suffix=suffix),
                patch.object(
                    images, "send_image_request", return_value=generated_response()
                ) as send,
            ):
                result = images.handle_image_generate(generation_request(suffix), context())
            parsed = ImageGenerationResponse.from_payload(result)
            self.assertEqual(parsed.display_name, "circle." + suffix)
            self.assertEqual(parsed.media_type, media)
            with Image.open(io.BytesIO(parsed.content)) as image:
                image.verify()
            self.assertEqual(result["provider_trace"]["provider_id"], images.IMAGE_PROVIDER_ID)
            send.assert_called_once()
            path, native = send.call_args.args[1:]
            self.assertEqual(path, "model/stability.stable-image-core-v1%3A1/invoke")
            self.assertEqual(
                native, {"prompt": "A blue circle", "aspect_ratio": "1:1", "output_format": "png"}
            )
            self.assertNotIn("private-name", json.dumps(native))

    def test_bad_generation_never_succeeds_or_retries(self):
        cases = [
            {},
            generated_response(b"not-a-raster"),
            {"url": "https://private.invalid/image"},
            generated_response(png()[:25]),
            {"error": "PRIVATE"},
        ]
        for raw in cases:
            with (
                self.subTest(raw=str(raw)[:50]),
                patch.object(images, "send_image_request", return_value=raw) as send,
            ):
                result = images.handle_image_generate(generation_request(), context())
            self.assertIsInstance(result, CapabilityProviderFailure)
            self.assertNotIn("PRIVATE", str(result))
            send.assert_called_once()

    def test_no_second_candidate_or_partial_generation_is_published(self):
        raw = generated_response()
        raw["images"] *= 2
        with patch.object(images, "send_image_request", return_value=raw) as send:
            result = images.handle_image_generate(generation_request(), context())
        self.assertIsInstance(result, CapabilityProviderFailure)
        send.assert_called_once()

    def test_options_do_not_claim_compatibility_or_trigger_inference(self):
        ctx = Mock()
        query = {
            "schema_id": "agent.tool.provider_options.query.v2",
            "schema_version": 2,
            "requested_model_id": "stability.stable-image-core-v1:1",
            "max_options": 1,
        }
        with patch.object(images, "send_image_request") as send:
            result = images.resolve_image_options(query, ctx)
        self.assertEqual(
            result["options"],
            [{"model_id": "stability.stable-image-core-v1:1", "availability": "unverified"}],
        )
        self.assertEqual(ctx.mock_calls, [])
        send.assert_not_called()

    def test_manifest_includes_exact_image_and_context_contracts_and_all_artifacts(self):
        manifest = json.loads((Path(__file__).parents[1] / "plugin.json").read_text())
        ctx = Mock()
        runtime.register(ctx)
        declared = {
            (entry["name"], ref["contract_id"], ref["contract_digest"])
            for entry in manifest["capabilities"]["provides"]
            for ref in entry["contract_references"]
        }
        provider_caps = {
            call.kwargs["provider_id"]: call.kwargs["capability_name"]
            for call in ctx.provide_capability.call_args_list
        }
        actual = {
            (
                provider_caps[call.kwargs["provider_id"]],
                call.kwargs["contract_id"],
                call.kwargs["contract_digest"],
            )
            for call in ctx.declare_provider_contract.call_args_list
        }
        self.assertEqual(declared, actual)
        root = Path(__file__).parents[1]
        for filename in (root / "bedrock_provider").glob("*.py"):
            self.assertIn(filename.relative_to(root).as_posix(), manifest["runtime_artifacts"])

    def test_exact_configured_image_candidates_are_not_claimed_account_visible(self):
        ctx = context()
        connection = ctx.require_default_connection.return_value
        connection.settings["image_model_ids"] = "stability.stable-image-core-v1:1"
        with patch.object(
            discovery, "request_json", return_value={"modelSummaries": []}, create=True
        ):
            result = discovery.resolve_account_catalog(
                SimpleNamespace(
                    schema_id="model.provider_account_catalog.query.v1", max_models=256
                ),
                SimpleNamespace(require_bound_connection=lambda: connection),
            )
        matching = [
            entry
            for entry in result["models"]
            if entry["model_id"] == "stability.stable-image-core-v1:1"
        ]
        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0]["classification"], "adapter_supported")

    def test_parent_and_child_accept_only_new_fixed_destinations(self):
        namespace = {"__name__": "transport_test"}
        exec(
            compile(
                transport._HTTP_TRANSPORT_CHILD_PROGRAM.replace("raise SystemExit(main())", ""),
                "transport_child",
                "exec",
            ),
            namespace,
        )
        url = "https://bedrock-runtime.us-east-1.amazonaws.com/model/stability.stable-image-core-v1%3A1/invoke"
        transport._require_bedrock_url(url)
        namespace["require_url"](url)
        for invalid in (
            url + "?redirect=https://private.invalid",
            url + "#fragment",
            url.replace("https:", "http:"),
            url.replace("https://", "https://secret@"),
        ):
            with (
                self.subTest(invalid=invalid),
                self.assertRaises(transport.BedrockHttpTransportError),
            ):
                transport._require_bedrock_url(invalid)
            with self.assertRaises(ValueError):
                namespace["require_url"](invalid)

    def test_malformed_raster_and_decoder_resource_failure_are_typed(self):
        for body in (None, [], {"bad": "shape"}):
            with (
                self.subTest(body=body),
                patch.object(images, "send_image_request", return_value=body),
            ):
                self.assertIsInstance(
                    images.handle_image_generate(generation_request(), context()),
                    CapabilityProviderFailure,
                )
        with (
            patch.object(images, "send_image_request", return_value=generated_response()),
            patch.object(
                Image,
                "open",
                side_effect=Image.DecompressionBombError("private decoded metadata"),
            ),
        ):
            result = images.handle_image_generate(generation_request(), context())
        self.assertIsInstance(result, CapabilityProviderFailure)
        self.assertNotIn("private decoded", str(result))


class ImageAccountingTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(runtime, "supports_image_input", return_value=None))

    def test_encoded_length_is_not_image_token_cost_and_payload_is_preserved(self):
        import copy

        from bedrock_provider.image_accounting import estimate_input_tokens

        def estimate(native, settings):
            return estimate_input_tokens(native, settings, "vision")

        def native(data):
            return {
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"text": "Keep text"},
                            *[{"image": {"format": "png", "source": {"bytes": data}}}] * 2,
                        ],
                    }
                ]
            }

        small, large = native("YQ=="), native("YQ==" * 10000)
        before = copy.deepcopy(large)
        self.assertEqual(estimate(small, {}), estimate(large, {}))
        self.assertEqual(large, before)
        self.assertEqual(
            estimate(large, {"image_token_estimate": 10000})
            - estimate(large, {"image_token_estimate": 1000}),
            18000,
        )
        self.assertEqual(
            estimate(large, {"image_token_estimates": '{"vision": 12000}'}),
            estimate(large, {"image_token_estimate": 12000}),
        )
        self.assertEqual(
            estimate(large, {"image_token_estimates": '{"other": 12000}'}), estimate(large, {})
        )

    def test_invalid_estimates_cannot_be_mistaken_for_context_facts(self):
        from bedrock_provider.image_accounting import image_token_estimate

        for settings in (
            {"image_token_estimate": True},
            {"image_token_estimate": 0},
            {"image_token_estimate": 1.5},
            {"image_token_estimate": 2**53},
            {"image_token_estimates": '{"vision": 12, "vision": 14}'},
            {"image_token_estimates": '{"vision": false}'},
            {"image_token_estimates": "[]"},
            {"image_token_estimates": '{"vision ": 12}'},
        ):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                image_token_estimate(settings, "vision")

    def test_explicit_estimate_mode_works_without_counttokens_and_binds_images(self):
        ctx = context()
        ctx.require_default_connection.return_value.settings.update(
            {
                "use_image_token_estimates": True,
                "image_token_estimates": json.dumps({MODEL: 8000}),
            }
        )
        request = vision_request()
        with patch.object(runtime, "request_json") as send:
            prepared = runtime.prepare_model_request(request, ctx)
        send.assert_not_called()
        self.assertIn(
            request.payload["input"][1]["data"].encode(),
            native_request_bytes(prepared.native_request),
        )
        self.assertEqual(prepared.measurement.kind.value, "estimated")
        self.assertGreater(prepared.measurement.input_tokens, 8000)

    def test_native_counter_failure_is_not_silently_estimated(self):
        with (
            patch.object(
                runtime,
                "request_json",
                side_effect=transport.BedrockHttpTransportError("request_rejected"),
            ) as send,
            self.assertRaises(transport.BedrockHttpTransportError),
        ):
            runtime.prepare_model_request(vision_request(), context())
        send.assert_called_once()


class ConfiguredImageCatalogTests(unittest.TestCase):
    def test_explicit_image_candidate_is_retained_when_catalogue_is_bounded(self):
        connection = context().require_default_connection.return_value
        connection.settings["image_model_ids"] = "stability.synthetic-image"
        with patch.object(
            discovery,
            "request_json",
            return_value={"modelSummaries": [{"modelId": "a-first", "outputModalities": ["TEXT"]}]},
        ):
            result = discovery.resolve_account_catalog(
                SimpleNamespace(schema_id="model.provider_account_catalog.query.v1", max_models=1),
                SimpleNamespace(require_bound_connection=lambda: connection),
            )
        self.assertEqual(
            [entry["model_id"] for entry in result["models"]], ["stability.synthetic-image"]
        )
        self.assertEqual(result["models"][0]["classification"], "adapter_supported")


class NativeGenerationProtocolTests(unittest.TestCase):
    def test_unsupported_generation_protocol_does_not_probe_an_account(self):
        for model in (
            "amazon.nova-canvas-v1:0",
            "amazon.titan-image-generator-v2:0",
            "stability.stable-diffusion-xl-v1",
        ):
            request = generation_request()
            request.payload["model"]["requested_model_id"] = model
            ctx = context()
            with self.subTest(model=model), patch.object(images, "send_image_request") as send:
                result = images.handle_image_generate(request, ctx)
            self.assertIsInstance(result, CapabilityProviderFailure)
            send.assert_not_called()
            ctx.require_default_connection.assert_not_called()
            option = images.resolve_image_options(
                {
                    "schema_id": "agent.tool.provider_options.query.v2",
                    "schema_version": 2,
                    "requested_model_id": model,
                    "max_options": 1,
                },
                Mock(),
            )
            self.assertEqual(option["options"][0]["availability"], "unavailable")


class OptionalCodecTests(unittest.TestCase):
    def test_missing_decoder_rejects_before_account_access_or_billable_generation(self):
        import builtins

        original = builtins.__import__

        def without_codec(name, *args, **kwargs):
            if name == "PIL" or name.startswith("PIL."):
                raise ImportError("optional codec not installed")
            return original(name, *args, **kwargs)

        ctx = context()
        with (
            patch("builtins.__import__", without_codec),
            patch.object(images, "send_image_request") as send,
        ):
            result = images.handle_image_generate(generation_request(), ctx)
        self.assertIsInstance(result, CapabilityProviderFailure)
        ctx.require_default_connection.assert_not_called()
        send.assert_not_called()
