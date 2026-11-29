"""One xAI image-generation call through the exact image.generate.v2 contract."""

import base64
import hashlib
import io
from collections.abc import Mapping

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

from xai_provider.api import (
    CONNECTION_TYPE,
    IMAGE_PROVIDER_ID,
    PLUGIN_ID,
    PROVIDER_ID,
    XaiProviderError,
    request_json,
    require_settings,
    valid_model_id,
)
from xai_provider.evidence import documented_language_model
from xai_provider.transport import XaiHttpTransportError

FORMATS = {
    ".png": ("PNG", "image/png"),
    ".jpg": ("JPEG", "image/jpeg"),
    ".jpeg": ("JPEG", "image/jpeg"),
    ".webp": ("WEBP", "image/webp"),
}
SIGNATURES = {
    "image/png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    "image/webp": lambda data: data[:4] == b"RIFF" and data[8:12] == b"WEBP",
}
MAX_NATIVE_IMAGE_PIXELS = 16_777_216  # Decoder resource bound, not a model capability.
MAX_IMAGE_RESPONSE_BYTES = 16 * 1024 * 1024
IMAGE_TIMEOUT_SECONDS = 300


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
        raise XaiProviderError()
    model = query["requested_model_id"]
    if model is not None and not valid_model_id(model):
        raise XaiProviderError()
    # Neither a name nor a catalogue entry proves that this account and model can
    # generate images: every other candidate stays unverified until the explicit
    # check. A documented text model is explicitly not an image target.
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
                "availability": "unavailable" if documented_language_model(model) else "unverified",
            }
        ],
    }


def native_image_request(request):
    model = request.requested_model_id
    if not valid_model_id(model) or documented_language_model(model):
        raise XaiProviderError()
    # Exactly one image, returned inline. Square 1k output keeps size and cost
    # bounded before validation; no URL is requested or ever fetched.
    return {
        "model": model,
        "prompt": request.prompt,
        "n": 1,
        "response_format": "b64_json",
        "aspect_ratio": "1:1",
        "resolution": "1k",
    }


def output_format(display_name):
    # Core's rule: the case-folded name ends with a raster suffix, so names such
    # as ".png" or "Photo.JPG" are valid. Settle the format before any account
    # access, never after a billable request.
    name = display_name.casefold()
    matches = [target for suffix, target in FORMATS.items() if name.endswith(suffix)]
    if len(matches) != 1:
        raise XaiProviderError()
    return matches[0]


def decode_image(value):
    if (
        type(value) is not str
        or not value
        or len(value) > 4 * ((IMAGE_GENERATE_MAX_CONTENT_BYTES + 2) // 3)
    ):
        raise XaiProviderError()
    try:
        content = base64.b64decode(value, validate=True)
    except ValueError:
        raise XaiProviderError() from None
    if (
        not content
        or len(content) > IMAGE_GENERATE_MAX_CONTENT_BYTES
        or base64.b64encode(content).decode() != value
    ):
        raise XaiProviderError()
    return content


def native_image_content(raw):
    if type(raw) is not dict or raw.get("error") is not None:
        raise XaiProviderError()
    data = raw.get("data")
    if type(data) is not list or len(data) != 1 or type(data[0]) is not dict:
        raise XaiProviderError()
    item = data[0]
    content = decode_image(item.get("b64_json"))
    media_type = item.get("mime_type")
    detected = [name for name, matches in SIGNATURES.items() if matches(content)]
    if len(detected) != 1 or (media_type is not None and media_type != detected[0]):
        raise XaiProviderError()
    return content


def image_result(request, content, *, target, image_codec):
    Image = image_codec
    # Decode only bounded raster bytes; never fetch output URLs or open paths.
    if type(content) is not bytes or not content or len(content) > IMAGE_GENERATE_MAX_CONTENT_BYTES:
        raise XaiProviderError()
    output_format, media_type = target
    with Image.open(io.BytesIO(content), formats=("PNG", "JPEG", "WEBP")) as source:
        if (
            source.width <= 0
            or source.height <= 0
            or source.width * source.height > MAX_NATIVE_IMAGE_PIXELS
            or getattr(source, "n_frames", 1) != 1
        ):
            raise XaiProviderError()
        source.verify()
    with Image.open(io.BytesIO(content), formats=("PNG", "JPEG", "WEBP")) as source:
        source.load()
        if source.format != output_format:
            # Flatten transparency onto white only when the requested JPEG cannot keep it.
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
        raise XaiProviderError()
    response = ImageGenerationResponse.from_payload(
        {
            "schema_version": 2,
            "image": {
                "display_name": request.display_name,
                "media_type": media_type,
                "encoding": "base64_chunks",
                "data_base64_chunks": [
                    base64.b64encode(
                        content[index : index + IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES]
                    ).decode()
                    for index in range(0, len(content), IMAGE_GENERATE_MAX_CONTENT_CHUNK_BYTES)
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
        payload = native_image_request(parsed)
        target = output_format(parsed.display_name)
    except ValueError, KeyError, TypeError, AttributeError:
        # A declared-unsupported pair or name is rejected before any content is sent.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.REQUEST_REJECTED)
    # Server distributions package Pillow. Without the optional codec, generation
    # fails before account access or a billable request.
    try:
        from PIL import Image
    except ImportError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
    try:
        connection = context.require_default_connection(CONNECTION_TYPE)
        require_settings(connection.settings)
    except Exception:
        # The scoped connection is missing, changed or unusable: no request is sent.
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    try:
        raw = request_json(
            connection=connection,
            path="/images/generations",
            payload=payload,
            timeout=IMAGE_TIMEOUT_SECONDS,
            max_response_bytes=MAX_IMAGE_RESPONSE_BYTES,
        )
        return image_result(parsed, native_image_content(raw), target=target, image_codec=Image)
    except PermissionError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.ACCESS_DENIED)
    except TimeoutError:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.TIMEOUT)
    except XaiHttpTransportError as error:
        return CapabilityProviderFailure(CapabilityProviderFailureCode(error.failure_code))
    except Exception:
        return CapabilityProviderFailure(CapabilityProviderFailureCode.PROVIDER_FAILED)
