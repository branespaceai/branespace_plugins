"""Scripted rebuild facts for plugin tests; Core tests own persistence proofs."""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import NAMESPACE_URL, uuid4, uuid5

from branespace.plugin_api.memory.corpus_v1 import (
    MemoryCorpusGeneration,
    MemoryCorpusSnapshot,
)
from branespace.plugin_api.memory.rebuild_v1 import (
    MemoryRebuildCandidate,
    MemoryRebuildRecord,
    MemoryRebuildTransaction,
)
from corpus_fixture import _BINDING_DIGEST, _DESIRED_REVISION, _VectorSpace


def facade(space):
    return SimpleNamespace(
        payload=space.payload,
        digest=space.digest,
        provider_id=space.payload["provider_id"],
        model_id=space.model_id,
        schema_id=space.payload["schema_id"],
    )


class RebuildFixture:
    def __init__(self, *, count=10, normalization="none"):
        self.job_id = str(uuid4())
        self.source = MemoryCorpusGeneration(
            "source", _VectorSpace(), "source.settings"
        )
        self.target = MemoryCorpusGeneration(
            str(uuid5(NAMESPACE_URL, f"local-vector-memory:revectorize:{self.job_id}")),
            _VectorSpace(
                revision_id="target.weights", dimensions=4, normalization=normalization
            ),
            _DESIRED_REVISION,
        )
        self.active = self.source
        self.record = MemoryRebuildRecord(
            self.job_id, self.source, self.target, "building", count, 0, None, None
        )
        self.candidates = tuple(
            MemoryRebuildCandidate(n, f"memory-{n}", 1, f"Synthetic fact {n}")
            for n in range(1, count + 1)
        )
        self.in_transaction = False
        self.confirmed = False
        self.confirmations = []
        self.transaction_count = 0
        self.view = Mock(spec=MemoryRebuildTransaction)
        self.view.snapshot.side_effect = lambda: MemoryCorpusSnapshot(
            self.active, count
        )
        self.view.begin.side_effect = self.begin
        self.view.read_page.side_effect = self.read_page
        self.view.commit_page.side_effect = self.commit_page
        self.view.ready.side_effect = self.ready
        self.view.promote.side_effect = self.promote
        self.view.confirm_promoted.side_effect = lambda: self.record
        self.view.abandon.side_effect = self.abandon
        self.context = SimpleNamespace(
            prepare_generation=Mock(side_effect=self.prepare_generation),
            prepare_index=Mock(side_effect=self.prepare_index),
            job_id=self.job_id,
            phase="build",
            memory_scope_id="tests.memory.scope",
            operation_binding_digest=_BINDING_DIGEST,
            desired_embedding_settings_revision=_DESIRED_REVISION,
            source_vector_space=facade(self.source.vector_space),
            target_vector_space=facade(self.target.vector_space),
            active_generation=SimpleNamespace(
                role="source_active", confirm_current=self.confirm
            ),
            provider_database=SimpleNamespace(with_transaction=self.transaction),
            embed_documents=Mock(side_effect=self.embed),
            checkpoint=Mock(return_value="active"),
            promote=Mock(side_effect=self.transaction),
            confirm_promoted=Mock(side_effect=self.transaction),
            complete_abandonment=Mock(side_effect=self.transaction),
        )

    def prepare_generation(self):
        if (
            self.in_transaction
            or not self.view.begin.called
            or self.record.state != "building"
        ):
            raise AssertionError(
                "preparation must follow committed generation creation"
            )

    def prepare_index(self):
        if self.in_transaction or self.record.state != "ready":
            raise AssertionError(
                "index construction requires committed complete vector coverage"
            )

    def transaction(self, work):
        if self.in_transaction:
            raise AssertionError("nested callback")
        self.in_transaction, self.confirmed = True, False
        self.transaction_count += 1
        try:
            result = work(self.view)
            if not self.confirmed:
                raise AssertionError("plugin did not confirm the captured generation")
            return result
        finally:
            self.in_transaction = False

    def confirm(self, **facts):
        if not self.in_transaction or self.confirmed:
            raise AssertionError("generation confirmation outside its callback")
        expected = {
            "generation_pin": self.active.generation_pin,
            "embedding_provider_id": self.active.vector_space.payload["provider_id"],
            "embedding_model_id": self.active.vector_space.model_id,
            "vector_space_schema_id": self.active.vector_space.payload["schema_id"],
            "vector_space_digest": self.active.vector_space.digest,
        }
        if facts != expected:
            raise AssertionError("incorrect generation confirmation")
        self.confirmed = True
        self.confirmations.append(facts)

    def begin(self, *, target_generation_pin):
        if target_generation_pin != self.target.generation_pin:
            raise AssertionError("incorrect target pin")
        return self.record

    def read_page(self, *, expected, limit):
        if expected != self.record or limit != 8:
            raise AssertionError("incorrect batch bound")
        return tuple(v for v in self.candidates if v.cursor > expected.cursor)[:limit]

    def commit_page(self, *, expected, page, vectors):
        if expected != self.record or len(page) != len(vectors):
            raise AssertionError("incorrect checkpoint inputs")
        self.record = replace(
            self.record,
            checkpoint_sequence=page[-1].mutation_sequence,
            last_memory_id=page[-1].memory_id,
        )
        return self.record

    def ready(self, *, expected):
        if expected != self.record:
            raise AssertionError("incorrect ready inputs")
        self.record = replace(self.record, state="ready")
        return self.record

    def promote(self):
        if self.record.state != "ready":
            raise AssertionError("plugin attempted early promotion")
        self.record = replace(
            self.record, state="promoted", promotion_high_water=len(self.candidates)
        )
        self.active = self.target
        return self.record

    def abandon(self):
        self.record = replace(self.record, state="abandoned")
        return self.record

    def embed(self, *, text_inputs):
        if self.in_transaction:
            raise AssertionError("model callback inside a database transaction")
        return SimpleNamespace(
            vector_space=self.context.target_vector_space,
            float_vectors=tuple((1.0, 0.0, 0.0, 0.0) for _ in text_inputs),
        )
