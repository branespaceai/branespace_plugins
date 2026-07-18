# Local Vector Memory

`ai.branespace.memory.local_vector` is a first-party production-shaped Memory
provider for branespace. It owns its semantic strategy and private SQLite
corpus while using only kernel-mediated capability contracts.

Current working behavior:

- `memory.observe.v1` uses the configured `model.infer` target to make a strict
  retain/decline decision, embeds retained propositions through the effective
  active generation, and commits private revisions and vectors atomically. The
  configured embedding target is desired state: it establishes the first
  generation, but later changes take effect only through revectorization.
- `memory.recall.v1` embeds the unchanged admitted input once and performs
  cosine retrieval only within one exact active vector space. It has no lexical
  or FTS fallback.
- completed observations are idempotent; declined observations retain no
  prompt or extraction content; retained replay cannot mutate accepted vectors.
- the private corpus survives runtime and process restart. Production
  acceptance reloads Core and the plugin in a fresh interpreter and recalls
  using the durable grants created before restart.
- embedding and retention targets are closed plugin settings. Multiple Memory
  plugins can coexist because each provider owns its own database and settings.
- this checkpoint deliberately fails Recall closed when a scope exceeds 4,096
  current candidate memories; a complete scalable vector index is later work.

## Current boundary

The manifest and private schema reserve `memory.revectorize.v1`, and the
settings action is declared, but its handler deliberately returns a fixed
unavailable result. Core does not yet expose the narrow durable worker context
needed to reacquire the exact source generation safely after restart. The
Memory-aware agent profile and end-user CLI/HTTP flow are also later slices;
this checkpoint must not be presented as their acceptance.

## Exact verification

The production compatibility pin is
`acceptance/adr121-core-baseline.json`. It requires one exact Core checkout that
is clean including ordinary untracked files, and verifies the canonical
manifest digest, the sealed runtime artifact revision, migration checksums, all
five contract digests, the complete Memory test suite, and fresh-process
Recall.

Run:

```bash
BRANESPACE_CORE_ROOT=/path/to/branespace \
  /path/to/branespace/.venv/bin/python -B scripts/verify.py
```

The historical `CORE_BASELINE`, `PROOF_CORE_BASELINE`, and
`MEMORY_GATE_A_TEST_ONLY_ACCEPTANCE.md` remain frozen feasibility evidence.
They are not the production compatibility pin and are not production
authority.

## Private-data lifecycle

Memory propositions, revisions, vectors, generation state, observation dedupe
state, and revectorization checkpoints live only in this plugin's private
database. The intended product lifecycle is that uninstalling the plugin
removes that private corpus. Export/import is deliberately deferred and must be
designed as a separately authorized operation before it exists.
