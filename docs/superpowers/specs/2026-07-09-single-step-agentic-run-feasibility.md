# Durable Single-Step Agentic Run Feasibility

Date: 2026-07-09

Updated: 2026-07-10 for ADR-116 implementation and external acceptance

## Status

Implemented as the distinct bounded `agent.run` external acceptance candidate
for ADR-116. Production eligibility remains pending review of the immutable
external commit. `acceptance/adr116-core-baseline.json` is the sole Core pin and
requires a checkout clean including untracked files.

ADR-115 explicitly classifies composite `model.infer` as a bounded model-like
transformation. It may perform one host-bound downstream model inference. It
must not create or transition Jobs, Runs, or Moves and must not perform agentic
planning, tools, retries, or loops.

ADR-116 adds the separate host-owned lifecycle without exposing a free-form
runtime handle. No plugin workaround, direct app/data-layer import, table, run
brane, generic event recorder, or generic capability API was added.

## ADR-115 Result

The production composite provider may remain active only as this operation:

```text
explicit primary and downstream model provider selection
-> exact primary authority for the original caller
-> exact downstream authority for the original caller and delegator
-> one host-recorded delegation intent
-> exactly one bound downstream model call
-> one exact child trace
-> one parent terminal model event
-> one atomic validated three-participant relation
```

Its runtime registration must:

- classify the provider as `composite_model` / `delegated`;
- use `connection_type_id=None`;
- declare `model.infer.composite.single_hop.v1` through
  `declare_model_inference_downstream_requirement(...)`;
- keep `requires: ["model.infer"]` in the manifest;
- call only `context.invoke_bound_model_inference(payload)`;
- fail the parent for every non-successful child result.

None of those behaviors grants durable agent execution authority.

## ADR-116 Result

The production manifest now provides high-risk `agent.run`, requires
`model.infer`, and registers the distinct context-aware provider
`ai.branespace.core.agentic_engine.agent_run`. Runtime registration declares:

```python
registration.declare_agent_run_model_requirement(
    provider_id="ai.branespace.core.agentic_engine.agent_run",
    execution_profile="agent.run.single_move.model_only.v1",
)
```

The handler accepts only `agent.run.request.v1`, maps its goal blocks to the
narrowed model input, calls
`context.invoke_bound_model_inference(payload)` exactly once, and returns only
`agent.run.provider_result.v1`. The callback payload has no model, provider,
plugin, capability, route, authority, lifecycle, or durable-id field. The
handler does not inspect or retain the context.

Core owns and enforces:

- explicit agent provider, leaf model provider, and model selection;
- the exact composed caller `agent.run` scope and independent plugin leaf-model
  scope;
- one Job, one Run, one sequence-1 Move, and one accepted callback attempt;
- all ids, lifecycle writes, terminal failure precedence, and revocation;
- model intent and the canonical five-participant Move/model relation;
- content-free durable metadata and strict fresh-process inspection.

The four earlier design questions are closed by ADR-116: commit uncertainty is
`outcome_unknown`; the dedicated composed grant is the complete caller grant;
agent strategy/direct-egress classes are host-derived profile constants; and
successful output remains transient and may be unavailable after delivery
failure or restart.

## External Acceptance

The external suite stages the production project and deployment fixture in a
real source catalog, completes CLI install/enable/activation, grants the exact
two required scopes, and verifies:

- one successful model-only Move and one leaf provider invocation;
- canonical success with nine lifecycle events and one five-participant
  Move/model relation, as classified by strict inspection;
- `bound_model_failed` and `bound_model_response_invalid` canonical failures;
- both exact authority revocations and zero/two callback-attempt failures;
- agent provider failure and invalid provider result;
- relation-write failure without provider reinvocation;
- post-handler retained-context denial without late host work;
- malformed child facts rejected without a relation;
- same-plugin and composite-model binding rejection before lifecycle creation;
- missing caller authority denial before lifecycle creation or model work;
- a fresh process loading the same plugin/home and reading the same canonical
  completed facts;
- absence of unique goal, output, and raw failure markers from SQLite;
- an exact three-file staged runtime package with no legacy route, model,
  workspace, max-step, memory, tool, or computer-resource adapter module;
- the complete forbidden-source audit for imports, ambient authority, routing,
  persistence, logging, telemetry, and downstream identity.

ADR-118 release `0.1.2` retains only the `model.infer.v1` provider identity
sidecar and adds the exact matching consumer contract requirement for the
plugin's required `model.infer` capability. No `agent.run` or engine-protocol
sidecar and no dynamic-role implementation exists pending Core's two-membrane
engine contract. This declarative compatibility change alters no single-move
routing, binding, lifecycle, or execution semantics. Sidecar enforcement
remains deferred.

The commit-pinned result on 2026-07-11 is `63 tests`, `OK`.

## Explicit Non-Goals

The accepted v1 provider still must not:

- add Job, Run, or Move behavior to `model.infer`;
- copy or activate the scratch agent loop;
- add a second model call, retry, background continuation, or configurable
  step count;
- add model-selected tool execution;
- persist prompts, model output, tool arguments, tool results, or secrets in
  runtime metadata;
- infer authority from a context-aware handler signature;
- accept free-form runtime payloads or plugin-supplied durable ids;
- add a generic `context.invoke_capability(...)` operation;
- add tables, migrations, a run brane, HTTP mutation, or Web Shell controls.

The implementation remains one bounded model-only Move. Tools, retries,
cancellation, workers, leases, crash recovery, configurable step counts, and a
second Move require later contracts and execution profiles.
