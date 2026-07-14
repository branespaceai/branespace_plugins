# Branespace local computer-resource plugin

This repository is at a design-only checkpoint for two distinct, immutable
Day 1 local-execution contracts: explicit trusted-host/admin argv execution
with no containment claim, and high-assurance workspace-isolated argv
execution. They share only a small operation membrane, never downgrade into
one another, and remain inactive pending independent conformance. The membrane
supports supervised authorization and explicitly user-approved finite
run/session delegation through one transport-neutral application-service
boundary. Exact-byte artifact materialization is a separate mandatory Day 1
contract, not execution behavior.

This work does not gate Core's current ADR-116 bounded model-only operation,
which has direct CLI and typed HTTP initiation. It gates only a future Day 1
computer-capable product profile, and it does not integrate with ADR-116's
current restricted provider context.

The evaluated Debian 13/trixie amd64 Bubblewrap + static preflight
verifier/launcher/trampoline + transient systemd user-scope/cgroup-v2 backend
remains rejected because systemd v257's pidfd-input scope attachment performs
a racy numeric cgroup move. `clone3(CLONE_INTO_CGROUP)` plus safely delegated
cgroup v2 is only the leading unimplemented candidate in the required isolated
track; it also requires a separately proven pre-payload-exec release barrier
because clone does not order parent validation before child execution. No
runner is authorized.

- Core evidence is pinned read-only in [`CORE_PIN`](CORE_PIN).
- The current two-contract decision, host authority modes, release-ordering
  correction, independent artifact gate, and multi-resource agent-binding
  requirements are in
  [`LOCAL_EXECUTION_CONTRACT_DECISION.md`](LOCAL_EXECUTION_CONTRACT_DECISION.md).
- The next design-only executable conformance plan for trusted-host,
  clone3/cgroup-v2 isolated, and exact-byte artifact tracks is in
  [`NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md`](NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md).
- The accepted rejected-systemd backend evidence record is
  [`REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md`](REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md).
- The earlier Phase 1 record is retained as historical context only.

There is currently no runner, plugin manifest, contract package, provider
handler, registered capability, or production activation in this repository.
