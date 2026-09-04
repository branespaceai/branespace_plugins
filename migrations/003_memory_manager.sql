-- Private logical lifecycle and idempotency state for the bounded Memory
-- manager.  Existing memories remain active because activity is represented by
-- the absence of a tombstone; no legacy corpus rewrite is required.
CREATE TABLE memory_item_forget_actions (
    action_id TEXT PRIMARY KEY NOT NULL CHECK (
        typeof(action_id) = 'text'
        AND length(action_id) >= 1
        AND length(action_id) <= 255
    ),
    memory_scope_id TEXT NOT NULL CHECK (
        typeof(memory_scope_id) = 'text'
        AND length(memory_scope_id) >= 1
        AND length(memory_scope_id) <= 255
    ),
    memory_id TEXT NOT NULL CHECK (
        typeof(memory_id) = 'text'
        AND length(memory_id) >= 1
        AND length(memory_id) <= 255
    ),
    expected_revision INTEGER NOT NULL CHECK (expected_revision >= 1),
    outcome TEXT NOT NULL CHECK (
        outcome IN (
            'forgotten',
            'already_forgotten',
            'not_found',
            'revision_conflict'
        )
    )
);

CREATE TABLE memory_item_tombstones (
    memory_scope_id TEXT NOT NULL,
    memory_id TEXT NOT NULL,
    forgotten_revision INTEGER NOT NULL CHECK (forgotten_revision >= 1),
    forget_action_id TEXT NOT NULL UNIQUE,
    PRIMARY KEY (memory_scope_id, memory_id),
    FOREIGN KEY (memory_scope_id, memory_id, forgotten_revision)
        REFERENCES memory_revisions (memory_scope_id, memory_id, revision),
    FOREIGN KEY (forget_action_id)
        REFERENCES memory_item_forget_actions (action_id)
);

-- Supports deterministic newest-first keyset traversal.  The current-revision
-- join and tombstone anti-join remain exact private lifecycle checks.
CREATE INDEX memory_revisions_manager_order
ON memory_revisions (
    mutation_sequence DESC,
    memory_id DESC,
    memory_scope_id,
    revision
);
