"""Provider-owned maintenance through the host's typed selected-storage view."""

import json
from dataclasses import replace

from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
    MessageLexicalTerm,
    MessageVector,
    ProjectionBaseInheritance,
    ProjectionGenerationRecord,
    ProjectionOperationRecord,
    RecordVector,
)
from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
    ProjectionOperationState as Operation,
)
from branespace.plugin_api.contracts.relevance.projection_storage_v1 import (
    ProjectionPublicationState as Publication,
)

from .accelerator import accelerator_available
from .constants import (
    EXACT_INDEX_KIND_ID,
    EXACT_SCAN_LIMIT,
    HNSW_INDEX_KIND_ID,
    MAX_INDEX_ITEMS,
    NATIVE_ALGORITHM_DIGESTS,
)
from .maintenance_protocol import (
    _context_vector_space,
    _parse_request,
    _provider_receipt,
    _provider_recovery_outcome,
    _validate_context_binding,
    _validate_provider_receipt,
    _validate_provider_recovery_outcome,
)
from .validation import canonical_json, failure
from .vectors import lexical_features, parse_embedding_response


def maintain_host_projection(request, context):
    parsed = _parse_request(request)
    _validate_context_binding(parsed, context)
    storage = context.projection_storage
    bound = storage.binding
    if (
        bound.operation.operation_id != parsed.operation_id
        or bound.operation.digest != parsed.operation_digest
        or bound.request_digest != parsed.request_digest
        or bound.phase != parsed.phase
    ):
        failure()
    if parsed.phase == "abandon_generation":
        retained = storage.with_snapshot(lambda state: state.retirement())
        if retained is None:
            retained = storage.with_transaction(lambda state: state.retire_generation())
        if retained.job_id != bound.job_id or retained.request_digest != parsed.request_digest:
            failure()
        return {
            "schema_id": "branespace.relevance_projection.host_local.retirement_receipt.v1",
            "schema_version": 1,
            "request_digest": parsed.request_digest,
            "operation_digest": parsed.operation_digest,
            "target_generation_digest": parsed.target_generation.digest,
            "outcome": "abandoned",
            "previous_effect_outcome": "outcome_unknown",
        }
    if parsed.phase == "recover_receipt":
        return storage.with_transaction(lambda state: _recover(state, parsed, bound))
    if parsed.phase != "execute":
        failure()
    vector_space = _context_vector_space(context, ranking=parsed.ranking)
    if parsed.operation_kind == "seed":
        return storage.with_transaction(lambda state: _seed(state, parsed, bound, context))
    replay = storage.with_transaction(lambda state: _reserve(state, parsed, bound, context))
    if replay is not None:
        return replay
    if parsed.operation_kind == "apply":
        return _apply(parsed, context, vector_space)
    return storage.with_transaction(lambda state: _finalize(state, parsed))


def _seed(state, parsed, bound, context):
    replay = _reserve(state, parsed, bound, context)
    if replay is not None:
        return replay
    inheritance = state.inherit_base()
    if (
        type(inheritance) is not ProjectionBaseInheritance
        or inheritance.target_job_id != bound.job_id
        or inheritance.operation_id != parsed.operation_id
        or inheritance.operation_digest != parsed.operation_digest
        or parsed.base_generation is None
        or inheritance.base_generation_digest != parsed.base_generation.digest
        or type(inheritance.inherited_count) is not int
        or not 0 <= inheritance.inherited_count <= MAX_INDEX_ITEMS
    ):
        failure()
    revision = parsed.base_generation.indexed_through_revision
    receipt = _provider_receipt(
        request=parsed,
        readiness="indexing",
        coverage="complete" if revision == parsed.canonical_corpus_revision else "lagging",
        indexed_through_revision=revision,
    )
    return _complete(state, parsed, receipt, inherited=True)


def _reserve(state, request, bound, context):
    previous = state.operation()
    if previous is not None:
        if (
            previous.execute_request_digest == request.request_digest
            and previous.state is Operation.COMPLETED
        ):
            return _validate_provider_receipt(json.loads(previous.response_utf8), request=request)
        # A retained reservation requires owner recovery. This worker never
        # guesses whether an earlier process reached an external effect.
        failure()
    generation = state.generation()
    if generation is not None and (
        generation.state is not Publication.BUILDING
        or generation.indexed_through_revision > request.canonical_corpus_revision
    ):
        failure()
    reserved = ProjectionOperationRecord(
        bound.job_id,
        bound.operation,
        bound.request_digest,
        None,
        Operation.RESERVED,
        False,
        0,
        None,
    )
    state.save_operation(reserved, previous=None)
    if generation is None:
        base = context.operation_binding_context.base_generation
        if base is not None and request.operation_kind != "seed":
            failure()
        state.save_generation(
            ProjectionGenerationRecord(
                bound.job_id,
                None if base is None else base.job_id,
                request.operation_id,
                request.operation_id,
                Publication.BUILDING,
                0,
                False,
                0,
            ),
            previous=None,
        )
    return None


def _dispatch(state):
    previous = state.operation()
    if previous is None or previous.state is not Operation.RESERVED:
        failure()
    state.save_operation(
        replace(
            previous,
            state=Operation.EMBEDDING_DISPATCHED,
            embedding_was_dispatched=True,
            revision=previous.revision + 1,
        ),
        previous=previous,
    )


def _apply(request, context, vector_space):
    storage = context.projection_storage
    references = _source_references(request.items, storage.binding)
    vectors = ()
    if request.items:

        def before_dispatch():
            storage.with_transaction(_dispatch)

        if any("document_material" in item for item in request.items):
            response = context.embed_materials(
                inputs=tuple(
                    item.get(
                        "document_material", {"type": "text", "text": item.get("document_text")}
                    )
                    for item in request.items
                ),
                before_dispatch=before_dispatch,
            )
        else:
            response = context.embed_documents(
                text_inputs=tuple(item["document_text"] for item in request.items),
                before_dispatch=before_dispatch,
            )
        embedding = parse_embedding_response(response, expected_count=len(request.items))
        if (
            embedding.vector_space_digest != vector_space.digest
            or embedding.vector_space_payload != vector_space.payload
            or embedding.dimensions != vector_space.dimensions
        ):
            failure()
        values = []
        for item, reference, raw in zip(
            request.items, references, embedding.encoded_vectors, strict=True
        ):
            terms = tuple(
                MessageLexicalTerm(token, count)
                for token, count in sorted(lexical_features(item.get("document_text", "")).items())
            )
            values.append(
                RecordVector(reference, raw, terms)
                if storage.binding.source_kind == "record"
                else MessageVector(
                    reference.message_id,
                    reference.content_object_id,
                    raw,
                    terms,
                    reference.image_facet,
                )
            )
        vectors = tuple(values)
    revision = request.indexed_through_revision
    receipt = _provider_receipt(
        request=request,
        readiness="indexing",
        coverage="complete" if revision == request.canonical_corpus_revision else "lagging",
        indexed_through_revision=revision,
    )

    def publish(state):
        # At most 64 host-sealed inputs: vectors, lexical rows, receipt and
        # progress share one writer after the model response is validated.
        for offset in range(0, len(vectors), 32):
            state.publish_vectors(vectors[offset : offset + 32])
        return _complete(state, request, receipt)

    # Eligibility/deletion remain canonical selected-database facts.
    return storage.with_transaction(publish)


def _source_references(items, binding):
    if binding.source_kind == "message":
        sources = {value.key: value for value in binding.message_sources}
        keys = tuple((item["target"]["brane_id"], item["facet"]["facet_id"]) for item in items)
        if binding.record_sources:
            failure()
        for key, item in zip(keys, items, strict=True):
            reference = sources.get(key)
            if reference is None:
                failure()
            image = reference.image_facet
            if image is None:
                if "document_text" not in item or "document_material" in item:
                    failure()
            elif (
                "document_text" in item
                or item.get("document_material", {}).get("type") != "raster_image"
                or item["facet"]["facet_declaration_digest"] != image.facet_declaration_digest
                or item["evidence"]
                != {
                    "evidence_type_id": "relevance.material.raster_image.v1",
                    "evidence_digest": image.material_evidence_digest,
                }
            ):
                failure()
    elif binding.source_kind == "record":
        sources = {
            (
                value.record_id,
                value.version_id,
                value.facet_id,
                value.facet_declaration_digest,
            ): value
            for value in binding.record_sources
        }
        keys = tuple(
            (
                item["target"]["brane_id"],
                item["target"]["version_brane_id"],
                item["facet"]["facet_id"],
                item["facet"]["facet_declaration_digest"],
            )
            for item in items
        )
        if binding.message_sources:
            failure()
    else:
        failure()
    if (
        len(sources) != len(items)
        or len(set(keys)) != len(keys)
        or any(
            key not in sources or (binding.source_kind == "record" and "document_text" not in item)
            for key, item in zip(keys, items, strict=True)
        )
    ):
        failure()
    return tuple(sources[key] for key in keys)


def _complete(state, request, receipt, *, inherited=False):
    previous, generation = state.operation(), state.generation()
    if (
        previous is None
        or generation is None
        or previous.state
        not in {
            Operation.RESERVED,
            Operation.EMBEDDING_DISPATCHED,
        }
    ):
        failure()
    state.save_operation(
        replace(
            previous,
            state=Operation.COMPLETED,
            revision=previous.revision + 1,
            response_utf8=canonical_json(receipt).encode("utf-8"),
        ),
        previous=previous,
    )
    if receipt["readiness"] != "unavailable":
        state.save_generation(
            replace(
                generation,
                last_operation_id=request.operation_id,
                state=Publication.READY
                if receipt["readiness"] == "ready"
                else Publication.BUILDING,
                indexed_through_revision=receipt["indexed_through_revision"],
                base_inheritance_complete=generation.base_inheritance_complete or inherited,
                revision=generation.revision + 1,
            ),
            previous=generation,
        )
    return receipt


def _finalize(state, request):
    generation = state.generation()
    if (
        generation is None
        or generation.indexed_through_revision != request.canonical_corpus_revision
    ):
        failure()
    count = state.vector_count()
    available = count <= MAX_INDEX_ITEMS and (
        (request.ranking.index_kind_id == EXACT_INDEX_KIND_ID and count <= EXACT_SCAN_LIMIT)
        or (request.ranking.algorithm_id in NATIVE_ALGORITHM_DIGESTS and count <= EXACT_SCAN_LIMIT)
        or (
            request.ranking.index_kind_id == HNSW_INDEX_KIND_ID
            and accelerator_available(dimensions=request.ranking.dimensions)
        )
    )
    return _complete(
        state,
        request,
        _provider_receipt(
            request=request,
            readiness="ready" if available else "unavailable",
            coverage="complete" if available else "partial",
            indexed_through_revision=generation.indexed_through_revision,
        ),
    )


def _earlier_receipts_complete(state, request):
    cursor, count = None, 0
    while True:
        page = state.operation_page(after_operation_id=cursor)
        count += len(page)
        if count > 4096:
            return False
        for record in page:
            if record.operation.operation_id == request.operation_id:
                continue
            if record.state is not Operation.COMPLETED or record.response_utf8 is None:
                return False
            value = json.loads(record.response_utf8)
            # Prior operations may have an earlier corpus watermark. Reuse
            # the closed receipt validator with those exact retained facts.
            previous_request = replace(
                request,
                operation_id=record.operation.operation_id,
                operation_kind=record.operation.operation_kind.value,
                batch_digest=record.operation.batch_digest,
                canonical_corpus_revision=record.operation.target_corpus_revision,
                indexed_through_revision=record.operation.through_revision,
            )
            _validate_provider_receipt(value, request=previous_request)
            if value["indexed_through_revision"] != record.operation.through_revision:
                return False
        if len(page) < 64:
            return True
        cursor = page[-1].operation.operation_id


def _recover(state, request, bound):
    previous, generation = state.operation(), state.generation()
    if previous is not None and previous.state is Operation.COMPLETED:
        return _validate_provider_receipt(json.loads(previous.response_utf8), request=request)
    if previous is not None and previous.state in {Operation.ABORTED, Operation.EFFECT_UNRESOLVED}:
        if previous.recovery_request_digest != request.request_digest:
            failure()
        return _validate_provider_recovery_outcome(
            json.loads(previous.response_utf8), request=request
        )
    proof = getattr(state, "no_entry_confirmed", None)
    live_no_entry = (previous is not None and previous.state is Operation.EMBEDDING_DISPATCHED
                     and callable(proof) and proof() is True)
    can_abort = (previous is None or not previous.embedding_was_dispatched or live_no_entry) and (
        _earlier_receipts_complete(state, request)
    )
    outcome = _provider_recovery_outcome(
        request,
        outcome="not_committed" if can_abort else "outcome_unknown",
        operation_state="aborted" if can_abort else "effect_unresolved",
    )
    record = ProjectionOperationRecord(
        bound.job_id,
        bound.operation,
        None if previous is None else previous.execute_request_digest,
        request.request_digest,
        Operation.ABORTED if can_abort else Operation.EFFECT_UNRESOLVED,
        False if previous is None else previous.embedding_was_dispatched,
        0 if previous is None else previous.revision + 1,
        canonical_json(outcome).encode("utf-8"),
    )
    state.save_operation(record, previous=previous)
    if can_abort and generation is not None:
        state.save_generation(
            replace(
                generation,
                state=Publication.ABANDONED,
                last_operation_id=request.operation_id,
                revision=generation.revision + 1,
            ),
            previous=generation,
        )
    return outcome
