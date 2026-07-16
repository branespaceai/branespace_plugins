# Memory Gate-A Test-Only External Acceptance

- Status: **feasibility PASS; production NO-GO**
- Acceptance date: 2026-07-16
- Core proof baseline: `8d3da16277bc595baae9c535e0501c480723e4dd`
- Historical design baseline: `70afaa51b1c61060aae5be770c3adf88325ee661`
- Architecture decision, production runtime, public identity, manifest, migration,
  CLI/HTTP surface, or schema allocation: none

## Decision

The package-excluded Gate-A experiment establishes that the selected two-phase
shape is feasible against the exact Core proof baseline:

```text
external Core-free Memory handler
-> closed proposal
-> independent canonical host commit and strict readback
-> fresh Memory handler process from durable evidence
-> one sealed provider's own private database
-> metadata-only durable receipt
```

The experiment is sufficient to retire the specific feasibility uncertainty
about a plugin-owned semantic decision on both sides of an independent host
commit, including continuation after the Phase-1 process exits. It also proves
the selected provider can mutate only its own sealed private database through
the test-owned one-use membrane and can replay one stable logical delivery key
without a duplicate effect.

This is not implementation authority. Production Gate A remains **NO-GO**.
The proof does not create a reusable Core runtime facet, activate Memory,
establish process or OS containment, prove a composed server restart, authorize
retrieval/preview/forgetting, or make the all-plugin CLI/HTTP smoke path ready.

## External acceptance

The external fixture is repository-owned, imports only a fixed Python standard
library allowlist, and executes directly under `python -I -S -B`. The acceptance
test supplies its absolute path to Core as a sealed artifact; neither semantic
phase imports Core from the fixture.

The test fails closed before importing the Core proof unless all of these hold:

1. `BRANESPACE_CORE_ROOT` resolves to a Core Git checkout;
2. `PROOF_CORE_BASELINE` is a valid full commit and an ancestor of `HEAD`;
3. all eight Core proof sources in the live index/worktree are byte-equivalent
   to that baseline;
4. imported proof modules resolve inside that exact Core checkout;
5. the external fixture resolves inside this Memory repository; and
6. the historical `CORE_BASELINE` remains exactly unchanged.

The following command passed all four external tests:

```text
BRANESPACE_CORE_ROOT=/Users/ivansivak/dev/projects/branespace \
PYTHONDONTWRITEBYTECODE=1 \
/Users/ivansivak/dev/projects/branespace/.venv/bin/python -B \
  -m unittest discover -s tests -v
```

The four tests prove direct Core-free fixture execution, both semantic phases
through Core, fresh child-process Phase 1 followed by parent-process durable
resume, and the baseline/source-integrity guard. A deliberately modified proof
source in a temporary Core checkout was rejected before any Core proof import.

## Core evidence at the accepted baseline

- Focused proof suite: 54 tests passed.
- Full Core suite: 2,433 tests completed successfully, with one intentional
  skip.
- Ruff lint and format checks: passed.
- `git diff --check`: passed.
- Built wheel:
  `branespace-0.0.0-py3-none-any.whl`, 537,905 bytes, 390 members.
- Built-wheel SHA-256:
  `2259478d3d286b653803557cd35a98102c900aa1261fe72b409b1a5bf43b8ee1`.
- Wheel inspection found no proof/test marker, repo-local plugin source,
  package-excluded fixture, or unexpected top-level catalog member.

The proof files remain under Core `tests/**`. No production `branespace/**`
source, manifest, migration, ADR, public identity, CLI/HTTP surface, or runtime
registration was changed by this feasibility experiment.

## Remaining stop line

Any production proposal must return to the governing Core boundary review. It
must independently select and review a production execution shape, contracts,
identities, runtime custody, policy gates, lifecycle semantics, retrieval and
preview behavior, failure recovery, and packaging. This record cannot be cited
as authority to copy the test harness into production.
