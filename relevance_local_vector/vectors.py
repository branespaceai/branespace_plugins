"""Strict model-embedding translation and deterministic float32 cosine."""

from __future__ import annotations

import base64
import binascii
import hashlib
import math
import re
import struct
import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Any

from branespace.plugin_api.contracts.models.embed_multimodal_v1 import (
    MODEL_EMBED_MULTIMODAL_VECTOR_SPACE_SCHEMA_ID,
    ModelMultimodalEmbeddingResponse,
    ModelMultimodalEmbeddingVectorSpace,
)
from branespace.plugin_api.contracts.models.embed_v1 import (
    ModelEmbeddingResponse,
    ModelEmbeddingVectorSpace,
)

from .constants import (
    MODEL_EMBED_DISTANCE_METRIC,
    MODEL_EMBED_VECTOR_ENCODING,
    MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
)
from .validation import canonical_json, failure, normalize_json_value, require_digest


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
        response_type = (
            ModelMultimodalEmbeddingResponse
            if payload["vector_space"]["schema_id"] == MODEL_EMBED_MULTIMODAL_VECTOR_SPACE_SCHEMA_ID
            else ModelEmbeddingResponse
        )
        parsed = response_type.from_payload(payload)
        vector_space = parsed.vector_space
        vector_space_payload = normalize_json_value(vector_space.payload)
        if vector_space_payload["schema_id"] not in (
            MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
            MODEL_EMBED_MULTIMODAL_VECTOR_SPACE_SCHEMA_ID,
        ):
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


def parse_vector_space(payload):
    value_type = (
        ModelMultimodalEmbeddingVectorSpace
        if payload.get("schema_id") == MODEL_EMBED_MULTIMODAL_VECTOR_SPACE_SCHEMA_ID
        else ModelEmbeddingVectorSpace
    )
    try:
        value = value_type.from_payload(payload)
    except TypeError, ValueError:
        failure()
    if type(value) is ModelMultimodalEmbeddingVectorSpace and not {
        "text:text",
        "text:raster_image",
    }.issubset(value.payload["retrieval_pairings"]):
        failure()
    return value


# Features are rebuildable derived data, not encrypted source material. The
# digest coordinates avoid retaining a second plain-text copy of source fields.
LEXICAL_RECIPE = "unicode_words_bigrams_tfidf_passage_cosine.v1"
_STOP_WORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "but",
        "by",
        "can",
        "could",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "me",
        "my",
        "of",
        "on",
        "or",
        "our",
        "so",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "will",
        "with",
        "would",
        "you",
        "your",
        "hi",
        "hello",
        "hey",
        "thanks",
        "thank",
        "please",
        "help",
    ]
)


def lexical_features(text: str, *, maximum: int = 2048) -> dict[str, int]:
    normalized = "".join(
        c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c)
    )
    words = re.findall(r"[^\W_]+", normalized, re.UNICODE)
    counts = Counter()
    for word in words:
        if word not in _STOP_WORDS:
            counts["u:" + hashlib.sha256(word.encode()).hexdigest()[:24]] += 1
    # Do not manufacture phrase adjacency across removed stop words.
    for left, right in zip(words, words[1:], strict=False):
        if left not in _STOP_WORDS and right not in _STOP_WORDS:
            phrase = left + "\0" + right
            counts["b:" + hashlib.sha256(phrase.encode()).hexdigest()[:24]] += 1
    return dict(sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:maximum])


def lexical_document_payload(item):
    claim = {
        key: item[key]
        for key in ("target", "facet", "presentable_parent", "source_lineage", "evidence")
    }
    claim["_lexical"] = lexical_features(item["document_text"]) if "document_text" in item else None
    return canonical_json(claim)


def read_lexical_features(value):
    if value is None:  # An explicitly non-text facet.
        return None
    if (
        type(value) is not dict
        or len(value) > 2048
        or any(
            type(key) is not str
            or re.fullmatch(r"[ub]:[0-9a-f]{24}", key) is None
            or type(count) is not int
            or not 1 <= count <= 32768
            for key, count in value.items()
        )
    ):
        failure()
    return value


class LexicalIndex:
    """Generation-local TF-IDF cosine; DF counts parents, not duplicate facets.

    Word bigrams preserve phrase order. Short passages let literal fields match
    within longer questions without turning an overlap coefficient into cosine.
    """

    def __init__(self, documents):
        self.keys = tuple(document.key for document in documents)
        parents = {}
        self.postings = {}
        for ordinal, document in enumerate(documents):
            ref = document.claim_payload["presentable_parent"]
            parent = (ref["authority_id"], ref["brane_id"], ref["version_brane_id"])
            features = document.lexical or {}
            parents.setdefault(parent, set()).update(features)
            for feature in features:
                self.postings.setdefault(feature, []).append(ordinal)
        df = Counter(feature for features in parents.values() for feature in features)
        self.idf = {
            feature: 1 + math.log((1 + len(parents)) / (1 + count)) for feature, count in df.items()
        }
        self.unknown_idf = 1 + math.log(1 + len(parents))
        self.weights = tuple(self.weight(item.lexical or {}) for item in documents)
        self.mass = tuple(
            math.sqrt(math.fsum(v * v for v in weights.values())) for weights in self.weights
        )

    def weight(self, features):
        return {
            key: (1 + math.log(count))
            * self.idf.get(key, self.unknown_idf)
            * (2 if key.startswith("b:") else 1)
            for key, count in features.items()
        }

    def scores(self, features):
        query = self.weight(features)
        norm = math.sqrt(math.fsum(value * value for value in query.values()))
        products = {}
        for feature, weight in sorted(query.items()):
            for ordinal in self.postings.get(feature, ()):
                products.setdefault(ordinal, []).append(weight * self.weights[ordinal][feature])
        return {
            self.keys[ordinal]: min(1.0, math.fsum(parts) / (norm * self.mass[ordinal]))
            for ordinal, parts in products.items()
        }

    def passage_scores(self, passages):
        result = {}
        for features in passages:
            for key, score in self.scores(features).items():
                result[key] = max(result.get(key, 0), score)
        return result


def lexical_passages(text: str):
    """Whole message plus bounded phrase/sentence/paragraph windows, never new text."""
    words = re.findall(r"[^\W_]+", text, re.UNICODE)
    seen = set()
    candidates = [text]
    for width, stride in ((2, 1), (8, 4), (32, 16)):
        candidates.extend(
            " ".join(words[start : start + width]) for start in range(0, len(words), stride)
        )
    result = []
    for candidate in candidates:
        features = lexical_features(candidate)
        key = tuple(sorted(features.items()))
        if features and key not in seen:
            seen.add(key)
            result.append(features)
        if len(result) >= 4096:
            break
    return tuple(result)


def blend_relevance(
    semantic: float,
    lexical: float,
    *,
    text: bool = True,
    has_lexical: bool = True,
    query_has_lexical: bool = True,
) -> float:
    # Actual cosine in the concatenated unit-block space, not a calibrated
    # confidence: sqrt(.7)*TF-IDF and sqrt(.3)*embedding on each side.
    # Images retain their declared dense-only comparison. A zero text block
    # is normalized through the remaining dense block, never fabricated.
    if not text or not query_has_lexical:
        return semantic if not has_lexical or not text else math.sqrt(0.3) * semantic
    if not has_lexical:
        return math.sqrt(0.3) * semantic
    return 0.7 * lexical + 0.3 * semantic
