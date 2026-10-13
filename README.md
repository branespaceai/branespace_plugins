# Local Vector Relevance

This official Branespace provider owns a rebuildable, authority-affine local
vector projection for `relevance.query.v1`. Canonical branes stay with their
source plugins. This release advertises only the implemented Core-local
canonical-feed route. Core supplies sealed maintenance batches, mediates the
selected `model.embed.v1` or `model.embed.multimodal.v1` provider, and invokes this
plugin through its private database. It does not advertise a plugin-local feed until Core has a bounded
end-to-end reader for that authority class.

Source version `0.1.9` reads a complete small projection in one bounded snapshot
when its verified generation chain, document rows, tombstones and byte sizes fit.
That snapshot validates every generation identity, including empty generations.
Larger projections retain ordered paging and final bounded identity rereads;
larger receipt histories also retain exact bounded validation. Ranking, authority
and compaction policy are unchanged.

Repeated queries reuse the derived lexical index only after fresh authorized
projection reads and an exact digest of current documents. The cache retains
keys and lexical weights, not document claims, vectors or authority handles. It
has four-entry and aggregate input-size limits; cache eviction changes no result.
Updating source files does not activate this version. Install and activate it
through Core's ordinary plugin lifecycle to use these bytes.

The durable SQLite projection stores exact brane-version/facet coordinates,
source lineage, evidence coordinates, generation state, and normalized float32
vectors and bounded hashed lexical counts. It stores no duplicate plaintext
source or image bytes; feature hashes are derived data, not encryption. A building
generation is updated idempotently and becomes provider-ready atomically. A successor is
explicitly seeded by atomically recording the exact Core-selected
provider-ready base coordinate, then storing only its own overlays and
tombstones. The bounded copy-on-write chain is resolved oldest-to-newest, so a
replacement or tombstone masks every inherited version without copying a
large base inside one transaction. Completed receipts can be recovered after a
lost response without reconstructing source payload. Content-free recovery
records a durable `not_committed` proof and abandons an existing building
generation only when the current operation never crossed model dispatch and all
prior operations have exact validated completed receipts. The proof checks the
operation, batch, generation and ranking identities inside one bounded private
transaction with generation-scoped operation and operation-scoped batch indexes;
missing, corrupt or over-budget evidence never authorizes an abort.
This also closes the pre-reservation crash window: if the exact operation and target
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
boundary. Recovery returns `outcome_unknown` / `effect_unresolved` whenever the current
operation crossed that boundary without a settled receipt, or an earlier
operation has an unproven effect. The generation stays building and frozen; late chunks,
completion, finalization, and newer-generation retirement fail closed, so no
automatic successor can duplicate model egress or cost after restart. Core can
request explicit operator-approved retirement of the unfinished generation,
preserving its uncertain outcome before a separately authorized rebuild. Resume
in place is not supported.

When the current operation has not dispatched and every earlier dispatch has a
validated completed receipt, recovery may atomically win the provider-private
abort CAS. It inserts an absent operation's terminal record or changes its exact
`reserved` record to `aborted`, and changes `building` to `abandoned`,
so late work fails closed and a later authorized generation may build. That new
generation may repeat already-confirmed embedding work, but never an operation
whose effect remains uncertain. The proof admits at most 128 earlier operations;
a larger or damaged journal remains unresolved and requires operator recovery.
The first valid request for a strictly newer generation may likewise retire a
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
exact reranker. Text scores now use the versioned hybrid recipe:

- Unicode NFKD/case folding, accent folding, a small fixed English function-word
  and greeting stoplist, word unigrams and adjacent word bigrams. At most 2,048
  features per facet are retained by count then feature digest; each digest is
  the first 96 bits of SHA-256 with a unigram/bigram prefix.
- Term frequency is `1 + ln(count)`. IDF is `1 + ln((1 + N) / (1 + df))`, where
  `N` and `df` count distinct presentable parent versions in the selected indexed
  target classes, not duplicate facets. Unseen terms use `df = 0`. Bigrams have
  twice the coordinate weight before L2 normalization.
- The lexical query includes the whole text and overlapping 2/8/32-word windows
  with strides 1/4/16, at most 4,096 distinct nonempty passages per message.
  This permits an exact field such as “San Francisco” to match inside a longer
  question. Every retained focus message is read; lexical maxima are accumulated
  a message at a time, rather than retaining an unbounded passage list.
- The score is actual cosine over concatenated unit blocks: lexical coordinates
  weighted by `sqrt(0.7)` and embedding coordinates by `sqrt(0.3)`. With both
  lexical blocks present this is `0.7 * lexical_cosine + 0.3 * dense_cosine`.
  A missing lexical block is normalized through its remaining dense block;
  such a greeting has a maximum score of `sqrt(0.3)` against informative text,
  below the default 0.64 cutoff. Images retain their exact dense comparison.
- Whole-conversation lexical and dense maxima are selected independently from
  the complete focus. The reported context anchor is the exact dense winner,
  with ascending reference-key tie breaking. Stopword-only dense anchors carry
  no topic weight when informative focus exists. All focus members, including
  those greetings, remain excluded from related-message candidates.

This provider owns the weights and language choices; Core owns neither. The
recipe changes the ranking/score identities and requires a fresh immutable
projection generation. Old dense-only indexes are not silently reinterpreted.
It does not change model preprocessing, scheduler behavior or indexing speed.
Text-only spaces retain their compatible stored message-vector path. Multimodal
spaces embed focus text in the declared aligned space. Multiple facets of one
parent produce one conversation result.

The neutral pool is the union of up to 512 eligible HNSW nominations per focus
message plus up to 512 eligible lexical nominations (all candidates for the
exact-scan profile). Literal postings can rescue a match missed by ANN. Contextual feedback changes
priority by `direction * strength * population_sigma / 2`, with strengths 1/2/3.
Sigma comes from the complete neutral pool before feedback and pagination.
Eligible positively assessed targets can re-enter ranking without changing that
sigma. Zero variance uses assessment direction and strength to break score ties.
Raw cosine remains separate from priority. Feedback facts are supplied by Core's
scoped invocation context; the provider owns only their interpretation.

The process-local HNSW cache is rebuilt from provider SQLite after restart.
Compatible successor generations copy the index and update changed vectors;
ready snapshots remain immutable. Storage generations periodically materialize
inherited documents and tombstones in bounded, indexed transactions before
committing the seed receipt. This retains source revisions and vector bytes,
preserves public base provenance, and prevents an ever-growing ancestry chain
without embedding again. Partial model-free copies can be abandoned by the
existing recovery protocol. Cold database reads use bounded keyset pages. Document pages and mutation
chunks admit eight rows so maximal lexical payloads stay inside host byte limits.
The process cache also binds the admitted provider-database facade, preventing
identical generation coordinates in separate homes from sharing lexical material.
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
artifact, binding, and host-proven vector-space coordinates without scanning the corpus.
Version 0.1.6 accepts Core-proven retained vector provenance independently of
the current embedding execution artifact. The exact historical vector-space
descriptor remains unchanged; Core must prove compatibility and provide current
authority. A changed ranking recipe is reported distinctly from unavailable
proof, so Core can choose the existing rebuild path.

For a compatible source or relevance-provider release change, a new current-route
Job may supply an exact old-base handoff. The provider validates its historical
authority, runtime and partition coordinates, source identities, vector payload
and ranking recipe, then copies winning vectors, hashed lexical material and
tombstones into the current partition in bounded transactions without model
calls. Only the completed seed transaction commits the materialized-state flag
and receipt. Queries use the new generation after ordinary finalization and Core
promotion; they cannot follow old-route ancestry. Interrupted copies remain
unqueryable and use the existing content-free recovery path. This does not
activate the release or revive an old grant or uncertain operation.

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

## Optional image indexing

Version 0.1.2 accepts the provider-declared multimodal embedding contract when
its selected model advertises both `text:text` and `text:raster_image` retrieval.
Provider names and inference/vision capabilities are not evidence of image
embedding support. Text-only models continue indexing text without reading or
sending image bytes.

Core Conversations 0.2.4 declares generated-image facets for the canonical
turn's four output-artifact slots. The host verifies each static raster's
artifact/version relations, content digest, format and dimensions, then sends
its original bounded bytes through the exact multimodal model grant. Matches
lead back to the producing message. Animated images, corrupt media, and failed
or uncertain model calls remain explicit failures; they do not become a
successful text fallback. Uploaded attachments and image regions are outside
this slice.

Select an embedding provider that implements `model.embed.multimodal.v1` and
publishes its exact aligned vector-space metadata. No multimodal provider is
bundled by this change. Authorize the separately displayed **Text and generated
images** model scope, then the indexing scope. Existing text grants do not
authorize image egress. Changing the model or material declaration builds a new
projection generation; old vectors are never relabeled.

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

The runtime uses Python's module-and-subpackage layout: the cohesive `store`
package separates generation metadata, operation journals, and bounded record
storage. Its `__init__.py` contains the generation implementation; consumers
import the journal and record owners directly. The manifest includes every
storage module in both runtime artifact declarations.
