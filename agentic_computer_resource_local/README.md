# Local Computer Providers

A first-party branespace provider for one explicitly authorized execution
attempt as the current macOS user. It provides trusted-host execution, not a
sandbox.

The product philosophy and architectural north star live in `VISION.md` in the
Branespace Core repository. This repository documents only this provider's
current behavior and development boundary.

## Current provider

| Identity | Value |
| --- | --- |
| Plugin | `ai.branespace.provider.computer.local_macos` (`0.3.3`) |
| Provider | `ai.branespace.provider.computer.local_macos.current_user` |
| Capability | `computer.execute` |
| Contract | `computer.execute.trusted_host.posix_argv.v1` |
| Risk | `critical` |
| Trust | `trusted_host`; `containment=none` |

The provider owns literal POSIX argv transport, a sealed environment, bounded
binary output collection, cancellation and deadline escalation, and exact
direct-child custody. Core owns resource binding, consent, critical authority,
intent-before-effect ordering, supervision, durable terminal provenance, and
presentation through its public surfaces.

The same plugin also declares the separate critical provider
`ai.branespace.provider.computer.local_macos.current_user.artifact_acquisition`
for `computer.artifact.acquire.v1`, explicitly linked to this computer provider.
It reads one authorized absolute path into a bounded immutable byte response.
Core owns the independent acquisition approval, canonical artifact publication,
and any subsequent model disclosure. An execution grant, a filename in stdout,
or acquisition alone grants none of those later permissions.

Acquisition permits regular files only, refuses symbolic links in every path
component, and checks the opened file and anchored directory entries before
releasing content. It detects observed mutation or replacement and never
returns a partial snapshot. The operation obeys Core's byte ceiling up to
16 MiB. Cancellation and deadline checks occur between filesystem calls; they
cannot interrupt a syscall already blocked in the operating system. This is
trusted-host observation, not filesystem isolation or a transactional snapshot
against a malicious same-user writer.

Media metadata comes from common signatures or validated UTF-8 text, with
`application/octet-stream` for other bytes. The provider does not interpret a
model's supported formats or decode images. Model compatibility and exact
disclosure authorization remain separate host-owned checks.

With the macOS system Python available, Core can offer one approval for
directory listings and local reads inside a selected folder for the current
request. Sending an acquired file to a model still requires separate approval.

## Security boundary

- Commands run with the authority of the current local user. This profile does
  not isolate the filesystem, network, process tree, devices, or host account.
- Installation, enablement, activation, or sole availability grants no
  execution authority.
- Generic capability invocation remains closed. Core mounts the verified
  handler only through its dedicated typed computer supervisor.
- The provider never falls back to a weaker contract, another platform, or a
  substitute provider.
- A lost child or supervisor custody boundary becomes `outcome_unknown`; the
  provider does not retry or substitute the effect.
- CLI, HTTP, Web Shell, agent composition, and durable Core facts are host
  responsibilities, not routes or services supplied by this plugin.

## Compatibility

The production runtime is intentionally qualified against Darwin/POSIX, the
current non-root principal, one exact non-debug CPython build and ABI, the
private launcher implementation, and the shell identity. Registration fails
closed when its qualified properties differ, and resource resolution does the
same for shell identity. Native evidence applies only to the host and macOS
release on which it was produced; passing source tests on another host is not
execution-readiness evidence.

The macOS provider retains its existing native boundary. A separate
[Linux R&D candidate](plugins/provider.computer.local_linux/README.md) covers two
exact aarch64 LinuxKit pairs, Ubuntu 24.04's Linux 7.0.0 x86-64 Desktop
generic and Azure kernels, and CentOS Stream 10's 6.12.0 enterprise kernel
series from release 284 with the packaged CPython 3.14.8. The Ubuntu Azure
profile also admits aarch64. Actual kernel builds remain bound to each operation.
RHEL and production qualification require separate evidence.
A separate
[Windows R&D candidate](plugins/provider.computer.local_windows/README.md) now
passes signed-package installation, activation, approved execution and remount on
the exact CPython 3.14.8/Server 2025 build 26100/x86-64 test envelope.
Registration checks the CPython 3.14 ABI, Windows token, machine and required
Job and process-handle primitives. Each operation records the actual Windows
build and product type. The provider README identifies its native test hosts.
Use a standard Windows account for local computer tasks. Each platform has a separate
identity and native gate. The
historical Debian fixtures remain NO_GO evidence, not Linux readiness.
No universal runtime or cross-platform fallback is provided.

## Source layout

The installable source root is:

```text
plugins/provider.computer.local_macos/
  plugin.json
  branespace_computer_local_macos/
```

`CORE_PIN` preserves the last source-checkout rehearsal coordinate as historical
metadata only. The final Branespace compatibility lock owns the current Core
coordinate; the release verifier does not read a plugin-local Core pin.
The project may be a standalone checkout or the direct
`agentic_computer_resource_local` child of the shared plugin repository. Tests,
compilation and lint run from the project directory. Source verification checks
the entire containing repository before and after those phases, including its
sibling projects; it never searches arbitrary ancestor directories for Git.
Historical Debian isolation fixtures remain explicit `NO_GO` test evidence for
those candidates. In particular, the rejected systemd design could not close a
numeric-PID cgroup-attachment race without risking collateral movement after
PID reuse. The fixtures are neither current architecture authority nor macOS
readiness evidence.

## Develop

Run the smallest relevant source or integration test for the behavior being
changed. The source suites can exercise validation and fail-closed behavior on
an ineligible host, but they cannot qualify native execution there.

`pyproject.toml` fixes the repository policy at Python 3.14 with Ruff `E`, `F`,
`I`, `B`, `UP`, and `SIM`, plus deterministic formatting. There are no
per-file suppressions or excluded provider/fixture paths; the release verifier
runs both checks without a cache.

## Qualify a release

Run the exhaustive verifier with the Python from the fresh, noneditable Core
artifact environment and an exact one-manifest contract-data catalog
materialized by Core release tooling:

```bash
BRANESPACE_CORE_CATALOG_ROOT=/path/to/exact-core-contract-catalog \
  /path/to/artifact-venv/bin/python -I -B \
  scripts/verify.py --installed-core
```

The catalog's recursive inventory is exactly
`core.computer_resources/plugin.json`; it is admitted only as inert contract
data, never as executable Core source. The verifier rejects Core source-path
environment variables, requires every loaded `branespace.*` module beneath the
selected interpreter's installed package, binds repository custody to the
root-owned `/usr/bin/git`, binds fixture compilation to the root-owned
`/usr/bin/cc`, and runs Ruff plus the exact 111-source, 24-native, and
2-Core-integration inventories as bounded process groups under one private
verifier temp root. The seven fixed Debian source-fixture skips remain the only
source skips; both native inventories require zero skips.

Each source snapshot uses seven Git commands for at most 16,384 tracked files.
It checks the full index against the captured commit's tree and reads committed
blobs in one batch, retaining exact byte comparisons, file modes, ownership,
metadata stability and SHA-256 snapshot digests. Changed, untracked or ignored
material and hidden index flags remain refusals. Tool-input custody is kept in
`scripts/computer_sources.py`; installed Core and inert catalog checks live in
`scripts/computer_core.py`. The separate `scripts/test_verify_project.py` is a
focused R&D check, not a native conformance or release-qualification result.

Running this repository-owned verifier directly establishes provider
conformance only. Production readiness additionally requires the exact
compatibility lock, the Core-owned wrapper gate, the frozen installed artifacts,
and the canonical release receipt. Run the direct verifier only after focused
development checks pass and the candidate is frozen. Even provider conformance
does not by itself qualify CLI, HTTP, Web Shell, agent composition, another
host, or another platform.

## Not provided

Workspace isolation, administrator execution, remote resources, PTYs,
background sessions, secret injection, directory acquisition, and symbolic-link
resolution are not provided. Arbitrary remote computers require their own
providers. An unavailable isolated
resource must never downgrade to trusted-host execution. Captured streams and
host paths are not artifacts by implication.

The annotated tag `docs-baseline-2026-08-13` preserves the superseded design and
backend-selection records removed from the default branch after this production
milestone. Git history is the archive; those records are not current authority.
