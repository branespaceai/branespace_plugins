from __future__ import annotations

import base64
import sqlite3
import struct
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from branespace.kernel.domain.governance.permissions import RiskClass
from branespace.plugin_api.contracts.models.embed_v1 import (
    ModelEmbeddingResponse,
    ModelEmbeddingVectorSpace,
)
from branespace.plugin_api.contracts.relevance.query_v1 import (
    RELEVANCE_QUERY_AUTHORITY_SCOPE_SCHEMA_ID,
    RELEVANCE_QUERY_CAPABILITY_NAME,
    RELEVANCE_QUERY_CONTRACT_DIGEST,
    RELEVANCE_QUERY_CONTRACT_ID,
    RELEVANCE_QUERY_REQUEST_SCHEMA_ID,
    RelevanceQueryAuthorityScope,
    RelevanceQueryRequest,
    relevance_query_request_digest,
    relevance_query_route_digest,
)

from relevance_local_vector.constants import (
    EXACT_ALGORITHM_DIGEST,
    EXACT_ALGORITHM_ID,
    EXACT_INDEX_KIND_DIGEST,
    EXACT_INDEX_KIND_ID,
    EXACT_RERANK_ID,
    EXACT_RERANK_VERSION,
    HNSW_ALGORITHM_DIGEST,
    HNSW_ALGORITHM_ID,
    HNSW_INDEX_KIND_DIGEST,
    HNSW_INDEX_KIND_ID,
    HOST_PROJECTION_BASE_GENERATION_SCHEMA_ID,
    HOST_PROJECTION_GENERATION_SCHEMA_ID,
    HOST_PROJECTION_RANKING_DESCRIPTOR_SCHEMA_ID,
    HOST_PROJECTION_WORKER_FACET_ID,
    HOST_PROJECTION_WORKER_REQUEST_SCHEMA_ID,
    METRIC,
    NORMALIZATION,
    PLUGIN_ID,
    QUERY_PROVIDER_ID,
    RANKING_SPACE_ID,
    RERANK_RULE_DIGEST,
)
from relevance_local_vector.ranking import (
    parse_ranking_descriptor,
    ranking_space_digest_for,
)
from relevance_local_vector.validation import canonical_digest

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "migrations" / "001_local_vector_relevance.sql"
SOURCE_PLUGIN_ID = "ai.branespace.crm.simple"
SOURCE_AUTHORITY_ID = "kernel.domain_records/core_local"
AUTHORITY_ID = f"{SOURCE_PLUGIN_ID}/local"
CORPUS_ID = "crm.simple.records.v1"
FACET_DIGEST = "sha256:" + ("2" * 64)
PRIVACY_SCOPE_DIGEST = "sha256:" + ("f" * 64)
TENANT_SCOPE_DIGEST = "sha256:" + ("1" * 64)
AUTHORITY_BINDING_DIGEST = "sha256:" + ("c" * 64)
PROVIDER_RUNTIME_ARTIFACT_DIGEST = "sha256:" + ("e" * 64)


def identifier_uuid(value: int) -> str:
    return str(uuid.UUID(f"00000000-0000-4000-8000-{value:012x}"))


def digest(character: str) -> str:
    return "sha256:" + (character * 64)


class DatabaseFacade:
    def __init__(self, owner: ProviderDatabase) -> None:
        self.owner = owner
        self.start_total_changes = owner.connection.total_changes
        self.statement_count = 0
        self.sql_bytes = 0
        self.parameter_bytes = 0
        self.result_cells = 0
        self.result_bytes = 0

    def fetch_one(self, sql: str, parameters: tuple[object, ...] = ()) -> tuple[object, ...] | None:
        self._begin(sql, parameters)
        rows = self.owner.connection.execute(sql, parameters).fetchmany(2)
        if len(rows) > 1:
            raise AssertionError("fetch_one returned multiple rows")
        if not rows:
            return None
        result = tuple(rows[0])
        self._record_result((result,))
        return result

    def fetch_all(
        self, sql: str, parameters: tuple[object, ...] = ()
    ) -> tuple[tuple[object, ...], ...]:
        self._begin(sql, parameters)
        rows = self.owner.connection.execute(sql, parameters).fetchmany(257)
        if len(rows) > 256:
            raise AssertionError("fetch_all exceeded the host's 256-row transaction bound")
        result = tuple(tuple(row) for row in rows)
        self._record_result(result)
        return result

    def execute(self, sql: str, parameters: tuple[object, ...] = ()) -> int:
        self._begin(sql, parameters)
        changed = self.owner.connection.execute(sql, parameters).rowcount
        self._check_changes()
        return changed

    def execute_many(
        self,
        sql: str,
        parameter_sets: tuple[tuple[object, ...], ...],
    ) -> int:
        if not 1 <= len(parameter_sets) <= 512:
            raise AssertionError("execute_many item bound exceeded")
        for parameters in parameter_sets:
            self._validate_parameters(parameters)
        self.statement_count += len(parameter_sets)
        self.sql_bytes += len(sql.encode("utf-8"))
        self.parameter_bytes += sum(
            self._parameter_size(value) for row in parameter_sets for value in row
        )
        self._check_operation_budget()
        changed = self.owner.connection.executemany(sql, parameter_sets).rowcount
        self._check_changes()
        return changed

    def _begin(self, sql: str, parameters: tuple[object, ...]) -> None:
        self._validate_parameters(parameters)
        self.statement_count += 1
        self.sql_bytes += len(sql.encode("utf-8"))
        self.parameter_bytes += sum(self._parameter_size(value) for value in parameters)
        self._check_operation_budget()

    def _check_operation_budget(self) -> None:
        if self.statement_count > 512:
            raise AssertionError("transaction statement bound exceeded")
        if self.sql_bytes > 16_384:
            raise AssertionError("transaction SQL-byte bound exceeded")
        if self.parameter_bytes > 1_048_576:
            raise AssertionError("transaction parameter-byte bound exceeded")

    def _validate_parameters(self, parameters: tuple[object, ...]) -> None:
        if type(parameters) is not tuple or len(parameters) > 128:
            raise AssertionError("statement parameter bound exceeded")
        for value in parameters:
            self._parameter_size(value)

    @staticmethod
    def _parameter_size(value: object) -> int:
        if value is None:
            return 0
        if type(value) in {int, float}:
            return 8
        if type(value) is str:
            return len(value.encode("utf-8"))
        if type(value) is bytes:
            return len(value)
        raise AssertionError(f"unsupported SQLite value: {type(value)!r}")

    def _record_result(self, rows: tuple[tuple[object, ...], ...]) -> None:
        self.result_cells += sum(len(row) for row in rows)
        self.result_bytes += sum(self._parameter_size(value) for row in rows for value in row)
        if self.result_cells > 4_096:
            raise AssertionError("transaction result-cell bound exceeded")
        if self.result_bytes > 1_048_576:
            raise AssertionError("transaction result-byte bound exceeded")

    def _check_changes(self) -> None:
        if self.owner.connection.total_changes - self.start_total_changes > 65_536:
            raise AssertionError("transaction change bound exceeded")


class ProviderDatabase:
    def __init__(self, path: Path) -> None:
        new = not path.exists()
        self.path = path
        self.connection = sqlite3.connect(path, isolation_level=None)
        self.connection.execute("PRAGMA foreign_keys = ON")
        if new:
            for migration in sorted(MIGRATION.parent.glob("*.sql")):
                self.connection.executescript(migration.read_text(encoding="utf-8"))
        self.in_transaction = False
        self.read_only = False

    def with_transaction(self, work):
        if self.in_transaction:
            raise AssertionError("nested provider transaction")
        self.in_transaction = True
        self.connection.execute("BEGIN" if self.read_only else "BEGIN IMMEDIATE")
        try:
            result = work(DatabaseFacade(self))
            violations = self.connection.execute("PRAGMA foreign_key_check").fetchall()
            if violations:
                raise AssertionError(violations)
            self.connection.execute("COMMIT")
            return result
        except BaseException:
            self.connection.execute("ROLLBACK")
            raise
        finally:
            self.in_transaction = False

    def scalar(self, sql: str, parameters: tuple[object, ...] = ()) -> object:
        row = self.connection.execute(sql, parameters).fetchone()
        if row is None or len(row) != 1:
            raise AssertionError("scalar query failed")
        return row[0]

    def close(self) -> None:
        self.connection.close()


def vector_space(*, dimensions: int = 3) -> ModelEmbeddingVectorSpace:
    return ModelEmbeddingVectorSpace.from_parts(
        provider_id="tests.embedding.provider",
        provider_plugin_id="tests.embedding.plugin",
        provider_artifact_digest=digest("a"),
        model_id="tests.embedding.model",
        revision_kind="immutable",
        revision_id="tests.embedding.weights.v1",
        dimensions=dimensions,
        query_preprocessing_id="tests.embedding.query.v1",
        document_preprocessing_id="tests.embedding.document.v1",
        normalization="unit_l2",
    )


def embedding_response(
    vectors: tuple[tuple[float, ...], ...],
    *,
    space: ModelEmbeddingVectorSpace,
) -> ModelEmbeddingResponse:
    return ModelEmbeddingResponse.from_payload(
        {
            "schema_version": 1,
            "vectors": [
                {"data": base64.b64encode(struct.pack(f"<{len(vector)}f", *vector)).decode("ascii")}
                for vector in vectors
            ],
            "vector_space": dict(space.payload),
        }
    )


class WorkerContext:
    def __init__(
        self,
        database: ProviderDatabase,
        *,
        document_vectors: dict[str, tuple[float, ...]],
        fail_embedding: bool = False,
        dimensions: int = 3,
    ) -> None:
        self.provider_database = database
        self.vector_space = vector_space(dimensions=dimensions)
        self.document_vectors = document_vectors
        self.fail_embedding = fail_embedding
        self.embedding_calls: list[tuple[str, ...]] = []
        self.operation_binding_context: SimpleNamespace | None = None

    def embed_documents(
        self, *, text_inputs: tuple[str, ...], before_dispatch=None
    ) -> ModelEmbeddingResponse:
        if before_dispatch is not None:
            before_dispatch()
        if self.provider_database.in_transaction:
            raise AssertionError("embedding inside transaction")
        self.embedding_calls.append(text_inputs)
        if self.fail_embedding:
            raise HostEmbeddingUnavailable("embedding unavailable")
        return embedding_response(
            tuple(self.document_vectors[text] for text in text_inputs),
            space=self.vector_space,
        )


class QueryContext:
    def __init__(
        self,
        database: ProviderDatabase,
        *,
        query_vector: tuple[float, ...],
        dimensions: int = 3,
    ) -> None:
        self.provider_database = database
        self.vector_space = vector_space(dimensions=dimensions)
        self.query_vector = query_vector
        self.embedding_calls = 0
        self.operation_binding_context: SimpleNamespace | None = None

    def embed_query(self) -> ModelEmbeddingResponse:
        if self.provider_database.in_transaction:
            raise AssertionError("embedding inside transaction")
        self.embedding_calls += 1
        return embedding_response((self.query_vector,), space=self.vector_space)


class RecoveryContext:
    """Revoked recovery surface: private DB and operation binding only."""

    def __init__(self, database: ProviderDatabase) -> None:
        self.provider_database = database
        self.operation_binding_context: SimpleNamespace | None = None

    @property
    def vector_space(self) -> object:
        raise AssertionError("recovery must not resolve a model vector space")

    def embed_documents(self, *, text_inputs: tuple[str, ...]) -> ModelEmbeddingResponse:
        raise AssertionError("recovery must not dispatch model embedding")


class HostEmbeddingUnavailable(RuntimeError):
    pass


def brane_reference(
    stable: int,
    version: int,
    *,
    authority_id: str = AUTHORITY_ID,
) -> dict[str, object]:
    return {
        "authority_id": authority_id,
        "brane_type_id": "crm.record",
        "brane_id": identifier_uuid(stable),
        "version_brane_type_id": "crm.record.version",
        "version_brane_id": identifier_uuid(version),
    }


def projection_item(
    *,
    stable: int,
    version: int,
    text: str,
    evidence: str = "3",
    authority_id: str = AUTHORITY_ID,
    source_plugin_id: str = SOURCE_PLUGIN_ID,
    facet_declaration_digest: str = FACET_DIGEST,
) -> dict[str, object]:
    target = brane_reference(stable, version, authority_id=authority_id)
    return {
        "document_text": text,
        "target": target,
        "facet": {
            "source_plugin_id": source_plugin_id,
            "facet_id": "crm.record.semantic_text.v1",
            "facet_declaration_digest": facet_declaration_digest,
        },
        "presentable_parent": dict(target),
        "source_lineage": [
            {
                "relation_type_id": "crm.record.self.v1",
                "source": dict(target),
            }
        ],
        "evidence": {
            "evidence_type_id": "crm.record.embedding_evidence.v1",
            "evidence_digest": digest(evidence),
        },
    }


def tombstone_for(item: dict[str, object]) -> dict[str, object]:
    return {"target": item["target"], "facet": item["facet"]}


def worker_request(
    *,
    operation: int,
    operation_kind: str,
    index_generation: int = 1,
    target_corpus_revision: int = 1,
    batch: int = 100,
    indexed_through_revision: int | None = None,
    items: list[dict[str, object]] | None = None,
    tombstones: list[dict[str, object]] | None = None,
    hnsw: bool = False,
    dimensions: int = 3,
    phase: str = "execute",
    base_generation: dict[str, object] | None = None,
    operation_digest: str | None = None,
    source_authority_id: str = SOURCE_AUTHORITY_ID,
    target_authority_id: str = AUTHORITY_ID,
    source_plugin_id: str = SOURCE_PLUGIN_ID,
    corpus_id: str = CORPUS_ID,
    privacy_scope_digest: str = PRIVACY_SCOPE_DIGEST,
    tenant_scope_digest: str = TENANT_SCOPE_DIGEST,
    authority_binding_digest: str = AUTHORITY_BINDING_DIGEST,
    provider_runtime_artifact_digest: str = PROVIDER_RUNTIME_ARTIFACT_DIGEST,
    maintenance_route: str | None = None,
    base_generation_handoff: dict[str, str] | None = None,
) -> SimpleNamespace:
    ranking = ranking_descriptor(
        index_generation=index_generation,
        hnsw=hnsw,
        dimensions=dimensions,
    )
    base_generation_digest = None if base_generation is None else canonical_digest(base_generation)
    maintenance_route_digest = maintenance_route or (
        digest("7") if base_generation is None else base_generation["maintenance_route_digest"]
    )
    target_generation = {
        "schema_id": HOST_PROJECTION_GENERATION_SCHEMA_ID,
        "schema_version": 1,
        "generation": index_generation,
        "maintenance_route_digest": maintenance_route_digest,
        "projection_space_digest": parse_ranking_descriptor(ranking).projection_space_digest,
        "base_generation_digest": base_generation_digest,
    }
    operation_through_revision = (
        target_corpus_revision if indexed_through_revision is None else indexed_through_revision
    )
    exact_operation_digest = operation_digest or canonical_digest(
        {
            "operation": operation,
            "operation_kind": operation_kind,
            "index_generation": index_generation,
            "target_corpus_revision": target_corpus_revision,
            "through_revision": (
                base_generation["indexed_through_revision"]
                if operation_kind == "seed" and base_generation is not None
                else operation_through_revision
            ),
            "batch": batch if operation_kind == "apply" else None,
            "base_generation_digest": base_generation_digest,
        }
    )
    payload: dict[str, object] = {
        "schema_id": HOST_PROJECTION_WORKER_REQUEST_SCHEMA_ID,
        "schema_version": 1,
        "operation_id": identifier_uuid(operation),
        "operation_digest": exact_operation_digest,
        "phase": phase,
        "operation_kind": operation_kind,
        "operation_route_digest": digest("8"),
        "maintenance_route_digest": maintenance_route_digest,
        "maintenance_authority_scope_digest": digest("9"),
        "source_authority_id": source_authority_id,
        "target_authority_id": target_authority_id,
        "source_plugin_id": source_plugin_id,
        "corpus_id": corpus_id,
        "privacy_scope_digest": privacy_scope_digest,
        "tenant_scope_digest": tenant_scope_digest,
        "authority_binding_digest": authority_binding_digest,
        "provider_runtime_artifact_digest": provider_runtime_artifact_digest,
        "canonical_corpus_revision": target_corpus_revision,
        "target_generation": target_generation,
        "target_generation_digest": canonical_digest(target_generation),
        "base_generation": base_generation,
        "base_generation_digest": base_generation_digest,
        "ranking_descriptor": ranking,
    }
    if base_generation_handoff is not None:
        payload["base_generation_handoff"] = base_generation_handoff
    if operation_kind == "apply":
        payload.update(
            {
                "batch_digest": canonical_digest(
                    {
                        "batch": batch,
                        "target_generation_digest": payload["target_generation_digest"],
                    }
                ),
                "indexed_through_revision": (
                    target_corpus_revision
                    if indexed_through_revision is None
                    else indexed_through_revision
                ),
            }
        )
        if phase == "execute":
            payload.update(
                {
                    "items": [] if items is None else items,
                    "tombstones": [] if tombstones is None else tombstones,
                }
            )
    return SimpleNamespace(payload=payload)


def base_generation_from_worker(
    response: dict[str, object],
    *,
    job: int = 700,
) -> dict[str, object]:
    target = response["target_generation"]
    ranking = response["ranking_descriptor"]
    return {
        "schema_id": HOST_PROJECTION_BASE_GENERATION_SCHEMA_ID,
        "schema_version": 1,
        "job_id": identifier_uuid(job),
        "generation": target["generation"],
        "maintenance_route_digest": target["maintenance_route_digest"],
        "projection_space_digest": target["projection_space_digest"],
        "target_generation_digest": response["target_generation_digest"],
        "ranking_descriptor_digest": canonical_digest(ranking),
        "checkpoint_digest": canonical_digest(
            {
                "generation": target["generation"],
                "indexed_through_revision": response["indexed_through_revision"],
            }
        ),
        "indexed_through_revision": response["indexed_through_revision"],
        "provider_receipt_digest": canonical_digest(response),
    }


def ranking_descriptor(
    *,
    index_generation: int,
    hnsw: bool = False,
    dimensions: int = 3,
) -> dict[str, object]:
    space = vector_space(dimensions=dimensions)
    if hnsw:
        algorithm_id = HNSW_ALGORITHM_ID
        algorithm_digest = HNSW_ALGORITHM_DIGEST
        index_kind_id = HNSW_INDEX_KIND_ID
        index_kind_digest = HNSW_INDEX_KIND_DIGEST
    else:
        algorithm_id = EXACT_ALGORITHM_ID
        algorithm_digest = EXACT_ALGORITHM_DIGEST
        index_kind_id = EXACT_INDEX_KIND_ID
        index_kind_digest = EXACT_INDEX_KIND_DIGEST
    return {
        "schema_id": HOST_PROJECTION_RANKING_DESCRIPTOR_SCHEMA_ID,
        "schema_version": 1,
        "algorithm_id": algorithm_id,
        "algorithm_digest": algorithm_digest,
        "index_kind_id": index_kind_id,
        "index_kind_digest": index_kind_digest,
        "index_generation": index_generation,
        "projection_space_kind": "vector",
        "ranking_space_id": RANKING_SPACE_ID,
        "ranking_space_digest": ranking_space_digest_for(space.digest),
        "vector_space_digest": space.digest,
        "metric": METRIC,
        "normalization": NORMALIZATION,
        "dimensions": space.dimensions,
        "exact_rerank_id": EXACT_RERANK_ID,
        "exact_rerank_version": EXACT_RERANK_VERSION,
        "rerank_rule_digest": RERANK_RULE_DIGEST,
    }


def run_worker(request: SimpleNamespace, context: WorkerContext) -> dict[str, object]:
    from relevance_local_vector.maintenance import maintain_host_projection

    payload = request.payload
    base = payload["base_generation"]
    operation_kind = payload["operation_kind"]
    if operation_kind == "seed":
        from_revision = 0
        through_revision = base["indexed_through_revision"]
    elif operation_kind == "apply":
        from_revision = 1
        through_revision = payload["indexed_through_revision"]
    else:
        from_revision = payload["canonical_corpus_revision"]
        through_revision = payload["canonical_corpus_revision"]
    context.operation_binding_context = SimpleNamespace(
        operation_id=payload["operation_id"],
        operation_digest=payload["operation_digest"],
        operation_kind=operation_kind,
        operation_route_digest=payload["operation_route_digest"],
        maintenance_route_digest=payload["maintenance_route_digest"],
        maintenance_authority_scope_digest=payload["maintenance_authority_scope_digest"],
        source_authority_id=payload["source_authority_id"],
        target_authority_id=payload["target_authority_id"],
        source_corpus_id=payload["corpus_id"],
        source_plugin_id=payload["source_plugin_id"],
        privacy_scope_digest=payload["privacy_scope_digest"],
        tenant_scope_digest=payload["tenant_scope_digest"],
        authority_binding_digest=payload["authority_binding_digest"],
        provider_runtime_artifact_digest=payload["provider_runtime_artifact_digest"],
        provider_id=QUERY_PROVIDER_ID,
        provider_plugin_id=PLUGIN_ID,
        worker_facet_id=HOST_PROJECTION_WORKER_FACET_ID,
        target_generation_digest=payload["target_generation_digest"],
        base_generation=base,
        base_generation_digest=payload["base_generation_digest"],
        base_generation_handoff=payload.get("base_generation_handoff"),
        target_corpus_revision=payload["canonical_corpus_revision"],
        from_revision=from_revision,
        through_revision=through_revision,
        batch_digest=payload.get("batch_digest"),
    )
    return maintain_host_projection(request, context)


def query_request(
    *,
    ranking: dict[str, object],
    corpus_revision: int = 1,
    maximum: int = 8,
    source_plugin_id: str = SOURCE_PLUGIN_ID,
    authority_id: str = AUTHORITY_ID,
    corpus_id: str = CORPUS_ID,
    privacy_scope_digest: str = PRIVACY_SCOPE_DIGEST,
    tenant_scope_digest: str = TENANT_SCOPE_DIGEST,
    authority_binding_digest: str = AUTHORITY_BINDING_DIGEST,
    provider_runtime_artifact_digest: str = PROVIDER_RUNTIME_ARTIFACT_DIGEST,
    target_classes: list[dict[str, object]] | None = None,
) -> RelevanceQueryRequest:
    query: dict[str, object] = {
        "mode": "authority_query",
        "modality": "text",
        "material_class": "conversation.completed_content",
        "items": [
            {
                "content_brane_id": identifier_uuid(900),
                "content_version_brane_id": identifier_uuid(901),
                "text": "renewal risk",
            }
        ],
    }
    caller = {
        "plugin_id": "ai.branespace.shell.spatial",
        "purpose_id": "spatial.conversation.relevance.v1",
    }
    route: dict[str, object] = {
        "route_kind": "host_local_projection",
        "source_plugin_id": source_plugin_id,
        "source_plugin_version": "1.2.3",
        "source_manifest_digest": digest("b"),
        "source_runtime": {"kind": "none"},
        "authority_kind": "core_local",
        "authority_mode_id": "local",
        "authority_id": authority_id,
        "authority_binding_digest": authority_binding_digest,
        "settings": {"kind": "none"},
        "connection": {"kind": "none"},
        "query_mode": "authority_query",
        "query_space": {"kind": "provider_private"},
        "provider_id": QUERY_PROVIDER_ID,
        "provider_plugin_id": PLUGIN_ID,
        "provider_class": "local_runtime",
        "provider_plugin_version": "0.1.0",
        "provider_manifest_digest": digest("d"),
        "provider_runtime_artifact_digest": provider_runtime_artifact_digest,
        "contract_id": RELEVANCE_QUERY_CONTRACT_ID,
        "contract_digest": RELEVANCE_QUERY_CONTRACT_DIGEST,
        "privacy_scope_digest": privacy_scope_digest,
        "tenant_scope_digest": tenant_scope_digest,
        "authority_scope_schema_id": RELEVANCE_QUERY_AUTHORITY_SCOPE_SCHEMA_ID,
        "corpus_id": corpus_id,
        "corpus_revision": corpus_revision,
        "destination": {
            "destination_id": QUERY_PROVIDER_ID,
            "egress_class": "local_process",
        },
        "ranking": dict(ranking),
    }
    scope = {
        "schema_version": 1,
        "caller": caller,
        "authority": {
            "kind": route["authority_kind"],
            "mode_id": route["authority_mode_id"],
            "authority_id": route["authority_id"],
            "binding_digest": route["authority_binding_digest"],
        },
        "source": {
            "plugin_id": route["source_plugin_id"],
            "plugin_version": route["source_plugin_version"],
            "manifest_digest": route["source_manifest_digest"],
            "runtime": route["source_runtime"],
        },
        "settings": route["settings"],
        "connection": route["connection"],
        "provider": {
            "provider_id": route["provider_id"],
            "plugin_id": route["provider_plugin_id"],
            "provider_class": route["provider_class"],
            "plugin_version": route["provider_plugin_version"],
            "manifest_digest": route["provider_manifest_digest"],
            "runtime_artifact_digest": route["provider_runtime_artifact_digest"],
        },
        "contract": {
            "contract_id": route["contract_id"],
            "contract_digest": route["contract_digest"],
        },
        "corpus_id": route["corpus_id"],
        "privacy_scope_digest": route["privacy_scope_digest"],
        "tenant_scope_digest": route["tenant_scope_digest"],
        "route_kind": route["route_kind"],
        "query_mode": route["query_mode"],
        "disclosure": {
            "class": "query_content",
            "modality": "text",
            "material_class": "conversation.completed_content",
        },
        "destination": route["destination"],
    }
    scope_object = RelevanceQueryAuthorityScope.from_payload(scope)
    route["authority_scope_digest"] = scope_object.digest
    route["route_digest"] = relevance_query_route_digest(route)
    operation_id = identifier_uuid(950)
    deadline = 1_900_000_000_000
    payload: dict[str, Any] = {
        "schema_id": RELEVANCE_QUERY_REQUEST_SCHEMA_ID,
        "schema_version": 1,
        "operation_id": operation_id,
        "operation_seal": {},
        "caller": caller,
        "authority_scope": scope,
        "focus": {
            "authority_id": "ai.branespace.core.conversations/local",
            "conversation_brane_id": identifier_uuid(902),
            "conversation_version_brane_id": identifier_uuid(903),
            "completed_content_revision": 4,
            "completed_content_digest": digest("4"),
        },
        "query": query,
        "target_classes": [
            {
                "source_plugin_id": source_plugin_id,
                "brane_type_id": "crm.record",
                "version_brane_type_id": "crm.record.version",
                "facet_id": "crm.record.semantic_text.v1",
                "facet_declaration_digest": FACET_DIGEST,
            }
        ]
        if target_classes is None
        else target_classes,
        "max_results": maximum,
        "route": route,
        "deadline_unix_ms": deadline,
    }
    request_body = {key: value for key, value in payload.items() if key != "operation_seal"}
    payload["operation_seal"] = {
        "schema_version": 1,
        "operation_nonce": identifier_uuid(951),
        "operation_id": operation_id,
        "caller_plugin_id": caller["plugin_id"],
        "capability_name": RELEVANCE_QUERY_CAPABILITY_NAME,
        "risk_class": RiskClass.HIGH.value,
        "deadline_unix_ms": deadline,
        "request_digest": relevance_query_request_digest(request_body),
        "authority_scope_schema_id": RELEVANCE_QUERY_AUTHORITY_SCOPE_SCHEMA_ID,
        "authority_scope_digest": route["authority_scope_digest"],
        "route_digest": route["route_digest"],
    }
    return RelevanceQueryRequest.from_payload(payload)


def run_query(request: RelevanceQueryRequest, context: QueryContext) -> dict[str, object]:
    from relevance_local_vector.query import query_relevance

    payload = request.payload
    route = payload["route"]
    seal = payload["operation_seal"]
    caller = payload["caller"]
    context.operation_binding_context = SimpleNamespace(
        operation_id=payload["operation_id"],
        caller_plugin_id=caller["plugin_id"],
        purpose_id=caller["purpose_id"],
        deadline_unix_ms=payload["deadline_unix_ms"],
        request_digest=seal["request_digest"],
        route_digest=route["route_digest"],
        authority_scope_digest=route["authority_scope_digest"],
        source_plugin_id=route["source_plugin_id"],
        authority_kind=route["authority_kind"],
        authority_mode_id=route["authority_mode_id"],
        authority_id=route["authority_id"],
        authority_binding_digest=route["authority_binding_digest"],
        privacy_scope_digest=route["privacy_scope_digest"],
        tenant_scope_digest=route["tenant_scope_digest"],
        route_kind=route["route_kind"],
        query_mode=route["query_mode"],
        provider_id=route["provider_id"],
        provider_plugin_id=route["provider_plugin_id"],
        provider_runtime_artifact_digest=route["provider_runtime_artifact_digest"],
        contract_id=route["contract_id"],
        contract_digest=route["contract_digest"],
        destination_id=route["destination"]["destination_id"],
        data_egress_class=route["destination"]["egress_class"],
        corpus_id=route["corpus_id"],
        corpus_revision=route["corpus_revision"],
    )
    return query_relevance(request, context)


def ranking_from_worker(response: dict[str, object]) -> dict[str, object]:
    descriptor = response["ranking_descriptor"]
    return {
        "algorithm_id": descriptor["algorithm_id"],
        "algorithm_digest": descriptor["algorithm_digest"],
        "index_generation": descriptor["index_generation"],
        "ranking_space_id": descriptor["ranking_space_id"],
        "ranking_space_digest": descriptor["ranking_space_digest"],
        "rerank_rule_digest": descriptor["rerank_rule_digest"],
    }


def dump_database(database: ProviderDatabase) -> dict[str, object]:
    return {
        "operations": database.scalar("SELECT COUNT(*) FROM relevance_local_vector_operations"),
        "documents": database.scalar("SELECT COUNT(*) FROM relevance_local_vector_documents"),
        "generations": database.scalar("SELECT COUNT(*) FROM relevance_local_vector_generations"),
    }
