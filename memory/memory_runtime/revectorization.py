"""Job-owned Memory vector rebuilding over scoped selected-database facts.

The plugin chooses its batch strategy and validates model output. The selected
adapter owns relational integrity, shadow vectors and atomic promotion.
"""

from __future__ import annotations

import math
import struct
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from branespace.plugin_api.memory.rebuild_v1 import MemoryRebuildRecord

from .strategy import (
    MAX_DATABASE_PAGE_ROWS,
    MODEL_EMBED_DISTANCE_METRIC,
    MODEL_EMBED_VECTOR_ENCODING,
    MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
    _failure,
    _Generation,
    _require_dimensions,
    _require_exact_text,
    _require_identifier,
    _require_one_of,
    _require_same_vector_space,
    _require_sha256,
    _VectorSpace,
)

_PHASE_BUILD = "build"
_PHASE_CANCEL_RECONCILIATION = "cancel_reconciliation"
_PHASE_CUTOVER_RECONCILIATION = "cutover_reconciliation"
_PHASE_PROMOTION_RECONCILIATION = "promotion_reconciliation"
_ROLE_SOURCE_ACTIVE = "source_active"
_ROLE_TARGET_ACTIVE = "target_active"


class _RevectorizationResumeRequired(RuntimeError):
    """A host lifecycle fence changed and the Job must be reacquired."""


@dataclass(frozen=True, slots=True)
class _SourceVectorSpace:
    provider_id: str
    model_id: str
    schema_id: str
    digest: str


@dataclass(frozen=True, slots=True)
class _Inputs:
    job_id: str
    phase: str
    memory_scope_id: str
    operation_binding_digest: str
    desired_settings_revision: str
    source_space: _SourceVectorSpace
    target_space: _VectorSpace
    active_role: str


def _confirmed(database, context, inputs, work):
    generation = database.snapshot().generation
    if generation is None:
        raise _failure()
    space = generation.vector_space
    expected = (
        inputs.source_space
        if inputs.active_role == _ROLE_SOURCE_ACTIVE
        else inputs.target_space
    )
    if (
        space.payload["provider_id"],
        space.model_id,
        space.payload["schema_id"],
        space.digest,
    ) != (expected.provider_id, expected.model_id, expected.schema_id, expected.digest):
        raise _failure()
    context.active_generation.confirm_current(
        generation_pin=generation.generation_pin,
        embedding_provider_id=space.payload["provider_id"],
        embedding_model_id=space.model_id,
        vector_space_schema_id=space.payload["schema_id"],
        vector_space_digest=space.digest,
    )
    return work(database)


def _check_state(state, inputs, accepted):
    if (
        type(state) is not MemoryRebuildRecord
        or state.job_id != inputs.job_id
        or state.state not in accepted
    ):
        raise _failure()
    source, target = state.source.vector_space, state.target.vector_space
    if (
        source.payload["provider_id"],
        source.model_id,
        source.payload["schema_id"],
        source.digest,
    ) != (
        inputs.source_space.provider_id,
        inputs.source_space.model_id,
        inputs.source_space.schema_id,
        inputs.source_space.digest,
    ):
        raise _failure()
    if (
        target.digest != inputs.target_space.digest
        or state.target.generation_pin != _target_generation_pin(inputs.job_id)
        or state.target.desired_settings_revision != inputs.desired_settings_revision
    ):
        raise _failure()
    return state


def revectorize(request: Any, context: Any) -> dict[str, object]:
    inputs = _inputs(request, context)

    def transaction(work):
        return context.provider_database.with_transaction(
            lambda database: _confirmed(database, context, inputs, work)
        )

    if inputs.phase == _PHASE_CANCEL_RECONCILIATION:
        _require_role(inputs, _ROLE_SOURCE_ACTIVE)
        context.complete_abandonment(
            lambda database: _confirmed(
                database, context, inputs, lambda view: view.abandon()
            )
        )
        raise _failure()
    if inputs.phase == _PHASE_PROMOTION_RECONCILIATION:
        _require_role(inputs, _ROLE_TARGET_ACTIVE)
        context.confirm_promoted(
            lambda database: _confirmed(
                database,
                context,
                inputs,
                lambda view: _check_state(
                    view.confirm_promoted(), inputs, {"promoted"}
                ),
            )
        )
        return _activated_response()
    _require_role(inputs, _ROLE_SOURCE_ACTIVE)
    if inputs.phase == _PHASE_BUILD:
        state = _check_state(
            transaction(
                lambda database: database.begin(
                    target_generation_pin=_target_generation_pin(inputs.job_id)
                )
            ),
            inputs,
            {"building", "ready"},
        )
        if state.state == "building":
            context.prepare_generation()
        while state.state == "building":
            _require_active_checkpoint(context, inputs)
            page = transaction(
                lambda database, expected=state: database.read_page(
                    expected=expected, limit=MAX_DATABASE_PAGE_ROWS
                )
            )
            if not page:
                state = _check_state(
                    transaction(
                        lambda database, expected=state: database.ready(
                            expected=expected
                        )
                    ),
                    inputs,
                    {"building", "ready"},
                )
                continue
            response = context.embed_documents(
                text_inputs=tuple(candidate.proposition for candidate in page)
            )
            vectors = _target_vectors_from_response(
                response, target=inputs.target_space, expected_count=len(page)
            )
            _require_active_checkpoint(context, inputs)
            state = _check_state(
                transaction(
                    lambda database, expected=state, batch=page, encoded=vectors: (
                        database.commit_page(
                            expected=expected, page=batch, vectors=encoded
                        )
                    )
                ),
                inputs,
                {"building"},
            )
        context.prepare_index()
        _require_exact_checkpoint(context, "active")
    elif inputs.phase == _PHASE_CUTOVER_RECONCILIATION:
        _require_exact_checkpoint(context, "cutover_reserved")
    else:
        raise _failure()
    context.promote(
        lambda database: _confirmed(
            database,
            context,
            inputs,
            lambda view: _check_state(view.promote(), inputs, {"promoted"}),
        )
    )
    return _activated_response()


def _inputs(request: Any, context: Any) -> _Inputs:
    request_payload = request.payload
    if (
        not isinstance(request_payload, Mapping)
        or set(request_payload) != {"schema_version"}
        or type(request_payload["schema_version"]) is not int
        or request_payload["schema_version"] != 1
    ):
        raise _failure()
    source = context.source_vector_space
    target = context.target_vector_space
    source_space = _SourceVectorSpace(
        provider_id=_require_identifier(source.provider_id),
        model_id=_require_identifier(source.model_id),
        schema_id=_require_exact_text(
            source.schema_id,
            MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
        ),
        digest=_require_sha256(source.digest),
    )
    target_space = _vector_space_from_facade(target)
    if (
        _require_identifier(target.provider_id) != target_space.provider_id
        or _require_identifier(target.model_id) != target_space.model_id
        or _require_exact_text(
            target.schema_id,
            MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
        )
        != target_space.schema_id
        or _require_sha256(target.digest) != target_space.digest
    ):
        raise _failure()
    return _Inputs(
        job_id=_require_identifier(context.job_id),
        phase=_require_one_of(
            context.phase,
            {
                _PHASE_BUILD,
                _PHASE_CANCEL_RECONCILIATION,
                _PHASE_CUTOVER_RECONCILIATION,
                _PHASE_PROMOTION_RECONCILIATION,
            },
        ),
        memory_scope_id=_require_identifier(context.memory_scope_id),
        operation_binding_digest=_require_sha256(context.operation_binding_digest),
        desired_settings_revision=_require_identifier(
            context.desired_embedding_settings_revision
        ),
        source_space=source_space,
        target_space=target_space,
        active_role=_require_one_of(
            context.active_generation.role,
            {_ROLE_SOURCE_ACTIVE, _ROLE_TARGET_ACTIVE},
        ),
    )


def _vector_space_from_facade(value: Any) -> _VectorSpace:
    payload = value.payload
    if not isinstance(payload, Mapping):
        raise _failure()
    expected_fields = {
        "schema_id",
        "provider_id",
        "provider_plugin_id",
        "provider_artifact_digest",
        "model_id",
        "revision_kind",
        "revision_id",
        "dimensions",
        "query_preprocessing_id",
        "document_preprocessing_id",
        "encoding",
        "normalization",
        "distance_metric",
    }
    if set(payload) != expected_fields:
        raise _failure()
    return _VectorSpace(
        provider_id=_require_identifier(payload["provider_id"]),
        provider_plugin_id=_require_identifier(payload["provider_plugin_id"]),
        provider_artifact_digest=_require_sha256(payload["provider_artifact_digest"]),
        model_id=_require_identifier(payload["model_id"]),
        revision_kind=_require_one_of(
            payload["revision_kind"],
            {"immutable", "provider_managed"},
        ),
        revision_id=_require_identifier(payload["revision_id"]),
        schema_id=_require_exact_text(
            payload["schema_id"],
            MODEL_EMBED_VECTOR_SPACE_SCHEMA_ID,
        ),
        digest=_require_sha256(value.digest),
        dimensions=_require_dimensions(payload["dimensions"]),
        query_preprocessing_id=_require_identifier(payload["query_preprocessing_id"]),
        document_preprocessing_id=_require_identifier(
            payload["document_preprocessing_id"]
        ),
        encoding=_require_exact_text(
            payload["encoding"],
            MODEL_EMBED_VECTOR_ENCODING,
        ),
        normalization=_require_one_of(payload["normalization"], {"none", "unit_l2"}),
        distance_metric=_require_exact_text(
            payload["distance_metric"],
            MODEL_EMBED_DISTANCE_METRIC,
        ),
    )


def _target_vectors_from_response(
    response: Any,
    *,
    target: _VectorSpace,
    expected_count: int,
) -> tuple[bytes, ...]:
    response_space = _vector_space_from_facade(response.vector_space)
    _require_same_vector_space(
        _generation_from_target(
            generation_pin="revectorization.target.response",
            desired_settings_revision="revectorization.target.response",
            target=target,
        ),
        response_space,
    )
    vectors = response.float_vectors
    if type(vectors) is not tuple or len(vectors) != expected_count:
        raise _failure()
    encoded: list[bytes] = []
    for vector in vectors:
        if type(vector) is not tuple or len(vector) != target.dimensions:
            raise _failure()
        if any(type(item) is not float or not math.isfinite(item) for item in vector):
            raise _failure()
        try:
            vector_data = struct.pack(f"<{target.dimensions}f", *vector)
        except OverflowError, struct.error:
            raise _failure() from None
        decoded = tuple(item[0] for item in struct.iter_unpack("<f", vector_data))
        norm = math.sqrt(math.fsum(item * item for item in decoded))
        if not math.isfinite(norm) or norm <= 0:
            raise _failure()
        if target.normalization == "unit_l2" and not math.isclose(
            norm,
            1.0,
            rel_tol=1e-4,
            abs_tol=1e-5,
        ):
            raise _failure()
        encoded.append(vector_data)
    return tuple(encoded)


def _generation_from_target(
    *,
    generation_pin: str,
    desired_settings_revision: str,
    target: _VectorSpace,
) -> _Generation:
    return _Generation(
        generation_pin=_require_identifier(generation_pin, maximum=1_024),
        embedding_provider_id=target.provider_id,
        embedding_provider_plugin_id=target.provider_plugin_id,
        embedding_provider_artifact_digest=target.provider_artifact_digest,
        embedding_model_id=target.model_id,
        embedding_revision_kind=target.revision_kind,
        embedding_revision_id=target.revision_id,
        vector_space_schema_id=target.schema_id,
        vector_space_digest=target.digest,
        dimensions=target.dimensions,
        query_preprocessing_id=target.query_preprocessing_id,
        document_preprocessing_id=target.document_preprocessing_id,
        encoding=target.encoding,
        normalization=target.normalization,
        distance_metric=target.distance_metric,
        desired_settings_revision=_require_identifier(desired_settings_revision),
    )


def _target_generation_pin(job_id: str) -> str:
    return str(uuid5(NAMESPACE_URL, f"local-vector-memory:revectorize:{job_id}"))


def _require_active_checkpoint(context: Any, inputs: _Inputs) -> None:
    checkpoint = context.checkpoint()
    if checkpoint == "active":
        return
    if checkpoint == "cancel_requested":
        raise _RevectorizationResumeRequired(
            "local vector Memory revectorization requires cancellation reconciliation"
        )
    if checkpoint == "cutover_reserved":
        raise _RevectorizationResumeRequired(
            "local vector Memory revectorization requires reacquisition"
        )
    raise _failure()


def _require_exact_checkpoint(context: Any, expected: str) -> None:
    checkpoint = context.checkpoint()
    if type(checkpoint) is not str or checkpoint != expected:
        raise _RevectorizationResumeRequired(
            "local vector Memory revectorization lifecycle changed"
        )


def _require_role(inputs: _Inputs, expected: str) -> None:
    if inputs.active_role != expected:
        raise _failure()


def _activated_response() -> dict[str, object]:
    return {"schema_version": 1, "outcome": "activated"}
