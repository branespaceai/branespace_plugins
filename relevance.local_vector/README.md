# Local Vector Relevance

This official provider implements ranking and rebuildable projections for
`relevance.query.v1`. Core supplies authorized source material and mediates the
selected embedding model. The selected instance database stores relational
projection state, vectors, hashed lexical terms and operation receipts through
typed, scoped interfaces. The plugin receives no SQL executor, native connection
or DDL authority and has no private SQLite schema or migrations.

This branch is an R&D integration checkpoint, not a qualified release. Source
version `0.1.9` is unchanged. Updating source files does not activate them; use
Core's ordinary plugin lifecycle after the remaining integration gates pass.

## Current supported slice

The real worker indexes canonical Core text messages. Each vector references an
exact message, content object, embedding space and generation in the selected
database. Source deletion and eligibility are enforced there. Physical upload
and generated-artifact bytes remain in their file store.

The provider's planner selects a configured exact embedding target and authors
an immutable ranking descriptor. The current query integration admits a sealed
source upper bound of at most **4,096 vectors**. Larger fresh generations are
rejected before embedding begins. Native ANN provisioning and query composition
are still in progress; the presence of an accelerator or an adapter-level native
index test does not make larger corpora available through this path.

The worker receives one captured operation and source batch. Model calls occur
outside database transactions. After a validated model response, vectors, lexical
terms, progress and the recoverable receipt commit together. Incremental seeding
copies eligible vectors from the exact Core-selected published generation without
calling the model again. Core retains checkpoint and promotion authority.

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

Core and plugin integration tests exercise the real indexing worker and HTTP
query on SQLite, PostgreSQL, MySQL and Oracle. The Oracle cases cover a related
message and revoked permission before result release; they are not whole-engine
qualification. SQL Server execution remains unverified. Record-source projections,
generated-image facets, native ANN composition and whole-instance storage cutover
remain unfinished.
There is no legacy private-database fallback.

The pure planner receives validated native index capabilities for supported
text-only message scopes in the selected store. These are inert facts, without SQL, credentials or DDL
callbacks. The current planner still constructs only the bounded exact recipe;
capability discovery does not yet enable native ANN or lift the 4,096-item limit.

## Ranking

Ranking remains provider behavior. Canonical branes, source authority and
permission decisions remain with their respective owners. The exact text recipe
combines float32 dense cosine with parent-frequency TF-IDF cosine:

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

Feedback affects priority separately from the published cosine. The lexical
cache retains only derived keys and weights, is bounded, and is reused only
after fresh authorized reads and an exact digest of the current documents.
Changed recipes require a new generation; historical descriptors are not
silently reinterpreted. Pure accelerator tests remain useful, but do not prove
that native ANN is connected to this selected-storage workflow.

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
