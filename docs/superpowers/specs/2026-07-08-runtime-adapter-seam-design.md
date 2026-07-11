# Runtime Adapter Seam Design

Date: 2026-07-08

Updated: 2026-07-10 for ADR-116 external acceptance

## Status

Accepted and active for the unchanged ADR-115 composite provider. The distinct
ADR-116 `agent.run` registration is an external acceptance candidate pending
review of its immutable repository commit. The staged package remains thin and
contains no legacy adapter library.

## Context

The standalone plugin manifest now declares:

```text
id: ai.branespace.core.agentic_engine
provides: [model.infer, agent.run]
requires: ["model.infer"]
entrypoints: {python: agentic_engine_runtime.runtime:register}
```

The scratch engine already has the correct embedding seams:

- `AgenticRunInput` carries host-resolved goal, config, context items, memory
  items, inference tool capabilities, cancellation, steering, and control ids.
- `InferenceProvider` is provider-neutral and can be implemented around any
  downstream model provider.
- `AgenticInferenceProvider` demonstrates the composite shape and rejects
  direct recursive provider chains.

Branespace commit `0730ca4` added an app-service-only downstream binding planner
with host-owned roles `model.infer.primary_provider` and
`model.infer.downstream_provider`. The planner rejects missing or ambiguous
downstream bindings and rejects explicit self-recursion.

ADR-112 extends that host-side boundary with read-only downstream binding
planning, a declared downstream requirement vocabulary, an immutable model
inference binding context, and inspection diagnostics. ADR-115 makes the loaded
runtime declaration authoritative; app-service callers cannot supply or
override that declaration.

Branespace passes immutable binding data to context-aware providers through
`context.operation_binding_context`. The active handler delegates only through
the narrower public bound invocation method; library helpers retain the
read-only binding inspection shape for adapter validation.

ADR-113 runtime boundary is implemented in branespace-core. It exposes the
intended provider-facing delegated operation:

```python
context.invoke_bound_model_inference(payload)
```

That operation is bound only to the current operation's
`model.infer.downstream_provider`; the host invokes only that operation-bound
downstream `model.infer` provider through the ordinary traced path. The method
accepts no provider id, plugin id, capability name, or route override. The
sanitized result surface exposes invocation/trace status plus successful
response envelope, not host preflight/preparation internals. The agentic engine
plugin must declare `requires: ["model.infer"]`; the original caller needs the
ordinary primary grant plus exact downstream authority, and the delegator needs
independent exact downstream authority. Nested delegation is unavailable.

The deployment fixture and external integration acceptance proved use of
`context.invoke_bound_model_inference(payload)` without direct branespace
app-service imports or provider-selection metadata, so the production composite
provider is active. The current
`context.operation_binding_context` value must not be treated as permission to
call another provider through private imports, provider-private settings, caller
metadata, or the ordinary top-level model invocation helper without delegated
authority and mandatory intent/child/parent provenance.

ADR-115 classifies this provider as `composite_model` / `delegated`, requires
the runtime-declared `model.infer.composite.single_hop.v1` profile, requires
exact downstream authority for both the original caller and delegator, and
enforces exactly one child attempt. Every non-successful child result fails the
parent.

Core records metadata-only delegation intent before the child call and
atomically records the validated three-participant intent/child/parent relation
with the parent terminal event. All provider-context callbacks share one
operation lifetime and are revoked after the parent handler returns or raises.

The `model.infer` request contract also requires empty `metadata`, so the
binding cannot be smuggled through the request payload or caller metadata.

ADR-097 requires deterministic operation binding before authoritative
execution. A composite agentic provider cannot safely infer its downstream
provider from enabled plugins.

## Activation Decision

The manifest may register the composite `model.infer` provider because its
runtime declaration and external integration proof satisfy ADR-115.

Once this plugin provides `model.infer`, a simple manifest requirement on
`model.infer` no longer proves that a separate downstream provider exists:
Branespace activation preflight intentionally allows self-provided
capabilities to satisfy a plugin's own requirement. That is valid for
self-hosted plugins, but unsafe for this composite provider because it can
route back into itself.

Self-provided capability activation still does not prove a separate downstream
provider exists. Runtime loading requires the single-hop downstream declaration,
and execution remains fail-closed because the host requires explicit downstream
selection and the plugin has no discovery or default routing path.

## Design

The plugin-local library seam is:

```text
agentic_engine_plugin/
  __init__.py
  bindings.py
  provider_contract.py
  model_infer_adapter.py
  downstream.py
  runtime.py
```

### `bindings.py`

Define explicit, host-supplied binding data:

```python
@dataclass(frozen=True, slots=True)
class AgenticModelInferBinding:
    downstream_provider_id: str
    downstream_provider_plugin_id: str | None
    requested_model_id: str
    workspace: Path
    max_steps: int = 20
    computer_resource: Mapping[str, Any] = field(default_factory=dict)
    primary_provider_id: str = DEFAULT_AGENTIC_PROVIDER_ID

def agentic_model_infer_binding_from_provider_context(
    *,
    provider_context: Any,
    requested_model_id: str,
    workspace: Path,
    max_steps: int = 20,
    computer_resource: Mapping[str, Any] | None = None,
) -> AgenticModelInferBinding:
    ...
```

This object is not discovered by the plugin. The host planner must supply the
`model.infer.downstream_provider` selection per operation. The agentic provider
itself is the `model.infer.primary_provider`.

Validation rules:

- `downstream_provider_id` is the selected `model.infer.downstream_provider`;
  it is required and must not equal the primary provider id.
- `primary_provider_id` is the selected `model.infer.primary_provider` and
  defaults to the future agentic engine primary provider id.
- `requested_model_id` is required because Branespace model authority depends on
  a selected model id.
- `workspace` must be explicit; the adapter must not default to the host repo or
  to the plugin project root.
- `computer_resource` is optional but must remain explicit data when present.

This plugin may mirror the role vocabulary and declared downstream requirement
concepts in tests and source-only contracts. It may inspect
`context.operation_binding_context` through library helpers. It must not add
provider-private selection state, plugin-private downstream provider settings,
or any active provider behavior that would treat host binding inspection as
delegated invocation authority.

### `provider_contract.py`

Define the context-aware composite provider contract and its accepted evidence.

Rules:

- The context-aware composite provider fixture declares the downstream
  requirement with execution profile `model.infer.composite.single_hop.v1`.
- The provider authority classification is `composite_model` / `delegated`
  with `connection_type_id=None`.
- The contract keeps `active_runtime_registration=True` only after the fixture
  and external acceptance pass.
- The fixture contract records shared operation-lifetime revocation, sanitized
  callback failures, host-enforced one-call cardinality, dual-subject
  downstream authority, and mandatory intent/child/parent provenance.
- The deployment fixture proof is rooted at
  `tests/fixtures/deployment_plugin`; the cross-repository proof is implemented
  by `tests/test_external_plugin_acceptance.py`.
- No activation blockers remain for this minimal composite provider slice.
- The fixture names the future primary provider id
  `ai.branespace.core.agentic_engine.default`.
- The fixture proves it routes to the bound downstream provider rather than
  itself by rejecting self-recursive primary/downstream provider ids.
- The fixture does not import Branespace app services and does not use provider
  ids in delegated payload or metadata.

### `runtime.py`

Register one high-risk `model.infer` provider with `composite_model` /
`delegated` authority and the single-hop downstream requirement. The
two-argument handler calls
`context.invoke_bound_model_inference(request.payload)` exactly once. It returns
only a successful response envelope's data and raises a fixed plugin-local error
for every non-successful child result. It does not retain context, inspect a
registry, accept provider selection, or import Branespace app services.

### `model_infer_adapter.py`

Define pure mapping functions:

```python
def agentic_run_input_from_model_infer_request(
    *,
    request_payload: Mapping[str, Any],
    binding: AgenticModelInferBinding,
) -> AgenticRunInput:
    ...
```

Mapping rules:

- Validate the payload with Branespace `ModelInferenceRequest` before mapping.
- Use the request text as the goal. Until Branespace has a richer context packet
  in `model.infer`, treat all text blocks as user goal text joined with blank
  lines.
- Map `request.model.requested_model_id` into the downstream binding check.
- Map `request.generation.max_output_tokens` only when the scratch `RunConfig`
  has an accepted equivalent. Do not invent unsupported generation controls.
- Produce `RunConfig` with explicit workspace and conservative defaults:
  no network, no full host access, bounded steps, and no implicit secrets.
- Pass `context_items`, `memory_items`, and `inference_tool_capabilities` only
  from explicit adapter inputs added in a future binding/context slice.

### `downstream.py`

Define an adapter from scratch `InferenceProvider` to Branespace `model.infer`:

```python
class BranespaceDownstreamInferenceProvider:
    def __init__(
        self,
        *,
        provider_context: Any,
        redacted_values: tuple[str, ...] = (),
    ) -> None:
        ...

    def infer(self, request: InferenceRequest) -> ModelTurn:
        ...
```

Rules:

- The downstream provider id is supplied by host binding, never as provider
  input to this adapter.
- The provider context must include a ready `context.operation_binding_context`
  with explicit `model.infer.primary_provider` and
  `model.infer.downstream_provider` roles before delegation is attempted.
- The adapter calls only `context.invoke_bound_model_inference(payload)`.
- The adapter never accepts arbitrary provider ids, capability names, registry
  handles, handler callables, route overrides, plugin ids, or provider defaults.
- Convert scratch `InferenceRequest.input_items` to Branespace
  `model.infer.request.v1` text blocks.
- Convert Branespace `model.infer.response.v1` text output to scratch
  `ModelTurn`.
- Preserve Branespace admission, route, authority, and trace failures as model
  turn warnings without exposing raw provider payloads or secrets.
- Convert an unexpected callback exception into a generic warning without
  exposing exception text. This is defense in depth, not proof that the host
  callback boundary is sanitized.

## Runtime Registration Acceptance

Host-visible binding context and delegated invocation are prerequisites, not the
full plugin activation signal. The deployment fixture now proves it only uses
the host-mediated delegated invocation seam shaped as
`context.invoke_bound_model_inference(payload)` that:

1. consumes the selected `model.infer.downstream_provider` binding from
   `context.operation_binding_context`;
2. invokes that downstream role through ordinary host policy rather than a
   provider-private `provider_id` setting or registry lookup;
3. enforces exact downstream model authority for both the original caller and
   delegator, one-call cardinality, and recursion controls;
4. exposes only invocation/trace status plus successful response envelope, not
   host preflight/preparation internals.
5. revokes the shared operation scope when the parent ends, sanitizes callback
   failures, and validates the delegation intent, exact child trace, and parent
   terminal event before committing their relation.

ADR-112 does not change this stop/go boundary. Its immutable model inference
binding context is handler-visible read-only inspection data, not delegated runtime authority.
ADR-113 implements the host-mediated invocation seam. ADR-115 supplies the
active fail-closed gate: runtime-owned declaration, composite classification,
dual-subject authority, one-call cardinality, shared revocation, and mandatory
three-participant provenance. Those guarantees are covered by the
deployment-shaped and cross-repository proofs below.

## Deployment-Shaped Fixture Proof

The test fixture under `tests/fixtures/deployment_plugin` is copied into
a temporary source catalog. The test installs, enables, and activates that
fixture alongside a distinct deterministic downstream provider and caller. It
then grants the original caller exact primary and downstream authority, grants
the delegator exact downstream authority, and invokes the primary provider with
explicit host-owned downstream selection.

The fixture handler:

- is context-aware and calls only
  `context.invoke_bound_model_inference(request.payload)`;
- passes one payload argument and no provider id, plugin id, capability name,
  downstream id, metadata binding, or route override;
- does not retain the provider context in module state, a closure, a return
  value, or another object;
- consumes only sanitized invocation/trace status and a successful response
  envelope;
- raises a fixed local error for every non-successful child result;
- leaves downstream selection, authority, tracing, revocation, and provenance
  to Core.

The matrix proves success, downstream authority denial, provider failure,
invalid response, retained-context revocation, and provider-override rejection.
It proves every non-successful child fails the parent. It also proves the
successful response came from the explicitly bound distinct downstream provider
and inspects the durable three-participant relation containing delegation
intent, the exact child trace, and the parent terminal event.

## External Plugin Integration Proof

The production project is copied as a standalone plugin into a temporary source
catalog with a deterministic downstream provider and caller. Acceptance uses
real source discovery and CLI install, enable, and activation. It grants exact
downstream authority to the original caller and delegator, invokes the active
composite provider, and validates durable intent/child/parent provenance.

A fresh Python process then loads the same persisted Branespace home and source
catalog, invokes the production plugin again, and verifies a second valid intent
event preceding its child trace and parent terminal event. Production source
scans prove there is no direct Core app-service import and no known downstream
plugin or provider id.

### Commit-Pinned Acceptance Evidence

On 2026-07-10, the unchanged external suite was rerun against Branespace Core
commit:

```text
f10536a2eca24d8ceaccd0cd8531abcc8f764d03
```

The tracked Core worktree matched that commit. The only untracked Core file was
the design-only proposed `agent.run` specification, which is not imported by
the runtime. The command was:

```bash
BRANESPACE_REPO=/Users/ivansivak/dev/projects/branespace python3 scripts/verify.py
```

Result: `47 tests`, `OK`. This evidence covers only the active ADR-115 composite
`model.infer` provider. It does not accept or exercise `agent.run`.

### ADR-116 Acceptance Evidence

The production composite provider above remains unchanged. The same standalone
project now also registers the distinct bounded `agent.run` provider admitted
by ADR-116. `acceptance/adr116-core-baseline.json` is the sole Core pin and
requires a checkout clean including untracked files.

The agent provider declares `agent.run.single_move.model_only.v1`, accepts no
model/provider/routing override, retains no operation context, and calls only
`context.invoke_bound_model_inference(payload)` exactly once. Core owns the
single Job/Run/Move lifecycle and five-participant Move/model provenance.

On 2026-07-10, `python3 scripts/verify.py` completed `62 tests`, `OK`. The added
acceptance proves real discovery and CLI lifecycle, exact composed caller and
plugin leaf-model authority, success, revocation, zero/two attempts, child and
agent-provider failures, invalid child/agent results, relation failure,
retained agent context revocation, malformed child facts, same-plugin and
composite-model rejection, fresh-process strict inspection, canonical
lifecycle/relation facts, content non-persistence, and the complete staged
forbidden-source audit.

### ADR-118 Release Identity

Release `0.1.2` declares the exact two-file `runtime_artifacts` set, retains the
steward-authored `model.infer.v1` provider reference, and adds one exact
`capabilities.contract_requirements` consumer acceptance for that same package.
The composite provider publishes one matching identity sidecar through
`declare_provider_contract(...)`. The agent provider publishes none because no
accepted `agent.run` ADR-117 package exists.

The replacement proof starts from frozen external release `0.1.1` at
`580ca3e`, exercises release replacement, enablement, activation, stale exact
grant denial, explicit reauthorization, restart, and fresh-process identity
and resolved-requirement inspection. It matches the sidecar's manifest and
artifact digests to the activated identity and proves the artifact revision is
unchanged by the manifest-only release. Sidecars are identity facts only;
routing and binding enforcement remain deferred.

No `agent.run` or engine-protocol sidecar and no dynamic-role implementation
will be added until Core resolves the two-membrane engine contract and publishes
the applicable ADR-117 contract packages.

On 2026-07-11, the complete external suite passed `63 tests`, `OK`, against the
exact clean Core baseline.

## Accepted Test Coverage

Use unit fakes plus a temporary deployment-shaped plugin catalog inside this
standalone plugin project:

- binding validation rejects blank ids, blank model ids, missing workspace, and
  self-recursive downstream provider id;
- provider contract fixture is context-aware, declares the downstream
  requirement, rejects self-recursive downstream routes, and records active
  registration plus the verified host guarantees;
- model-infer request mapping creates an `AgenticRunInput` with the expected
  goal, model id, workspace, and conservative `RunConfig`;
- downstream provider converts scratch inference requests into Branespace
  `model.infer` payloads and calls `context.invoke_bound_model_inference(payload)`;
- downstream provider rejects missing or primary-only binding contexts before
  invoking the bound context method;
- downstream provider fixture proves it passes no provider id, plugin id,
  capability name, route override, or provider-selection metadata;
- source guard proves the plugin library has no direct branespace app-service imports;
- fixture models the sanitized result surface: invocation/trace status plus
  successful response envelope only;
- downstream provider converts successful Branespace responses into scratch
  `ModelTurn` output;
- downstream provider converts admission or provider failures into warnings
  without raw payload or secret leakage;
- downstream provider converts an unexpected callback exception into a generic
  warning without leaking exception details;
- deployment-shaped fixture uses the public context method once, retains no
  context, passes no routing inputs, and reaches only the bound downstream;
- deployment-shaped fixture proves fail-closed child handling and validates
  durable intent/child/parent provenance through metadata-only inspection;
- production manifest and registration tests keep the active handler thin;
- cross-repository acceptance proves real lifecycle, fresh-process restart,
  invocation, and durable provenance.

## Non-Goals

- Copy the scratch runtime package.
- Add Branespace host binding resolver behavior.
- Treat `context.operation_binding_context` as permission to invoke downstream
  providers directly.
- Accept arbitrary provider ids in the provider-facing delegated call.
- Pass provider-selection metadata through request `metadata`.
- Import Branespace app-service internals directly from plugin library code.
- Use private provider discovery.
- Use plugin-private downstream provider settings.
- Use caller metadata or `model.infer.metadata` for provider binding.
- Bypass host-mediated delegated invocation seam requirements for authority,
  tracing, and recursion controls.
- Add context packet, memory, tool, or computer-use execution.
- Add Job, Run, Move, retry, planning, or loop behavior to `model.infer`.
- Add migrations, durable event schemas, HTTP routes, or Web Shell controls.
- Run live OpenAI, Docker, E2B, SSH, MCP, or network tests.

## Implementation Decision

The accepted slice is now:

```text
active one-hop composite model.infer provider after external integration proof
```

Branespace now defines the required host-mediated delegated invocation seam and
ADR-115's runtime declaration, authority, cardinality, shared lifetime, and
mandatory provenance guarantees. The deployment fixture and real-plugin
restart acceptance exercise that boundary. Durable behavior is not an extension
of this provider; it waits for a separately accepted `agent.run` contract.
