"""Strict model-embedding translation and deterministic float32 cosine."""

from __future__ import annotations

import base64
import binascii
import math
import struct
from dataclasses import dataclass
from typing import Any

from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingResponse

from .constants import (
    MODEL_EMBED_DISTANCE_METRIC,
    MODEL_EMBED_VECTOR_ENCODING,
    MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
)
from .validation import canonical_json, failure, require_digest


@dataclass(frozen=True, slots=True)
class EmbeddingBatch:
    vector_space_digest: str
    vector_space_payload: str
    dimensions: int
    vectors: tuple[tuple[float, ...], ...]
    encoded_vectors: tuple[bytes, ...]


def parse_embedding_response(response: Any, *, expected_count: int) -> EmbeddingBatch:
    try:
        payload = response.payload
        parsed = ModelEmbeddingResponse.from_payload(payload)
        vector_space = parsed.vector_space
        vector_space_payload = dict(vector_space.payload)
        if vector_space_payload["schema_id"] != MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID:
            failure()
        if vector_space_payload["encoding"] != MODEL_EMBED_VECTOR_ENCODING:
            failure()
        if vector_space_payload["distance_metric"] != MODEL_EMBED_DISTANCE_METRIC:
            failure()
        dimensions = vector_space.dimensions
        raw_vectors = parsed.payload["vectors"]
        if len(raw_vectors) != expected_count:
            failure()
        vectors: list[tuple[float, ...]] = []
        encoded_vectors: list[bytes] = []
        for raw_vector in raw_vectors:
            encoded = base64.b64decode(raw_vector["data"], validate=True)
            vector = decode_f32(encoded, dimensions=dimensions)
            normalized = unit_f32(vector)
            vectors.append(normalized)
            encoded_vectors.append(encode_f32(normalized))
        return EmbeddingBatch(
            vector_space_digest=require_digest(vector_space.digest),
            vector_space_payload=canonical_json(vector_space_payload),
            dimensions=dimensions,
            vectors=tuple(vectors),
            encoded_vectors=tuple(encoded_vectors),
        )
    except AttributeError, KeyError, TypeError, ValueError, binascii.Error:
        failure()


def decode_f32(value: Any, *, dimensions: int) -> tuple[float, ...]:
    if type(value) is not bytes or len(value) != dimensions * 4:
        failure()
    try:
        result = struct.unpack(f"<{dimensions}f", value)
    except struct.error, TypeError:
        failure()
    if any(not math.isfinite(item) for item in result):
        failure()
    return tuple(result)


def encode_f32(value: tuple[float, ...]) -> bytes:
    if not value or any(not math.isfinite(item) for item in value):
        failure()
    try:
        return struct.pack(f"<{len(value)}f", *value)
    except OverflowError, struct.error:
        failure()


def unit_f32(value: tuple[float, ...]) -> tuple[float, ...]:
    if not value:
        failure()
    norm = math.sqrt(math.fsum(item * item for item in value))
    if not math.isfinite(norm) or norm <= 0.0:
        failure()
    rounded = tuple(struct.unpack("<f", struct.pack("<f", item / norm))[0] for item in value)
    rounded_norm = math.sqrt(math.fsum(item * item for item in rounded))
    if not math.isfinite(rounded_norm) or rounded_norm <= 0.0:
        failure()
    return rounded


def cosine_f32(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    if not left or len(left) != len(right):
        failure()
    score = math.fsum(a * b for a, b in zip(left, right, strict=True))
    if not math.isfinite(score):
        failure()
    return min(1.0, max(-1.0, score))


def canonical_score(value: float) -> str:
    if not math.isfinite(value):
        failure()
    text = f"{min(1.0, max(-1.0, value)):.9f}".rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text
