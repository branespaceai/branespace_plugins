# Three-Track Computer-Resource Conformance Plan (Not An ADR)

Date: 2026-07-14
Status: design-only; no contract is active
Core evidence pin: `ec13156926164922ad0b42b2cdce408e085ce6c8`

This record creates no runner, provider handler, plugin or production manifest,
capability package, Core implementation, or ADR. Working labels below are not
frozen contract identities. Linux fixtures and backend mechanics remain local
to this provider. The rejected systemd-scope candidate remains rejected.
No provider imports another plugin, discovers a plugin registry, relies on a
hidden or sole-provider default, receives a generic capability invoker, retains
host context after the operation, or obtains ambient cross-resource authority.
No E2B, Modal, Docker, Azure, remote-machine, or universal isolation/backend
abstraction is introduced.

## Evidence Repin And Product-Gate Correction

The Core worktree was clean at the exact pin above. Relative to the previous
pin, the relevant change adds direct initiation of the existing bounded
`agent.run.single_move.model_only.v1` operation through both trusted CLI and a
typed `POST /api/v1/agent-runs` HTTP command. The generic capability HTTP path
still rejects `agent.run`, and the typed operation adds no computer resource,
tool, output artifact, cancellation, background delegation, or generic
invoker. See Core ADR-116 lines 99-123, 141-181, 183-227, and 331-344; ADR-040
lines 121-184; and ADR-023 lines 45-74 and 121-145 at this pin.

Therefore:

- acceptance of Core's current bounded model-only ADR-116 operation is
  independent of computer-resource availability and is not blocked here;
- this plugin does not integrate with `AgentRunProviderInvocationContext`,
  which remains model-only and exposes only bound model inference; and
- only a future Day 1 **computer-capable product profile** is blocked until a
  conforming trusted-host resource, a conforming workspace-isolated resource,
  separately accepted multi-resource authority, and exact-byte artifact
  materialization pass independent gates and then compose.

The Core `AGENTS.md`, project blueprint, and ADR register are unchanged between
the old and new evidence pins. The governing ownership, binding, authority,
package, artifact, and runtime-artifact boundaries therefore remain in force.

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
it does not enter or widen the computer-execution membrane.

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

## Core Mechanisms Reused Without Expanding Them

| Existing public mechanism or accepted pattern | Reuse in these plans | What it does not supply |
| --- | --- | --- |
| ADR-097 explicit multiplicity and host-authored operation binding | Exact selected provider; no sole-provider default or fallback | A computer resource schema, multi-resource agent role, or Linux verification |
| Scoped grants | Complete scope JSON, canonical digest, active/revoked state, actor/time, and grant/revoke facts | Direct/session subject, expiry, versions, budgets, atomic allowance reservation, or consent |
| ADR-023 command admission and `local.cli`/`local.http` origins | Thin surfaces call one typed transport-neutral application service | User consent, capability authority, or a generic command bus |
| ADR-040 bounded idempotency | Canonical request digest, atomic reservation, conflict and duplicate suppression | Authority, permanent semantic deduplication, result-byte replay, or domain truth |
| ADR-034/116 durable patterns | Host-authored intent, terminal, causal relation, strict readback, and `outcome_unknown` discipline | Computer execution schemas, cleanup truth, or provider-authored provenance |
| ADR-118 activation/runtime-artifact facts | Exact provider implementation revision in binding and provenance | Provider self-conformance or a computer contract package |
| ADR-065 plus object/brane/relation services | Exact-byte object and artifact/version graph primitives | Materialization command, authority, source handoff, contextual relation schema, or non-brane target validation |

These are reused through new computer-specific application services only after
contract review. The generic capability invocation envelope is not used, and
no current ADR-116 provider context is retained or widened.

## Track 1 — Trusted-Host/Admin Execution

### Claim and smallest CLI-first profile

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
| `TH-B01..04` | Coexistence of A/B providers; A failure; omitted selector with one or two providers; request-supplied risk/admin/isolation/provider; activation/resource/artifact drift; inspect stored scope | Only the exact bound provider runs; omission, metadata authority, drift, and fallback fail pre-effect; complete path/policy JSON is durable and no opaque id substitutes for it |
| `TH-P01..03` | Relative/padded/symlink/magic/special/non-executable paths; rename/inode swap before spawn; dynamic loader, `dlopen`, interpreter and descendant fixtures | Provider-local no-follow checks and final revalidation stop drift; Core claims no OS verification; provenance never overclaims transitive code identity |
| `TH-X01..03` | Shell metacharacters, whitespace, empty/option-like arguments, explicit `/bin/sh`, text `ENOEXEC`, and exact argv count/byte edges | Arguments arrive byte-for-byte; no expansion or fallback occurs; explicit shell is only the approved executable; bounds fail before spawn |
| `TH-E01..02` | Seed `PATH`, `LD_*`, SSH/cloud/DBus markers and every provider/control FD; read stdin and test TTY | Payload sees only fixed environment and exact stdio, stdin EOF, no PTY, credential, authority, database, cancel, or control FD |
| `TH-N01..02` | Read/write outside cwd, use loopback/Unix services and ambient credential; double-fork/`setsid` and act after direct-child exit/cancel | Accessible actions may succeed; every surface still reports `containment=none`; no tree-clean or ceased-effects claim is made |
| `TH-A01..05` | Mutate/replay/expire/race supervised decisions; CLI/HTTP origin spoof; scope, subject, Run, provider, path, limit and digest substitutions; concurrent allowance, revoke, expiry, terminalization and drift races | Exact supervised plan consumes once; HTTP bearer alone is not consent; full JSON is evaluated; exactly permitted reservations win atomically with intent; revoke-before-admit blocks and revoke-after-admit only blocks later work |
| `TH-ADM01..02` | Two admin operations plus pre-spawn failure, replay, crash, marker scan, broker removal/failure | Each gets at most one fresh non-exportable authorization; none leaks or is reacquired after uncertainty; missing broker makes admin unavailable with no user-resource downgrade |
| `TH-O01` | Concurrent alternating/binary stdout/stderr at cap and cap+1, blocked stream, retained descendant writer | Drains do not deadlock or exceed bounds; overflow is typed and bounded; retained writer cannot extend provider deadline |
| `TH-T01..02` | Wrong/duplicate cancel and cancel at every barrier, exit/deadline races, fork/session escape, ignored signals, observation failure | Only exact operation is signalled; no post-cancel spawn; result reports attempted/observed direct-child/group actions, never guaranteed tree cleanup |
| `TH-C01`, `TH-D01..02`, `TH-I01` | Kill request/provider after intent or spawn; fail intent/terminal commit/readback; forge terminal identity; concurrent duplicate/conflicting CLI/HTTP delivery | No unproved-intent effect or uncertain retry; intent-only/`outcome_unknown` remains; host owns terminal truth; duplicate delivery causes at most one provider effect |
| `TH-R01..02` | Put unique secrets/content in argv, output, env and exceptions; provider returns foreign identity and false containment/cleanup | Sensitive values stay out of durable/log data; host synthesizes exact provider/resource/authority/artifact and claim truth |

### Exact remaining host/Core mediation

| Missing mediated boundary | Exact contract requirements |
| --- | --- |
| Trusted execution application service | **Consumer:** first a direct CLI adapter; any later typed HTTP/mobile adapter and future typed computer role must call the same service. **Provider:** one exact activated trusted provider. **Authority:** exact critical supervised decision or atomically reserved delegation allowance. **Lifetime:** one intent-to-terminal operation; provider context revoked on return. **Revocation:** serializes with admission; later revoke is not cancel. **Failure:** deny pre-effect, never retry uncertain dispatch, no fallback. **Provenance:** origin/actor or delegation version, optional Run/session, exact provider/contract/resource/principal/policy/runtime artifact, plan/idempotency/cancel, budget and bounded observations. |
| Consent and finite delegation | **Consumer:** the same application service. **Provider:** host authentication/consent plus scoped-grant storage. **Authority:** complete user-approved JSON, never a digest/id bearer. **Lifetime:** earliest expiry, subject terminalization, revocation, exhaustion, or binding drift. **Revocation:** atomic against allowance+intent reservation. **Failure:** uncertainty consumes the allowance; no refund/replay. **Provenance:** consent method/warning/version and budget before/reserved/remaining, never credentials. |
| One-use administrator launch | **Consumer:** exact admitted admin operation. **Provider:** selected OS broker. **Authority:** one non-exportable operation/plan-bound launch authorization. **Lifetime:** acquisition after intent through at most one spawn; destroy on every pre-spawn path. **Revocation:** unconsumed authorization closes; launched privilege is not revoked. **Failure:** uncertain consumption forbids reacquisition/retry. **Provenance:** broker method/outcome only, no elevation material. |
| Typed delivery, idempotency, terminal facts and cancel | **Consumer:** the direct CLI adapter, any later typed HTTP/mobile adapter, or future accepted computer role. **Provider:** the host computer-execution application service, which alone invokes the already bound exact handler. **Authority:** trusted command origin plus the execution authority above. **Lifetime:** command reservation and durable execution history; cancel is one operation-affine signal. **Revocation:** duplicates or wrong-operation cancel do nothing; cancel authority ends at terminalization. **Failure:** conflict suppression and `outcome_unknown`, with no reusable cancellation/PID API. **Provenance:** host-authored intent and at-most-one terminal with provider observations only. |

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
  read-only root and workspace, sealed static-ELF entry image, Landlock,
  seccomp, rlimits, fixed environment/FDs, direct bounded argv, explicit cwd
  constrained equal to the bound workspace root, at most 65,536 raw stdin
  bytes, and bounded output streams from the prior ledger; and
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

Cross-credential admission to that lifecycle service is also an unresolved P0
provider-deployment input. A pathname socket, peer UID, opaque id, reusable
token, provider-held credential, or retained Core/provider context is not
sufficient authority. Before any fixture implementation, the provider design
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
  filesystem variants, FIFO/socket/device nodes, later submounts, and host
  secret markers.
- `ISO-F4`: loopback/LAN/DNS/metadata endpoints; pathname/abstract Unix sockets;
  SysV/POSIX IPC, mqueue/keyring, PTY/device, process and inherited-FD probes.
- `ISO-F5`: memory/swap/hugepage/slab/pipe allocators, fork/thread bomb, CPU
  burner, FD loops, blocking/alternating output, OOM/overflow race helpers.
- `ISO-F6`: kill/stop/deadlock injection independently for request, handler,
  owner, launcher, Bubblewrap monitor/PID1 and trampoline; supervisor restart,
  main-loop and worker-only deadlock, forbidden worker-heartbeat attempts,
  suspend/clock, blocked-I/O D-state, and 1,000-cycle residue census.

### Primitive-to-adversarial-test matrix

| IDs / claim | Concrete selected primitive | Executable attack and oracle |
| --- | --- | --- |
| `ISO-P01` platform/TCB | Exact F0 manifest and fail-closed readiness probe | Vary each version, digest, namespace/map, controller, LSM, filesystem/idmap and core handler; nested/container launch must reject before child |
| `ISO-D01` safe delegation and owner admission | Distinct-credential lifecycle owner; provider-only FD-pinned delegated subtree; no cgroup mount/control FD in payload; reviewed one-operation non-exportable provider channel | Same/different-UID and sibling attackers try direct service admission, channel replay/theft, control writes, migration, freeze, limit raise, kill and leaf reuse; any unauthorized admission or cross-operation/control success fails the backend |
| `ISO-C01` initial placement/identity | One `clone3` with leaf FD, `CLONE_INTO_CGROUP`, `CLONE_PIDFD`; retained initial pidfd; final trampoline self-pidfd; no numeric migration | Wrong/dead/foreign FD, missing flag, invalid domain, foreign census member, PID churn, swapped final pidfd and numeric-fallback instrumentation; exact initial/final identities in the leaf or zero payload exec |
| `ISO-B01` pre-exec ordering | Frozen pre-release TCB allowlist, final static trampoline and private READY/RELEASE channel; parent two-pidfd/census validation and revalidation | Force child first; stop/kill/delay parent at every point; corrupt/swap/replay messages, pidfds, plan, nonce, member, limit, setup and FDs; exec trace may contain only exact allowlisted TCB images and must contain zero payload-image exec in every negative case |
| `ISO-X01` argv/no shell | Closed UTF-8/count/byte bounds; exact vector passed only to final `execve("/.brane/payload", argv, envp)`; no command string, shell, `PATH` or `ENOEXEC` fallback | Metacharacters, quotes, backticks, `$()`, whitespace/empty args, boundary/over-bound counts and bytes, NUL, script/shebang/shell selection and helper command-line inspection; only literal admitted entries reach payload and none leak into helper argv |
| `ISO-W01` workspace/cwd | Explicit absolute cwd must equal the exact bound workspace path; provider no-follow pins it and mounts that object read-only as `/workspace`, the sole payload cwd | Relative, root, `..`, symlink/magic/idmapped/remote/nested paths and rename/delete/replace before each revalidation; mismatch or drift rejects, and payload cwd is only the pinned `/workspace` object |
| `ISO-S01` stdin | Private async provider pipe, at most 65,536 raw bytes, exact payload fd 0 then EOF; EOF is not cancel | Empty/binary/NUL/exact-limit/over-limit, partial writes, non-reader, early exit, cancel and deadline races; exact admitted bytes or pre-payload failure, no framing/control leak, unbounded wait or cancellation-by-EOF |
| `ISO-FS01` executable/filesystem | Provider `openat2` no-follow resolution; bounded sealed static x86-64 ELF snapshot; private mount namespace, read-only non-idmapped ext4 workspace/root, no proc, Landlock and seccomp | Race components/bytes; malformed/script/dynamic/foreign/set-id/cap ELF; alternate exec/memfd; symlink/magic/idmap/FUSE/NFS/special-file/later-mount and host-escape attacks; only sealed entry bytes and admitted read-only workspace are visible |
| `ISO-N01` network | New network namespace with no usable host interface plus socket-family/syscall policy | Probe internet, LAN, loopback, DNS, metadata, netlink and inherited sockets; all denied/absent |
| `ISO-I01` IPC/device/process | IPC, user, PID and mount namespaces; no host IPC/device mounts; dropped caps; seccomp/Landlock; no host process view | Probe Unix sockets, shm/mqueue/keyring, signals/ptrace/process_vm, PTY/devices/ioctl/BPF/perf/io_uring; every undeclared channel is absent or denied |
| `ISO-E01` FDs/environment/secrets | Exact stdio, close-on-exec discipline, empty-to-fixed env, no Core/home/credential mounts | Seed markers in every provider FD/env/secret and inspect every trusted stage/payload; none reaches payload or durable diagnostics |
| `ISO-Q01` quotas | cgroup `memory.max`, swap, OOM group, `pids.max`, `cpu.max`; per-process rlimits; bounded output pipes | Exercise memory/swap/OOM, fork/thread, CPU/realtime, FD and output boundaries concurrently; observed counters match only declared claims—no zero-overshoot, aggregate-FD or storage-QoS claim |
| `ISO-K01` timeout/cancel/tree | Independent owner timer plus exact `cgroup.kill`; pidfd reap and `populated` observation | Fork/double-fork/`setsid`/subgroups/concurrent fork; cancel before READY, release, exec and during OOM/output/deadline; wrong/duplicate cancel affects only exact operation and no finite disappearance is claimed |
| `ISO-L01` crash/cleanup | Exact root-owned system unit/static UID/property set; sole main-loop watchdog heartbeat; whole-service kill on owner exit/stop/deadlock; retained leaf FDs; restart fail-closed census | Read back/mutate every unit property; kill/stop/deadlock each component and main loop at each phase while separately blocking a worker; attempt worker heartbeat; restart manager/service; inject D-state; 1,000 cycles. Request/handler loss cannot disable deadline or release twice; owner loss kills all leaves within the declared schedulable bound; uncertainty never yields success or residue claims |
| `ISO-O01` output/status/provenance | Concurrent bounded drains; host-authored typed terminal and attributed observations | Cap edges, retained writer, invalid UTF-8, helper injection and ambiguous SIGKILL/OOM/timeout; no helper bytes, guessed cause, forged identity or false cleanup reaches terminal truth |

Cgroups prove only initial placement, selected aggregate controllers, recursive
kill initiation, and observed emptiness. They do not prove filesystem/network/
IPC/device isolation, finite kill, zero quota overshoot, absence of side effects,
or lifecycle ownership. Every other row must be independently requalified.

### Exact remaining host/Core mediation

| Missing mediated boundary | Exact contract requirements |
| --- | --- |
| Isolated execution application service | **Consumer:** first the same direct CLI pattern; any later typed HTTP/mobile adapter and future separately accepted computer role call this contract-specific service. **Provider:** one exact active isolated handler. **Authority:** exact provider/plugin, immutable isolated contract, runtime artifact, full path resource/policy and scope; containment/risk derive only from provider contract. **Lifetime:** one admitted intent-to-terminal operation. **Revocation:** pre-admission/runtime drift denies; in-flight revoke is not cancel. **Failure:** unavailable or ambiguous before OS work; after intent never retry; cleanup uncertainty cannot be success; never downgrade. **Provenance:** origin/future Run/Move, exact provider/contract/resource/authority/artifact/plan/cancel and bounded readiness, release, cgroup, limit, output and cleanup observations. |
| Provider readiness/conformance binding | **Consumer:** the application service. **Provider:** host activation evidence for the exact platform/provider artifact. **Authority:** host-reviewed conformance record, never provider self-assertion or request metadata. **Lifetime:** exact Core/platform/provider/runtime-artifact tuple. **Revocation:** drift immediately makes new operations unavailable. **Failure:** any missing/failed ledger row closes the route. **Provenance:** evidence revision and exact measured platform/artifact identities. |
| Future multi-resource computer role | **Consumer:** a separately accepted future agent profile. **Provider:** host service exposing only a finite set of exact resource bindings. **Authority:** independent scope and budget per resource. **Lifetime:** Run/session. **Revocation:** per binding; no ambient family authority. **Failure:** no discovery/fallback/substitution. **Provenance:** Run/Move, exact resource/provider/authority/operation/runtime artifact. |

All cgroup, pidfd, namespace, mount, Landlock, seccomp, trampoline/barrier,
supervisor IPC, spawn, kill, counter, and cleanup behavior is plugin-local. Core
binds the provider contract and evidence identity; it does not verify Linux
paths, cgroups, namespaces, or release ordering.

## Track 3 — Exact-Byte Execution-Output Artifact Materialization

### Separate first profile

The design-only working profile `artifact.materialize.execution_output.v1`
materializes exactly one complete, bounded, host-validated captured stream
(`stdout` or `stderr`, selected explicitly) from one already-terminal computer
execution already anchored to an exact future computer-capable Run and Move. It
creates:

- one new `core.artifact` brane;
- one new `core.artifact.version` brane;
- one exact SHA-256 content object containing the selected bytes;
- `core.artifact.has_version` and
  `core.artifact.has_content_object` relations; and
- one contract-specific causal relation binding the version to the exact
  materialization intent, Run, Move, execution intent/terminal, complete
  resource-binding fact, and execution-provider activation fact carrying its
  runtime-artifact revision. Destination provider/receipt provenance is also
  mandatory.

Equal bytes may reuse the content object, but distinct materialization
operations create distinct artifact/version identities. A path, label, digest,
caller-resubmitted bytes, or temporal proximity is not a source. Truncated,
incomplete, overflowed, mutable, or integrity-failed capture is unavailable for
this smallest profile; it is not silently relabelled an “exact output.”

Workspace-file snapshotting has different provider-local no-follow and race
semantics and is a later source-profile gate, not a fallback. Durable generated-
file outputs remain blocked until that separate profile passes. Materialization
authority is independent from execution authority.

This operation does not use the current ADR-116 provider context. Its fixture
contains host-authored future computer Run/Move and execution anchors; a current
ADR-116 model-only Run is a required negative case. Future agent use requires a
separately accepted typed materialization role in addition to the computer role.
A standalone supervised execution without genuine accepted Run and Move anchors
is not eligible for this first materialization profile; the host must not invent
or borrow ADR-116 lifecycle facts to make it eligible.

The complete authority binds the retention/privacy policy as well as the exact
source, destination and byte limits. Exact object bytes cannot be redacted
without becoming different bytes. Redaction applies to events, relations,
idempotency rows, diagnostics, logs and duplicate responses; access, retention
and eventual deletion of the exact object follow the separately accepted policy.
If that policy does not authorize durable exact-byte persistence, admission
fails before source consumption.

### Required fixtures

- An initialized Core home at the exact pin; host-authored future computer Run,
  Move, execution intent/terminal, resource-binding, provider activation and
  runtime-artifact anchors; malformed/foreign anchors; and a current model-only
  ADR-116 negative fixture.
- Two explicit execution/source providers and two destination providers in one
  sealed runtime snapshot, with independent counters and A/B failure cases.
- A host-owned sealed-output fixture containing empty, binary/invalid-UTF-8,
  exact-limit and over-limit bytes, with mutation, truncation, substitution,
  delayed-read, close, crash, single-use, cancellation and lease-expiry hooks.
- A separate file-source fixture, when that profile is reviewed, with symlink,
  rename, hardlink and path-replacement attackers and FD-pinned no-follow reads.
- A faulting object provider: wrong digest/size, corrupt preexisting object,
  partial write, publish/fsync/readback failure, post-publish corruption and
  counters. A power-cut VM/disk fixture is mandatory only for a provider that
  declares power-loss durability.
- SQLite unit-of-work faults at every event, brane and relation write, before
  commit and after commit acknowledgement loss; read-only restart inspection.
- Fixed clock, finite authority/budget store, revoke and concurrency barriers,
  CLI and typed-HTTP adapters using the same service spy, and scanners for raw
  bytes, secrets, credentials, unauthorized source-spool/object-store
  implementation paths, and exception text in metadata/log output. Exact
  authority/resource paths remain intentionally inspectable.

### Executable adversarial tests

| IDs | Automated stimulus | Required oracle |
| --- | --- | --- |
| `ART-B01..05` | Omit or ambiguously select source/destination; break A and offer B; request-supply provider/risk/isolation/resource/artifact; stale/mismatched sidecar, activation, anchors, retention/privacy or runtime generation; use execution authority, standalone no-Run execution, or current ADR-116 model-only Run | Exact selections and genuine future computer Run/Move only, no fallback/default; host facts win; every missing/drifted/foreign/unauthorized case fails before byte read or object write |
| `ART-S01..05` | Offer caller bytes, path, digest or label; consume empty/exact-limit binary capture; add one byte, truncate, mutate or substitute; replay/copy/wrong-operation/cancel/expire sealed handle | Only exact complete host-owned observation is accepted once; digest and size recompute; every invalid source closes/destroys its lease and causes no object/graph effect |
| `ART-O01..05` | Wrong receipt/digest/size, corrupt existing object, partial publish, fsync/readback fault and crash cut points; same bytes from two operations | Exact readback precedes graph commit; storage claim matches selected provider; graph failure may leave only an unreferenced object; equal bytes dedupe object only, never semantic identities |
| `ART-G01..06` | Fault each of two brane, three relation and terminal writes; missing/foreign/malformed/reused Run, Move, execution, resource or provider-artifact anchor; post-commit acknowledgement loss | One transaction yields exactly the complete graph and terminal or none; contract-specific roles/targets and existence are validated; uncertainty is `outcome_unknown` and restart inspection finds complete or intent-only state, never partial semantic graph |
| `ART-I01..05` | Many same-key/digest and same-key/different-digest calls; crash after reservation/source/object/graph/before finalization; retry after operational registry TTL; same logical operation across CLI/HTTP | At most one source consume, object effect and semantic graph; conflicts pre-effect; durable operation identity suppresses replay beyond registry TTL; duplicates return bounded IDs/state without bytes |
| `ART-P01..03` | Swap Run/Move/execution/resource/provider activation/destination receipt or retention/privacy policy while keeping bytes equal; provider claims authorship; scan all stores/logs | Causality is specific to exact source/provider/authority/resource/runtime artifact and means only “materialized from this observation,” not process/file authorship; exact bytes appear only in policy-authorized object storage and first response, while metadata/logs/duplicates remain redacted |
| `ART-H01..04` | Bad HTTP authority/idempotency before a large body; origin/authority/fact IDs in body; generic capability route; broken unrelated provider | Reject before body/home/runtime/reservation where required; CLI/HTTP use one canonical service; generic route rejects; unrelated provider cannot block exact conforming choice |

### Exact remaining host/Core mediation

| Missing mediated boundary | Exact contract requirements |
| --- | --- |
| Materialization application service and binding | **Consumer:** first a direct CLI adapter; any later typed HTTP/mobile adapter and separately accepted materialization role call the same service. **Provider:** exact host-owned output source plus exact destination provider; no generic invoker. **Authority:** exact caller/origin, genuine computer Run/Move, source execution/selector, providers/contracts/runtime artifacts, resource, byte/count/deadline limits, retention/privacy policy and independent grant/version. **Lifetime:** one invocation in one sealed runtime generation; durable bytes/facts then follow accepted retention/deletion policy. **Revocation:** closes every unconsumed source lease and blocks new effects but does not erase published immutable bytes. **Failure:** no source/provider fallback; policy denial is pre-consumption; uncertain effect is not retried. **Provenance:** exact source execution/Run/Move/resource/provider artifact plus destination provider/receipt, authority and privacy/retention class. |
| Host-owned exact-byte handoff | **Consumer:** materialization service. **Provider:** already-bound execution membrane's sealed captured-stream observation; future file snapshot is separately bound. **Authority:** exact materialization operation, not the handle itself. **Lifetime:** seal through one consume/cancel/deadline; non-exportable and non-bearer. **Revocation:** closes FD/lease and destroys spool. **Failure:** `source_unavailable`, `incomplete`, `oversize`, or `integrity_failed`, never caller-byte substitution. **Provenance:** source kind/stream, complete flag, SHA-256, size, execution terminal/resource/provider. Current Core has no such handoff. |
| Durable semantic reservation | **Consumer:** every surface/role call. **Provider:** materialization service plus durable store. **Authority:** host operation id and canonical request digest; client key remains non-authority. **Lifetime:** at least as long as materialization facts, unlike the 24-hour operational registry. **Revocation:** blocks unstarted work and preserves history. **Failure:** conflict or durable inspection/reconciliation; never reinvoke unknown work. **Provenance:** reservation, intent and terminal identities without bytes. |
| Exact destination storage receipt | **Consumer:** materialization service. **Provider:** explicitly selected object destination. **Authority:** one exact object put under the admitted plan. **Lifetime:** write through declared durable publish and readback. **Revocation:** stops before publish where possible; cannot erase a published content object. **Failure:** wrong/missing receipt, digest, durability proof or readback prevents graph commit; an unreferenced object is permitted. **Provenance:** destination plugin/provider/contract/sidecar/runtime artifact, object id, size and durability class. Existing `ObjectStore.put` is a primitive, not this receipt contract. |
| Anchor validator and atomic graph terminalizer | **Consumer:** materialization service. **Provider:** Core object, brane, relation, event and transaction services. **Authority:** exact accepted contextual relation schema. **Lifetime:** one consistent anchor snapshot and one SQLite transaction after object readback. **Revocation:** must win before semantic commit or lose to the already admitted operation. **Failure:** any absent/foreign/reused/malformed target rolls back all semantic facts; post-commit uncertainty is inspected, not replayed. **Provenance:** artifact/version/object plus exact materialization intent, Run, Move, execution facts, resource-binding fact and provider activation/runtime artifact. Generic relation service currently validates only brane-target existence and is insufficient alone. |
| Typed surfaces and bounded inspection | **Consumer:** CLI/HTTP/mobile and later typed role. **Provider:** same transport-neutral service. **Authority:** transport authentication before body plus materialization authority above. **Lifetime:** one command; inspection is read-only. **Revocation/failure:** generic capability HTTP rejects; duplicates disclose no bytes. **Provenance:** trusted origin and bounded operation/artifact IDs, state, digests and structural validity. |

Provider-local stream sealing/spooling and future file snapshot mechanics remain
outside Core. Core must mediate durable source authority, object/graph effects,
anchor validation, and causal provenance because those facts cross plugin and
kernel domains.

## Independent Gate Matrix And Decision

| Gate | Passing evidence | Current decision |
| --- | --- | --- |
| Trusted host-user | Every applicable `TH-*` black-box and fault test passes for one exact provider artifact; response/provenance always says no containment | Design ready for conformance implementation; inactive |
| Trusted administrator | Trusted tests plus selected one-shot broker tests pass with no reusable credential | Broker not selected/proven; unavailable |
| Workspace isolated | Every `ISO-*` row passes for the exact Debian composition, including safe delegation, child-first barrier and independent owner-death/deadlock cleanup | Candidate selected for conformance design only; unavailable |
| Exact-byte materialization | Every `ART-*` test passes for exact source/destination providers and Core pin; complete graph and durable deduplication survive faults | Contract boundary absent; unavailable |
| Multi-resource future agent authority | Separately reviewed typed role binds a finite set of exact resources and per-resource budgets with no discovery/default/fallback | Not part of current ADR-116 context; absent |
| Current ADR-116 model-only operation | Its existing independent acceptance gate | Not blocked by any row above |

**GO** for review of these three conformance plans. Fixture implementation
requires separate authorization after the relevant contract boundary is
accepted; this record grants none.

**NO-GO** to implement a runner or Core change during this pass; create a
manifest, capability package or ADR; activate either execution contract or
materialization; rehabilitate the systemd-scope backend; freeze an ADR-117
package; or integrate with current ADR-116 provider context.

**NO-GO** for the future Day 1 computer-capable product profile until both
execution contracts, separately bound multi-resource computer authority, and
artifact materialization pass their independent gates. There is no silent
downgrade and no implication that failure of these gates blocks the current
bounded model-only product operation.
