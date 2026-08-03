# Branespace Agentic Engine Plugin

This is the standalone plugin project for `ai.branespace.core.agentic_engine`.
It is intentionally separate from the Branespace host repository.

The existing composite `model.infer`, model-only `agent.run`, and Memory-aware
`agent.run` providers remain compatibility surfaces. Release `0.3.0` expands
the distinct high-risk worker-only
`agent.run.sequential.trusted_host.v1` provider with a host-mediated
computer→model→computer path. Its exact staged source has an end-to-end
current-Core proof under ADR-123, and the pinned Core now supplies the public
CLI, authenticated HTTP, and host-owned Web Shell presenter surfaces.
Production eligibility still requires the final clean-pin release matrix and
a real leaf model plus production operating-system computer provider proof.

- `plugin.json` provides `model.infer` and `agent.run` and keeps
  `requires: ["model.infer"]`.
- Release `0.3.0` declares exactly
  `agentic_engine_runtime/__init__.py`,
  `agentic_engine_runtime/runtime.py`, and
  `agentic_engine_runtime/sequential.py` as `runtime_artifacts`.
- Its exact `capabilities.contract_requirements` entry accepts only
  `ai.branespace.core.models` / `model.infer.v1` /
  `sha256:1ca2594b0557448aaaf948b2eda8f6a0c1e38de6715c4a36d4fbb58cf9118391`.
- The existing composite registration remains classified as
  `composite_model` / `delegated`, with no primary connection type, and
  calls `declare_model_inference_downstream_requirement(...)` for
  `model.infer.composite.single_hop.v1`.
- The distinct `ai.branespace.core.agentic_engine.agent_run` provider calls
  `declare_agent_run_model_requirement(...)` for
  `agent.run.single_move.model_only.v1`.
- The distinct
  `ai.branespace.core.agentic_engine.agent_run.memory_aware` provider calls
  `declare_agent_run_memory_aware_requirement(...)` for
  `agent.run.single_move.memory_aware.v1`.
- The distinct
  `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host`
  provider has no ordinary in-process handler. Registration calls
  `declare_agent_run_worker_handler(...)` for
  `agent.run.sequential.trusted_host.v1`, naming only the staged
  `agentic_engine_runtime.sequential:handle` worker entrypoint.
- The parent runtime never imports the worker strategy. Its exact
  `agent.run.sequential.trusted_host.v1` provider reference and runtime
  sidecar use steward `ai.branespace.core.agent_runtime` and package digest
  `sha256:883ffc246d1113340401a1b9c247f646a09d92690706aeab518eb538b6d02bf6`.
- The current-Core exact-source fixture proof clean-execs and invokes the exact
  staged strategy through bounded typed IPC, confirms the module never enters
  the parent process, and mediates sealing, optional one-shot Recall,
  repeatable bound-model callbacks, and a computer→model→computer sequence
  through real SQLite just-in-time Moves.
- The computer proof spends exactly two bound computer allowances around one
  bound model callback. Core owns admission, trusted-host consent, T0/T1/T2
  operation custody, fresh-resource execution, terminal facts, and deferred
  output delivery; private command bytes remain absent from durable SQLite.
- The first-party settings schema owns one optional positive integer
  `max_moves`. Absence maps inside the strategy to `max_moves=None`; JSON null
  and non-positive values are invalid.
- The Memory-aware provider seals the original goal, calls bound Recall once,
  selects recalled handles in sealed order with exact-text deduplication, puts
  selected Memory before the original goal, and calls the final bound model
  once with `generation={}`. It imposes no move, token, cost, or time ceiling.
- The manifest still globally requires only `model.infer`; bound
  `memory.recall` and `memory.observe` participants belong to the exact
  operation profile and are not ambient plugin dependencies.
- No handler discovers, selects, or overrides a model or Memory provider.
- Core, not plugin code, owns the single agent Job, Run, Move, model attempt,
  terminalization, authority, provenance, and durable metadata.
- The compatibility providers still have no tools, retry, continuation,
  second Move, loop, migration, HTTP route, or Web Shell control. The worker
  strategy performs optional single Recall and one or more structural
  bound-model callbacks under its private `max_moves` policy, plus only the
  explicit closed computer→model→computer workflow schema. General computer
  use remains outside this provider; the public CLI, HTTP, and Web Shell
  presenter boundaries are host-owned Core surfaces rather than plugin routes.

## Source Catalog Shape

Current Branespace discovery expects a plugin source catalog root that contains plugin directories:

```text
<catalog-root>/
  agentic_engine/
    plugin.json
    agentic_engine_runtime/
```

This repository keeps `plugin.json` at the project root for normal standalone plugin development. Tests stage the repository into a temporary catalog root as `plugins/agentic_engine/plugin.json`, matching how a future deploy command should place it under a development home such as:

```text
/Users/ivansivak/.branespace-dev/plugins/agentic_engine/plugin.json
```

The host repository should not be edited to develop this plugin.

## Verify

The focused `0.3.0` source and registration tests can run against the current
Core working tree:

```bash
BRANESPACE_REPO=/path/to/branespace \
  /path/to/branespace/.venv/bin/python -m unittest \
  tests.test_runtime_provider tests.test_sequential_runtime_provider
```

The complete `0.3.0` acceptance harness requires the exact clean Core commit
declared in `acceptance/adr123-core-baseline.json`:

```bash
BRANESPACE_REPO=/path/to/clean/branespace python3 scripts/verify.py
```

That verifier rejects a commit mismatch or any tracked or untracked Core status
entry before running the complete matrix. The ADR-123 pin names the final
merged Core coordinate used for `0.3.0` release evidence.
The matrix validates:

- all four provider registrations and their runtime-owned requirements;
- success, denial, provider failure, invalid response, retained-context
  revocation, and provider-override rejection in a deployment-shaped plugin
  fixture;
- use of only `context.invoke_bound_model_inference(payload)` by the
  compatibility composite/model-only handlers, with no context retention or
  routing arguments;
- real discovery plus CLI install, enable, and activation from a temporary
  source catalog;
- exact downstream model authority for both the original caller and the
  delegator, in addition to the caller's primary grant;
- invocation before and after a fresh Python process reload;
- durable validated delegation intent, child trace, and parent terminal
  provenance after both invocations;
- exact composed `agent.run` caller authority plus the plugin's independent
  exact leaf-model authority;
- one host-owned Job, Run, Move, and bound model attempt for a successful run;
- canonical completed and failed lifecycle facts, five-participant Move/model
  provenance, and fresh-process strict inspection;
- zero-, one-, and two-contributor Memory-aware execution, valid-empty and
  optional-failed Recall slots, exact-text deduplication, Memory-before-goal
  layout, ordinary Memory-blind leaf-model input, and original-input Observe;
- exact Memory-aware callback cardinality, retained-context revocation,
  content-free durable selection/provenance, and fresh-process reconstruction;
- absence of goal, prompt, model output, and raw failure content in SQLite;
- caller and provider authority revocation, zero/two callback attempts, agent
  provider failure/invalid result, relation failure, retained agent context,
  malformed child facts, and same-plugin/composite model rejection;
- the exact three-file staged runtime package and forbidden-source audit;
- the exact-source computer→model→computer proof with three ordered
  Moves, two terminal computer-operation records, deferred output delivery,
  parent-process isolation, and durable-content non-persistence;
- release replacement from frozen `0.2.0` commit `c1bb9d2` through enablement,
  activation, explicit reauthorization, and restart, with both stewards, all
  four predecessor providers, and both predecessor sidecars staged;
- fresh-process provider identity inspection and exact resolved
  consumer-requirement inspection after replacement.

## Live Local Ollama Smoke

The standalone verifier uses deterministic provider effects. To exercise the
real production Ollama adapter, bounded Agentic Engine, CLI, loopback HTTP
server, and durable local home together, run:

```bash
BRANESPACE_REPO=/path/to/clean/branespace \
  /path/to/clean/branespace/.venv/bin/python \
  scripts/smoke_local_ollama.py --model <exact-installed-model>
```

The command requires the exact clean Core commit pinned in
`acceptance/adr123-core-baseline.json`, a Core virtual environment with the
server dependencies, a running loopback Ollama daemon, and a model that is
already installed. It never starts or stops Ollama and never pulls a model.
`BRANESPACE_PYTHON` may name a different compatible Python executable, and
`--ollama-base-url` accepts only an unambiguous loopback HTTP root.

The smoke creates an isolated temporary source catalog and home, stages only
Core Models, the inert Core Agent Runtime steward, Local Model Caller, Ollama,
and the four production Agentic Engine files, and then proves:

- authority denial before any agent Job, Run, or Move exists;
- real direct `model.infer` through CLI;
- the production `agent.run.single_move.model_only.v1` profile through CLI;
- bearer-authenticated typed HTTP `agent.run` and duplicate suppression;
- sanitized, durably failed closure for an explicitly authorized missing
  model, with no fallback;
- fresh-process inspection of both completed Jobs and the failed Job;
- exactly three Jobs, Runs, and Moves, plus SQLite integrity; and
- absence of unique goals, model outputs, the one-time handoff code, and the
  process-local bearer from every durable home file.

The harness captures the server-emitted handoff from a private pipe without
echoing it and keeps the redeemed bearer in memory. Neither value enters
arguments, environment variables, durable logs, or durable home files. The
temporary workspace is deleted by default; pass `--keep-workspace` only when
manual inspection is wanted.

This live Ollama harness deliberately exercises the compatibility model-only
profile, not the Memory-aware or sequential trusted-host profile, tools, or
computer-resource execution. Direct HTTP `model.infer` is also outside the
admitted surface; HTTP model execution occurs only as the bound child of the
typed compatibility agent command.

## Design Notes

- [Runtime adapter seam](docs/superpowers/specs/2026-07-08-runtime-adapter-seam-design.md): records the adapter boundary, deployment matrix, activation decision, and cross-repository acceptance.
- [Durable single-step agent run](docs/superpowers/specs/2026-07-09-single-step-agentic-run-feasibility.md): records the ADR-116 boundary, implementation, and external acceptance.

## Composite Provider Boundary

The parent runtime remains deliberately narrow:

- `agentic_engine_runtime/runtime.py` contains the three compatibility handlers
  and all parent registration declarations. The separately staged
  `agentic_engine_runtime/sequential.py` is worker-only and is never imported
  by that parent entrypoint.
- `bindings.py` aligns to the Branespace planner roles `model.infer.primary_provider` and `model.infer.downstream_provider`; it can read an explicit host-supplied downstream provider binding from `context.operation_binding_context` and rejects self-recursive provider ids.
- `provider_contract.py` records the single-hop execution profile, composite
  authority classification, verified host guarantees, deployment proof, and
  active registration state.
- `model_infer_adapter.py` maps validated Branespace `model.infer.request.v1` payloads into local agentic run input contracts without using request metadata for binding.
- `downstream.py` adapts scratch-style inference requests to ADR-115's narrow
  provider-facing `context.invoke_bound_model_inference(payload)` operation; it
  does not accept arbitrary provider ids, plugin ids, capability names, route
  overrides, discover providers, or choose defaults.
- The legacy binding, model/workspace, max-step, memory, tool, and
  computer-resource adapter modules remain repository-only design/test
  material. Production staging never copies `agentic_engine_plugin`.

Every non-successful child result fails the parent.

ADR-115 is the governing composite-provider boundary. It consolidates the
host-resolved operation binding, immutable handler-visible binding context,
narrow host-mediated delegation operation, and fail-closed runtime gate. The
loaded runtime, not an app caller, declares the required downstream role with
execution profile
`model.infer.composite.single_hop.v1`. The provider registers as
`composite_model` / `delegated`; both the original caller and delegator require
exact downstream authority; Core enforces one child attempt; and every
non-successful child result fails the parent. The bound context method accepts
no provider id, plugin id, capability name, or route override, and this plugin
does not rely on provider discovery, private defaults, settings, or request
metadata for binding.

Before the child attempt, Core records metadata-only delegation intent. It then
atomically records the validated three-participant relation containing the
intent event, exact child trace, and parent terminal event. The shared operation
lifetime is revoked after handler completion, including retained context and
connection access.

The deployment-shaped plugin fixture under `tests/fixtures/deployment_plugin`
passes success, downstream authority denial, provider failure, invalid
response, retained-context revocation, and provider-override rejection under
the fail-closed parent semantics. Cross-repository acceptance stages the
production package, completes discovery and CLI lifecycle, invokes it, starts a
fresh Python process against the persisted home, invokes it again, and validates
both durable three-participant links.

Production-provider composition acceptance also stages the exact Core OpenAI
and Ollama manifests and runtime artifacts beside the production agentic
package. It activates both leaf providers in one runtime generation, invokes
the agent provider through CLI and authenticated/idempotent HTTP with each
explicit leaf binding, invokes the composite model provider against each leaf,
and validates durable leaf provenance, content non-persistence, and no fallback
when OpenAI fails. Only outbound provider HTTP is replaced by deterministic
responses; provider manifests, runtime handlers, connections, authority,
binding, lifecycle, and persistence are real.

`model.infer` remains a bounded model-like transformation. It contains no Job,
Run, Move, planning, tool, retry, or loop behavior.

## Agent Run Boundary

The compatibility provider
`ai.branespace.core.agentic_engine.agent_run` remains exactly
`agent.run.single_move.model_only.v1`. Its handler receives
`agent.run.request.v1`, maps goal blocks to one narrowed model request, calls
`context.invoke_bound_model_inference(payload)` exactly once, and returns only
`agent.run.provider_result.v1` text blocks. Its routing, authority, lifecycle,
cardinality, and durable provenance rules are unchanged.

ADR-121 amends ADR-116 with the separate provider
`ai.branespace.core.agentic_engine.agent_run.memory_aware` under
`agent.run.single_move.memory_aware.v1`. The loaded runtime declares the exact
profile through `declare_agent_run_memory_aware_requirement(...)`. Its public
context is limited to `seal_base_blocks(...)`, `recall_bound_memory()`, and
`invoke_bound_model_inference(layout=..., generation=...)`. The handler never
accepts raw handles, provider identities, routes, authority, lifecycle IDs, or
durable IDs from the request.

The Memory-aware provider preserves Core's attributed Recall order, selects
the first occurrence of each exact recalled text, submits only live opaque
handles, and places selected Memory before the frozen original goal. The final
model receives ordinary `model.infer.v1` input with empty metadata and no
Memory identity, score, callback, or database handle. Core owns Recall fanout,
selection evidence, the one Job/Run/Move/model attempt, terminalization, and
postterminal Observe of the presealed original prompt.

Goals, prompts, recalled text, model input/output, provider results, and raw
failures remain transient. External acceptance scans SQLite and proves its
unique content markers are absent while content-free Recall, selection, model,
terminal, relation, and outer-trace provenance remains inspectable.

The `0.3.0` sequential provider is a separate ADR-123 identity. Its plain
`handle(request, context)` function uses only the structural worker ABI: it
seals the original goal, may recall bound Memory once in its own callback
order, deduplicates recalled text, places selected Memory before the base goal,
and invokes the bound model one or more times with `generation={}` according to
its private `max_moves` policy. For the exact closed workflow schema it invokes
one bound computer operation, seals only the provider-free, structurally
validated, content-unredacted callback result for one bound model inference,
validates the model-selected second request, and invokes the second bound
computer operation. It does not import Core or another plugin.
The exact-source proof establishes the trusted-host computer mediation
boundary. Public-surface eligibility additionally depends on Core's scoped
CLI, HTTP, presenter, authority, persistence, and real-provider acceptance
matrix against the final clean pins.

## Runtime Identity Sidecar

Release `0.3.0` retains the steward-authored `model.infer.v1` provider reference
and its exact consumer requirement for the same package. It continues to
publish one matching sidecar for
`ai.branespace.core.agentic_engine.default` through
`declare_provider_contract(...)`. The host derives the provider plugin,
capability, activated manifest digest, and runtime artifact revision.

It also publishes exactly one provider-specific `agent.run` sidecar for
`ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host`, matching
the accepted Core-stewarded `agent.run.sequential.trusted_host.v1` package.
Neither compatibility `agent.run` provider claims that identity.

Sidecars remain inspectable identity facts only. Routing and binding
enforcement are still deferred. The unchanged model and agent invocation
matrix continues to pass with sidecar-free leaf fixtures, proving the release
does not use sidecars for provider selection or admission.

## Commit-Pinned Acceptance

`acceptance/adr123-core-baseline.json` is the active single source of truth for
the `0.3.0` `clean_including_untracked` Core acceptance coordinate. Its
`core_commit` pins the exact clean Core commit governing this candidate. The
release matrix may be cited only together with a successful `scripts/verify.py`
run against that coordinate. `acceptance/adr116-core-baseline.json` remains
unchanged as historical evidence for the earlier single-Move release.

On 2026-07-21, the historical ADR-116 verifier completed successfully against
its exact fully clean checkout. That evidence includes
real discovery, CLI install/enable/activation, exact authority, success,
modeled and injected failures, revocation, cardinality, retained-context
denial, binding rejection, fresh-process inspection, canonical lifecycle and
provenance, content non-persistence, the staged-source audit, release
replacement, runtime artifact identity, the sole model sidecar, and real
agentic/OpenAI/Ollama production-runtime composition with deterministic HTTP
effects.
The historical `0.1.2` to `0.1.3` replacement additionally proves activated-manifest and
runtime-artifact drift deny the old composed model-only `agent.run` grant,
explicit reauthorization derives a new exact grant, the unchanged model
authority grant remains sufficient, and a fresh process reconstructs the exact
Memory-aware runtime requirement without adding another sidecar.
