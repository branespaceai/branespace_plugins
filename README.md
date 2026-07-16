# Branespace Agentic Engine Plugin

This is the standalone plugin project for `ai.branespace.core.agentic_engine`.
It is intentionally separate from the Branespace host repository.

The existing composite `model.infer` provider remains unchanged. The accepted
external release also registers a distinct high-risk `agent.run` provider;
eligibility is limited to the exact pinned single-Move profile and immutable
evidence recorded below.

- `plugin.json` provides `model.infer` and `agent.run` and keeps
  `requires: ["model.infer"]`.
- Release `0.1.2` declares exactly
  `agentic_engine_runtime/__init__.py` and
  `agentic_engine_runtime/runtime.py` as `runtime_artifacts`.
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
- Each handler delegates exactly once through its public operation-scoped
  context. Neither handler discovers, selects, or overrides a model provider.
- Core, not plugin code, owns the single agent Job, Run, Move, model attempt,
  terminalization, authority, provenance, and durable metadata.
- The agent provider has no tools, retry, continuation, second Move, loop,
  migration, HTTP route, or Web Shell control.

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

Run the standalone tests against a clean Branespace checkout at the canonical
commit declared in `acceptance/adr116-core-baseline.json`:

```bash
BRANESPACE_REPO=/path/to/clean/branespace python3 scripts/verify.py
```

Verification rejects a commit mismatch or any tracked or untracked Core status
entry before running the complete standalone suite. It validates:

- both active provider registrations and their runtime-owned requirements;
- success, denial, provider failure, invalid response, retained-context
  revocation, and provider-override rejection in a deployment-shaped plugin
  fixture;
- use of only `context.invoke_bound_model_inference(payload)`, with no context
  retention or routing arguments;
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
- absence of goal, prompt, model output, and raw failure content in SQLite;
- caller and provider authority revocation, zero/two callback attempts, agent
  provider failure/invalid result, relation failure, retained agent context,
  malformed child facts, and same-plugin/composite model rejection;
- an exact three-file staged package and the complete forbidden-source audit.
- release replacement from frozen `0.1.1` commit `580ca3e` through enablement,
  activation, explicit reauthorization, and restart;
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
`acceptance/adr116-core-baseline.json`, a Core virtual environment with the
server dependencies, a running loopback Ollama daemon, and a model that is
already installed. It never starts or stops Ollama and never pulls a model.
`BRANESPACE_PYTHON` may name a different compatible Python executable, and
`--ollama-base-url` accepts only an unambiguous loopback HTTP root.

The smoke creates an isolated temporary source catalog and home, stages only
Core Models, Local Model Caller, Ollama, and the three production Agentic
Engine files, and then proves:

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

This is deliberately not a dynamic-agent, memory, tool, or computer-resource
test. Direct HTTP `model.infer` is also outside the admitted surface; HTTP model
execution occurs only as the bound child of the typed agent command.

## Design Notes

- [Runtime adapter seam](docs/superpowers/specs/2026-07-08-runtime-adapter-seam-design.md): records the adapter boundary, deployment matrix, activation decision, and cross-repository acceptance.
- [Durable single-step agent run](docs/superpowers/specs/2026-07-09-single-step-agentic-run-feasibility.md): records the ADR-116 boundary, implementation, and external acceptance.

## Composite Provider Boundary

The runtime remains deliberately narrow:

- `agentic_engine_runtime/runtime.py` is the only deployable Python runtime
  module and contains both admitted handlers and registration declarations.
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

ADR-116 admits the separate `agent.run` capability only for
`agent.run.single_move.model_only.v1`. The context-aware handler receives
`agent.run.request.v1`, maps its text goal blocks to a narrowed model request,
calls `context.invoke_bound_model_inference(payload)` exactly once, and returns
only `agent.run.provider_result.v1` text blocks. It does not read or retain the
operation binding context and accepts no model, provider, capability, route,
authority, lifecycle, or durable-id override.

The original caller holds one exact composed `agent.run.authority_scope.v1`
grant for the selected agent provider and leaf model. The agentic-engine plugin
independently holds the exact leaf `model.infer` authority. Core supplies the
bound model identity, enforces one callback attempt, creates and terminalizes
the Job/Run/Move, records the five-participant Move/model relation, and revokes
the context when the handler returns or raises.

Goals, prompts, model input/output, provider results, and raw failures remain
transient. The external test scans the persisted SQLite database and proves
that unique goal, output, and provider-failure markers are absent.

## Runtime Identity Sidecar

Release `0.1.2` retains the steward-authored `model.infer.v1` provider reference
and adds one exact consumer requirement for the same package. It continues to
publish one matching sidecar for
`ai.branespace.core.agentic_engine.default` through
`declare_provider_contract(...)`. The host derives the provider plugin,
capability, activated manifest digest, and runtime artifact revision.

There is no `agent.run` or engine-protocol contract reference or sidecar, and
there is no dynamic-role implementation. Those remain blocked until Core
resolves the two-membrane engine contract and publishes the applicable ADR-117
contract packages; no identity is inferred or invented.

Sidecars remain inspectable identity facts only. Routing and binding
enforcement are still deferred. The unchanged model and agent invocation
matrix continues to pass with sidecar-free leaf fixtures, proving the release
does not use sidecars for provider selection or admission.

## Commit-Pinned Acceptance

`acceptance/adr116-core-baseline.json` is the single source of truth for the
Core commit and required `clean_including_untracked` status. Neither tests nor
documentation carry a second pin constant.

On 2026-07-15, `python3 scripts/verify.py` completed successfully against the
exact fully clean checkout selected by `BRANESPACE_REPO`. Evidence includes
real discovery, CLI install/enable/activation, exact authority, success,
modeled and injected failures, revocation, cardinality, retained-context
denial, binding rejection, fresh-process inspection, canonical lifecycle and
provenance, content non-persistence, the staged-source audit, release
replacement, runtime artifact identity, the sole model sidecar, and real
agentic/OpenAI/Ollama production-runtime composition with deterministic HTTP
effects.
The `0.1.1` to `0.1.2` replacement additionally proves activated-manifest
drift denies the old composed `agent.run` grant, explicit reauthorization
derives a new exact grant, and the unchanged model authority grant remains
sufficient.
