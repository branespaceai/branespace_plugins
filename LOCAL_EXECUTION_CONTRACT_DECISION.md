# Local Execution Contract Split — Design Decision (Not An ADR)

Date: 2026-07-13
Amended: 2026-07-14 for Core repin and ADR-116/product-gate clarification
Status: design-only; both execution contracts inactive; Day 1 artifact gate absent
Core evidence pin: `ec13156926164922ad0b42b2cdce408e085ce6c8`
Repository checkpoint accepted before this record: `716d0e1`

This record allocates no ADR, authors or freezes no ADR-117 package, changes no
Core code, and authorizes no runner, handler, manifest, or production
capability. Its contract names are working labels only.

For design and evidence only, it supersedes the prior record's single-profile
sequencing, `high`-risk host authority, deferred-Day-1 agent language, and stop
before selecting a replacement isolation candidate. It does not supersede the
implementation stop. The prior record's evidence and rejection of the
Debian/systemd-scope backend remain controlling.

## Decision

One narrow computer-execution capability family needs two immutable,
non-substitutable semantic contracts:

| Working contract label | Provider claim | Status |
| --- | --- | --- |
| `trusted_host.argv.v1` | Execute one argv entry point as the exact local principal declared by the bound provider/resource contract. There is **no containment claim**. | Required for Day 1; design review only. |
| `workspace_isolated.argv.v1` | Execute one argv entry point while enforcing the contract's declared filesystem, network, process-tree, IPC/device, quota, deadline, cancellation, and cleanup guarantees. | Required for Day 1; unavailable. |

These are not values of an `isolation_mode`, `privileged`, or `admin` request
field. Isolation and privilege claims come only from the exact provider
contract and resource binding admitted by the host. Changing either claim
changes semantic identity. A request for an unavailable isolated contract
fails closed and can never route to trusted-host execution.

Each provider and each contract passes its own conformance gate. Future Day 1
computer-capable product-profile acceptance is conjunctive: at least one
conforming trusted-host/admin resource, at least one conforming isolated
resource, and the separately reviewed multi-resource agent authority must all
exist. A separate conforming artifact-materialization operation is also a Day
1 product gate. Neither execution contract is an optional later enhancement,
and materialization does not expand either execution contract. This conjunction
does not gate ADR-116's current bounded model-only operation.

## Small Common Operation Membrane

The two contracts share only the facts that genuinely describe one execution
operation:

1. Core resolves a finite operation plan to one exact provider plugin,
   provider, immutable contract, activated runtime artifact revision, resource,
   policy, authority, caller/origin, and operation. Enablement, load order, sole
   availability, or another provider's failure never selects it.
2. One execution names an explicit absolute executable path, bounded argv
   vector, and explicit absolute cwd. Dispatch has no command string, `PATH`
   lookup, implicit shell, or `ENOEXEC`-to-shell fallback. Explicitly selecting
   a shell remains an explicit executable selection, not an implicit shell.
3. The effective stdin, environment, deadline, output, and concurrency policy
   is host-derived from the exact binding. Request metadata cannot manufacture
   a stronger privilege, containment, or limit claim.
4. Core commits a pre-effect intent before provider OS work, invokes exactly
   one provider once, and never retries an uncertain effect. It commits exactly
   one terminal fact when Core/provider remain able to observe and commit; at
   most one terminal fact exists globally. A crash or commit/readback
   uncertainty may leave an intent-only prefix.
5. The owning surface supplies one operation-affine cancellation signal. It is
   not a reusable cancellation service, lease, PID API, or authority token.
6. The response is an execution observation only. A host path, file write, or
   output byte stream is not automatically a durable Branespace artifact. A
   separately authorized materialization operation is required on Day 1.

This remains the single computer-execution operation membrane (the accepted
G1 + G2 + G4 shape) with G3 as its narrow owning-surface signal. It is not six
kernel subsystems and is not a generic capability invoker.

Core binds identity and policy truth, including the complete inspectable
path-based authority/resource JSON. The provider alone owns OS path
resolution, no-follow verification, executable/dependency inspection, object
pinning where promised, sandbox or privilege setup, spawn, and immediate
pre-spawn revalidation. Core makes no provider-specific filesystem claim.

### Trust boundary

Core's binding/policy/provenance path, the exact activated provider artifact,
the selected host OS primitives, and any host authorization broker are trusted
for their declared roles. The trusted-host payload is effect-bearing code that
the user explicitly authorizes, but Branespace does not contain it. The
isolated payload and all descendants are hostile and may race, fork, detach,
exhaust resources, and collude with same-UID processes; any excluded threat
must narrow the immutable provider claim rather than hide in request metadata.
An agent engine is trusted only within its finite bound role. It may propose an
operation inside an existing user delegation, but cannot create, approve, or
widen its own critical authority. Containing a malicious provider plugin
remains the conditional G6 deployment boundary; a payload sandbox does not
provide it.

## Contract A: Trusted-Host/Admin Execution

### Honest claim

The contract promises only a bounded host-side interaction with one direct
launch as the exact principal in the bound provider/resource contract. `cwd`
is an initial directory, not a filesystem scope. Environment sanitization is
not containment. The payload has every filesystem, network, IPC, device,
process, credential-store, and ambient-elevation authority that the host OS
allows that principal, and its effects may outlive the operation.

The current-user resource therefore cannot claim “non-admin.” A payload may
reach cached/passwordless `sudo`, an authorization service, credentials on
disk, an agent socket, or another helper. That ambient authority is part of
the critical-risk warning. If a deployment requires proof that elevation is
impossible, this contract is unavailable without a separate enforcing OS
boundary.

An administrator resource is a distinct exact provider/resource binding under
this semantic contract. Its declared principal and authorization method are
immutable provider-contract facts, not request fields. The host side must
authorize exactly one already-bound operation. No password, secret reference,
askpass path, reusable token, sudo credential, PTY, elevation handle, or
authorization callback may enter the plugin request, payload, agent context,
or durable facts. Any provider-furnished elevation credential or handle is
one-use and destroyed on pre-spawn failure or immediately after the one launch;
it is never retained through cancel or terminalization. This does not revoke
the launched administrator principal, descendants, ambient credentials they
can reach, or persistent privileged effects. If the selected OS cannot prove
that narrow authorization shape, the administrator resource is unavailable.

A durable run/session delegation is host policy authority, not an OS elevation
credential. For an administrator resource, each successful host admission
authorizes only the current operation. The trusted launch boundary obtains a
fresh non-exportable one-use elevation authorization after durable intent and
as late as verified launch permits. It is consumed by at most one launch,
destroyed on every pre-launch failure, never cached across operations, and
never delivered to the engine, provider payload, or durable facts. Uncertain
consumption forbids credential reacquisition and retry.

### Smallest host-user slice and first CLI adapter

The first slice is provider-local to fully updated Debian 13/trixie amd64 and
executes as the invoking OS identity. It deliberately accepts only:

- one exact selected provider/resource contract;
- an absolute executable path, caller arguments `argv[1..]`, and absolute cwd;
- provider-set `argv[0]` equal to the executable path;
- stdin EOF, no PTY, no background mode, and no automatic retry;
- an environment built from empty as exactly `LANG=C`, `LC_ALL=C`,
  `HOME=/nonexistent`, `TMPDIR=/nonexistent`, and provider-derived `PWD=<cwd>`;
- no caller environment, secret field/reference/resolver, or credential input;
- candidate limits of 128 arguments, 64 KiB aggregate argv, a 30-second
  monotonic provider-interaction deadline, 1 MiB raw stdout, 1 MiB raw stderr,
  a 3 MiB encoded response, and one active operation per provider instance.

The complete durable supervised scope binds the explicit provider tuple,
contract, local-principal resource declaration, executable path, cwd path, and
policy. A delegated scope instead stores the closed path/argv predicates below;
every admitted operation still materializes exact path strings in its immutable
plan. Paths or an explicit broad path predicate are the v1 resource identity;
there is no opaque resource id, keyed hash, hidden mapping, or new registry.
The provider must no-follow resolve and inspect both operation paths,
pin/revalidate the executable object according to its Debian contract, and
abort on drift before spawn. An executable-path authorization identifies the
entry point, not every interpreter, loader, library, JIT byte, or descendant;
provider dependency observations must not be presented as stronger transitive
code provenance.

### Critical authority and transport-neutral admission

Every trusted-host/admin invocation is `critical`. The host admits it through
exactly one of two authority forms under the same immutable execution
contract; neither is a request-selected execution mode:

1. **Supervised operation authorization.** After the host freezes the exact
   operation plan, an authenticated user confirms that plan once. The
   authorization binds its canonical digest, actor, short expiry, operation,
   provider/resource/runtime binding, and single consumption. Prior use or any
   plan, binding, timeout, or cancellation drift invalidates it.
2. **Bounded run/session delegation.** An authenticated user critically
   approves an immutable finite authority envelope for one host-owned agent
   Run or separately accepted host-owned session and one exact
   trusted-host/admin resource. A Run using several resources has a separate,
   independently revocable delegation for each. The agent cannot create,
   approve, widen, renew, rebind, or revoke one and receives no bearer grant,
   authorization callback, or elevation credential.

The host-owned binding selects the required authority form. Missing,
ambiguous, expired, revoked, exhausted, drifted, or unavailable authority
fails before provider OS work. There is no automatic fallback between forms,
resources, or providers; a surface may begin a new explicit supervised flow.

One delegation stores complete inspectable scope JSON: authorizing user; exact
Run or accepted session lifecycle; agent engine/role binding; exact provider,
contract, runtime artifact, resource, principal, and policy; closed
executable/cwd/argv admission predicates; fixed stdin/environment policy;
per-operation deadline/output bounds; not-before/not-after; maximum operations;
and maximum concurrency. A digest verifies but never replaces that scope or
acts as bearer authority. An amendment is a newly approved version, never an
in-place widening.

A delegation begins only after its durable user-approved grant and ends at the
earliest of explicit expiry, Run/session terminalization, revocation, operation
budget exhaustion, or provider/resource/contract/runtime/policy drift. A
caller-supplied session id is not a lifecycle or authority.

Grant, replacement-version, expiry, and revoke facts retain the complete scope
JSON/schema/digest; delegating user and authentication/consent method;
originating surface and warning version; Run/session and agent binding; exact
provider/contract/runtime artifact/resource/principal/policy; and all budgets.
They retain no elevation material. Each execution fact identifies supervised
actor or delegation version, budget before/reservation/remaining, and the exact
host authorization decision.

A full-control delegation may explicitly encode `any_absolute_host_path` for
executable and cwd and arbitrary argv within the fixed structural bounds. The
broad selector, finite lifetime/budgets, declared principal, and no-containment
warning must be visible in the critical consent view; no wildcard is implicit.
Supervised consent instead displays the exact provider/resource/principal,
executable, complete argv, cwd, fixed environment, limits, and the same warning
about persistent effects, escaped descendants, reacquired secrets, and ambient
elevation.

For each delegated operation, the host derives the exact plan, rechecks the
current provider/contract/runtime/resource/policy/subject intersection,
evaluates it against the stored scope, and atomically reserves one allowance
with the authorization snapshot and pre-effect intent. Concurrent admissions
serialize against the finite budget. An uncertain attempt remains consumed;
there is no optimistic refund or effect retry. Revocation serializes with
admission: if revocation wins, no intent/provider work occurs; if admission
wins, revocation blocks later operations and the admitted operation retains
only its separate cancellation signal.

A transport correlation/idempotency id is not authority. Duplicate delivery
returns the existing known operation state or a conflict and never creates a
second effect. Commit/readback uncertainty is `outcome_unknown`, not replay.

The approval membrane is one typed, transport-neutral computer-execution
application service. It owns canonical plans, supervised consent challenges,
delegation grant/revoke, per-operation admission/budget consumption, intent
ordering, provider invocation, and operation-affine cancellation. CLI is its
first adapter. Any HTTP, web, or mobile adapter must call this same service and
may only authenticate the actor, render the host-produced view, and convey the
authenticated decision through an accepted origin. No surface reconstructs
policy, calls a provider, or becomes a generic command/capability invoker.

At the Core pin, generic command admission and scoped grants supply only part
of this shape: full JSON/digest storage, active/revoked state, actor/time, and
grant/revoke facts. They do not supply Run/session subject lifecycle, expiry,
use/concurrency budgets, consent challenges, atomic allowance reservation with
intent, or this computer-specific application service. ADR-116's bounded
model-only operation now supports direct CLI and typed HTTP initiation, but
both are one-attempt agent-run surfaces and neither adds computer resources or
reusable/background computer authority. These remain missing computer-specific/
kernel-mediated contract boundaries; this record authorizes no Core
implementation.

Stdout and stderr must be drained concurrently. Overflow, deadline, or owning
cancel initiates immediate termination of the exact direct child and any
provider-created process group using the selected OS's safest stable identity.
This bounds buffering and provider interaction only. It does not prove that a
detached descendant stopped, side effects ceased, every descriptor closed, or
cleanup completed after provider/Core crash. Results must report only observed
termination and cleanup, never isolated-contract terminal claims.

### Independent trusted-host/admin conformance gate

Activation requires adversarial evidence for exact path/object binding and
pre-spawn drift; argv execution without shell/path fallback; empty-to-fixed
environment and FD closure; no credential-bearing input or reusable elevation
handle; supervised and bounded-delegation admission through the same
application service; atomic concurrent budget consumption; expiry, Run/session
closure, revocation, duplicate-delivery, and dispatch-uncertainty races;
concurrent bounded output; deadline/cancel races; crash/orphan honesty; exact
provider/resource/artifact provenance; and coexistence with other providers.
The administrator resource additionally needs an OS-specific proof that every
operation receives one fresh non-exportable launch authorization with no
credential reuse or leakage.

No runner or conformance harness exists, and the critical operation membrane
has not been reviewed. The trusted-host/admin production contract is therefore
**NO-GO for activation**, while this narrow host-user shape is **GO for design
and contract-boundary review**.

## Contract B: Workspace-Isolated Execution

The isolated contract is a separate Day 1 acceptance requirement. It is
available only when the bound provider independently establishes every
declared containment, limit, cancellation, crash, and cleanup guarantee. Any
unsupported primitive or failed adversarial test makes that provider contract
unavailable. It never falls back to Contract A.

The accepted Debian 13/trixie amd64 Bubblewrap + static verifier/launcher/
trampoline + transient systemd user-scope/cgroup-v2 candidate remains
**rejected**. systemd v257 verifies a pidfd and later performs a numeric
`cgroup.procs` move, leaving the documented PID-reuse/collateral-attachment
race. Nothing in this record rehabilitates or implements it.

The leading unimplemented candidate in the required isolation track is
`clone3(CLONE_INTO_CGROUP | CLONE_PIDFD)` plus a safely delegated unified cgroup
v2 subtree. Linux documents that one `clone3()` call can create the child
directly in an FD-selected v2 cgroup and supply the parent a pidfd. This removes
the rejected post-spawn numeric-migration edge and proves initial placement
plus stable identity for that child. It does **not** schedule the parent first:
`clone3()` returns independently in parent and child, so child userspace can run
before the parent observes or validates the pidfd. The flags provide neither a
payload-release barrier nor process-tree containment. See the Linux
[`clone(2)` manual](https://man7.org/linux/man-pages/man2/clone.2.html),
[POSIX `fork()` semantics](https://pubs.opengroup.org/onlinepubs/9799919799/functions/fork.html),
and [cgroup v2 documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html).

It remains unavailable and must not be implemented until a design/evidence
review establishes all of these gates:

| Gate | Required proof; any failure is `unavailable` |
| --- | --- |
| Exact platform | One kernel/architecture with unified v2, both clone flags, required controllers, pidfd wait/signal, `cgroup.kill`, and no fork-plus-`cgroup.procs` fallback. |
| Safe delegation | An FD-pinned, operation-private, empty valid-domain cgroup under a correctly delegated and controller-bounded parent; limits, type, depth, descendants, and ownership written/read back before spawn. |
| Authority separation | Payload and unrelated same-UID code receive no reachable cgroup mount, directory/control FD, migration right, or cross-operation limit/kill authority. If direct same-UID delegation cannot prove this, a distinct-credential narrow lifecycle owner is required. |
| Initial placement and identity | Exactly one `clone3()` with both flags creates a trusted child in the prepared FD-pinned leaf and supplies the parent a retained pidfd. No fork-plus-`cgroup.procs` move or numeric-PID control fallback exists. This proves neither parent-first scheduling nor release ordering. |
| Pre-exec release ordering | Before payload `execve()`, prove either an immutable trusted provider trampoline at an operation-private fail-closed READY/RELEASE barrier, or a separately proven leaf observed frozen before clone and retained frozen through validation. The lifecycle owner must validate the live pidfd, exclusive exact cgroup membership, limits/controllers, child setup, and immutable launch-plan digest, then revalidate before one operation-bound release/thaw. Any EOF, owner death, deadline, malformed/duplicate/replayed release, failed validation, freezer uncertainty, or migration exits/kills without payload exec. |
| Independent lifetime | A pre-release lifecycle owner retains exact cgroup handles and an immutable deadline; request process, provider, or agent crash/stop/deadlock cannot disable required kill and cleanup. |
| Tree cancel | Descendants cannot migrate out; operation-affine cancel/timeout uses `cgroup.kill`; adversarial fork, double-fork, `setsid`, subgroup, migration, concurrent-fork/kill, duplicate, and wrong-operation tests pass. |
| Cleanup truth | Reap the initial child, observe `cgroup.events populated=0`, collect bounded final counters, remove the exact leaf, and show no residue over repeated crash cycles. D-state or lost evidence remains pending/unavailable, never clean. |
| Full isolation ledger | The prior filesystem, workspace, network, namespace, executable, FD, environment, IPC/device, core-dump, quota, output, timeout, crash, and cleanup primitive/test matrix still passes. Cgroups supply none of the missing non-cgroup isolation. |

The release mechanism is provider-local and not yet selected. A trampoline
candidate must block before payload-dependent execution on a private channel,
emit READY only after child-side setup, and receive a fixed operation/plan-bound
release only after parent validation; the payload receives no channel, cgroup,
pidfd, or lifecycle-control FD. A frozen candidate must observe
`cgroup.events frozen=1` before clone, re-observe frozen state and membership
after clone, and thaw only after parent validation. Because freezing completes
asynchronously and does not prevent tree mutation, any required child-side
setup still needs a barrier if it cannot be proven before thaw.

Qualification must force child-first scheduling and delayed/killed parents and
prove zero payload exec before a durably recorded validation/revalidation and
release. It must also inject dead/wrong pidfds, extra members, limit drift,
plan/nonce swaps, EOF, duplicate/replayed messages, freezer delay/external
thaw, PID reuse, cross-operation swaps, setup omissions, and FD leaks. Every
case fails closed with no payload exec; any unprovable ordering leaves the
backend unavailable.

Kernel documentation says `cgroup.kill` recursively sends `SIGKILL` and handles
concurrent forks, while `cgroup.events` reports whether the subtree has live
processes. Neither fact proves finite disappearance, absence of side effects,
or crash-surviving lifecycle ownership. Delegation contains movement across
its outer boundary but does not by itself isolate sibling operations from the
trusted delegatee.

The clone3/delegation track proceeds in design and evidence in parallel with
the trusted-host/admin track because both gate Day 1. It is not an implicit
replacement, an implementation authorization, or an optional future feature.

## Multiple Providers And Agent-Run Binding

Multiple providers may coexist for either contract, and one agent run may bind
a finite set containing more than one exact computer resource, including
resources with different providers and contracts. Every binding contains its
complete inspectable provider/contract/runtime-artifact/resource/policy/
authority scope and its own finite budget. A correlation id may index that
snapshot but never replaces it as authority.

Each execution selects exactly one already-bound resource from that finite
set. The agent engine receives neither provider discovery nor a default,
registry, generic capability invoker, retained host context, elevation
credential, or family-wide authority. It may orchestrate only the typed
computer-execution role admitted for that run. Missing, ambiguous, revoked,
drifted, exhausted, or unavailable bindings fail without trying another.

Trusted-host/admin execution still requires an exact critical per-operation
host authorization derived from supervised consent or the already bound user
delegation. The engine supplies neither the authorization form nor its basis;
an isolated binding or authority for another resource cannot satisfy it.
Revocation blocks later admission for only the exact binding. It is not
in-flight cancellation; the current operation retains only its narrow
operation-affine signal.

This multi-resource agent authority is a separate Day 1 contract boundary
under ADR-116, not a direct agent-engine-to-provider integration. It has not
been reviewed or implemented. A run/session delegation cannot retrofit
computer access into ADR-116's current model-only binding. Acceptance of the
current `agent.run.single_move.model_only.v1` operation is not blocked by
computer-resource availability. Only a future Day 1 computer-capable product
profile remains blocked until the separately accepted typed role, both
execution contracts, multi-resource authority, and artifact-materialization
gate pass their independent conformance gates.

## Durable Execution Provenance

Every pre-effect intent and terminal fact must be specific to:

- caller/origin and, when applicable, exact agent run and engine artifact;
- provider plugin/provider, immutable execution contract, source/sidecar,
  current manifest/runtime generation, and activated runtime artifact revision;
- complete authority scope, exact bound resource and principal/isolation
  policy, authorization form, supervising actor or delegation grant/version,
  subject Run/session, budget reservation/remaining, and effective finite
  limits;
- operation/cancellation identity, executable/cwd paths, fixed environment and
  limit policy, an authorization-bound canonical operation-plan digest,
  timing/output counts, attributed provider observations, one-use elevation
  method/outcome without credential material, and typed outcome.

The executing provider's activated runtime artifact revision is mandatory
artifact-specific provenance for every execution. This execution-only slice
materializes no output artifacts and never authors artifact/object/relation
identities. A file left on a host or workspace is not promoted by path
inference; the separate Day 1 operation below owns materialization.

Raw argv, stdout, stderr, environment values, file contents, reusable
credentials, and raw exceptions remain transient and non-durable. Exact argv
is rendered for supervised consent or validated against the stored delegation,
but is not silently retained. Instead, the
eventual reviewed contract must freeze a canonical bounded operation-plan
encoding and store its explicit unkeyed SHA-256 digest in the per-operation
authorization,
pre-effect intent, provider request, and terminal fact. The encoded plan binds
the exact provider/contract/resource/artifact/authority snapshot, executable,
argv, cwd, environment policy, limits, authorization form/snapshot, and
one-operation authorization identity.
The host and provider recompute and compare it; the digest is evidence only,
never a resource id, lookup key, bearer authority, or hidden mapping. It makes
no secrecy claim and is one reason secret-bearing argv is forbidden. If a full
durable command transcript becomes required, its retention/redaction contract
must be reviewed explicitly.

## Separate Day 1 Artifact Materialization Contract

Working label `artifact.materialize.execution_output.v1` denotes a separate
operation, not a third execution mode and not behavior supplied by ADR-065's
inert vocabulary steward. One invocation materializes exactly one bounded byte
sequence as:

```text
new core.artifact
  --core.artifact.has_version----------> new core.artifact.version
new core.artifact.version
  --core.artifact.has_content_object---> lowercase-SHA-256 object
```

It must also commit one all-or-none contextual provenance relation (working
label `computer.execution.materialized_artifact_version`) connecting the
artifact-version brane to the materialization intent, exact Run, exact Move,
exact execution terminal event, exact complete resource-binding event, and
exact provider activation event carrying the ADR-118 runtime artifact
revision. These role semantics and participant validation are a missing
reviewed contract, not private metadata and not relation names frozen here.
Event anchors avoid inventing a resource registry or treating an artifact
revision digest as a brane. The relation means that these exact bytes were
materialized in this execution context; it does not claim that the payload was
their sole author. In particular, a later trusted-host file snapshot cannot by
itself prove which process created or modified the file.

The byte source must be host-owned and exact: either explicitly selected
retained bytes from a validated bounded execution observation, or bytes
snapshotted by a separately bound provider-local materialization-source role.
A caller-resubmitted byte string cannot be called provider output. A file path
is only a selector; its source provider owns no-follow resolution, bounded
snapshotting, integrity/readback, and source semantics. A path, stdout channel,
or claimed digest alone is never an artifact.

### Ownership and authority

- The execution provider owns execution observations only and creates no
  object, artifact/version brane, or artifact relation.
- One transport-neutral materialization application service owns command
  admission, exact authority, intent/terminal facts, byte-source validation,
  object/graph coordination, causal-anchor validation, and the public result.
  CLI, HTTP, web, and mobile adapters must call that same service.
- The explicitly selected materialization provider/object-store adapter owns
  exact-byte storage and integrity readback. Other providers may coexist; no
  enablement/default/sole-candidate rule selects one.
- An agent may request only its separately bound materialization role. It gets
  no object store, relation writer, provider context, service locator, or power
  to assert causal anchors.

Materialization authority is independent of execution authority. Its complete
inspectable scope binds caller/origin; exact Run and Move; exact execution
operation/terminal fact; provider, execution contract, runtime artifact and
resource-binding fact; permitted byte source/snapshot selector; exact
materialization provider/contract/runtime artifact/object destination;
create-new-artifact semantics; maximum bytes/artifact count and remaining
run/session budget; retention/privacy policy; and one materialization
operation. A finite user delegation may admit this role, but the host
reauthorizes and reserves budget for every materialization. The engine never
self-approves, relabels anchors, or supplies provider/resource identity.
Execution permission never implies artifact permission.

### Lifetime, failure, and provenance

One operation creates one new artifact and one new version. Equal bytes may
deduplicate the content object but never collapse semantic artifact/version
identity. Authority and transient byte handoff are one-use and operation-bound;
delegated authority ends on Run/session termination, revocation, exhaustion,
expiry, or binding drift. Revocation before admission prevents work. After an
object write begins it cannot erase immutable bytes or historical facts; the
operation reaches a known result or `outcome_unknown`. Transient spools are
destroyed at terminalization. Durable bytes/facts require a separate accepted
retention/deletion contract to remove them. V1 has no mutable current version,
overwrite, supersession, filename, MIME inference, or path identity.

Before object work, the host validates every Run/Move/execution/resource/
provider anchor and commits a materialization intent. Oversize, incomplete,
substituted, foreign, revoked, drifted, or unverifiable bytes fail closed; a
truncated output would require a separately named captured-prefix semantic.
The object store recomputes lowercase SHA-256 and size. After verified storage,
one graph transaction creates both branes, both ADR-065 relations, the causal
relation, and one successful terminal fact. Transaction failure creates none
of those semantic facts; an already written unreferenced content-addressed
object may remain, but ADR-065 makes clear that it is not an artifact.
Commit/readback uncertainty returns `outcome_unknown` without automatic replay,
duplicate branes, inferred success, or guessed repair.

Intent, terminal fact, and causal relation identify the materialization
operation/authority/budget; Run and Move; execution intent/terminal and
resource binding; execution provider/plugin/contract/sidecar/manifest/runtime/
activation/runtime-artifact revision; materialization provider/plugin/contract/
sidecar/manifest/runtime-artifact revision and object-store; byte-source
semantics; object SHA-256 and size; artifact/version/object and relation
identities; typed outcome; and any orphan-object possibility. Raw bytes live
only in the object substrate, not events or diagnostics.

ADR-065 and current Core already provide artifact/version/object identity plus
generic brane, event, object, and relation primitives. They do not provide this
cross-plugin application service, authority/lifecycle, resource-binding causal
fact, or contextual relation declaration/validation. Those missing contracts
are a separate Day 1 product blocker. This decision pass changes no Core code
and creates no materialization implementation.

## Acceptance Matrix And Disposition

| Acceptance condition | Current result |
| --- | --- |
| Two immutable contracts; claims provider-bound, no request-mode claim | Design pass |
| No silent downgrade or global provider selection | Design pass |
| Trusted host-user boundary and honest no-containment semantics | GO for boundary review only |
| Transport-neutral supervised and bounded-delegation authority membrane | Missing review/implementation; autonomous and supervised activation blocked |
| Per-operation admin broker authorization with one-use, non-exportable elevation material | Unproven; administrator resource unavailable |
| Trusted-host/admin provider conformance | Not run; production contract inactive |
| Existing systemd-scope isolation candidate | Rejected; preserve NO-GO |
| clone3 placement/identity plus safe delegation, lifecycle, and pre-exec release proof | Leading required candidate; unproven and unimplemented |
| Full isolated-backend adversarial ledger | Not passed; isolated contract unavailable |
| Current ADR-116 bounded model-only operation | Independent of computer-resource availability; direct CLI and typed HTTP initiation add no computer role |
| Multiple-provider, multi-resource agent-run authority | Designed here only; future Day 1 computer-capable product profile blocked |
| Provider/authority/resource/runtime-artifact provenance | Required; implementation not present |
| Exact-byte artifact materialization and causal graph provenance | Separate mandatory Day 1 gate; contract/conformance absent |
| Core changes, ADR/package freeze, runner, handler, manifest, activation | None authorized or present |

**GO** for independent contract-boundary and conformance-plan review of both
execution tracks, the transport-neutral authority membrane, and the separate
artifact-materialization gate in parallel.

**NO-GO** for implementing a runner during this decision pass; automatically
starting another backend; changing Core; allocating an ADR; freezing an
ADR-117 package; or creating a handler, manifest, registered capability, or
production activation.

**NO-GO** for activating either contract until its independent conformance
gate passes. This does not block acceptance of ADR-116's current bounded
model-only operation. **NO-GO** for the future Day 1 computer-capable product
profile until both execution contracts, the separately bound multi-resource
agent authority, autonomous delegated authority, and the independent artifact-
materialization contract pass their independent gates and then compose.
