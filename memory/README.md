# Local Vector Memory

A first-party local semantic-memory provider for branespace. It decides what
to retain and recalls relevant Memory through kernel-mediated capability
contracts. Its logically private corpus is being moved into the instance's
selected database; this branch is an incomplete R&D checkpoint.

The product philosophy and architectural north star live in `VISION.md` in the
Branespace Core repository. This repository documents only this plugin's
current behavior and development boundary.

## Selected-database R&D status

The approved single-database correction is in progress. The staged
[`selected_corpus.py`](memory_runtime/selected_corpus.py) path uses Core's scoped
`branespace.plugin_api.memory.corpus_v1` interface for retention, receipts, active
generation reads and recall. It issues no SQL and retains plugin-owned extraction,
model-space validation and cosine ranking. Five focused workflow cases pass with
real SQLite, PostgreSQL, Oracle and MySQL databases and synthetic model callbacks.

`runtime.py` now registers the selected-store observation, recall and generation
handlers. Mounted-runtime checks cover ordinary and profile permissions on SQLite,
including the actual structured-retention handler with host-mediated test models.
The actual first-party manifest now declares no private migrations. Installation,
activation, retention, remount/recall and forgetting pass on SQLite, PostgreSQL,
Oracle and MySQL without ever creating a private database. The complete manifest
and runtime are copied unchanged; model providers are deterministic test fixtures.
First-generation establishment obeys the host's existing rule of one generation
confirmation per callback.

The manager now uses Core's scoped `management_v1` interface too. Listing,
search filtering and exact-revision forgetting pass through the actual handler
without its old private database. The plugin chooses the forget outcome; the
selected adapter enforces matching receipts, tombstone references and atomicity.
Rebuild interlocks defer forgetting without a final receipt, and promotion
readiness still permits completed receipt replay and decline.

Revectorization now uses the scoped `rebuild_v1` interface for shadow generations,
checkpoints and promotion as well. The actual handler completes the host Job
workflow on SQLite, PostgreSQL, Oracle and MySQL. SQLite checks cover restart,
lost acknowledgements, cancellation and premature-promotion rejection. Model
calls remain outside storage callbacks; committed batches are not embedded again
on restart. SQL and database lifecycle routines remain behind the selected adapter.

Current-version Memory snapshot/archive replacement also passes focused checks
on those four engines, preserving unfinished rebuilds, vectors and tombstones.
The unused private-SQL runtime, its three migrations and obsolete SQL-based
test fixtures have been removed. Plugin tests now exercise the typed corpus,
manager and rebuild interfaces; Core integration checks supply the actual
selected database, lifecycle and permission boundaries.
Oracle native Memory preparation and recall now pass a focused actual-plugin
workflow. After the first successful embedding response, the plugin requests its
exact generation through the host context before entering the retention callback.
The selected adapter prepares the model-sized native table/index; the existing
transaction publishes the generation, Memory data and receipt together. Remount,
native recall and subsequent retention require no new schema operation. Revoked
permission and interrupted preparation cannot publish an incomplete generation.
The plugin never receives operator credentials or a DDL callback.

PostgreSQL native Memory preparation and recall now also pass focused checks on
PostgreSQL 17 with preinstalled pgvector 0.8.7, using float32 cosine HNSW for
1–2,000 dimensions. Both existing normalization values (`none` and `unit_l2`) are
preserved without rewriting the vectors. The actual plugin's first retention,
remount/recall and model-changing rebuild pass through the selected adapter.
A completed index can be reconciled after a lost acknowledgement without another
embedding or build; an unresolved absent index keeps the old generation active.
The plugin admits the host's HNSW nomination profile and retains its exact cosine
ranking, deduplication and result bounds. It receives no database credentials or
DDL authority. Oracle's existing IVF workflow still passes.

Native ANN on the remaining engines, scalable index training, managed/native
restore and retirement, SQL Server execution/recovery and the full packaged
installation/recovery workflow still require work before dev activation.
Failed selected-store access never falls back to private SQLite. This is not an
old-home migration or release-qualified functionality. No dev instance was changed.
See Core's `docs/design/storage/memory-corpus-storage-rd.md` for the exact test
commands, captured-scope facade checks and remaining boundaries.

## What it provides

The Saved memories table shows 25 entries per page, supports text search and asks
for confirmation before forgetting an exact revision. Observe keeps explicit
lasting details and checks a batch of proposed facts against active facts in its
own scope. It keeps the first wording for recognized equivalents. Different
subjects, conflicting details and forgotten revisions have separate treatment.
Older stored text participates without rebuilding vectors. The table groups identical
entries in the same scope on the current page. Expand a group to review individual copies.

Run the grid interaction test from this plugin directory with the Web Shell's existing
test dependencies available to Node, for example
`NODE_PATH=../../branespace/shell/web/node_modules node --test tests/manager.test.cjs`.

Plugin identity: `ai.branespace.memory.local_vector` (`0.2.5`).

| Capability | Provider |
| --- | --- |
| `memory.observe` | `ai.branespace.memory.local_vector.observe` |
| `memory.recall` | `ai.branespace.memory.local_vector.recall` |
| `memory.revectorize` | `ai.branespace.memory.local_vector.revectorize` |
| `memory.items.query` | `ai.branespace.memory.local_vector.items_query` |
| `memory.item.forget` | `ai.branespace.memory.local_vector.item_forget` |

Observation requires the explicitly bound `model.infer.structured.v1` package
and supplies a static, closed retention schema through the host's structured
callback. Only a complete, host-validated result can become a retain-or-decline
decision. The plugin also checks proposition uniqueness, size and decision
consistency. Incomplete, refused or invalid results fail without a plain-text
fallback or automatic retry. Older loaded releases keep their original exact
contract until explicit lifecycle replacement.

Retained propositions are embedded through the active vector generation and
committed atomically. Recall embeds the admitted input once and performs cosine
retrieval only inside that exact vector space.

Revectorization builds a Job-owned shadow generation in bounded pages, catches
up concurrent observations, survives process restart, and promotes only after
complete current-revision coverage. Changing the configured embedding target
does not silently change the active vector space; the `revectorize` settings
action performs that transition. Cancellation and promotion are reconciled
through the host-owned Job fence so a committed target cannot be mislabeled as
abandoned.

The manager query returns a bounded, newest-first view of current active
propositions from this provider's private corpus. Manager revisions and retained
sequences use the v1 JSON-safe positive-integer range. Forgetting one item at its
exact expected current revision uses a canonical lowercase UUID action identity,
adds a durable private tombstone, excludes that item from query, recall, and
future revectorization, and preserves an idempotency record for the action. It
does not physically erase the private history or prevent a later distinct
observation from being learned as a new memory.

## Saved-memory manager

With a Core/Shell supporting ADR-153 bridge v2, activate this source release and
open **Settings → Modules → Local Vector Memory → Saved memories**. Authorize
the exact view release to inspect or search retained propositions. The manager's
JavaScript and CSS belong to this plugin; the Shell supplies the sandbox,
current-release checks and trusted forget confirmation. Closing the view does
not retry uncertain effects. The host's **Retry / reconcile** action reuses the
original private action identity within the same session and exact release.

This is paired R&D source work: older installed releases do not contain the view.
Normal release publication and activation must update both sides before this
manager is available; source changes do not update an already active release.

## Boundaries

- The plugin imports no concrete model provider and no Core application
  service. It uses only the narrow operation context supplied by the host.
- Each Memory plugin owns its logically private corpus and settings in the
  instance's selected database. Physical co-location does not make that corpus
  Core-canonical truth or grant cross-plugin access.
- Observation replay is idempotent. Declined observations retain no prompt or
  extracted content; an accepted retained replay cannot replace its vectors.
- Recall has no lexical or FTS fallback. The declared exact recipe fails closed
  above 4,096 current candidates in one scope. An admitted native recipe uses at
  most 32 scoped candidates before plugin-owned cosine reranking; an unavailable
  native index cannot silently switch to the scan recipe.
- Current autonomous revectorization admission permits only the exact local,
  secretless embedding profile accepted by Core. Broader cloud-egress policy
  is separate work.
- Memory-aware agent composition and end-user CLI or HTTP flows are Core-owned
  slices; installing this provider does not establish those surfaces.
- Logical forgetting is exact-item deactivation, not physical or forensic
  erasure. Editing, export, import, and byte-erasure are not implemented.

## Configure

`plugin.json` requires two explicit model selectors:

- `retention_target` for `model.infer`;
- `embedding_target` for `model.embed`.

Both selectors contain an exact provider and model identity. They are desired
state, not permission grants or fallback preferences.

## Develop

The current inventory has 67 plugin contract/strategy/verifier tests and four
source integration tests. The source tests invoke eight existing Core scenarios
with this plugin's runtime and disposable SQLite storage. Those scenarios cover
the full manifest for activation/retention/recall/forgetting, and the actual
rebuild handler with a synthetic capability fixture for Job recovery. They do
not prove a fresh-process installed-artifact workflow or native ANN.
Exact commands and evidence limits are in Core's
`docs/design/storage/memory-corpus-storage-rd.md`.

Run the smallest relevant test module while changing behavior, for example:

```bash
PYTHONPATH=/path/to/branespace:/path/to/branespace_plugins/memory:/path/to/branespace_plugins/memory/tests \
  /path/to/branespace/.venv/bin/python -B -m unittest \
  test_local_vector_memory_strategy
```

For the focused selected-database integration check:

```bash
PYTHONPATH=/path/to/branespace:/path/to/branespace_plugins/memory:/path/to/branespace_plugins/memory/tests \
  /path/to/branespace/.venv/bin/python -B -m unittest \
  test_local_vector_memory_core_acceptance
```

The candidate verifier accepts the plugin subdirectory in the monorepo and
registered Git worktrees. Run it with Python from an explicit verification
virtual environment containing Core's development dependencies and Ruff:

```bash
BRANESPACE_CORE_ROOT=/path/to/branespace \
  /path/to/verification-venv/bin/python -I -B scripts/verify_candidate.py
```

It records the containing Git commit and plugin subdirectory, checks the whole
repository's tracked contents before and after the run, and keeps the 71-test
source inventory separate from the 67-test installed inventory. Linked worktrees
must have exact reciprocal Git registration; object substitutes and path aliases
remain rejected. The source checks are R&D regression evidence and cannot
substitute for installed-artifact qualification. The installed gate still needs
to be exercised with the final noneditable Core artifact during qualification.

## Qualify a release

The canonical repository-owned gate runs against a fresh noneditable Core
artifact installed under the selected interpreter:

```bash
/path/to/qualified-installed-core/bin/python -I -B \
  scripts/verify.py --installed-core
```

Installed mode requires Python `-I -B`, rejects Core source-path environment,
and internally derives the canonical `purelib/branespace` package root. The
selected import spec, package origin, and every loaded `branespace` module must
resolve there without symlink or path aliases. It runs the exact 67-test
artifact-compatible inventory with no skips or expected failures, checks the
production Python files with the repository's Ruff policy, and performs Git
identity/currentness checks through a canonical system executable and closed
environment. Tests and Ruff run with fixed phase timeouts, a private temporary
root, and process-group cleanup. The four tests that require private Core test
support remain in the 71-test source/candidate inventory; the release profile
separately exercises installed end-to-end Memory behavior.

A standalone success is repository conformance evidence, not production
classification. Production classification requires the Core release wrapper to
run this verifier against the exact compatibility-lock coordinate and installed
artifact, retain its artifact receipt, and complete the wrapper's 7,200-second
outer gate.

The Core compatibility lock owns the exact Core/Memory commit tuple. The
repository does not select a new Core coordinate during R&D, and the existing
`acceptance/production-core-baseline.json` is prior evidence from the retired
source-pinned gate; the new verifier does not read it as a currentness selector.
Run the canonical gate only after focused and integrated development checks
pass and the release candidate is committed and clean, including ignored
material.

The annotated tag `docs-baseline-2026-08-13` preserves the superseded phase
designs and Gate-A documentation removed from the default branch after this
production milestone. Git history is the archive; those records are not current
authority.
