# Branespace Default Memory Plugin — Phase 2 Boundary Design

- Status: **current design record; design-only; no implementation or production authority**
- Revision date: 2026-07-15
- Phase 1 baseline: `db508cc58138c77d0308823f0c3370a94e9daf79`
- Core baseline and final evidence reviewed: `70afaa51b1c61060aae5be770c3adf88325ee661`
- Architecture decision, runtime facet, public identity, or schema allocation: none

Every operation, capability, contract, handler, event, relation, receipt, state,
and method label below is descriptive and provisional. This pass fixes ownership,
invariants, stop-lines, and acceptance conditions. It does not choose an SDK or
runtime-facet shape.

`CORE_BASELINE` is pinned to the exact Core revision above. Phase 1 remains a
historical record against its original Core pin. This documentation transition
does not grant implementation or production authority.

## 1. Decision

Production remains **NO-GO**. Phase 2 separates two production gates.

**Gate A — useful semantic-memory slice**

```text
explicit create
-> canonical object/brane/relation/event materialization
-> policy-filtered projection delivery
-> ordered memory-item-ID text lookup
-> canonical bounded preview
-> permanent semantic forget
```

Gate A makes no physical-erasure claim. It is not blocked on relation
retirement, object unlink, SQLite page sanitation, journal residue cleanup,
VFS/temp-file inventory, `VACUUM`, or forensic cleanup. It is blocked until a
cross-plugin Core boundary review resolves:

1. lawful selection and execution of one plugin-owned memory operation handler,
   independent host validation/commit of its closed fact proposal, and lawful
   plugin-owned post-commit coordination;
2. mediated operational access by each selected projection/search provider to
   that provider plugin's own ADR-013 private database; and
3. default-provider database-integrity conformance on Core's validated
   rollback-journal `DELETE` baseline; any provider that actually opts into a
   different journal mode needs its own reviewed integrity profile, and WAL
   additionally requires a fixed SQLite runtime plus concurrency proof.

**Gate B — physical local deletion and sanitation**

Gate B adds canonical disassociation, guarded object disposition, sanitation of
each selected provider plugin's ADR-013 database, every provider-declared
logical store/generation, and every governed physical database incarnation and
mode-applicable rollback-journal or WAL/SHM/temp artifact. It also adds retry/
recovery and same-lineage non-resurrection. `local_delete` remains absent until
the generic destruction substrates and selected-backend sanitation profile are
proven.

This pass does not:

- implement or extend Phase 1's test-only retrieval contract proof;
- modify Core, request a Core change, or propose/allocate an ADR;
- make ADR-117 package data executable;
- change the existing scoped-permission record, store, service, or digest;
- freeze a runtime facet, operation identity, contract identity, handler
  signature, or schema;
- activate either production gate; or
- design automatic capture, extraction, consolidation, decay, model use,
  prompt/context contribution, conversation behavior, or agent integration.

## 2. Ownership And Invariants

### 2.1 Ownership

| Concern | Owner | Boundary |
| --- | --- | --- |
| Explicit-memory semantics | Selected memory plugin's operation handler | May decline or propose the bounded memory topology/facts; receives no canonical write handle |
| Generic admission and commit | Host orchestration using Core's generic services | Validates host-owned policy/authority and generic fact invariants, allocates durable identities, commits, and reconstructs success; does not interpret memory meaning |
| Post-commit memory coordination | Plugin-owned memory operation code, placement unresolved | Constructs the memory projection payload and is the real consumer of declared projection/search requirements whose providers the host binds explicitly; Core and the shell do not acquire this behavior |
| Canonical substrate | Core generic object, brane, relation, event, and transaction services | Persists generic durable facts without owning memory topology or lifecycle |
| Projection delivery | Separately bound projection provider | Performs real dedupe and projection mutation, then returns a narrowly bounded acknowledgement |
| Retrieval and ranking | Separately bound search provider | Owns tokenization, matching, ranking, tie-breaking, FTS/index schema, and caches |
| Provider private storage | Each selected provider plugin, within host data-layer custody | Owns its private implementation schema, tables, projections, logical stores, and generations; the host data layer owns path custody and the Branespace-managed migration ledger |
| Custody lineage | Memory plugin semantics plus each provider's private inventory | Canonical/provider-binding lineage identifies every provider that may have received data; provider-local store/generation labels enumerate that provider's own projections |
| Preview | Plugin-owned memory operation code under fresh host gates | Validates ordered IDs against canonical facts and reveals canonical bytes, never provider snippets |
| Semantic forget | Memory plugin | Commits permanent suppression first, then coordinates provider-local logical purge |
| Physical local deletion | Memory plugin plus generic destruction substrate and backend-specific sanitation | Entire operation remains unavailable in Gate A |
| Global scope privacy | Host policy | Independent conjunctive gate; never replaced by memory lifecycle state |
| Direct surface | Trusted intent, explicit references, and rendering only | Honest initiator of a typed operation; never owns memory topology, provider selection, or durable mutation |

There is no explicit-create provider followed by a memory adapter. One explicitly
selected plugin-owned memory operation handler performs the only plugin-specific
create decision and returns a closed result. Projection and search remain
separately bound providers because they perform independent mutation and ranking
work. The same plugin release may satisfy more than one binding, but each role is
still explicit.

Core must not acquire memory topology, lifecycle, search, ranking, preview,
forgetting, deletion, or projection-payload logic. ADR-117 packages and Markdown
remain non-executable evidence. A shell cannot fill the missing executable
boundary, and Core must not directly import plugin source.

### 2.2 Canonical truth, projections, and assertions

| Layer | Examples | Truth status |
| --- | --- | --- |
| Generic canonical facts | Content-addressed object, brane, typed relations, append-only events | Canonical durable substrate |
| Plugin-stewarded memory meaning | Item/content/scope/provenance topology, materialization, suppression | Canonical meaning expressed as generic facts and owned by the memory plugin |
| Provider-owned projections | FTS rows, tokens, rank state, delivery dedupe, lifecycle read model | Derived, private, and rebuildable |
| Provider assertions | Search order, delivery acknowledgement, purge acknowledgement | Bounded claims; never canonical truth by themselves |

No mandatory assertion taxonomy, confidence, score, usage, decay,
contradiction, provider-internal derivation, snippet, or ranking field crosses
Gate A. No field is added without an identified consumer and safety need.

### 2.3 Permanent invariants

1. Memory is independent of agent engines and conversation implementations.
2. There are no direct plugin imports, registry discovery, hidden prompt
   mutation, ambient participation, retained host context, cross-plugin private
   table access, or generic capability invoker.
3. Multiple strategies coexist only through exact explicit bindings or an
   ordered middleware contract that independently admits composition.
4. Existing scoped permissions are reused byte-for-byte and semantically
   unchanged. A grant is one conjunctive input, not binding, trust, lifecycle,
   reveal, or commit authority.
5. ADR-117 packages and ADR-118 sidecars are identity evidence only. They do not
   execute semantics, select a provider, grant authority, or prove conformance.
6. Generic runtime trust is required. Same-process locality and a plugin-private
   database are not sandbox enforcement.
7. Scope policy, memory lifecycle, reveal policy, permission, binding, runtime
   trust, and backend state are independent fail-closed facts.
8. Incognito or ephemeral policy that forbids durability rejects before object
   creation or provider disclosure. Missing policy is denial.
9. Errors, traces, receipts, events, and inspection are metadata-only and never
   echo memory/query text, raw content, secrets, or provider error payloads.
10. No plugin result is canonical or successful until independently validated
    and committed by the host through generic canonical services.
11. No delivery acknowledgement proves indexing correctness, and no search
    result bypasses canonical preview checks.
12. Model use is absent. Any future use requires a separate `model.infer`
    binding and pre-egress lineage review.
13. Gate A is local-first: projection/search content remains in the selected
    local provider plugin's ADR-013 database and preview hands bytes only to a
    trusted local surface. Sync, sharing, remote providers, exports, and other
    egress require separately reviewed authority and lineage.

## 3. Gate-A Boundary Semantics

### 3.1 Explicit creation: one handler, one closed proposal

The trusted surface supplies exact literal text, one explicit scope, optional
bounded source references, and honest initiator/origin provenance. Host
admission validates the trusted origin, source references and bounds, exact
scope, current global policy, non-incognito/non-ephemeral durability policy,
unchanged scoped permission, exact selected plugin/runtime/binding, and generic
runtime trust **before literal text crosses the plugin boundary**. Any missing
or unknown gate denies dispatch. The host then passes one immutable bounded
request to the exact selected active plugin-owned memory operation handler.
There is no fictitious caller plugin, create-provider hop, materialization
callback, canonical store handle, registry, path, transaction, or reusable host
authority.

The handler has independent feature behavior: it may decline, or it may choose
the plugin-stewarded memory topology and generic fact intents needed to
materialize the explicit memory. Its result is a closed union whose descriptive
alternatives are:

- `declined`, with at most a bounded non-content reason; or
- `materialization/fact proposal`, containing the exact proposed literal
  envelope and a bounded, closed set of generic fact intents with only
  proposal-local references plus exact immutable scope/source anchors copied
  from the admitted request; no other external references are allowed.

Those labels and their wire shape are not frozen. The proposal cannot assign
host-owned object/brane/relation/event identities or contain receipts, grants,
policy decisions, bindings, routes, runtime authority, lifecycle outcomes, or
provider projections. It cannot add or alter the accepted scope or source
references. It is data, not authority, commit, or success.

After the handler returns, its operation authority ends and the host freezes the
result. Independent host validation must then:

1. enforce the closed union, bounds, and rejection of extra or authority-bearing
   fields;
2. prove literal text, scope, and source-reference fidelity to the admitted
   request, including exact whitespace and Unicode;
3. recheck the selected handler plugin/runtime/binding, trusted origin, generic
   runtime trust, unchanged scoped permission, current global scope policy, and
   non-incognito/non-ephemeral durability policy;
4. validate only generic proposal properties: bounded counts and sizes,
   proposal-local reference closure, identifier stewardship where a generic
   admitted mechanism exists, content identity/integrity, graph referential
   integrity, event/transaction rules, and absence of caller-assigned durable
   identities; and
5. allocate host-owned identities, attach host-authored authority/provenance
   evidence to the handler-proposed generic fact graph, and commit using generic
   object/brane/relation/event services.

The host does **not** decide whether the topology is good memory semantics. That
meaning remains plugin-owned. If generic stewardship or fact-proposal validation
cannot be performed without teaching Core memory meaning, Gate A remains
blocked.

The smallest useful semantic outcome is one item brane, one exact
content-addressed object, item-to-content and item-to-scope relations, explicit
source references when present, provenance, and a metadata-only materialization
fact. These are requirements, not allocated type/relation/event names. Trusted
provenance binds the initiator/origin, accepted-request digest, selected handler
plugin/runtime/binding, permission/policy evidence, source references, proposal
digest, and committed generic identities without copying memory text into
metadata.

An object may be written before the atomic graph transaction. If the graph
transaction fails, an unreferenced content-addressed object may remain under
ADR-088's object-first precedent. It is non-canonical memory, is never delivered
or revealed, and is disclosed as retained local residue. Gate A claims no
physical deletion.

Success is reconstructed only from fresh committed generic facts. Decline,
malformed output, validation failure, policy/permission denial, handler failure,
graph failure, or uncertain commit produces no success and no projection call.
Commit uncertainty is inspected; it never causes blind redispatch.

There is no demonstrated need for an in-handler materialization callback.

### 3.2 The unresolved post-commit placement

After canonical commit, plugin-owned memory code must construct the projection
payload and request its exact declared projection requirement as that
capability's real consumer. Host mediation resolves the explicit provider
binding, applies generic security gates, and dispatches the exact call. The
plugin receives no registry or generic invoker, and Core must not learn how
memory facts become a projection payload or when memory lifecycle permits
delivery.

The exact Core baseline has no accepted runtime boundary that both executes
the selected plugin-owned operation handler and lawfully resumes plugin-owned
coordination after independent host commit. This is part of the same Gate-A
placement blocker. It must not be replaced by:

- a callback giving the handler in-flight canonical mutation authority;
- a retained host context or generic invoker;
- a Core-owned memory application service;
- shell-owned orchestration;
- direct plugin import; or
- ambient event/outbox participation.

The post-commit phase is not a second selected memory semantic participant,
provider, or adapter. The same selected memory plugin remains the feature owner,
with fresh host-authored commit evidence and no retained authority. Invocation,
control transfer, and operation lifetime remain unresolved cross-plugin review
questions.

Cross-plugin review must choose the smallest genuinely generic substrate, if
one is justified. This document fixes only behavioral and security properties;
it selects no executable or runtime-facet shape.

### 3.3 Projection delivery and exact acknowledgement

Projection delivery starts only after canonical materialization is confirmed.
For one item and one explicitly bound provider, host mediation freshly checks
global scope policy, permanent suppression, unchanged scoped permission, exact
provider/runtime/contract binding, generic runtime trust, reveal/locality
policy, content integrity, and generic canonical reachability.

Plugin-owned memory coordination supplies only the exact canonical item, scope,
content-object identity and size, materialization-provenance reference,
integrity-checked JSON-compatible literal envelope, payload digest,
reproducible delivery key, and provider-declared logical store/generation
labels admitted for that call. Raw bytes, scores, snippets, taxonomy,
confidence, usage, decay, contradiction, and provider derivation do not cross
this boundary.

The delivery key is derived from stable canonical item/object/materialization
facts, exact payload digest, exact provider/runtime/contract binding, and the
provider's logical store/generation labels. Mutable policy-decision identity is
not part of the key. Fresh policy may deny retry; a changed admitted payload
gets a different digest/key. The provider handles an exact duplicate key in the
same private transaction as its projection update.

The provider acknowledgement is exactly one of:

```text
committed
already_committed
```

and echoes the exact delivery key, payload digest, and logical generation.
`already_committed` is valid only for an exact replay. Unknown, partial,
mismatched, malformed, or provider-error results are not acknowledgements.

A durable host receipt is written only after the bound handler returns a
matching acknowledgement. Its complete positive claim is:

> The host delivered the exact policy-filtered payload to the explicitly bound
> provider handler and received the matching acknowledgement.

The metadata-only receipt binds the delivery key/payload digest; canonical
item, object, and materialization references; exact consumer/provider/runtime/
contract binding; provider logical store/generation labels; fresh policy,
permission, lifecycle, reveal/locality, and runtime-trust observations; and the
returned acknowledgement.

It does **not** prove row contents, semantic indexing correctness, tokenization,
searchability, coverage, recall, rank quality, hidden-copy absence, physical
store identity, intra-plugin isolation, or provider honesty.

If the provider commits but the acknowledgement or receipt is lost, no positive
receipt exists. A later retry may recompute the exact key after fresh gates and
receive `already_committed`. Until then the state is pending/unknown and is not
receipt-qualified for preview, even though the provider may contain data.

There is no durable per-item pre-dispatch exposure intent. It has no independent
consumer: cleanup over-includes every provider and provider-local logical store/
generation whose registered custody interval overlaps the item's eligibility
interval; execution fencing terminates in-flight calls; and only the receipt
proves the exact completed call. A future asynchronous scheduler could justify
an outbox, but none exists in Gate A.

Provider/store/generation labels within one plugin are logical custody,
dedupe, and recovery provenance. They are not separate files, ACL domains, or
host-enforced isolation. Before a provider-local generation may receive memory
content, durable provider-level roster provenance and the provider's durable
private logical inventory must establish its binding and logical lifetime as
part of the cleanup roster. Each selected provider owns the complete inventory
of its own logical stores/generations in its ADR-013 private database.

The item's eligibility interval starts at materialization commit. New admission
ends at suppression commit, while any call admitted before the suppression
fence remains included until it terminates. A provider/logical-generation
custody interval starts with durable registration before its first content
dispatch and ends with durable retirement; it is open while unretired. Missing
or unknown interval endpoints over-include the provider/generation and keep
cleanup pending rather than exclude possible custody.

Replacement, migration, rebuild, or multi-provider operation cannot claim
cleanup completeness unless the canonical/provider-binding lineage and every
participating provider's private inventory are complete. The persistence shape
of those custody facts remains provisional.

### 3.4 Ordered memory-item-ID text lookup and canonical preview

The narrow contract description is **ordered memory-item IDs from bounded text
lookup**. No capability or contract identity is allocated in this pass.

The request contains bounded query text, one explicit scope brane identity, and
one positive capped limit. The response contains only a bounded ordered list of
unique canonical memory-item identities. The provider's order is the retrieval/
ranking result. The host never sorts useful results by opaque item identity.

No score, candidate identity, snippet, content, taxonomy, confidence, usage,
decay, contradiction, readiness, or coverage claim crosses the search
boundary. An empty list means only that the selected provider returned no IDs;
it does not prove complete coverage.

For every returned identity, canonical preview freshly checks the matching
delivery receipt, canonical generic facts interpreted by plugin-owned memory
logic, requested scope, permanent suppression, global privacy policy, unchanged
scoped permission, runtime trust, reveal authority, object integrity, and
output bounds. It reads canonical object bytes, never provider snippets or
private rows.

Preview holds a bounded suppression-serialized reveal lease and rechecks
suppression immediately before final trusted-local byte handoff. Suppression
revokes any reveal not yet handed off. The full provider order is preserved; if
one selected result cannot be validated, this first contract fails closed
rather than silently changing ranking semantics.

Search and preview do not compile model context, mutate a prompt, append a
conversation message, invoke an agent, or call `model.infer`.

### 3.5 Semantic forget: suppression first, cleanup second

Semantic forget begins by committing one durable plugin-stewarded suppression
fact. That commit is the linearization point and the first durable effect. Its
metadata-only provenance binds the item, explicit request, initiator/origin,
scope, valid materialization reference, and current permission/policy evidence.

From that point, all new delivery, retry, repopulation, rebuild, search,
preview, reveal, and future context effects reject the item. Missing, stale,
malformed, or unreadable suppression state fails closed. A provider, receipt,
later permissive global policy, or projection cannot reactivate the item.

Suppression shares admission fencing with delivery and reveal. It closes new
admission and commits before waiting for already-admitted provider calls or
reveal leases to drain. A late acknowledgement may be recorded as factual
metadata, but cannot restore eligibility. Restart rereads canonical suppression
before any delivery, rebuild, search, or reveal.

Provider-local logical purge then runs across every overlapping provider and
every logical store/generation in that provider's private inventory. A purge
acknowledgement claims only that the provider removed or already lacked its
active logical representation. Missing provider, missing/corrupt inventory,
unknown call outcome, busy database, or incomplete purge leaves cleanup
pending/unknown while suppression remains effective.

The user-visible states are separate:

- **suppression effective** — the permanent semantic “forgotten” promise; and
- **logical projection cleanup** — complete, pending, or unknown per provider
  and logical generation.

Forget retains the item brane, relations, materialization history, and content
object. It does not retire relations, unlink bytes, sanitize SQLite pages, or
claim deletion. The same text can be remembered only as a new item; the old
item remains suppressed.

Global scope privacy is a separate policy plane. Suppression does not rewrite
global privacy, and later global permission cannot undo item suppression.
`local_delete` is not an alias for forget and may not degrade silently to it.

### 3.6 Honest private-storage boundary

ADR-013 assigns one optional private SQLite database to each canonical plugin
identity. The selected projection/search provider plugin owns its database
schema, tables, projection rows, and internal store/generation inventory. A
logical provider/store/generation label inside that plugin is provenance, not a
host-enforced security compartment or necessarily a separate file.

At Core `70afaa51b1c61060aae5be770c3adf88325ee661`, canonical writable
connections and ADR-013 plugin migration connections share a configuration
helper that requests rollback-journal `DELETE`, verifies SQLite reported
exactly `DELETE`, and closes/fails on configuration error. Read-only connections
retain normal SQLite locking instead of using an immutable shortcut. This is a
validated data-layer default, but the plugin path/migration helper remains an
activation-time schema boundary. It does not give a runtime provider an
operational database session, and the current invocation context exposes no
private-database facet. A provider must not infer the application home, accept a
caller-authored pathname, retain a migration connection, discover another
plugin's database, or use another plugin's tables.

The missing generic property is host-mediated operational access by the
currently selected plugin to that same plugin's ADR-013 private database for
one bounded call. It must not expose the raw app-home path or expand mediated
authority to another plugin database. The mediated session/operation ends on
return, cancellation, binding/runtime drift, revocation, or failure.

This scopes only the API authority the host chooses to mediate. Trusted
same-process Python may still use ordinary language/runtime/OS facilities to
attempt ambient filesystem access. Operation scoping is capability hygiene and
auditable least authority, not containment. Generic runtime trust and process/
OS assumptions remain explicit prerequisites. No raw-connection, callback,
session, or runtime-facet shape is frozen before cross-plugin review.

## 4. Core Evidence And Exact Remaining Gaps

### 4.1 Classification at Core `70afaa51…`

| Interaction | Classification | Consequence |
| --- | --- | --- |
| Command origin/admission and separation of surface authority from capability policy | Already supported generic substrate | Reusable evidence; does not itself select a plugin-owned memory operation handler |
| ADR-034 synchronous bounded provider invocation for a real caller plugin | Already supported generic substrate | Reusable for separately bound projection and search providers only |
| Existing scoped-permission record/store/service/digest | Already supported generic substrate | Reused unchanged for every mediated operation |
| ADR-117 closed-schema machinery and ADR-118 runtime sidecars | Already supported inert evidence | Cannot execute memory semantics, select handlers, or grant authority |
| Object put and generic brane/relation/event transaction services | Already supported internal substrate | Generic persistence pieces exist, but are not an admitted plugin operation/fact-proposal SDK |
| Validated rollback-journal `DELETE` connection configuration | Already supported data-layer substrate | Core and ADR-013 migration writable connections request and verify `DELETE` and fail closed on mismatch; this is not runtime provider-database access |
| ADR-013 private database path and migration ledger | Already supported activation substrate | Establishes one database per plugin, migration-time access, and the validated default above, not runtime operational access |
| Create decline/topology/fact decision, provenance mapping, projection payload, preview interpretation, lifecycle fold, and suppression semantics | Plugin-local memory behavior | Must execute in selected memory-plugin code, never Core or shell code |
| Projection schema/mutation/dedupe and search tokenization/matching/ranking/tie-break | Provider-plugin-local behavior | Lives in each selected provider's ADR-013 private database and code |
| Logical store/generation inventory | Provider-plugin-local provenance | Does not prove host isolation or physical file identity |
| Typed selection/execution of plugin-owned memory operation code, generic fact-proposal membrane/commit, and lawful post-commit plugin continuation | Genuinely missing mediated boundary | Gate-A blocker; no identity, signature, schema, facet, ADR, or Core request is proposed here |
| Runtime operational access to the selected provider plugin's own ADR-013 database | Genuinely missing generic substrate | Gate-A blocker; activation migrations and ambient path access are not substitutes |
| Relation retirement/current reachability, complete object-root proof, shared reference/unlink barrier, and guarded unlink | Genuinely missing generic destruction substrate | Gate-B blocker only |
| Physical sanitation of a provider backend | Backend-specific conformance, not a generic Core contract | Gate-B blocker only; Appendix A covers the default SQLite/FTS provider |

### 4.2 Required properties of the unresolved Gate-A boundaries

No public schema is allocated, but review must resolve every property below.

| Property | Plugin operation/fact-commit boundary | Provider-private database boundary |
| --- | --- | --- |
| Exact identity | Selected active plugin, runtime generation, typed operation selection, request/origin, and handler result; public operation/facet names pending | Selected provider's canonical plugin identity and its host-resolved ADR-013 database identity; internal store/generation labels are logical only |
| Authority | Handler receives immutable input and may only return data; host alone validates/allocates/commits; plugin-owned continuation may request only declared requirements through exact host-resolved bindings and receives no invoker | Mediated read/write only to the selected plugin's own database for the admitted operation; no other-plugin database or path expansion |
| Scope | One typed operation, one request, bounded proposal, bounded canonical transaction, and exact downstream bindings | One provider invocation/maintenance action and one plugin-owned database |
| Lifetime | No handler authority survives return; any lawful post-commit continuation receives fresh host-authored evidence rather than retained context | Session/operation bounded; no retained migration/runtime handle |
| Revocation | Before dispatch and commit on binding/runtime/trust/permission/policy/origin drift, cancellation, timeout, or suppression | On return, cancellation, timeout, binding/runtime drift, provider disablement, trust loss, or database identity/state mismatch |
| Failure | Decline or any malformed/unknown/denied result creates no success and starts no projection; uncertain commit is inspected, never guessed | Busy/corrupt/schema-drift/outcome-unknown state fails closed; no search, receipt, cleanup completion, or retry success is inferred |
| Provenance | Host-authored origin/request digest, selected plugin/runtime/binding, permission/policy/trust evidence, proposal digest, committed identities, and result; content excluded from metadata | Provider plugin/database identity, operation, schema/migration/build state, logical generation, transaction outcome, and revocation/failure evidence |
| Containment claim | None beyond mediated authority; trusted in-process code is not sandboxed | None beyond mediated API authority; ordinary same-process filesystem access remains a runtime-trust assumption |

The operation boundary also needs an honest post-commit control transfer. It
must let plugin-owned memory behavior coordinate projection without retaining a
canonical write handle or making Core, the shell, an ambient listener, or an
ADR-117 document the feature owner. That exact composition question is left to
cross-plugin boundary review.

### 4.3 Gate-B security stop-lines, without provisional schemas

Gate B remains blocked until generic substrates prove all of the following:

- durable relation retirement/disassociation and an authoritative fresh
  current-reachability view;
- complete enumeration of every canonical object root, including open
  reference-creation work;
- one coordination barrier shared by every reference creator and guarded
  unlink operation;
- guarded exact-object unlink with postcondition verification and honest
  shared/unknown-retention outcomes;
- complete enumeration of every selected provider plugin and every current,
  retired, replacement, migration, rebuild, and maintenance logical store or
  generation in that plugin's ADR-013 database, plus every governed physical
  database incarnation and mode-applicable rollback-journal, WAL/SHM, or temp
  artifact that could contain the item;
- retry/recovery that never guesses reachability, purge, sanitation, unlink, or
  outcome-unknown state; and
- completion evidence that prevents same-lineage resurrection across restart,
  rebuild, rebind, provider replacement, and late acknowledgement.

No Gate-B identity or wire schema is proposed here. These are security
stop-lines, not implementation authority.

## 5. Staged Production Gates

### 5.1 Gate A entry criteria

Gate A may be reconsidered only after cross-plugin boundary review and separate
implementation authority prove:

1. one lawful explicit selection/execution boundary for the plugin-owned memory
   operation handler, independent generic proposal validation/commit, and
   plugin-owned post-commit coordination;
2. an honest direct initiator and real active memory-plugin consumer for the
   separately bound projection/search calls, with no fictitious plugin;
3. closed create output, exact request/source fidelity, host-owned durable
   identities/provenance, and success reconstructed only from committed facts;
4. operation-scoped mediated access to each selected provider plugin's own
   ADR-013 database, with no ambient path used as authority;
5. default-provider Gate-A database integrity under Appendix A.2, including use
   and verification of Core's rollback-journal `DELETE` default on every future
   runtime connection; an actual WAL provider additionally needs a fixed SQLite
   runtime and concurrency-conformance proof;
6. provider-level custody lineage and complete provider-owned logical store/
   generation inventories before those generations can receive content;
7. exact policy-filtered delivery, idempotent provider mutation, exact
   acknowledgement validation, and receipt-loss reconciliation without a
   durable pre-dispatch intent;
8. ordered unique item-ID text lookup with provider ranking preserved and
   canonical fail-closed preview under a revocable reveal lease;
9. permanent suppression as forget's first durable effect, quiescence of old
   calls, provider-local logical purge, restart recovery, and non-resurrection;
10. independent global privacy and memory lifecycle gates, including
    fail-closed incognito, ephemeral, reveal, retention, and permission
    behavior;
11. unchanged existing scoped permissions and metadata-only diagnostics; and
12. conformance with no direct imports, discovery, generic invoker, retained
    context, prompt/context, conversation, agent, or model path.

Gate A does not depend on any Gate-B physical-disposition or sanitation
criterion. Basic database integrity is nevertheless a Gate-A provider
requirement.

### 5.2 Gate B entry criteria

`local_delete` remains unregistered, unadvertised, and unavailable until a
separate review proves:

1. every Gate-B generic stop-line in Section 4.3;
2. suppression-first admission closure and quiescence of all old projection and
   reveal work;
3. complete logical purge across every known provider plugin's ADR-013 database
   and every provider-declared logical store/generation;
4. selected-backend physical sanitation conformance, kept outside generic
   memory/Core contracts;
5. crash-safe retry/recovery for missing, moved, corrupt, busy, and
   outcome-unknown resources; and
6. bounded completion evidence that separately reports suppression, logical
   cleanup, canonical disassociation, object disposition, physical sanitation,
   retained shared/unknown bytes, and excluded copies.

Unknown state remains suppressed and incomplete. Shared or unproven canonical
bytes are retained and disclosed, never destroyed to make another owner lose
data. No result claims erasure from backups, snapshots, exports, replicas, OS
swap, process memory, storage-controller remapping, or malicious copies.

## 6. Privacy Threat Model

### 6.1 Assets and trust boundaries

Assets are literal memory text, scope/source associations, canonical object and
graph facts, suppression state, projection rows/tokens, query text, delivery and
custody provenance, and deletion evidence.

Relevant boundaries are trusted surface to selected memory operation handler;
handler result to independent host validation/commit; canonical facts to the
policy-filtered projection provider; provider code to its ADR-013 database;
search IDs to canonical preview; and governed local storage to explicitly
excluded backups/OS/media copies.

The host, Core generic services, local OS account, selected trusted plugin
runtimes, and configured provider backends are in the trusted computing base.
Same-process plugins are not mutually sandboxed. Provider acknowledgement is a
claim, so canonical validation and backend conformance remain separate controls.

### 6.2 Threats and controls

| Threat | Required control | Fail-closed outcome |
| --- | --- | --- |
| Incognito/ephemeral text crosses or becomes durable | Check durability policy before handler dispatch, then recheck before object write and provider disclosure | No plugin disclosure, object, proposal commit, delivery, or content-bearing trace |
| Plugin smuggles authority or durable IDs in a proposal | Closed result, reject extra/authority fields, host allocation and generic validation | No canonical commit or success |
| Core begins interpreting memory topology | Plugin owns semantic proposal; Core validates only generic authority/graph/transaction invariants | Boundary review remains blocked |
| Projection receives stale or over-broad content | Fresh policy/lifecycle/permission/binding/trust/object checks and exact payload digest | No call and no receipt |
| Lost acknowledgement is misreported as indexed | Receipt only after exact matching acknowledgement | Pending/unknown; fail preview qualification |
| Provider returns useful IDs in opaque-ID order or with snippets | Provider ranking preserved; IDs-only response; canonical preview | Reject malformed response; reveal no provider content |
| Forget races delivery or reveal | Suppression-first shared admission fence and revocable reveal lease | Suppression effective; late metadata cannot reactivate |
| Later global policy reactivates forgotten item | Global privacy and item lifecycle are independent conjunctive gates | Suppression remains permanent |
| Provider replacement/rebuild resurrects an item | Canonical suppression checked before delivery/rebuild plus complete custody lineage | Rebuild/rebind blocked or cleanup incomplete |
| Private DB handle is mistaken for sandboxing | Generic runtime trust plus honest same-process threat statement | No containment claim; provider is ineligible and fails closed |
| Corrupt/busy SQLite state is treated as absence | Transactional state and bounded integrity/schema checks | Search/receipt/cleanup completion unavailable |
| Physical residue is called deletion during Gate A | Separate Gate B operation and backend sanitation proof | Only “forgotten”/logical cleanup may be reported |

Diagnostics, receipts, and provenance remain metadata-only. Any unknown policy,
suppression, binding, runtime, database, custody, or commit state denies content
reveal and prevents a positive completion claim.

## 7. Acceptance Matrix

### 7.1 Gate A

| ID | Criterion | Required result |
| --- | --- | --- |
| A01 | Core evidence | Every Core claim resolves against exact baseline `70afaa51b1c61060aae5be770c3adf88325ee661`, which is also recorded in `CORE_BASELINE` |
| A02 | Single create handler | One selected plugin-owned handler returns only decline or a bounded materialization/fact proposal; no create provider/adapter hop or callback |
| A03 | Ownership | Memory semantics and post-commit coordination stay in plugin-owned executable code; Core, ADR-117 data, and shell contain none |
| A04 | Placement | Cross-plugin review admits a lawful operation/fact-commit/post-commit boundary; until then Gate A is blocked |
| A05 | Independent host commit | Host checks request fidelity, authority/policy, and generic fact invariants, allocates durable IDs, and commits without interpreting memory semantics |
| A06 | Honest caller | Direct surface is initiator only; selected memory plugin is the real consumer for separately bound projection/search capabilities |
| A07 | Private DB ownership | Each selected provider owns its ADR-013 database; the mediated API grants no other-plugin access and makes no sandbox claim |
| A08 | Logical identities | Provider/store/generation labels are provenance/dedupe/custody lineage, not host-enforced intra-plugin isolation |
| A09 | Database integrity | Every default-provider runtime connection uses and verifies Core's rollback-journal `DELETE` policy and passes basic schema/transaction/integrity checks; any actual WAL provider also proves fixed-runtime and concurrency conformance |
| A10 | Canonical success | Only fresh committed object/brane/relation/event facts produce success; orphan objects remain non-canonical and disclosed |
| A11 | Projection admission | Delivery follows fresh policy, suppression, permission, binding, trust, reveal/locality, and object checks |
| A12 | No exposure intent | No durable per-item pre-dispatch intent is used for delivery, audit, cleanup, or call termination |
| A13 | Exact acknowledgement | Receipt proves exact delivery plus matching `committed` or exact-replay `already_committed` only |
| A14 | Receipt limits | Receipt claims no indexing correctness, searchability, coverage, recall, ranking, hidden-copy absence, or physical identity |
| A15 | Search shape | Bounded query/scope/limit returns unique ordered canonical item IDs only |
| A16 | Rank preservation | Host does not sort useful results by opaque ID or reveal provider snippets |
| A17 | Canonical preview | Every ID is freshly validated under a suppression-serialized reveal lease before bounded byte handoff |
| A18 | Suppression first | Durable suppression immediately blocks new delivery, rebuild, search, preview, and reveal; cleanup drains afterward |
| A19 | Forget semantics | Canonical facts/bytes remain; product says forgotten/logically cleaned, never deleted or sanitized |
| A20 | Complete logical cleanup | Every overlapping selected provider and every provider-owned logical store/generation is purged or cleanup stays pending/unknown |
| A21 | Policy separation | Later global policy cannot reactivate suppression; suppression does not rewrite global privacy |
| A22 | Scoped permissions | Existing permission record/store/service/digest are unchanged and rechecked conjunctively |
| A23 | No ambient feature path | No direct import, discovery, generic invoker, retained host context, prompt/context, conversation, agent, or model path |
| A24 | Gate isolation | No Gate-A row depends on relation retirement, object unlink, physical SQLite sanitation, `VACUUM`, VFS/temp inventory, or forensic cleanup |

### 7.2 Gate B

| ID | Criterion | Required result |
| --- | --- | --- |
| B01 | Surface absence | `local_delete` is not registered, advertised, or accepted while any Gate-B row is unproven |
| B02 | Suppression first | Deletion begins with the same permanent suppression and admission fence as forget |
| B03 | Canonical disassociation | Relation retirement/current reachability is explicit and never inferred from row deletion |
| B04 | Root completeness | Unknown, truncated, malformed, or open-reference state retains bytes and blocks completion |
| B05 | Shared-object safety | Shared/unknown objects remain and retained scope is disclosed |
| B06 | Guarded unlink | Every reference creator and unlink participates in one proven coordination boundary |
| B07 | Complete provider custody | Each selected provider plugin's ADR-013 database, every current/retired/replacement/migration/rebuild/maintenance logical store/generation, and every governed physical incarnation/artifact are assessed |
| B08 | Backend sanitation | Selected provider passes its physical sanitation profile; no SQLite rule becomes generic memory/Core law |
| B09 | Recovery | Busy, missing, moved, corrupt, or outcome-unknown work remains suppressed, pending, and retryable |
| B10 | Non-resurrection | Same-lineage replay, restart, rebuild, rebind, replacement, and late ack cannot restore a suppressed item |
| B11 | Honest completion | Evidence separates suppression, logical cleanup, disassociation, object disposition, sanitation, retained data, and exclusions |

## 8. Recommendation

- **GO** to continue cross-plugin boundary review against exact Core baseline
  `70afaa51b1c61060aae5be770c3adf88325ee661`.
- **NO-GO** to implement Gate A until the plugin-owned operation/fact-commit/
  post-commit boundary and provider-private runtime database boundary pass
  cross-plugin review, and the default provider passes Gate-A integrity.
- **NO-GO** to make Gate A depend on Gate B's physical-destruction work.
- **NO-GO** to expose `local_delete` until all Gate-B stop-lines and selected
  backend sanitation requirements are proven.
- **NO-GO** to implement the Phase 1 test-only retrieval proof, freeze
  provisional identities/shapes, modify Core, or propose an ADR in this pass.
- **NO-GO** for automatic capture, extraction, consolidation, model use,
  context compilation, conversation integration, prompt mutation, or agent
  integration.

The next action is cross-plugin boundary review. This document supplies no
implementation or production authority.

## Appendix A — Default SQLite/FTS Provider Conformance And Threat Model

This appendix applies only to a future default provider that uses its own
ADR-013 SQLite database with FTS5. Its basic integrity profile is a Gate-A
provider requirement; its physical-sanitation profile is Gate B. Neither is a
generic memory or Core contract, and another backend may prove a different
provider-specific profile.

At exact Core baseline `70afaa51b1c61060aae5be770c3adf88325ee661`, the
data-layer default is **validated rollback-journal `DELETE`**. The shared
writable-connection configurator requests `DELETE`, verifies the mode SQLite
actually returned, and fails/closes on mismatch or setup error. Core uses it for
canonical writable connections and ADR-013 plugin migration connections. Tests
also prove conversion of a closed recoverable WAL database without committed
data loss and fail-closed handling when a WAL-to-`DELETE` transition is locked.

That Core change does not supply the unresolved runtime provider-database
boundary. Every future default-provider runtime connection must apply and
verify the same `DELETE` policy before Gate-A use. SQLite version and compile
options remain runtime/provider evidence, not part of the Git commit identity.

### A.1 Ownership and non-containment

Each selected provider plugin owns the private implementation schema,
projection/FTS tables, dedupe and ranking state, logical stores/generations, and
lifecycle read models in its one ADR-013 database. The host data layer owns the
database-path custody and Branespace-managed migration ledger; plugin migration
SQL may not alter that ledger. A provider's logical store or generation is not
necessarily a separate file or security boundary.

The host-owned ADR-013 path helper and mediated operation scope do not sandbox
trusted in-process Python. They limit and may audit only authority exercised
through the mediated API; they neither detect nor prevent ambient Python/OS
access to accessible files.

### A.2 Gate-A basic database integrity

Before the default provider may serve Gate A, it must prove all of the
following:

1. **Validated default journal mode.** Every future writable runtime connection
   requests rollback-journal `DELETE`, verifies the returned mode is exactly
   `DELETE`, and closes/fails on refusal, lock, unknown response, or later mode
   drift. The provider may not switch the connection to WAL or another mode.
   Read-only access retains SQLite's live locking rather than using an immutable
   shortcut.
2. **Non-default journal modes require separate proof.** A provider that
   actually chooses WAL is not the default provider and, before activation,
   must supply both an explicit WAL-reset-fixed SQLite runtime and a reviewed
   concurrency-conformance proof. Any other journal mode likewise needs its own
   reviewed integrity and sanitation profile; unknown mode is ineligible.
3. **Schema identity.** Current declared migration paths and checksums reconcile
   exactly with the Branespace-managed ADR-013 ledger, and current provider
   schema/FTS invariants match the admitted release. Historical ledger rows keep
   their original application provenance; they need not claim the current
   release. Unknown, divergent, or partial migration blocks delivery and search.
4. **Transactional correctness.** Projection mutation, delivery-key dedupe,
   acknowledgement state, suppression read model, and search-visible state use
   transactions whose outcome is known before a positive acknowledgement.
5. **Bounded integrity checks.** Activation-time migration reconciliation
   completes without importing or starting provider runtime code. After
   activation, before Gate-A provider readiness, and again after crash recovery,
   bounded open/schema/provider-declared integrity checks pass. Corrupt,
   malformed, busy-without-bounded-retry, or outcome-unknown state fails closed.
6. **No false absence.** Database errors never become empty search results,
   `already_committed`, purge success, or cleanup completion.

This section protects operational correctness, not physical erasure. It does
not require `secure_delete`, FTS5 secure-delete, exclusive sanitation,
`VACUUM`, journal/VFS/temp inventory, or forensic-negative evidence for Gate A.
WAL checkpoint conformance is irrelevant to a database whose actual mode is
validated `DELETE`.

### A.3 Gate-B physical sanitation

Before the default provider may report physical sanitation:

1. **Pinned backend profile.** Record and verify SQLite version/compile options,
   FTS5, selected VFS, actual journal mode and relevant mode history, temp
   policy, provider schema, and migration identity. Mode drift or unexplained
   historical artifacts block completion.
2. **Secure configuration from first content mutation.** Set and verify SQLite
   core `PRAGMA secure_delete=ON` on every content-mutating connection before
   update/delete, conservatively from the first content mutation. Set persistent
   FTS5 `secure-delete=1` before first FTS content and verify it after every
   migration. Enabling either only at deletion time cannot repair unknown
   earlier residue; such a database remains Gate-B-ineligible even if Gate A is
   operationally correct.
3. **Exact physical database identity.** Bind sanitation to an embedded
   database marker plus no-follow filesystem identity. Reject replacement,
   movement, symlink substitution, unexpected attachment/extension, or identity
   drift. This physical fingerprint is distinct from logical store/generation
   provenance.
4. **Exclusive quiescence.** Stop delivery, search, rebuild, migration,
   maintenance, and every other connection. Hold one provider-owned sanitation
   lease until handles are closed and filesystem evidence is collected.
5. **Logical purge first.** Remove every provider-declared representation keyed
   by item identity, including FTS content/index and auxiliary rows.
6. **Journal-mode-specific maintenance.** Apply exactly one verified branch:

   - For Core's validated rollback-journal `DELETE` mode, no WAL checkpoint is
     required or meaningful. Under exclusive quiescence, finish the logical
     purge, reject or recover any hot rollback/super/statement journal, run a
     full `VACUUM`, revalidate `DELETE` on that connection, close it, and verify
     the rollback-journal outcome required by the pinned VFS profile.
   - Only a provider database whose admitted sanitation state actually uses WAL
     or contains admitted live content-bearing WAL state requires a successful
     truncating checkpoint before `VACUUM`, a full `VACUUM`, and a second
     successful truncating checkpoint, plus WAL/SHM evidence. Busy or partial
     checkpoint work remains pending. The WAL provider must already have passed
     the fixed-runtime and concurrency proof in A.2. A completed historical
     conversion to validated `DELETE` with no remaining WAL state stays on the
     `DELETE` branch.
   - Any other journal mode, unexplained mode transition, or stale sidecar not
     covered by the admitted profile blocks completion pending a separately
     reviewed branch. The implementation never guesses a cleanup procedure.

7. **VFS/temp inventory.** Use a governed maintenance temp location and inspect
   the main database plus every recognized rollback/super/statement journal,
   WAL, SHM, TEMP database, transient index, and `VACUUM` file before and after.
   Only artifacts applicable to the verified mode/history get a positive
   expected-state rule; an unexpected artifact blocks completion rather than
   creating an unconditional WAL-checkpoint requirement.
8. **Negative verification.** Run integrity and provider representation-key
   queries, close handles, and verify every mode-applicable governed journal,
   WAL/SHM, and temp artifact has the exact absent/truncated/sanitized state
   required by its admitted profile. A zeroed header with retained page bodies
   is not absence unless the reviewed profile proves those bodies irrelevant.
9. **Bounded evidence.** Bind the result to the provider plugin, exact physical
   database identity, logical inventory revision, item, schema/build/VFS
   profile, actual journal-mode branch/history, file inventory, purge/`VACUUM`
   outcomes, any applicable WAL checkpoint outcomes, and exclusions. It makes
   no SSD, backup, forensic, swap, or process-memory claim.

These requirements are based on SQLite's documentation for
[`journal_mode`](https://www.sqlite.org/pragma.html#pragma_journal_mode),
[`secure_delete` and checkpoints](https://www.sqlite.org/pragma.html),
[FTS5 `secure-delete`](https://www.sqlite.org/fts5.html#the_secure_delete_configuration_option),
[`VACUUM`](https://www.sqlite.org/lang_vacuum.html), the
[WAL-reset bug](https://www.sqlite.org/wal.html#the_wal_reset_bug), and
[temporary files](https://www.sqlite.org/tempfiles.html).

### A.4 Backend threat model

**Assets:** literal projection text and reconstructable tokens; scope/source
associations; main/freelist pages; mode-applicable rollback journals, WAL/SHM,
and temp files; logical inventory; physical database identity; and sanitation
evidence.

**Assumptions:** the local account, OS, process composition, selected plugin
runtime, SQLite library, and VFS are trusted for the claimed profile. Every
connection permitted by that trusted backend profile is known and quiesced;
any unknown, unaccounted, or live connection blocks sanitation completion.
Backups, exports, replicas, snapshots, swap, crash dumps, malicious copies,
controller remapping, and process memory are excluded.

| Failure or attacker story | Control | Residual boundary |
| --- | --- | --- |
| A non-default WAL provider hits the WAL-reset race | WAL provider only: explicit fixed SQLite runtime plus reviewed concurrency conformance before activation | Unknown build or concurrency regime makes that WAL provider ineligible |
| Busy/corrupt state is reported as empty or committed | Transactional outcomes plus bounded schema/integrity checks | Provider unavailable; no positive receipt/search/cleanup claim |
| Deleted FTS terms remain queryable | FTS5 secure-delete from first mutation plus keyed negative verification | Does not alone prove raw-file absence |
| Freed main pages retain text | SQLite core `PRAGMA secure_delete=ON`, full `VACUUM`, integrity/file checks | Storage remapping and forensic copies excluded |
| A validated `DELETE` database retains a hot or stale rollback journal | Live locking, exclusive quiescence, hot-journal recovery/rejection, `VACUUM`, close, and mode-specific inventory | Unexpected journal/VFS state blocks completion; no WAL checkpoint is invented |
| A provider that actually uses WAL retains prior pages | WAL-only pre/post truncating checkpoints, `VACUUM`, WAL/SHM inventory, fixed runtime, and concurrency proof | Busy checkpoint or unexpected WAL/VFS state blocks completion |
| Journal mode drifts or an unexplained sidecar appears | Verify actual mode/history and dispatch only the reviewed sanitation branch | Unknown mode/artifact remains suppressed and incomplete |
| `VACUUM` spills text to unknown temp path | Pinned VFS/temp profile and governed temp location | Unknown artifacts block completion |
| Concurrent delivery recreates purged data | Suppression first, admission closure, quiescence, sanitation lease | Trusted provider bypass remains non-conformance |
| Path is swapped during sanitation | Embedded marker, no-follow identity, before/after checks | Same-user malicious interference is not contained |
| Old provider database incarnation or logical generation is omitted | Canonical provider custody plus complete provider-owned logical/physical inventory | Missing/corrupt lineage keeps cleanup incomplete |
| Restart rebuilds from canonical bytes | Permanent suppression before delivery/rebuild | Excluded external copies remain outside claim |

### A.5 Severity calibration

- **Critical:** false completed deletion while retaining broadly recoverable
  governed plaintext or systematically bypassing suppression.
- **High:** recoverable item text/tokens in a governed active database or
  mode-applicable rollback-journal, WAL/SHM, or known temp artifact after a
  positive sanitation claim; or corruption that fabricates successful
  delivery/search/cleanup state.
- **Medium:** safe unavailability or incomplete cleanup whose recovery evidence
  is wrong enough to require operator repair, without false success or reveal.
- **Low:** metadata-only diagnostics or cleanup-efficiency defects that expose
  no content, cannot reactivate an item, and cannot fabricate completion.

The default provider is Gate-A-ineligible when validated rollback-journal
`DELETE`, schema, transaction outcome, or basic integrity is unknown. A
non-default WAL provider is additionally ineligible without its fixed runtime
and concurrency proof. Gate B is ineligible when any applicable mode/history,
build/VFS/temp, secure-deletion, physical-identity, quiescence, purge,
`VACUUM`, negative-verification, or evidence condition is unknown; checkpoint
evidence is required only by the admitted WAL branch.

## Sources Reviewed

Core was read only at exact evidence revision
`70afaa51b1c61060aae5be770c3adf88325ee661`, whose parent is the previously
reviewed `ec13156926164922ad0b42b2cdce408e085ce6c8`. The exact change and its
focused tests were verified before this documentation transition. Reviewed
material includes:

- `AGENTS.md`, `BRANESPACE_PROJECT_BLUEPRINT.md`, `README.md`, and the ADR
  register;
- ADR-002, ADR-004, ADR-010, ADR-013, ADR-023, ADR-028, ADR-034, ADR-040,
  ADR-064, ADR-065, ADR-088, ADR-095, ADR-097, ADR-103, ADR-105, ADR-116,
  ADR-117, and ADR-118;
- `branespace/app/services/plugin_runtime/commands.py`;
- `branespace/app/services/capability_invocations/queries.py`;
- `branespace/app/services/runtime_connection_context/queries.py`;
- `branespace/app/services/plugins/commands.py`;
- `branespace/data_layer/sqlite/database/manager.py`;
- `branespace/data_layer/sqlite/plugins/migrations.py`;
- `branespace/kernel/domain/capability_contracts.py`; and
- generic object, brane, relation, event, and transaction services/adapters;
  plus the database, plugin-migration, permission-inspection, and concurrent
  agent-invocation regression tests changed by the Core commit.
