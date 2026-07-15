# Branespace Default Memory Plugin — Phase 1 Design And Feasibility

Status: **historical, non-authoritative predecessor; superseded by Phase 2; production activation prohibited**
Revision date: 2026-07-13
Historical transition date: 2026-07-15
Core baseline: `1cefb0336fa8230c3db4797ce60f8494a8f3f823`
Superseded by: `PHASE_2_MEDIATED_BOUNDARIES_DESIGN.md` at Core baseline
`70afaa51b1c61060aae5be770c3adf88325ee661`
Decision owner: pending Core boundary review
ADR allocation: none
Implementation authority: none

This document preserves Phase 1's evidence and conclusions against its original
Core baseline. It is not current boundary guidance and none of its body claims
are repinned; Phase 2 is the current design record.

## 1. Executive Decision

The production **NO-GO remains**.

The former empty-result `memory.context_candidates` preview is reclassified as
a **test-only contract proof**. It may prove schema validation, test-owned
explicit provider selection, bounded empty responses, scoped-permission
record/store/digest conformance, and operation-context invalidation. It does
not prove meaningful memory,
materialization, indexing, privacy, provenance, forgetting, deletion, runtime
trust, private-storage isolation, or a production consumer. It must not be
activated as a production capability.

The smallest useful target is now a materialization-first, local-first slice
with no bound external role:

1. a user explicitly asks Branespace to remember bounded literal text;
2. a trusted host operation durably materializes an immutable memory item as
   branes, an exact content object, scope relations, and provenance;
3. a separately admitted projection path updates one selected provider's
   private FTS/ranking index after canonical commit;
4. an explicitly bound provider returns an ordered list of canonical memory
   brane references for a user-requested preview;
5. the host revalidates canonical scope, privacy, item lifecycle, content, and
   provenance, then reveals a bounded preview in provider order; and
6. explicit forget or delete-request commands suppress the item immediately;
   any later claim of completed deletion remains blocked pending reviewed
   governed-purge semantics.

This slice is useful because it can create, find, inspect, forget, and request
deletion of real memories. It is still a design target, not an authorized
implementation.

The smallest provider-neutral runtime boundary is `memory.retrieve.v1`. It
accepts a bounded query, one exact scope, and a result limit, then returns only
ordered canonical memory brane ids. Projection readiness is admitted and
verified by the separate projection-delivery path before retrieval dispatch.
The boundary returns no candidate ids, content, snippets, scores, taxonomy,
confidence, usage, decay, contradiction state, sensitivity claim, readiness
state, checkpoint, or provider-internal derivation data. Retrieval and ranking
remain entirely plugin-owned; array order is the rank and the host never sorts
useful results by an opaque id.

Current recommendation:

- **GO** for this revised design record, repository initialization, inert
  vocabulary and contract fixtures after naming review, pure plugin-local FTS
  experiments, and test-only contract proofs.
- **NO-GO** for production materialization, projection delivery, retrieval,
  reveal, forgetting, or deletion until the mediated boundaries and deletion
  semantics in this record are reviewed and accepted.
- **NO-GO** for prompt or model use. A future consumer must establish exact
  pre-egress lineage and use separately bound `model.infer` authority.

This revision changes no Core file, allocates no ADR, requests no Core change,
and does not activate or implement a capability.

## 2. Review Disposition

The prior G1–G6 specifications are withdrawn as implementation authority. This
revision applies the Core review as follows.

| Review direction | Revised disposition |
| --- | --- |
| Empty preview is not a product slice | Reclassified as a test-only contract proof |
| Materialize meaningful memory first | Canonical memory brane, exact object relation, scope, and provenance precede indexing |
| Retrieval boundary must be provider-neutral | Provider returns ordered canonical memory refs only |
| Remove speculative assertion metadata | Taxonomy, confidence, usage, decay, contradiction, and internal derivation are absent |
| Keep strategy plugin-owned | FTS schema, tokenizer, matching, ranking, tie-breaking, and rebuild logic are private |
| Do not sort by candidate id | There is no candidate id; response array order is meaningful |
| Reuse scoped permissions | Existing record, store, service, and scoped-authority JSON digest are reused unchanged |
| Use generic runtime trust | Memory defines no trust pin or trust store |
| Remove speculative replay token | No nonce or one-shot authorization exists in Phase 1 |
| Be honest about locality | Same-process execution and private file ownership are not sandboxing |
| Remove G4–G6 schemas | Exact source, lineage, and lifecycle/purge schemas are removed; stop-lines remain |
| Separate privacy from lifecycle | Global scope policy and per-memory item lifecycle are independent, conjunctive gates |
| Cover a useful lifecycle | Explicit create, materialize, index, retrieve, preview, forget, and delete-request are one target |
| Do not modify Core | No Core write, ADR request, or implementation proposal is made |

## 3. Evidence And Governing Decisions

The analysis uses Core read-only at exactly:

```text
1cefb0336fa8230c3db4797ce60f8494a8f3f823
Harden local Ollama transport and secret classification
```

The governing set includes Core's `AGENTS.md`,
`BRANESPACE_PROJECT_BLUEPRINT.md`, `README.md`, the ADR register, ADR-002,
ADR-004, ADR-064, ADR-065, ADR-088, ADR-095, ADR-097, ADR-103, ADR-105,
ADR-116, ADR-117, and ADR-118. Supporting decisions used for concrete checks
include ADR-007, ADR-010, ADR-012, ADR-013, ADR-016, ADR-023, ADR-028,
ADR-034, ADR-071, ADR-079, and ADR-115.

### 3.1 Governing consequences

1. **Canonical history is append-only.** Under ADR-002, durable events and
   graph facts are canonical. An FTS row, vector, score, snippet, or rank is a
   derived projection.
2. **Composition is mediated.** ADR-004 prohibits direct plugin imports,
   cross-plugin table access, hidden service locators, registry discovery,
   ambient participation, retained host context, and a generic invoker exposed
   to plugin code.
3. **Vocabulary is inert.** ADR-064 declarations name semantics; they do not
   grant authority, storage access, routing, selection, or execution.
4. **Materiality has layers.** ADR-065 separates stable semantic identity,
   durable artifact version, exact content object, contextual role, and
   derived search state.
5. **Conversation substrate is not memory policy.** ADR-088 supplies durable
   conversation/message graph facts; ADR-095 forbids ambient memory injection
   and leaves concrete context composition to explicitly bound plugins.
6. **Multiplicity must be concrete.** ADR-097 permits multiple strategies only
   through explicit binding or a contract-defined ordered composition.
7. **Actor is not semantic authorship.** ADR-103 prevents the creation event's
   actor field from being presented as content authorship.
8. **Lineage must cover the actual input.** ADR-105 does not silently extend
   message provenance to transformed memory content.
9. **Memory is an independent role.** ADR-116 assigns memory strategy to
   independently bound providers, not agent engines or conversation
   implementations.
10. **Runtime identity is not trust or containment.** ADR-117 and ADR-118
    provide package, reference, declared-byte, artifact-revision, and sidecar
    evidence. They do not prove publisher trust, behavior, sandboxing, policy,
    authority, or contract conformance.

### 3.2 Pinned implementation evidence

At the pinned Core commit:

- `RuntimeRegistrationContext` registers narrow provider descriptors,
  handlers, requirements, sidecars, and lifecycle hooks. It exposes no Core
  store, registry lookup, or generic invoker.
- `ProviderInvocationContext` exposes immutable operation binding data,
  same-provider connection/secret resolution, and an optional separately bound
  model callback. Its mediated callbacks are invalidated after handler return.
- `CapabilityBindingPolicy` is inspection-only. A sole provider does not
  satisfy an unbound required role.
- Generic capability routing can fall back to a sole provider when no provider
  is specified. The memory operation must not use that fallback.
- Generic capability invocation accepts an ordinary JSON envelope and does not
  by itself enforce a complete ADR-117/118 memory contract intersection or
  scoped memory authority.
- When a plugin declares migrations, Core creates/opens and migrates its
  private plugin database during activation, but the provider invocation
  context has no provider-facing private-database facet.
- Core's trusted-local conversation context preview is a diagnostic bridge
  frozen by ADR-095, not a production context or memory stage.
- Generic brane, event, relation, object, and relation-adjacency services are
  real substrate. A runtime provider has no implicit right to call them.

## 4. Non-Negotiable Invariants

1. Memory remains independent of agent engines, conversation stages, shells,
   channels, model providers, and conversation implementations.
2. No direct plugin import, registry discovery, load-order behavior, sole-
   provider fallback, ambient participation, hidden prompt mutation, retained
   host context, cross-plugin table access, or generic capability invoker is
   allowed.
3. Persistent meaningful memory is canonical graph materialization before it
   is a private index row.
4. Core facts, canonical memory semantics, plugin-owned projections, future
   derived assertions, transient retrieval hits, and model inputs remain
   distinct.
5. The first slice stores only explicit user text. It performs no observation,
   extraction, summarization, consolidation, inference, or model call.
6. Scope, source provenance, sensitivity policy, and lifecycle are resolved
   from canonical facts or host policy, never trusted from a retrieval result.
7. Retrieval and ranking algorithms are plugin-owned. The shared boundary
   carries ordered stable references, not provider scores or internal state.
8. Incognito, ephemeral, unknown policy, unknown lifecycle, unauthorized
   reveal, expired retention, forget suppression, and delete request fail
   closed.
9. Forgetting suppresses use but does not claim byte deletion. Deletion is not
   complete until governed purge and non-resurrection properties are verified.
10. V1 is local-first: it binds no connection, network, model, or external
    egress role. This is a data-flow rule, not an OS sandbox claim.
11. Future model use must use separately bound `model.infer` authority and
    establish exact memory-to-input lineage before egress.
12. Creation, projection delivery, retrieval, ranking, reveal, forgetting,
    deletion, and context compilation are not one giant contract.
13. Multiple providers may coexist as alternatives. V1 invokes exactly one
    explicitly selected provider. Any future middleware or fan-in contract
    must define participants, order, budgets, authority, failure, and
    provenance.
14. Unknown or malformed state denies the operation without echoing content.

## 5. Truth And Materialization Model

### 5.1 Distinct layers

| Layer | Owner | Durable meaning | Phase 1 treatment |
| --- | --- | --- | --- |
| Event-ledger fact | Core | Canonical history of admitted operations | Metadata only; memory text is not copied into event payloads |
| Generic brane/relation/object fact | Core substrate | Canonical identity, graph edge, and exact bytes | Required for every persistent memory |
| Canonical memory semantic fact | Provider-free source vocabulary | Memory item, scope, materialization role, provenance, and lifecycle | Proposed for review; never private FTS truth |
| Plugin-owned projection | Selected retrieval provider | Rebuildable FTS rows, tokens, ranking features, and host-verified delivery acknowledgement | Private and replaceable |
| Future derived assertion | Future materializer/extractor | A derived claim with exact sources | Not present in the explicit-text slice; no shared taxonomy |
| Retrieval hit | One provider invocation | Ordered reference to a canonical memory item | Transient; not truth and not model context |
| Preview | Trusted host surface | Bounded reveal of canonical content and provenance | The only Phase 1 consumer |
| Compiled model input | Future context operation | Exact bytes selected for an inference | Prohibited until pre-egress lineage is accepted |

A private index may cache content for FTS, but that copy is neither the
authoritative content nor the source rendered by preview. The host renders the
canonical object after revalidation.

### 5.2 Provisional provider-free vocabulary

The following names make the design discussable. They are **not accepted
implementation authority** and are not added to Core by this revision:

```text
source steward                 ai.branespace.memory.contracts
runtime provider               ai.branespace.memory.default
memory brane type              memory.item
content relation               memory.item.has_content_object
scope relation                 memory.item.in_scope
provenance relation            memory.item.has_provenance
content envelope               memory.item.content.v1
retrieval capability           memory.retrieve
retrieval contract             memory.retrieve.v1
```

The source steward must be inert and provider-free if these names survive
review. Stewardship grants no exclusive provider right. Alternative providers
may implement the same retrieval contract through explicit binding.

### 5.3 Canonical graph shape

One immutable Phase 1 memory is conceptually:

```text
memory.item brane
    |
    +-- memory.item.in_scope ----------------------> scope brane
    |
    +-- memory.item.has_content_object ------------> exact object
    |
    +-- memory.item.has_provenance ----------------> explicit materialization event
```

This direct provider-free memory-to-object relation is the smallest shape that
the preview consumer needs. ADR-065 permits a memory to relate to an artifact
but does not require an artifact/version pair. Phase 1 therefore does not
create extra artifact/version branes or imply version semantics. The content
object is exact substrate; the memory brane preserves independent semantic
identity. A private FTS row may point to the memory and object ids, but it
cannot replace either.

Phase 1 memory items are immutable and have exactly one accepted content-object
relation. Editing is intentionally excluded. A correction creates a new
explicit memory and separately forgets or requests deletion of the old one; a
future edit/version contract must not be smuggled into v1.

### 5.4 Content envelope

The first consumer needs bounded literal text only. The proposed object
envelope is deliberately small:

```json
{
  "schema_id": "memory.item.content.v1",
  "blocks": [
    {
      "type": "text",
      "text": "The user explicitly saved this text."
    }
  ]
}
```

The closed validation rules are:

- the top-level value has exactly `schema_id` and `blocks`;
- `schema_id` is exactly `memory.item.content.v1`;
- `blocks` contains exactly one object;
- that object has exactly `type` and `text`;
- `type` is `text` and `text` is non-empty bounded Unicode text;
- whitespace and Unicode are content and are not silently normalized;
- storage bytes use the same finite canonical-JSON rules as other exact Core
  content envelopes; and
- validation errors never echo text.

The exact byte and character ceilings remain naming-review parameters. The
retrieval proof uses a 4 KiB query ceiling and does not imply the same
materialization ceiling.

### 5.5 Explicit creation provenance

The only Phase 1 origin is a current, explicit trusted-local “remember this”
request. It is not ambient conversation capture.

Canonical provenance must bind:

- the memory brane;
- the exact content-object relation;
- the exact semantic scope;
- the admitted creation/materialization event;
- the exact command authority and origin; and
- the operation time plus nullable event actor where recorded.

The event ledger stores no memory text. A nullable event actor is operational
attribution only and must not be rendered as authenticated identity or
semantic authorship. Phase 1 makes no claim that the text is true,
conflict-free, inferred, or externally sourced.

Sensitivity is not a provider-returned confidence-like field. Any item-specific
disclosure classification must be a canonical materialization/policy fact and
is combined with the global scope policy by the host. Its exact vocabulary is
unapproved and therefore remains a materialization-review stop-line.

### 5.6 Commit and projection ordering

Creation follows this order:

1. validate caller, explicit intent, bounds, target scope, global privacy, and
   materialization authority;
2. validate and write the exact object;
3. in one host transaction, create the memory brane, content/scope/provenance
   relations, and metadata-only creation fact;
4. commit canonical graph truth;
5. only after commit, deliver the materialized item to the selected private
   projection path; and
6. record a host-verifiable, provider-and-scope-specific acknowledgement of
   complete filtered-feed coverage through the created item.

Object-write failure creates no graph truth. Graph failure may leave an
unreferenced object; it is not memory truth and normal reads ignore it.
Projection failure leaves a durable but temporarily unindexed memory. The
operation reports “created, indexing pending” rather than pretending the
memory is absent or rolling canonical truth back.

A rebuild begins from canonical active memories and lifecycle suppression. It
must never use stale FTS content as a source of truth.

## 6. Smallest Useful End-To-End Slice

### 6.1 Product behavior

The proposed user experience is:

1. **Remember.** The user selects one exact semantic scope and submits bounded
   literal text. Incognito, ephemeral, unknown, or retention-denied scope
   rejects persistent creation.
2. **Materialize.** The host writes the canonical graph and returns the memory
   id. No model or extraction runs.
3. **Project.** The explicitly selected retrieval provider indexes the item in
   its private store. The host records a provider-and-scope-specific delivery
   acknowledgement that proves complete filtered-feed coverage through this
   item. Without that acknowledgement, the surface shows `indexing pending`
   and does not invoke retrieval.
4. **Find.** The user submits a bounded query. The host explicitly binds one
   provider, verifies projection readiness outside the retrieval contract, and
   dispatches `memory.retrieve.v1` under an exact scoped grant and generic
   runtime-trust decision.
5. **Preview.** The provider returns ordered memory ids. The host validates
   every id against canonical type, scope, lifecycle, privacy, content, and
   provenance; reads bounded canonical object bytes; and displays them in the
   provider's order.
6. **Forget.** The user identifies a memory without needing to reveal it. A
   durable suppression fact becomes effective before cleanup is scheduled for
   every historical projection recipient.
7. **Delete request.** The user requests deletion. Durable suppression makes
   the memory identity immediately unretrievable and unrevealable, and local
   cleanup begins. The useful Phase 1 target ends here. It makes no final
   deletion-complete claim.

The slice deliberately excludes conversation observation, background capture,
source-message reads, extraction, summarization, correction, consolidation,
embeddings, cross-provider merge, prompt use, and model inference.

### 6.2 Operation separation

| Operation | Input | Durable effect | Provider strategy |
| --- | --- | --- | --- |
| Explicit materialization | User text + one scope | Branes, object relation, scope, provenance | None in v1 |
| Projection delivery | Committed canonical item | Private projection plus host delivery/coverage record | Index schema and tokenization |
| Retrieval | Query + scope + result limit | No memory mutation | Matching, ranking, tie-breaking |
| Preview reveal | Ordered canonical refs | No memory mutation | None; host renders canonical bytes |
| Forget | Memory id | Canonical suppression | Cleanup follows for all proven recipients |
| Delete request | Memory id | Canonical suppression + cleanup request | No completion semantics in Phase 1 |

These are not collapsed into one provider API. In particular, retrieval has no
write, forget, delete, ranking-feedback, or context-compilation method.

### 6.3 Current empty-result proof

The old preview shape survives only as a test harness. It may test:

- exact request and response decoding;
- test-owned host-harness rejection of omitted provider id and sole-provider
  fallback;
- maximum query and result bounds;
- an empty ordered result list;
- post-handler operation-context invalidation; and
- rejection of fields not in the closed response.

Scoped permission record/store/digest conformance may be tested separately. A
test-owned host harness may also compose an exact active scoped-record check,
but that does not prove production dispatch integration. Pinned generic
preflight uses unscoped permission and generic routing, including a sole-
provider fallback, so it is not evidence that Core already enforces the
memory-specific rules.

It does not have canonical memory fixtures, a production projection feed, a
trusted production runtime, or deletion semantics. Passing it changes no
production GO/NO-GO state.

## 7. Provider-Neutral Retrieval Boundary

### 7.1 Consumer-proven fields

The only Phase 1 consumer is a trusted-local retrieval preview. It proves a
need for these fields:

| Field | Why the preview needs it |
| --- | --- |
| `query_text` | Expresses explicit user search intent |
| `scope_brane_id` | Prevents unbounded or cross-scope search |
| `max_results` | Physically bounds provider and host work |
| ordered `memory_brane_ids` | Identifies canonical items while leaving ranking strategy private |

No other shared field has a demonstrated Phase 1 consumer.

### 7.2 Provisional request

```json
{
  "query_text": "bounded search text",
  "scope_brane_id": "exact-scope-brane-id",
  "max_results": 10
}
```

Rules for the contract proof:

- the object is closed;
- `query_text` is non-empty and at most 4096 UTF-8 bytes;
- `scope_brane_id` is non-empty bounded text;
- `max_results` is an integer from 1 through 20;
- provider identity, route, contract, permission, reveal, model, connection,
  trace, ranking, and lifecycle fields are forbidden in the payload; and
- the trusted host derives the request from explicit intent and canonical
  scope rather than accepting arbitrary plugin-authored authority data.

The provider is selected explicitly outside the payload. Omitted provider id
is unbound, even when exactly one eligible provider exists.

### 7.3 Provisional response

```json
{
  "memory_brane_ids": [
    "memory-brane-ranked-first",
    "memory-brane-ranked-second"
  ]
}
```

Rules:

- the object is closed;
- the id list contains no more than `max_results` unique, non-empty bounded
  ids;
- list order is the provider's relevance order;
- an empty list means “no matches” because the host admitted retrieval only
  after separately verifying projection readiness;
- the provider cannot return content, snippets, scores, candidate ids, source
  copies, readiness, checkpoints, lifecycle, policy, or internal feature
  data; and
- the host must not reorder results by memory id or invent score
  normalization.

Projection readiness is deliberately absent. The separate delivery boundary
must prove provider-and-scope-specific complete filtered-feed coverage. A
provider's bare high-water claim is insufficient because it does not prove
that older eligible items were indexed.

### 7.4 Host post-validation and reveal

For every returned memory id, the host must, within bounded reads:

1. verify the brane exists and has the reviewed memory type;
2. verify exactly one valid Phase 1 content-object relation;
3. verify the content object's exact relation shape;
4. verify exact scope membership matches the admitted request;
5. resolve global privacy, reveal, retention, and item sensitivity policy;
6. resolve canonical per-item suppression and delete-request facts;
7. require current eligibility under the reviewed lifecycle semantics;
8. resolve exact creation provenance;
9. load and validate the canonical content object under explicit reveal
   authority; and
10. preserve provider order in the rendered preview.

A duplicate, malformed, wrong-type, cross-scope, ambiguous, inactive,
unprovenanced, missing-object, oversized, or policy-denied reference fails the
whole preview closed. This simple v1 rule avoids partial-success ambiguity.
Errors do not echo the query, text, ids, paths, SQL, or raw object bytes.

The provider's indexed text is used only for matching. It is never rendered as
canonical content.

### 7.5 Fields intentionally absent

| Removed field family | Reason |
| --- | --- |
| Candidate id | Canonical memory id already identifies the result; opaque id sorting was harmful |
| Assertion taxonomy | Explicit literal memory needs no episodic/semantic/procedural label |
| Confidence | Preview does not consume it and it could be mistaken for truth |
| Retrieval score | Array order is sufficient; scores are strategy-specific and not comparable |
| Usage and last-used | No Phase 1 consumer or mutation contract |
| Decay | Retention is host policy; ranking decay is private strategy |
| Contradiction state | No Phase 1 conflict-resolution consumer; distinct memories are not silently merged |
| Provider derivation | Explicit creation provenance is canonical; internal ranking features stay private |
| Sensitivity claim | Host resolves canonical item/scope policy; provider cannot downgrade it |
| Snippet or text | Host reveals canonical object bytes after policy revalidation |
| Source-reference copy | Host resolves canonical provenance; provider cannot launder it |

If a later real consumer needs one of these fields, it must justify the field,
define its authority and semantics, and version the contract.

### 7.6 Retrieval and ranking ownership

The provider privately owns:

- FTS table shape and migrations;
- tokenizer, language handling, stemming, stop words, and normalization;
- exact/prefix/fuzzy matching;
- query planning and database limits;
- relevance features and tie-breaking;
- private snippets used only internally;
- deduplication before returning canonical ids;
- rebuild mechanics and delivery-coverage reporting under the separate
  projection boundary;
- deletion of its own projection rows.

Query text is operation input only. A conforming provider must not persist it
in its database, FTS tables, temporary durable state, logs, metrics, traces, or
error messages. Handler return invalidates the supported operation context;
same-process code containment remains outside this contract's power.

No shared schema standardizes BM25, embeddings, confidence, score scale,
recency, usage, decay, or contradiction. A provider update may change result
order without rewriting canonical memory.

### 7.7 Multiplicity

V1 binds exactly one provider for one invocation. Any number of retrieval
providers may be installed and active as alternatives, but none participates
because it is present or first-party.

A future ordered middleware or fan-in contract is separate work. It must
define exact participants, total order, per-hop authority and budgets,
immutability of inputs, failure behavior, projection-readiness semantics, ranking
composition, and provenance. V1 does not imply score merging.

## 8. Authority, Trust, Locality, And Storage

### 8.1 Existing scoped permission is the reusable primitive; integration is unresolved

Phase 1 introduces no memory-specific permission record, store, adapter, or
digest.

It reuses, unchanged:

- `ScopedPermissionGrant`;
- `ScopedPermissionGrantRecord`;
- `ScopedPermissionGrantStore`;
- `SQLiteScopedPermissionGrantStore`;
- `ScopedPermissionGrantService`; and
- `scoped_authority_scope_digest`.

The generic grant identity remains:

```text
caller_plugin_id
capability_name
risk_class
authority_scope_schema_id
authority_scope_digest
```

The digest remains Core's SHA-256 over the scope object serialized with
`json.dumps(..., allow_nan=False, separators=(",", ":"), sort_keys=True)`.
It hashes the scope payload only and is not domain-separated. The schema id,
caller, capability, and risk remain separate members of the composite
identity. No security invariant demonstrated by this slice requires changing
that generic primitive.

A provisional closed scope for the contract proof is:

```json
{
  "provider_id": "exact-provider-id",
  "provider_plugin_id": "exact-provider-plugin-id",
  "scope_brane_id": "exact-scope-brane-id"
}
```

A future accepted integration would store it under a reviewed scope schema id
and `capability_name=memory.retrieve`. The likely risk is `high` because the
provider receives a private query and operates over sensitive local content;
the final risk classification remains a boundary-review decision.

Both provider identities are authorization dimensions: consent to disclose a
query to one explicitly bound provider must not transfer silently when binding
changes to another provider or plugin. The host, not a caller or provider,
derives the scope from explicit selection and policy.

On a future admitted retrieval path, the exact scoped grant is the permission.
An unscoped `memory.retrieve` grant cannot substitute, and a second unscoped
grant is not inherently required. Pinned generic preflight does not compose
this scoped check. An accepted production `caller_plugin_id` and the dedicated
host composition that reads/revalidates the exact active record are unresolved
parts of retrieval admission. Read failure, mismatch, or revocation must deny
dispatch; a second live check must precede reveal. Authority revocation cannot
undo query disclosure that already occurred.

Core stores the full authority-scope JSON and includes it in scoped-grant
events. Therefore it may contain bounded non-secret identifiers only. Query
text, memory content, credentials, source text, and hidden policy data are
forbidden. If even the scope brane id is too sensitive for that durable
visibility, production stops; Phase 1 does not fork the generic permission
primitive.

Permission grant/revoke lifecycle is capability authority. It is not memory
forgetting, retention, or deletion.

### 8.2 Explicit binding and contract intersection

Production dispatch must intersect:

- the consumer's exact ADR-117 requirement;
- the immutable selected ADR-117 contract package body used by that
  requirement;
- the explicitly selected provider source reference;
- the exact active provider descriptor and handler;
- the ADR-118 provider contract sidecar;
- activated manifest and runtime artifact revision identity;
- the generic runtime-trust decision;
- the exact active scoped grant; and
- current global privacy policy.

Core's current `CapabilityBindingPlan` class is inspectable evidence, not
execution authority. That does not preclude a future accepted ADR-097
contract-specific operation binding from authorizing exactly one operation.
Generic sole-provider routing is forbidden. The retrieval provider receives
no registry, service locator, other provider, generic invoker, or
prompt/context surface.

At the pin, `PluginRuntimeLoadingResult` retains active descriptors, handlers,
activated manifest/runtime-artifact identities, and provider sidecars. It does
not retain the exact ADR-117 package bodies, consumer requirements, provider
source references/provenance, or a trust decision as one immutable
selected-contract evidence snapshot tied to that runtime generation.
Production retrieval therefore cannot reconstruct or infer that intersection
from registry state; the reviewed operation must receive a complete immutable
snapshot. This record does not assign its identity or storage location.

This revision does not define a new binding record or digest and does not
prescribe where Core must implement the admitted operation. The exact
production composition remains subject to boundary review.

### 8.3 Generic runtime trust

Memory defines no trust pin, trust event, trust store, publisher scheme, or
first-party bypass.

Production dispatch requires an accepted, non-memory-specific host
runtime-trust decision for the exact selected source release/package and
mounted runtime generation, in addition to ADR-117/118 identity evidence,
policy, binding, and authority.

Pinned Core supplies strong identity evidence but no accepted generic
source/runtime trust-policy decision. That is a production stop-line, not an
invitation for this plugin to invent a private substitute.

### 8.4 No nonce without a replay boundary

Phase 1 has no preview nonce or one-shot authorization receipt. The proposed
preview is a synchronous, explicit local command; it issues no transferable
bearer token, retry token, lease, or deferred reveal handle. No concrete replay
boundary exists.

If a future remote, asynchronous, retryable, or effect-bearing surface creates
a replay problem, that concrete contract must reuse an accepted idempotency
mechanism or define its own reviewed defense. Speculative replay machinery is
not part of this slice.

### 8.5 Same-process locality is not containment

At the pinned Core revision, a registered Python handler executes in the host
process. Operation-context invalidation can revoke mediated callbacks after
return. It cannot erase copied data, stop ordinary Python execution, revoke OS
permissions, or prevent filesystem, environment, native-library, subprocess,
or network access available to the same OS user.

“Local-first” in this design means:

- the admitted operation binds no connection or external service;
- it invokes no model;
- the intended data path stays on the local host;
- no network result is required; and
- production selects generically trusted code.

It does not mean sandboxed, offline, or incapable of egress. A malicious or
compromised same-process provider remains a residual risk.

### 8.6 Private storage is ownership, not a sandbox

When declared migrations exist, Core provisions/opens and migrates a
plugin-private database during activation, but current provider context does
not expose a supported private-database handle or path. A plugin opening a
guessed or ambient filesystem path would violate the mediated boundary. Even
a future narrow handle would enforce API ownership and operation lifetime,
not OS isolation from arbitrary trusted Python code.

The test-only proof may use a test-owned SQLite path. Production indexing and
retrieval remain blocked until a reviewed private-storage access and
projection-delivery path exists. This record does not prescribe or request a
Core implementation.

## 9. Core Interaction Classification

| Interaction | Classification | Phase 1 use or stop-line |
| --- | --- | --- |
| Event ledger | Already supported host-side Core substrate; no provider-facing authority | Canonical metadata history; no memory text in events |
| Generic brane creation | Already supported host-side Core substrate; no provider-facing authority | Needed through a trusted host materialization operation |
| Generic relation creation and event targets | Already supported host-side Core substrate; no provider-facing authority | Canonical scope, materialization, and provenance graph |
| Object store | Already supported host-side Core substrate; no provider-facing authority | Exact memory content; reference is not reveal authority |
| `core.artifact` / `core.artifact.version` vocabulary | Already supported inert vocabulary | Not required by the minimal direct memory-to-object v1 shape |
| Relation-adjacency projection | Already supported generic projection | Useful for bounded graph validation, not memory ranking |
| Provider registration/handler | Already supported runtime substrate | Test proof only until production admission exists |
| ADR-117 package/reference/requirement | Source identity substrate exists; exact bodies are not assembled into one operation snapshot | Contract evidence, not authority |
| ADR-118 artifact revision/sidecar | Already supported identity substrate | Exact declared runtime evidence, not trust or containment |
| Generic scoped-permission record/store/service/digest | Already supported host-side Core substrate; reusable unchanged; no generic retrieval integration | Use exact closed memory retrieval scope |
| Generic grant/revoke events | Already supported host-side Core substrate | Capability authority only, never memory lifecycle |
| Explicit provider route matching | Already supported mechanic | Provider id must be non-null; no sole fallback |
| Generic invocation envelope | Partially useful mechanic, insufficient as production memory operation | Must not be exposed as a plugin invoker |
| Plugin-private migrations | Already supported activation substrate | Private FTS schema can be migrated |
| FTS schema/tokenizer/ranking/tie-break | Plugin-local | Fully provider-owned |
| Projection rebuild/coverage reporting | Plugin-local after admitted inputs exist | Host must verify delivery coverage; rebuild must honor canonical suppression |
| Purge of provider's own FTS rows | Plugin-local mechanic after admitted storage access exists | Insufficient by itself for deletion completion |
| Canonical memory source vocabulary | Plugin-repository/source-contract work, not Core | Provisional and inert until reviewed |
| Explicit memory materialization orchestration | Unresolved mediated product boundary | Production blocker |
| Policy-filtered projection delivery/coverage verification | Unresolved mediated product boundary | Production blocker |
| Supported runtime access to private plugin storage | Unresolved mediated product boundary | Production blocker |
| Dedicated exact retrieval admission/binding/trace | Unresolved mediated product boundary | Production blocker |
| Immutable selected-contract evidence snapshot | Unresolved mediated product boundary | Must bind exact package bodies, requirements, source refs, sidecar, runtime generation, and trust evidence |
| Global scope privacy/reveal/retention resolver | Unresolved cross-product policy boundary | Production blocker |
| Per-memory lifecycle and verified deletion orchestration | Unresolved memory product boundary | Production blocker |
| Generic runtime trust decision | Unresolved generic security boundary | Production blocker |
| Memory-to-model pre-egress lineage | Unresolved context/model boundary | Blocks all prompt or model use |
| `model.infer` | Already supported separate capability family | Not bound or called in Phase 1 |
| Agent/conversation stage | Separate plugin-owned roles | No Phase 1 dependency |

“Unresolved mediated boundary” does not mean this document requests a Core
change. It means the plugin may not implement around the stop-line. Boundary
review may find an acceptable composition of existing primitives or may defer
the feature.

## 10. Unresolved Security Stop-Lines

The previous exact G4–G6 schemas and their G1–G3 companions are removed. The
following are required properties, not proposed implementation identities.

### 10.1 Materialization admission

- **Identity/schema:** none is authorized by this Phase 1 record.
- **Authority:** explicit trusted-local management authority for caller,
  exact scope, and literal content bounds; provider code cannot self-authorize.
- **Scope:** one existing validated semantic scope and one new immutable memory
  item.
- **Lifetime:** one transaction after object validation; no retained host
  service.
- **Revocation:** admission is checked before object/graph mutation; revoked or
  changed policy prevents creation.
- **Failure:** object failure writes no graph; graph failure leaves at most an
  unreferenced object; projection failure cannot roll back canonical truth.
- **Provenance:** canonical event and relations bind item, content object,
  scope, exact command authority/origin, time, and nullable operational actor
  without event text.

### 10.2 Global scope privacy policy

- **Identity/schema:** no memory-specific privacy schema is authorized here.
- **Authority:** policy is host-resolved and cannot be supplied or downgraded
  by the memory provider.
- **Scope:** the exact semantic scope, independently of any memory-item state.
- **Lifetime:** resolved before persistence, projection disclosure, query
  dispatch, and reveal; rechecked at each disclosure.
- **Revocation:** a more restrictive revision blocks creation, delivery,
  retrieval, and reveal immediately and triggers policy-defined
  projection/retention cleanup across the host-provably complete set of every
  provider/runtime/store recipient previously delivered scope content. It does
  not mutate memory-item lifecycle.
- **Failure:** missing, malformed, ambiguous, stale, incognito, ephemeral, or
  retention-denied state denies creation, delivery, retrieval, and reveal. It
  cannot reactivate suppression; separately authorized protective management
  is evaluated without content reveal.
- **Provenance:** the host must be able to identify which canonical policy
  revision admitted or denied the operation without logging content.

### 10.3 Projection delivery and private-store access

- **Identity/schema:** no exact feed or storage-facet schema is authorized.
- **Authority:** only the explicitly selected provider may receive a bounded,
  policy-approved committed item for its own projection.
- **Scope:** one exact provider/runtime generation, one scope, bounded canonical
  item/object material, and complete filtered-feed coverage through an
  acknowledged source position.
- **Lifetime:** delivery or rebuild operation only; mediated handles, if any,
  expire on return.
- **Revocation:** stop new delivery, deny retrieval, and discard uncommitted
  acknowledgements; ordinary Python access already exercised cannot be undone.
- **Failure:** canonical memory remains valid but unindexed; host coverage does
  not advance; no index-only item may exist.
- **Provenance:** a host-verifiable provider-and-scope-specific delivery
  acknowledgement, with no query or memory text in generic trace data.

### 10.4 Retrieval admission and reveal

- **Identity/schema:** `memory.retrieve.v1` is a provisional contract-proof
  identity, not accepted production authority.
- **Authority:** accepted caller identity, exact existing scoped grant,
  explicit provider, complete immutable selected-contract evidence, generic
  runtime trust, verified projection readiness, and live privacy/reveal policy.
- **Scope:** one semantic scope, bounded query, one provider, and bounded
  results.
- **Lifetime:** one synchronous operation; provider context invalid after
  return; response cannot be retained as future prompt authority.
- **Revocation:** checks before provider dispatch and before reveal; post-call
  drift discards the response.
- **Failure:** unknown readiness, invalid data, unauthorized state, or failure
  of the future retrieval-specific audit/use gate reveals nothing and returns
  bounded diagnostics. ADR-034 generic trace failure is not that gate and
  preserves the generic invocation outcome.
- **Provenance:** existing generic trace is metadata-shape evidence only; it
  lacks scoped-grant, selected-contract, trust, and projection-readiness
  facts. A reviewed retrieval-specific metadata-only trace/use gate remains
  missing. Canonical materialization provenance is rendered by the host;
  query and content are not persisted.

### 10.5 Memory-item lifecycle and deletion

- **Identity/schema:** exact lifecycle events, projections, purge evidence, and
  deletion commands are deliberately unallocated.
- **Authority:** explicit trusted-local management authority; a retrieval
  provider cannot forget, delete, reactivate, or attest its own complete purge.
- **Scope:** one canonical memory item, its content relation, and a
  host-provably complete set of every provider/runtime projection generation
  ever delivered that item. Unknown completeness blocks any completion claim.
- **Lifetime:** durable suppression begins before cleanup. Phase 1 ends at
  forget or delete request; final completion and state transitions are
  unresolved.
- **Revocation:** forget and delete request revoke retrieval/reveal before
  cleanup. No policy change or provider response may implicitly reverse
  suppression.
- **Failure:** unknown lifecycle denies use; cleanup failure leaves the item
  suppressed; missing FTS rows cannot prove deletion.
- **Provenance:** append-only metadata must record request, suppression,
  delivery recipients, and cleanup attempts without retaining governed text.

### 10.6 Pre-egress lineage

- **Identity/schema:** no exact memory-to-model lineage schema is proposed.
- **Authority:** a future context consumer and separately bound
  `model.infer` authority must both be admitted.
- **Scope:** every exact canonical memory/object selection whose bytes enter one
  exact model request.
- **Lifetime:** one context/model operation; preview output is never reusable
  inference authority.
- **Revocation:** policy or lifecycle change before egress cancels the use.
- **Failure:** if exact lineage cannot be durably established before the
  external side effect, model egress is denied.
- **Provenance:** must relate canonical memory/object selection to exact
  model input positions and invocation facts without hidden blocks.

This stop-line preserves the security requirement without inventing a G5
replacement schema.

## 11. Privacy Policy And Memory Lifecycle

### 11.1 Two independent axes

| Axis | Keyed by | Governs | Cannot do |
| --- | --- | --- | --- |
| Global scope privacy | Semantic scope and policy revision | Persistence, indexing, query disclosure, reveal, retention, locality, and egress | Cannot reactivate a suppressed or delete-requested item |
| Memory-item lifecycle | Canonical memory brane | Item eligibility, durable forget suppression, and delete request | Cannot override incognito, ephemeral, reveal, retention, or egress policy |
| Item disclosure classification | Canonical memory/materialization policy fact | Per-item sensitivity ceiling | Cannot be supplied or downgraded by retrieval output |

Eligibility is conjunctive. Every applicable gate must allow the operation.
Unknown on any axis denies creation, delivery, retrieval, and reveal. It does
not reactivate prior suppression or prevent a separately authorized,
identity-based protective forget/delete request that reveals no content.

### 11.2 Global policy semantics

- **Incognito:** persistent creation, projection delivery, retrieval-provider
  dispatch, reveal, usage mutation, model use, and generic trace creation are
  denied. No memory provider is invoked. Separately authorized, identity-only
  forget/delete request remains possible without content reveal.
- **Ephemeral:** the persistent Phase 1 slice is denied. A future transient
  memory feature requires a separate lifetime contract; it cannot fall back to
  persistent storage. Protective management of a pre-existing persistent
  memory remains a separate authority path.
- **Reveal:** retrieval provider returns ids only. Canonical text is decoded
  solely for a current explicit preview after live host checks. Metadata-first
  behavior is the default.
- **Retention:** an expired or unresolvable policy blocks indexing, retrieval,
  and reveal. Cleanup must use the complete historical provider/runtime/store
  recipient set, not merely the currently selected provider. Retention cleanup
  is not silently equated with verified deletion.
- **Local-first:** no connection, model, or egress role is bound, while
  same-process residual access remains honestly documented.
- **Sensitivity:** effective sensitivity is the stricter combination of scope
  policy and canonical item classification. The provider does not return it.

### 11.3 Item lifecycle safety properties

This revision does not define a state machine. It requires only these safety
properties from any later accepted lifecycle:

- ordinary retrieval eligibility exists only when no canonical forget or
  delete-request suppression applies and global policy also allows;
- forget suppression is durable, immediately blocks retrieval/reveal, and
  retains canonical content unless a separate delete path governs it;
- delete request is durable, immediately blocks retrieval/reveal/rebuild, and
  initiates cleanup without claiming completion;
- restrictive or unavailable global policy cannot reactivate an item; and
- no provider, rebuild, permission grant, or policy relaxation may reverse
  suppression implicitly.

### 11.4 Forgetting

Forget is identity-based and does not require revealing content. The durable
suppression fact commits first. Host validation blocks the item immediately,
even when stale FTS rows remain. Host projection-delivery history must identify
every provider id, provider plugin id, runtime generation, and governed private
store that ever received the item. Cleanup is scheduled for that complete set,
including deactivated or uninstalled recipients; plugins receive no registry
discovery. If a recipient cannot be reached, suppression still holds and
cleanup remains visibly incomplete. A rebuild consumes suppression before
content and cannot resurrect the item.

Forgetting preserves canonical content and append-only metadata. The UI must
not call it deletion.

### 11.5 Delete request and deletion boundary

Delete request is identity-based and does not require revealing content:

1. commit durable suppression;
2. deny retrieval, reveal, projection rebuild, and model use immediately;
3. enumerate the complete historical projection-recipient set from host
   delivery records;
4. request purge of every governed row, snippet, cache, WAL/page residue, and
   derived representation for those recipients; and
5. report that cleanup is pending or incomplete—never completed under this
   Phase 1 design.

“Delete this memory item” means that the memory identity is durably unusable
and that memory-owned projections and exclusively owned content bytes are
purged under future accepted rules. A content-addressed object may be shared
by another canonical reference. In that case identical bytes may legitimately
remain for the other object; the product must disclose that residual rather
than corrupt the other reference or claim “content deleted everywhere.”
Deleting source/content everywhere is a different operation outside Phase 1.

Final completion remains blocked until reachability, exclusive ownership,
historical-recipient completeness, deactivated/uninstalled provider stores,
SQLite pages/WAL, caches, backup/export/sync, tombstone, restoration, and
non-resurrection semantics are reviewed. Append-only audit metadata may
remain. The product must state the local deletion boundary honestly and must
not imply deletion from copies outside the governed set.

## 12. Failure Semantics

The slice fails closed at every disclosure boundary.

| Failure | Required outcome |
| --- | --- |
| Missing/ambiguous scope | No object write, provider call, or reveal |
| Incognito/ephemeral/unknown policy | Deny create, projection, retrieval, and reveal; separately authorized identity-only forget/delete request may still reduce exposure |
| Invalid text envelope | No content echoed; no graph truth |
| Object write failure | No graph mutation |
| Graph transaction failure | At most an unreferenced object; no memory truth |
| Projection delivery failure | Canonical memory remains; report indexing pending |
| Projection readiness unverified | Do not invoke retrieval; report indexing pending |
| Permission/trust/binding failure | No provider dispatch |
| Provider raises or returns invalid data | No reveal; bounded sanitized failure |
| Duplicate/wrong-scope/inactive result | Whole preview fails closed |
| Canonical object missing/malformed/oversized | No indexed-copy fallback |
| Forget cleanup failure | Item stays suppressed; cleanup remains inspectable |
| Delete cleanup uncertainty | Item stays suppressed; no completion claim |
| Policy/revocation drift after provider return | Discard response; no reveal |
| ADR-034 generic trace failure | Preserve generic invocation outcome as Core does; it cannot satisfy the missing retrieval audit/use gate |
| Query-retention conformance failure | Provider is ineligible; no production dispatch |
| Model/context attempt | Deny; Phase 1 has no such authority |

No operation retries an effect blindly after outcome uncertainty. Idempotency
for create, forget, and delete request must be decided by their reviewed
management contracts rather than by a retrieval nonce.

## 13. Privacy Threat Model

### 13.1 Assets

- literal memory content and exact content objects;
- search queries;
- semantic scope and sensitivity policy;
- canonical provenance and source-event references;
- memory ids and presence/absence;
- FTS tokens, snippets, and ranking features;
- projection delivery/coverage acknowledgements;
- forget/deletion state and purge evidence; and
- future model-input lineage.

### 13.2 Trust boundaries

- trusted-local user/shell to admitted host management operation;
- host canonical stores to the policy-filtered projection path;
- host process to same-process runtime provider code;
- provider to its private SQLite/FTS state;
- retrieval response back to host canonical validation;
- host reveal to the user's display; and
- future host/model egress, which is outside Phase 1.

The runtime/provider boundary is an API and trust boundary, not a process or OS
sandbox.

### 13.3 Threats and controls

| Threat | Impact | Required control | Residual risk |
| --- | --- | --- | --- |
| Ambient capture | Conversation or workspace data becomes memory without intent | Explicit literal-text creation only; no observation path | Compromised host |
| Cross-scope indexing | Private content enters another scope's search | Canonical scope relation; policy-filtered delivery; exact scoped grant | Bad policy issuer |
| Cross-scope result | Provider returns a foreign memory id | Host canonical scope validation; whole response fails | Timing may reveal failure |
| Stale index after forget | Forgotten item remains searchable | Canonical lifecycle check before reveal; suppression-first cleanup | Provider saw earlier data |
| Rebuild resurrection | Purged row is reconstructed | Rebuild consumes canonical suppression before content | Corrupt lifecycle projection |
| False zero results | User believes a new memory was lost | Host verifies complete provider/scope feed coverage before dispatch; otherwise shows indexing pending | Dishonest or corrupt delivery record |
| Ranking manipulation | Provider hides or reorders memories | Order is explicitly provider strategy; user selects provider | Trusted provider may still bias |
| Provenance laundering | Indexed copy is shown as canonical | Provider returns ids only; host resolves canonical content/provenance | Compromised host |
| Sensitivity downgrade | Provider labels private item safe | Provider returns no sensitivity; host resolves stricter canonical policy | Bad canonical classification |
| Query leakage in provider state | Search intent persists | Contractual no-retention rule plus provider DB/log/metric/error tests | Malicious same-process provider |
| Historical provider residue | Switched, deactivated, or uninstalled provider retains content | Host-complete delivery-recipient history; cleanup every runtime/store generation | Lost or externally copied store |
| FTS forensic leakage | Suppressed text remains in pages/WAL/backups | Reviewed purge, WAL/vacuum/backup rules; no completion claim in Phase 1 | Storage remanence |
| Shared-object deletion | One memory request destroys bytes needed by another reference | Purge only exclusively owned bytes; disclose shared residual; “delete everywhere” is separate | Undiscovered external references |
| Deletion resurrection | Rebuild/import recreates suppressed content | Durable suppression consulted before delivery/rebuild | External copies outside local v1 |
| Policy relaxation reactivation | A looser global policy revives a forgotten item | Policy and item suppression are conjunctive; neither mutates the other | Corrupt lifecycle facts |
| Protective mutation denied | Incognito/policy outage prevents user reducing exposure | Separate identity-only management authority without content reveal | Management authority unavailable |
| Permission-scope leakage | Scope id is visible in durable grant/event | Store bounded non-secret ids only; stop if unacceptable | Local correlation |
| Runtime substitution | Different code handles private data | Exact ADR-117/118 identity intersection plus generic runtime trust | Native/environment dependencies |
| Same-process exfiltration | Trusted Python reads files or network | Generic runtime trust, no bound egress, least data disclosure | No sandbox enforcement |
| Private-path confusion | Plugin opens wrong database | Reviewed provider storage mediation; exact ownership checks | Same-user raw filesystem access |
| Hidden prompt injection | Memory reaches model without inspection | No context/model path; pre-egress lineage stop-line | Future model may follow malicious text |
| Replay of management effect | Duplicate create/delete request | Future management idempotency tied to concrete commands | Not solved by retrieval nonce |
| Error disclosure | Text or ids appear in failure | Fixed bounded diagnostics; adversarial log tests | Screen capture after valid reveal |

## 14. Acceptance Matrix

| ID | Acceptance criterion | Evidence | Current state |
| --- | --- | --- | --- |
| A01 | Core baseline is exactly pinned | Commit resolves to `1cefb0336fa8230c3db4797ce60f8494a8f3f823` | PASS |
| A02 | Core remains unchanged and no ADR is allocated | Core status and repository diff | PASS |
| A03 | Empty preview is test-only | Document and activation checks | PASS by design |
| A04 | Persistent memory has one canonical memory brane, exact object relation, scope, and provenance | Transaction and graph-shape tests | PROVISIONAL; boundary review required |
| A05 | Explicit creation uses literal user text only | Negative tests for ambient capture/model/source reads | PROVISIONAL; boundary review required |
| A06 | Nullable actor is not shown as authenticated identity or semantic authorship | Provenance/UI fixtures | PROVISIONAL; boundary review required |
| A07 | Canonical commit precedes private indexing | Failure-injection ordering tests | PROVISIONAL; boundary review required |
| A08 | Projection failure reports indexing lag, not zero matches | Creation/projection fault tests | BLOCKED by projection boundary |
| A09 | Host proves provider/scope filtered-feed coverage before retrieval | Delivery acknowledgement and missing-item tests | BLOCKED by projection boundary |
| A10 | Retrieval request contains only query, scope, and result limit | Closed-schema fixtures | TEST-ONLY FIXTURE READY |
| A11 | Retrieval response contains only ordered canonical memory ids | Closed-schema and forbidden-field fixtures | TEST-ONLY FIXTURE READY |
| A12 | Provider order is preserved exactly | Non-lexical rank fixture | TEST-ONLY FIXTURE READY |
| A13 | Duplicate/overflow/malformed ids fail closed | Adversarial response matrix | TEST-ONLY FIXTURE READY |
| A14 | Host validates canonical type, scope, lifecycle, policy, content, and provenance | Canonical fixture matrix | BLOCKED by admitted host operation |
| A15 | Preview renders canonical object bytes, never indexed copies | Divergent-copy test | BLOCKED by admitted host operation |
| A16 | Multiple strategies coexist only through explicit selection | Test-owned two-provider harness; omitted id fails | TEST-ONLY FIXTURE READY / production unreviewed |
| A17 | No candidate-id or host-id sorting exists | Contract/code inspection | PASS by design |
| A18 | FTS, matching, ranking, and tie-break are plugin-local | Package and schema inspection | PASS by design |
| A19 | Generic scoped-permission record/store/service/digest are reused unchanged | Pinned types/store/digest and conformance fixtures | PASS for primitive; integration blocked |
| A20 | Authority scope binds exact provider/plugin/scope and contains no query/content/secrets | Grant/event scan | PROVISIONAL; boundary review required |
| A21 | Accepted caller plus exact provider/package/requirement/sidecar/grant evidence are intersected immutably | Drift and mismatch matrix | BLOCKED by retrieval admission |
| A22 | Generic runtime trust is required; no memory trust pin exists | Admission and manifest inspection | BLOCKED by generic trust decision |
| A23 | No nonce exists without replay boundary | Schema and code inspection | PASS by design |
| A24 | Same-process and private-storage docs make no sandbox claim | Threat-model review | PASS |
| A25 | Supported private storage access is mediated | Wrong-path/retained-use tests | BLOCKED |
| A26 | Incognito create/retrieve invokes no provider and persists no memory/retrieval trace | Before/after store/event counts | BLOCKED by global privacy resolver |
| A27 | Ephemeral cannot fall into persistent memory | Policy matrix | BLOCKED by global privacy resolver |
| A28 | Reveal is explicit, bounded, canonical, and revalidated | Permission/revocation/policy matrix | BLOCKED |
| A29 | Sensitivity is canonical host policy, not provider output | Downgrade tests | BLOCKED by materialization/policy vocabulary |
| A30 | Forget suppression commits before cleanup of every historical recipient | Crash/provider-switch/uninstall/WAL tests | BLOCKED by lifecycle/projection boundaries |
| A31 | Suppressed item never reappears after rebuild or provider rebind | Rebuild/new-provider/deactivated-provider matrix | BLOCKED by lifecycle/projection boundaries |
| A32 | Delete request immediately suppresses retrieval/reveal | Crash and concurrency tests | BLOCKED by lifecycle boundary |
| A33 | Phase 1 never reports completed deletion | UI/API and forged-purge tests | PASS by design; completion deferred |
| A34 | Shared object, recipient history, WAL, cache, backup, and rebuild behavior are reviewed | Local purge and shared-hash matrix | BLOCKED; hard stop-line |
| A35 | No prompt, context compiler, agent, conversation implementation, model, or network dependency exists | Dependency/trace inspection | PASS by design |
| A36 | Any future model use records exact lineage before egress | Pre-egress fault tests | DEFERRED; blocks model use |
| A37 | No direct imports, registry discovery, generic invoker, or retained host context | Static and runtime tests | REQUIRED; test proof only |
| A38 | Generic trace is not mistaken for the missing retrieval audit/use gate | Trace-failure injection | BLOCKED by admitted trace boundary |
| A39 | Query is absent from provider DB, FTS, logs, metrics, traces, and errors after return | Adversarial provider-state scan | TEST-ONLY RULE; production trust still required |
| A40 | Restrictive/expired policy cannot reactivate suppression and cleans every historical provider/runtime/store recipient | Policy/lifecycle/recipient-history matrix | BLOCKED |
| A41 | Authorized identity-only forget/delete request can proceed without reveal under restrictive policy | Management-authority matrix | BLOCKED |
| A42 | Useful create→retrieve→preview→forget/delete-request flow passes | End-to-end local test | BLOCKED by production boundaries |
| A43 | Boundary review explicitly approves activation | Recorded review decision | NOT MET; production hard stop |

## 15. Feasibility

### 15.1 Feasible now without Core changes

- retain this pinned design record;
- define inert, provisional source vocabulary fixtures;
- define the closed request/response test schema;
- write pure schema validators;
- write private test-owned SQLite/FTS migrations;
- experiment with plugin-local retrieval and ranking;
- test meaningful provider order with canonical-id fixtures;
- exercise empty and non-empty ordered-id response fixtures;
- reuse Core's scoped-authority digest in conformance fixtures; and
- prove that the test provider has no model, connection, prompt, agent, or
  conversation dependency.

None of those actions authorizes activation.

### 15.2 Not production-feasible until reviewed

- admitted explicit materialization and graph provenance;
- canonical item disclosure classification;
- canonical global privacy resolution;
- policy-filtered projection delivery and host-verifiable coverage
  acknowledgement;
- supported private-store access in the runtime operation;
- exact retrieval dispatch with explicit binding, complete contract
  intersection, existing scoped grant, metadata-safe trace, and generic runtime
  trust;
- canonical lifecycle suppression;
- verified governed deletion and non-resurrection; and
- the acceptance rows marked BLOCKED.

### 15.3 Deliberately deferred

- automatic capture from conversations, artifacts, runs, tools, or devices;
- bounded source snapshot schemas formerly proposed as G4;
- extraction and assertion taxonomies;
- model-derived memories and confidence;
- embeddings and vector indexes;
- consolidation, editing, usage, decay, and contradiction resolution;
- cross-provider fan-in or score normalization;
- middleware chains;
- sync/cloud/remote deletion semantics;
- context compilation and candidate-to-prompt transformation;
- exact pre-egress lineage schema formerly proposed as G5; and
- any `model.infer` or agent role.

## 16. Go/No-Go Recommendation

### Phase 1 revision

**GO** for accepting this revision as a provisional boundary-review and
test-proof repository baseline—not implementation authority—and for committing
it with the exact Core pin.

### Test-only proof

**GO** for an inert, non-activated contract proof that returns empty or fixture
canonical ids from a test-owned database. It may not be wired to a production
surface or represented as a useful memory capability.

### Useful production slice

**NO-GO** for production activation.

Activation remains prohibited until boundary review has accepted, and
conformance tests have proven:

1. canonical explicit materialization and provenance;
2. global scope privacy and item disclosure policy;
3. policy-filtered projection delivery, verified provider/scope coverage, and
   supported private storage access;
4. accepted caller identity, exact retrieval binding, immutable selected-
   contract evidence, and ADR-117/118 intersection;
5. unchanged Core scoped-permission reuse;
6. generic runtime trust for the selected runtime;
7. host canonical post-validation and bounded reveal;
8. suppression-first forgetting and delete request;
9. suppression-first delete request plus an honest, reviewed boundary for any
   later completion/non-resurrection claim; and
10. every hard-blocker row in the acceptance matrix.

This record does not decide whether those properties can be composed entirely
from existing Core application services or need future Core decisions. It
neither implements nor requests a Core change.

### Prompt or model use

A separate **NO-GO** applies even after retrieval preview is accepted. Memory
bytes may not enter a prompt, context packet, model request, agent run, or
external provider until a concrete consumer establishes exact canonical
selection and durable pre-egress lineage under separately bound
`model.infer` authority.

## 17. Boundary Review Checklist

- [ ] Confirm provider-free vocabulary stewardship and final names.
- [ ] Confirm one immutable memory item has one unambiguous exact content
      relation.
- [ ] Confirm explicit-user provenance without actor/authorship conflation.
- [ ] Confirm object-first, graph-transaction, projection-after-commit order.
- [ ] Confirm global privacy and per-item lifecycle remain separate gates.
- [ ] Confirm item sensitivity is canonical and provider cannot downgrade it.
- [ ] Confirm the retrieval consumer needs exactly query, scope, limit, and an
      ordered canonical-id response.
- [ ] Confirm projection readiness is verified before dispatch by a separate
      provider/scope coverage acknowledgement.
- [ ] Confirm provider response order is authoritative ranking order.
- [ ] Confirm no assertion taxonomy, confidence, score, usage, decay,
      contradiction, or internal derivation crosses the boundary.
- [ ] Confirm existing `ScopedPermissionGrantRecord`,
      `SQLiteScopedPermissionGrantStore`, `ScopedPermissionGrantService`, and
      `scoped_authority_scope_digest` are reused unchanged.
- [ ] Confirm authority-scope JSON is safe for durable grant/event visibility.
- [ ] Confirm accepted caller identity and dedicated scoped-grant composition;
      reject unscoped substitution.
- [ ] Confirm explicit provider selection and no sole-provider fallback.
- [ ] Confirm an immutable selected-contract evidence snapshot and complete
      ADR-117/118 intersection.
- [ ] Confirm generic runtime trust; reject a memory-specific trust pin.
- [ ] Confirm no nonce until a concrete replay boundary exists.
- [ ] Confirm same-process and private-storage language makes no containment
      claim.
- [ ] Confirm forget suppression precedes private cleanup.
- [ ] Confirm cleanup enumerates every historical provider/runtime/store
      recipient, including switched, deactivated, or uninstalled providers.
- [ ] Confirm Phase 1 makes no completed-deletion claim and clearly discloses
      shared-object residual bytes.
- [ ] Confirm incognito and ephemeral deny create/retrieve without provider
      invocation while separately authorized protective management remains
      possible without reveal.
- [ ] Confirm the provider retains no query in DB, FTS, logs, metrics, traces,
      errors, or temporary durable state.
- [ ] Confirm ADR-034 generic trace is not mistaken for the missing retrieval
      audit/use gate.
- [ ] Confirm no Core modification or ADR allocation is part of this revision.
- [ ] Record explicit boundary approval before any production activation.
