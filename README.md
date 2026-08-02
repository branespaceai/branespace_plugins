# Branespace local computer-resource provider family

This repository is a source catalog for independently installable local
computer-resource providers. Core ADR-122 at the exact revision in
[`CORE_PIN`](CORE_PIN) governs computer execution; ADR-004 governs the closed
plugin-author import facade, and ADR-117/ADR-118 govern contract references and
verified runtime artifacts.

Core owns stable contract identity, resource binding, critical authority,
intent-before-effect ordering, cancellation custody, and durable provenance.
Each provider owns only its native platform mechanics and bounded transient
observations. Agent engines may eventually consume typed host-bound roles; they
do not import providers or acquire ambient computer authority.

## Current execution-ready macOS slice

Only one provider is currently source-staged:

| Identity | Value |
| --- | --- |
| Plugin | `ai.branespace.provider.computer.local_macos` |
| Plugin version | `0.3.1` |
| Provider | `ai.branespace.provider.computer.local_macos.current_user` |
| Capability | `computer.execute` |
| Risk | `critical` |
| Contract | `computer.execute.trusted_host.posix_argv.v1` |
| Trust | `trusted_host`; `containment=none` |

The plugin registers one critical context-aware execution handler, one
zero-argument resource resolver, and one exact provider-contract sidecar. It
declares one provider-owned current-user resource with a domain-separated
principal drift sentinel and a no-follow, content-bound `/bin/sh` revision.
Registration fails before contribution unless the host is Darwin/POSIX, the
principal is non-root with matching real/effective user and group identities,
and the interpreter is the exact qualified non-debug CPython 3.14.5 build and
ABI recorded by the runtime gate. The gate also binds the exact private
`Popen._execute_child` source digest, signature, closure shape, and detachable
`Popen` custody state before publishing any contribution. Detachment is an
actual `_child_created = False` assignment followed by an exact-`False`
readback; either step failing rejects the runtime. The provider repeats that
launcher and custody check before execution.

The provider owns one exact `Popen` attempt, literal POSIX argv transport, a
sealed environment, bounded concurrent binary drains, finite
cancellation/deadline escalation, and exclusive exact-child reap custody. Core
loads only the verified staged artifact into the dedicated computer-provider
supervisor, freezes that exact proxy before effect, and treats any post-freeze
supervisor or custody loss as outcome uncertainty without substitution or
retry.

The post-fork CPython error-pipe wait is bounded by a per-attempt clone of the
qualified launcher with a private nonblocking selector facade; it does not
mutate process-global `subprocess.os` or the `Popen` class. Clean EOF before
intervention is the only handoff to normal supervision. A valid child error
frame becomes `launch_failed` only after one exact-PID wait returns its raw
status. Deadline, sealed cancellation/parent loss, malformed framing, `ECHILD`,
or impossible identity after fork is permanently uncertain. Cleanup uses the
immutable exact PID. Once that PID is adopted, the callback retains synchronous
ownership and does not return while custody remains owned. Non-`ECHILD` control
or reap failures are retried synchronously by the live callback, including
beyond the nominal cleanup grace, until exact raw-status reap or proven custody
loss. `ECHILD` or wrong identity proves custody loss, remains
`outcome_unknown`, and makes the one-shot supervisor worker exit closed. This
does not widen Core's separate, accepted bounded parent-channel-loss teardown:
after its bounded cleanup attempt Core may end the whole worker, and this
trusted-host contract makes no containment or no-survivor claim under
persistent OS-primitive failure.

The handler is intentionally absent from Core's generic invocation table even
though the typed computer facet records it: `provider_handler_count == 1` and
`provider_handlers == ()` are the expected boundary. Generic capability
invocation remains denied. On the exact qualified local host, the public Core
mount, resource listing, supervised prepare/presenter flow, execution service,
durable terminal inspection, and clean shutdown path complete one real
`/usr/bin/printf` operation through the dedicated supervisor. A separate
mounted proof kills the exact application parent while a real long-lived
payload is active and observes normal sealed cancellation, payload cleanup,
and worker exit without a production lifecycle hook.

Installation, enablement, or activation alone still grants no execution
authority. CLI, HTTP, and computer-capable agent adapters are not present in
this repository slice, and the native proof makes no claim for another host,
interpreter build, macOS release, or platform.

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

Core now owns the direct CLI/HTTP composition paths and ADR-123's distinct
finite Run-delegated computer role. They remain outside this provider-only
repository: its native proof establishes neither those public surfaces nor the
agent composition path, and direct local approval does not imply Run
delegation.

Administrator execution, workspace isolation, remote/cloud providers,
PTY/background sessions, secret injection, file capture, and artifact
materialization remain independent contracts. An unavailable isolated resource
must never downgrade to trusted-host execution, and execution streams or host
paths are never artifacts by implication.

## Verification

Run `scripts/verify.py` with the exact pinned Core virtual-environment Python.
It checks the clean Core pin, registration boundary, preserved historical
fixtures, the exact native-mechanics test set, and a separate zero-skip public
Core mount/supervision execution proof. Only the qualified host can produce the
native execution-readiness message. An ineligible runtime on which the source
suite can run receives an explicit source-only result that is not readiness
evidence. Even the native result does not verify CLI, HTTP, agent roles,
another host, or another platform.
