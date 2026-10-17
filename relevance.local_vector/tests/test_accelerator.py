from __future__ import annotations

import unittest
from unittest.mock import patch

from relevance_local_vector.accelerator import (
    accelerator_available,
    clear_cache_for_tests,
    hnsw_candidates,
    require_accelerator_runtime,
)
from relevance_local_vector.projection import Document


class _Matches:
    def __init__(self, keys: tuple[int, ...]) -> None:
        self.keys = keys


class _Index:
    instances: list[_Index] = []

    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs
        self.added: list[tuple[int, tuple[float, ...]]] = []
        self.searches: list[tuple[tuple[float, ...], int]] = []
        self.__class__.instances.append(self)

    def add(self, key: int, vector: tuple[float, ...]) -> None:
        self.added.append((key, vector))

    def search(self, vector: tuple[float, ...], count: int) -> _Matches:
        self.searches.append((vector, count))
        return _Matches((2, 0))


class AcceleratorTests(unittest.TestCase):
    def setUp(self) -> None:
        clear_cache_for_tests()
        _Index.instances.clear()

    def test_importable_usearch_nominates_candidates_and_cache_is_reused(self) -> None:
        documents = tuple(
            Document(
                key=(str(index),),
                claim_payload={},
                vector=(float(index), 1.0, 0.0),
            )
            for index in range(3)
        )
        loads = 0

        def load_documents() -> tuple[Document, ...]:
            nonlocal loads
            loads += 1
            return documents

        with patch("relevance_local_vector.accelerator._USearchIndex", _Index):
            first = hnsw_candidates(
                cache_key="generation-a",
                load_documents=load_documents,
                query_vector=(1.0, 0.0, 0.0),
                candidate_count=2,
            )
            second = hnsw_candidates(
                cache_key="generation-a",
                load_documents=load_documents,
                query_vector=(0.0, 1.0, 0.0),
                candidate_count=2,
            )

        self.assertEqual(first, (documents[2], documents[0]))
        self.assertEqual(second, first)
        self.assertEqual(len(_Index.instances), 1)
        self.assertEqual(len(_Index.instances[0].added), 3)
        self.assertEqual(len(_Index.instances[0].searches), 2)
        self.assertEqual(loads, 1)

    def test_missing_dependency_is_an_explicit_runtime_failure(self) -> None:
        with (
            patch("relevance_local_vector.accelerator._USearchIndex", None),
            self.assertRaisesRegex(RuntimeError, "usearch==2.26.2"),
        ):
            require_accelerator_runtime()

    def test_pinned_runtime_passes_real_compatibility_probe(self) -> None:
        require_accelerator_runtime()
        self.assertTrue(accelerator_available(dimensions=3))


if __name__ == "__main__":
    unittest.main()
