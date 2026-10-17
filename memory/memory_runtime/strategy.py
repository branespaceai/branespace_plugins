"""Plugin-owned Memory value validation and bounded cosine ranking helpers.

Persistence is supplied only through the host's selected-database interfaces.
"""

from __future__ import annotations

import base64
import binascii
import math
import struct
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

PLUGIN_ID = "ai.branespace.memory.local_vector"


ACTIVE_GENERATION_PIN_SCHEMA_ID = "memory.active_generation_pin.v1"


MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID = "model.embed.vector_space.v1"


MODEL_EMBED_VECTOR_ENCODING = "base64-f32le"


MODEL_EMBED_DISTANCE_METRIC = "cosine"


MAX_PROPOSITIONS = 8


MAX_PROPOSITION_CHARACTERS = 8_192


MAX_RECALL_ITEMS = 8


MAX_SCAN_CANDIDATES = 4_096


MAX_DATABASE_PAGE_ROWS = 8


MIN_COSINE_SIMILARITY = 0.20


class LocalVectorMemoryError(RuntimeError):
    """Sanitized provider failure; private text is never included."""


@dataclass(frozen=True, slots=True)
class _Generation:
    generation_pin: str
    embedding_provider_id: str
    embedding_provider_plugin_id: str
    embedding_provider_artifact_digest: str
    embedding_model_id: str
    embedding_revision_kind: str
    embedding_revision_id: str
    vector_space_schema_id: str
    vector_space_digest: str
    dimensions: int
    query_preprocessing_id: str
    document_preprocessing_id: str
    encoding: str
    normalization: str
    distance_metric: str
    desired_settings_revision: str


@dataclass(frozen=True, slots=True)
class _VectorSpace:
    provider_id: str
    provider_plugin_id: str
    provider_artifact_digest: str
    model_id: str
    revision_kind: str
    revision_id: str
    schema_id: str
    digest: str
    dimensions: int
    query_preprocessing_id: str
    document_preprocessing_id: str
    encoding: str
    normalization: str
    distance_metric: str


@dataclass(frozen=True, slots=True)
class _EmbeddingBatch:
    vector_space: _VectorSpace
    encoded_vectors: tuple[bytes, ...]
    float_vectors: tuple[tuple[float, ...], ...]


def _confirm_current_generation(
    generation_access: Any,
    *,
    generation_state: str,
    generation: _Generation | None,
) -> None:
    if generation is None:
        generation_access.confirm_current(
            generation_pin=None,
            embedding_provider_id=None,
            embedding_model_id=None,
            vector_space_schema_id=None,
            vector_space_digest=None,
        )
        if generation_state != "empty":
            raise _failure()
        return
    generation_access.confirm_current(
        generation_pin=generation.generation_pin,
        embedding_provider_id=generation.embedding_provider_id,
        embedding_model_id=generation.embedding_model_id,
        vector_space_schema_id=generation.vector_space_schema_id,
        vector_space_digest=generation.vector_space_digest,
    )
    if generation_state != "active":
        raise _failure()


def _generation_from_row(row: Any) -> _Generation | None:
    if row is None:
        return None
    if type(row) is not tuple or len(row) != 16:
        raise _failure()
    (
        generation_pin,
        provider_id,
        provider_plugin_id,
        provider_artifact_digest,
        model_id,
        revision_kind,
        revision_id,
        schema_id,
        digest,
        dimensions,
        query_preprocessing_id,
        document_preprocessing_id,
        encoding,
        normalization,
        distance_metric,
        desired_revision,
    ) = row
    generation = _Generation(
        generation_pin=_require_identifier(generation_pin, maximum=1_024),
        embedding_provider_id=_require_identifier(provider_id),
        embedding_provider_plugin_id=_require_identifier(provider_plugin_id),
        embedding_provider_artifact_digest=_require_sha256(provider_artifact_digest),
        embedding_model_id=_require_identifier(model_id),
        embedding_revision_kind=_require_one_of(
            revision_kind,
            {"immutable", "provider_managed"},
        ),
        embedding_revision_id=_require_identifier(revision_id),
        vector_space_schema_id=_require_identifier(schema_id),
        vector_space_digest=_require_sha256(digest),
        dimensions=_require_dimensions(dimensions),
        query_preprocessing_id=_require_identifier(query_preprocessing_id),
        document_preprocessing_id=_require_identifier(document_preprocessing_id),
        encoding=_require_exact_text(encoding, MODEL_EMBED_VECTOR_ENCODING),
        normalization=_require_one_of(normalization, {"none", "unit_l2"}),
        distance_metric=_require_exact_text(
            distance_metric, MODEL_EMBED_DISTANCE_METRIC
        ),
        desired_settings_revision=_require_identifier(desired_revision),
    )
    if generation.vector_space_schema_id != MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID:
        raise _failure()
    return generation


def _require_same_vector_space(
    generation: _Generation,
    vector_space: _VectorSpace,
) -> None:
    if (
        generation.embedding_provider_id != vector_space.provider_id
        or generation.embedding_provider_plugin_id != vector_space.provider_plugin_id
        or generation.embedding_provider_artifact_digest
        != vector_space.provider_artifact_digest
        or generation.embedding_model_id != vector_space.model_id
        or generation.embedding_revision_kind != vector_space.revision_kind
        or generation.embedding_revision_id != vector_space.revision_id
        or generation.vector_space_schema_id != vector_space.schema_id
        or generation.vector_space_digest != vector_space.digest
        or generation.dimensions != vector_space.dimensions
        or generation.query_preprocessing_id != vector_space.query_preprocessing_id
        or generation.document_preprocessing_id
        != vector_space.document_preprocessing_id
        or generation.encoding != vector_space.encoding
        or generation.normalization != vector_space.normalization
        or generation.distance_metric != vector_space.distance_metric
    ):
        raise _failure()


def _parse_retention_payload(payload: Any) -> tuple[str, tuple[str, ...]]:
    try:
        if type(payload) is not dict or set(payload) != {"decision", "propositions"}:
            raise ValueError
        decision = payload["decision"]
        raw_propositions = payload["propositions"]
        if decision not in {"retain", "decline"} or type(decision) is not str:
            raise ValueError
        if type(raw_propositions) is not list:
            raise ValueError
        propositions = tuple(_require_proposition(item) for item in raw_propositions)
        if len(propositions) != len(set(propositions)):
            raise ValueError
        if decision == "decline" and propositions:
            raise ValueError
        if decision == "retain" and not 1 <= len(propositions) <= MAX_PROPOSITIONS:
            raise ValueError
        return decision, propositions
    except LocalVectorMemoryError:
        raise
    except Exception:
        raise _failure() from None


def _embedding_batch(response: Any, *, expected_count: int | None) -> _EmbeddingBatch:
    try:
        vector_space_object = response.vector_space
        space_payload = vector_space_object.payload
        if not isinstance(space_payload, Mapping):
            raise ValueError
        vector_space = _VectorSpace(
            provider_id=_require_identifier(space_payload["provider_id"]),
            provider_plugin_id=_require_identifier(space_payload["provider_plugin_id"]),
            provider_artifact_digest=_require_sha256(
                space_payload["provider_artifact_digest"]
            ),
            model_id=_require_identifier(space_payload["model_id"]),
            revision_kind=_require_one_of(
                space_payload["revision_kind"],
                {"immutable", "provider_managed"},
            ),
            revision_id=_require_identifier(space_payload["revision_id"]),
            schema_id=_require_exact_text(
                space_payload["schema_id"],
                MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
            ),
            digest=_require_sha256(vector_space_object.digest),
            dimensions=_require_dimensions(space_payload["dimensions"]),
            query_preprocessing_id=_require_identifier(
                space_payload["query_preprocessing_id"]
            ),
            document_preprocessing_id=_require_identifier(
                space_payload["document_preprocessing_id"]
            ),
            encoding=_require_exact_text(
                space_payload["encoding"],
                MODEL_EMBED_VECTOR_ENCODING,
            ),
            normalization=_require_one_of(
                space_payload["normalization"],
                {"none", "unit_l2"},
            ),
            distance_metric=_require_exact_text(
                space_payload["distance_metric"],
                MODEL_EMBED_DISTANCE_METRIC,
            ),
        )
        response_payload = response.payload
        if not isinstance(response_payload, Mapping):
            raise ValueError
        raw_vectors = response_payload["vectors"]
        if not isinstance(raw_vectors, Sequence) or isinstance(
            raw_vectors, (str, bytes, bytearray)
        ):
            raise ValueError
        if not raw_vectors or (
            expected_count is not None and len(raw_vectors) != expected_count
        ):
            raise ValueError
        encoded = []
        vectors = []
        for item in raw_vectors:
            if not isinstance(item, Mapping) or set(item) != {"data"}:
                raise ValueError
            data = item["data"]
            if type(data) is not str:
                raise ValueError
            raw = base64.b64decode(data, validate=True)
            vector = _decode_float_vector(raw, dimensions=vector_space.dimensions)
            norm = math.sqrt(math.fsum(value * value for value in vector))
            if not math.isfinite(norm) or norm <= 0:
                raise ValueError
            if vector_space.normalization == "unit_l2" and not math.isclose(
                norm,
                1.0,
                rel_tol=1e-4,
                abs_tol=1e-5,
            ):
                raise ValueError
            encoded.append(raw)
            vectors.append(vector)
        return _EmbeddingBatch(
            vector_space=vector_space,
            encoded_vectors=tuple(encoded),
            float_vectors=tuple(vectors),
        )
    except LocalVectorMemoryError:
        raise
    except AttributeError, KeyError, TypeError, ValueError, binascii.Error:
        raise _failure() from None


def _decode_float_vector(value: Any, *, dimensions: int) -> tuple[float, ...]:
    if type(value) is not bytes or len(value) != dimensions * 4:
        raise _failure()
    try:
        vector = tuple(item[0] for item in struct.iter_unpack("<f", value))
    except struct.error, TypeError:
        raise _failure() from None
    if len(vector) != dimensions or any(not math.isfinite(item) for item in vector):
        raise _failure()
    return vector


def _mean_unit_vector(vectors: tuple[tuple[float, ...], ...]) -> tuple[float, ...]:
    if not vectors:
        raise _failure()
    dimensions = len(vectors[0])
    if dimensions == 0 or any(len(vector) != dimensions for vector in vectors):
        raise _failure()
    mean = tuple(
        math.fsum(vector[index] for vector in vectors) / len(vectors)
        for index in range(dimensions)
    )
    norm = math.sqrt(math.fsum(value * value for value in mean))
    if not math.isfinite(norm) or norm <= 0:
        raise _failure()
    return tuple(value / norm for value in mean)


def _cosine_similarity(left: tuple[float, ...], right: tuple[float, ...]) -> float:
    if len(left) != len(right) or not left:
        raise _failure()
    left_norm = math.sqrt(math.fsum(value * value for value in left))
    right_norm = math.sqrt(math.fsum(value * value for value in right))
    if left_norm <= 0 or right_norm <= 0:
        raise _failure()
    score = math.fsum(a * b for a, b in zip(left, right, strict=True)) / (
        left_norm * right_norm
    )
    if not math.isfinite(score):
        raise _failure()
    return max(-1.0, min(1.0, score))


def _request_text_inputs(request: Any) -> tuple[str, ...]:
    inputs = request.text_inputs
    if type(inputs) is not tuple or not inputs or len(inputs) > 64:
        raise _failure()
    normalized = tuple(_require_input_text(item) for item in inputs)
    if sum(len(item.encode("utf-8")) for item in normalized) > 8_388_608:
        raise _failure()
    return normalized


def _require_input_text(value: Any) -> str:
    if (
        type(value) is not str
        or not 1 <= len(value) <= 32_768
        or any(0xD800 <= ord(character) <= 0xDFFF for character in value)
    ):
        raise _failure()
    return value


def _require_proposition(value: Any) -> str:
    return _require_non_empty_text(value, maximum=MAX_PROPOSITION_CHARACTERS)


def _require_non_empty_text(value: Any, *, maximum: int) -> str:
    if (
        type(value) is not str
        or not value
        or value != value.strip()
        or len(value) > maximum
        or any(0xD800 <= ord(character) <= 0xDFFF for character in value)
    ):
        raise _failure()
    return value


def _require_identifier(value: Any, *, maximum: int = 255) -> str:
    text = _require_non_empty_text(value, maximum=maximum)
    if any(not character.isprintable() for character in text):
        raise _failure()
    return text


def _require_sha256(value: Any) -> str:
    text = _require_identifier(value, maximum=71)
    if (
        len(text) != 71
        or not text.startswith("sha256:")
        or any(character not in "0123456789abcdef" for character in text[7:])
    ):
        raise _failure()
    return text


def _require_dimensions(value: Any) -> int:
    if type(value) is not int or not 1 <= value <= 8_192:
        raise _failure()
    return value


def _require_exact_text(value: Any, expected: str) -> str:
    if type(value) is not str or value != expected:
        raise _failure()
    return value


def _require_one_of(value: Any, accepted: set[str]) -> str:
    if type(value) is not str or value not in accepted:
        raise _failure()
    return value


def _observe_response(disposition: Any) -> dict[str, object]:
    return {
        "schema_version": 1,
        "disposition": _require_one_of(disposition, {"retained", "declined"}),
    }


def _empty_pin_result() -> dict[str, object]:
    return {
        "schema_id": ACTIVE_GENERATION_PIN_SCHEMA_ID,
        "state": "empty",
        "generation_pin": None,
        "embedding_provider_id": None,
        "embedding_model_id": None,
        "vector_space_schema_id": None,
        "vector_space_digest": None,
    }


def _failure() -> LocalVectorMemoryError:
    return LocalVectorMemoryError("local vector Memory operation failed")
