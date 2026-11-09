# Local Vector Relevance

This official provider implements ranking and rebuildable projections for
`relevance.query.v1`. Core supplies authorized source material and mediates the
selected embedding model. The selected instance database stores relational
projection state, vectors, hashed lexical terms and operation receipts through
typed, scoped interfaces. The plugin receives no SQL executor, native connection
or DDL authority and has no private SQLite schema or migrations.

This branch is an R&D integration checkpoint, not a qualified release. Source
version `0.1.10` shares Core's canonical worker-request digest encoding, including
multiline text, and rejects inconsistent retained receipt coverage or watermarks
before they can supply recovery proof. Updating source files does not activate
them; use Core's ordinary plugin lifecycle after the remaining integration gates pass.
This source version requires Core's current `projection_storage_v1` SDK, including
the shared `projection_request_digest` helper.

## Current supported slice

The real worker indexes canonical Core text messages and declared text facets of
Core-local records. Each vector references its exact message or record version,
content object, facet where applicable, embedding space and generation in the
selected database. Source replacement, deletion and eligibility are enforced there.
Physical upload and generated-artifact bytes remain in their file store.

Record queries reconstruct the declared source relationship from the exact active
facet declarations. Current ownership is checked before vectors reach the provider;
result release still checks current source and permission state. Multiple facets
retain separate vectors, while ordinary ranking returns one result per record.
Record reads use the bounded exact profile; native record ANN is unfinished.

The provider's planner selects a configured exact embedding target and authors
an immutable ranking descriptor. A supported personal Oracle or PostgreSQL deployment
with its admitted operator port automatically prepares native vector storage and
an IVF or HNSW index, respectively, for the exact model space. The ordinary Conversations source keeps
its text and generated-image declarations; this text-only model profile indexes
text and does not admit image vectors.

The query integration still admits a sealed source-item upper bound of at most
**4,096**. The source may conservatively count multiple declared facets per
message, so this is not a promise of 4,096 messages. Larger fresh generations are
rejected before embedding begins. Native queries read only hashed lexical counts
and identities on a cold cache; vectors are fetched for native candidates,
lexically nominated candidates, conversation focus and explicit feedback targets.
The lexical cache uses a fresh selected-history/generation/source-revision/count
key. Unchanged queries skip the lexical corpus read too. Global document frequencies
and norms still use every eligible indexed message, not only nominated candidates.
Cold lexical construction remains bounded and this checkpoint does not establish
large-corpus query performance.

The worker receives one captured operation and source batch. Model calls occur
outside database transactions. After a validated model response, vectors, lexical
terms, progress and the recoverable receipt commit together. Incremental seeding
records logical inheritance in one transaction, without copying vector rows or
calling the model again. It inherits eligible vectors from the exact Core-selected
published generation. Core retains checkpoint and promotion authority.

An uncertain operation remains uncertain. A lost response can recover its exact
committed receipt; recovery cannot read source material, resolve model bindings
or dispatch a model. Content-free proof may abandon work only under the admitted
no-effect rules. Operator retirement and other recovery paths have not all been
reconnected to selected storage and are not claimed available here.

Queries receive a revocable, read-only view of one promoted generation. Exact
history, source, grant and generation checks surround bounded reads; model calls
cannot run inside a snapshot. A connection may be reused within one invocation,
but permission decisions are not retained across transactions. Revocation fences
result release and does not promise cancellation of a native driver call.

Core and plugin integration tests exercise the real message and record indexing
worker and HTTP query on SQLite, PostgreSQL, MySQL and Oracle. Oracle now also has disposable
native-flow checks covering automatic layout/index preparation, native HTTP
retrieval, lost DDL acknowledgement reconciliation, incremental vector reuse,
queries against the published generation while a replacement is pending, and
refusal when its native index is missing. PostgreSQL now has real plugin/HTTP
checks for automatic HNSW preparation and retrieval, lost index acknowledgement
reconciliation without repeating embedding, and pre-dispatch rejection of an
incompatible model. These use a deterministic test model and do not qualify the
whole engine. The PostgreSQL R&D profile is version 17 with preinstalled pgvector
0.8.7 in an owner-controlled schema and supports 1–2,000 float32 dimensions.
It preserves full precision; larger native widths are not silently converted. SQL Server execution remains unverified.
Generated-image facets, native record indexing, other native database profiles
and whole-instance storage cutover remain unfinished. The older private-SQLite
test harness still needs broader conversion to the selected-storage interfaces.
Dispatch checkpoint and receipt recovery tests now use the typed selected-storage
port with an in-memory transactional fixture; this does not exercise Oracle.
The broad legacy suite is not claimed passing. There is no legacy private-database
fallback.

The pure planner receives validated native index capabilities for supported text
message scopes in the selected store. These are inert facts, without SQL,
credentials or DDL callbacks. A sealed zero eligible-item bound selects the existing
bounded exact recipe. Positive bounds with an admitted IVF or HNSW capability select the distinct
`relevance.local_vector.hybrid_native_ivf.v1` or
`relevance.local_vector.hybrid_native_hnsw.v1` recipe and captures the adapter's
exact index identity. Fresh maintenance construction recounts eligible items;
a changed recipe gets a new generation under the existing currentness and recovery fences.
Stores without a native profile use the declared bounded exact recipe.
A known native profile incompatible with the selected model is
rejected before embedding; it cannot silently switch algorithms. A captured native recipe requires the same capability on revalidation;
it cannot silently become an exact scan. Core invokes the trusted adapter before
model dispatch and before generation finalization. The plugin never performs DDL.

## Ranking

Ranking remains provider behavior. Canonical branes, source authority and
permission decisions remain with their respective owners. Both text recipes rerank
original float32 vectors with parent-frequency TF-IDF cosine:

- Text uses Unicode NFKD/case and accent folding, a fixed English stoplist,
  word unigrams and adjacent bigrams. At most 2,048 hashed features are retained
  per facet. Hashing is not encryption or a confidentiality guarantee.
- Term frequency is `1 + ln(count)`. IDF is `1 + ln((1 + N) / (1 + df))` over
  distinct presentable parent versions. Bigrams receive twice the coordinate
  weight before normalization.
- Lexical queries use the whole text and overlapping 2/8/32-word windows,
  bounded to 4,096 distinct nonempty passages per message.
- With both lexical blocks present, the unit-block score is
  `0.7 * lexical_cosine + 0.3 * dense_cosine`. Missing lexical blocks are
  normalized through the remaining dense block; they are not treated as a
  lexical match.
- Whole-conversation lexical and dense maxima are selected independently.
  The context anchor is the exact dense winner, with deterministic reference-key
  tie breaking. Focus members are excluded from related-message candidates.

Feedback affects priority separately from the published cosine. The exact-profile
lexical cache retains derived keys and weights after fresh document reads. The
native-profile cache retains bounded immutable identities, hashed counts and
derived lexical weights, with no source bodies, dense vectors or authorization
answers. Every hit requires a fresh authorized snapshot; archive/restore changes
its revision even when the eligible count returns to the same value. Claims are
reconstructed from that snapshot, and candidate hydration rechecks the revision.
The native cache is limited to four entries and aggregate input budgets of 4,096
documents, 262,144 terms and 8 MiB of identity/token bytes. Those are input budgets,
not a measurement of Python heap usage.
Changed recipes require a new generation; historical descriptors are not
silently reinterpreted. Native IVF nominates dense candidates through the scoped
selected-storage interface, then hydrates their original float32 vectors in
batches of at most 32. Independently nominated lexical candidates join them for
the same hybrid rerank. Corpus-wide lexical statistics remain corpus-wide; a
missing native index neither triggers DDL during a query nor switches backends.

## Configuration and development

The required setting is:

```json
{
  "embedding_target": {
    "provider_id": "<model.embed provider id>",
    "model_id": "<model id>"
  }
}
```

Use Python 3.14 and the exact NumPy/USearch dependencies declared in
`pyproject.toml`. Registration still rejects a missing or incompatible pinned
runtime. Maintenance and planning are private runtime facets, not general
plugin-callable capabilities.

From this plugin directory, with an isolated Core checkout on `PYTHONPATH`,
focused pure checks can run as follows:

```sh
PYTHONPATH="/path/to/core:$PWD:$PWD/tests" \
  /path/to/core/.venv/bin/python -B -m unittest \
  test_planner test_hybrid_relevance test_conversation_ranking \
  test_accelerator test_accelerator_generations -v
```

The real-interface scenarios live in Core's
`tests.integration.relevance.runtime.test_selected_worker` and
`test_selected_retrieval`. Select this checkout through
`BRANESPACE_RELEVANCE_PLUGIN_ROOT=/path/to/branespace_plugins` when running them.
Older tests and the full `scripts/verify.py` gate still contain private-SQL
fixtures and need porting. The focused results do not claim that full gate passes
or qualify a release.
