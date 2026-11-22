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


class CandidateHydrationTests(unittest.TestCase):
    def test_lexical_overlap_keeps_the_already_hydrated_native_candidate(self):
        from dataclasses import replace

        complete = document("candidate", "city river", (1.0, 0.0))
        metadata = replace(complete, vector=())
        focus = (
            (
                {"authority_id": "test/local", "brane_id": "focus", "version_brane_id": "focus"},
                (1.0, 0.0),
            ),
        )
        observed = []

        def hydrate(values):
            observed.extend(values)
            return values

        result, _, _ = rank_conversation(
            documents=(metadata,),
            focus=focus,
            nominate=lambda *_: (complete,),
            assessments=(),
            lexical_focus=lexical_features("city"),
            lexical_scores={complete.key: 1.0},
            hydrate=hydrate,
        )
        self.assertEqual(observed, [complete])
        self.assertEqual(result[0].document, complete)

    def test_candidate_and_feedback_hydration_preserve_exact_ranking(self):
        from dataclasses import replace

        complete = (
            document("first", "city", (1.0, 0.0)),
            document("second", "road", (0.0, 1.0)),
            document("promoted", "river", (0.6, 0.8)),
        )
        metadata = tuple(replace(item, vector=()) for item in complete)
        focus = (
            (
                {"authority_id": "test/local", "brane_id": "focus", "version_brane_id": "focus"},
                (1.0, 0.0),
            ),
        )
        assessments = (
            {
                "command": {
                    "kind": "context_usefulness",
                    "direction": 1,
                    "strength": 1,
                    "target": {
                        "authority_id": "test/local",
                        "brane_id": "promoted",
                        "version_id": "promoted",
                    },
                }
            },
        )
        common = dict(focus=focus, assessments=assessments, lexical_focus={}, lexical_scores={})
        expected = rank_conversation(documents=complete, nominate=lambda *_: complete[:2], **common)
        reads = []
        by_key = {item.key: item for item in complete}

        def hydrate(values):
            reads.append(tuple(item.key for item in values))
            return tuple(by_key[item.key] for item in values)

        actual = rank_conversation(
            documents=metadata, nominate=lambda *_: metadata[:2], hydrate=hydrate, **common
        )
        self.assertEqual(actual, expected)
        self.assertEqual(reads, [(complete[0].key, complete[1].key), (complete[2].key,)])
        with self.assertRaises(ValueError):
            rank_conversation(
                documents=metadata,
                nominate=lambda *_: metadata[:2],
                hydrate=lambda _: (complete[2],),
                **common,
            )


class NativeConversationBatchTests(unittest.TestCase):
    def test_many_focus_vectors_share_candidate_custody_and_rank_after_release(self):
        from dataclasses import replace
        from types import SimpleNamespace
        from unittest.mock import patch

        from relevance_local_vector import conversation, query

        focus = tuple(document(f"focus-{n}", "city river", (1.0, 0.0)) for n in range(12))
        related = document("related", "city river", (0.8, 0.6))
        documents = (*focus, related)
        metadata = tuple(replace(item, vector=(), candidate=object()) for item in documents)
        by_key = {item.key: item for item in documents}
        owned, snapshots, nominations = False, [], []
        view = object()

        def snapshot(work):
            nonlocal owned
            self.assertFalse(owned, "nested candidate snapshots are forbidden")
            snapshots.append(view)
            owned = True
            try:
                return work(view)
            finally:
                owned = False

        def hydrate(context, generation, classes, values, *, revision, view=None):
            def read(current):
                self.assertTrue(owned)
                self.assertIs(current, snapshots[-1])
                return tuple(by_key[item.key] for item in values)
            return snapshot(read) if view is None else read(view)

        def nominate(
            context, generation, classes, vector, count, *, revision, view=None,
            nomination_documents=None,
        ):
            self.assertEqual(tuple(nomination_documents.values()), metadata)
            def read(current):
                self.assertTrue(owned)
                self.assertIs(current, snapshots[-1])
                nominations.append((vector, count))
                return metadata[:count]
            return snapshot(read) if view is None else read(view)

        original_score = conversation.score_candidates
        def score(*args):
            self.assertFalse(owned, "exact CPU ranking must release storage first")
            return original_score(*args)

        def page(**_):
            self.assertFalse(owned)
            return dict(message_count=len(focus), next_cursor=None, items=[
                dict(reference=item.claim_payload["target"], text="city river") for item in focus
            ])

        context = SimpleNamespace(
            vector_space=SimpleNamespace(payload={"schema_id": "model.embed.vector_space.v1"}),
            projection_storage=SimpleNamespace(with_snapshot=snapshot), read_focus_page=page,
            read_feedback_page=lambda **_: dict(revision=0, items=[], next_cursor=None),
        )
        parsed = SimpleNamespace(target_classes=(), payload={
            "query": {"snapshot": {"message_count": len(focus), "feedback_revision": 0}},
            "max_results": 5,
        })
        generation = SimpleNamespace(target_generation_digest="generation", projection_key="key")
        route = dict(ranking={"algorithm_id": next(iter(query.NATIVE_ALGORITHM_DIGESTS))},
                     source_plugin_id="ai.branespace.core.conversations", corpus_revision=1)
        with (
            patch.object(query, "_cached_index", return_value=(metadata, LexicalIndex(metadata), "revision")),
            patch.object(query, "hydrate_native_documents", side_effect=hydrate),
            patch.object(query, "native_documents", side_effect=nominate),
            patch.object(query, "_coverage", return_value=("ready", {}, {})),
            patch.object(query, "_response_base", return_value={}),
            patch.object(query, "_validated_response", side_effect=lambda _, value: value),
            patch.object(query, "_claim", side_effect=lambda **v: {
                "target": v["document"].claim_payload["target"], "score": v["score"],
            }),
            patch.object(conversation, "score_candidates", side_effect=score),
        ):
            response = query._conversation_query(parsed, context, route, generation)
        self.assertEqual([item["target"] for item in response["claims"]],
                         [related.claim_payload["target"]])
        self.assertEqual(len(snapshots), 2)
        self.assertEqual(len({vector for vector, _ in nominations}), 1)
        self.assertEqual(len(nominations), 5)
        self.assertFalse(owned)


class NativeLexicalCacheTests(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from uuid import uuid4

        from branespace.kernel.domain.substrate.objects import ObjectId
        from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
            MessageLexicalDocument,
            MessageLexicalTerm,
        )

        from relevance_local_vector import native_lexical

        self.native = native_lexical
        with native_lexical._LOCK:
            native_lexical._CACHE.clear()
        self.addCleanup(native_lexical._CACHE.clear)
        self.generation = SimpleNamespace(
            target_generation_digest="generation",
            projection_key="projection",
            provider_runtime_artifact_digest="runtime",
            authority_binding_digest="authority",
        )
        self.header = SimpleNamespace(target_authority_id="test/local", source_plugin_id="test")
        self.facet = {
            "source_plugin_id": "test",
            "facet_id": "message.text",
            "facet_declaration_digest": "sha256:" + "a" * 64,
        }
        self.rows = tuple(
            sorted(
                (
                    MessageLexicalDocument(
                        str(uuid4()),
                        ObjectId.from_bytes(text.encode()),
                        tuple(
                            MessageLexicalTerm(token, count)
                            for token, count in sorted(lexical_features(text).items())
                        ),
                    )
                    for text in ("rare city river", "city street", "another valley")
                ),
                key=lambda row: row.message_id,
            )
        )
        self.revision, self.reads, self.allowed, self.snapshots = "revision-1", 0, True, 0
        self.enterContext(patch.object(native_lexical, "_generation", lambda *_: self.generation))
        self.enterContext(patch.object(native_lexical, "_message_facet", lambda *_: self.facet))
        view = SimpleNamespace(
            generation=lambda: self.header,
            lexical_revision=lambda: self.revision,
            vector_count=lambda: len(self.rows),
            lexical_documents=self.read_page,
        )

        def snapshot(work):
            self.snapshots += 1
            if not self.allowed:
                raise RuntimeError("Synthetic revoked query")
            return work(view)

        self.context = SimpleNamespace(
            vector_space=SimpleNamespace(dimensions=3),
            projection_storage=SimpleNamespace(with_snapshot=snapshot),
        )

    def read_page(self, *, after_message_id=None):
        self.reads += 1
        return tuple(
            row
            for row in self.rows
            if after_message_id is None or row.message_id > after_message_id
        )[:32]

    def read(self):
        return self.native.read_corpus(self.context, self.generation, ())

    def test_fresh_authorized_cache_hit_keeps_global_lexical_statistics_without_vectors(self):
        first, index, revision = self.read()
        second, reused, same = self.read()
        self.assertEqual(self.reads, 1)
        self.assertEqual(self.snapshots, 2)
        self.assertIs(index, reused)
        self.assertEqual(revision, same)
        self.assertEqual(first, second)
        self.assertIsNot(first[0], second[0])
        self.assertTrue(all(not item.vector for item in first))
        self.assertEqual(index.idf, LexicalIndex(first).idf)
        self.assertEqual(
            index.scores(lexical_features("rare city")),
            LexicalIndex(first).scores(lexical_features("rare city")),
        )
        with self.native._LOCK:
            retained = next(iter(self.native._CACHE.values()))[0]
        self.assertTrue(
            all(
                not hasattr(row, "vector_f32le") and not hasattr(row, "claim_payload")
                for row in retained
            )
        )
        self.allowed = False
        with self.assertRaises(RuntimeError):
            self.read()

    def test_revision_change_back_and_authority_partition_force_fresh_read(self):
        _, index, _ = self.read()
        original = self.rows
        self.rows, self.revision = original[:1], "revision-2"
        _, changed, _ = self.read()
        self.assertIsNot(changed, index)
        self.rows, self.revision = original, "revision-3"
        _, restored, _ = self.read()
        self.assertIsNot(restored, index)
        self.assertEqual(restored.idf, index.idf)
        self.generation.authority_binding_digest = "new-authority"
        self.read()
        self.assertEqual(self.reads, 4)

    def test_empty_revision_replaces_prior_corpus_and_revocation_still_fails(self):
        from unittest.mock import patch

        self.read()
        self.revision = "revision-2"
        with patch.object(self, "rows", ()):
            documents, index, _ = self.read()
        self.assertEqual(documents, ())
        self.assertEqual(index.keys, ())
        self.allowed = False
        with self.assertRaises(RuntimeError):
            self.read()


class RecordProjectionReadTests(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace

        from relevance_local_vector import projection
        from relevance_local_vector.vectors import encode_f32

        self.projection, self.space = projection, SimpleNamespace(dimensions=3)
        self.facets, declarations, self.rows = [], [], []
        for index, name in enumerate(("note", "title")):
            digest = "sha256:" + str(index) * 64
            facet = {
                "source_plugin_id": "test.records",
                "facet_id": "record." + name,
                "facet_declaration_digest": digest,
            }
            self.facets.append(facet)
            declarations.append(
                SimpleNamespace(
                    facet_id=facet["facet_id"],
                    stable_brane_type="test.record",
                    version_brane_type="test.record.version",
                    presentable_source_relation_type="test.record.has_version",
                )
            )
            self.rows.append(
                SimpleNamespace(
                    source=SimpleNamespace(
                        record_id="record",
                        version_id="version",
                        key=("version", digest),
                        content_object_id=SimpleNamespace(value="sha256:" + "a" * 64),
                        facet_id=facet["facet_id"],
                        facet_declaration_digest=digest,
                    ),
                    vector_f32le=encode_f32((1.0, 0.0, 0.0)),
                    lexical_terms=(),
                )
            )
        self.header = SimpleNamespace(
            source_plugin_id="test.records",
            target_authority_id="test.records/local",
            semantic_facets=tuple(declarations),
            facets=SimpleNamespace(
                declarations=tuple(
                    SimpleNamespace(
                        facet_id=facet["facet_id"],
                        facet_declaration_digest=facet["facet_declaration_digest"],
                        payload={
                            key: value for key, value in facet.items() if key != "source_plugin_id"
                        },
                    )
                    for facet in self.facets
                )
            ),
        )
        self.cursors = []

        def page(*, after=None):
            self.cursors.append(after)
            return tuple(row for row in self.rows if after is None or row.source.key > after)[:1]

        self.view = SimpleNamespace(vector_count=lambda: len(self.rows), record_vectors=page)
        self.target_classes = tuple(
            facet | {"brane_type_id": "test.record", "version_brane_type_id": "test.record.version"}
            for facet in self.facets
        )

    def read(self, classes):
        return self.projection._record_documents(self.view, self.header, self.space, classes)

    def test_filtering_first_facet_does_not_truncate_later_pages(self):
        (document,) = self.read(self.target_classes[1:])
        self.assertEqual(self.cursors, [None, self.rows[0].source.key])
        self.assertEqual(document.claim_payload["facet"], self.facets[1])
        self.assertEqual(document.claim_payload["target"]["version_brane_id"], "version")
        self.assertEqual(
            document.claim_payload["source_lineage"],
            [
                {
                    "relation_type_id": "test.record.has_version",
                    "source": document.claim_payload["target"],
                }
            ],
        )
        self.assertEqual(document.vector, (1.0, 0.0, 0.0))
        self.assertIsNone(document.candidate)

    def test_distinct_facets_are_preserved_before_record_ranking(self):
        documents = self.read(self.target_classes)
        self.assertEqual(len(documents), 2)
        self.assertNotEqual(documents[0].key, documents[1].key)
        self.assertNotEqual(
            documents[0].claim_payload["evidence"], documents[1].claim_payload["evidence"]
        )

    def test_unknown_facet_is_rejected_and_oversized_corpus_is_not_read(self):
        self.rows[0].source.facet_declaration_digest = "sha256:" + "f" * 64
        with self.assertRaises(RuntimeError):
            self.read(self.target_classes)
        self.cursors.clear()
        self.view.vector_count = lambda: 4097
        with self.assertRaises(RuntimeError):
            self.read(self.target_classes)
        self.assertEqual(self.cursors, [])


class CompleteCandidateUnionTests(unittest.TestCase):
    def test_complete_union_stops_nomination_but_keeps_every_scoring_anchor(self):
        one = document("one", "", (1.0, 0.0))
        two = document("two", "", (0.0, 1.0))
        first = document("focus-one", "", (1.0, 0.0))
        second = document("focus-two", "", (0.0, 1.0))
        nominations = []

        def nominate(vector, count):
            nominations.append((vector, count))
            return one, two

        ranked, _, count = rank_conversation(
            documents=(one, two),
            focus=tuple((item.claim_payload["target"], item.vector) for item in (first, second)),
            nominate=nominate, assessments=(),
        )
        self.assertEqual(len(nominations), 1)
        self.assertEqual(count, 2)
        self.assertEqual([item.cosine for item in ranked], [1.0, 1.0])
        self.assertEqual([item.context_match for item in ranked],
                         [first.claim_payload["target"], second.claim_payload["target"]])


class NativeNominationHydrationTests(unittest.TestCase):
    def setUp(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from uuid import uuid4

        from branespace.kernel.domain.substrate.objects import ObjectId
        from branespace.plugin_api.contracts.relevance.projection_storage_v1 import MessageVector

        from relevance_local_vector import native_lexical, projection
        from relevance_local_vector.vectors import encode_f32

        self.projection, self.native = projection, native_lexical
        self.generation = object()
        self.header = SimpleNamespace(target_authority_id="test/local")
        self.facet = dict(source_plugin_id="test", facet_id="message.text",
                          facet_declaration_digest="sha256:" + "a" * 64)
        self.rows = tuple(MessageVector(str(uuid4()), ObjectId.from_bytes(str(n).encode()),
                                        encode_f32(vector), ())
                          for n, vector in enumerate(((1.0, 0.0), (0.8, 0.6), (0.0, 1.0))))
        self.space = SimpleNamespace(dimensions=2)
        self.metadata = tuple(projection._document(row, self.header, self.space, self.facet,
                                                    lexical_only=True) for row in self.rows)
        self.by_candidate = {item.candidate: item for item in self.metadata}
        self.candidates = tuple(self.by_candidate)
        self.reads = []
        self.revision, self.current_generation = "revision", self.generation
        self.view = SimpleNamespace(generation=lambda: self.header,
                                    lexical_revision=lambda: self.revision,
                                    native_candidates=lambda **_: self.candidates,
                                    candidate_vectors=self.read_vectors)
        self.context = SimpleNamespace(vector_space=self.space)
        for module in (projection, native_lexical):
            self.enterContext(patch.object(module, "_generation", lambda *_: self.current_generation))
            self.enterContext(patch.object(module, "_message_facet", lambda *_: self.facet))

    def read_vectors(self, candidates):
        self.reads.append(candidates)
        by_id = {row.message_id: row for row in self.rows}
        return tuple(by_id[item.message_id] for item in candidates)

    def nominate(self):
        return self.projection.native_documents(
            self.context, self.generation, (), (1.0, 0.0), 10, revision="revision",
            view=self.view, nomination_documents=self.by_candidate,
        )

    def test_overlapping_nominations_hydrate_only_the_selected_union(self):
        self.candidates = tuple(reversed(tuple(self.by_candidate)[:2]))
        first = self.nominate()
        self.candidates = tuple(self.by_candidate)[1:]
        second = self.nominate()
        self.assertEqual(first, (self.metadata[1], self.metadata[0]))
        self.assertEqual(second, self.metadata[1:])
        self.assertEqual(self.reads, [])
        selected = tuple({item.key: item for item in (*first, *second)}.values())
        hydrated = self.native.hydrate(self.context, self.generation, (), selected,
                                       revision="revision", view=self.view)
        self.assertEqual(tuple(item.key for item in hydrated), tuple(item.key for item in selected))
        self.assertEqual(sum(map(len, self.reads)), 3)
        self.assertTrue(all(len(item.vector) == 2 for item in hydrated))
        # Other callers retain the original exact hydration behavior.
        self.reads.clear()
        ordinary = self.projection.native_documents(
            self.context, self.generation, (), (1.0, 0.0), 10,
            revision="revision", view=self.view,
        )
        self.assertEqual(len(ordinary), 2)
        self.assertEqual(sum(map(len, self.reads)), 2)
        self.assertTrue(all(len(item.vector) == 2 for item in ordinary))

    def test_changed_generation_revision_or_exact_content_never_reuses_metadata(self):
        from dataclasses import replace

        from branespace.kernel.domain.substrate.objects import ObjectId

        from relevance_local_vector.validation import LocalVectorRelevanceUnavailable

        self.current_generation = object()
        with self.assertRaises(LocalVectorRelevanceUnavailable):
            self.nominate()
        self.current_generation, self.revision = self.generation, "changed"
        with self.assertRaises(LocalVectorRelevanceUnavailable):
            self.nominate()
        self.revision = "revision"
        self.candidates = (replace(self.candidates[0], content_object_id=ObjectId.from_bytes(b"drift")),)
        with self.assertRaises(LocalVectorRelevanceUnavailable):
            self.nominate()
        self.assertEqual(self.reads, [])
