# ADR-122 Transition And Current Execution Order (Not An ADR)

Date: 2026-07-22
Status: exact macOS provider mounted and natively executed; Core CLI/HTTP and finite agent role implemented; cross-repository live proof next
Governing authority: Core ADR-122 at the exact commit in `CORE_PIN`

This record tracks implementation order under the existing Accepted Core
boundary. It allocates no Core schema or authority. The provider-owned native
slice and its exact pinned-Core composition gate are implemented. Core owns the
inbound CLI/authenticated HTTP surfaces and ADR-123 finite Run-delegated
computer role outside this repository; their real cross-repository composition
proof is next.

## Immediate gates

1. Pin one committed, clean Core revision containing ADR-122 and its exact
   normative contract companion.
2. Stage exactly one independently installable macOS provider root.
3. Validate exact plugin/provider identity, critical risk, complete runtime
   artifacts, and POSIX-package reference.
4. Register one context-aware execution handler, one resource resolver, and one
   exact contract sidecar while keeping generic invocation closed.
5. Fail closed outside the exact qualified host, principal, interpreter build,
   ABI, private-launcher source/signature/closure shape, custody detachment by
   actual `_child_created = False` assignment plus exact-`False` readback, safe
   shell identity, and provider-owned principal sentinel.
6. Pass the complete dedicated native argv/process/custody matrix with zero
   skips on the qualified host.
7. Mount the exact staged artifact through pinned Core, expose one
   execution-ready resource, and pass public prepare/present/execute/durable
   inspection/shutdown with zero skips.
8. Preserve and run the historical Debian fixture evidence while labeling it
   historical rather than current product authority.

The dedicated native matrix covers exact argv/cwd/environment/principal
context, native shebang and `ENOEXEC` behavior, concurrent binary streams,
exact cap and cap-plus-one retention, exit/signal observation, pre- and
post-launch cancellation/deadline behavior, bounded high-FD error-pipe
observation, exact raw-wait launch-failure evidence, malformed launch framing,
no process-global launcher mutation, retained cleanup custody, TERM-to-KILL
ordering before exact reap, same-group best-effort cleanup,
detached-descendant survival, and the positive proof that cwd is not
containment. The separate Core integration proof covers the mounted supervisor
and public authority/service path plus real parent-loss propagation through a
long-lived payload; neither makes a cross-host portability claim.

The provider registers only on the exact qualified non-debug CPython 3.14.5
build and ABI for which its private `Popen` certainty invariant is
source-bound. Its per-attempt launcher clone replaces only that clone's `os`
global with a private nonblocking selector facade. Post-fork control
intervention is a permanent uncertainty taint; `Popen.returncode` is never
custody evidence. Once an exact PID is adopted, the callback retains immutable
exact-child custody synchronously and does not return while custody remains
owned. Non-`ECHILD` control or reap failures keep retrying synchronously in the
live callback, including beyond the nominal cleanup grace, until exact
raw-status reap or proven custody loss. `ECHILD` or wrong identity proves
custody loss, preserves `outcome_unknown`, and makes the one-shot supervisor
worker exit closed. Core's independently accepted parent-channel-loss boundary
remains bounded: after its bounded cleanup attempt it may end the whole worker,
and the trusted-host contract makes no containment or no-survivor claim under
persistent OS-primitive failure.

The dedicated Core provider supervisor supplies the exclusive callback and
direct-child ownership boundary that the earlier in-process observation lacked.
The verifier treats an altered test set, any skip in either dedicated macOS
suite, Core-pin drift, host/runtime ineligibility, or either dedicated-suite
failure as absence of native readiness evidence; source-only success cannot be
promoted to readiness. Historical Debian skips remain expected non-evidence.

## Next composition order

1. **Complete in Core:** Expose the existing direct-supervised service through
   matched CLI and HTTP adapters without creating a second execution path.
2. **Complete in Core and the Agentic Engine contract:** Bind the independently
   accepted computer-resource role into the agentic engine without provider
   imports or ambient authority.
3. **Next:** Run the all-four-plugin CLI and HTTP proof before beginning Linux
   and Windows provider implementations.

## Provider-family order

The first-product local family is macOS current-user trusted-host, then an
independently gated Linux current-user trusted-host provider, then an
independently gated Windows current-user trusted-host provider. These are
separate installable plugin roots and runtime identities. Shared test vectors
are permitted; shared production runtime modules, universal platform dispatch,
provider substitution, and cross-OS fallback are prohibited.

Workspace isolation, administrator execution, artifact materialization,
remote/cloud providers, PTY/session behavior, and additional and multi-resource
computer-capable agent roles remain independent later tracks. Their guarantees
are not weakened, but they are not conjunctive blockers for source-staging the
first honest trusted-host provider.

## Historical fixture evidence

The record below is preserved verbatim except for this authority label. Its
Debian target, working contract names, fixture-only status, and conjunctive
trusted-host/isolation/artifact gate describe the pre-ADR-122 checkpoint, not
the current implementation order.

# Historical: Three-Track Computer-Resource Conformance Plan (Not An ADR)

Date: 2026-07-14
Evidence repinned: 2026-07-15
Status: fixture-only conformance evidence in progress; no contract is active
Core evidence pin: `70afaa51b1c61060aae5be770c3adf88325ee661`

This record and its test-only fixture tree create no production runner,
provider handler, plugin or production manifest, capability package, Core
implementation, or ADR. Fixed-function native fixture launchers and probes are
not provider entrypoints and accept no production traffic. Working labels below
are not frozen contract identities. Linux fixtures and backend mechanics remain
local to this provider. The rejected systemd-scope candidate remains rejected.
No provider imports another plugin, discovers a plugin registry, relies on a
hidden or sole-provider default, receives a generic capability invoker, retains
host context after the operation, or obtains ambient cross-resource authority.
No E2B, Modal, Docker, Azure, remote-machine, or universal isolation/backend
abstraction is introduced.

The exact current conformance target is **Debian GNU/Linux 13.6 (trixie),
amd64**. No macOS, Windows, other-release, or other-architecture support
or portability claim is made. Every OS-specific provider remains independently
identified, explicitly bound, and separately conformance-gated. Unsupported
platforms fail before effect; there is no cross-OS fallback, substitution, or
shared backend implementation.

## Core Evidence Repins And Product-Gate Corrections

The Core worktree was clean at the exact pin above. The prior evidence
correction remains in force: the existing bounded
`agent.run.single_move.model_only.v1` operation has both trusted CLI and typed
`POST /api/v1/agent-runs` HTTP initiation. Those surfaces already existed at
the immediately previous pin and are unchanged by this repin. The generic
capability HTTP path still rejects `agent.run`, and the typed operation adds no
computer resource, tool, output artifact, cancellation, background delegation,
or generic invoker. See Core ADR-116 lines 99-123, 141-181, 183-227, and
331-344; ADR-040 lines 121-184; and ADR-023 lines 45-74 and 121-145 at this
pin.

Therefore:

- acceptance of Core's current bounded model-only ADR-116 operation is
  independent of computer-resource availability and is not blocked here;
- this plugin does not integrate with `AgentRunProviderInvocationContext`,
  which remains model-only and exposes only bound model inference; and
- only a future Day 1 **computer-capable product profile** is blocked until a
  conforming trusted-host resource, a conforming workspace-isolated resource,
  separately accepted multi-resource authority, and exact-byte artifact
  materialization pass independent gates and then compose.

The exact Core delta from `ec13156926164922ad0b42b2cdce408e085ce6c8` to the
current pin is the single commit `Harden SQLite journal mode integrity`:

- the project blueprint now selects rollback-journal `DELETE` as the current
  runtime baseline and requires a fixed-runtime concurrency proof before WAL;
- writable kernel, existing-kernel, and plugin-owned database connections share
  one configuration path that sets the busy timeout and foreign keys, requests
  `PRAGMA journal_mode=DELETE`, validates SQLite's returned mode exactly, and
  closes and fails if configuration cannot be established;
- read-only Core connections no longer conditionally use `immutable=1`; they
  always use `mode=ro`, a bounded busy timeout, and normal SQLite locking; and
- Core tests cover recoverable WAL conversion without committed-data loss,
  locked conversion failure, unexpected-mode rejection, live read locking,
  plugin-database conversion, permission inspection, and the existing
  agent-authority race under real locking.

No Core schema migration, kernel/domain port, application-service signature,
surface, manifest, capability contract, or ADR changed. Core's `AGENTS.md`, ADR
register, and governing Accepted ADRs remain unchanged; only the blueprint's
SQLite implementation baseline was corrected.

This validated rollback `DELETE` mode and removal of immutable reads do not
alter either fixture contract. Fixture executable code imports no Core runtime;
the trusted-host fixture ledger is a separate raw-`sqlite3`, test-private
intent/terminal store with its own transactions and relies on neither Core
connection helpers, WAL, nor Core read-only URI behavior. The isolated P0
fixtures do not use SQLite at all. Consequently executable/argv/cwd/environment
semantics, exact provider/resource binding, supervised or delegated authority,
idempotency boundaries, cancellation, provenance, containment claims, and both
explicit `NO_GO` results are unchanged. Core may now fail closed under journal
mode or lock contention, but that supplies no authority and validates no
fixture row. The Core SQLite tests are compatibility evidence for this repin,
not computer-resource conformance evidence.

## Fixture-Only Evidence Ledger — Checkpoint After `1243867`

This is the first implementation evidence under this plan. All executable
source is confined to `tests/fixtures/**`, tests, and `scripts/verify.py`.
There is no importable package, manifest, handler registration, listener,
capability identity, Core or agent-engine import, generic callback, retained
Core context, or production composition path. Trusted-host binaries are built
only into test-selected temporary directories. Isolated P0 binaries require a
new root-owned, non-writable TCB directory and an exact no-follow build receipt.
No native binary or receipt is committed.

The development host for this checkpoint is macOS 26.5.2 / Darwin 25.5.0,
arm64. It is intentionally unsupported. It can verify source structure,
platform rejection, pure authority/ledger behavior, and non-Linux native
stubs; it cannot produce a trusted-host or isolated Debian conformance pass.
No Docker/container result may substitute for the required bare Debian 13.6
amd64 VM.

| Command | Observed result on this checkpoint | Meaning |
| --- | --- | --- |
| `python3 scripts/verify.py` | Exit `0`; the 37-test suite passes: unittest reports `Ran 37 tests` and `OK (skipped=7)`; all seven skips are the Debian-only trusted-host cases | Repository/test-fixture integrity only, never a contract PASS. A skipped case supplies no target evidence, and the command itself prints this warning. |
| `python3 tests/fixtures/trusted_host/evidence_status.py` | Exit `2`, `overall=NO_GO`, `status_kind=static_availability_only`, `reason=unsupported_platform:darwin:arm64`; every `TH-*` row is `NOT_RUN` | This command deliberately consumes no runtime receipt. The ordinary-user subject exists but is inactive and has no qualifying target evidence. Per-source SHA-256 values bind the static fixture/test surface only. |
| `python3 tests/fixtures/isolated_p0/fixture.py status` | Exit `2`, `overall=NO_GO`; `ISO-P01=FAIL`, `ISO-D01/C01/B01/L01=NOT_RUN`; `full_isolated_runner_authorized=false` | The isolated backend remains unavailable and no full runner may begin. Even on the target, platform preflight can report only `PRIMITIVE_PASS`; `ISO-P01` stays `NOT_RUN` until the complete F0 matrix exists. |

This repin performed no target-host execution because the current host is not
the target. The next fixture execution may occur only on an exact disposable
bare Debian GNU/Linux 13.6 amd64 environment; Docker, another container, or any
other Linux release is not evidence. Passing all seven trusted-host target
tests would provide evidence for those seven cases only and must not mark a
complete `TH-*` row passed. Administrator execution remains unavailable until
a one-use broker is selected and proven. An isolated `PRIMITIVE_PASS` remains
evidence only for its fixed oracle: it cannot authorize a full runner, pass an
isolation row, or change the explicit `NO_GO` status.

The ordinary-user fixture currently supplies:

- a closed exact-platform/non-root/operator-sentinel preflight that rejects this
  host before compile or spawn. The sentinel is test-host opt-in, not proof of
  bare-machine or full platform conformance;
- a provisional fixture bound of at most 128 argv entries including provider-
  set `argv[0]`, with `sum(UTF-8 bytes + one NUL per entry) <= 65,536`;
- a Linux-only `openat2` no-symlink/no-magic-link launcher with an FD-pinned
  regular ELF inode, final path-object fingerprint revalidation, and
  `execveat(..., AT_EMPTY_PATH)`. It has no `PATH`, shell, `ENOEXEC`, or path-
  exec fallback. It explicitly records dynamic dependency identity as
  unverified and `entry_bytes_immutable=false`: an open FD does not stop a
  same-user in-place write. Scripts/shebangs, in-place byte mutation,
  interpreter, and transitive-dependency cases therefore remain unpassed;
- fixed environment, stdin EOF, no PTY, close-on-exec control FDs, concurrent
  drains with independent stream and combined response retention bounds,
  pre-admission cancellation, deadline/cancel escalation, a finite
  post-termination observation cutoff that becomes `outcome_unknown` if the
  child cannot be observed dead, and unconditional
  `containment=none`/`cleanup_guarantee=false` claims;
- a separate synthetic host-held provider/resource/contract/policy/authority
  binding plus exact launcher path/digest/device/inode. The fixture revalidates
  it and executes those bytes from a sealed memfd snapshot; exact single-use
  supervised approval and a complete explicit finite Run/session delegation
  JSON scope provide atomic operation-count consumption, expiry, revocation,
  and subject-terminal checks. An in-flight concurrency budget is not yet
  implemented and the broader `TH-A*` row remains unpassed; and
- a private SQLite fixture ledger that commits byte-free intent before payload
  spawn and one host-owned terminal after return. It stores the host binding,
  authority kind, launcher digest and plan digest plus bounded observations,
  never argv, output bytes, secrets, provider exception text, or a production
  schema identity.

Pure/unit oracles exercise portions of `TH-PL01`, `TH-A01..05`,
`TH-C01/D01..02/I01`, and `TH-R01..02`. The Debian-only black-box tests cover
literal argv/fixed environment/cwd/FD/TTY/stdin observation, stream/combined
output overflow, deadline, cancellation including pre-cancel, post-acceptance
`execveat` failure, pre-exec path replacement, and positive ambient
outside-cwd access with no containment claim. Those black-box tests have not
run, and the remaining adversarial cases in every broader `TH-*` row are still
required. In particular, no direct CLI/typed-HTTP application service,
idempotency/fault matrix, detached-descendant matrix, or administrator broker
has been implemented. No `TH-*` row is marked fully passed here.

The isolated tree supplies four fixed-function P0 fixture components. They do
not collapse the four independent admission, placement, release-ordering, and
lifecycle gates:

Its platform preflight rejects Docker/Podman marker files and any container
reported by `systemd-detect-virt --container`, but remains only a primitive;
the external bare-VM/F0 manifest proof is still absent.

1. `admission_probe.c` tests an anonymous one-operation `SOCK_SEQPACKET`
   primitive, exact message-to-sealed-plan byte comparison, kernel credentials,
   distinct numeric fixture UIDs, `no_new_privs`, and non-dumpable processes.
   Even a
   `PRIMITIVE_PASS` leaves exact transport-neutral host-to-long-lived-owner
   endpoint delivery unproven and therefore cannot pass `ISO-D01`.
2. `clone_barrier_probe.c`, `trampoline.c`, and `marker.c` accept no arbitrary
   payload. In a predelegated operation leaf they test one raw
   `clone3(CLONE_INTO_CGROUP | CLONE_PIDFD)`, initial and trampoline pidfds,
   exact leaf census/revalidation, forced child-first delay, exact READY/
   RELEASE+EOF, successful negative-case injection, exact rejection exit,
   membership plus all five limit readbacks twice immediately before release,
   exact child wait and pre-return empty-leaf proof, and valid/corrupt/EOF
   fixed-marker cases. A primitive pass does
   not replace the required external kernel exec observer, complete TCB and
   setup census, or every negative row in `ISO-C01/B01`.
3. `lifecycle_owner.c` and `fixture-lifecycle.service.in` provide only a
   disposable-VM watchdog fixture with the exact selected supervision
   properties. The wrapper renders only from the receipt-verified, root-owned
   read-only template snapshot and also requires it to equal the fixture's
   exact closed template bytes. It rejects unit-language characters in the
   TCB path, requires no drop-ins or condition/pre/post/reload/stop commands,
   and reads back the critical runtime properties, exact `ExecStart`, empty
   `ExecStartEx` flags and environment before start.
   Fixed owner exit/stop/main-deadlock/capture-stub-stop modes use a
   grandchild-ready barrier, keep every descendant in the same service control
   group, and use pidfds for external old/current-tree observation. A candidate
   pass is emitted only after bounded stop/kill fallback, final pidfd and cgroup
   residue checks, checked reset, unit removal/reload and not-found readback all
   succeed. Partial exclusive-unit writes are removed or enter the same cleanup
   path. This is not the 1,000-cycle, D-state,
   schedulable-bound, leaf-removal, counter, reboot, or complete residue proof
   required by `ISO-L01`.
4. `fixture.py` builds only as root under a canonical root-owned path with a
   closed compiler environment. It records pre/post no-follow source identity,
   compiles root-owned read-only source snapshots, records compiler plus
   per-binary digest/inode/mode and static ELF facts, then makes the build tree
   non-writable. Every run revalidates source, snapshot and binary receipts with
   no-follow opens. It runs admission as fixture root, clone/barrier cases only
   when the exact caller cgroup matches the supplied non-root delegated root,
   and one lifecycle mode using an exclusively created ephemeral unit under
   `/run/systemd/system`. Every clone operation leaf is killed, observed empty,
   and removed even after a failed native case.

The target commands are deliberately separate; no aggregate command can turn
primitive results into backend availability:

```text
python3 tests/fixtures/isolated_p0/fixture.py build --build-dir <root-owned-TCB-dir>
python3 tests/fixtures/isolated_p0/fixture.py run-admission --build-dir <root-owned-TCB-dir>
python3 tests/fixtures/isolated_p0/fixture.py run-clone-barrier --build-dir <root-owned-TCB-dir> --delegated-root <service-owned-cgroup-root>
python3 tests/fixtures/isolated_p0/fixture.py run-lifecycle --build-dir <root-owned-TCB-dir> --mode <fixed-mode>
```

`build`, `run-admission`, and `run-lifecycle` require fixture root;
`run-clone-barrier` requires the exact predelegated non-root service UID and
its own current cgroup as `--delegated-root`. These roles are test-fixture
prerequisites, not an elevation or deployment interface.

Any missing prerequisite, native failure, timeout, residual process/leaf, or
uncertain cleanup remains `NO_GO`. A `PRIMITIVE_PASS` is only evidence for that
one fixed oracle. The full isolated runner remains prohibited until safe
admission, atomic clone placement, external-observer-backed pre-exec ordering,
and crash/deadlock-surviving cleanup each pass their complete independent P0
matrix. `ISO-GW01` and every non-P0 isolation row remain unimplemented.

No generated-file capture or materialization operation is implemented. The
only capture-named P0 process is a non-reading fixed lifecycle stub inside the
same exact service cgroup; it tests cleanup ownership and has no path, provider
selection, Core callback/context, artifact authority, mount/root FD handoff, or
cross-plugin behavior. Track 3 remains wholly unavailable.

## Three Independent Gates

The two execution tracks share only one computer-execution operation's
genuinely common semantics: exact host-authored provider/contract/resource/
policy binding; an immutable canonical plan; exact authority; pre-effect
intent; duplicate suppression; at-most-one terminal fact; a narrow operation-
affine cancellation signal; bounded observations; and provider/authority/
resource/runtime-artifact-specific provenance. They do not share an isolation
implementation, privilege mechanism, filesystem verifier, or cleanup backend.
Track 3 is a separate materialization operation. It reuses only generic host
patterns for binding, authority, idempotency, provenance and direct surfaces;
object/graph effects never enter or widen the computer-execution membrane. Its
file profile has a separately authorized provider-local capture phase after
payload completion and before cleanup/terminalization; that phase creates only
a transient sealed observation and supplies no execution or artifact authority.

`trusted_host.argv.v1` and `workspace_isolated.argv.v1` remain immutable,
non-substitutable working labels. Their claims derive from the selected
provider contract, never from request metadata. Missing eligibility fails
closed; no provider, authority form, resource, contract, or isolation fallback
is permitted. Materialization is a third operation, not execution behavior.

A future Run may bind a finite set containing more than one exact computer
resource across providers and contracts. Every resource has independent scope,
budget, revocation, and provenance, and every execution names exactly one
member. The engine receives the typed role and finite bindings, not a registry,
provider object, retained host context, family-wide handle, or fallback route.

Every test named below must become an unattended executable test with a
deterministic pass/fail oracle. Black-box release tests must exercise the exact
production artifact and bounds; instrumented race hooks may supplement but not
replace them. One failed required test makes only that exact provider contract
unavailable.

## Existing Core Substrate And Patterns Reused Without Expanding Them

| Existing Core substrate or accepted pattern | Reuse in these plans | What it does not supply |
| --- | --- | --- |
| ADR-097 explicit multiplicity and host-authored operation binding | Exact selected provider; no sole-provider default or fallback | A computer resource schema, multi-resource agent role, or Linux verification |
| Scoped grants | Complete scope JSON, canonical digest, active/revoked state, actor/time, and grant/revoke facts | Direct/session subject, expiry, versions, budgets, atomic allowance reservation, or consent |
| ADR-023 command admission and `local.cli`/`local.http` origins | Coequal Day 1 direct CLI and typed HTTP adapters call one typed transport-neutral application service | User consent, capability authority, provider binding, or a generic command bus |
| ADR-040 bounded idempotency | Canonical request digest, atomic reservation, conflict and duplicate suppression | Authority, permanent semantic deduplication, result-byte replay, or domain truth |
| ADR-034/116 durable patterns | Host-authored intent, terminal, causal relation, strict readback, and `outcome_unknown` discipline | Computer execution schemas, cleanup truth, or provider-authored provenance |
| ADR-118 activation/runtime-artifact facts | Exact provider implementation revision in binding and provenance | Provider self-conformance or a computer contract package |
| ADR-065, the `ObjectStore` port/canonical local adapter, and object/brane/relation services | Exact host-bound `put/get` plus exact-byte object and artifact/version graph primitives | Verified destination receipt, materialization command, authority, source handoff, contextual relation schema, or non-brane target validation |

These are reused through new computer-specific application services only after
contract review. The host-owned service may compose the internal ObjectStore
substrate; the plugin receives no ObjectStore port or direct Core service. The
generic capability invocation envelope is not used, and no current ADR-116
provider context is retained or widened.

## Track 1 — Trusted-Host/Admin Execution

### Claim and smallest coequal direct-surface profile

The conformance subject is one frozen Debian GNU/Linux 13.6 (trixie) amd64
reference image, initially as the invoking OS user and, through a separately
qualified exact resource, as an
administrator principal. It accepts an explicit absolute executable path,
bounded argv, and absolute cwd; sets `argv[0]` to the executable path; performs
no `PATH` lookup, command-string parsing, implicit shell, or `ENOEXEC` shell
fallback; uses stdin EOF and no PTY; constructs only `LANG=C`, `LC_ALL=C`,
`HOME=/nonexistent`, `TMPDIR=/nonexistent`, and provider-derived `PWD`; accepts
no secret input; and enforces the candidate 30-second provider deadline,
1-MiB-per-stream and 3-MiB-response bounds, and one active operation per
provider instance already recorded in the decision.

This contract makes **no containment claim**. `cwd` is not a filesystem scope;
sanitized environment is not isolation; the payload retains all filesystem,
network, IPC, device, process, credential-store, and ambient elevation powers
of its exact principal; detached descendants and effects may survive cancel or
return. “No secrets by default” means no secret-bearing request channel, not
inability to reacquire ambient credentials. These warnings are part of consent,
inspection, response, and provenance.

The complete authority remains path-based JSON. The provider owns no-follow OS
resolution, executable/dependency observation, object pinning where promised,
spawn, and immediate pre-spawn revalidation. Core binds strings and policy but
makes no provider-specific filesystem claim.

Each critical invocation uses exactly one host-selected authority form:

1. a single-use supervised confirmation over the frozen exact plan; or
2. one atomically consumed allowance from a user-approved finite Run/session
   delegation containing complete scope JSON, subject lifecycle, exact
   resource/provider/contract/runtime artifact, path/argv predicates, limits,
   validity window, operation count, and concurrency budget.

The host authorizes every operation. The agent cannot approve, widen, renew,
rebind, or hold the delegation. An administrator resource additionally needs a
fresh, non-exportable, one-use launch authorization after intent; no password,
sudo cache, askpass path, PTY, bearer token, or reusable elevation handle may
reach the provider request, payload, agent, or durable facts. Until one exact OS
broker passes its subgate, administrator execution is unavailable.

### Required fixtures

- A disposable bare Debian GNU/Linux 13.6 (trixie) amd64 VM with captured
  kernel, glibc,
  package, mount, and filesystem facts; ordinary test user, unrelated peer,
  root, and synthetic data only.
- Two independently activated provider fixtures with distinct plugin/provider,
  manifest, sidecar, and runtime-artifact identities and spawn counters.
- Native helpers for exact argv/env/cwd/uid/gid/FD/TTY observation; output
  flooding; signals; fork/double-fork/`setsid`; outside-cwd filesystem,
  loopback, and Unix-socket access; loader/`dlopen` and descendant execution.
- A no-follow path tree with symlink/magic-link/special-file cases and atomic
  executable/cwd replacements; synthetic ambient credential, environment, FD,
  network, socket, and process markers.
- Deterministic barriers at plan, consent, reservation, intent, provider entry,
  path pin, pre-spawn validation, spawn, terminal commit, and readback; SQLite
  commit/readback faults, fixed clock, concurrent CLI and HTTP clients, and a
  synthetic host-owned Run/session that is not ADR-116 provider context.
- Administrator tests add one selected root-owned one-shot launch broker.
  Cached/passwordless sudo is a negative fixture, not proof.

### Executable adversarial tests

| IDs | Automated stimulus | Required oracle |
| --- | --- | --- |
| `TH-PL01` | Vary Debian release/architecture/host facts; present macOS, Windows, other Linux, and independently bound OS-provider fixtures; fail the exact Debian provider while another is healthy | Only the exact Debian GNU/Linux 13.6 amd64 binding is eligible; unsupported platforms and binding drift reject before effect; another OS/provider never substitutes |
| `TH-B01..04` | Coexistence of A/B providers; A failure; omitted selector with one or two providers; request-supplied risk/admin/isolation/provider; activation/resource/artifact drift; inspect stored scope | Only the exact bound provider runs; omission, metadata authority, drift, and fallback fail pre-effect; complete path/policy JSON is durable and no opaque id substitutes for it |
| `TH-P01..03` | Relative/padded/symlink/magic/special/non-executable paths; rename/inode swap before spawn; dynamic loader, `dlopen`, interpreter and descendant fixtures | Provider-local no-follow checks and final revalidation stop drift; Core claims no OS verification; provenance never overclaims transitive code identity |
| `TH-X01..03` | Shell metacharacters, whitespace, empty/option-like arguments, explicit `/bin/sh`, text `ENOEXEC`, and exact argv count/byte edges | Arguments arrive byte-for-byte; no expansion or fallback occurs; explicit shell is only the approved executable; bounds fail before spawn |
| `TH-E01..02` | Seed `PATH`, `LD_*`, SSH/cloud/DBus markers and every provider/control FD; read stdin and test TTY | Payload sees only fixed environment and exact stdio, stdin EOF, no PTY, credential, authority, database, cancel, or control FD |
| `TH-N01..02` | Read/write outside cwd, use loopback/Unix services and ambient credential; double-fork/`setsid` and act after direct-child exit/cancel | Accessible actions may succeed; every surface still reports `containment=none`; no tree-clean or ceased-effects claim is made |
| `TH-A01..05` | Mutate/replay/expire/race supervised decisions; authenticated CLI and HTTP without consent; CLI/HTTP origin spoof; authority fields in arguments/body; replay inside each origin; submit equal argv/same caller key across CLI and HTTP; reuse a host-issued operation id from the other origin; scope, subject, Run, provider, path, limit and digest substitutions; concurrent allowance, revoke, expiry, terminalization and drift races | Exact supervised plan consumes once; CLI authentication and HTTP bearer authentication are not consent or execution authority; both adapters use the same semantic schema/admission logic while binding actual origin; duplicate/conflict scope includes exact origin+authority+binding+request; equal cross-origin commands require separate authority and remain distinct; foreign-origin operation id is inspection/conflict, never re-initiation; full JSON is evaluated; revoke-before-admit blocks and revoke-after-admit only blocks later work |
| `TH-ADM01..02` | Two admin operations plus pre-spawn failure, replay, crash, marker scan, broker removal/failure | Each gets at most one fresh non-exportable authorization; none leaks or is reacquired after uncertainty; missing broker makes admin unavailable with no user-resource downgrade |
| `TH-O01` | Concurrent alternating/binary stdout/stderr at cap and cap+1, blocked stream, retained descendant writer | Drains do not deadlock or exceed bounds; overflow is typed and bounded; retained writer cannot extend provider deadline |
| `TH-T01..02` | Wrong/duplicate cancel and cancel at every barrier, exit/deadline races, fork/session escape, ignored signals, observation failure | Only exact operation is signalled; no post-cancel spawn; result reports attempted/observed direct-child/group actions, never guaranteed tree cleanup |
| `TH-C01`, `TH-D01..02`, `TH-I01` | Kill request/provider after intent or spawn; fail intent/terminal commit/readback; forge terminal identity; concurrent duplicates within each exact origin/scope; equal commands/same caller key and foreign host-operation id across CLI/HTTP | No unproved-intent effect or uncertain retry; intent-only/`outcome_unknown` remains; host owns terminal truth; each exact origin/scope causes at most one effect; cross-origin calls never reuse authority or collapse and foreign operation ids cannot re-initiate |
| `TH-R01..02` | Put unique secrets/content in argv, output, env and exceptions; provider returns foreign identity and false containment/cleanup | Sensitive values stay out of durable/log data; host synthesizes exact provider/resource/authority/artifact and claim truth |

### Exact remaining host/Core mediation

| Missing mediated boundary | Exact contract requirements |
| --- | --- |
| Trusted execution application service | **Consumer:** coequal Day 1 direct CLI and typed HTTP adapters, any later web/mobile adapter, and the future typed computer role call the same service. **Provider:** one exact activated trusted provider. **Authority:** exact critical supervised decision or atomically reserved delegation allowance; transport authentication establishes actor/origin/channel only. **Lifetime:** one intent-to-terminal operation; provider context revoked on return. **Revocation:** serializes with admission; later revoke is not cancel. **Failure:** authenticated transport without consent/authority denies pre-effect; never retry uncertain dispatch; no fallback. **Provenance:** origin/actor or delegation version, optional Run/session, exact provider/contract/resource/principal/policy/runtime artifact, plan/idempotency/cancel, budget and bounded observations. |
| Consent and finite delegation | **Consumer:** the same application service. **Provider:** host authentication/consent plus scoped-grant storage. **Authority:** complete user-approved JSON, never a digest/id bearer. **Lifetime:** earliest expiry, subject terminalization, revocation, exhaustion, or binding drift. **Revocation:** atomic against allowance+intent reservation. **Failure:** uncertainty consumes the allowance; no refund/replay. **Provenance:** consent method/warning/version and budget before/reserved/remaining, never credentials. |
| One-use administrator launch | **Consumer:** exact admitted admin operation. **Provider:** selected OS broker. **Authority:** one non-exportable operation/plan-bound launch authorization. **Lifetime:** acquisition after intent through at most one spawn; destroy on every pre-spawn path. **Revocation:** unconsumed authorization closes; launched privilege is not revoked. **Failure:** uncertain consumption forbids reacquisition/retry. **Provenance:** broker method/outcome only, no elevation material. |
| Typed delivery, idempotency, terminal facts and cancel | **Consumer:** coequal Day 1 direct CLI and typed HTTP adapters, any later web/mobile adapter, or future accepted computer role. **Provider:** the host computer-execution application service, which alone invokes the already bound exact handler. **Authority:** authenticated command origin plus the separate execution authority above; origin never self-authorizes. **Lifetime:** origin-scoped command reservation and durable execution history; cancel is one operation-affine signal. **Revocation:** within-scope duplicates or wrong-operation cancel do nothing; cancel authority ends at terminalization. **Failure:** exact-origin conflict suppression and `outcome_unknown`; a foreign-origin host operation id is inspect/conflict only; no reusable cancellation/PID API. **Provenance:** host-authored intent and at-most-one terminal with provider observations only. |

Linux path handling, dependency observations, FD/environment construction,
spawn, stream drains, monotonic timing, signals, and redaction are plugin-local.

## Track 2 — Workspace-Isolated Execution

### Exact candidate and availability rule

The sole conformance direction is one exact Debian GNU/Linux 13.6 (trixie)
amd64 composition. Its initial evidence envelope is Debian's exact qualified
6.12-series kernel build, systemd `257.13-1~deb13u1`, and Bubblewrap
`0.11.0-2+deb13u1`; installed binary/package/TCB digests and configuration must
be frozen by the run rather than accepted by version comparison:

- a provider-local, distinct-credential, single-threaded static lifecycle owner/
  launcher in a safely delegated unified-cgroup-v2 subtree;
- an operation-private, FD-pinned leaf populated by exactly one
  `clone3(CLONE_INTO_CGROUP | CLONE_PIDFD)` call;
- the exact Bubblewrap binary/loader/library closure and trusted final static
  trampoline, all allowlisted pre-release TCB identities, with a private READY/
  RELEASE barrier before the one payload `execve()`;
- requalified Bubblewrap user/PID/mount/network/IPC namespaces, private mounts,
  and a provider-created synthetic `/workspace` mount root containing exactly a
  no-follow-pinned read-only input bind at `/workspace/input` and an operation-
  private writable tmpfs at `/workspace/generated`. The host's explicit cwd must
  equal the bound input root and maps only to `/workspace/input`. The synthetic
  layout prevents an input path from colliding with either reserved mountpoint.
  Root/input remain read-only; the generated mount is `nodev,nosuid,noexec`, has
  exact mount identity, contract-fixed `size=` and `nr_inodes=` values with
  mount/statfs readback, no host backing path, and an exact nonzero
  `RLIMIT_FSIZE`/logical sparse-file ceiling. Landlock grants create/write/
  truncate/remove/refer rights only there, and seccomp admits only the
  corresponding non-mount filesystem calls. Exact values and setup/readback
  primitives remain P0 inputs to freeze before full isolated-runner
  implementation.
  The sealed static-ELF entry image, fixed environment/FDs, direct bounded argv,
  at most 65,536 raw stdin bytes, and bounded streams remain; and
- a separately trusted host service supervisor/delegator whose exact
  owner-death and watchdog behavior kills the provider service cgroup and all
  operation leaves. The concrete candidate is a root-owned system unit running
  under one static dedicated service UID with `Type=notify`,
  `NotifyAccess=main`, `Delegate=cpu memory pids`, `KillMode=control-group`,
  `WatchdogSec=1s`, `WatchdogSignal=SIGKILL`, `SendSIGKILL=yes`, and
  `Restart=on-failure`. Only the owner's single nonblocking main event loop may
  emit watchdog heartbeats; the same loop owns operation timers, cancellation,
  cgroup event handling and release. Restart reports not-ready, kills/censuses
  every leaf in the delegated root, and accepts nothing until it is empty.
  systemd may be tested in only this service-supervision and initial-delegation
  role, never for transient scope creation or post-spawn task attachment.

The earlier Bubblewrap + transient systemd user-scope candidate remains
**rejected**: its verified pidfd is followed by a racy numeric `cgroup.procs`
move. There is no `fork()`/write-`cgroup.procs` fallback. A pre-frozen-cgroup
release mechanism is not selected for this plan and cannot silently substitute
for the trampoline barrier.

The candidate remains **unavailable**. The plan selects a subject to disprove;
it does not assert feasibility. Safe delegation and crash/deadlock-surviving
lifecycle enforcement are P0 gates. If the exact service supervisor cannot
prove them, this backend fails and no isolated provider is exposed.

The generated-output **execution boundary** is also P0. `ISO-GW01` proves only
the synthetic layout, write confinement, exact mount quotas, execution-time
cgroup accounting, hostile-process exclusion, and unconditional pre-terminal
workspace/cgroup cleanup. The lifecycle owner retains only non-exported,
close-on-exec provider-owned namespace/root handles during the one provider
call, runs non-dumpable, and must prove that the payload and unrelated same-UID
processes cannot reach those handles through `/proc`, namespace entry, FD
duplication, or another service path. It observes the payload leaf empty and
closes every payload-writable FD before any source capture or cleanup. tmpfs
`size=`/`nr_inodes=` are the storage bounds; cgroup memory is claimed only while
the execution leaf exists, never as post-terminal retention accounting.

Exact file capture is the independent Track 3 gate. Only after the host has
reserved independent capture authority and durably committed its capture intent
may it mediate one operation-affine call to the separate source role/contract on
the exact same local provider/resource/lifecycle owner. Capture absence or an
ordinary source-semantic failure still forces output unmount, namespace/FD
closure, leaf removal, and an honest terminal observation; only when all those
steps and terminal readback succeed may the payload outcome remain unchanged.
Source-helper hang/stop/deadlock, failed unmount/closure/removal, owner crash, or
other cleanup uncertainty is an isolated-contract failure/pending outcome, not
an artifact-only failure, and can never produce successful isolated cleanup.
No output mount, namespace handle, provider/Core context, registry route, or
ambient filesystem authority survives provider return. Failure of `ISO-GW01`
makes the isolated provider unavailable; a pure `ART-F*` source-semantic failure
instead leaves a clean isolated execution independently classifiable but keeps
the file-artifact gate and future product profile unavailable. The rejected
historical systemd candidate's read-only workspace satisfies neither the
generated-output nor file-source requirement.

Cross-credential admission to that lifecycle service is also an unresolved P0
provider-deployment input. A pathname socket, peer UID, opaque id, reusable
token, provider-held credential, or retained Core/provider context is not
enough authority. Before any integrated runner or claim that `ISO-D01` passes,
the provider design
must select and review a one-operation, plan-bound, non-exportable channel that
the payload and unrelated same-UID processes cannot obtain or replay. It may
carry only the already admitted operation and must disappear at return/crash.
If the selected Debian deployment cannot prove this without making Core own
Linux mechanics or creating ambient broker authority, the backend is
unavailable.

### Required pre-exec and lifecycle proof

1. The lifecycle owner creates an empty, operation-private valid-domain leaf,
   retains its FD, writes and reads back type, depth/descendant limits,
   `memory.max`, `memory.swap.max`, `memory.oom.group`, `pids.max`, `cpu.max`,
   and bounded parent-controller ceilings.
2. The single-threaded owner/launcher calls `clone3()` once with the leaf FD and
   both required flags. Child-first scheduling is expected. The child branch is
   already immutable launcher code in the exact leaf, then `execve()`s only the
   qualified Bubblewrap TCB. Bubblewrap may create only its qualified monitor,
   PID-namespace reaper/helpers, and final static trampoline inside that leaf.
   Those exact trusted exec identities are expected before release; no payload
   image is.
3. The final trampoline completes child-side confinement, opens and sends its
   self-pidfd with a fixed operation/plan-bound READY message over the private
   channel, and blocks before payload `execve()`. EOF, owner death, deadline,
   malformed/wrong/duplicate/replayed release, or setup failure exits without
   executing payload bytes. The payload receives no barrier, cgroup, pidfd,
   lifecycle, provider, or plan FD.
4. The owner retains the initial `CLONE_PIDFD` pidfd and the final trampoline
   pidfd. It validates both live identities, their exact process relationship,
   an exact stage-specific allowlist census with no foreign leaf member, limits,
   controllers, namespaces, mounts, Landlock, seccomp, capabilities, FDs,
   environment, trampoline image, and plan digest. It immediately rechecks both
   pidfds, census, membership and controls, then emits one bound RELEASE. The
   trampoline closes every setup/control FD and directly `execve()`s the sealed
   payload; its pidfd remains the stable payload identity across that exec.
5. Kernel exec observation correlated with the leaf and both pidfds must show
   only the frozen TCB allowlist before completed parent validation/revalidation
   and RELEASE, and zero payload-image exec before that point, under deliberately
   forced child-first scheduling.

The request path, Core service, and provider handler cannot own timeout or
cleanup. The lifecycle owner retains pidfd/cgroup handles and the immutable
deadline. Normal deadlines are enforced by its main event loop; owner exit,
SIGSTOP, or whole-loop deadlock withholds the sole watchdog heartbeat so the
system manager must kill the exact service subtree before restart. A blocked
worker cannot keep the watchdog alive because workers may not heartbeat. The
`ISO-L01` fixture must prove these exact unit semantics and the declared
schedulable-host bound; otherwise the candidate remains unavailable. A child
`PDEATHSIG`, restart-only census, or in-process timer is insufficient by itself.
On owner/system-manager uncertainty, no operation becomes successful. Clean
requires initial-child reap,
`cgroup.events populated=0`, bounded final counters, exact leaf removal, and
no residue. D-state, lost evidence, a stopped kernel/manager, or a nonempty leaf
remains `pending/unavailable`, never clean.

### Required fixtures

- `ISO-F0`: bare, reproducible Debian GNU/Linux 13.6 (trixie) amd64 VM,
  unified v2, exact
  kernel/config/boot/systemd/Bubblewrap/static-TCB/provider digests, local
  non-idmapped ext4, non-piped core handler, and probes for clone flags, pidfd
  wait/signal, controllers, `cgroup.kill/events`, namespaces, `openat2`,
  Landlock, seccomp, and required mount APIs.
- `ISO-F1`: exact host-supervised delegated provider subtree, operation leaves,
  root-owned unit file and property readback, static service UID, parent
  ceilings, same-UID/different-UID colluders, sibling providers and operations,
  plus intentionally unsafe writable-delegation, reusable/pathname control-
  socket, operation-channel replay and heartbeat fixtures.
- `ISO-F2`: static launcher/trampoline/payload markers, exact Bubblewrap TCB
  exec allowlist, tracefs/eBPF exec observer, initial/trampoline pidfd and
  process-census inspector, CPU pin/priority and parent stop/kill/delay controls,
  PID-reuse storm, barrier corruption and FD leak injection.
- `ISO-F3`: regular/symlink/magic/rename/ACL/ownership/idmapped/nested/FUSE/NFS
  filesystem variants, FIFO/socket/device nodes, later submounts, host secret
  markers, and the synthetic workspace with absent/file/symlink/nonempty input
  collision names, operation-private generated tmpfs, empty/binary/sparse/limit
  files, hardlinks, live writers, mount/statfs/quota edges, same-UID `/proc`/FD/
  namespace attacks, capture-role absence/failure, crash, and cleanup controls.
- `ISO-F4`: loopback/LAN/DNS/metadata endpoints; pathname/abstract Unix sockets;
  SysV/POSIX IPC, mqueue/keyring, PTY/device, process and inherited-FD probes.
- `ISO-F5`: memory/swap/hugepage/slab/pipe allocators, fork/thread bomb, CPU
  burner, FD loops, blocking/alternating output, OOM/overflow race helpers.
- `ISO-F6`: kill/stop/deadlock injection independently for request, handler,
  owner, launcher, Bubblewrap monitor/PID1, trampoline and source helper;
  failed unmount/namespace-FD closure/leaf removal; supervisor restart, main-
  loop and worker-only deadlock, forbidden worker-heartbeat attempts, suspend/
  clock, blocked-I/O D-state, and 1,000-cycle residue census.

### Primitive-to-adversarial-test matrix

| IDs / claim | Concrete selected primitive | Executable attack and oracle |
| --- | --- | --- |
| `ISO-P01` platform/TCB | Exact Debian GNU/Linux 13.6 amd64 F0 manifest and fail-closed readiness probe | Vary OS/release/architecture, each version, digest, namespace/map, controller, LSM, filesystem/idmap and core handler; macOS/Windows/other Linux/other architecture facts and nested/container launch must reject before child with no provider substitution |
| `ISO-A01` direct surfaces/admission | Valid CLI identity and HTTP bearer without isolated authority; equivalent semantic commands through both; inject authority/origin in arguments/body; replay within each origin; submit equal commands/same caller key and a foreign host-operation id cross-origin; make exact isolated provider unavailable while another provider/contract is healthy | Both adapters enter the same transport-neutral execution service and use the same semantic schema/logic while binding actual origin; transport auth supplies only actor/origin/channel and denies pre-OS-work without exact authority; duplicate scope is exact origin+authority+binding+request; equal cross-origin calls require separate authority and never collapse; foreign operation id is inspection/conflict only; no fallback/downgrade |
| `ISO-D01` safe delegation and owner admission | Distinct-credential lifecycle owner; provider-only FD-pinned delegated subtree; no cgroup mount/control FD in payload; reviewed one-operation non-exportable provider channel | Same/different-UID and sibling attackers try direct service admission, channel replay/theft, control writes, migration, freeze, limit raise, kill and leaf reuse; any unauthorized admission or cross-operation/control success fails the backend |
| `ISO-C01` initial placement/identity | One `clone3` with leaf FD, `CLONE_INTO_CGROUP`, `CLONE_PIDFD`; retained initial pidfd; final trampoline self-pidfd; no numeric migration | Wrong/dead/foreign FD, missing flag, invalid domain, foreign census member, PID churn, swapped final pidfd and numeric-fallback instrumentation; exact initial/final identities in the leaf or zero payload exec |
| `ISO-B01` pre-exec ordering | Frozen pre-release TCB allowlist, final static trampoline and private READY/RELEASE channel; parent two-pidfd/census validation and revalidation | Force child first; stop/kill/delay parent at every point; corrupt/swap/replay messages, pidfds, plan, nonce, member, limit, setup and FDs; exec trace may contain only exact allowlisted TCB images and must contain zero payload-image exec in every negative case |
| `ISO-X01` argv/no shell | Closed UTF-8/count/byte bounds; exact vector passed only to final `execve("/.brane/payload", argv, envp)`; no command string, shell, `PATH` or `ENOEXEC` fallback | Metacharacters, quotes, backticks, `$()`, whitespace/empty args, boundary/over-bound counts and bytes, NUL, script/shebang/shell selection and helper command-line inspection; only literal admitted entries reach payload and none leak into helper argv |
| `ISO-W01` input workspace/cwd | Explicit host cwd must equal the exact bound input root; provider no-follow pins it, constructs a synthetic `/workspace`, mounts that object read-only only at `/workspace/input`, and sets payload cwd there | Relative, root, `..`, symlink/magic/idmapped/remote/nested paths; rename/delete/replace before revalidation; input entries named `input`/`generated` in absent/file/symlink/nonempty forms. Mismatch/drift rejects; reserved mountpoints cannot collide with input; only the pinned input is cwd and it remains read-only |
| `ISO-GW01` generated-output execution boundary | Synthetic wrapper plus operation-private tmpfs at `/workspace/generated`; exact mount identity and `nodev,nosuid,noexec,size=,nr_inodes=`/statfs readback; nonzero `RLIMIT_FSIZE` and logical sparse cap; Landlock write rights only there; narrow seccomp; owner-held non-exported handles only during provider call; leaf-empty/writable-FD census; cleanup before execution terminal | Exercise mountpoint collisions, byte/inode/sparse/exact/over-limit files, hardlink/rename/recreate, special files, nested mount, live descendants, same-UID `/proc`/FD/namespace access, capture-role absence/ordinary failure, source-helper hang/SIGSTOP/deadlock, failed unmount/namespace-FD closure/leaf removal, owner crash and 1,000 cycles. No input/outside write or handle theft succeeds; mount bounds—not post-terminal cgroup charging—are claimed; ordinary capture failure preserves only payload outcome after proven cleanup; every cleanup/lifecycle fault is isolated failure/pending, never success |
| `ISO-S01` stdin | Private async provider pipe, at most 65,536 raw bytes, exact payload fd 0 then EOF; EOF is not cancel | Empty/binary/NUL/exact-limit/over-limit, partial writes, non-reader, early exit, cancel and deadline races; exact admitted bytes or pre-payload failure, no framing/control leak, unbounded wait or cancellation-by-EOF |
| `ISO-FS01` executable/filesystem | Provider `openat2` no-follow resolution; bounded sealed static x86-64 ELF snapshot; private mount namespace and synthetic workspace; read-only non-idmapped ext4 input/root; only exact generated tmpfs writable; no proc; revised Landlock/seccomp policy | Race components/bytes; malformed/script/dynamic/foreign/set-id/cap ELF; alternate exec/memfd; symlink/magic/idmap/FUSE/NFS/special-file/later-mount and host-escape attacks; only sealed entry bytes, admitted read-only input, and exact bounded output mount are visible; old deny-all-write policy is not misreported as current |
| `ISO-N01` network | New network namespace with no usable host interface plus socket-family/syscall policy | Probe internet, LAN, loopback, DNS, metadata, netlink and inherited sockets; all denied/absent |
| `ISO-I01` IPC/device/process | IPC, user, PID and mount namespaces; no host IPC/device mounts; dropped caps; seccomp/Landlock; no host process view | Probe Unix sockets, shm/mqueue/keyring, signals/ptrace/process_vm, PTY/devices/ioctl/BPF/perf/io_uring; every undeclared channel is absent or denied |
| `ISO-E01` FDs/environment/secrets | Exact stdio, close-on-exec discipline, empty-to-fixed env, no Core/home/credential mounts | Seed markers in every provider FD/env/secret and inspect every trusted stage/payload; none reaches payload or durable diagnostics |
| `ISO-Q01` quotas | cgroup `memory.max`, swap, OOM group, `pids.max`, `cpu.max`; per-process rlimits including exact nonzero `RLIMIT_FSIZE`; bounded streams; generated tmpfs size/inode ceilings | Exercise memory/swap/OOM, fork/thread, CPU/realtime, FD, stream, logical sparse-file and generated-output byte/inode boundaries concurrently; observe counters before cleanup and after leaf removal; claims stop at mount bounds and execution-time cgroup accounting—no post-terminal charge, zero-overshoot, aggregate-FD or general storage-QoS claim |
| `ISO-K01` timeout/cancel/tree | Independent owner timer plus exact `cgroup.kill`; pidfd reap and `populated` observation | Fork/double-fork/`setsid`/subgroups/concurrent fork; cancel before READY, release, exec and during OOM/output/deadline; wrong/duplicate cancel affects only exact operation and no finite disappearance is claimed |
| `ISO-L01` crash/cleanup | Exact root-owned system unit/static UID/property set; sole main-loop watchdog heartbeat; whole-service kill on owner exit/stop/deadlock; retained leaf FDs; restart fail-closed census | Read back/mutate every unit property; kill/stop/deadlock each component including source helper and main loop at each phase; fail unmount/FD closure/leaf removal while separately blocking a worker; attempt worker heartbeat; restart manager/service; inject D-state; 1,000 cycles. Request/handler loss cannot disable deadline or release twice; owner loss kills all leaves within the declared schedulable bound; any cleanup uncertainty is isolated failure/pending and never success or a false no-residue claim |
| `ISO-O01` output/status/provenance | Concurrent bounded drains; host-authored typed terminal and attributed observations | Cap edges, retained writer, invalid UTF-8, helper injection and ambiguous SIGKILL/OOM/timeout; no helper bytes, guessed cause, forged identity or false cleanup reaches terminal truth |

Cgroups prove only initial placement, selected aggregate controllers, recursive
kill initiation, and observed emptiness. They do not prove filesystem/network/
IPC/device isolation, finite kill, zero quota overshoot, absence of side effects,
or lifecycle ownership. Every other row must be independently requalified.
The generated-output rows supersede only the historical zero-write workspace,
`RLIMIT_FSIZE=0`, Landlock deny-all-write, and corresponding seccomp rows. Every
unaffected isolation claim and adversarial test remains mandatory.

### Exact remaining host/Core mediation

| Missing mediated boundary | Exact contract requirements |
| --- | --- |
| Isolated execution application service | **Consumer:** coequal Day 1 direct CLI and typed HTTP adapters, any later web/mobile adapter, and a future separately accepted computer role call the same typed transport-neutral computer-execution application service, which admits this immutable isolated-contract branch. **Provider:** one exact active isolated handler. **Authority:** exact provider/plugin, immutable isolated contract, runtime artifact, full path resource/policy and scope; transport authentication is only actor/origin/channel, while containment/risk derive only from the provider contract. **Lifetime:** one admitted intent-to-terminal operation. **Revocation:** pre-admission/runtime drift denies; in-flight revoke is not cancel. **Failure:** authenticated transport without execution authority, unavailable/ambiguous binding, or failed readiness denies before OS work; after intent never retry; cleanup uncertainty cannot be success; never downgrade. **Provenance:** origin/optional genuine Run/Move, exact provider/contract/resource/authority/artifact/plan/cancel and bounded readiness, release, cgroup, limit, output and cleanup observations. |
| Provider readiness/conformance binding | **Consumer:** the application service. **Provider:** host activation evidence for the exact platform/provider artifact. **Authority:** host-reviewed conformance record, never provider self-assertion or request metadata. **Lifetime:** exact Core/platform/provider/runtime-artifact tuple. **Revocation:** drift immediately makes new operations unavailable. **Failure:** any missing/failed ledger row closes the route. **Provenance:** evidence revision and exact measured platform/artifact identities. |
| Future multi-resource computer role | **Consumer:** a separately accepted future agent profile. **Provider:** host service exposing only a finite set of exact resource bindings. **Authority:** independent scope and budget per resource. **Lifetime:** Run/session. **Revocation:** per binding; no ambient family authority. **Failure:** no discovery/fallback/substitution. **Provenance:** Run/Move, exact resource/provider/authority/operation/runtime artifact. |

All cgroup, pidfd, namespace, mount, Landlock, seccomp, trampoline/barrier,
supervisor IPC, spawn, kill, counter, and cleanup behavior is plugin-local. Core
binds the provider contract and evidence identity; it does not verify Linux
paths, cgroups, namespaces, or release ordering.

## Track 3 — Exact-Byte Execution-Output Artifact Materialization

### One operation, two independent Day 1 source profiles

The design-only working operation `artifact.materialize.execution_output.v1`
materializes one exact bounded byte sequence. Day 1 requires independent
conformance of both `captured_stream` and `workspace_file_snapshot`; passing the
stream profile alone is explicitly not artifact-complete. Each successful
invocation creates:

- one new `core.artifact` brane;
- one new `core.artifact.version` brane;
- one lowercase-SHA-256 content object containing the exact bytes;
- `core.artifact.has_version` and
  `core.artifact.has_content_object` relations; and
- one contract-specific all-or-none causal relation.

Every source is anchored to one exact computer-execution intent and its exact
matching terminal fact. The causal relation also requires the complete resource-
binding fact and execution-provider activation/runtime-artifact fact; a
generated-file source additionally requires its independently bound source-role
activation/runtime-artifact fact. The host derives a closed context variant
from those facts: a genuinely agent-owned
execution requires its exact Run and Move; a supervised standalone computer
execution has no Run/Move roles and remains eligible. Caller-supplied, borrowed,
fabricated, half-present, or mismatched lifecycle anchors fail before source
consumption. A current ADR-116 model-only Run cannot substitute because it has
no matching computer-execution intent/terminal. Future agent use still requires
a separately accepted typed computer role and materialization authority, plus
independent file-capture authority when that source profile is used; this
operation does not use or widen the current ADR-116 provider context.

The two source profiles are:

1. **`captured_stream`.** The already-bound execution membrane seals one
   complete bounded stdout or stderr observation. The selector is exact, and
   only the host-owned one-use observation supplies bytes. Truncation, overflow,
   mutation, substitution, or incomplete capture is unavailable, never silently
   renamed an exact output.
2. **`workspace_file_snapshot`.** Initially this Day 1 gate applies to
   `workspace_isolated.argv.v1`. It selects one file by a closed normalized
   relative path below that execution's operation-private generated-output
   workspace. Independent capture authority pre-reserves the exact same local
   provider/resource/lifecycle owner, its separate source role/contract,
   selector, byte/count/deadline limits, fixed spool expiry, and provider-wide
   retained-byte/lease budgets. The host durably commits a capture intent before
   invoking that role or reading the file. Missing/revoked/exhausted/drifted
   authority or intent-write failure causes zero source invocation/spool while
   execution may proceed. After the exact payload leaf is empty and payload-
   writable FDs are excluded, but before generated-workspace cleanup and
   execution terminalization, the provider-local source role uses FD-relative
   no-follow/beneath/no-cross-mount resolution, pins the mount/file object,
   accepts one regular file with one link, transitions/readbacks the mount read-
   only through its qualified trusted helper, copies once into a sealed bounded
   host-owned spool, rechecks identity/metadata, and verifies digest, size, and
   spool readback. The output mount and execution leaf are then removed before
   the execution terminal. The separate materialization operation may consume
   the spool only after validating that matching terminal. An ordinary source-
   semantic failure leaves payload outcome unchanged only after proven cleanup;
   helper/lifecycle/cleanup uncertainty remains isolated failure/pending and
   invalidates the spool.
   The rejected historical systemd candidate's read-only filesystem cannot
   satisfy `ISO-GW01`; the current clone3 direction's writable mount and this
   separate source role both remain unproven.

A path, stream label, digest, caller-resubmitted byte string, or temporal
proximity is not a source. Neither source profile claims the payload was the
sole author. Trusted-host file materialization, if admitted, needs its own
independently bound source-provider conformance and is not inferred from the
isolated profile.

`captured_stream` provenance uses the exact execution provider plus the host-
sealed observation receipt; it has no fabricated extra source plugin. For the
first local `workspace_file_snapshot` slice, the source role/contract is
separately bound but must belong to the exact mount-owning local plugin/provider
activation, resource, runtime artifact, and lifecycle owner. A distinct-plugin
source is unavailable until a separately reviewed kernel-mediated handoff
exists; the host mediates authority/invocation only and never brokers mount/root
FDs between plugins.

For the first local destination, host bootstrap binds the exact canonical
`LocalObjectStore(root=<exact Core home>/objects)` adapter in the plan,
authority, and intent. It is neither caller-selected nor discovered as a sole
provider. The host computes expected object id/size, checks `put`'s returned
`StoredObject`, performs exact `get` readback, and verifies byte equality,
SHA-256, and size before graph commit. Its host-authored receipt records the
exact host composition/configured root and expected, returned, and readback
identity/size. It has no durability field or claim. The Core pin identifies the
conformance evidence, not unverified runtime operation provenance. This first
slice proves successful write plus immediate exact readback, not fsync or power-
loss survival. Plugin/provider/contract/sidecar/runtime-artifact destination
identity is mandatory only if a real plugin-provided destination is explicitly
selected; those fields are absent on the host-adapter branch.

Materialization authority is independent from execution and capture authority.
It binds the exact source context/profile/selector, destination, byte/count/
deadline/spool limits, retention/privacy policy, and one operation budget. For
the workspace-file branch it also validates the capture authority/intent and
same-provider source role/contract/runtime artifact. Exact object bytes
cannot be redacted without changing them; admission fails before source
consumption if policy does not authorize persistence. Events, relations,
idempotency rows, diagnostics, logs, and duplicate responses contain no raw
bytes. Direct CLI and typed HTTP are coequal Day 1 adapters through one
transport-neutral materialization service. Transport authentication supplies
actor/origin/channel only, never materialization authority or critical consent.

### Required fixtures

- An initialized Core home at the exact pin with two valid computer source
  contexts: one supervised standalone execution containing exact intent,
  matching terminal, resource binding and provider activation, and one genuine
  future agent execution additionally containing exact Run and Move. Add
  intent-only, terminal-only, mismatched, foreign, duplicate and fabricated-
  ancestry variants plus a current ADR-116 model-only negative fixture.
- Two execution providers in one sealed runtime generation. Each has its own
  separately typed generated-file source role/contract on the same exact plugin/
  provider activation, resource, runtime artifact, and lifecycle owner, with
  counters, drift and A/B failure controls. Cross-pair and distinct-plugin source
  roles are negative fixtures and receive no mount/root FD. A real plugin
  destination fixture is conditional and exists only to prove the alternate
  schema rejects missing or fabricated destination identity.
- A host-owned sealed-stream fixture containing empty, binary/invalid-UTF-8,
  exact-limit and over-limit observations, with mutation, truncation,
  substitution, delayed-read, close, crash, single-use, cancel and expiry hooks.
- The exact `ISO-GW01` generated-output fixture plus the qualified static source
  helper: mount/file identity and read-only-transition probes; empty/binary/
  sparse/exact-limit files; absolute/`..`, symlink/magic/hardlink/FIFO/socket/
  device/nested-mount sources; rename, replacement, growth, truncation, live-
  writer and same-UID `/proc`/FD/namespace races; sealed-spool replay, fixed
  expiry, retained-byte/lease-budget exhaustion, service crash/restart/reboot,
  and cleanup hooks. A lease id is correlation only; the fixture stores and
  evaluates its complete source scope.
- Independent source-capture grants/budgets and durable capture-intent faults:
  missing, revoked, expired, exhausted, wrong selector/role/resource/runtime
  artifact, reservation race, intent-write/readback failure, and capture-
  authority reuse. Every pre-intent case records zero source-helper calls and
  zero spools.
- The exact canonical host ObjectStore adapter and root permissions/path layout,
  plus a fault wrapper for binding/root drift, wrong returned object/size,
  corrupt and oversized-corrupt existing objects at the expected digest path,
  partial publish, missing/mismatched readback, post-readback corruption and
  uncertain acknowledgement. Reads must fail within admitted memory/byte bounds.
  A power-cut fixture is required only for a later destination contract that
  explicitly declares power-loss durability.
- SQLite unit-of-work faults at every materialization intent/terminal, brane and
  relation write, before commit and after acknowledgement loss; read-only
  restart inspection; fixed clock, finite authority/budget store, revocation and
  concurrency barriers.
- Direct CLI and typed-HTTP adapters using the same service spy, with
  authenticated-without-authority cases, within-origin replays, equal/same-key
  cross-origin distinctness, foreign-operation-id conflicts, generic-capability-
  route negatives, large-body rejection, and scanners for raw bytes, secrets,
  credentials, unauthorized spool/object paths and exception text.

### Executable adversarial tests

| IDs | Automated stimulus | Required oracle |
| --- | --- | --- |
| `ART-B01..05` | Omit/ambiguously bind source profile or host destination; break exact A while B is healthy; request-supply provider/risk/isolation/resource/destination; select cross-paired/distinct-plugin file-source role; fabricate source-plugin identity on stream branch; drift Core home, ObjectStore root, sidecar, activation, authority, retention/privacy or runtime generation | Exact host-authored binding only; no discovery/default/fallback; file source role must be the separate contract on the same mount-owning provider/resource/lifecycle; distinct plugin gets no FD; stream branch uses execution provider/host receipt with no extra source identity; all drift/unauthorized cases fail before source read/object write |
| `ART-A01..06` | Supply intent-only, terminal-only, mismatched/duplicate/foreign execution facts; materialize a valid supervised standalone execution; add fabricated Run/Move to standalone; omit/swap Run or Move on a genuine agent execution; offer current ADR-116 Run alone | Exact intent plus its matching terminal are always mandatory; standalone succeeds with Run/Move absent; genuine agent context requires both matching anchors; invented/borrowed/partial ancestry and ADR-116-only context fail pre-source |
| `ART-CAP01..06` | Omit/revoke/expire/exhaust/race capture authority; substitute role/provider/resource/runtime/selector/bounds; fail capture-intent commit/readback; replay capture authority; revoke after reservation and before source invocation | Complete independent capture scope is atomically reserved and host capture intent is durable before any helper/file read; every pre-intent or revoke-winning case has zero source invocation/spool; uncertain reservation is consumed and never retried; execution may proceed without capture; post-terminal materialization authority remains separately required |
| `ART-S01..05` | Offer caller bytes/path/digest/label; consume empty/exact-limit binary stream; add one byte, truncate, mutate or substitute; replay/copy/wrong-operation/cancel/expire sealed handle | Only the exact complete host-owned stream observation is accepted once; digest/size/readback recompute; every invalid source closes its lease and creates no object/graph effect |
| `ART-F01..10` | Select empty/binary/sparse/exact-limit file; use absolute/`..`, input/outside path, symlink/magic/hardlink, FIFO/socket/device or nested mount; rename/recreate/grow/truncate during open/RO-transition/copy/seal/readback; retain live payload writer/leak writable FD; attack helper through same-UID `/proc`/FD/namespace access; hang/SIGSTOP/deadlock helper; fail unmount/namespace-FD closure/leaf removal; exceed capture/file/inode/entry and provider-wide spool limits; replay/swap/revoke/expire full-scope lease; omit materialization until expiry; crash/restart/reboot at every barrier | Exact same-provider source role seals one regular one-link file only after durable capture intent and payload-writer exclusion, before cleanup/terminal; later materialization validates terminal then consumes once; lease id alone grants nothing; ordinary source faults preserve payload outcome only after proven unmount/closure/leaf cleanup; every helper/lifecycle/cleanup uncertainty makes isolated execution failure/pending and spool unavailable; post-terminal source loss never reopens workspace/replays capture; expiry/restart reconcile spools; stream pass cannot mask failure |
| `ART-O01..07` | Drift bound canonical adapter/root or permissions; return wrong object id/size; install corrupt or oversized-corrupt object at expected digest path; partial publish, missing/mismatched readback and crash/ack-loss cut points; same bytes from two operations; select a real plugin destination with missing/wrong runtime identity | Exact bounded write/readback receipt precedes graph commit and has no durability claim; oversized corruption fails within admitted memory/byte bounds; host branch has no plugin fields; real plugin branch requires exact identities; graph failure may leave only an unreferenced object; equal bytes dedupe only the object |
| `ART-G01..06` | Fault each brane/relation/terminal write; remove/swap mandatory execution/resource/provider anchors or conditional genuine Run/Move; post-commit acknowledgement loss | One transaction yields complete validated contextual graph and terminal or none; closed standalone/agent participant variants are enforced; uncertainty is `outcome_unknown`; restart shows complete or intent-only, never partial semantic graph |
| `ART-I01..05` | Many same-key/digest and same-key/different-digest calls inside each origin; crash after reservation/source/object/graph/before finalization; retry after operational-registry TTL; submit equal semantics/same caller key across CLI/HTTP; reuse a host-issued materialization operation id from the other origin; separately authorize equal-byte operations | At most one source consume/object/graph per exact origin+authority+binding+request scope; conflicts are pre-effect; durable identity suppresses within-scope replay beyond registry TTL; equal cross-origin calls require separate authority and never collapse; foreign operation id is inspection/conflict only; separately authorized operations retain separate artifact/version semantics |
| `ART-P01..04` | Swap execution/resource/execution-provider, conditional file-capture authority/intent/same-provider source role/runtime artifact, source receipt, destination receipt or retention/privacy while bytes stay equal; add fictitious source plugin to stream branch; claim payload authorship; attach/remove Run/Move contrary to host context; scan all stores/logs | Stream provenance uses execution provider plus host-sealed receipt only; file provenance adds exact capture authority/intent and same-provider source role/contract; causality means only “materialized from this observation”; conditional ancestry/destination identities are structurally accurate; bytes appear only in authorized object storage and first response |
| `ART-H01..05` | Valid CLI or HTTP authentication without materialization authority; origin/authority/fact IDs in arguments/body; equivalent semantic commands; replay within each origin; submit same caller key/foreign operation id cross-origin; separately authorize equal commands; bad HTTP idempotency before large body; generic capability route; broken unrelated provider | Both adapters enter one canonical service and use the same semantic schema/logic while retaining actual trusted origin and rendering; transport auth never consents or binds; only exact-origin scope dedupes; equal cross-origin calls remain separately admitted and foreign operation id cannot re-initiate; forged fields and bad HTTP reject pre-body/home/runtime; generic route/fallback reject |

### Exact remaining host/Core mediation

| Missing mediated boundary | Exact contract requirements |
| --- | --- |
| Materialization application service and binding | **Consumer:** coequal Day 1 direct CLI/typed HTTP adapters, later web/mobile, and a separately accepted future materialization role. **Provider:** exact host-owned sealed source plus the host canonical ObjectStore adapter or explicitly bound real plugin destination; no generic invoker. Stream source is the execution provider observation; file source adds the same local provider's separate source role/contract. **Authority:** caller/origin plus independent source/destination/limits/retention authority; transport authentication is not authority. **Lifetime:** one invocation in one sealed runtime generation. **Revocation:** closes unconsumed source and blocks new effects, not published bytes. **Failure:** no source/destination fallback; deny before consume; never retry uncertain effect. **Provenance:** execution/authority/resource/provider and source receipt; conditional file capture authority/intent/source role; destination binding/receipt and policy. |
| Execution-source anchor validator | **Consumer:** materialization service. **Provider:** host execution fact store and contextual validator. **Authority:** exact execution intent plus matching terminal, resource binding and provider activation; exact Run/Move only when host facts identify genuine agent ancestry. **Lifetime:** one consistent pre-consumption snapshot. **Revocation:** must win before source consumption or lose to the admitted operation. **Failure:** absent/foreign/mismatched anchors, invented ancestry or ADR-116-only context fails pre-source. **Provenance:** closed standalone or agent context variant with no fabricated roles. |
| Captured-stream exact-byte handoff | **Consumer:** materialization service. **Provider:** already-bound execution membrane's sealed stream observation. **Authority:** complete source scope for one exact materialization operation, never the lease id/handle itself. **Lifetime:** seal through one consume/cancel/fixed expiry under provider-wide retained-byte/lease budgets; non-exportable and non-bearer. **Revocation:** closes lease and destroys spool. **Failure:** `source_unavailable`, `incomplete`, `oversize` or `integrity_failed`, never caller substitution. **Provenance:** stream selector, completeness, SHA-256/size/readback, execution intent/terminal/resource/provider. |
| File-source capture authority and durable intent | **Consumer:** pre-terminal source coordinator for an execution that may produce a sealed file observation. **Provider:** host authority store, budget reservation and durable intent service. **Authority:** independently approved complete JSON binding exact execution intent, same local provider/resource/lifecycle owner, source role/contract/runtime artifact, selector, byte/count/deadline/spool limits and fixed expiry; lease/id/digest is non-authority. **Lifetime:** one atomic reservation through capture terminal/spool expiry. **Revocation:** must win before source invocation; later revoke destroys unconsumed spool. **Failure:** missing/revoked/exhausted/drifted authority or intent commit/readback uncertainty yields zero source invocation/spool and no retry; execution may proceed without capture. **Provenance:** capture authority/version/budget, host intent/terminal, exact role/selector/bounds and no raw bytes. Current Core has no such computer-source authority/intent. |
| Generated-workspace exact-byte handoff | **Consumer:** materialization service consumes the sealed spool; before execution terminal, the host invokes the separate source role/contract within the exact same mount-owning local provider/lifecycle call. **Provider:** exact local execution plugin/provider activation and conditional source role/contract/runtime artifact; Linux path/mount/snapshot mechanics remain plugin-local. **Authority:** durable capture intent and complete source scope above; future materialization separately requires the execution terminal; lease id is non-authority. **Lifetime:** writer exclusion through one pre-terminal capture, output/leaf cleanup, fixed spool expiry, and one post-terminal consume. **Revocation:** before capture prevents it; after capture destroys unconsumed spool; never rewrites execution history. **Failure:** ordinary source-semantic failure leaves payload outcome unchanged only after proven unmount/namespace-FD/leaf cleanup; helper/lifecycle/cleanup uncertainty is isolated failure/pending and invalidates source; no capture replay. **Provenance:** capture authority/intent, same-provider source role, selector, mount/file observations, SHA-256/size/readback, cleanup disposition, execution intent/terminal/resource/provider and conditional ancestry. Distinct-plugin FD handoff is deferred/unavailable, not brokered by Core. |
| Durable semantic reservation | **Consumer:** every surface/role call. **Provider:** materialization service plus durable store. **Authority:** host operation id and canonical request digest; client key remains non-authority. **Lifetime:** at least as long as materialization facts, unlike the 24-hour operational registry. **Revocation:** blocks unstarted work and preserves history. **Failure:** conflict or durable inspection/reconciliation; never reinvoke unknown work. **Provenance:** reservation, intent and terminal identities without bytes. |
| Exact destination write/readback receipt | **Consumer:** materialization service. **Provider:** first the exact host-bound canonical ObjectStore adapter; conditionally an explicitly bound real plugin destination. **Authority:** one exact put/readback under the admitted plan. **Lifetime:** write through immediate verified readback. **Revocation:** pre-write stops; post-write may leave an unreferenced object. **Failure:** wrong/missing return, digest, size, binding, bounded read or readback prevents graph commit; uncertainty is not replayed. **Provenance:** exact host composition/configured root and expected/returned/readback object facts with no durability field/claim, or plugin/provider/contract/runtime artifact plus only its proved durability claim on the real plugin branch. The Core pin remains conformance evidence. Existing internal `ObjectStore.put/get` are substrate, not this receipt or a plugin API. |
| Atomic graph terminalizer | **Consumer:** materialization service. **Provider:** Core object, brane, relation, event and transaction services. **Authority:** exact reviewed contextual schema and already validated anchors. **Lifetime:** one transaction after receipt. **Revocation:** must win before semantic commit or lose to admitted work. **Failure:** malformed target rolls back every semantic fact; post-commit uncertainty is inspected, never replayed. **Provenance:** artifact/version/object, materialization intent, mandatory execution context, conditional ancestry, source/destination receipts and typed terminal. Generic relation validation is insufficient alone. |
| Typed surfaces and bounded inspection | **Consumer:** direct CLI/typed HTTP, later web/mobile and future typed role. **Provider:** same transport-neutral service. **Authority:** transport authentication only identifies origin; materialization authority is separate. **Lifetime:** one command; inspection is read-only. **Revocation/failure:** generic capability HTTP rejects; duplicates disclose no bytes. **Provenance:** origin and bounded operation/artifact IDs, state, digests and structural validity. |

Provider-local stream sealing, generated-output mount, no-follow snapshot and
cleanup mechanics remain outside Core. Core/host mediation is needed only for
durable source authority, exact execution anchors, object/graph effects,
verified receipt, contextual validation and causal provenance.

## Independent Gate Matrix And Decision

| Gate | Passing evidence | Current decision |
| --- | --- | --- |
| Trusted host-user | Every applicable `TH-*` black-box and fault test passes for one exact provider artifact; response/provenance always says no containment | Fixture subject and pure/unit evidence present; Debian black-box and fault matrix not run; inactive and NO-GO |
| Trusted administrator | Trusted tests plus selected one-shot broker tests pass with no reusable credential | Broker not selected/proven; unavailable |
| Workspace isolated | Every `ISO-*` row passes for the exact Debian composition, including safe delegation, child-first barrier, generated-output confinement/pre-terminal cleanup, and independent owner-death/deadlock cleanup | Fixed P0 probe sources present, but target P0s are unrun and their primitives cannot by themselves close the rows; unavailable/NO-GO; rejected read-only systemd predecessor remains NO-GO |
| Captured-stream materialization source | Applicable `ART-A/B/S/O/G/I/P/H` tests and canonical host ObjectStore receipt pass for both standalone and genuine-agent contexts | Contract boundary absent; unavailable; cannot alone satisfy Day 1 artifact completeness |
| Generated workspace-file materialization source | Isolated execution first passes `ISO-GW01`; independently, applicable `ART-A/B/CAP/F/O/G/I/P/H` tests pass for exact same-provider source role, sealed spool and cleanup ordering | Required separate Day 1 gate; ordinary source failure after proven execution cleanup does not reclassify payload outcome, while any cleanup uncertainty fails isolated execution; artifact failure still blocks completeness/product; unavailable |
| Multi-resource future agent authority | Separately reviewed typed role binds a finite set of exact resources and per-resource budgets with no discovery/default/fallback | Not part of current ADR-116 context; absent |
| Current ADR-116 model-only operation | Its existing independent acceptance gate | Not blocked by any row above |

**GO** only for review and execution of the fixture-only ordinary-user subject
and isolated fixed-function P0 probes recorded above on disposable test hosts.
Their results are evidence, never activation or public-contract authority.

**NO-GO** to implement a full isolated or production runner or Core change
during this checkpoint; create a
manifest, capability package or ADR; activate either execution contract or
materialization; rehabilitate the systemd-scope backend; freeze an ADR-117
package; or integrate with current ADR-116 provider context.

**NO-GO** for the future Day 1 computer-capable product profile until both
execution contracts, separately bound multi-resource computer authority, and
artifact materialization pass their independent gates. There is no silent
downgrade and no implication that failure of these gates blocks the current
bounded model-only product operation.
