"""Provider-owned generation retirement and exact prior-effect recovery proof."""

import json
from types import SimpleNamespace

from .constants import HOST_PROJECTION_GENERATION_SCHEMA_ID
from .maintenance_protocol import _validate_provider_receipt
from .ranking import parse_base_generation, parse_ranking_descriptor, parse_target_generation
from .store import load_generation
from .validation import (
    LocalVectorRelevanceError,
    canonical_json,
    failure,
    require_digest,
    require_revision,
    require_uuid,
)


def retire_generation(request, context):
    from .maintenance import _generation_coordinates_match

    receipt = {
        "schema_id": "branespace.relevance_projection.host_local.retirement_receipt.v1",
        "schema_version": 1,
        "request_digest": request.request_digest,
        "operation_digest": request.operation_digest,
        "target_generation_digest": request.target_generation.digest,
        "outcome": "abandoned",
        "previous_effect_outcome": "outcome_unknown",
    }
    coordinate = (request.projection_key, request.target_generation.generation)
    encoded = canonical_json(receipt)

    def retire(database):
        previous = database.fetch_one(
            "SELECT operation_id, operation_digest, request_digest, response_payload "
            "FROM relevance_local_vector_retirements "
            "WHERE projection_key = ? AND index_generation = ?",
            coordinate,
        )
        expected = (request.operation_id, request.operation_digest, request.request_digest, encoded)
        if previous is not None:
            if previous != expected:
                failure()
            return receipt
        operation = database.fetch_one(
            "SELECT operation_digest, projection_key, index_generation "
            "FROM relevance_local_vector_operations WHERE operation_id = ?",
            (request.operation_id,),
        )
        if operation is not None and operation != (request.operation_digest, *coordinate):
            failure()
        generation = load_generation(
            database, projection_key=coordinate[0], index_generation=coordinate[1]
        )
        if generation is not None:
            if not _generation_coordinates_match(generation, request):
                failure()
            if generation.state not in {"building", "ready", "abandoned"}:
                failure()
            database.execute(
                "UPDATE relevance_local_vector_generations SET state = 'abandoned' "
                "WHERE projection_key = ? AND index_generation = ?",
                coordinate,
            )
        database.execute(
            "INSERT INTO relevance_local_vector_retirements "
            "(projection_key, index_generation, operation_id, operation_digest, "
            "request_digest, response_payload) VALUES (?, ?, ?, ?, ?, ?)",
            (*coordinate, *expected),
        )
        return receipt

    return context.provider_database.with_transaction(retire)


# One recovery transaction must stay inside the host's row/cell/byte budgets.
# Exceeding this finite proof envelope never authorizes a generation abort.
MAX_RECOVERY_PROOF_OPERATIONS = 128


def can_abort_generation(database, generation, *, operation_id):
    """Prove other operations settled; caller separately fences current no-dispatch.

    The caller tombstones the current operation and abandons this generation in
    this same transaction. No content, vector, model binding or network is read.
    Ordinary unavailable storage raises; malformed/incomplete evidence supplies
    no proof and retains the conservative unresolved outcome.
    """
    if generation.state != "building":
        return False
    rows = database.fetch_all(
        "SELECT op.operation_id, op.operation_digest, op.request_digest, op.operation_kind, "
        "op.batch_digest, op.embedding_was_dispatched, op.state, op.response_payload, "
        "batch.operation_id, batch.request_digest, batch.projection_key, batch.index_generation, "
        "batch.indexed_through_revision, batch.response_payload = op.response_payload "
        "FROM relevance_local_vector_operations AS op "
        "LEFT JOIN relevance_local_vector_batches AS batch ON batch.operation_id = op.operation_id "
        "WHERE op.projection_key = ? AND op.index_generation = ? AND op.operation_id != ? "
        "ORDER BY op.operation_id LIMIT ?",
        (
            generation.projection_key,
            generation.index_generation,
            operation_id,
            MAX_RECOVERY_PROOF_OPERATIONS + 1,
        ),
    )
    if len(rows) > MAX_RECOVERY_PROOF_OPERATIONS:
        return False
    orphan = database.fetch_one(
        "SELECT 1 FROM relevance_local_vector_batches AS batch "
        "LEFT JOIN relevance_local_vector_operations AS op ON op.operation_id = batch.operation_id "
        "WHERE batch.projection_key = ? AND batch.index_generation = ? AND "
        "(op.operation_id IS NULL OR op.operation_kind != 'apply' "
        "OR op.batch_digest != batch.batch_digest OR op.request_digest != batch.request_digest "
        "OR op.projection_key != batch.projection_key OR op.index_generation != batch.index_generation) "
        "LIMIT 1",
        (generation.projection_key, generation.index_generation),
    )
    current_batch = database.fetch_one(
        "SELECT 1 FROM relevance_local_vector_batches WHERE operation_id = ? LIMIT 1",
        (operation_id,),
    )
    if orphan is not None or current_batch is not None:
        return False
    try:
        return _receipts_prove_progress(rows, generation, operation_id)
    except LocalVectorRelevanceError, ValueError, TypeError, KeyError, AttributeError:
        return False


def _receipts_prove_progress(rows, generation, operation_id):
    ranking = parse_ranking_descriptor(json.loads(generation.ranking_descriptor_payload))
    base = parse_base_generation(
        None
        if generation.base_generation_payload is None
        else json.loads(generation.base_generation_payload),
        expected_digest=generation.base_generation_digest,
    )
    target = parse_target_generation(
        {
            "schema_id": HOST_PROJECTION_GENERATION_SCHEMA_ID,
            "schema_version": 1,
            "generation": generation.index_generation,
            "maintenance_route_digest": generation.maintenance_route_digest,
            "projection_space_digest": generation.projection_space_digest,
            "base_generation_digest": generation.base_generation_digest,
        },
        expected_digest=generation.target_generation_digest,
        ranking=ranking,
        base_generation_digest=generation.base_generation_digest,
    )
    max_revision = 0 if base is None else base.indexed_through_revision
    created_operation_seen = generation.created_operation_id == operation_id
    seen = set()
    for row in rows:
        if type(row) is not tuple or len(row) != 14:
            return False
        prior_id, operation_digest, request_digest, kind, batch_digest, dispatched, state, raw = (
            row[:8]
        )
        require_uuid(prior_id)
        require_digest(operation_digest)
        require_digest(request_digest)
        if (
            prior_id in seen
            or state != "completed"
            or type(dispatched) is not int
            or dispatched not in {0, 1}
            or kind not in {"apply", "seed", "finalize"}
            or (dispatched == 1 and kind != "apply")
            or type(raw) is not str
        ):
            return False
        seen.add(prior_id)
        created_operation_seen |= prior_id == generation.created_operation_id
        receipt = json.loads(raw)
        if canonical_json(receipt) != raw:
            return False
        canonical_revision = require_revision(receipt["canonical_corpus_revision"])
        if canonical_revision > generation.target_corpus_revision:
            return False
        checked = _validate_provider_receipt(
            receipt,
            request=SimpleNamespace(
                operation_id=prior_id,
                operation_kind=kind,
                batch_digest=batch_digest,
                target_generation=target,
                base_generation=base,
                ranking=ranking,
                canonical_corpus_revision=canonical_revision,
            ),
        )
        indexed = checked["indexed_through_revision"]
        if (
            indexed > generation.indexed_through_revision
            or (checked["coverage"] == "complete" and indexed != canonical_revision)
            or (checked["coverage"] == "lagging" and indexed >= canonical_revision)
        ):
            return False
        if kind == "apply":
            require_digest(batch_digest)
            if row[8:] != (
                prior_id,
                request_digest,
                generation.projection_key,
                generation.index_generation,
                indexed,
                1,
            ):
                return False
        elif batch_digest is not None or row[8:] != (None,) * 6:
            return False
        max_revision = max(max_revision, indexed)
    return created_operation_seen and max_revision == generation.indexed_through_revision
