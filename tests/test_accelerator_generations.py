import unittest

from relevance_local_vector.accelerator import clear_cache_for_tests, hnsw_candidates
from relevance_local_vector.store import Document


class AcceleratorGenerationTests(unittest.TestCase):
    def test_new_generation_updates_a_copy_and_preserves_old_snapshot(self):
        clear_cache_for_tests()
        first = Document(("first",), {}, (1.0, 0.0, 0.0))
        other = Document(("other",), {}, (0.0, 1.0, 0.0))
        replacement = Document(("new",), {}, (1.0, 0.0, 0.0))
        changed = Document(("other",), {}, (0.0, 0.0, 1.0))

        def query(key, documents):
            return hnsw_candidates(
                cache_key=key,
                family_key="same-source-space",
                load_documents=lambda: documents,
                query_vector=(1.0, 0.0, 0.0),
                candidate_count=2,
            )

        self.assertEqual(query("old", (first, other))[0], first)
        current = query("new", (changed, replacement))
        self.assertEqual(current[0], replacement)
        self.assertEqual(set(item.key for item in current), {changed.key, replacement.key})
        self.assertEqual(query("old", (first, other))[0], first)


if __name__ == "__main__":
    unittest.main()
