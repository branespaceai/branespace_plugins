"""Process-local USearch candidate accelerator.

The selected instance database retains this projection's vectors. The HNSW index is
an expendable cache rebuilt after restart; every nominated candidate is scored
again by the exact float32 oracle before publication.
"""

from __future__ import annotations

import hashlib
import struct
import threading
from collections import OrderedDict
from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from typing import Any

try:
    import numpy as _numpy
except ImportError:  # pragma: no cover - exercised through the availability path
    _numpy = None

from .constants import ANN_CACHE_GENERATIONS
from .projection import Document
from .validation import canonical_json, unavailable

try:
    from usearch.index import Index as _USearchIndex
except ImportError, OSError:  # pragma: no cover - exercised through the availability path
    _USearchIndex = None

try:
    _USEARCH_VERSION = version("usearch")
except PackageNotFoundError:  # pragma: no cover - exercised through the availability path
    _USEARCH_VERSION = None

try:
    _NUMPY_VERSION = version("numpy")
except PackageNotFoundError:  # pragma: no cover - exercised through the availability path
    _NUMPY_VERSION = None

_REQUIRED_USEARCH_VERSION = "2.26.2"
_REQUIRED_NUMPY_VERSION = "2.5.2"
_ACCELERATOR_UNAVAILABLE = (
    "Local Vector Relevance requires compatible numpy==2.5.2 and usearch==2.26.2 runtimes."
)

_CACHE_LOCK = threading.RLock()
_CACHE: OrderedDict[str, tuple[Any, dict[int, Document], str | None]] = OrderedDict()


def accelerator_available(*, dimensions: int) -> bool:
    if (
        _USearchIndex is None
        or _numpy is None
        or _USEARCH_VERSION != _REQUIRED_USEARCH_VERSION
        or _NUMPY_VERSION != _REQUIRED_NUMPY_VERSION
        or type(dimensions) is not int
        or not 1 <= dimensions <= 8_192
    ):
        return False
    try:
        vector = _numpy.asarray(
            (1.0,) + ((0.0,) * (dimensions - 1)),
            dtype=_numpy.float32,
        )
        index = _USearchIndex(ndim=dimensions, metric="cos", dtype="f32")
        index.add(0, vector)
        matches = index.search(vector, 1)
        raw_keys = getattr(matches, "keys", None)
        if raw_keys is None:
            raw_keys = tuple(item.key for item in matches)
        return tuple(int(key) for key in raw_keys) == (0,)
    except Exception:
        return False


def require_accelerator_runtime() -> None:
    if not accelerator_available(dimensions=1):
        raise RuntimeError(_ACCELERATOR_UNAVAILABLE)


def document_snapshot_digest(documents: tuple[Document, ...]) -> str:
    """Bind the cached Documents to their actual immutable data across homes.

    Generation/route coordinates can repeat in a different provider database.
    Hash one bounded document at a time, including metadata returned in claims.
    """
    digest = hashlib.sha256(b"local_vector.document_snapshot.v1\0")
    for document in documents:
        metadata = canonical_json(
            {"key": document.key, "claim": document.claim_payload, "lexical": document.lexical}
        ).encode("utf-8")
        digest.update(struct.pack("<QI", len(metadata), len(document.vector)))
        digest.update(metadata)
        digest.update(struct.pack(f"<{len(document.vector)}f", *document.vector))
    return "sha256:" + digest.hexdigest()


def hnsw_candidates(
    *,
    cache_key: str,
    load_documents: Callable[[], tuple[Document, ...]],
    query_vector: tuple[float, ...],
    candidate_count: int,
    family_key: str | None = None,
) -> tuple[Document, ...]:
    if _USearchIndex is None or candidate_count < 1:
        unavailable()
    try:
        with _CACHE_LOCK:
            cached = _CACHE.get(cache_key)
            if cached is not None:
                _CACHE.move_to_end(cache_key)
        if cached is None:
            documents = load_documents()
            if not documents:
                return ()
            # Ready entries are immutable. Copy a compatible graph before
            # applying this generation's additions/removals, so concurrent
            # queries can finish against their original snapshot.
            with _CACHE_LOCK:
                base = next(
                    (
                        entry
                        for entry in reversed(_CACHE.values())
                        if family_key is not None and entry[2] == family_key
                    ),
                    None,
                )
            if base is None:
                index = _USearchIndex(ndim=len(query_vector), metric="cos", dtype="f32")
                mapped = dict(enumerate(documents))
                added = list(mapped.items())
            else:
                index = base[0].copy()
                previous = {document.key: (key, document) for key, document in base[1].items()}
                desired = {document.key: document for document in documents}
                removed = [
                    key
                    for identity, (key, document) in previous.items()
                    if identity not in desired or desired[identity].vector != document.vector
                ]
                if removed:
                    index.remove(_numpy.asarray(removed, dtype=_numpy.uint64), threads=1)
                mapped = {}
                added = []
                next_key = max(base[1], default=-1) + 1
                for document in documents:
                    old = previous.get(document.key)
                    if old is not None and old[1].vector == document.vector:
                        mapped[old[0]] = document
                    else:
                        mapped[next_key] = document
                        added.append((next_key, document))
                        next_key += 1
            if len(added) < 512:
                for key, document in added:
                    index.add(key, _numpy.asarray(document.vector, dtype=_numpy.float32))
            else:
                index.add(
                    _numpy.asarray([key for key, _ in added], dtype=_numpy.uint64),
                    _numpy.asarray(
                        [document.vector for _, document in added], dtype=_numpy.float32
                    ),
                    threads=1,
                )
            built = (index, mapped, family_key)
            with _CACHE_LOCK:
                # Concurrent misses may both rebuild the expendable index. Keep
                # the first complete entry and discard the duplicate.
                cached = _CACHE.get(cache_key)
                if cached is None:
                    cached = built
                    _CACHE[cache_key] = cached
                _CACHE.move_to_end(cache_key)
                while len(_CACHE) > ANN_CACHE_GENERATIONS:
                    _CACHE.popitem(last=False)
        index, cached_documents, _family = cached
        count = min(candidate_count, len(cached_documents))
        matches = index.search(_numpy.asarray(query_vector, dtype=_numpy.float32), count)
        raw_keys = getattr(matches, "keys", None)
        if raw_keys is None:
            raw_keys = tuple(item.key for item in matches)
        keys = tuple(int(key) for key in raw_keys)
        if (
            not keys
            or len(keys) > count
            or len(set(keys)) != len(keys)
            or any(key not in cached_documents for key in keys)
        ):
            unavailable()
        return tuple(cached_documents[key] for key in keys)
    except Exception:
        unavailable()


def clear_cache_for_tests() -> None:
    with _CACHE_LOCK:
        _CACHE.clear()
