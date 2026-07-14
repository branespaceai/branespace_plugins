# Branespace local computer-resource plugin

This repository is at a fixture-only conformance checkpoint for two distinct,
immutable Day 1 local-execution contracts: explicit trusted-host/admin argv
execution with no containment claim, and high-assurance workspace-isolated argv
execution. They share only a small operation membrane, never downgrade into
one another, and remain inactive pending independent conformance. Executable
evidence is confined to test fixtures; it is unreachable from production and
currently records both real execution gates as NO-GO. The membrane
supports supervised authorization and explicitly user-approved finite
run/session delegation through one transport-neutral application-service
boundary. Direct CLI and typed HTTP are coequal Day 1 adapters to that service;
transport authentication is actor/origin authentication, not critical consent
or execution authority. Exact-byte artifact materialization is a separate
mandatory Day 1 contract with independent captured-stream and generated
workspace-file source gates. Stream-only materialization is not artifact-
complete, and exact execution intent/terminal are always the source anchors;
Run/Move apply only to genuinely agent-owned executions, so supervised
standalone executions remain eligible.

This work does not gate Core's current ADR-116 bounded model-only operation,
which has direct CLI and typed HTTP initiation. It gates only a future Day 1
computer-capable product profile, and it does not integrate with ADR-116's
current restricted provider context.

The exact current conformance target is Debian GNU/Linux 13.6 (trixie), amd64.
This repository makes no macOS or Windows support claim.
OS-specific providers remain independent, explicitly bound, and separately
conformance-gated; there is no cross-OS fallback or shared backend abstraction.

The evaluated Debian 13/trixie amd64 Bubblewrap + static preflight
verifier/launcher/trampoline + transient systemd user-scope/cgroup-v2 backend
remains rejected because systemd v257's pidfd-input scope attachment performs
a racy numeric cgroup move. `clone3(CLONE_INTO_CGROUP)` plus safely delegated
cgroup v2 remains the leading unavailable full-backend direction in the
required isolated track; only fixed-function P0 probes exist. It also requires
a separately proven pre-payload-exec release barrier
because clone does not order parent validation before child execution. No
runner is authorized.

For the first local artifact slice, the exact host-bound canonical ObjectStore
adapter is the accepted destination shape, subject to a verified write/readback
receipt. Plugin/provider/runtime-artifact destination identity is required only
when a real plugin-provided destination is explicitly selected. The rejected
historical systemd candidate's read-only workspace cannot pass the Day 1
generated-file gate. The current clone3 direction selects an operation-private
bounded writable output area, but its confinement and the independent pre-
terminal sealed-file source profile remain unproven P0s; the output mount and
cgroup must be gone before the execution terminal.

- Core evidence is pinned read-only in [`CORE_PIN`](CORE_PIN).
- The current two-contract decision, host authority modes, release-ordering
  correction, independent artifact gate, and multi-resource agent-binding
  requirements are in
  [`LOCAL_EXECUTION_CONTRACT_DECISION.md`](LOCAL_EXECUTION_CONTRACT_DECISION.md).
- The executable fixture-evidence ledger and conformance plan for trusted-host,
  clone3/cgroup-v2 isolated, and exact-byte artifact tracks is in
  [`NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md`](NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md).
- The accepted rejected-systemd backend evidence record is
  [`REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md`](REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md).
- The earlier Phase 1 record is retained as historical context only.

There is currently no production runner, plugin manifest, contract package,
provider handler, registered capability, or production activation in this
repository. Fixed-function launchers and probes exist only under the test
fixture tree and report both real execution gates as NO-GO on the current host.
