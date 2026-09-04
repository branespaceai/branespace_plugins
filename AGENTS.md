# AGENTS.md — Simple CRM

## Scope

These instructions apply to this independent official plugin repository. The
plugin owns all CRM vocabulary, record schemas, references, labels, semantic
fields, and declarative CRUD presentations.

## Boundaries

- In local mode, CRM state is private local Branespace state. Core owns the canonical
  atomic brane, object, relation, event, and projection transaction; this
  plugin must not create a competing local CRM database.
- In the optional `supabase` mode, the exact provisioned CRM Supabase schema is
  singularly authoritative. Do not mirror, synchronize, cache, queue, or fall
  back to local record truth. Changing modes exposes another dataset and copies
  nothing.
- The manifest is inert data. Presentation declarations may contain only the
  admitted closed declarative vocabulary; do not add HTML, CSS, JavaScript,
  URLs, import paths, or executable expressions.
- The Python runtime is exactly the high-risk external-authority and relevance
  providers, strict stdlib HTTPS transport, and Supabase adapters declared by
  the manifest. They must use only the public Branespace plugin API, the
  selected same-plugin connection, and its exact `secret_key` requirement.
  They receive no generic connection selector, SQL surface, Core store, event
  writer, or cross-plugin capability invoker.
- Semantic facet declarations are authority-mode independent. Local mode uses
  the host-owned projection route. Supabase mode uses only the declared
  `authority_query` route and performs document embedding, query embedding,
  ranking, checkpointing, and canonical current/tombstone filtering inside the
  configured authority. There is no host fallback or local semantic mirror.
- Supabase semantic tables are rebuildable projections, never record truth.
  The durable work queue stores record identity and checkpoint coordinates plus
  content-free effect-custody evidence (operation identity, timestamps, and a
  completion receipt digest) only. Record material and vectors may cross only
  the narrow worker lease and settlement RPCs and must not be persisted in the
  queue, logs, errors, or Branespace settings.
- Query content may reach the embedding model only after the authority has
  exactly validated the complete closed operation seal, request, route, scope,
  current corpus, and deadline and returned a content-free receipt. The Edge
  function must compare every receipt coordinate, recheck the deadline
  immediately before model dispatch, and pass the same receipt to a final RPC
  that recomputes it before ranking. Query receipts and their digests must not
  be persisted or logged.
- Keep the `gte-small` document/query recipe, dimensions, cosine score
  semantics, HNSW parameters, rerank rule, and their digests exact. A recipe or
  index change requires a new immutable generation rather than in-place drift.
- The authority-local readiness handler is dedicated to the same relevance
  provider and connection as query execution. It receives no focus/query text
  or vector and may return only closed corpus, checkpoint, generation, and
  immutable ranking facts.
- The browser runtime remains the declared verified JS/CSS pair in the ADR-153
  opaque-origin iframe. It never receives the Supabase URL or secret and must
  never perform direct browser networking.
- Browser code must use only `branespace.sandbox_view.bridge.v1`. It receives
  no raw transport or bearer, performs no direct fetch, and asks the trusted
  host to present create/update/delete forms rather than sending mutations.
- Do not import another plugin or a Core-private module. Add a public plugin API
  import only when an Accepted Core contract explicitly requires it.
- Remote writes are atomic, compare-and-swap, and action-idempotent. Preserve
  `outcome_unknown` after a request may have been dispatched; never retry a
  mutation automatically. Reconciliation uses only the exact read-only action
  inspection RPC serialized with that action.
- `supabase/migrations/` provisions the plugin-owned remote schema explicitly.
  It is not a Core or plugin-private SQLite migration, is never run merely by
  configuring a connection, and must stay idempotent and declaration-fenced.
- Additive relevance migrations must preserve the baseline canonical tables'
  RLS posture. Derived tables remain private with RLS enabled and forced;
  service traffic reaches them only through the fixed, explicitly granted API
  functions.
- New Supabase `sb_secret_` keys are sent only as `apikey`. A legacy JWT is
  accepted transitionally only when it carries `service_role`; do not log,
  serialize, inspect, or expose either credential.
- Deletion is a logical tombstone in the selected authority's canonical
  lifecycle history, not a promise that append-only historical evidence is
  physically erased.
- `registry/development-listing.sql` is local-D1 browsing metadata only. It
  must not claim a remote source, downloadable package, Registry acquisition,
  signature, immutable release, or production publication. Core installation
  remains an explicit source-root lifecycle operation.

## Development

Use Python 3.14, stdlib `unittest`, and Ruff. During R&D, run the focused tests
and the source verifier; do not describe that evidence as release
qualification. Do not commit or publish a candidate without explicit approval.

Focused source verification:

```console
python3.14 -I -B scripts/verify.py
```
