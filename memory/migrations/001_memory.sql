CREATE TABLE memory_observations (
    observation_id TEXT PRIMARY KEY NOT NULL,
    memory_scope_id TEXT NOT NULL,
    operation_binding_digest TEXT NOT NULL,
    causal_exclusion_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('reserved', 'completed')),
    disposition TEXT CHECK (disposition IN ('retained', 'declined')),
    generation_pin TEXT,
    proposition_count INTEGER NOT NULL CHECK (proposition_count >= 0 AND proposition_count <= 8),
    CHECK (
        (status = 'reserved' AND disposition IS NULL AND generation_pin IS NULL AND proposition_count = 0)
        OR
        (status = 'completed' AND disposition = 'declined' AND generation_pin IS NULL AND proposition_count = 0)
        OR
        (status = 'completed' AND disposition = 'retained' AND generation_pin IS NOT NULL AND proposition_count > 0)
    ),
    UNIQUE (memory_scope_id, observation_id),
    UNIQUE (memory_scope_id, observation_id, generation_pin),
    UNIQUE (memory_scope_id, observation_id, causal_exclusion_id),
    FOREIGN KEY (memory_scope_id, generation_pin)
        REFERENCES memory_generations (memory_scope_id, generation_pin)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE memory_generations (
    generation_pin TEXT PRIMARY KEY NOT NULL,
    memory_scope_id TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('building', 'active', 'superseded', 'abandoned')
    ),
    embedding_provider_id TEXT NOT NULL,
    embedding_provider_plugin_id TEXT NOT NULL,
    embedding_provider_artifact_digest TEXT NOT NULL,
    embedding_model_id TEXT NOT NULL,
    embedding_revision_kind TEXT NOT NULL CHECK (embedding_revision_kind IN ('immutable', 'provider_managed')),
    embedding_revision_id TEXT NOT NULL,
    vector_space_schema_id TEXT NOT NULL CHECK (vector_space_schema_id = 'model.embed.vector_space.v1'),
    vector_space_digest TEXT NOT NULL,
    dimensions INTEGER NOT NULL CHECK (dimensions > 0 AND dimensions <= 8192),
    query_preprocessing_id TEXT NOT NULL,
    document_preprocessing_id TEXT NOT NULL,
    encoding TEXT NOT NULL CHECK (encoding = 'base64-f32le'),
    normalization TEXT NOT NULL CHECK (normalization IN ('none', 'unit_l2')),
    distance_metric TEXT NOT NULL CHECK (distance_metric = 'cosine'),
    desired_settings_revision TEXT NOT NULL,
    created_observation_id TEXT,
    created_action_id TEXT,
    UNIQUE (memory_scope_id, generation_pin),
    UNIQUE (
        memory_scope_id,
        generation_pin,
        vector_space_digest,
        dimensions
    ),
    UNIQUE (memory_scope_id, generation_pin, desired_settings_revision),
    CHECK (
        (created_observation_id IS NOT NULL AND created_action_id IS NULL)
        OR
        (created_observation_id IS NULL AND created_action_id IS NOT NULL)
    ),
    FOREIGN KEY (memory_scope_id, created_observation_id, generation_pin)
        REFERENCES memory_observations (
            memory_scope_id, observation_id, generation_pin
        ) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (memory_scope_id, created_action_id, generation_pin)
        REFERENCES memory_revectorizations (
            memory_scope_id, action_id, target_generation_pin
        )
        DEFERRABLE INITIALLY DEFERRED
);

CREATE UNIQUE INDEX memory_generations_one_active_per_scope
ON memory_generations (memory_scope_id)
WHERE state = 'active';

CREATE UNIQUE INDEX memory_generations_one_building_per_scope
ON memory_generations (memory_scope_id)
WHERE state = 'building';

CREATE TABLE memories (
    memory_id TEXT PRIMARY KEY NOT NULL,
    memory_scope_id TEXT NOT NULL,
    current_revision INTEGER NOT NULL CHECK (current_revision >= 1),
    UNIQUE (memory_scope_id, memory_id),
    FOREIGN KEY (memory_scope_id, memory_id, current_revision)
        REFERENCES memory_revisions (memory_scope_id, memory_id, revision)
        DEFERRABLE INITIALLY DEFERRED
);

CREATE TABLE memory_revisions (
    memory_scope_id TEXT NOT NULL,
    memory_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision >= 1),
    created_observation_id TEXT NOT NULL,
    proposition_ordinal INTEGER NOT NULL CHECK (proposition_ordinal >= 0 AND proposition_ordinal < 8),
    causal_exclusion_id TEXT NOT NULL,
    proposition_text TEXT NOT NULL CHECK (
        typeof(proposition_text) = 'text'
        AND length(proposition_text) >= 1
        AND length(proposition_text) <= 8192
    ),
    mutation_sequence INTEGER NOT NULL,
    PRIMARY KEY (memory_scope_id, memory_id, revision),
    UNIQUE (created_observation_id, proposition_ordinal),
    FOREIGN KEY (memory_scope_id, memory_id)
        REFERENCES memories (memory_scope_id, memory_id),
    FOREIGN KEY (
        memory_scope_id, created_observation_id, causal_exclusion_id
    ) REFERENCES memory_observations (
        memory_scope_id, observation_id, causal_exclusion_id
    ),
    FOREIGN KEY (mutation_sequence, memory_scope_id, created_observation_id)
        REFERENCES memory_mutations (
            mutation_sequence, memory_scope_id, observation_id
        )
);

CREATE INDEX memory_revisions_scope_order
ON memory_revisions (memory_scope_id, mutation_sequence, memory_id, revision);

CREATE TABLE memory_vectors (
    memory_scope_id TEXT NOT NULL,
    generation_pin TEXT NOT NULL,
    memory_id TEXT NOT NULL,
    memory_revision INTEGER NOT NULL CHECK (memory_revision >= 1),
    vector_space_digest TEXT NOT NULL,
    dimensions INTEGER NOT NULL CHECK (dimensions > 0 AND dimensions <= 8192),
    vector_data BLOB NOT NULL,
    PRIMARY KEY (memory_scope_id, generation_pin, memory_id, memory_revision),
    CHECK (typeof(vector_data) = 'blob' AND length(vector_data) = dimensions * 4),
    FOREIGN KEY (
        memory_scope_id, generation_pin, vector_space_digest, dimensions
    ) REFERENCES memory_generations (
        memory_scope_id, generation_pin, vector_space_digest, dimensions
    ),
    FOREIGN KEY (memory_scope_id, memory_id, memory_revision)
        REFERENCES memory_revisions (memory_scope_id, memory_id, revision)
);

CREATE TABLE memory_mutations (
    mutation_sequence INTEGER PRIMARY KEY AUTOINCREMENT,
    memory_scope_id TEXT NOT NULL,
    observation_id TEXT NOT NULL UNIQUE,
    mutation_kind TEXT NOT NULL CHECK (mutation_kind = 'observation_retained'),
    generation_pin TEXT NOT NULL,
    UNIQUE (mutation_sequence, memory_scope_id),
    UNIQUE (mutation_sequence, memory_scope_id, observation_id),
    FOREIGN KEY (memory_scope_id, observation_id, generation_pin)
        REFERENCES memory_observations (
            memory_scope_id, observation_id, generation_pin
        ) DEFERRABLE INITIALLY DEFERRED,
    FOREIGN KEY (memory_scope_id, generation_pin)
        REFERENCES memory_generations (memory_scope_id, generation_pin)
);

CREATE INDEX memory_mutations_scope_sequence
ON memory_mutations (memory_scope_id, mutation_sequence);

CREATE TABLE memory_revectorizations (
    action_id TEXT PRIMARY KEY NOT NULL,
    core_job_id TEXT NOT NULL UNIQUE,
    memory_scope_id TEXT NOT NULL,
    source_generation_pin TEXT NOT NULL,
    target_generation_pin TEXT NOT NULL UNIQUE,
    desired_settings_revision TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('requested', 'building', 'ready', 'promoted', 'failed', 'abandoned')
    ),
    source_high_water INTEGER NOT NULL CHECK (source_high_water >= 0),
    checkpoint_mutation_sequence INTEGER NOT NULL DEFAULT 0
        CHECK (checkpoint_mutation_sequence >= 0),
    last_memory_id TEXT,
    promotion_high_water INTEGER CHECK (promotion_high_water >= 0),
    CHECK (source_generation_pin <> target_generation_pin),
    CHECK (
        (state = 'promoted' AND promotion_high_water IS NOT NULL)
        OR (state <> 'promoted' AND promotion_high_water IS NULL)
    ),
    CHECK (
        promotion_high_water IS NULL
        OR (
            promotion_high_water >= source_high_water
            AND checkpoint_mutation_sequence = promotion_high_water
        )
    ),
    FOREIGN KEY (memory_scope_id, source_generation_pin)
        REFERENCES memory_generations (memory_scope_id, generation_pin),
    FOREIGN KEY (
        memory_scope_id, target_generation_pin, desired_settings_revision
    ) REFERENCES memory_generations (
        memory_scope_id, generation_pin, desired_settings_revision
    )
        DEFERRABLE INITIALLY DEFERRED,
    UNIQUE (memory_scope_id, action_id),
    UNIQUE (memory_scope_id, action_id, target_generation_pin)
);

CREATE UNIQUE INDEX memory_revectorizations_one_live_build_per_scope
ON memory_revectorizations (memory_scope_id)
WHERE state IN ('requested', 'building', 'ready');
