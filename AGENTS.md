# AGENTS.md — Simple ERP

## Scope

These instructions apply to this independent official Branespace plugin repository.
The plugin owns every ERP identity, record schema, reference, label, semantic
selector, presentation, remote schema, and application-view behavior.

## Architecture boundaries

- Core and the Web Shell must remain unaware of ERP vocabulary. Communicate only
  through public generic Branespace plugin, domain-record, presentation, view,
  connection, secret-reference, capability, and event contracts.
- In default `local` mode, Core's generic domain-record graph is canonical. Do
  not create a second local ERP database or plugin-private record truth.
- In optional `supabase` mode, the exact provisioned remote schema is singularly
  authoritative. Never mirror, synchronize, cache, queue, merge, or silently
  fall back to local records. Changing authority exposes a different dataset
  and copies or deletes nothing.
- The manifest is inert data. Its presentations contain only the admitted closed
  declarative vocabulary, never HTML, CSS, JavaScript, URLs, import paths, or
  executable expressions.
- Python runtime code implements the manifest-declared high-risk external
  record authority and relevance providers plus one general logical-record DML
  Agent tool using public `branespace.plugin_api` contracts. External adapters receive
  only the selected same-plugin connection and exact named secret for one
  operation. It receives no generic vault, SQL surface, database handle, Core
  store, event writer, provider selector, or cross-plugin capability invoker.
- Browser code stays in the exact verified opaque-origin iframe. The
  workspace retains bridge v1 and its host-presented CRUD forms. The additive
  contextual view uses `branespace.sandbox_view.bridge.v3` to read its bound
  inventory position and propose a complete revision-fenced replacement for
  trusted host review. It receives no connection, credential, action identity,
  SQL or generic transport and performs no browser networking. Preserve drafts
  on conflict; never retry or rebase an uncertain save automatically.
- The general DML tool interprets its own bounded logical-record language. It
  uses only the optional public `DomainRecordServiceV1` wrapper over the exact
  invocation-scoped host service; SQL, arbitrary capability invocation, native
  database handles and a second record store remain prohibited. Schema/read
  access and effects stay bound to the selected same-plugin authority.
  Preserve explicit scan continuations, corpus revision fences, per-operation
  reviews and uncertain-effect custody. Never retry a mutation automatically.
- Do not import another plugin or any Core-private module.
- Semantic facet declarations are authority-mode independent. Local mode uses
  the host-owned projection route. Supabase mode uses only the declared
  `authority_query` route and performs document embedding, query embedding,
  ranking, checkpointing, and canonical current/tombstone filtering inside the
  configured authority. There is no host fallback or local semantic mirror.
- Supabase semantic tables are rebuildable projections, never record truth.
  The durable work queue stores identity and checkpoint coordinates plus only
  content-free effect-custody UUIDs, timestamps, and one-way completion-receipt
  digests; record material or vectors may cross only the narrow worker RPCs and
  must not be persisted in the queue, logs, errors, or Branespace settings.
- Keep the `gte-small` document/query recipe, 384 dimensions, cosine score
  semantics, HNSW parameters, rerank rule, and their digests exact. A recipe or
  index change requires a new immutable generation rather than in-place drift.
- The authority-local readiness handler is dedicated to the same relevance
  provider and connection as query execution. It receives no focus/query text
  or vector and may return only closed corpus, checkpoint, generation, and
  immutable ranking facts.
- Query material may reach the authority's embedding model only after a fixed
  database RPC validates the complete sealed request, current corpus, and
  deadline and returns an exact content-free receipt. Recheck the deadline
  immediately before dispatch, and require the final query RPC to recompute
  the same receipt; do not persist or log preflight receipt digests.

## Persistence and effect discipline

- Remote mutations are atomic, compare-and-swap, and action-idempotent. Preserve
  `outcome_unknown` after dispatch may have occurred; never retry automatically.
  Reconciliation uses only the exact serialized read-only action-inspection RPC.
- Remote provisioning remains an explicit plugin-owned transaction under
  `supabase/migrations/`. Connection configuration never executes it, and Core
  never owns or runs it.
- Additive relevance migrations must preserve the baseline canonical tables'
  RLS posture. Derived tables remain private with RLS enabled and forced;
  service traffic reaches them only through the fixed, explicitly granted API
  functions.
- A Supabase secret API key is an elevated server credential. Keep it behind a
  Branespace secret reference, send new `sb_secret_` keys only as `apikey`, and
  never log, serialize, expose, or place it in a URL. Legacy service-role JWTs
  are transitional only.
- Supabase mode represents one trusted shared dataset/service identity, not
  per-user or per-tenant authorization. Prefer a dedicated Supabase project and
  independently rotatable secret key.
- Logical remove is a tombstone. Disable, uninstall, disconnect, or mode switch
  does not physically erase local or remote history.
- This first release is a CRUD/reference ERP demonstration. Do not claim atomic
  order posting, inventory accounting, invoice settlement, general ledger,
  tax, MRP, tenant isolation, uniqueness of business keys, reporting accuracy,
  backup, restore, or regulatory compliance.
- Raw PostgreSQL support is not present. Do not depend on an incidental Core
  environment driver, shell out to `psql`, vendor an unaudited driver, or label
  Supabase/PostgREST transport as arbitrary `postgres://` support.

## Registry and releases

- `registry/development-listing.sql` is local-D1 catalog metadata only. It must
  not claim a downloadable package, signature, source URL, or production release.
- Any changed manifest or runtime-artifact byte requires a new numeric immutable
  plugin version after publication. Do not silently replace an existing release.
- Official source licensing is `AGPL-3.0-only`; preserve exact legal files.

## Development

Use Python 3.14, stdlib `unittest`, and Ruff. Default to R&D mode and run focused
verification; never describe it as canonical release qualification.

```console
python3.14 -I -B scripts/verify.py
```
