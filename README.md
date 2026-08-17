# Branespace Agentic Engine

The first-party agent execution plugin for branespace. It composes explicitly
bound model, Memory, and computer roles through host-mediated contracts; it
does not discover providers or call another plugin directly.

The product philosophy and architectural north star live in `VISION.md` in the
Branespace Core repository. This repository documents only this plugin's
current behavior and development boundary.

## What it provides

Plugin identity: `ai.branespace.core.agentic_engine` (`0.3.0`).

| Provider | Capability | Execution profile |
| --- | --- | --- |
| `ai.branespace.core.agentic_engine.default` | `model.infer` | `model.infer.composite.single_hop.v1` |
| `ai.branespace.core.agentic_engine.agent_run` | `agent.run` | `agent.run.single_move.model_only.v1` |
| `ai.branespace.core.agentic_engine.agent_run.memory_aware` | `agent.run` | `agent.run.single_move.memory_aware.v1` |
| `ai.branespace.core.agentic_engine.agent_run.sequential_trusted_host` | `agent.run` | `agent.run.sequential.trusted_host.v1` |

The first three providers are narrow compatibility profiles. The sequential
provider is a separately staged worker strategy and supports a finite,
host-mediated computer→model→computer workflow. Its optional `max_moves`
setting must be a positive integer. If omitted, the plugin imposes no private
Move ceiling; the admitted host operation and available bound roles still
constrain execution.

## Boundaries

- Every downstream participant is selected and authorized by Core. Requests
  cannot supply provider identities, routes, or authority overrides.
- The plugin uses only the narrow callbacks supplied for the admitted
  operation. It never imports a model, Memory, or computer provider.
- Core owns Jobs, Runs, Moves, operation lifetime, consent, authority,
  terminalization, and durable provenance.
- Goals, recalled text, prompts, model output, computer command bytes, and raw
  failures remain transient under the admitted profiles.
- `agentic_engine_runtime/sequential.py` is worker-only and must never be
  imported by the parent runtime.
- The plugin supplies no CLI, HTTP route, Web Shell control, provider
  discovery, retry policy, or fallback policy. Those are host concerns.

## Source layout

- `plugin.json` is the installable manifest and settings contract.
- `agentic_engine_runtime/` contains the three staged production artifacts.
- `agentic_engine_plugin/` is repository-only adapter/design material and is
  not copied into the production runtime package.
- `acceptance/adr123-core-baseline.json` is the current Core compatibility
  coordinate.

Branespace discovers plugin directories beneath an explicit source-catalog
root. For local development, stage this repository as:

```text
<catalog-root>/
  agentic_engine/
    plugin.json
    agentic_engine_runtime/
```

## Develop

Run the smallest tests for the behavior being changed. For example:

```bash
BRANESPACE_REPO=/path/to/branespace \
  /path/to/branespace/.venv/bin/python -m unittest \
  tests.test_runtime_provider tests.test_sequential_runtime_provider
```

The deterministic candidate checks may use a compatible development Core
checkout. They are feedback for development, not release evidence.

## Qualify a release

`scripts/verify.py` is the exhaustive compatibility gate. It accepts only the
exact clean Core commit recorded in `acceptance/adr123-core-baseline.json`:

```bash
BRANESPACE_REPO=/path/to/exact-clean-branespace python3 scripts/verify.py
```

Run this gate only after focused and integrated development checks pass and
the release candidate is frozen. Prefer a qualification host with no loaded
local LLMs or competing model workload. Core qualification preflight owns any
load-state warning; this plugin harness does not inspect Ollama. An approved
external rehearsal that must share a contended host may set
`BRANESPACE_AGENTIC_ENGINE_TEST_TIMEOUT_MULTIPLIER=5`; the variable may
otherwise be absent or exactly `1`, and no other value is accepted.

For an optional live local Ollama rehearsal, see
`scripts/smoke_local_ollama.py --help`. The harness requires an already-running
loopback Ollama daemon and an already-installed model; it neither starts Ollama
nor downloads a model.

## Current limitations

The compatibility profiles do not provide general tool use, autonomous
provider selection, retries, migration, or open-ended computer access. The
sequential profile supports only its closed admitted workflows and available
host-bound roles.

The annotated tag `docs-baseline-2026-08-13` preserves the completed design and
feasibility records removed from the default branch after this production
milestone. Git history is the archive; those records are not current authority.
