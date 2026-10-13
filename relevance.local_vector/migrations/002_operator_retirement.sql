CREATE TABLE relevance_local_vector_retirements (
    projection_key TEXT NOT NULL,
    index_generation INTEGER NOT NULL CHECK (index_generation >= 1),
    operation_id TEXT NOT NULL UNIQUE,
    operation_digest TEXT NOT NULL,
    request_digest TEXT NOT NULL,
    response_payload TEXT NOT NULL,
    PRIMARY KEY (projection_key, index_generation)
);
