# AGENTS.md — Local vector relevance provider

## Scope

These instructions apply to this repository. The plugin is a provider-private,
host-local projection and ranking implementation for `relevance.query.v1`.

## Boundaries

- Canonical branes and events remain owned by their source authority. This
  plugin stores only rebuildable projection metadata, embedding vectors and
  bounded hashed lexical counts. Hashing is not a confidentiality guarantee.
- Keep canonical feed custody (`source_authority_id`) distinct from the
  indexed brane authority (`target_authority_id`) at every boundary.
- Under the owner-approved ADR-175/161 storage correction, maintenance consumes
  only host-sealed batches and typed operation-scoped selected-database views.
  All relational projection state belongs to the selected instance database.
  The plugin receives no SQL executor, native database handle or DDL authority.
  Query reads use the same typed selected-database boundary. Do not reintroduce
  private SQL or plugin migrations as a fallback. Keep ranking and recovery-proof
  behavior in this plugin.
- Model calls flow only through the invocation context supplied by Core. Never
  import or call a concrete embedding provider.
- Exact float32 dense cosine and parent-frequency TF-IDF cosine form the
  declared, versioned hybrid unit-block space. Optional ANN and lexical postings
  only nominate candidates; deterministic exact reranking authors final order.
  Keep feedback priority separate from published cosine and never reuse an old
  generation after a ranking recipe change.
- Require the pinned ANN runtime at registration. If it is missing or
  incompatible, fail before advertising the provider. Never silently run an
  unbounded scan.
- Runtime failures and logs must not expose source text, vectors, credentials,
  or connection interiors.
- Uncertain maintenance recovery is content-free. A completed operation returns
  its exact receipt. Recovery abort is permitted only when the current operation
  never crossed model dispatch, every earlier dispatch has an exact validated
  completed receipt, and no other unfinished operation remains. The proof and
  current-operation tombstone share the provider transaction that abandons the
  building generation; missing/corrupt/over-budget evidence authorizes no abort.
  A new authorized generation may repeat already confirmed embedding work.
  Once recovery records `effect_unresolved`, no automatic successor, late write, or model redispatch
  is permitted. A separate newer exact grant may retire a lower building
  generation only when every dispatched embedding operation has an exact
  completed receipt and no reserved, unresolved, or unfinished operation
  remains.
- Explicit operator retirement under ADR-161 is separate from ordinary recovery.
  Use only the host-captured `abandon_generation` selected-storage view, preserve
  the prior operation outcome, and return the exact receipt only after retained
  retirement. A lost reply permits read-only receipt lookup; absent proof does
  not authorize another write, a model call, or a fabricated generation.
- Recovery must not resolve or read a model/vector-space binding. When no
  generation or operation reservation exists, persist a detached exact
  no-effect proof; never fabricate generation/vector facts for recovery.
- Partition provider storage and caches by the exact projection key
  `(provider, target authority, source plugin, corpus, privacy, tenant)`. Keep
  source-wide unsettled-effect quarantine across projection-key drift, and
  validate stored authority-binding and runtime-artifact digests before query
  embedding.
- Keep maintenance-worker registration private to the relevance provider
  runtime facet. Do not publish it as a general plugin-callable capability.

## Development

Use Python 3.14, stdlib `unittest`, SQLite, and Ruff. In R&D mode run focused
tests; do not describe them as release qualification.
