import unittest

from relevance_local_vector.conversation import rank_conversation
from relevance_local_vector.projection import Document
from relevance_local_vector.vectors import (
    LexicalIndex,
    blend_relevance,
    lexical_features,
    lexical_passages,
)


def document(identity, text, vector):
    ref = {"authority_id": "test/local", "brane_id": identity, "version_brane_id": identity}
    return Document(
        (identity,), {"target": ref, "presentable_parent": ref}, vector, lexical_features(text)
    )


class HybridRelevanceTests(unittest.TestCase):
    def test_literal_city_and_name_beat_greeting_even_when_dense_cosine_is_lower(self):
        greeting = document("greeting", "Hi! How can I help?", (1.0, 0.0))
        city = document("city", "San Francisco", (0.5, 0.8660254))
        name = document("name", "Dario Amodei", (0.4, 0.9165151))
        unrelated = document("unrelated", "Cloudflare domains", (0.8, 0.6))
        focus = (
            (
                {"authority_id": "test/local", "brane_id": "focus", "version_brane_id": "focus"},
                (1.0, 0.0),
            ),
        )
        ranked, _, _ = rank_conversation(
            documents=(greeting, city, name, unrelated),
            focus=focus,
            nominate=None,
            assessments=(),
            lexical_focus=lexical_features(
                "Hi there. Any CRM leads from San Francisco? Dario Amodei is a lead."
            ),
            passages=lexical_passages(
                "Hi there. Any CRM leads from San Francisco? Dario Amodei is a lead."
            ),
        )
        scores = {item.document.key[0]: item.cosine for item in ranked}
        self.assertGreater(scores["city"], 0.64)
        self.assertGreater(scores["name"], 0.64)
        self.assertLess(scores["greeting"], 0.64)
        self.assertLess(scores["unrelated"], 0.64)
        self.assertEqual(ranked[0].document, city)

    def test_accent_case_and_phrase_adjacency(self):
        self.assertEqual(lexical_features("HAVÍŘOV"), lexical_features("havirov"))
        doc = document("city", "San Francisco", (1.0, 0.0))
        index = LexicalIndex((doc,))
        exact = index.scores(lexical_features("San Francisco"))[doc.key]
        reversed_words = index.scores(lexical_features("Francisco San"))[doc.key]
        self.assertEqual(exact, 1)
        self.assertLess(reversed_words, exact)
        self.assertNotEqual(
            lexical_features("San and Francisco"), lexical_features("San Francisco")
        )

    def test_sparse_nomination_rescues_literal_match_outside_dense_ann(self):
        city = document("city", "Havirov Ostrava", (0.0, 1.0))
        unrelated = document("other", "Cloudflare domains", (1.0, 0.0))
        ref = {"authority_id": "test/local", "brane_id": "focus", "version_brane_id": "focus"}
        ranked, _, _ = rank_conversation(
            documents=(city, unrelated),
            focus=((ref, (1.0, 0.0)),),
            nominate=lambda vector, count: (unrelated,),
            assessments=(),
            lexical_focus=lexical_features("Havirov Ostrava"),
        )
        self.assertEqual(ranked[0].document, city)
        self.assertAlmostEqual(ranked[0].cosine, 0.7)

    def test_dataframe_counts_parents_instead_of_repeated_facets(self):
        first = document("parent", "Dario Amodei", (1.0, 0.0))
        duplicate = Document(("facet2",), first.claim_payload, first.vector, first.lexical)
        other = document("other", "Sam Altman", (1.0, 0.0))
        self.assertEqual(
            LexicalIndex((first, other)).idf, LexicalIndex((first, duplicate, other)).idf
        )

    def test_features_are_bounded_and_do_not_retain_plaintext(self):
        features = lexical_features(" ".join(f"unique{i}" for i in range(5000)))
        self.assertEqual(len(features), 2048)
        self.assertTrue(all("unique" not in key for key in features))

    def test_semantic_paraphrase_remains_a_candidate_and_feedback_is_separate(self):
        doc = document("record", "automobile purchase", (1.0, 0.0))
        ref = {"authority_id": "test/local", "brane_id": "focus", "version_brane_id": "focus"}
        ranked, _, _ = rank_conversation(
            documents=(doc,),
            focus=((ref, (1.0, 0.0)),),
            nominate=None,
            assessments=(),
            lexical_focus=lexical_features("buy a car"),
        )
        self.assertAlmostEqual(ranked[0].cosine, 0.3)


class HybridCosineMathTests(unittest.TestCase):
    def test_blend_is_cosine_of_concatenated_unit_blocks(self):
        import math

        dense_left, dense_right = (1.0, 0.0), (0.6, 0.8)
        lexical_left, lexical_right = (0.0, 1.0), (0.8, 0.6)
        left = tuple(math.sqrt(0.3) * v for v in dense_left) + tuple(
            math.sqrt(0.7) * v for v in lexical_left
        )
        right = tuple(math.sqrt(0.3) * v for v in dense_right) + tuple(
            math.sqrt(0.7) * v for v in lexical_right
        )
        cosine = sum(a * b for a, b in zip(left, right, strict=True)) / math.sqrt(
            sum(v * v for v in left) * sum(v * v for v in right)
        )
        self.assertAlmostEqual(blend_relevance(0.6, 0.6), cosine)
        self.assertLess(blend_relevance(1, 0, has_lexical=False), 0.64)

    def test_empty_lexical_block_uses_unit_cosine_and_all_focus_is_excluded(self):
        greeting = document("greeting", "Hello", (1.0, 0.0))
        city = document("city", "San Francisco", (1.0, 0.0))
        ref = {"authority_id": "test/local", "brane_id": "focus", "version_brane_id": "focus"}
        ranked, _, _ = rank_conversation(
            documents=(greeting, city),
            focus=((ref, (1.0, 0.0)),),
            nominate=None,
            assessments=(),
            lexical_focus=lexical_features("San Francisco"),
        )
        self.assertAlmostEqual(ranked[1].cosine, 0.3**0.5)
        ranked, _, _ = rank_conversation(
            documents=(greeting, city),
            focus=((ref, (1.0, 0.0)),),
            nominate=None,
            assessments=(),
            lexical_focus=lexical_features("San Francisco"),
            excluded_references={
                ("test/local", "greeting", "greeting"),
                ("test/local", "focus", "focus"),
            },
        )
        self.assertEqual([row.document.key for row in ranked], [city.key])


class LexicalCacheTests(unittest.TestCase):
    def setUp(self):
        from relevance_local_vector import query

        self.query = query
        self.query._DOCUMENT_CACHE.clear()
        self.addCleanup(self.query._DOCUMENT_CACHE.clear)

    def cached(self, documents, *, projection="projection", generation="generation", classes=()):
        from types import SimpleNamespace
        from unittest.mock import patch

        descriptor = SimpleNamespace(projection_key=projection, target_generation_digest=generation)
        context = SimpleNamespace(provider_database=object())
        with patch.object(self.query, "_load_current_documents", return_value=documents) as load:
            result = self.query._cached_index(context, {}, descriptor, classes)
        load.assert_called_once()
        return result

    def test_fresh_contexts_reuse_derived_index_but_return_current_documents(self):
        from unittest.mock import patch

        first = (document("city", "San Francisco", (1.0, 0.0)),)
        second = (document("city", "San Francisco", (1.0, 0.0)),)
        with patch.object(self.query, "LexicalIndex", wraps=LexicalIndex) as constructor:
            old = self.cached(first)
            current = self.cached(second)
        self.assertEqual(constructor.call_count, 1)
        self.assertIs(current[0], second)
        self.assertIsNot(current[0][0], old[0][0])
        self.assertIs(current[1], old[1])
        self.assertEqual(current[2], old[2])
        self.assertEqual(current[1].scores(lexical_features("San Francisco")), {("city",): 1.0})

    def test_same_coordinates_require_exact_fresh_lexical_claim_vector_and_order(self):
        from copy import deepcopy

        first = (document("city", "San Francisco", (1.0, 0.0)),)
        original = self.cached(first)
        changed_claim = deepcopy(first[0].claim_payload)
        changed_claim["presentable_parent"]["version_brane_id"] = "new-parent-version"
        for replacement in (
            Document(
                first[0].key, first[0].claim_payload, first[0].vector, lexical_features("Ostrava")
            ),
            Document(first[0].key, changed_claim, first[0].vector, first[0].lexical),
            Document(first[0].key, first[0].claim_payload, (0.0, 1.0), first[0].lexical),
            Document(("new-key",), first[0].claim_payload, first[0].vector, first[0].lexical),
        ):
            with self.subTest(replacement=replacement.key):
                result = self.cached((replacement,))
                self.assertIsNot(result[1], original[1])
                self.assertNotEqual(result[2], original[2])
        pair = (first[0], document("other", "Ostrava", (0.0, 1.0)))
        ordered = self.cached(pair)
        reverse = self.cached(tuple(reversed(pair)))
        self.assertIsNot(ordered[1], reverse[1])
        self.assertEqual(
            reverse[1].passage_scores((lexical_features("Ostrava"),)),
            LexicalIndex(tuple(reversed(pair))).passage_scores((lexical_features("Ostrava"),)),
        )

    def test_projection_generation_and_target_class_partition_cache(self):
        documents = (document("city", "San Francisco", (1.0, 0.0)),)
        first = self.cached(documents)
        for coordinates in (
            {"projection": "other-privacy-tenant-corpus"},
            {"generation": "other-generation-recipe"},
            {"classes": ({"facet_id": "other-class"},)},
        ):
            with self.subTest(coordinates=coordinates):
                self.assertIsNot(self.cached(documents, **coordinates)[1], first[1])

    def test_failed_fresh_validation_never_uses_cached_index(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        documents = (document("city", "San Francisco", (1.0, 0.0)),)
        self.cached(documents)
        descriptor = SimpleNamespace(
            projection_key="projection", target_generation_digest="generation"
        )
        with (
            patch.object(
                self.query, "_load_current_documents", side_effect=RuntimeError("revoked")
            ),
            self.assertRaisesRegex(RuntimeError, "revoked"),
        ):
            self.query._cached_index(
                SimpleNamespace(provider_database=object()), {}, descriptor, ()
            )

    def test_empty_fresh_projection_clears_only_its_derived_entries(self):
        from unittest.mock import patch

        documents = (document("city", "San Francisco", (1.0, 0.0)),)
        self.cached(documents)
        other = self.cached(documents, projection="other")
        empty = self.cached(())
        self.assertEqual(empty[0], ())
        self.assertEqual(len(self.query._DOCUMENT_CACHE), 1)
        self.assertIs(self.cached(documents, projection="other")[1], other[1])
        with patch.object(self.query, "LexicalIndex", wraps=LexicalIndex) as constructor:
            self.cached(documents)
        self.assertEqual(constructor.call_count, 1)

    def test_cache_retains_keys_and_weights_without_documents_claims_or_vectors(self):
        first = document("city", "San Francisco", (1.0, 0.0))
        first.claim_payload["private_extra_metadata"] = "synthetic-sensitive-marker"
        lexical = self.cached((first,))[1]
        self.assertFalse(hasattr(lexical, "documents"))
        self.assertEqual(lexical.keys, (first.key,))
        self.assertNotIn("synthetic-sensitive-marker", repr(vars(lexical)))
        before = lexical.scores(lexical_features("San Francisco"))
        first.lexical.clear()
        first.claim_payload.clear()
        self.assertEqual(lexical.scores(lexical_features("San Francisco")), before)

    def test_lru_entry_and_aggregate_input_budgets_do_not_change_results(self):
        from unittest.mock import patch

        documents = (document("city", "San Francisco", (1.0, 0.0)),)
        for index in range(5):
            self.cached(documents, projection=str(index))
        self.assertEqual(len(self.query._DOCUMENT_CACHE), 4)
        self.assertNotIn("0", [key[0] for key in self.query._DOCUMENT_CACHE])
        self.cached(documents, projection="1")
        self.cached(documents, projection="5")
        self.assertNotIn("2", [key[0] for key in self.query._DOCUMENT_CACHE])
        for limits in ((1, 100, 10000), (100, 3, 10000), (100, 100, 100)):
            with (
                self.subTest(limits=limits),
                patch.object(self.query, "_LEXICAL_CACHE_LIMITS", limits),
            ):
                self.query._DOCUMENT_CACHE.clear()
                first = self.cached(documents, projection="first")
                second = self.cached(documents, projection="second")
                self.assertEqual(len(self.query._DOCUMENT_CACHE), 1)
                self.assertEqual(
                    first[1].scores(documents[0].lexical), second[1].scores(documents[0].lexical)
                )
        with patch.object(self.query, "_LEXICAL_CACHE_LIMITS", (1, 2, 10)):
            self.query._DOCUMENT_CACHE.clear()
            first = self.cached(documents)
            second = self.cached(documents)
        self.assertIsNot(first[1], second[1])
        self.assertEqual(len(self.query._DOCUMENT_CACHE), 0)
        self.assertEqual(
            first[1].scores(documents[0].lexical), second[1].scores(documents[0].lexical)
        )

    def test_concurrent_queries_share_only_derived_index(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from types import SimpleNamespace
        from unittest.mock import patch

        barrier = Barrier(4)
        construction_barrier = Barrier(4)
        descriptor = SimpleNamespace(
            projection_key="projection", target_generation_digest="generation"
        )
        contexts = tuple(
            SimpleNamespace(documents=(document("city", "San Francisco", (1.0, 0.0)),))
            for _ in range(4)
        )

        def load(*, context, **_):
            barrier.wait(timeout=5)
            return context.documents

        def build(items):
            construction_barrier.wait(timeout=5)
            return LexicalIndex(items)

        with (
            patch.object(self.query, "_load_current_documents", side_effect=load),
            patch.object(self.query, "LexicalIndex", side_effect=build) as constructor,
            ThreadPoolExecutor(max_workers=4) as pool,
        ):
            results = tuple(
                pool.map(
                    lambda context: self.query._cached_index(context, {}, descriptor, ()), contexts
                )
            )
        self.assertEqual(constructor.call_count, len(contexts))
        for context, result in zip(contexts, results, strict=True):
            self.assertIs(result[0], context.documents)
            self.assertIs(result[1], results[0][1])

    def test_provider_queries_with_new_sqlite_handles_reuse_only_derived_index(self):
        from unittest.mock import patch

        from support import ProviderDatabase, run_query
        from test_conversation_query import Context, ConversationQueryTests, message, request

        fixture = ConversationQueryTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        focus = message(100, "San Francisco")
        related = message(200, "San Francisco lead")
        final, _ = fixture.build(
            [focus, related],
            {"San Francisco": (1.0, 0.0, 0.0), "San Francisco lead": (1.0, 0.0, 0.0)},
            revision=1,
        )
        responses = []
        with (
            patch.object(self.query, "LexicalIndex", wraps=LexicalIndex) as constructor,
            patch.object(
                self.query, "_load_current_documents", wraps=self.query._load_current_documents
            ) as load,
        ):
            for _ in range(2):
                database = ProviderDatabase(fixture.database.path)
                try:
                    database.read_only = True
                    responses.append(
                        run_query(request(final, [focus], revision=1), Context(database, [focus]))
                    )
                finally:
                    database.close()
        self.assertEqual(constructor.call_count, 1)
        self.assertEqual(load.call_count, 2)
        self.assertEqual(responses[0]["state"], "ready")
        self.assertEqual(responses[0]["claims"], responses[1]["claims"])
        self.assertEqual([claim["target"] for claim in responses[1]["claims"]], [related["target"]])

    def test_unrelated_warm_projection_does_not_wait_for_cold_construction(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from types import SimpleNamespace
        from unittest.mock import patch

        building, release, second_read = Event(), Event(), Event()
        documents = (document("city", "San Francisco", (1.0, 0.0)),)
        warm = self.cached(documents, projection="True")

        def load(*, context, **_):
            if context.other:
                second_read.set()
            return documents

        def build(items):
            if not building.is_set():
                building.set()
                if not release.wait(5):
                    raise AssertionError("test construction was not released")
            return LexicalIndex(items)

        def invoke(other):
            return self.query._cached_index(
                SimpleNamespace(other=other),
                {},
                SimpleNamespace(projection_key=str(other), target_generation_digest="generation"),
                (),
            )

        with (
            patch.object(self.query, "_load_current_documents", side_effect=load),
            patch.object(self.query, "LexicalIndex", side_effect=build),
            ThreadPoolExecutor(max_workers=2) as pool,
        ):
            first = pool.submit(invoke, False)
            try:
                self.assertTrue(building.wait(5))
                second = pool.submit(invoke, True)
                self.assertTrue(second_read.wait(5))
                self.assertIs(second.result(5)[1], warm[1])
            finally:
                release.set()
            first_result, second_result = first.result(5), second.result(5)
        self.assertIsNot(first_result[1], second_result[1])
        self.assertEqual(
            first_result[1].scores(documents[0].lexical),
            second_result[1].scores(documents[0].lexical),
        )
