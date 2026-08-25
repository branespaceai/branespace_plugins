# Local macOS Computer Provider

A first-party branespace provider for one explicitly authorized execution
attempt as the current macOS user. It provides trusted-host execution, not a
sandbox.

The product philosophy and architectural north star live in `VISION.md` in the
Branespace Core repository. This repository documents only this provider's
current behavior and development boundary.

## Current provider

| Identity | Value |
| --- | --- |
| Plugin | `ai.branespace.provider.computer.local_macos` (`0.3.1`) |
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

macOS, Linux, and Windows providers are separate installable plugins with
separate identities and native gates. No universal runtime or cross-platform
fallback is planned.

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
`/usr/bin/cc`, and runs Ruff plus the exact 94-source, 24-native, and
2-Core-integration inventories as bounded process groups under one private
verifier temp root. The seven fixed Debian source-fixture skips remain the only
source skips; both native inventories require zero skips.

Running this repository-owned verifier directly establishes provider
conformance only. Production readiness additionally requires the exact
compatibility lock, the Core-owned wrapper gate, the frozen installed artifacts,
and the canonical release receipt. Run the direct verifier only after focused
development checks pass and the candidate is frozen. Even provider conformance
does not by itself qualify CLI, HTTP, Web Shell, agent composition, another
host, or another platform.

## Not provided

Workspace isolation, administrator execution, remote resources, PTYs,
background sessions, secret injection, file capture, and artifact
materialization require independent contracts. An unavailable isolated
resource must never downgrade to trusted-host execution. Captured streams and
host paths are not artifacts by implication.

The annotated tag `docs-baseline-2026-08-13` preserves the superseded design and
backend-selection records removed from the default branch after this production
milestone. Git history is the archive; those records are not current authority.
