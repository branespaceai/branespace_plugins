# Branespace local computer-resource provider family

This repository is a source catalog for independently installable local
computer-resource providers. Core ADR-122 at the exact revision in
[`CORE_PIN`](CORE_PIN) is the governing architecture authority.

Core owns stable contract identity, resource binding, critical authority,
intent-before-effect ordering, cancellation custody, and durable provenance.
Each provider owns only its native platform mechanics and bounded transient
observations. Agent engines may eventually consume typed host-bound roles; they
do not import providers or acquire ambient computer authority.

## Current provider-private mechanics stage

Only one provider is currently source-staged:

| Identity | Value |
| --- | --- |
| Plugin | `ai.branespace.provider.computer.local_macos` |
| Provider | `ai.branespace.provider.computer.local_macos.current_user` |
| Capability | `computer.execute` |
| Risk | `critical` |
| Contract | `computer.execute.trusted_host.posix_argv.v1` |
| Trust | `trusted_host`; `containment=none` |

The plugin declares one capability descriptor and one exact ADR-118 provider
contract sidecar. Registration fails before contribution off Darwin, for an
effective root principal, or when real and effective user/group identities
differ.

The plugin runtime deliberately registers **no handler** and does not import
the provider-private executor. The executor is now a declared runtime artifact
and is called only by tests; native mechanics run on an eligible Darwin host,
while bounded source/unit tests may mock the host gate. It has one exact
`Popen` attempt, literal POSIX argv transport, a sealed environment, bounded
concurrent binary drains, finite cancellation/deadline escalation, and
exclusive direct-child reap custody.

That custody evidence currently relies on the dedicated native-test process
having exclusive process-wide ownership of child reaping while the executor is
active. The source-staged runtime composition does not yet enforce the absence
of a competing `waitpid(-1)` reaper. Handler registration therefore remains
blocked until the later accepted composition can enforce that invariant (or
replace it with an equivalently safe custody mechanism).

No execution path is reachable through Core, generic invocation, CLI, HTTP, or
agent callbacks. Installation or activation does not imply readiness,
execution authority, or a working computer resource. The current local native
test observation is not a durable, source-bound conformance receipt and is not
the later host-composed resource/binding/authority conformance decision.

## Provider family

macOS, Linux, and Windows are separate installable plugins with separate
provider identities, runtime artifacts, readiness, and native conformance
gates. Linux may later reference the accepted POSIX argv package. Windows uses
the independently accepted CreateProcess/MSVCRT package. There is no universal
runtime entrypoint, platform substitution, or cross-OS fallback.

Shared test vectors and build helpers are acceptable. Production runtime
modules are not shared across OS providers.

## Historical evidence

The existing Debian 13.6 fixtures and rejected systemd/cgroup isolation
candidate are retained as dated historical evidence. Their recorded
`NO_GO` results remain true for those exact candidates, but they are not
current architecture authority and do not prove or block macOS trusted-host
conformance.

See:

- [`LOCAL_EXECUTION_CONTRACT_DECISION.md`](LOCAL_EXECUTION_CONTRACT_DECISION.md)
  for the current repository boundary followed by the historical design record;
- [`NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md`](NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md)
  for current execution order followed by the historical fixture ledger;
- [`REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md`](REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md)
  for the exact rejected historical isolated backend; and
- [`PHASE_1_DESIGN_AND_FEASIBILITY.md`](PHASE_1_DESIGN_AND_FEASIBILITY.md)
  for earlier non-authoritative exploration.

## Deferred independent contracts

The exact resource descriptor, resource binding, supervised authorization,
finite Run delegation, idempotency and terminal state machine, dedicated Core
service, CLI/HTTP adapters, and computer-capable agent profile require later
Accepted Core authority before execution can be exposed.

Administrator execution, workspace isolation, remote/cloud providers,
PTY/background sessions, secret injection, file capture, and artifact
materialization remain independent contracts. An unavailable isolated resource
must never downgrade to trusted-host execution, and execution streams or host
paths are never artifacts by implication.

## Verification

`python3 scripts/verify.py` checks the exact clean Core pin, handler-free runtime
boundary, provider-private native Darwin mechanics, and preserved historical
fixture tests. Its success message distinguishes an eligible native-evidence
host from a source/historical-only pass. A successful result is not execution
readiness or a complete computer-resource conformance claim. On any ineligible
host, skipped native tests supply no macOS evidence.
