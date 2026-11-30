"""Plugin strategy behavior through the selected-database callback contract."""

import struct
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from branespace.plugin_api.memory.corpus_v1 import (
    MemoryNativeSearchProfile,
    MemoryRecallCandidate,
    MemoryRetainedItem,
)
from corpus_fixture import (
    _CorpusView,
    _ProviderDatabase,
    _retention_payload,
    _StructuredContext,
    _VectorSpace,
    embedding_response,
)

from memory_runtime import runtime
from memory_runtime import strategy as values
from memory_runtime.selected_corpus import resolve_active_generation


class LocalVectorMemoryStrategyTests(unittest.TestCase):
    def setUp(self):
        self.database = _ProviderDatabase()

    def context(self, *facts, **kwargs):
        return _StructuredContext(
            self.database, inference_output=_retention_payload(*facts), **kwargs
        )

    def observe(self, context, text="Synthetic source"):
        return runtime.handle_observe(SimpleNamespace(text_inputs=(text,)), context)

    def seed(self):
        self.observe(self.context("Synthetic durable fact"))
        return self.database.generation

    def candidates(self, count):
        self.database.candidates = [
            MemoryRecallCandidate(
                n + 1,
                "other.causal",
                MemoryRetainedItem(
                    f"memory-{n:05}", 1, f"fact-{n}", struct.pack("<3f", 1.0, 0.0, 0.0)
                ),
            )
            for n in range(count)
        ]

    def test_initial_retention_pin_and_cosine_recall_use_typed_values(self):
        context = self.context("A stable fact")
        self.assertEqual(self.observe(context)["disposition"], "retained")
        self.assertEqual(len(context.inference_calls), 1)
        self.assertEqual(context.embedding_calls, [("A stable fact",)])
        pin = self.database.with_transaction(
            lambda view: resolve_active_generation(
                SimpleNamespace(), SimpleNamespace(provider_database=view)
            )
        )
        self.assertEqual(pin["generation_pin"], self.database.generation.generation_pin)
        self.assertEqual(
            pin["vector_space_digest"], self.database.generation.vector_space.digest
        )
        result = runtime.handle_recall(None, self.context(causal_id="other"))
        self.assertEqual(result["items"], [{"text": "A stable fact"}])

    def test_duplicate_observations_preserve_subjects_and_qualifiers(self):
        first = self.context(
            "The user is interested in optics.",
            "The user uses Atlas to manage domains.",
        )
        self.assertEqual(self.observe(first)["disposition"], "retained")
        repeated = self.context(
            "The user's interests include optics",
            "The user manages domains using Atlas.",
        )
        self.assertEqual(self.observe(repeated)["disposition"], "declined")
        self.assertFalse(self.database.receipts[repeated.observation_id].items)
        new = (
            "The user's organization is interested in optics.",
            "The user is not interested in optics.",
            "The user studied optics in 2008.",
            "The user studied optics in 2012.",
        )
        mixed = self.context("The user has an interest in optics.", *new)
        self.assertEqual(self.observe(mixed)["disposition"], "retained")
        self.assertEqual(
            tuple(
                i.proposition
                for i in self.database.receipts[mixed.observation_id].items
            ),
            new,
        )
        self.assertEqual(len(self.database.candidates), 6)
        self.assertEqual(len(mixed.inference_calls), 1)
        with patch.object(_CorpusView, "retain_new", None):
            self.assertEqual(
                self.observe(self.context("A fact on an older Core."))["disposition"],
                "retained",
            )

    def test_empty_corpus_pin_is_content_free(self):
        result = self.database.with_transaction(
            lambda view: resolve_active_generation(
                SimpleNamespace(), SimpleNamespace(provider_database=view)
            )
        )
        self.assertEqual(result["state"], "empty")
        self.assertIsNone(result["generation_pin"])
        self.assertIsNone(result["vector_space_digest"])

    def test_decline_stores_only_content_free_receipt(self):
        context = self.context()
        self.assertEqual(
            self.observe(context, "private input sentinel")["disposition"], "declined"
        )
        self.assertEqual(self.database.receipts[context.observation_id].items, ())
        self.assertEqual(self.database.candidates, [])
        self.assertIsNone(self.database.generation)
        self.assertEqual(context.embedding_calls, [])
        self.assertNotIn("private input sentinel", repr(self.database.receipts))

    def test_reserved_observation_resumes_without_new_identity(self):
        context = self.context("fact")
        context._inference_output = "invalid"
        with self.assertRaises(values.LocalVectorMemoryError):
            self.observe(context)
        before = self.database.receipts[context.observation_id].identity
        context._inference_output = _retention_payload("fact")
        self.assertEqual(self.observe(context)["disposition"], "retained")
        self.assertEqual(
            self.database.receipts[context.observation_id].identity, before
        )
        self.assertEqual(self.database.retains, 1)

    def test_replay_binding_mismatch_fails_before_a_model_call(self):
        original = self.context("fact")
        self.observe(original)
        replay = self.context("ignored", observation_id=original.observation_id)
        replay.operation_binding_digest = "sha256:" + "4" * 64
        with self.assertRaises(values.LocalVectorMemoryError):
            self.observe(replay)
        self.assertEqual(replay.inference_calls, [])
        self.assertEqual(replay.embedding_calls, [])
        self.assertEqual(self.database.retains, 1)

    def test_same_dimensions_with_different_model_revision_are_rejected(self):
        first = self.context("fact")
        self.observe(first)
        stored = self.database.candidates[0].item.vector_f32le
        replay = self.context(
            "unused",
            observation_id=first.observation_id,
            vector_space=_VectorSpace(revision_id="other.weights"),
        )
        with self.assertRaises(values.LocalVectorMemoryError):
            self.observe(replay)
        self.assertEqual(replay.inference_calls, [])
        self.assertEqual(self.database.candidates[0].item.vector_f32le, stored)
        self.assertEqual(self.database.retains, 1)

    def test_generation_change_during_embedding_prevents_retention_commit(self):
        generation = self.seed()
        context = self.context("new fact")
        original = context.embed_documents

        def drift(**kwargs):
            self.database.generation = replace(generation, generation_pin=str(uuid4()))
            return original(**kwargs)

        context.embed_documents = drift
        with self.assertRaises(values.LocalVectorMemoryError):
            self.observe(context)
        self.assertEqual(
            self.database.receipts[context.observation_id].disposition, "reserved"
        )
        self.assertEqual(self.database.retains, 1)

    def test_invalid_vectors_fail_before_retention_commit(self):
        cases = [
            (0.0, 0.0, 0.0),
            (float("nan"), 0.0, 0.0),
            (float("inf"), 0.0, 0.0),
            (1.0, 0.0),
        ]
        for vector in cases:
            with self.subTest(vector=vector):
                context = self.context("fact", document_vectors={"fact": vector})
                with self.assertRaises(values.LocalVectorMemoryError):
                    self.observe(context)
                self.assertEqual(
                    self.database.receipts[context.observation_id].disposition,
                    "reserved",
                )
        context = self.context(
            "fact",
            vector_space=_VectorSpace(normalization="unit_l2"),
            document_vectors={"fact": (2.0, 0.0, 0.0)},
        )
        with self.assertRaises(values.LocalVectorMemoryError):
            self.observe(context)
        self.assertEqual(self.database.retains, 0)

    def test_embedding_batch_count_must_match_propositions(self):
        context = self.context("one", "two")
        context.embed_documents = lambda **kwargs: embedding_response(
            ((1.0, 0.0, 0.0),), context.vector_space
        )
        with self.assertRaises(values.LocalVectorMemoryError):
            self.observe(context)
        self.assertEqual(self.database.retains, 0)

    def test_recall_orders_scores_deduplicates_and_applies_result_bound(self):
        self.seed()
        self.candidates(12)
        # A lower cosine candidate cannot outrank any perfect candidate.
        self.database.candidates[0] = replace(
            self.database.candidates[0],
            item=replace(
                self.database.candidates[0].item,
                vector_f32le=struct.pack("<3f", 0.5, 0.5, 0.0),
            ),
        )
        self.database.candidates[1] = replace(
            self.database.candidates[1],
            item=replace(self.database.candidates[1].item, proposition="fact-2"),
        )
        result = runtime.handle_recall(None, self.context(causal_id="query"))
        self.assertEqual(
            [v["text"] for v in result["items"]], [f"fact-{n}" for n in range(2, 10)]
        )

    def test_recall_holds_snapshot_high_water_during_concurrent_retention(self):
        self.seed()
        self.candidates(8)
        context = self.context(causal_id="query")
        original = context.embed_query

        def append():
            self.database.candidates.append(
                MemoryRecallCandidate(
                    9,
                    "other.causal",
                    MemoryRetainedItem(
                        "new", 1, "new fact", struct.pack("<3f", 1.0, 0.0, 0.0)
                    ),
                )
            )
            return original()

        context.embed_query = append
        result = runtime.handle_recall(None, context)
        self.assertEqual(
            [v["text"] for v in result["items"]], [f"fact-{n}" for n in range(8)]
        )

    def test_recall_rejects_candidate_overflow_and_generation_drift(self):
        generation = self.seed()
        self.candidates(values.MAX_SCAN_CANDIDATES + 1)
        with self.assertRaises(values.LocalVectorMemoryError):
            runtime.handle_recall(None, self.context(causal_id="query"))
        self.candidates(1)
        context = self.context(causal_id="query")
        original = context.embed_query

        def drift():
            self.database.generation = replace(generation, generation_pin=str(uuid4()))
            return original()

        context.embed_query = drift
        with self.assertRaises(values.LocalVectorMemoryError):
            runtime.handle_recall(None, context)

    def test_invalid_input_never_reaches_storage_or_models(self):
        for inputs in (
            [],
            (),
            ("",),
            ("x" * 32769,),
            ("\ud800",),
            tuple("a" for _ in range(65)),
        ):
            with self.subTest(size=len(inputs)):
                context = self.context()
                with self.assertRaises(values.LocalVectorMemoryError):
                    runtime.handle_observe(SimpleNamespace(text_inputs=inputs), context)
                self.assertEqual(context.inference_calls, [])
        self.assertEqual(self.database.transaction_count, 0)

    def test_selected_storage_failure_has_no_sql_or_ordinary_inference_fallback(self):
        context = self.context("fact")

        def unavailable(_work):
            raise RuntimeError("private storage diagnostic")

        with (
            patch.object(
                context.provider_database, "with_transaction", side_effect=unavailable
            ) as call,
            self.assertRaisesRegex(
                values.LocalVectorMemoryError, "^local vector Memory operation failed$"
            ),
        ):
            self.observe(context)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(context.inference_calls, [])
        self.assertEqual(context.embedding_calls, [])

    def test_native_nomination_keeps_plugin_cosine_ranking_and_deduplication(self):
        self.seed()
        self.candidates(12)
        chosen = list(reversed(self.database.candidates[:10]))
        chosen[0] = replace(
            chosen[0],
            item=replace(chosen[0].item, vector_f32le=struct.pack("<3f", 0, 1, 0)),
        )
        chosen[1] = replace(
            chosen[1], item=replace(chosen[1].item, proposition="fact-7")
        )
        for algorithm in ("ivf", "hnsw"):
            with self.subTest(algorithm=algorithm):
                profile = MemoryNativeSearchProfile(
                    "test." + algorithm + ".v1",
                    "sha256:" + "a" * 64,
                    algorithm,
                    "float32",
                    "cosine",
                )
                with (
                    patch.object(
                        _CorpusView, "native_search_profile", return_value=profile
                    ),
                    patch.object(
                        _CorpusView,
                        "search_native",
                        create=True,
                        return_value=tuple(chosen),
                    ) as search,
                    patch.object(
                        _CorpusView,
                        "read_page",
                        side_effect=AssertionError("exact scan"),
                    ),
                ):
                    result = runtime.handle_recall(
                        None, self.context(causal_id="query")
                    )
                self.assertEqual(
                    [v["text"] for v in result["items"]],
                    [f"fact-{i}" for i in range(8)],
                )
                search.assert_called_once_with(
                    profile=profile, query_f32le=struct.pack("<3f", 1, 0, 0), limit=32
                )

    def test_failed_native_query_does_not_fall_back_to_scan(self):
        self.seed()
        for algorithm in ("ivf", "hnsw"):
            with self.subTest(algorithm=algorithm):
                profile = MemoryNativeSearchProfile(
                    "test." + algorithm + ".v1",
                    "sha256:" + "a" * 64,
                    algorithm,
                    "float32",
                    "cosine",
                )
                with (
                    patch.object(
                        _CorpusView, "native_search_profile", return_value=profile
                    ),
                    patch.object(
                        _CorpusView,
                        "search_native",
                        create=True,
                        side_effect=RuntimeError("synthetic unavailable"),
                    ),
                    patch.object(
                        _CorpusView,
                        "read_page",
                        side_effect=AssertionError("exact scan"),
                    ) as scan,
                    self.assertRaises(values.LocalVectorMemoryError),
                ):
                    runtime.handle_recall(None, self.context(causal_id="query"))
                scan.assert_not_called()

    def test_unsupported_native_profile_is_not_reinterpreted(self):
        self.seed()
        profile = MemoryNativeSearchProfile(
            "test.other.v1", "sha256:" + "a" * 64, "other", "float32", "cosine"
        )
        context = self.context(causal_id="query")
        with (
            patch.object(_CorpusView, "native_search_profile", return_value=profile),
            patch.object(_CorpusView, "read_page") as scan,
            self.assertRaises(values.LocalVectorMemoryError),
        ):
            runtime.handle_recall(None, context)
        scan.assert_not_called()
        self.assertEqual(context.embedding_calls, [])
