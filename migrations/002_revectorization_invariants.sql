-- ADR-121 makes the Core Job id the sole action identity.  Move every legacy
-- identity through a namespace that valid runtime identifiers cannot occupy so
-- cross-colliding rows (for example a->b beside b->c) never transiently collide
-- while both sides of the deferred cycle are repaired.
CREATE TABLE memory_revectorization_identity_migration (
    old_action_id TEXT PRIMARY KEY NOT NULL,
    core_job_id TEXT NOT NULL UNIQUE,
    temporary_action_id TEXT NOT NULL UNIQUE
);

INSERT INTO memory_revectorization_identity_migration (
    old_action_id, core_job_id, temporary_action_id
)
SELECT action_id,
       core_job_id,
       ' __branespace_adr121_action__:' || core_job_id
FROM memory_revectorizations
WHERE action_id <> core_job_id;

UPDATE memory_generations
SET created_action_id = (
    SELECT identity.temporary_action_id
    FROM memory_revectorization_identity_migration AS identity
    WHERE identity.old_action_id = memory_generations.created_action_id
)
WHERE created_action_id IS NOT NULL
  AND EXISTS (
      SELECT 1
      FROM memory_revectorization_identity_migration AS identity
      WHERE identity.old_action_id = memory_generations.created_action_id
  );

UPDATE memory_revectorizations
SET action_id = (
    SELECT identity.temporary_action_id
    FROM memory_revectorization_identity_migration AS identity
    WHERE identity.old_action_id = memory_revectorizations.action_id
)
WHERE EXISTS (
    SELECT 1
    FROM memory_revectorization_identity_migration AS identity
    WHERE identity.old_action_id = memory_revectorizations.action_id
);

UPDATE memory_generations
SET created_action_id = (
    SELECT identity.core_job_id
    FROM memory_revectorization_identity_migration AS identity
    WHERE identity.temporary_action_id = memory_generations.created_action_id
)
WHERE created_action_id IS NOT NULL
  AND EXISTS (
      SELECT 1
      FROM memory_revectorization_identity_migration AS identity
      WHERE identity.temporary_action_id = memory_generations.created_action_id
  );

UPDATE memory_revectorizations
SET action_id = core_job_id
WHERE action_id IN (
    SELECT temporary_action_id
    FROM memory_revectorization_identity_migration
);

DROP TABLE memory_revectorization_identity_migration;

-- Generated foreign keys keep the new invariants closed without runtime
-- triggers.  ALTER TABLE validation of a newly added CHECK asks SQLite to run
-- an internal PRAGMA quick_check, which the host migration authorizer correctly
-- rejects.  This one-value domain provides the same fail-closed result using
-- ordinary foreign-key enforcement.
CREATE TABLE memory_revectorization_invariant_values (
    accepted INTEGER PRIMARY KEY NOT NULL CHECK (accepted = 1)
);

INSERT INTO memory_revectorization_invariant_values (accepted) VALUES (1);

-- Force migration-time validation.  SQLite does not retroactively validate
-- existing rows merely because ALTER TABLE adds a deferred generated foreign
-- key, so an immediate guard is required before the durable columns are added.
CREATE TABLE memory_revectorization_cursor_migration_guard (
    accepted INTEGER NOT NULL
        REFERENCES memory_revectorization_invariant_values (accepted)
);

INSERT INTO memory_revectorization_cursor_migration_guard (accepted)
SELECT 0
FROM memory_revectorizations AS revectorization
WHERE NOT (
    (
        typeof(revectorization.checkpoint_mutation_sequence) = 'integer'
        AND revectorization.checkpoint_mutation_sequence = 0
        AND revectorization.last_memory_id IS NULL
    )
    OR
    (
        typeof(revectorization.checkpoint_mutation_sequence) = 'integer'
        AND revectorization.checkpoint_mutation_sequence > 0
        AND typeof(revectorization.last_memory_id) = 'text'
        AND length(revectorization.last_memory_id) > 0
        AND EXISTS (
            SELECT 1
            FROM memory_revisions AS revision
            WHERE revision.mutation_sequence =
                      revectorization.checkpoint_mutation_sequence
              AND revision.memory_scope_id = revectorization.memory_scope_id
              AND revision.memory_id = revectorization.last_memory_id
        )
    )
);

DROP TABLE memory_revectorization_cursor_migration_guard;

ALTER TABLE memory_revectorizations
ADD COLUMN job_identity_guard INTEGER
GENERATED ALWAYS AS (
    CASE WHEN action_id = core_job_id THEN 1 ELSE 0 END
) VIRTUAL
REFERENCES memory_revectorization_invariant_values (accepted)
DEFERRABLE INITIALLY DEFERRED;

-- A sequence-only nonzero legacy checkpoint cannot prove which member of a
-- multi-memory mutation was committed.  The immediate guard above rejects that
-- ambiguity atomically; the generated guard below preserves the invariant.

ALTER TABLE memory_revisions
ADD COLUMN revectorization_cursor_key TEXT
GENERATED ALWAYS AS (
    CAST(mutation_sequence AS TEXT)
    || ':' || CAST(length(memory_scope_id) AS TEXT)
    || ':' || memory_scope_id
    || ':' || CAST(length(memory_id) AS TEXT)
    || ':' || memory_id
) VIRTUAL;

CREATE UNIQUE INDEX memory_revisions_revectorization_cursor
ON memory_revisions (revectorization_cursor_key);

ALTER TABLE memory_revectorizations
ADD COLUMN checkpoint_cursor_guard INTEGER
GENERATED ALWAYS AS (
    CASE
        WHEN checkpoint_mutation_sequence = 0 AND last_memory_id IS NULL THEN 1
        WHEN checkpoint_mutation_sequence > 0
             AND typeof(last_memory_id) = 'text'
             AND length(last_memory_id) > 0 THEN 1
        ELSE 0
    END
) VIRTUAL
REFERENCES memory_revectorization_invariant_values (accepted)
DEFERRABLE INITIALLY DEFERRED;

ALTER TABLE memory_revectorizations
ADD COLUMN checkpoint_cursor_key TEXT
GENERATED ALWAYS AS (
    CASE
        WHEN checkpoint_mutation_sequence = 0 THEN NULL
        ELSE CAST(checkpoint_mutation_sequence AS TEXT)
             || ':' || CAST(length(memory_scope_id) AS TEXT)
             || ':' || memory_scope_id
             || ':' || CAST(length(last_memory_id) AS TEXT)
             || ':' || last_memory_id
    END
) VIRTUAL
REFERENCES memory_revisions (revectorization_cursor_key)
DEFERRABLE INITIALLY DEFERRED;
