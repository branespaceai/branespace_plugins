"""Lexical-only corpus snapshots and exact candidate hydration for native ANN.

The cache holds bounded derived hashed counts/identities, never vectors, source
text or authority. Every hit requires a fresh authorized selected-store snapshot.
"""

from collections import OrderedDict
from threading import RLock

from .constants import EXACT_SCAN_LIMIT
from .projection import _document, _generation, _message_facet
from .validation import canonical_digest, unavailable
from .vectors import LexicalIndex

_CACHE = OrderedDict()
_LOCK = RLock()
_LIMITS = (4096, 262144, 8 * 1024 * 1024)


def _cost(rows):
    postings = sum(len(row.lexical_terms) for row in rows)
    key_bytes = sum(
        len(row.message_id)
        + len(row.content_object_id.value)
        + sum(len(term.token) for term in row.lexical_terms)
        for row in rows
    )
    return len(rows), postings, key_bytes


def read_corpus(context, generation, classes):
    space = context.vector_space
    partition = canonical_digest(
        {
            "generation": generation.target_generation_digest,
            "projection": generation.projection_key,
            "runtime": generation.provider_runtime_artifact_digest,
            "authority_binding": generation.authority_binding_digest,
            "classes": list(classes),
        }
    )

    def read(view):
        header = view.generation()
        if _generation(header, space) != generation:
            unavailable()
        facet = _message_facet(header, classes)
        revision = view.lexical_revision()
        key = partition, revision
        with _LOCK:
            cached = _CACHE.get(key)
            if cached is not None:
                _CACHE.move_to_end(key)
                return header, facet, key, cached[0], cached[1]
        count = view.vector_count() if facet is not None else 0
        if count > EXACT_SCAN_LIMIT:
            unavailable()
        rows, cursor = [], None
        while len(rows) < count:
            page = view.lexical_documents(after_message_id=cursor)
            if not page or len(rows) + len(page) > count:
                unavailable()
            rows.extend(page)
            cursor = page[-1].message_id
        return header, facet, key, tuple(rows), None

    header, facet, key, rows, lexical = context.projection_storage.with_snapshot(read)
    documents = tuple(_document(row, header, space, facet, lexical_only=True) for row in rows)
    if lexical is None:
        lexical = LexicalIndex(documents)
        cost = _cost(rows)
        if all(value <= limit for value, limit in zip(cost, _LIMITS, strict=True)):
            with _LOCK:
                for previous in tuple(_CACHE):
                    if previous[0] == partition and previous != key:
                        del _CACHE[previous]
                _CACHE[key] = rows, lexical, cost
                _CACHE.move_to_end(key)
                while len(_CACHE) > 4 or any(
                    sum(entry[2][axis] for entry in _CACHE.values()) > limit
                    for axis, limit in enumerate(_LIMITS)
                ):
                    _CACHE.popitem(last=False)
    return documents, lexical, key[1]


def hydrate(context, generation, classes, documents, *, revision, view=None):
    """Read original vectors only for exact focus/ranking candidates."""
    space = context.vector_space

    def read(view):
        header = view.generation()
        if _generation(header, space) != generation or view.lexical_revision() != revision:
            unavailable()
        facet = _message_facet(header, classes)
        if facet is None and documents:
            unavailable()
        result = []
        for offset in range(0, len(documents), 32):
            batch = documents[offset : offset + 32]
            missing = tuple(item for item in batch if not item.vector)
            candidates = tuple(item.candidate for item in missing)
            if any(item is None for item in candidates):
                unavailable()
            rows = view.candidate_vectors(candidates) if candidates else ()
            if len(rows) != len(missing):
                unavailable()
            hydrated = {
                item.key: item for item in (_document(row, header, space, facet) for row in rows)
            }
            result.extend(hydrated.get(item.key, item) for item in batch)
        return tuple(result)

    return context.projection_storage.with_snapshot(read) if view is None else read(view)
