"""Closed validation helpers with content-free failures."""

from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from collections.abc import Mapping, Sequence
from typing import Any, NoReturn

from branespace.plugin_api.contracts.models.embed_multimodal_v1 import (
    MODEL_EMBED_MULTIMODAL_MAX_RASTER_AGGREGATE_AREA_PIXELS,
    MODEL_EMBED_MULTIMODAL_MAX_RASTER_AGGREGATE_BYTES,
    ModelMultimodalEmbeddingRequest,
)

from .constants import (
    MAX_DOCUMENT_CHARACTERS,
    MAX_DOCUMENT_UTF8_BYTES,
    MAX_MAINTENANCE_ITEMS,
    MAX_MAINTENANCE_TOMBSTONES,
)

_IDENTIFIER = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}")
_BRANE_REFERENCE_FIELDS = frozenset(
    {
        "authority_id",
        "brane_type_id",
        "brane_id",
        "version_brane_type_id",
        "version_brane_id",
    }
)
_FACET_FIELDS = frozenset({"source_plugin_id", "facet_id", "facet_declaration_digest"})
_LINEAGE_FIELDS = frozenset({"relation_type_id", "source"})
_EVIDENCE_FIELDS = frozenset({"evidence_type_id", "evidence_digest"})


_ITEM_FIELDS = frozenset(
    {
        "document_text",
        "target",
        "facet",
        "presentable_parent",
        "source_lineage",
        "evidence",
    }
)
_TOMBSTONE_FIELDS = frozenset({"target", "facet"})
_MAX_JSON_NORMALIZATION_DEPTH = 32
# The largest valid execute/apply request under the sealed 64-document,
# eight-lineage-link, and 256-tombstone bounds traverses fewer than 9,000
# container/value nodes. Keep ample bounded headroom for its generation and
# ranking envelopes without allowing unbounded host-container traversal.
_MAX_JSON_NORMALIZATION_NODES = 65_536


class LocalVectorRelevanceError(RuntimeError):
    """Sanitized provider failure."""


class LocalVectorRelevanceUnavailable(LocalVectorRelevanceError):
    """The exact sealed route is temporarily or structurally unavailable."""


def failure() -> NoReturn:
    raise LocalVectorRelevanceError("local vector relevance operation failed")


def unavailable() -> NoReturn:
    raise LocalVectorRelevanceUnavailable("local vector relevance route unavailable")


def canonical_json(value: Any) -> str:
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    except TypeError, ValueError:
        failure()


def canonical_digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def normalize_json_value(value: Any) -> Any:
    """Copy a host-owned JSON-like value into plain provider-owned containers."""

    active_containers: set[int] = set()
    nodes = 0

    def normalize(current: Any, *, depth: int) -> Any:
        nonlocal nodes
        nodes += 1
        if nodes > _MAX_JSON_NORMALIZATION_NODES:
            failure()
        if current is None or type(current) in {bool, int, str}:
            return current
        if type(current) is float:
            if not math.isfinite(current):
                failure()
            return current
        if depth >= _MAX_JSON_NORMALIZATION_DEPTH:
            failure()
        if isinstance(current, Mapping):
            identity = id(current)
            if identity in active_containers:
                failure()
            active_containers.add(identity)
            try:
                normalized: dict[str, Any] = {}
                for key, item in current.items():
                    if type(key) is not str or key in normalized:
                        failure()
                    normalized[key] = normalize(item, depth=depth + 1)
                return normalized
            finally:
                active_containers.remove(identity)
        if isinstance(current, Sequence) and not isinstance(
            current,
            (str, bytes, bytearray, memoryview),
        ):
            identity = id(current)
            if identity in active_containers:
                failure()
            active_containers.add(identity)
            try:
                return [normalize(item, depth=depth + 1) for item in current]
            finally:
                active_containers.remove(identity)
        failure()

    try:
        return normalize(value, depth=0)
    except LocalVectorRelevanceError:
        raise
    except Exception:
        failure()


def require_mapping(value: Any, *, fields: frozenset[str]) -> dict[str, Any]:
    if not isinstance(value, Mapping) or frozenset(value) != fields:
        failure()
    return dict(value)


def require_sequence(value: Any, *, maximum: int) -> tuple[Any, ...]:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes, bytearray)):
        failure()
    if len(value) > maximum:
        failure()
    return tuple(value)


def require_identifier(value: Any) -> str:
    if type(value) is not str or _IDENTIFIER.fullmatch(value) is None:
        failure()
    if len(value.encode("utf-8")) > 255:
        failure()
    return value


def require_authority_id(value: Any) -> str:
    if type(value) is not str:
        failure()
    parts = value.split("/")
    if len(parts) != 2:
        failure()
    require_identifier(parts[0])
    require_identifier(parts[1])
    return value


def require_digest(value: Any) -> str:
    if type(value) is not str or _DIGEST.fullmatch(value) is None:
        failure()
    return value


def require_uuid(value: Any) -> str:
    if type(value) is not str:
        failure()
    try:
        parsed = uuid.UUID(value)
    except AttributeError, ValueError:
        failure()
    if parsed.variant != uuid.RFC_4122 or str(parsed) != value:
        failure()
    return value


def require_revision(value: Any) -> int:
    if type(value) is not int or value < 0 or value > 9_007_199_254_740_991:
        failure()
    return value


def require_generation(value: Any) -> int:
    result = require_revision(value)
    if result < 1:
        failure()
    return result


def validate_brane_reference(value: Any, *, authority_id: str) -> dict[str, Any]:
    reference = require_mapping(value, fields=_BRANE_REFERENCE_FIELDS)
    if require_authority_id(reference["authority_id"]) != authority_id:
        failure()
    require_identifier(reference["brane_type_id"])
    require_uuid(reference["brane_id"])
    require_identifier(reference["version_brane_type_id"])
    require_uuid(reference["version_brane_id"])
    return reference


def validate_facet(value: Any, *, source_plugin_id: str) -> dict[str, Any]:
    facet = require_mapping(value, fields=_FACET_FIELDS)
    if require_identifier(facet["source_plugin_id"]) != source_plugin_id:
        failure()
    require_identifier(facet["facet_id"])
    require_digest(facet["facet_declaration_digest"])
    return facet


def target_key(target: Mapping[str, Any], facet: Mapping[str, Any]) -> tuple[str, ...]:
    return (
        target["authority_id"],
        target["brane_type_id"],
        target["brane_id"],
        target["version_brane_type_id"],
        target["version_brane_id"],
        facet["source_plugin_id"],
        facet["facet_id"],
        facet["facet_declaration_digest"],
    )


def stable_facet_key(target: Mapping[str, Any], facet: Mapping[str, Any]) -> tuple[str, ...]:
    return (
        target["authority_id"],
        target["brane_type_id"],
        target["brane_id"],
        facet["source_plugin_id"],
        facet["facet_id"],
        facet["facet_declaration_digest"],
    )


def validate_maintenance_items(
    value: Any,
    *,
    authority_id: str,
    source_plugin_id: str,
) -> tuple[dict[str, Any], ...]:
    raw_items = require_sequence(value, maximum=MAX_MAINTENANCE_ITEMS)
    aggregate_bytes = 0
    raster_bytes = raster_pixels = 0
    seen: set[tuple[str, ...]] = set()
    normalized: list[dict[str, Any]] = []
    for raw in raw_items:
        fields = (
            (_ITEM_FIELDS - {"document_text"}) | {"document_material"}
            if isinstance(raw, Mapping) and "document_material" in raw
            else _ITEM_FIELDS
        )
        item = require_mapping(raw, fields=fields)
        if "document_material" in item:
            try:
                parsed = ModelMultimodalEmbeddingRequest.from_payload(
                    {
                        "schema_version": 1,
                        "input": [item["document_material"]],
                        "purpose": "retrieval_document",
                        "model": {"requested_model_id": "material-validation"},
                    }
                )
                material = normalize_json_value(parsed.payload["input"][0])
                if material["type"] != "raster_image":
                    failure()
                raster_bytes += material["size_bytes"]
                raster_pixels += material["width_pixels"] * material["height_pixels"]
                if (
                    raster_bytes > MODEL_EMBED_MULTIMODAL_MAX_RASTER_AGGREGATE_BYTES
                    or raster_pixels > MODEL_EMBED_MULTIMODAL_MAX_RASTER_AGGREGATE_AREA_PIXELS
                ):
                    failure()
                document = {"document_material": material}
            except TypeError, ValueError:
                failure()
        else:
            text = item["document_text"]
            if type(text) is not str or not text or len(text) > MAX_DOCUMENT_CHARACTERS:
                failure()
            aggregate_bytes += len(text.encode("utf-8"))
            document = {"document_text": text}
        if aggregate_bytes > MAX_DOCUMENT_UTF8_BYTES:
            failure()
        target = validate_brane_reference(item["target"], authority_id=authority_id)
        facet = validate_facet(item["facet"], source_plugin_id=source_plugin_id)
        key = stable_facet_key(target, facet)
        if key in seen:
            failure()
        seen.add(key)
        parent = validate_brane_reference(item["presentable_parent"], authority_id=authority_id)
        lineage_raw = require_sequence(item["source_lineage"], maximum=8)
        if not lineage_raw and not (
            target == parent
            and target["brane_id"] == target["version_brane_id"]
            and target["brane_type_id"] == target["version_brane_type_id"]
        ):
            failure()
        lineage: list[dict[str, Any]] = []
        lineage_identities: set[tuple[str, ...]] = set()
        for raw_link in lineage_raw:
            link = require_mapping(raw_link, fields=_LINEAGE_FIELDS)
            require_identifier(link["relation_type_id"])
            source = validate_brane_reference(link["source"], authority_id=authority_id)
            identity = tuple(source[field] for field in _BRANE_REFERENCE_FIELDS)
            if identity in lineage_identities:
                failure()
            lineage_identities.add(identity)
            lineage.append({"relation_type_id": link["relation_type_id"], "source": source})
        parent_identity = tuple(parent[field] for field in _BRANE_REFERENCE_FIELDS)
        target_identity = tuple(target[field] for field in _BRANE_REFERENCE_FIELDS)
        if parent_identity != target_identity and parent_identity not in lineage_identities:
            failure()
        evidence = require_mapping(item["evidence"], fields=_EVIDENCE_FIELDS)
        require_identifier(evidence["evidence_type_id"])
        require_digest(evidence["evidence_digest"])
        normalized.append(
            {
                **document,
                "target": target,
                "facet": facet,
                "presentable_parent": parent,
                "source_lineage": lineage,
                "evidence": evidence,
            }
        )
    return tuple(normalized)


def validate_tombstones(
    value: Any,
    *,
    authority_id: str,
    source_plugin_id: str,
) -> tuple[dict[str, Any], ...]:
    raw_items = require_sequence(value, maximum=MAX_MAINTENANCE_TOMBSTONES)
    seen: set[tuple[str, ...]] = set()
    normalized: list[dict[str, Any]] = []
    for raw in raw_items:
        item = require_mapping(raw, fields=_TOMBSTONE_FIELDS)
        target = validate_brane_reference(item["target"], authority_id=authority_id)
        facet = validate_facet(item["facet"], source_plugin_id=source_plugin_id)
        key = stable_facet_key(target, facet)
        if key in seen:
            failure()
        seen.add(key)
        normalized.append({"target": target, "facet": facet})
    return tuple(normalized)
