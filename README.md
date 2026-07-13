# Branespace local computer-resource plugin

This repository is at the design checkpoint immediately before the
provider-local Phase 2 isolation-backend spike.

The sole evaluated target is Debian 13/trixie amd64 with the provider-local
Bubblewrap + static preflight verifier/launcher/trampoline + transient systemd
user-scope/cgroup-v2 backend. It is unavailable because systemd v257's
pidfd-input scope attachment still performs a racy numeric cgroup move. There
is no fallback, and the runner spike is not authorized.

- Core evidence is pinned read-only in [`CORE_PIN`](CORE_PIN).
- The current design and sole backend selection are in
  [`REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md`](REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md).
- The earlier Phase 1 record is retained as historical context only.

There is currently no runner, plugin manifest, contract package, provider
handler, registered capability, or production activation in this repository.
