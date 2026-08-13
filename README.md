# Local Vector Memory

A first-party local semantic-memory provider for branespace. It decides what
to retain, stores propositions and vectors in its private SQLite database, and
recalls relevant Memory through kernel-mediated capability contracts.

The product philosophy and architectural north star live in `VISION.md` in the
Branespace Core repository. This repository documents only this plugin's
current behavior and development boundary.

## What it provides

Plugin identity: `ai.branespace.memory.local_vector` (`0.2.1`).

| Capability | Provider |
| --- | --- |
| `memory.observe` | `ai.branespace.memory.local_vector.observe` |
| `memory.recall` | `ai.branespace.memory.local_vector.recall` |
| `memory.revectorize` | `ai.branespace.memory.local_vector.revectorize` |

Observation asks the explicitly bound `model.infer` provider for a strict
retain-or-decline decision. Retained propositions are embedded through the
active vector generation and committed atomically. Recall embeds the admitted
input once and performs cosine retrieval only inside that exact vector space.

Revectorization builds a Job-owned shadow generation in bounded pages, catches
up concurrent observations, survives process restart, and promotes only after
complete current-revision coverage. Changing the configured embedding target
does not silently change the active vector space; the `revectorize` settings
action performs that transition. Cancellation and promotion are reconciled
through the host-owned Job fence so a committed target cannot be mislabeled as
abandoned.

## Boundaries

- The plugin imports no concrete model provider and no Core application
  service. It uses only the narrow operation context supplied by the host.
- Each Memory plugin owns its private corpus and settings. Its database is not
  canonical Core truth, a cross-plugin store, or an OS sandbox.
- Observation replay is idempotent. Declined observations retain no prompt or
  extracted content; an accepted retained replay cannot replace its vectors.
- Recall has no lexical or FTS fallback and fails closed above 4,096 current
  candidates in one scope.
- Current autonomous revectorization admission permits only the exact local,
  secretless embedding profile accepted by Core. Broader cloud-egress policy
  is separate work.
- Memory-aware agent composition and end-user CLI or HTTP flows are Core-owned
  slices; installing this provider does not establish those surfaces.
- Forgetting, physical erasure, export, and import are not implemented. No
  byte-erasure claim should be inferred from logical lifecycle behavior.

## Configure

`plugin.json` requires two explicit model selectors:

- `retention_target` for `model.infer`;
- `embedding_target` for `model.embed`.

Both selectors contain an exact provider and model identity. They are desired
state, not permission grants or fallback preferences.

## Develop

Run the smallest relevant test module while changing behavior, for example:

```bash
BRANESPACE_CORE_ROOT=/path/to/branespace \
  /path/to/branespace/.venv/bin/python -B -m unittest \
  tests.test_local_vector_memory_strategy
```

For an integrated but explicitly unpinned development check:

```bash
BRANESPACE_CORE_ROOT=/path/to/branespace \
  /path/to/branespace/.venv/bin/python -B scripts/verify_candidate.py
```

Candidate success is not release evidence.

## Qualify a release

The exhaustive release gate accepts only the exact clean Core coordinate and
artifact identities recorded in `acceptance/production-core-baseline.json`:

```bash
BRANESPACE_CORE_ROOT=/path/to/exact-clean-branespace \
  /path/to/qualified/python -B scripts/verify.py
```

Run this gate only after focused and integrated development checks pass and
the release candidate is frozen.

The annotated tag `docs-baseline-2026-08-13` preserves the superseded phase
designs and Gate-A documentation removed from the default branch after this
production milestone. Git history is the archive; those records are not current
authority.
