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
    worker_request,
)

from relevance_local_vector.query import _DOCUMENT_CACHE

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

    def read_focus_page(self, *, after="", limit=128):
        remaining = [item for item in self.focus if item["target"]["brane_id"] > after]
        page = remaining[:limit]
        return {
            "message_count": len(self.focus),
            "items": [{"reference": item["target"]} for item in page],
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


if __name__ == "__main__":
    unittest.main()
