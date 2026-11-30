"""Typed, in-memory plugin test doubles; database integrity is tested in Core.

This fixture implements only the callback-facing corpus methods. It performs no
SQL, file access, model calls, permission decisions or schema maintenance.
"""

import base64
import json
import struct
from types import SimpleNamespace
from uuid import uuid4

from branespace.plugin_api.memory.corpus_v1 import (
    MemoryCorpusSnapshot,
    MemoryObservationReceipt,
    MemoryRecallCandidate,
    ModelEmbeddingVectorSpace,
)

_SCOPE_ID = "tests.memory.scope"
_BINDING_DIGEST = "sha256:" + "1" * 64
_DESIRED_REVISION = "tests.settings.revision.1"


def _VectorSpace(
    *, revision_id="tests.embedding.weights.1", normalization="none", dimensions=3
):
    return ModelEmbeddingVectorSpace.from_payload(
        {
            "schema_id": "model.embed.vector_space.v1",
            "provider_id": "tests.embedding.provider",
            "provider_plugin_id": "tests.embedding.plugin",
            "provider_artifact_digest": "sha256:" + "3" * 64,
            "model_id": "tests.embedding.model",
            "revision_kind": "immutable",
            "revision_id": revision_id,
            "dimensions": dimensions,
            "query_preprocessing_id": "tests.embedding.query.1",
            "document_preprocessing_id": "tests.embedding.document.1",
            "encoding": "base64-f32le",
            "normalization": normalization,
            "distance_metric": "cosine",
        }
    )


def _retention_payload(*propositions):
    return json.dumps(
        {
            "decision": "retain" if propositions else "decline",
            "propositions": list(propositions),
        },
        separators=(",", ":"),
    )


def embedding_response(vectors, space):
    return SimpleNamespace(
        vector_space=space,
        payload={
            "vectors": [
                {"data": base64.b64encode(struct.pack(f"<{len(v)}f", *v)).decode()}
                for v in vectors
            ]
        },
    )


class _ProviderDatabase:
    def __init__(self):
        self.generation = None
        self.receipts = {}
        self.candidates = []
        self.in_transaction = False
        self.transaction_count = 0
        self.retains = 0

    def close(self):
        pass

    def with_transaction(self, work):
        return self.transaction(work, None)

    def transaction(self, work, context):
        if self.in_transaction:
            raise AssertionError("nested database callback")
        before = (
            self.generation,
            dict(self.receipts),
            list(self.candidates),
            self.retains,
        )
        self.in_transaction = True
        self.transaction_count += 1
        if context is not None:
            context.embedding_generation.confirmed = False
        try:
            return work(_CorpusView(self, context))
        except BaseException:
            self.generation, self.receipts, self.candidates, self.retains = before
            raise
        finally:
            self.in_transaction = False


class _CorpusView:
    def __init__(self, database, context):
        self.database, self.context = database, context

    def snapshot(self):
        current = max(
            (v.mutation_sequence for v in self.database.candidates), default=0
        )
        if self.context is not None:
            if self.context.high_water is None:
                self.context.high_water = current
            current = self.context.high_water
        return MemoryCorpusSnapshot(self.database.generation, current)

    def native_search_profile(self):
        return None

    def observation(self):
        return self.database.receipts.get(self.context.observation_id)

    def reserve(self):
        existing = self.observation()
        if existing is None:
            identity = SimpleNamespace(
                observation_id=self.context.observation_id,
                operation_binding_digest=self.context.operation_binding_digest,
                causal_exclusion_id=self.context.causal_exclusion_id,
            )
            existing = MemoryObservationReceipt(identity, "reserved", None, ())
            self.database.receipts[identity.observation_id] = existing
        return existing

    def decline(self):
        previous = self.reserve()
        if previous.disposition != "reserved":
            return previous
        receipt = MemoryObservationReceipt(previous.identity, "declined", None, ())
        self.database.receipts[self.context.observation_id] = receipt
        return receipt

    def retain(self, *, generation, items, equivalent_wordings=None):
        previous = self.reserve()
        if previous.disposition != "reserved":
            return previous
        if equivalent_wordings is not None:
            represented = {
                candidate.item.proposition for candidate in self.database.candidates
            }
            new_items = []
            for item, group in zip(items, equivalent_wordings, strict=True):
                if represented.isdisjoint(group):
                    new_items.append(item)
                represented.update(group)
            items = tuple(new_items)
            if not items:
                return self.decline()
        receipt = MemoryObservationReceipt(
            previous.identity, "retained", generation.generation_pin, items
        )
        self.database.generation = generation
        self.database.receipts[self.context.observation_id] = receipt
        for item in items:
            self.database.candidates.append(
                MemoryRecallCandidate(
                    len(self.database.candidates) + 1,
                    self.context.causal_exclusion_id,
                    item,
                )
            )
        self.database.retains += 1
        return receipt

    def retain_new(self, *, generation, items, equivalent_wordings):
        return self.retain(
            generation=generation, items=items, equivalent_wordings=equivalent_wordings
        )

    def read_page(self, *, after=None, limit=8):
        candidates = [
            v
            for v in self.database.candidates
            if (after is None or v.cursor > after)
            and v.mutation_sequence <= self.context.high_water
            and v.causal_exclusion_id != self.context.causal_exclusion_id
        ]
        return tuple(candidates[:limit])


class _GenerationAccess:
    def __init__(self, database, *, state=None):
        self.database = database
        self.generation = database.generation
        self.state = state or ("empty" if self.generation is None else "active")
        self.desired_embedding_settings_revision = (
            _DESIRED_REVISION if self.state == "empty" else None
        )
        self.confirmed = False
        self.prepared = None

    def confirm_current(self, **facts):
        self._once()
        if self.generation is None:
            if set(facts.values()) != {None}:
                raise AssertionError("empty generation confirmation differs")
        else:
            self._require(facts, self.generation)

    def prepare_initial(self, *, generation):
        if (
            self.database.in_transaction
            or self.generation is not None
            or self.prepared is not None
        ):
            raise AssertionError("invalid generation preparation")
        if (
            generation.desired_settings_revision
            != self.desired_embedding_settings_revision
        ):
            raise AssertionError("generation preparation settings differ")
        self.prepared = generation

    def confirm_established(self, **facts):
        self._once()
        if (
            self.generation is not None
            or self.prepared is None
            or facts["generation_pin"] != self.prepared.generation_pin
            or facts["desired_embedding_settings_revision"] != _DESIRED_REVISION
        ):
            raise AssertionError("invalid generation establishment")

    def _once(self):
        if not self.database.in_transaction or self.confirmed:
            raise AssertionError("generation confirmed outside callback or twice")
        self.confirmed = True

    @staticmethod
    def _require(facts, generation):
        space = generation.vector_space
        expected = dict(
            generation_pin=generation.generation_pin,
            embedding_provider_id=space.payload["provider_id"],
            embedding_model_id=space.model_id,
            vector_space_schema_id=space.payload["schema_id"],
            vector_space_digest=space.digest,
        )
        if facts != expected:
            raise AssertionError("active generation confirmation differs")


class _ObserveContext:
    def __init__(
        self,
        database,
        generation=None,
        *,
        observation_id=None,
        inference_output=None,
        document_vectors=None,
        vector_space=None,
        causal_id="tests.memory.causal",
    ):
        self.database = database
        self.embedding_generation = generation or _GenerationAccess(database)
        self.memory_scope_id = _SCOPE_ID
        self.observation_id = observation_id or str(uuid4())
        self.operation_binding_digest = _BINDING_DIGEST
        self.causal_exclusion_id = causal_id
        self._inference_output = (
            _retention_payload() if inference_output is None else inference_output
        )
        self.document_vectors = document_vectors or {}
        self.vector_space = vector_space or _VectorSpace()
        self.inference_calls, self.embedding_calls, self.schemas = [], [], []
        self.high_water = None
        self.provider_database = SimpleNamespace(
            with_transaction=lambda work: database.transaction(work, self)
        )

    def outside(self):
        if self.database.in_transaction:
            raise AssertionError("model effect inside storage callback")

    def embed_documents(self, *, text_inputs):
        self.outside()
        self.embedding_calls.append(text_inputs)
        return embedding_response(
            tuple(self.document_vectors.get(t, (1.0, 0.0, 0.0)) for t in text_inputs),
            self.vector_space,
        )

    def embed_query(self):
        self.outside()
        self.embedding_calls.append(("query",))
        return embedding_response(((1.0, 0.0, 0.0),), self.vector_space)


class _StructuredContext(_ObserveContext):
    def __init__(self, *args, outcome="complete", **kwargs):
        super().__init__(*args, **kwargs)
        self.outcome = outcome

    def infer_retention(self, **kwargs):
        raise AssertionError("ordinary retention callback is not supported")

    def infer_retention_structured(
        self, *, text_inputs, result_schema, max_output_tokens=None
    ):
        self.outside()
        self.inference_calls.append((text_inputs, max_output_tokens))
        self.schemas.append(result_schema)
        return SimpleNamespace(
            outcome=self.outcome,
            payload={"value_canonical_json": self._inference_output},
        )
