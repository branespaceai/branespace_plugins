"""One native raster-generation attempt through the exact image.generate.v2 contract."""

import base64
import hashlib
import io
from collections.abc import Mapping
from pathlib import PurePath

from branespace.plugin_api.contracts.tools.image_generate_v2 import (
    IMAGE_GENERATE_CAPABILITY_NAME,
    IMAGE_GENERATE_CONTRACT_DIGEST,
    IMAGE_GENERATE_CONTRACT_ID,
    IMAGE_GENERATE_CONTRACT_STEWARD_PLUGIN_ID,
    IMAGE_GENERATE_MAX_CONTENT_BYTES,
    IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES,
    IMAGE_GENERATE_REQUEST_SCHEMA_ID,
    IMAGE_GENERATE_RESPONSE_SCHEMA_ID,
    ImageGenerationRequest,
    ImageGenerationResponse,
    validate_image_generate_response_for_request,
)
from branespace.plugin_api.runtime.provider_failure_v1 import (
    CapabilityProviderFailure,
    CapabilityProviderFailureCode,
)

from gemini_provider.api import (
    CONNECTION_TYPE,
    PLUGIN_ID,
    PROVIDER_ID,
    GeminiProviderError,
    request_json,
    valid_model_id,
)
from gemini_provider.transport import GeminiHttpTransportError

IMAGE_PROVIDER_ID = PLUGIN_ID + ".image_generation"
FORMATS = {
    ".png": ("PNG", "image/png"),
    ".jpg": ("JPEG", "image/jpeg"),
    ".jpeg": ("JPEG", "image/jpeg"),
    ".webp": ("WEBP", "image/webp"),
}
MAX_NATIVE_IMAGE_PIXELS = 16_777_216  # Decoder resource bound, not model context capacity.
MAX_IMAGE_RESPONSE_BYTES = 16 * 1024 * 1024


def register(context):
    context.provide_capability(
        provider_id=IMAGE_PROVIDER_ID,
        capability_name=IMAGE_GENERATE_CAPABILITY_NAME,
        risk_class="high",
        handler=handle_image_generate,
    )
    context.declare_provider_contract(
        provider_id=IMAGE_PROVIDER_ID,
        steward_plugin_id=IMAGE_GENERATE_CONTRACT_STEWARD_PLUGIN_ID,
        contract_id=IMAGE_GENERATE_CONTRACT_ID,
        contract_digest=IMAGE_GENERATE_CONTRACT_DIGEST,
    )
    context.declare_agent_tool_authority(
        provider_id=IMAGE_PROVIDER_ID,
        capability_name=IMAGE_GENERATE_CAPABILITY_NAME,
        provider_class="cloud_api",
        data_egress_class="external_provider",
        connection_type_id=CONNECTION_TYPE,
    )
    context.declare_agent_tool_provider_options(
        provider_id=IMAGE_PROVIDER_ID,
        capability_name=IMAGE_GENERATE_CAPABILITY_NAME,
        resolver=resolve_image_options,
        catalog_provider_id=PROVIDER_ID,
    )


def supports_image_protocol(model):
    # Retired Imagen used predict, which this GenerateContent adapter does not implement.
    return not model.startswith(("imagen-", "imagegeneration", "imagetext"))


def resolve_image_options(query, context):
    del context
    if (
        not isinstance(query, Mapping)
        or set(query) != {"schema_id", "schema_version", "requested_model_id", "max_options"}
        or query["schema_id"] != "agent.tool.provider_options.query.v2"
        or type(query["schema_version"]) is not int
        or query["schema_version"] != 2
        or type(query["max_options"]) is not int
        or not 1 <= query["max_options"] <= 256
    ):
        raise GeminiProviderError()
    model = query["requested_model_id"]
    if model is not None and not valid_model_id(model):
        raise GeminiProviderError()
    # A name or catalogue entry is never evidence that this account/model can generate images.
    return {
        "schema_id": "agent.tool.provider_options.v2",
        "schema_version": 2,
        "provider_id": IMAGE_PROVIDER_ID,
        "provider_plugin_id": PLUGIN_ID,
        "capability_name": IMAGE_GENERATE_CAPABILITY_NAME,
        "options": []
        if model is None
        else [
            {
                "model_id": model,
                "availability": "unverified" if supports_image_protocol(model) else "unavailable",
            }
        ],
    }


def configured_image_models(settings):
    value = settings.get("image_model_ids", "")
    if type(value) is not str or len(value) > 65_536:
        raise GeminiProviderError()
    models = tuple(item.strip() for item in value.replace("\n", ",").split(",") if item.strip())
    if (
        len(models) > 256
        or len(set(models)) != len(models)
        or any(not valid_model_id(item) for item in models)
    ):
        raise GeminiProviderError()
    return models


def decode_image(value):
    if (
        type(value) is not str
        or not value
        or len(value) > 4 * ((IMAGE_GENERATE_MAX_CONTENT_BYTES + 2) // 3)
    ):
        raise GeminiProviderError()
    try:
        content = base64.b64decode(value, validate=True)
    except ValueError:
        raise GeminiProviderError() from None
    if (
        not content
        or len(content) > IMAGE_GENERATE_MAX_CONTENT_BYTES
        or base64.b64encode(content).decode() != value
    ):
        raise GeminiProviderError()
    return content


def image_result(request, content, *, image_codec):
    Image = image_codec
    # Pillow is an existing packaged runtime dependency. Decode only bounded
    # raster bytes; never fetch output URLs or open provider-supplied paths.
    if type(content) is not bytes or not content or len(content) > IMAGE_GENERATE_MAX_CONTENT_BYTES:
        raise GeminiProviderError()
    output_format, media_type = FORMATS[PurePath(request.display_name).suffix.lower()]
    with Image.open(io.BytesIO(content), formats=("PNG", "JPEG", "WEBP")) as source:
        if (
            source.width <= 0
            or source.height <= 0
            or source.width * source.height > MAX_NATIVE_IMAGE_PIXELS
            or getattr(source, "n_frames", 1) != 1
        ):
            raise GeminiProviderError()
        source.verify()
    with Image.open(io.BytesIO(content), formats=("PNG", "JPEG", "WEBP")) as source:
        source.load()
        if source.format != output_format:
            # Flatten transparency onto white only when the requested JPEG cannot retain it.
            if output_format == "JPEG":
                rgba = source.convert("RGBA")
                target = Image.new("RGB", rgba.size, "white")
                target.paste(rgba, mask=rgba.getchannel("A"))
            else:
                target = source.convert("RGBA")
            with io.BytesIO() as output:
                target.save(output, format=output_format)
                content = output.getvalue()
    if len(content) > IMAGE_GENERATE_MAX_CONTENT_BYTES:
        raise GeminiProviderError()
    response = ImageGenerationResponse.from_payload(
        {
            "schema_version": 2,
            "image": {
                "display_name": request.display_name,
                "media_type": media_type,
                "encoding": "base64_chunks",
                "data_base64_chunks": [
                    base64.b64encode(
                        content[i : i + IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES]
                    ).decode()
                    for i in range(0, len(content), IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES)
                ],
                "size_bytes": len(content),
                "sha256": "sha256:" + hashlib.sha256(content).hexdigest(),
            },
            "provider_trace": {
                "provider_id": IMAGE_PROVIDER_ID,
                "provider_plugin_id": PLUGIN_ID,
                "request_schema": IMAGE_GENERATE_REQUEST_SCHEMA_ID,
                "response_schema": IMAGE_GENERATE_RESPONSE_SCHEMA_ID,
            },
        }
    )
    validate_image_generate_response_for_request(request, response)
    return response.payload


def handle_image_generate(request, context):
    try:
        parsed = ImageGenerationRequest.from_payload(request.payload)
        if not valid_model_id(parsed.requested_model_id):
            raise GeminiProviderError()
        path, payload = native_image_request(parsed)
    except ValueError, KeyError, TypeError, GeminiProviderError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    # Server distributions already package Pillow. Minimal CLI installations
    # can still register and use text inference without the optional image codec.
    try:
        from PIL import Image
    except ImportError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    try:
        connection = context.require_default_connection(CONNECTION_TYPE)
        raw = send_image_request(connection, path, payload)
        return image_result(parsed, native_image_content(raw), image_codec=Image)
    except GeminiHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        GeminiProviderError,
        RecursionError,
        Image.DecompressionBombError,
    ):
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)


def native_image_request(request):
    if not supports_image_protocol(request.requested_model_id):
        raise GeminiProviderError()
    return request.requested_model_id + ":generateContent", {
        "contents": [{"role": "user", "parts": [{"text": request.prompt}]}],
        "generationConfig": {
            "candidateCount": 1,
            "responseModalities": ["TEXT", "IMAGE"],
            "imageConfig": {"aspectRatio": "1:1"},
        },
    }


def native_image_content(raw):
    if type(raw) is not dict:
        raise GeminiProviderError()
    candidates = raw.get("candidates")
    if type(candidates) is not list or len(candidates) != 1 or type(candidates[0]) is not dict:
        raise GeminiProviderError()
    candidate = candidates[0]
    content = candidate.get("content")
    if (
        candidate.get("finishReason") != "STOP"
        or type(content) is not dict
        or content.get("role", "model") != "model"
        or type(content.get("parts")) is not list
    ):
        raise GeminiProviderError()
    images = []
    for part in content["parts"]:
        if (
            type(part) is not dict
            or set(part) - {"inlineData", "text", "thought", "thoughtSignature"}
            or ("thought" in part and type(part["thought"]) is not bool)
            or ("thoughtSignature" in part and type(part["thoughtSignature"]) is not str)
        ):
            raise GeminiProviderError()
        if "inlineData" in part and "text" not in part:
            inline = part["inlineData"]
            if (
                type(inline) is not dict
                or set(inline) != {"mimeType", "data"}
                or inline["mimeType"] not in {"image/png", "image/jpeg", "image/webp"}
            ):
                raise GeminiProviderError()
            decoded = decode_image(inline["data"])
            signatures = {
                "image/png": decoded.startswith(b"\x89PNG\r\n\x1a\n"),
                "image/jpeg": decoded.startswith(b"\xff\xd8\xff"),
                "image/webp": decoded[:4] == b"RIFF" and decoded[8:12] == b"WEBP",
            }
            if not signatures[inline["mimeType"]]:
                raise GeminiProviderError()
            if not part.get("thought", False):
                images.append(decoded)
        elif "inlineData" not in part and type(part.get("text")) is str:
            continue  # Captions and private reasoning are not image-contract output.
        else:
            raise GeminiProviderError()
    if len(images) != 1:
        raise GeminiProviderError()
    return images[0]


def send_image_request(connection, path, payload):
    from gemini_provider.api import BASE_URL, credential

    return request_json(
        url=BASE_URL + "/models/" + path,
        api_key=credential(connection),
        payload=payload,
        timeout=300,
        max_response_bytes=MAX_IMAGE_RESPONSE_BYTES,
    )
