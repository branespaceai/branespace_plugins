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

`CORE_PIN` identifies the exact read-only Core compatibility coordinate.
Historical Debian isolation fixtures remain explicit `NO_GO` test evidence for
those candidates. In particular, the rejected systemd design could not close a
numeric-PID cgroup-attachment race without risking collateral movement after
PID reuse. The fixtures are neither current architecture authority nor macOS
readiness evidence.

## Develop

Run the smallest relevant source or integration test for the behavior being
changed. The source suites can exercise validation and fail-closed behavior on
an ineligible host, but they cannot qualify native execution there.

## Qualify a release

Run the exhaustive verifier with the virtual-environment Python from the exact
clean Core checkout recorded in `CORE_PIN`:

```bash
BRANESPACE_REPO=/path/to/exact-clean-branespace \
  /path/to/exact-clean-branespace/.venv/bin/python scripts/verify.py
```

The verifier distinguishes source-only success from native readiness and
requires zero skips in the native provider and Core mount/supervision suites
before it reports readiness. Run it only after focused development checks pass
and the release candidate is frozen. Even native readiness does not by itself
qualify CLI, HTTP, Web Shell, agent composition, another host, or another
platform.

## Not provided

Workspace isolation, administrator execution, remote resources, PTYs,
background sessions, secret injection, file capture, and artifact
materialization require independent contracts. An unavailable isolated
resource must never downgrade to trusted-host execution. Captured streams and
host paths are not artifacts by implication.

The annotated tag `docs-baseline-2026-08-13` preserves the superseded design and
backend-selection records removed from the default branch after this production
milestone. Git history is the archive; those records are not current authority.
