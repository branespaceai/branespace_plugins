# Local Vector Relevance

This official Branespace provider owns a rebuildable, authority-affine local
vector projection for `relevance.query.v1`. Canonical branes stay with their
source plugins. This release advertises only the implemented Core-local
canonical-feed route. Core supplies sealed maintenance batches, mediates the
selected `model.embed.v1` provider, and invokes this plugin through its private
database. It does not advertise a plugin-local feed until Core has a bounded
end-to-end reader for that authority class.

The durable SQLite projection stores exact brane-version/facet coordinates,
source lineage, evidence coordinates, generation state, and normalized float32
vectors. It deliberately stores no source text. A building generation is
updated idempotently and becomes provider-ready atomically. A successor is
explicitly seeded by atomically recording the exact Core-selected
provider-ready base coordinate, then storing only its own overlays and
tombstones. The bounded copy-on-write chain is resolved oldest-to-newest, so a
replacement or tombstone masks every inherited version without copying a
large base inside one transaction. Completed receipts can be recovered after a
lost response without reconstructing source payload. Content-free recovery
records a durable `not_committed` proof and abandons an existing building
generation only when the whole generation is proven model-effect-free. This
also closes the pre-reservation crash window: if the exact operation and target
generation are both absent, recovery stores a detached, request-bound terminal
proof without fabricating vector-space or generation state. Recovery reads no
model binding, vector space, canonical source, ancestor content, or embedding
callback. Core alone chooses which exact ready generation is queryable, so an
earlier generation remains available across the provider-receipt/Core-
promotion gap.

An apply batch is staged in bounded homogeneous mutation chunks through fresh
provider transactions. Only the final completion transaction advances the
watermark and stores the recoverable receipt. A crash between chunks leaves an
unqueryable building overlay. Immediately before a non-empty embedding call,
the provider durably marks that the call may have crossed the model-effect
boundary. Recovery returns `outcome_unknown` / `effect_unresolved` whenever any
operation in the still-building generation crossed that boundary, including an
earlier completed batch. The generation stays building and frozen; late chunks,
completion, finalization, and newer-generation retirement fail closed, so no
automatic successor can duplicate model egress or cost after restart. Resume
in place and explicit operator resolution are not implemented in this release.

When the entire building generation is model-effect-free, recovery may instead
atomically win the provider-private abort CAS. That changes the exact operation
from `reserved` to `aborted` and its generation from `building` to `abandoned`,
so late work fails closed and a later authorized generation may build. The
first valid request for a strictly newer generation may likewise retire a
lower building generation in the same source/provider custody, including after
route or scope drift, only when it has no reserved, unresolved, or unfinished
operation and every embedding dispatch has an exact completed receipt.
Completed-only history does not block that newer authorized rebuild. Ready
generations are never retired by either path.

Maintenance keeps canonical feed custody and indexed object identity separate:
`source_authority_id` identifies the host-owned change feed, while
`target_authority_id` identifies the source plugin's branes. They are sealed,
stored, and validated independently.

Provider-private storage is partitioned by a canonical projection key over the
provider id, target authority, source plugin, corpus, privacy scope, and tenant
scope. Generation ordinals may begin above one for a newly selected projection
key because Core allocates them monotonically across route, runtime, and scope
changes for the stable source/provider custody. Stored authority-binding and
provider-runtime artifact digests are separate query-time integrity fences.
This permits CRM- and ERP-shaped sources to share the Core
`kernel.domain_records` corpus id without generation, vector, tombstone, or
HNSW-cache collisions. An unsettled model effect quarantines the whole stable
source custody across projection-key drift.

The provider's pure planner describes one immutable ranking descriptor, which
Core validates and seals for each target generation. The exact-scan profile is
selected only with a bounded source-count proof of at most 4,096 eligible
vectors. From 4,097 through 1,000,000, the provider selects the HNSW profile
using the pinned `usearch==2.26.2` accelerator. Its process-local index only
nominates a bounded candidate set. Final scores and order always come from the
exact float32 reranker. Multi-message query
embeddings use Core's sealed equal-weight float64 centroid and unit-L2
normalization identity, which is part of the ranking-space digest. The HNSW
cache is expendable and is rebuilt from SQLite on its first query after restart.
Steady-state cache hits do not rescan or decode the full SQLite vector set.
Cold rebuilds and exact scans use bounded keyset pages, each through a fresh
provider-database transaction, rather than assuming the host facade can return
an entire corpus at once. Chain depth and total scanned rows are explicitly
bounded and fail closed when exceeded.
Registration fails visibly before publishing the provider if the pinned
accelerator is missing or incompatible; runtime queries never fall back to an
unbounded Python scan.

Projection maintenance is intentionally not advertised as a plugin-callable
capability. The runtime registers one dedicated host-projection worker facet
belonging to the same sealed relevance provider artifact.

Ranking construction is likewise an app-private, content-free provider facet.
Its three synchronous phases select the configured exact `model.embed` target,
describe the immutable exact-scan or HNSW-plus-exact-rerank recipe, and later
revalidate that promoted recipe against current settings and exact provider,
artifact, binding, and vector-space coordinates without scanning the corpus.
The only required setting is:

```json
{
  "embedding_target": {
    "provider_id": "<model.embed provider id>",
    "model_id": "<model id>"
  }
}
```

Fresh construction deterministically chooses exact scan for a sealed source
upper bound of at most 4,096 items and HNSW for 4,097 through 1,000,000.
Larger inputs fail closed.

## Focused development checks

From this repository, with the Branespace Core checkout importable:

```console
/path/to/branespace/.venv/bin/python -m pip install -e .
/path/to/branespace/.venv/bin/python -I -B scripts/verify.py \
  --core-root /path/to/branespace
```

The editable install is a development convenience that installs this plugin's
exact pinned NumPy and USearch runtime dependencies into the same interpreter
that hosts Core. Production packaging must provide those dependencies before
plugin activation; activation deliberately fails if either dependency is
missing or has a different version.

The verifier binds imports to the explicit Core checkout, requires the exact
focused test count, and runs Ruff check and format gates without a cache. It is
development tooling, so it is deliberately excluded from both runtime artifact
sets in `plugin.json`.

These are R&D checks, not installed-artifact or release qualification.
This provider has not been released or migration-frozen; migration `001` is
still the disposable R&D schema. Retesting after a schema change therefore
requires a fresh home/provider database rather than reusing a database whose
stored migration checksum came from an earlier draft.
