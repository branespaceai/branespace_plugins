# Branespace local computer-resource plugin

This repository is at a design-only checkpoint for two distinct, immutable
Day 1 local-execution contracts: explicit trusted-host/admin argv execution
with no containment claim, and high-assurance workspace-isolated argv
execution. They share only a small operation membrane, never downgrade into
one another, and remain inactive pending independent conformance.

The evaluated Debian 13/trixie amd64 Bubblewrap + static preflight
verifier/launcher/trampoline + transient systemd user-scope/cgroup-v2 backend
remains rejected because systemd v257's pidfd-input scope attachment performs
a racy numeric cgroup move. `clone3(CLONE_INTO_CGROUP)` plus safely delegated
cgroup v2 is only the leading unimplemented candidate in the required isolated
track. No runner is authorized.

- Core evidence is pinned read-only in [`CORE_PIN`](CORE_PIN).
- The current two-contract decision, CLI host-user evaluation, independent
  gates, and multi-resource agent-binding requirements are in
  [`LOCAL_EXECUTION_CONTRACT_DECISION.md`](LOCAL_EXECUTION_CONTRACT_DECISION.md).
- The accepted rejected-systemd backend evidence record is
  [`REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md`](REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md).
- The earlier Phase 1 record is retained as historical context only.

There is currently no runner, plugin manifest, contract package, provider
handler, registered capability, or production activation in this repository.
