-- Keep bounded recovery proofs local to one generation's journal.
CREATE INDEX relevance_local_vector_operations_generation
ON relevance_local_vector_operations (projection_key, index_generation, operation_id);

CREATE INDEX relevance_local_vector_batches_operation
ON relevance_local_vector_batches (operation_id);
