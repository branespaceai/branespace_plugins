CREATE TABLE relevance_local_vector_generations (
    projection_key TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    corpus_id TEXT NOT NULL,
    index_generation INTEGER NOT NULL CHECK (index_generation >= 1),
    source_authority_id TEXT NOT NULL,
    target_authority_id TEXT NOT NULL,
    source_plugin_id TEXT NOT NULL,
    privacy_scope_digest TEXT NOT NULL,
    tenant_scope_digest TEXT NOT NULL,
    authority_binding_digest TEXT NOT NULL,
    provider_runtime_artifact_digest TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('building', 'ready', 'abandoned')
    ),
    target_corpus_revision INTEGER NOT NULL CHECK (target_corpus_revision >= 0),
    indexed_through_revision INTEGER NOT NULL DEFAULT 0 CHECK (
        indexed_through_revision >= 0
        AND indexed_through_revision <= target_corpus_revision
    ),
    maintenance_route_digest TEXT NOT NULL,
    target_generation_digest TEXT NOT NULL,
    projection_space_digest TEXT NOT NULL,
    base_generation_payload TEXT,
    base_generation_digest TEXT,
    ranking_descriptor_payload TEXT NOT NULL,
    vector_space_digest TEXT NOT NULL,
    vector_space_payload TEXT NOT NULL,
    dimensions INTEGER NOT NULL CHECK (dimensions >= 1 AND dimensions <= 8192),
    algorithm_id TEXT NOT NULL,
    algorithm_digest TEXT NOT NULL,
    index_kind_id TEXT NOT NULL,
    index_kind_digest TEXT NOT NULL,
    ranking_space_id TEXT NOT NULL,
    ranking_space_digest TEXT NOT NULL,
    metric TEXT NOT NULL CHECK (metric = 'cosine'),
    normalization TEXT NOT NULL CHECK (normalization = 'unit_l2'),
    exact_rerank_id TEXT NOT NULL,
    exact_rerank_version INTEGER NOT NULL CHECK (exact_rerank_version >= 1),
    rerank_rule_digest TEXT NOT NULL,
    created_operation_id TEXT NOT NULL,
    inherited_state_materialized INTEGER NOT NULL DEFAULT 0 CHECK (
        inherited_state_materialized IN (0, 1)
    ),
    CHECK (
        (base_generation_payload IS NULL) = (base_generation_digest IS NULL)
    ),
    PRIMARY KEY (projection_key, index_generation),
    UNIQUE (
        provider_id,
        target_authority_id,
        source_plugin_id,
        corpus_id,
        privacy_scope_digest,
        tenant_scope_digest,
        index_generation
    ),
    UNIQUE (projection_key, index_generation, corpus_id)
);

CREATE UNIQUE INDEX relevance_local_vector_one_building_generation
ON relevance_local_vector_generations (projection_key)
WHERE state = 'building';

CREATE UNIQUE INDEX relevance_local_vector_one_building_source_custody
ON relevance_local_vector_generations (
    provider_id,
    source_authority_id,
    source_plugin_id,
    corpus_id
)
WHERE state = 'building';

CREATE TABLE relevance_local_vector_operations (
    operation_id TEXT PRIMARY KEY NOT NULL,
    operation_digest TEXT NOT NULL,
    request_digest TEXT,
    operation_kind TEXT NOT NULL CHECK (
        operation_kind IN ('seed', 'apply', 'finalize')
    ),
    batch_digest TEXT,
    projection_key TEXT NOT NULL,
    index_generation INTEGER NOT NULL,
    embedding_was_dispatched INTEGER NOT NULL DEFAULT 0 CHECK (
        embedding_was_dispatched IN (0, 1)
    ),
    state TEXT NOT NULL CHECK (
        state IN (
            'reserved',
            'embedding_dispatched',
            'completed',
            'aborted',
            'effect_unresolved'
        )
    ),
    response_payload TEXT,
    CHECK (
        (state IN ('reserved', 'embedding_dispatched') AND response_payload IS NULL)
        OR (
            state IN ('completed', 'aborted', 'effect_unresolved')
            AND response_payload IS NOT NULL
        )
    ),
    CHECK (
        (state IN ('reserved', 'embedding_dispatched', 'completed') AND request_digest IS NOT NULL)
        OR state IN ('aborted', 'effect_unresolved')
    ),
    CHECK (state != 'reserved' OR embedding_was_dispatched = 0),
    CHECK (state != 'embedding_dispatched' OR embedding_was_dispatched = 1),
    CHECK (state != 'aborted' OR embedding_was_dispatched = 0),
    CHECK ((operation_kind = 'apply') = (batch_digest IS NOT NULL)),
    FOREIGN KEY (projection_key, index_generation)
        REFERENCES relevance_local_vector_generations (projection_key, index_generation)
);

CREATE TABLE relevance_local_vector_batches (
    batch_digest TEXT PRIMARY KEY NOT NULL,
    request_digest TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    projection_key TEXT NOT NULL,
    index_generation INTEGER NOT NULL,
    indexed_through_revision INTEGER NOT NULL CHECK (indexed_through_revision >= 0),
    response_payload TEXT NOT NULL,
    FOREIGN KEY (operation_id)
        REFERENCES relevance_local_vector_operations (operation_id),
    FOREIGN KEY (projection_key, index_generation)
        REFERENCES relevance_local_vector_generations (projection_key, index_generation),
    UNIQUE (projection_key, index_generation, batch_digest)
);

-- A recovery request may arrive after Core durably opened an operation but the
-- provider failed before its generation/operation reservation committed.  This
-- content-free proof prevents execute replay without fabricating vector-space
-- or generation state that the revoked recovery context cannot disclose.
CREATE TABLE relevance_local_vector_detached_recovery_outcomes (
    operation_id TEXT PRIMARY KEY NOT NULL,
    operation_digest TEXT NOT NULL,
    recovery_request_digest TEXT NOT NULL,
    operation_kind TEXT NOT NULL CHECK (
        operation_kind IN ('seed', 'apply', 'finalize')
    ),
    batch_digest TEXT,
    projection_key TEXT NOT NULL,
    index_generation INTEGER NOT NULL CHECK (index_generation >= 1),
    response_payload TEXT NOT NULL,
    CHECK ((operation_kind = 'apply') = (batch_digest IS NOT NULL)),
    UNIQUE (projection_key, index_generation)
);

CREATE TABLE relevance_local_vector_documents (
    projection_key TEXT NOT NULL,
    corpus_id TEXT NOT NULL,
    index_generation INTEGER NOT NULL,
    target_authority_id TEXT NOT NULL,
    target_brane_type_id TEXT NOT NULL,
    target_brane_id TEXT NOT NULL,
    target_version_brane_type_id TEXT NOT NULL,
    target_version_brane_id TEXT NOT NULL,
    facet_source_plugin_id TEXT NOT NULL,
    facet_id TEXT NOT NULL,
    facet_declaration_digest TEXT NOT NULL,
    source_corpus_revision INTEGER NOT NULL CHECK (source_corpus_revision >= 0),
    claim_payload TEXT NOT NULL,
    evidence_digest TEXT NOT NULL,
    dimensions INTEGER NOT NULL CHECK (dimensions >= 1 AND dimensions <= 8192),
    vector_data BLOB NOT NULL CHECK (
        typeof(vector_data) = 'blob' AND length(vector_data) = dimensions * 4
    ),
    PRIMARY KEY (
        projection_key,
        index_generation,
        target_authority_id,
        target_brane_type_id,
        target_brane_id,
        target_version_brane_type_id,
        target_version_brane_id,
        facet_source_plugin_id,
        facet_id,
        facet_declaration_digest
    ),
    FOREIGN KEY (projection_key, index_generation, corpus_id)
        REFERENCES relevance_local_vector_generations (
            projection_key,
            index_generation,
            corpus_id
        )
);

CREATE INDEX relevance_local_vector_documents_stable_facet
ON relevance_local_vector_documents (
    projection_key,
    index_generation,
    target_authority_id,
    target_brane_type_id,
    target_brane_id,
    facet_source_plugin_id,
    facet_id,
    facet_declaration_digest,
    source_corpus_revision
);

CREATE TABLE relevance_local_vector_tombstones (
    projection_key TEXT NOT NULL,
    corpus_id TEXT NOT NULL,
    index_generation INTEGER NOT NULL,
    target_authority_id TEXT NOT NULL,
    target_brane_type_id TEXT NOT NULL,
    target_brane_id TEXT NOT NULL,
    facet_source_plugin_id TEXT NOT NULL,
    facet_id TEXT NOT NULL,
    facet_declaration_digest TEXT NOT NULL,
    tombstoned_at_revision INTEGER NOT NULL CHECK (tombstoned_at_revision >= 0),
    PRIMARY KEY (
        projection_key,
        index_generation,
        target_authority_id,
        target_brane_type_id,
        target_brane_id,
        facet_source_plugin_id,
        facet_id,
        facet_declaration_digest
    ),
    FOREIGN KEY (projection_key, index_generation, corpus_id)
        REFERENCES relevance_local_vector_generations (
            projection_key,
            index_generation,
            corpus_id
        )
);
