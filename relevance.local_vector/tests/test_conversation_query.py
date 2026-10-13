import tempfile
import unittest
from pathlib import Path

from branespace.kernel.domain.substrate.json_values import to_json_compatible
from branespace.plugin_api.contracts.relevance.query_v1 import (
    RelevanceQueryAuthorityScope,
    RelevanceQueryRequest,
    relevance_query_request_digest,
    relevance_query_route_digest,
)
from support import (
    ProviderDatabase,
    QueryContext,
    WorkerContext,
    base_generation_from_worker,
    projection_item,
    query_request,
    ranking_from_worker,
    run_query,
    run_worker,
    vector_space,
    worker_request,
)

from relevance_local_vector.query import _DOCUMENT_CACHE
from relevance_local_vector.validation import LocalVectorRelevanceError

SOURCE = "ai.branespace.core.conversations"
AUTHORITY = SOURCE + "/local"
CORPUS = "core.conversation.messages"


def message(number, text):
    item = projection_item(
        stable=number, version=number, text=text, authority_id=AUTHORITY, source_plugin_id=SOURCE
    )
    for field in ("target", "presentable_parent"):
        item[field]["brane_type_id"] = item[field]["version_brane_type_id"] = "core.message"
    item["source_lineage"] = []
    return item


def request(finalized, focus, revision=3, feedback_revision=0):
    first = focus[0]
    original = query_request(
        ranking=ranking_from_worker(finalized),
        corpus_revision=revision,
        source_plugin_id=SOURCE,
        authority_id=AUTHORITY,
        corpus_id=CORPUS,
        target_classes=[
            {
                "source_plugin_id": SOURCE,
                "brane_type_id": "core.message",
                "version_brane_type_id": "core.message",
                **{k: first["facet"][k] for k in ("facet_id", "facet_declaration_digest")},
            }
        ],
    )
    payload = to_json_compatible(original.payload)
    payload["query"] = {
        "mode": "authority_query",
        "modality": "text",
        "material_class": "conversation.message_references",
        "snapshot": {"message_count": len(focus), "feedback_revision": feedback_revision},
    }
    payload["authority_scope"]["disclosure"]["material_class"] = "conversation.message_references"
    payload["route"]["authority_scope_digest"] = RelevanceQueryAuthorityScope.from_payload(
        payload["authority_scope"]
    ).digest
    payload["route"]["route_digest"] = relevance_query_route_digest(
        {key: value for key, value in payload["route"].items() if key != "route_digest"}
    )
    payload["operation_seal"]["authority_scope_digest"] = payload["route"]["authority_scope_digest"]
    payload["operation_seal"]["route_digest"] = payload["route"]["route_digest"]
    payload["operation_seal"]["request_digest"] = relevance_query_request_digest(
        {key: value for key, value in payload.items() if key != "operation_seal"}
    )
    return RelevanceQueryRequest.from_payload(payload)


class Context(QueryContext):
    def __init__(self, database, focus, votes=(), feedback_revision=0):
        super().__init__(database, query_vector=(1.0, 0.0, 0.0))
        self.focus = sorted(focus, key=lambda item: item["target"]["brane_id"])
        self.votes = votes
        self.feedback_revision = feedback_revision
        self.focus_page_calls = []

    def read_focus_page(self, *, after="", limit=128, include_text=False):
        self.focus_page_calls.append((after, limit, include_text))
        remaining = [item for item in self.focus if item["target"]["brane_id"] > after]
        page = remaining[:limit]
        return {
            "message_count": len(self.focus),
            "items": [
                {
                    "reference": item["target"],
                    **({"text": item["document_text"]} if include_text else {}),
                }
                for item in page
            ],
            "next_cursor": page[-1]["target"]["brane_id"] if len(remaining) > limit else None,
        }

    def read_feedback_page(self, **_):
        return {"items": self.votes, "next_cursor": None, "revision": self.feedback_revision}


class ConversationQueryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.database = ProviderDatabase(Path(self.temp.name) / "provider.sqlite3")
        self.addCleanup(self.database.close)
        _DOCUMENT_CACHE.clear()

    def build(self, items, vectors, generation=1, revision=3, base=None, tombstones=None):
        context = WorkerContext(self.database, document_vectors=vectors)
        common = dict(
            index_generation=generation,
            target_corpus_revision=revision,
            source_authority_id=AUTHORITY,
            target_authority_id=AUTHORITY,
            source_plugin_id=SOURCE,
            corpus_id=CORPUS,
            base_generation=base,
        )
        if base is not None:
            run_worker(
                worker_request(operation=generation * 1000 - 1, operation_kind="seed", **common),
                context,
            )
        for offset in range(0, max(len(items), 1), 64):
            run_worker(
                worker_request(
                    operation=generation * 1000 + offset // 64,
                    operation_kind="apply",
                    batch=100 + offset,
                    items=items[offset : offset + 64],
                    tombstones=tombstones,
                    indexed_through_revision=revision
                    if not items
                    else min(offset // 64 + 1, revision),
                    **common,
                ),
                context,
            )
        finalized = run_worker(
            worker_request(operation=generation * 1000 + 9, operation_kind="finalize", **common),
            context,
        )
        return finalized, context

    def test_retained_focus_cached_embeddings_feedback_and_archive_generation(self):
        focus = [message(100 + i, "old topic" if i == 0 else "new topic") for i in range(130)]
        old = message(400, "Qt 多平台")
        other = message(401, "new topic answer")
        low = message(402, "less related")
        vectors = {
            "old topic": (1.0, 0.0, 0.0),
            "new topic": (0.0, 1.0, 0.0),
            "Qt 多平台": (1.0, 0.0, 0.0),
            "new topic answer": (0.0, 1.0, 0.0),
            "less related": (0.7, 0.7, 0.14),
        }
        final, worker = self.build(focus + [old, other, low], vectors)
        context = Context(self.database, focus)
        response = run_query(request(final, focus), context)
        self.assertEqual(response["state"], "ready", response)
        self.assertEqual(len(response["claims"]), 3)
        self.assertTrue(
            all(claim["score"]["metric"] == "cosine_similarity" for claim in response["claims"])
        )
        self.assertEqual(context.embedding_calls, 0)
        old_claim = next(c for c in response["claims"] if c["target"] == old["target"])
        self.assertEqual(old_claim["context_match"], focus[0]["target"])
        self.assertTrue(worker.embedding_calls)
        votes = [
            {
                "command": {
                    "kind": "context_usefulness",
                    "direction": 1,
                    "strength": 3,
                    "target": {
                        "authority_id": AUTHORITY,
                        "brane_id": low["target"]["brane_id"],
                        "version_id": low["target"]["version_brane_id"],
                    },
                }
            }
        ]
        reranked = run_query(
            request(final, focus, feedback_revision=1), Context(self.database, focus, votes, 1)
        )
        promoted = next(claim for claim in reranked["claims"] if claim["target"] == low["target"])
        original = next(claim for claim in response["claims"] if claim["target"] == low["target"])
        self.assertEqual(promoted["score"], original["score"])
        self.assertGreater(float(promoted["priority"]), float(promoted["score"]["value"]))
        second, worker2 = self.build(
            [],
            {},
            generation=2,
            revision=4,
            base=base_generation_from_worker(final),
            tombstones=[{"target": low["target"], "facet": low["facet"]}],
        )
        after_archive = run_query(
            request(second, focus, revision=4, feedback_revision=1),
            Context(self.database, focus, votes, 1),
        )
        self.assertEqual(after_archive["state"], "ready", after_archive)
        self.assertNotIn(low["target"], [claim["target"] for claim in after_archive["claims"]])
        self.assertEqual(worker2.embedding_calls, [])

    def test_focus_membership_is_read_once_across_multiple_pages(self):
        focus = [message(100 + index, "topic") for index in range(130)]
        candidate = message(400, "related topic")
        finalized, _ = self.build(
            focus + [candidate],
            {"topic": (1.0, 0.0, 0.0), "related topic": (1.0, 0.0, 0.0)},
        )
        context = Context(self.database, focus)
        response = run_query(request(finalized, focus), context)
        self.assertEqual(response["state"], "ready")
        self.assertEqual([claim["target"] for claim in response["claims"]], [candidate["target"]])
        self.assertEqual(len(context.focus_page_calls), 2)
        self.assertTrue(all(include_text for _, _, include_text in context.focus_page_calls))
        self.assertEqual(context.embedding_calls, 0)

    def test_duplicate_membership_cannot_replace_a_sealed_focus_reference(self):
        focus = [message(100, "first topic"), message(101, "second topic")]
        candidate = message(400, "related topic")
        finalized, _ = self.build(
            focus + [candidate],
            {item["document_text"]: (1.0, 0.0, 0.0) for item in focus + [candidate]},
            revision=1,
        )
        context = Context(self.database, focus)
        original_read = context.read_focus_page

        def duplicate_page(**kwargs):
            page = original_read(**kwargs)
            page["items"][1] = dict(page["items"][0])
            return page

        context.read_focus_page = duplicate_page
        with self.assertRaises(LocalVectorRelevanceError):
            run_query(request(finalized, focus, revision=1), context)
        self.assertEqual(context.embedding_calls, 0)

    def test_empty_promoted_corpus_needs_no_focus_embedding_or_feedback(self):
        # A newly enabled source has nothing to rank. Even a huge or remote
        # focus cannot contribute a candidate to this proven empty generation.
        finalized, _ = self.build([], {}, revision=0)
        focus = [message(100, "Never disclose this for an empty target")]
        context = Context(self.database, focus)

        def forbidden(**_kwargs):
            self.fail("empty generation must not read or embed the focus")

        context.read_focus_page = forbidden
        context.embed_focus_page = forbidden
        context.read_feedback_page = forbidden
        response = run_query(request(finalized, focus, revision=0), context)
        self.assertEqual(response["state"], "ready")
        self.assertEqual(response["claims"], [])
        self.assertEqual(context.embedding_calls, 0)
        # A warm empty-target cache still requires the exact embedding space.
        context.vector_space = vector_space(dimensions=4)
        unavailable = run_query(request(finalized, focus, revision=0), context)
        self.assertEqual(unavailable["state"], "unavailable")
        self.assertEqual(unavailable["claims"], [])
        context.vector_space = vector_space()

        class RevokedDatabase:
            def with_transaction(self, callback):
                raise RuntimeError("authority revoked")

        context.provider_database = RevokedDatabase()
        with self.assertRaises(LocalVectorRelevanceError):
            run_query(request(finalized, focus, revision=0), context)
        self.assertEqual(context.embedding_calls, 0)


class LineageSnapshotQueryTests(unittest.TestCase):
    def setUp(self):
        import test_generation_compaction as fixture

        self.fixture = fixture.GenerationCompactionTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.database = self.fixture.database

    def build_chain(self, count):
        final = None
        for number in range(1, count + 1):
            final, _ = self.fixture.build(
                number,
                items=(projection_item(stable=number, version=number, text=f"topic {number}"),),
                base=None if final is None else base_generation_from_worker(final),
            )
        return final

    def query(self, final, count, *, vector=(1.0, 0.0, 0.0)):
        return run_query(
            query_request(ranking=ranking_from_worker(final), corpus_revision=count),
            QueryContext(self.database, query_vector=vector),
        )

    def test_sixteen_generations_use_bounded_grouped_transactions(self):
        from unittest.mock import patch

        final = self.build_chain(16)
        original = self.database.with_transaction
        budgets = []

        def measure(work):
            def run(database):
                result = work(database)
                budgets.append(
                    (
                        database.statement_count,
                        database.sql_bytes,
                        database.result_cells,
                        database.result_bytes,
                    )
                )
                return result

            return original(run)

        with patch.object(self.database, "with_transaction", side_effect=measure):
            result = self.query(final, 16)
        self.assertEqual(result["state"], "ready")
        self.assertEqual(len(budgets), 5)
        self.assertLessEqual(max(item[0] for item in budgets), 32)
        self.assertLessEqual(max(item[1] for item in budgets), 16_384)
        self.assertLessEqual(max(item[2] for item in budgets), 4_096)
        self.assertLessEqual(max(item[3] for item in budgets), 1_048_576)

    def test_cross_generation_pages_preserve_replacements_deletes_and_empty_overlays(self):
        from relevance_local_vector import query as query_module
        from relevance_local_vector.store import load_generation

        originals = tuple(
            projection_item(stable=i, version=i, text=f"old {i}") for i in range(1, 14)
        )
        final, _ = self.fixture.build(1, items=originals)
        removed = originals[1::2]
        final, _ = self.fixture.build(
            2,
            base=base_generation_from_worker(final),
            tombstones=tuple(
                {"target": item["target"], "facet": item["facet"]} for item in removed
            ),
        )
        restored = projection_item(stable=2, version=200, text="restored")
        replaced = projection_item(stable=13, version=201, text="replaced")
        final, _ = self.fixture.build(
            3, items=(restored, replaced), base=base_generation_from_worker(final)
        )
        for number in (4, 5):
            final, _ = self.fixture.build(number, base=base_generation_from_worker(final))
        parsed = query_request(ranking=ranking_from_worker(final), corpus_revision=5)
        route = parsed.payload["route"]
        generation = self.database.with_transaction(
            lambda db: load_generation(
                db, projection_key=query_module._route_projection_key(route), index_generation=5
            )
        )
        documents = query_module._load_current_documents(
            context=QueryContext(self.database, query_vector=(1.0, 0.0, 0.0)),
            route=route,
            generation=generation,
            target_classes=tuple(dict(item) for item in parsed.target_classes),
        )
        self.assertCountEqual(
            [item.claim_payload["target"] for item in documents],
            [
                item["target"]
                for item in originals
                if item not in removed and item is not originals[-1]
            ]
            + [restored["target"], replaced["target"]],
        )

    def test_generation_drift_after_last_contributing_page_is_rejected(self):
        from unittest.mock import patch

        from relevance_local_vector.store import Document

        final = self.build_chain(17)
        original = self.database.with_transaction
        changed = False

        def mutate(work):
            nonlocal changed
            result = original(work)
            if (
                not changed
                and type(result) is tuple
                and len(result) == 2
                and type(result[0]) is tuple
                and result[0]
                and type(result[0][0]) is tuple
                and isinstance(result[0][0][-1], Document)
            ):
                self.database.connection.execute(
                    "UPDATE relevance_local_vector_generations SET state='building' WHERE index_generation=1"
                )
                changed = True
            return result

        with (
            patch.object(self.database, "with_transaction", side_effect=mutate),
            self.assertRaises(LocalVectorRelevanceError),
        ):
            self.query(final, 17)
        self.assertTrue(changed)

    def test_grouped_proof_falls_back_to_receipt_pages_and_counts_first_row(self):
        from unittest.mock import patch

        from relevance_local_vector.store import journal

        arguments = self.fixture.lineage_fixture(earlier_receipts=128)
        with patch.object(
            self.database, "with_transaction", wraps=self.database.with_transaction
        ) as calls:
            result = journal.load_ready_generation_chain(
                self.database, **arguments, snapshot_group_size=8
            )
        self.assertEqual(len(result), 1)
        self.assertEqual(calls.call_count, 3)
        with (
            patch.object(journal, "MAX_RECEIPT_SCAN_ROWS", 128),
            self.assertRaises(LocalVectorRelevanceError),
        ):
            journal.load_ready_generation_chain(self.database, **arguments, snapshot_group_size=8)

    def test_grouped_proof_rejects_generation_drift_during_receipt_fallback(self):
        from unittest.mock import patch

        from relevance_local_vector.store import journal

        arguments = self.fixture.lineage_fixture(earlier_receipts=128)
        original = self.database.with_transaction
        calls = 0

        def mutate(work):
            nonlocal calls
            result = original(work)
            calls += 1
            if calls == 2:
                self.database.connection.execute(
                    "UPDATE relevance_local_vector_generations SET indexed_through_revision=0"
                )
            return result

        with (
            patch.object(self.database, "with_transaction", side_effect=mutate),
            self.assertRaises(LocalVectorRelevanceError),
        ):
            journal.load_ready_generation_chain(self.database, **arguments, snapshot_group_size=8)

    def test_oversized_record_page_fails_closed_without_retry(self):
        from unittest.mock import patch

        final = self.build_chain(1)
        self.database.connection.execute(
            "UPDATE relevance_local_vector_documents SET claim_payload=?", ("x" * 1_048_576,)
        )
        with (
            patch.object(
                self.database, "with_transaction", wraps=self.database.with_transaction
            ) as calls,
            self.assertRaises(LocalVectorRelevanceError),
        ):
            self.query(final, 1)
        self.assertEqual(calls.call_count, 3)  # leaf, post-embedding leaf, poisoned page

    def test_mixed_large_vector_lexical_pages_fit_combined_snapshot_budget(self):
        from unittest.mock import patch

        import support
        import test_generation_compaction as fixture_module
        from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingVectorSpace

        from relevance_local_vector.store import load_generation
        from relevance_local_vector.store.query_snapshot import query_record_streams

        payload = dict(vector_space(dimensions=8192).payload)
        for name in (
            "model_id",
            "revision_id",
            "query_preprocessing_id",
            "document_preprocessing_id",
        ):
            payload[name] = "\U00010000" * 255
        wide_space = ModelEmbeddingVectorSpace.from_payload(payload)
        vector = (1.0,) + (0.0,) * 8191
        original_worker = WorkerContext

        class WideWorker(original_worker):
            def __init__(self, database, *, document_vectors):
                super().__init__(
                    database, document_vectors={text: vector for text in document_vectors}
                )

        final = None
        with (
            patch.object(support, "vector_space", return_value=wide_space),
            patch.object(fixture_module, "WorkerContext", WideWorker),
        ):
            for number in range(1, 6):
                items = tuple(
                    projection_item(
                        stable=number * 100 + offset,
                        version=number * 100 + offset,
                        text=" ".join(f"token{i}" for i in range(2500)),
                    )
                    for offset in range(8 if number == 1 else 1)
                )
                final, _ = self.fixture.build(
                    number,
                    items=items,
                    base=None if final is None else base_generation_from_worker(final),
                )
        key = self.database.scalar(
            "SELECT projection_key FROM relevance_local_vector_generations LIMIT 1"
        )
        lineage = tuple(
            self.database.with_transaction(
                lambda db, number=number: load_generation(
                    db, projection_key=key, index_generation=number
                )
            )
            for number in range(1, 6)
        )
        original = self.database.with_transaction
        budgets = []

        def measure(work):
            def run(db):
                value = work(db)
                budgets.append((db.statement_count, db.result_cells, db.result_bytes))
                return value

            return original(run)

        with patch.object(self.database, "with_transaction", side_effect=measure):
            documents, tombstones, complete = query_record_streams(self.database, lineage)
            values = tuple(documents)
            self.assertEqual(tuple(tombstones), ())
            self.assertFalse(complete)
        self.assertEqual(len(values), 12)
        self.assertTrue(
            all(len(item.vector) == 8192 and len(item.lexical) == 2048 for _, item in values)
        )
        self.assertLessEqual(max(item[0] for item in budgets), 32)
        self.assertLessEqual(max(item[1] for item in budgets), 4096)
        self.assertGreater(max(item[2] for item in budgets), 750_000)
        self.assertLess(max(item[2] for item in budgets), 1_048_576)

    def test_full_tombstone_pages_bound_contributing_generation_metadata(self):
        from unittest.mock import patch

        import support
        from branespace.plugin_api.contracts.models.embed_v1 import ModelEmbeddingVectorSpace

        from relevance_local_vector.store import load_generation
        from relevance_local_vector.store.query_snapshot import iter_lineage_tombstones

        payload = dict(vector_space().payload)
        for name in (
            "model_id",
            "revision_id",
            "query_preprocessing_id",
            "document_preprocessing_id",
        ):
            payload[name] = "\U00010000" * 255
        wide_space = ModelEmbeddingVectorSpace.from_payload(payload)
        final = None
        with patch.object(support, "vector_space", return_value=wide_space):
            for number in range(1, 10):
                items = [
                    projection_item(
                        stable=number * 100 + i, version=number * 100 + i, text="deleted"
                    )
                    for i in range(16)
                ]
                for item in items:
                    item["target"]["brane_type_id"] = "t" * 255
                    item["facet"]["facet_id"] = "f" * 255
                final, _ = self.fixture.build(
                    number,
                    tombstones=tuple(
                        {"target": item["target"], "facet": item["facet"]} for item in items
                    ),
                    base=None if final is None else base_generation_from_worker(final),
                )
        key = self.database.scalar(
            "SELECT projection_key FROM relevance_local_vector_generations LIMIT 1"
        )
        lineage = tuple(
            self.database.with_transaction(
                lambda db, number=number: load_generation(
                    db, projection_key=key, index_generation=number
                )
            )
            for number in range(1, 10)
        )
        original = self.database.with_transaction
        budgets = []

        def measure(work):
            def run(db):
                value = work(db)
                budgets.append((db.statement_count, db.result_cells, db.result_bytes))
                return value

            return original(run)

        with patch.object(self.database, "with_transaction", side_effect=measure):
            values = tuple(iter_lineage_tombstones(self.database, lineage))
        self.assertEqual(len(values), 144)
        self.assertEqual(
            [generation for generation, _ in values],
            [number for number in range(1, 10) for _ in range(16)],
        )
        self.assertEqual(len(budgets), 3)  # full 128 page, exhausted group, next group
        self.assertLessEqual(max(item[0] for item in budgets), 32)
        self.assertLessEqual(max(item[1] for item in budgets), 128 * 8 + 8 * 36)
        self.assertLess(max(item[2] for item in budgets), 1_048_576)

    def test_dense_base_retains_eight_document_rows_per_snapshot(self):
        from unittest.mock import patch

        items = tuple(
            projection_item(
                stable=i, version=i, text=f"dense {i} " + " ".join(f"token{n}" for n in range(500))
            )
            for i in range(1, 41)
        )
        final, _ = self.fixture.build(1, items=items)
        final, _ = self.fixture.build(
            2,
            items=(projection_item(stable=50, version=50, text="overlay"),),
            base=base_generation_from_worker(final),
        )
        with patch.object(
            self.database, "with_transaction", wraps=self.database.with_transaction
        ) as calls:
            response = self.query(final, 2)
        self.assertEqual(response["state"], "ready")
        self.assertEqual(calls.call_count, 11)

    def snapshot_lineage(self):
        from relevance_local_vector.store import load_generation

        rows = self.database.connection.execute(
            "SELECT projection_key,index_generation FROM relevance_local_vector_generations ORDER BY index_generation"
        ).fetchall()
        return tuple(
            self.database.with_transaction(
                lambda db, row=row: load_generation(
                    db, projection_key=row[0], index_generation=row[1]
                )
            )
            for row in rows
        )

    def build_rows(self, count):
        items = tuple(
            projection_item(stable=i, version=i, text=f"row {i}") for i in range(1, count + 1)
        )
        final = None
        for offset in range(0, count, 64):
            final, _ = self.fixture.build(
                offset // 64 + 1,
                items=items[offset : offset + 64],
                base=None if final is None else base_generation_from_worker(final),
            )
        return final, items

    def test_compact_document_row_and_empty_boundaries(self):
        from relevance_local_vector.store.query_snapshot import query_record_streams

        self.build_rows(129)
        lineage = self.snapshot_lineage()
        for count in (129, 128, 0):
            with self.subTest(count=count):
                self.database.connection.execute(
                    "DELETE FROM relevance_local_vector_documents WHERE rowid NOT IN "
                    "(SELECT rowid FROM relevance_local_vector_documents ORDER BY rowid LIMIT ?)",
                    (count,),
                )
                documents, tombstones, complete = query_record_streams(self.database, lineage)
                self.assertEqual(complete, count <= 128)
                self.assertEqual(len(tuple(documents)), count)
                self.assertEqual(tuple(tombstones), ())

    def test_compact_tombstone_row_boundaries(self):
        from relevance_local_vector.store.query_snapshot import query_record_streams

        final, items = self.build_rows(129)
        for offset in range(0, len(items), 64):
            final, _ = self.fixture.build(
                4 + offset // 64,
                base=base_generation_from_worker(final),
                tombstones=tuple(
                    {"target": item["target"], "facet": item["facet"]}
                    for item in items[offset : offset + 64]
                ),
            )
        self.database.connection.execute("DELETE FROM relevance_local_vector_documents")
        lineage = self.snapshot_lineage()
        for count in (129, 128):
            with self.subTest(count=count):
                self.database.connection.execute(
                    "DELETE FROM relevance_local_vector_tombstones WHERE rowid NOT IN "
                    "(SELECT rowid FROM relevance_local_vector_tombstones ORDER BY rowid LIMIT ?)",
                    (count,),
                )
                documents, tombstones, complete = query_record_streams(self.database, lineage)
                self.assertEqual(complete, count <= 128)
                self.assertEqual(tuple(documents), ())
                self.assertEqual(len(tuple(tombstones)), count)

    def test_compact_generation_count_boundary(self):
        from relevance_local_vector.store.query_snapshot import query_record_streams

        self.build_chain(65)
        lineage = self.snapshot_lineage()
        for count in (16, 17, 65):
            with self.subTest(count=count):
                documents, tombstones, complete = query_record_streams(
                    self.database, lineage[:count]
                )
                self.assertEqual(complete, count <= 16)
                expected_count = self.database.scalar(
                    "SELECT COUNT(*) FROM relevance_local_vector_documents WHERE index_generation<=?",
                    (count,),
                )
                self.assertEqual(len(tuple(documents)), expected_count)
                self.assertEqual(tuple(tombstones), ())

    def test_compact_metadata_byte_boundary(self):
        from dataclasses import replace

        from relevance_local_vector.store.query_snapshot import (
            _generation_bytes,
            query_record_streams,
        )

        self.build_chain(1)
        (generation,) = self.snapshot_lineage()
        padding = 262144 - _generation_bytes(generation)
        for extra in (0, 1):
            with self.subTest(extra=extra):
                # Stored JSON whitespace isolates byte budgeting from JSON meaning.
                value = generation.vector_space_payload + " " * (padding + extra)
                self.database.connection.execute(
                    "UPDATE relevance_local_vector_generations SET vector_space_payload=?", (value,)
                )
                current = replace(generation, vector_space_payload=value)
                documents, tombstones, complete = query_record_streams(self.database, (current,))
                self.assertEqual(complete, extra == 0)
                self.assertEqual(len(tuple(documents)), 1)
                self.assertEqual(tuple(tombstones), ())

    def test_compact_record_byte_boundary(self):
        from relevance_local_vector.store.query_snapshot import _record_sizes, query_record_streams

        self.build_chain(1)
        lineage = self.snapshot_lineage()
        original = self.database.scalar(
            "SELECT claim_payload FROM relevance_local_vector_documents"
        )
        size = self.database.with_transaction(
            lambda db: _record_sizes(db, {1: lineage[0]}, documents=True)
        )[0][1]
        for extra in (0, 1):
            with self.subTest(extra=extra):
                self.database.connection.execute(
                    "UPDATE relevance_local_vector_documents SET claim_payload=?",
                    (original + " " * (524288 - size + extra),),
                )
                documents, tombstones, complete = query_record_streams(self.database, lineage)
                self.assertEqual(complete, extra == 0)
                self.assertEqual(len(tuple(documents)), 1)
                self.assertEqual(tuple(tombstones), ())

    def test_compact_descriptor_size_drift_fails_before_payload_fetch(self):
        from unittest.mock import patch

        from support import DatabaseFacade

        from relevance_local_vector.store.query_snapshot import query_record_streams

        self.build_chain(2)
        lineage = self.snapshot_lineage()
        self.database.connection.execute(
            "UPDATE relevance_local_vector_generations SET vector_space_payload=? WHERE index_generation=1",
            ("x" * 1048576,),
        )
        original = DatabaseFacade.fetch_all
        statements = []

        def fetch(db, sql, parameters=()):
            statements.append(sql)
            return original(db, sql, parameters)

        with (
            patch.object(DatabaseFacade, "fetch_all", fetch),
            self.assertRaises(LocalVectorRelevanceError),
        ):
            query_record_streams(self.database, lineage)
        self.assertEqual(len(statements), 3)
        self.assertTrue(all("length(" in sql for sql in statements))

    def test_compact_read_snapshot_survives_concurrent_writer(self):
        import sqlite3
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import closing
        from unittest.mock import patch

        from support import DatabaseFacade

        from relevance_local_vector.store.query_snapshot import query_record_streams

        self.build_chain(2)
        lineage = self.snapshot_lineage()
        self.database.connection.execute("PRAGMA journal_mode=WAL")
        self.database.read_only = True
        original = DatabaseFacade.fetch_all
        changed = False

        def writer():
            with closing(sqlite3.connect(self.database.path)) as connection, connection:
                connection.execute("DELETE FROM relevance_local_vector_documents")
                connection.execute(
                    "UPDATE relevance_local_vector_generations SET state='building' WHERE index_generation=1"
                )

        with ThreadPoolExecutor(max_workers=1) as pool:

            def fetch(db, sql, parameters=()):
                nonlocal changed
                value = original(db, sql, parameters)
                if not changed and "length(" in sql and "relevance_local_vector_documents" in sql:
                    pool.submit(writer).result(timeout=2)
                    changed = True
                return value

            with patch.object(DatabaseFacade, "fetch_all", fetch):
                documents, tombstones, complete = query_record_streams(self.database, lineage)
            self.assertTrue(complete)
            self.assertEqual(len(tuple(documents)), 2)
            self.assertEqual(tuple(tombstones), ())
        self.assertTrue(changed)
        with self.assertRaises(LocalVectorRelevanceError):
            query_record_streams(self.database, lineage)

    def test_compact_host_exit_rejection_does_not_return_partial_result(self):
        from unittest.mock import patch

        from relevance_local_vector.validation import unavailable

        final = self.build_chain(2)
        original = self.database.with_transaction
        rejected = []

        def revoke(work):
            result = original(work)
            if work.__name__ == "read_first":
                rejected.append(True)
                unavailable()
            return result

        with (
            patch.object(self.database, "with_transaction", side_effect=revoke),
            self.assertRaises(LocalVectorRelevanceError),
        ):
            self.query(final, 2)
        self.assertEqual(rejected, [True])

    def test_fallback_reserves_lookahead_bytes_without_duplicate_page(self):
        from unittest.mock import patch

        from relevance_local_vector.store.query_snapshot import (
            _read_page,
            query_record_streams,
        )

        items = tuple(projection_item(stable=i, version=i, text=f"row {i}") for i in range(1, 9))
        self.fixture.build(1, items=items)
        lineage = self.snapshot_lineage()
        # Grow otherwise identical parsed JSON to just below the old8-row cap.
        raw = self.database.connection.execute(
            "SELECT rowid,claim_payload FROM relevance_local_vector_documents ORDER BY rowid"
        ).fetchall()

        def original_page_bytes(db):
            _read_page(db, {1: lineage[0]}, documents=True, limit=8, after=None)
            return db.result_bytes

        original_bytes = self.database.with_transaction(original_page_bytes)
        padding = (1048576 - original_bytes - 64) // 8
        for rowid, payload in raw:
            self.database.connection.execute(
                "UPDATE relevance_local_vector_documents SET claim_payload=? WHERE rowid=?",
                (payload + " " * padding, rowid),
            )
        # The original page itself fits; only its new lookahead needs room.
        full_page_bytes = self.database.with_transaction(original_page_bytes)
        self.assertLess(full_page_bytes, 1048576)
        self.assertGreater(full_page_bytes, 1048400)
        original = self.database.with_transaction
        budgets = []

        def measure(work):
            def run(db):
                result = work(db)
                budgets.append((db.statement_count, db.result_cells, db.result_bytes))
                return result

            return original(run)

        with patch.object(self.database, "with_transaction", side_effect=measure):
            documents, tombstones, complete = query_record_streams(self.database, lineage)
            self.assertFalse(complete)
            self.assertEqual(len(tuple(documents)), 8)
            self.assertEqual(tuple(tombstones), ())
        self.assertEqual(len(budgets), 3)  # first7 rows, remaining1, empty tombstones
        self.assertLessEqual(max(row[2] for row in budgets), 1048576)


if __name__ == "__main__":
    unittest.main()
