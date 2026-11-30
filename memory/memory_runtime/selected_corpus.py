"""Memory retention and recall over the host's selected-database corpus view.

The host owns transaction custody and exact scope. This plugin still decides
what to retain, confirms model generations and ranks its bounded recall set.
Manager and revectorization use their own scoped selected-store views.
"""

import struct
from uuid import NAMESPACE_URL, uuid4, uuid5

from branespace.plugin_api.memory.corpus_v1 import (
    MemoryCorpusGeneration,
    MemoryNativeSearchProfile,
    MemoryRetainedItem,
    ModelEmbeddingVectorSpace,
)

from . import strategy as values
from .retention import equivalent_wordings, infer_retention_structured


def _generation(value):
    if value is None:
        return None
    space = value.vector_space
    p = space.payload
    return values._generation_from_row(
        (
            value.generation_pin,
            p["provider_id"],
            p["provider_plugin_id"],
            p["provider_artifact_digest"],
            p["model_id"],
            p["revision_kind"],
            p["revision_id"],
            p["schema_id"],
            space.digest,
            p["dimensions"],
            p["query_preprocessing_id"],
            p["document_preprocessing_id"],
            p["encoding"],
            p["normalization"],
            p["distance_metric"],
            value.desired_settings_revision,
        )
    )


def _confirm(context, generation):
    values._confirm_current_generation(
        context.embedding_generation,
        generation_state=context.embedding_generation.state,
        generation=_generation(generation),
    )


def _snapshot(database, context, expected):
    snapshot = database.snapshot()
    if snapshot.generation != expected:
        raise values._failure()
    _confirm(context, expected)
    return snapshot


def _receipt(context, receipt):
    if receipt is None or (
        receipt.identity.observation_id != context.observation_id
        or receipt.identity.operation_binding_digest != context.operation_binding_digest
        or receipt.identity.causal_exclusion_id != context.causal_exclusion_id
    ):
        raise values._failure()
    return receipt


def _propositions(receipt):
    return tuple(
        values._require_proposition(item.proposition) for item in receipt.items
    )


def resolve_active_generation(_query, context):
    """The host has already captured the exact plugin and scope for this read."""
    try:
        generation = context.provider_database.snapshot().generation
        if generation is None:
            return values._empty_pin_result()
        p = generation.vector_space.payload
        return {
            "schema_id": values.ACTIVE_GENERATION_PIN_SCHEMA_ID,
            "state": "active",
            "generation_pin": generation.generation_pin,
            "embedding_provider_id": p["provider_id"],
            "embedding_model_id": p["model_id"],
            "vector_space_schema_id": p["schema_id"],
            "vector_space_digest": generation.vector_space.digest,
        }
    except Exception:
        raise values._failure() from None


def _replay(context, generation, receipt):
    if generation is None or receipt.generation_pin != generation.generation_pin:
        raise values._failure()
    propositions = _propositions(receipt)
    embedding = values._embedding_batch(
        context.embed_documents(text_inputs=propositions),
        expected_count=len(propositions),
    )
    values._require_same_vector_space(_generation(generation), embedding.vector_space)

    def verify(database):
        _snapshot(database, context, generation)
        current = _receipt(context, database.observation())
        if current != receipt:
            raise values._failure()
        # The existing replay contract checks retained facts and the current
        # model space. A second inference need not return byte-identical vectors.
        for item in current.items:
            values._decode_float_vector(
                item.vector_f32le, dimensions=generation.vector_space.dimensions
            )

    context.provider_database.with_transaction(verify)


def observe_structured(request, context):
    try:
        text_inputs = values._request_text_inputs(request)
        values._require_identifier(context.memory_scope_id)
        values._require_identifier(context.observation_id)
        values._require_identifier(context.causal_exclusion_id)
        values._require_sha256(context.operation_binding_digest)
        state = context.embedding_generation.state
        revision = context.embedding_generation.desired_embedding_settings_revision
        if state == "empty":
            values._require_identifier(revision)
        elif state != "active" or revision is not None:
            raise values._failure()

        def preflight(database):
            generation = database.snapshot().generation
            _confirm(context, generation)
            return generation, _receipt(context, database.reserve())

        generation, receipt = context.provider_database.with_transaction(preflight)
        if receipt.disposition != "reserved":
            if receipt.disposition == "retained":
                _replay(context, generation, receipt)
            return values._observe_response(receipt.disposition)

        decision, propositions = values._parse_retention_payload(
            infer_retention_structured(context, text_inputs)
        )
        if decision == "decline":

            def decline(database):
                _snapshot(database, context, generation)
                return _receipt(context, database.decline())

            receipt = context.provider_database.with_transaction(decline)
            if receipt.disposition == "retained":
                _replay(context, generation, receipt)
            return values._observe_response(receipt.disposition)

        context.provider_database.with_transaction(
            lambda database: _snapshot(database, context, generation)
        )
        response = context.embed_documents(text_inputs=propositions)
        embedding = values._embedding_batch(response, expected_count=len(propositions))
        # Reconstruct through the public immutable value; no plugin SQL or
        # dimension-specific schema knowledge is needed.
        space = ModelEmbeddingVectorSpace.from_payload(response.vector_space.payload)
        initial = None
        if generation is None:
            initial = MemoryCorpusGeneration(str(uuid4()), space, revision)
            context.embedding_generation.prepare_initial(generation=initial)

        def commit(database):
            if database.snapshot().generation != generation:
                raise values._failure()
            # Establishment is the one confirmation for this callback after
            # embedding an empty corpus; the host rejects double confirmation.
            if generation is not None:
                _confirm(context, generation)
            retained_generation = generation
            if generation is None:
                pin = initial.generation_pin
                context.embedding_generation.confirm_established(
                    generation_pin=pin,
                    embedding_provider_id=space.payload["provider_id"],
                    embedding_model_id=space.model_id,
                    vector_space_schema_id=space.payload["schema_id"],
                    vector_space_digest=space.digest,
                    desired_embedding_settings_revision=revision,
                )
                retained_generation = initial
            else:
                values._require_same_vector_space(
                    _generation(generation), embedding.vector_space
                )
            current = _receipt(context, database.observation())
            if current.disposition == "declined":
                return current
            items = tuple(
                MemoryRetainedItem(
                    str(
                        uuid5(
                            NAMESPACE_URL,
                            f"{values.PLUGIN_ID}:{context.observation_id}:{ordinal}",
                        )
                    ),
                    1,
                    text,
                    vector,
                )
                for ordinal, (text, vector) in enumerate(
                    zip(propositions, embedding.encoded_vectors, strict=True)
                )
            )
            if current.disposition == "retained":
                # Repeated facts may have been left out of this observation's receipt.
                # IDs preserve their input ordinals. Check the winning writer's subset.
                offered = {item.memory_id: item.proposition for item in items}
                if current.generation_pin != retained_generation.generation_pin or any(
                    offered.get(item.memory_id) != item.proposition
                    for item in current.items
                ):
                    raise values._failure()
                return current
            retain_new = getattr(database, "retain_new", None)
            if retain_new is None:
                return database.retain(generation=retained_generation, items=items)
            return retain_new(
                generation=retained_generation,
                items=items,
                equivalent_wordings=tuple(
                    equivalent_wordings(item.proposition) for item in items
                ),
            )

        receipt = context.provider_database.with_transaction(commit)
        return values._observe_response(receipt.disposition)
    except Exception:
        raise values._failure() from None


def recall(_request, context):
    try:
        if context.embedding_generation.state != "active":
            raise values._failure()

        def initial(database):
            snapshot = database.snapshot()
            _confirm(context, snapshot.generation)
            profile = database.native_search_profile()
            _require_search_profile(profile)
            return snapshot, profile

        snapshot, search_profile = context.provider_database.with_transaction(initial)
        generation = snapshot.generation
        embedding = values._embedding_batch(context.embed_query(), expected_count=None)
        values._require_same_vector_space(
            _generation(generation), embedding.vector_space
        )
        query = values._mean_unit_vector(embedding.float_vectors)
        ranked, scanned = [], 0
        for rows in _recall_pages(context, generation, search_profile, query):
            for row in rows:
                if not 1 <= row.mutation_sequence <= snapshot.high_water_sequence:
                    raise values._failure()
                item = row.item
                text = values._require_proposition(item.proposition)
                vector = values._decode_float_vector(
                    item.vector_f32le, dimensions=generation.vector_space.dimensions
                )
                score = values._cosine_similarity(query, vector)
                if score >= values.MIN_COSINE_SIMILARITY:
                    ranked.append((score, item.memory_id, text))
                scanned += 1
                if scanned > values.MAX_SCAN_CANDIDATES:
                    raise values._failure()
        ranked.sort(key=lambda item: (-item[0], item[1]))
        selected, seen = [], set()
        for _score, _id, text in ranked:
            if text not in seen:
                selected.append(text)
                seen.add(text)
            if len(selected) == values.MAX_RECALL_ITEMS:
                break
        context.provider_database.with_transaction(
            lambda database: _snapshot(database, context, generation)
        )
        return {"schema_version": 1, "items": [{"text": text} for text in selected]}
    except Exception:
        raise values._failure() from None


def _require_search_profile(profile):
    if profile is not None:
        if (
            type(profile) is not MemoryNativeSearchProfile
            or profile.algorithm not in {"ivf", "hnsw"}
            or profile.representation != "float32"
            or profile.metric != "cosine"
        ):
            raise values._failure()
        profile.__post_init__()


def _recall_pages(context, generation, profile, query):
    if profile is not None:

        def native(database):
            _snapshot(database, context, generation)
            return database.search_native(
                profile=profile,
                query_f32le=struct.pack(f"<{len(query)}f", *query),
                limit=32,
            )

        candidates = context.provider_database.with_transaction(native)
        if len(candidates) > 32:
            raise values._failure()
        yield candidates
        return
    # Explicit bounded exact-scan recipe for generations without native intent.
    # A failed native request never enters this path.
    cursor = None
    while True:

        def page(database, after=cursor):
            _snapshot(database, context, generation)
            return database.read_page(after=after, limit=values.MAX_DATABASE_PAGE_ROWS)

        candidates = context.provider_database.with_transaction(page)
        yield candidates
        if len(candidates) < values.MAX_DATABASE_PAGE_ROWS:
            return
        cursor = candidates[-1].cursor
