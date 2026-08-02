# Dynamic Model-Only Agent Run Feasibility

Date: 2026-07-12

Updated: 2026-08-01 for ADR-123 release-pin routing

Baselines:

- Current release verification: `acceptance/adr123-core-baseline.json`
- Historical feasibility snapshot: `acceptance/adr116-core-baseline.json` and
  Agentic Engine commit `cf5fd3972fa3b736a26e7dbcb59e31ff0ab44c30`

## Status

Design and feasibility evidence only. This document predates the accepted
ADR-123 sequential trusted-host contract; its no-go findings describe the Core
boundary available at the time and are not current release authority. This
document does not allocate an ADR, reserve a contract identity, authorize a
Core change, or make a dynamic provider production-eligible. The then-accepted
`agent.run.single_move.model_only.v1` provider, manifest, runtime artifacts,
schemas, authority, and external proof remain unchanged.

Historical-precedence note (2026-07-16): sections below that propose a Core
Move budget, fixed Core Move ceiling, mediated timeout, monotonic deadline, or
budget-bearing binding and authority are retained only as unadopted feasibility
input. ADR-116 as amended on 2026-07-16 governs: Move-limit policy, token/cost
accounting, time policy, and termination policy belong to the agentic-engine
plugin. Core retains mediation, exact binding and authority, durable lifecycle,
provenance, revocation, and strict inspection. The separate test-only callback
fixture is evidence for that boundary; it grants no production authority and
does not change the accepted single-Move provider.

## Recommendation

The smallest useful dynamic slice is feasible without putting a reasoning loop
in Core and without adding tools, memory, computer resources, nested agents,
background workers, recovery, or a generic capability invoker.

It is not implementable against the current public provider membrane. Core has
the necessary lower-level model invocation, Job/Run/Move, event, relation,
transaction, authority, runtime identity, and read primitives. It does not
have the profile-aware host operation that admits multiple engine-requested
model Moves under one finite Run, nor a strict multi-Move terminalization and
inspection contract.

Recommendation: **no-go for production implementation; go for a staged,
test-only Core contract proof once Core chooses to define the missing dynamic
operation.** No plugin workaround is acceptable.

## Product Boundary

This model-only dynamic profile is a **substrate conformance profile**. It
proves that a plugin-owned loop can request a dynamic number of host-mediated
model Moves under finite authority and strict provenance. It is not the Day 1
product agentic-engine profile and must not be presented as one.

Day 1 product acceptance requires three separate gates:

- a trusted-host/admin provider governing privileged host and administrative
  operations;
- a killable isolated plugin-runtime/process-host boundary around the selected
  agent provider, consistent with ADR-016; and
- a containment-guaranteed computer-resource provider governing isolated
  execution, termination, resource bounds, and cleanup only for workloads
  invoked through that computer-resource contract.

The trusted-host/admin and computer-resource providers remain independently
bound product roles. Neither substitutes for agent-provider runtime isolation.
Those boundaries, requests, authority scopes, lifecycle facts, and provenance
contracts are outside this model-only proof. Core must not infer them from the
model binding, plugin identity, local process, or handler signature.

This profile also returns only transient final text and has no continuation
checkpoint or recovery operation. After interruption, Core may inspect a
durable prefix but cannot resume the plugin loop or reconstruct its transient
history. It therefore cannot represent a restart-resilient product run.
Durable outputs, artifacts, checkpoints, continuation leases, and recovery are
separate future profiles and contracts.

## Smallest Behavioral Slice

One synchronous `agent.run` invocation has:

- one explicitly selected caller, agent provider, terminal model provider, and
  model id;
- one host-created Job and one host-created Run;
- an explicit application-service/CLI model-Move budget;
- an explicit application-service/CLI mediated-operation timeout from which
  Core derives one monotonic deadline;
- one restricted, thread-affine provider context for the handler lifetime;
- between one and the host maximum successful model Moves;
- one terminal model inference per admitted Move;
- transient plugin-owned prompt/history state only; and
- one plugin-selected terminal text result.

The engine performs a local loop:

```text
goal
-> build transient model request
-> invoke the one bound model role
-> parse plugin-private continue/final control output
-> either construct the next transient request or return the final result
```

The plugin may use a strict JSON control envelope inside model text, for
example `continue` versus `final`, but that envelope is a private strategy
format. It is not an `agent.engine.protocol`, a provider sidecar, a routing
contract, or durable data. Invalid control output fails the agent provider.

At least one model Move is required. The engine may stop after the first
response or continue while budget remains. The number of Moves is not selected
by the caller, model, manifest, execution-profile name, or Core algorithm.

## Ownership Boundary

### Plugin-Owned

- goal interpretation;
- prompt construction;
- transient model transcript and scratch state;
- parsing model text into `continue` or `final`;
- continuation and termination decisions;
- final text selection; and
- an optional local limit stricter than the host limit.

The local limit is defensive strategy only and never substitutes for host
authority or budget enforcement.

### Core-Owned

- command admission and request validation;
- explicit provider/model selection and immutable operation binding;
- contract, runtime identity, readiness, policy, and authority checks;
- explicit host-control-plane Move and mediated-timeout values, fixed Core hard
  limits, and one process-local monotonic deadline;
- every durable id and Job/Run/Move transition;
- bound model request validation and model-id injection;
- model provider invocation and sanitized callback results;
- callback lifetime, thread affinity, reentrancy denial, and revocation;
- per-Move intent, child facts, trace, relation, and terminal state;
- final outer trace and Job/Run terminalization;
- fixed failure closure and `outcome_unknown` handling; and
- fresh-process metadata-only inspection.

Core never decides whether another Move is useful. It only decides whether the
engine's next requested Move is authorized and admissible.

## Required Host Interaction Inventory

Classification:

1. already supported by a public or host-owned Core mechanism;
2. properly plugin-local; or
3. genuinely missing kernel-mediated behavior.

| Interaction | Class | Feasibility finding |
| --- | --- | --- |
| Apply trusted-origin command policy before lifecycle creation | 1 | Existing command policy and denial precedence suffice. |
| Admit a dynamic profile without changing v1 semantics | 3 | Current dedicated admission derives only the accepted single-Move requirement, binding, authority, and response. |
| Validate the text-only goal request | 1 | The current closed text-block shape suffices; no budget or routing field should be added to provider input. Reuse or versioning of its identity remains Core-owned. |
| Select exact caller, agent provider, model provider, and model id | 1 | Current ADR-116 explicit selection and no-default binding rules suffice. |
| Source exact Move and mediated-timeout values | 3 | Current binding and authority schemas contain no dynamic budget. Required application-service/CLI values must be checked against fixed Core hard limits and included exactly in binding and authority. |
| Verify runtime activation, handler readiness, terminal model class, manifest digests, and artifact revisions | 1 | Existing runtime loading and ADR-118 identity facts suffice as inputs. |
| Enforce the required `model.infer.v1` contract intersection for the bound model role | 3 | ADR-117/118 declarations and sidecars exist, but ADR-118 explicitly defers operation binding enforcement. The dynamic admission predicate must perform the exact scoped intersection. |
| Grant/revoke exact caller authority for the dynamic run | 3 | Existing scoped grants and grant lifecycle suffice, but the current agent scope is bound to the single-Move profile and binding. A dynamic budget-aware scope is required. |
| Grant/revoke exact agent-plugin authority for the leaf model | 1 | Existing `model.infer.authority_scope.v1` authority and revocation checks suffice. |
| Create and start one Job and one Run | 1 | Generic runtime services and atomic lifecycle events already support this. Dynamic initialization must not pre-create a Move. |
| Invoke a context-aware agent provider outside database transactions | 1 | The accepted handler/context loading boundary suffices. |
| Keep transient history and decide continue/final | 2 | This is the engine algorithm and must stay in the plugin. |
| Request the next bound model inference | 3 | The public method name and sanitized result shape exist, but its controller hard-codes exactly one attempt and one pre-created Move. Dynamic per-call Move admission is missing. |
| Allocate monotonically sequenced Moves | 1 | `RuntimeService` and the SQLite runtime store already create multiple Moves and assign sequence numbers. They are host internals, never plugin imports. |
| Validate the narrowed request, inject the bound model id, and reject route overrides | 1 | Existing ADR-116 request narrowing suffices unchanged. |
| Revalidate binding, runtime health, and both exact grants | 1 | Existing rederivation and coherent grant reads suffice. |
| Revalidate Move budget, monotonic deadline, and dynamic controller state | 3 | No current operation controller carries or enforces these dynamic limits. |
| Invoke the terminal model provider through the ordinary traced path | 1 | The strict child path is reusable. Same-plugin, composite, delegated, ambiguous, and unavailable model bindings remain rejected. |
| Record one intent and canonical child fact chain per Move | 1 | Existing event and strict model child primitives are reusable. Dynamic schemas must not reinterpret the accepted v1 profile fields. |
| Atomically relate and terminalize each successful Move before returning to the engine | 3 | Current success terminalization closes the only Move, Run, and Job together. A per-Move commit boundary is missing. |
| Return only a sanitized child result to the engine | 1 | `BoundModelInferenceInvocationResult` is sufficient; no provider identity or host preparation data is needed. |
| Validate a final text-only provider result | 1 | Existing closed text-block provider-result validation is reusable. |
| Synthesize a dynamic public response | 3 | The current response has exactly one `move_id`; dynamic semantics must not reinterpret it. |
| Atomically transition Run/Job and append an outer trace | 1 | Existing transaction, runtime-transition, and trace primitives suffice. |
| Validate and commit successful completion over one-or-more Moves | 3 | Current terminalization and fact validation require exactly one Move. |
| Close known dynamic failure without provider reinvocation | 3 | Closure must represent a completed Move prefix and an optional failed active Move. |
| Freeze/revoke one operation context and deny retained use | 1 | Existing thread-affine controller behavior is reusable. |
| Revoke a multi-use context on any fatal callback, deadline, or budget state | 3 | The current controller has only zero/one/second-attempt states. |
| Inspect the complete Run after restart | 3 | Runtime/event/relation read APIs exist, but `inspect_agent_run` and its fact validator require exactly one Move. A bounded strict multi-Move inspection projection is missing. |
| Keep goals, prompts, responses, and control output out of durable facts | 1 | Existing content-free metadata and persistence flags suffice. New budget/count facts must remain metadata-only. |

No interaction requires a plugin-visible Job/Run/Move mutator, generic event
appender, relation writer, database handle, provider registry, model selector,
generic capability invoker, or direct app/data-layer import.

## Missing Dynamic Operation

The provider-facing surface should preserve the existing narrow operation name
and result type under a new, profile-specific context. It must not change the
accepted v1 controller.

```python
class DynamicAgentRunOperationBindingContext:
    schema_version: int
    execution_profile: str
    binding_digest: str
    max_model_moves: int
    mediated_timeout_ms: int


class DynamicAgentRunProviderInvocationContext:
    @property
    def operation_binding_context(
        self,
    ) -> DynamicAgentRunOperationBindingContext: ...

    def invoke_bound_model_inference(
        self,
        payload: object,
    ) -> BoundModelInferenceInvocationResult: ...
```

The names above describe the required API shape; they do not reserve public
Python or contract identities. The callback accepts no provider id, plugin id,
model id, capability name, route, authority object, durable id, Move number,
budget override, deadline override, connection, or handler.

The immutable context exposes the exact `max_model_moves` and
`mediated_timeout_ms` values so the engine can stop cleanly. It does not expose
the private monotonic deadline or a mutable remaining-budget handle. The
engine can count its own successful calls; Core independently counts consumed
attempts and enforces the deadline.

### Caller

Only the selected context-aware agent handler receives the callback. The
original caller invokes the outer agent command and never receives the
provider context. Model providers receive the ordinary model inference
contract, not the agent context.

### Authority And Binding

Admission must derive one immutable binding containing:

- exact caller, agent provider/plugin/release, model provider/plugin/release,
  and model id;
- one terminal `model.infer` role;
- dynamic execution profile and runtime-requirement digest;
- exact accepted model contract package/sidecar intersection;
- exact `max_model_moves` and `mediated_timeout_ms` values supplied through the
  trusted application-service/CLI boundary;
- model authority digest; and
- a binding digest over all of the above metadata.

For the unreachable proof, the original caller's exact agent authority commits
to the exact binding, `max_model_moves`, and `mediated_timeout_ms`. The proof
has no ceiling, range, less-than-or-equal, wildcard, or subset grant matching.
A different proof budget pair requires a separately derived exact scope and
exact grant. The agent plugin's existing exact model authority is checked
independently before every child attempt. No grant is inferred from a handler
signature, manifest dependency, provider sidecar, or successful prior Move.

This exact-pair grant is a proof vector, not a production authority
recommendation. A future production contract may authorize a bounded envelope
if separately accepted. Even then, every operation must select exact Move and
timeout values within that authority, commit those exact values to its binding
digest, and repeat them in its durable metadata and inspection facts.

### Exact Selected-Model Contract Intersection

The selected model provider is eligible only when Core proves one exact
contract tuple across four independently sourced facts:

```text
steward plugin: ai.branespace.core.models
contract id: model.infer.v1
contract digest:
  sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391
```

The four sources are:

1. **Steward package:** the exact available ADR-117 package from the activated
   `ai.branespace.core.models` source contract, including capability,
   semantic-profile, request-schema, response-schema, and computed digest.
2. **Consumer requirement:** the activated agentic-engine manifest's exact
   `capabilities.contract_requirements` entry for required `model.infer`.
3. **Provider reference:** the selected model provider plugin's activated
   manifest reference on its provided `model.infer` capability.
4. **Runtime sidecar:** the exact selected provider id's published ADR-118
   sidecar from the sealed runtime generation.

The sidecar must identify the selected provider id, provider plugin id,
`model.infer` capability, activated provider-manifest digest, runtime artifact
revision, steward, contract id, and contract digest. Every value must match the
selected runtime descriptor, the provider's activated manifest, and the same
exact package tuple. A reference or sidecar from another provider, plugin,
capability, release, artifact revision, or runtime generation cannot satisfy
the intersection.

Core derives all four sources. The caller and agent provider supply none of
them through request data or metadata. Core proves the intersection from one
sealed runtime snapshot before lifecycle creation, commits the exact package
tuple and selected provider sidecar identity into the operation binding digest,
and rederives the same intersection before every Move and before finalization.
Missing, ambiguous, stale, malformed, or changed facts fail closed. Before
initialization they create no lifecycle; after initialization they close the
Run as failed when the durable outcome is known.

This is a concrete operation predicate, not global catalog validity, routing
precedence, semantic trust, or proof of provider behavior.

### Trusted Budget Source

The outer text request contains no budget. The dynamic provider context cannot
choose or override one. For the test-only first slice, the test-composed trusted
local CLI adapter requires both scalar values explicitly and passes them as
separate, typed application-service arguments:

```text
--max-model-moves <integer>
--mediated-timeout-ms <integer>
```

The corresponding authority grant/revoke operation requires the same exact
values. There are no defaults. The application service validates the values
before runtime loading, authority derivation, or lifecycle creation. The fixed
test-proof hard limits are:

- `1 <= max_model_moves <= 8`; and
- `1 <= mediated_timeout_ms <= 300_000`.

These constants and exact-pair grants bound the first proof; they are not
public contract identities, production defaults, or a recommendation for
production grant matching. Promotion must deliberately choose fixed Core hard
limits and an authority model. A bounded production authorization envelope is
permitted, but every admitted operation binding still records one exact
selected pair.

Token or monetary budgets are out of scope because the current model contract
does not expose trusted enforceable usage. The exact Move budget and mediated
deadline are sufficient to make host-mediated authority finite for this slice.

### Mediated-Operation Deadline

After successful lifecycle initialization and immediately before invoking the
agent handler, Core reads an injected monotonic clock once:

```text
started_monotonic_ns = monotonic_ns()
deadline_monotonic_ns =
    started_monotonic_ns + mediated_timeout_ms * 1_000_000
```

`deadline_monotonic_ns` is a private process-local enforcement value. It is
not exposed to plugin code, included in a digest, persisted, compared across
processes, or reconstructed after restart. The exact
`mediated_timeout_ms` input is included in binding, authority, Job/Move
metadata, failure closure, and inspection.

Core checks `monotonic_ns() < deadline_monotonic_ns`:

1. immediately before entering the agent handler;
2. before admitting every `invoke_bound_model_inference(...)` call;
3. immediately after the leaf model handler returns;
4. after per-Move durable terminalization and before returning a successful
   child result to the agent handler; and
5. after the agent handler returns and immediately before finalization.

Expiry permanently poisons and revokes the context. No later Move is admitted
and the parent cannot succeed. If expiry occurs while a model provider is
running, the already-started side effect cannot be undone. Core records and
relates every canonical child fact it can prove, closes the Run as failed when
the durable state is known, and returns `outcome_unknown` when commit/readback
certainty is unavailable.

This deadline bounds only mediated host authority. It cannot interrupt
in-process plugin code that neither calls Core nor returns, and it cannot
forcibly cancel an already-running in-process provider. Hard execution
termination is not required for this unreachable test-only proof.

Hard termination is required before any high-risk dynamic provider using this
shape is promoted as production-capable, unless a separate explicit
architecture decision accepts non-terminable execution and its operational
risk. Production handler termination requires a killable isolated
plugin-runtime/process-host boundary around the selected agent provider,
consistent with ADR-016. A computer-resource provider can terminate only the
workloads invoked through its own contract and does not terminate the agent
handler.

### State Transitions

#### Admission

All command, request, binding, contract, runtime, policy, and authority checks
complete before durable lifecycle creation. Denial creates no Job, Run, Move,
intent, model fact, relation, or trace.

#### Initialization

One transaction performs:

```text
Job: absent -> queued -> running
Run: absent -> queued -> running
Moves: none
```

The Job metadata records only fixed host-authored identity, binding, budget,
and false content-persistence facts.

#### Each Callback

The host controller performs, in order:

1. Under its lock, require active owner thread, no reentrancy, no in-flight
   call, no prior fatal state, unused Move budget, and an unexpired monotonic
   mediated-operation deadline.
2. Consume one callback attempt before validating provider payload.
3. Revalidate the exact runtime binding, contract intersection, caller grant,
   agent-plugin model grant, and operation revocation state.
4. In one transaction, create the next sequence Move and transition it from
   `pending` to `running` with fixed metadata.
5. Validate the narrowed request, inject the bound model id, and prepare the
   exact terminal model provider.
6. Record the Move/model intent, revalidate immediately before the provider
   side effect, and invoke through the ordinary strict model path.
7. Validate the durable child chain from storage rather than trusting captured
   in-memory facts.
8. Atomically create the five-participant
   `core.move.attempted_model_inference` relation and transition the Move to
   `completed` before exposing a successful response to the engine.

The relation type is already per-Move and can be reused unchanged if its exact
participant semantics remain unchanged. Every successful callback has exactly
one unique relation. Child facts and relation endpoints cannot be reused by a
later Move.

If the child result is known unsuccessful, Core closes the active Move, Run,
and Job as failed. A complete failed child fact chain still receives the
attempt relation; pre-provider failures have no fabricated child facts. The
controller becomes permanently poisoned even if provider code catches the
sanitized callback failure.

#### Successful Handler Return

The host freezes and revokes the context, validates the provider result, and
requires:

- at least one and no more than the maximum consumed callback attempts;
- every admitted Move completed and exactly sequenced from 1;
- one canonical, unique child chain and relation per Move;
- no active, failed, skipped, duplicate, foreign, or unaccounted Move;
- no controller violation, fatal callback state, or expired monotonic
  mediated-operation deadline; and
- unchanged binding, runtime identity, contract intersection, and grants.

One transaction records the outer `agent.run` trace and transitions Run and
Job from `running` to `completed`. A dynamic public response must identify the
Job and Run and may expose a host-authored final Move id/count, but it must not
reinterpret `agent.run.response.v1`'s single-Move semantics.

### Revocation And Retained Handles

The context is thread-affine and non-reentrant. Any cross-thread or reentrant
attempt poisons the operation without allocating a Move or calling a model.

Core revalidates both exact grants and the immutable runtime binding before
each Move and before final success. Revocation or drift prevents all later
host work and closes the Run as failed when the durable outcome is known.

Handler return, handler raise, budget overrun, deadline expiry, fatal child
failure, provenance failure, or outcome uncertainty freezes the controller and
replaces its host callback with a fixed denial. Calls through a retained
context are side-effect-free and cannot change the frozen snapshot.

The mediated-operation deadline bounds host-mediated authority, not Python CPU
execution. With an in-process synchronous handler, Core cannot forcibly stop
plugin code that neither calls Core nor returns. A callback that returns after
the deadline cannot produce parent success, and no later callback is admitted.
That limitation is accepted only for the unreachable proof. Production
promotion requires a killable isolated plugin-runtime/process-host boundary
around the agent provider, consistent with ADR-016, unless an explicit
architecture decision accepts non-terminable provider execution.

### Failure Closure

Known failures close once, without reinvoking either provider:

- zero model Moves;
- malformed provider request after an admitted Move;
- provider raise or invalid provider result;
- model authority denial, unavailable provider, provider failure, or invalid
  model response;
- Move budget overrun, deadline expiry, reentrancy, or cross-thread use;
- binding, runtime, contract-sidecar, or grant drift;
- malformed, missing, duplicate, contradictory, foreign, or reused child
  facts or relations; and
- per-Move or final terminalization failure with confirmed rollback.

Completed earlier Moves remain completed. If one Move is active, it transitions
to failed when safe. Run and Job transition to failed in the same terminal
transaction, with one fixed metadata-only failure-closure event identifying
the failure class, completed Move count, optional active Move sequence, and
which provenance stages were durably present. It stores no exception text,
prompt, output, control envelope, or provider body.

Commit-dispatch or terminal-readback uncertainty returns `outcome_unknown`,
revokes the context, performs no retry or guessed repair, and leaves the
durable prefix for inspection. This slice has no background recovery.

### Durable Provenance

Canonical successful provenance is:

```text
one Job
-> one Run
-> ordered Moves 1..K, where 1 <= K <= max_model_moves
-> for each Move: one intent, one model-started event, one model-terminal
   event, one model trace, and one five-participant relation
-> one outer agent trace
-> completed Run and Job
```

The binding digest and budget metadata are repeated where needed to prove that
all Moves belong to the same admitted operation. Inspection recomputes exact
authority and binding digests, validates strict event ordering and endpoint
uniqueness, and rejects gaps, duplicate sequences, extra Moves, mixed
providers/models/profiles, stale releases, contradictory terminal facts, or
content-persistence flags.

## Conceptual Dynamic Data Surfaces

These are closed conceptual contracts for feasibility review. They are not
Python APIs, schema ids, event ids, or reserved public identities. Promotion
must assign identities distinct from the accepted single-Move v1 response, Job
metadata, Move metadata, and failure-closure schemas. The existing v1 schemas
must not accept or reinterpret these fields.

### Dynamic Text Response

The successful outer response is specific to this model-only dynamic profile.
It is not the general `agent.run` output model. Conceptually it contains only:

- its future profile-specific schema marker;
- host-generated Job id and Run id;
- host-generated final Move id;
- host-authored completed Move count; and
- one or more transient text output blocks validated from the plugin's final
  provider result.

It has no generic result union, artifact field, file field, provider or model
selection, budget override, lifecycle mutation, tool result, memory value, or
raw model transcript. `final_move_id` identifies the last canonical completed
Move and `completed_move_count` must equal its contiguous sequence number.
Only durable completion permits response synthesis. Output text remains
transient and is not recoverable through metadata inspection after restart.
A completed Run whose response delivery is lost cannot recover its final text,
and an interrupted Run cannot recover plugin history or continue its loop.
This response is therefore unsuitable as a restart-resilient product result.

### Dynamic Job Metadata

The host-authored closed Job metadata concept contains:

- future profile-specific metadata marker;
- agent-run invocation id and original caller plugin id;
- selected agent provider/plugin plus activated manifest digest and runtime
  artifact revision;
- selected terminal model provider/plugin/model plus activated manifest digest
  and runtime artifact revision;
- exact model contract steward, contract id, and contract digest proven by the
  four-source intersection;
- dynamic execution profile, runtime-requirement digest, binding digest, exact
  caller-agent authority digest, and exact agent-plugin model authority digest;
- exact `max_model_moves` and `mediated_timeout_ms`; and
- `payload_persisted: false` and `response_data_persisted: false`.

It does not persist the process-local monotonic start or deadline, goal,
prompt, intermediate response, continuation decision, final output, artifact
reference, provider failure text, or exception data.

### Dynamic Move Metadata

Every Move receives one host-authored closed metadata concept containing:

- future profile-specific metadata marker;
- agent-run invocation id;
- host-assigned Move sequence and consumed callback ordinal, which must match;
- selected agent and model provider/plugin/model identities;
- selected provider activated manifest digests and runtime artifact revisions;
- exact model contract tuple;
- dynamic execution profile, binding digest, exact authority digests, and the
  exact operation budget pair; and
- false payload/response persistence flags.

The Move row owns its id, Run id, sequence, type, and state. Plugin code supplies
none of those values. Move metadata contains no request, response, control
output, artifact reference, or arbitrary plugin metadata.

### Dynamic Failure Closure

One host-authored closed failure concept represents a known terminal failure.
It contains:

- future profile-specific failure marker;
- invocation, Job, and Run ids;
- binding and both exact authority digests;
- exact Move and mediated-timeout values;
- consumed callback count and completed contiguous Move count;
- optional active/failed Move id and sequence;
- one fixed failure reason code;
- bounded booleans or counts for intent, child start, child terminal, child
  trace, per-Move relation, outer trace, and lifecycle terminal stages; and
- false payload/response persistence flags.

It never includes monotonic timestamps, exception text, provider bodies,
prompts, model outputs, control decisions, files, or artifacts. A failure after
completed Moves preserves that canonical prefix. Commit/readback uncertainty
does not fabricate this closure and remains `outcome_unknown`.

### Bounded Dynamic Inspection Result

Fresh-process metadata-only inspection accepts one Job id and returns a closed
result containing:

- canonical state: completed, failed, interrupted, invalid, or unavailable;
- sanitized reason and bounded validation errors;
- invocation, Job, Run, profile, binding, authority, exact contract tuple, and
  exact budget facts;
- observed, completed, failed, and consumed callback counts;
- outer trace and failure-closure identities when present; and
- an ordered tuple of bounded Move summaries.

Each Move summary contains only Move id, sequence, state, child invocation id,
intent/start/terminal/trace ids, relation id, and sanitized validation state.
The inspector queries at most the fixed hard Move limit plus one sentinel row.
More than eight Moves is structural invalidity; at most eight detailed Move
summaries are materialized, with explicit observed/omitted counts. Child-event
and relation queries use fixed per-Move cardinality limits plus one sentinel so
corrupt data cannot cause unbounded materialization.

The inspection result never returns request, response, goal, prompt, control
output, final text, artifact content, provider body, secret, connection value,
traceback, or runtime object.

## Artifact Boundary

This model-only profile is text-only. Its request, provider result, public
response, Job metadata, Move metadata, failure closure, and inspection result
contain no artifact fields, empty artifact lists, file paths, content objects,
or speculative artifact extension points.

A future artifact-capable profile is a separate contract. It must support zero
or more durable typed output references to artifact/version branes and exact
content objects. Arbitrary file bytes must never be embedded in agent-run
responses or lifecycle metadata. Artifact creation remains plugin-provided
through a separately and explicitly bound host contract, not Core-owned agent
behavior or a generic capability invoker.

Every returned artifact reference must have exact Run/Move production
provenance linking the admitted operation, producing Move, artifact/version
brane, and exact content object. A future run cannot claim successful artifact
production or synthesize a successful response until every returned reference
and every required provenance fact is durably committed, strictly validated,
and fresh-process inspectable. These are future boundary constraints, not
fields or behavior admitted into the current model-only proof.

## Operational Test-Only Core Proof

“Test-only Core contract proof” means a deliberately unreachable production
slice:

- normal runtime registration continues to reject the dynamic profile and its
  requirement;
- no installed or activated plugin can register an active dynamic provider;
- no production CLI, HTTP, Web Shell, generic capability invocation, or
  discovered-provider route can invoke it;
- no production manifest, provider sidecar, runtime artifact set, permission
  command, or public response surface claims dynamic eligibility;
- Core tests reach the application service only through explicit test
  composition using a deterministic agent fixture, deterministic terminal
  model fixture, injected monotonic clock, and explicit CLI-like
  `max_model_moves` and `mediated_timeout_ms` values; and
- the accepted external plugin release and
  `agent.run.single_move.model_only.v1` remain byte-for-byte and behaviorally
  unchanged.

The proof may add test-scoped factories, fakes, golden vectors, fault
injection, and contract-validation code. It must not add migrations, tables,
background workers, dormant production registration, a hidden feature flag,
or a second production command path.

### Promotion Criteria

Promotion is a separate explicit decision, not a consequence of passing Core
tests. It requires all of the following:

1. The complete Core acceptance matrix passes with deterministic clock and
   transaction fault injection.
2. Independent architecture, security, contract, and documentation review
   accepts exact public identities, field catalogs, hard limits, command
   admission, authority, lifecycle, provenance, and inspection semantics.
3. An exact ADR-117 package exists for the real dynamic provider membrane, and
   any required agent-provider sidecar policy is explicit.
4. Normal registration and public local CLI/application-service admission are
   enabled only by the reviewed promotion change.
5. The external agentic-engine fixture proves deployment-shaped discovery,
   installation, activation, exact grants, dynamic one-and-many-Move behavior,
   denial/failure/revocation/deadline cases, restart inspection, and content
   non-persistence against exact clean Core and plugin commits.
6. The full ADR-115/116 regression suite and forbidden-source audit pass with
   the accepted v1 provider unchanged.
7. Agent-handler hard termination is provided by a killable isolated
   plugin-runtime/process-host boundary around the agent provider, consistent
   with ADR-016, unless an explicit accepted architecture decision permits
   non-terminable provider execution.

Promotion of this substrate profile does not establish Day 1 product
acceptance. The product profile must separately prove its trusted-host/admin
binding, agent-provider runtime isolation, containment-guaranteed
computer-resource binding, and any durable output, checkpoint, artifact, or
recovery contracts it claims. Computer-resource containment applies only to
workloads invoked through that contract and does not replace provider-runtime
isolation.

### Deletion Criteria

Delete the test-only implementation and fixtures, leaving no dormant public
surface or reserved identity, if the proof shows any of the following:

- dynamic mediation requires plugin-visible lifecycle mutation, provider
  discovery, a generic capability invoker, or Core-owned continuation logic;
- exact binding, exact-value authority, deadline revocation, failure closure,
  or strict multi-Move provenance cannot be made fail-closed;
- the selected-model contract intersection cannot be proven from one sealed
  runtime generation;
- promotion review rejects the contract or no external consumer completes the
  gate.

Deletion needs no compatibility tombstone because the proof allocates no
accepted public identity and is unreachable from production.

## Acceptance Matrix

### Contract And Registration

- Normal runtime registration rejects the dynamic profile; only explicit test
  composition can reach the proof service.
- No production plugin, manifest, provider sidecar, runtime artifact set, CLI,
  HTTP route, or Web Shell surface advertises dynamic eligibility.
- Missing, duplicate, forged, unsupported, or stale test requirements fail the
  test-composed runtime contribution atomically.
- The accepted plugin continues to provide `agent.run`, require `model.infer`,
  and publish no agent-run sidecar until an exact ADR-117 package exists.
- Exact model contract requirement/reference/sidecar intersection is enforced
  for the selected bound model role.
- The test fixture contains only the proposed dynamic handler and private
  strategy/parser code; no tool, memory, workspace, computer, artifact, route,
  or provider-selection adapter is admitted.

### Admission And Authority

- Exact explicit caller, agent provider, model provider, model, profile, and
  budget binding succeeds.
- The application service and test CLI adapter require explicit
  `max_model_moves` and `mediated_timeout_ms`; missing values and values outside
  `1..8` or `1..300_000` fail before lifecycle creation.
- Authority matches only the exact budget pair; a grant for another pair does
  not authorize the operation.
- Missing/ambiguous/default/caller-payload/provider-payload selections fail
  before lifecycle creation.
- Same-plugin, composite, delegated, downstream-requiring, low-risk, inactive,
  handler-missing, or contract-incompatible model providers fail closed.
- Missing or revoked caller agent authority and agent-plugin model authority
  fail before the relevant side effect.
- Manifest, artifact revision, sidecar, binding, model, budget, or grant drift
  requires new exact admission and cannot revive old authority.

### Dynamic Behavior

- Engine terminates successfully after one Move.
- Engine continues and terminates successfully after more than one Move.
- Different model outputs cause different Move counts under the same binding
  and budget, proving the count is plugin-decided rather than Core-planned.
- The maximum allowed Move completes successfully when the engine returns
  final output without another callback.
- A `continue` decision at the maximum closes as budget exhaustion without an
  additional model call.
- Zero calls, an attempted call beyond the maximum, invalid control output,
  invalid final provider result, handler raise, cross-thread use, and
  reentrancy all fail canonically.

### Child Invocation And Failure

- Every admitted callback routes only to the bound terminal model and injects
  the bound model id.
- Provider/model/route/budget/deadline overrides are rejected before provider
  work and consume or poison the attempt according to the closed contract.
- Model denial, unavailable handler, provider failure, invalid response, and
  malformed request close the Run and prevent later Moves.
- Revocation after intent but before model side effect prevents the side
  effect.
- Revocation between successful Moves prevents the next Move.
- Revocation after the last Move but before finalization prevents parent
  success.
- Deadline before callback, during returned child work, and before finalization
  fails closed; no post-deadline child is admitted.
- Fake-monotonic-clock tests prove checks before handler entry, before each
  callback, after each model return, after per-Move commit, and before final
  terminalization.

### Lifecycle And Provenance

- Initialization creates one running Job and Run and no Move.
- Each callback creates exactly one next-sequence Move.
- A successful callback does not return until its Move and relation are
  durably complete.
- Fresh-process inspection proves every sequence, child chain, relation,
  binding, budget, outer trace, and terminal transition.
- More than eight observed Moves is structural invalidity and inspection
  materialization remains bounded to eight summaries plus sentinel counts.
- Missing, duplicate, malformed, reordered, foreign, reused, extra, or
  contradictory Move/child/relation facts fail strict inspection.
- Relation, trace, Move terminal, Run terminal, and Job terminal write failures
  never reinvoke either provider.
- Confirmed rollback permits only contract-defined failure closure;
  unconfirmed commit/readback is `outcome_unknown` with no retry.
- Failed run inspection preserves completed-prefix Moves and identifies at
  most one failed or interrupted active Move.

### Lifetime, Restart, And Content

- Handler return/raise and every fatal controller state revoke the context.
- Retained context use is denied in-process and after handler completion with
  no new Move, event, relation, trace, or model call.
- Restart exposes canonical completed, failed, interrupted, invalid, and
  unavailable classifications without loading content.
- Restart does not recover final text, transient history, continuation state,
  or a resumable handler; the profile makes no restart-resilient product-run
  claim.
- Unique goal, prompt, intermediate response, control-envelope, final output,
  provider error, secret, connection value, and traceback markers are absent
  from SQLite, events, relations, traces, diagnostics, and Core logs.
- Complete forbidden-source audit rejects direct Core app/data-layer imports,
  provider identity, discovery, defaults, routing metadata, durable mutation,
  generic capability invocation, context retention, logging, and telemetry.

### Regression

- The complete ADR-115/116 external suite still passes against its exact
  immutable baselines.
- `agent.run.single_move.model_only.v1` retains exact one-call, one-Move,
  binding, authority, response, failure, and provenance semantics.
- Composite `model.infer` remains one-hop and contains no Job/Run/Move behavior.
- No one-Move/two-Move/N-Move profile ladder, generic role API, tool path,
  memory path, nested agent path, worker, lease, retry, or recovery behavior is
  introduced.
- No current-profile response, metadata, closure, or inspection schema accepts
  the dynamic conceptual fields.
- No artifact field or arbitrary file byte appears anywhere in the model-only
  profile.
- No test or document presents the substrate conformance profile as the Day 1
  product agentic-engine profile.

## Go/No-Go

**Plugin substrate strategy feasibility: go.** The continuation parser,
transient history, prompt construction, and termination loop are properly
plugin-local and straightforward to prove with fakes once the host context
exists. This does not establish a Day 1 product profile.

**Implementation against current Core: no-go.** Reusing the current callback
twice would intentionally poison ADR-116, and importing Core runtime services
would violate the plugin membrane.

**Smallest Core proof needed before plugin implementation:** one unreachable
test-composed proof of a prospective dynamic profile that leaves v1 untouched
and demonstrates:

1. profile-aware exact binding with required application-service/CLI Move and
   mediated-timeout values, fixed proof hard limits, exact-value authority, and
   the four-source model contract intersection;
2. a multi-use, operation-scoped implementation of
   `context.invoke_bound_model_inference(payload)` where every admitted call is
   one host-created, atomically proven Move;
3. monotonic deadline checks before/after mediated callbacks and before
   finalization, with no false claim of in-process hard termination;
4. distinct conceptual dynamic response, Job metadata, Move metadata, failure
   closure, and bounded inspection surfaces;
5. dynamic finalization and fixed failure closure over an ordered Move prefix;
6. unified revocation and retained-handle denial; and
7. strict bounded multi-Move fresh-process inspection.

That is one concrete agent-runtime consumer boundary, not a generic capability
API or speculative role framework. Core should allocate identities and decide
governance only after reviewing this feasibility evidence.

Even a successful proof remains non-resumable and text-transient. Product
implementation waits for separately accepted trusted-host/admin binding,
agent-provider runtime isolation, containment-guaranteed computer-resource
binding, durable-output/artifact, checkpoint, and recovery contracts
appropriate to the product profile.

## Remaining Open Questions

These questions do not block the feasibility conclusion, but they must be
closed before promotion:

1. **Public identity and stewardship:** Core must choose the dynamic profile,
   request/result/response, metadata, failure, inspection, event, and any
   runtime-requirement identities and steward. This document reserves none.
2. **Public admission command:** Core must decide whether a reviewed
   profile-aware form of the existing dedicated local command can admit the
   dynamic profile or whether a distinct versioned command is required. The v1
   command semantics cannot be silently widened.
3. **Production hard limits and authority envelope:** the proof fixes 8 Moves,
   300,000 ms, and exact-pair grants. Promotion must explicitly retain or
   replace both constants and choose whether durable authority remains exact or
   uses a bounded envelope. In either case, each operation binding records the
   exact selected pair; values cannot come from the plugin or request.
4. **Failure vocabulary:** promotion must fix reason codes and precedence for
   deadline expiry, budget exhaustion, completed-prefix failure, contract
   drift, and per-Move/final terminalization uncertainty.
5. **Agent contract package and sidecar policy:** an exact ADR-117 package for
   the dynamic provider membrane and the required agent-provider ADR-118
   sidecar behavior must be decided before active registration.
6. **Production termination mechanism:** hard termination is required for
   normal high-risk production promotion. Review must define a killable
   isolated plugin-runtime/process-host boundary around the agent provider,
   consistent with ADR-016, or explicitly accept non-terminable provider
   execution through an architecture decision.
7. **Day 1 product contracts:** trusted-host/admin authority, agent-provider
   runtime isolation, computer-resource workload containment, durable
   outputs/artifacts, checkpoints, and recovery require separate product
   gates or contracts. Their exact boundaries are not defined here.
