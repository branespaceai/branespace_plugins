# Local Execution Contract Split — Design Decision (Not An ADR)

Date: 2026-07-13
Status: design-only; both production contracts inactive
Core evidence pin: `1cefb0336fa8230c3db4797ce60f8494a8f3f823`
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

Each provider and each contract passes its own conformance gate. Agentic-engine
Day 1 acceptance is conjunctive: at least one conforming trusted-host/admin
resource, at least one conforming isolated resource, and the separately
reviewed multi-resource agent authority must all exist. Neither contract is an
optional later enhancement.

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
   output byte stream is not automatically a durable Branespace artifact.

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
An agent engine is trusted only within its finite bound role and cannot approve
its own critical authority. Containing a malicious provider plugin remains the
conditional G6 deployment boundary; a payload sandbox does not provide it.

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

### Smallest CLI-first slice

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

The complete durable authority scope uses the explicit provider tuple,
contract, local-principal resource declaration, executable path, cwd path, and
policy. Paths are the durable v1 identity; there is no opaque resource id,
keyed hash, hidden mapping, or new registry. The provider must no-follow
resolve and inspect both paths, pin/revalidate the executable object according
to its Debian contract, and abort on drift before spawn. Executable-path
approval identifies the entry point, not every interpreter, loader, library,
JIT byte, or descendant; provider dependency observations must not be presented
as stronger transitive code provenance.

Every invocation is `critical`. After exact binding and provider-independent
validation, but before durable intent or provider OS work, the owning CLI must
display and confirm once:

- exact provider, resource, declared principal, contract, and policy;
- executable, complete argv, cwd, fixed environment policy, stdin EOF, and
  limits; and
- a prominent warning that there is no containment, effects may persist,
  descendants may escape termination, host secrets may be reacquired, and
  ambient elevation may be reachable.

Approval is operation-specific and cannot be remembered, widened, delegated
to the provider, inferred from installation, or reused by an agent. Binding or
input drift, cancellation, or failed dispatch expires it. Core's existing
generic command gate and durable scoped grants do not supply this one-shot
critical approval; it remains part of the unreviewed operation membrane.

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
handle; one-shot critical approval; concurrent bounded output; deadline and
cancel races; crash/orphan honesty; exact provider/resource/artifact
provenance; and coexistence with other providers. The administrator resource
additionally needs an OS-specific one-operation authorization proof.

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
directly in an FD-selected v2 cgroup and return a pidfd. This removes the
rejected post-spawn numeric-migration edge; it proves only initial placement
and stable identity for that child, not process-tree containment or a complete
sandbox. See the Linux [`clone(2)` manual](https://man7.org/linux/man-pages/man2/clone.2.html)
and [cgroup v2 documentation](https://docs.kernel.org/admin-guide/cgroup-v2.html).

It remains unavailable and must not be implemented until a design/evidence
review establishes all of these gates:

| Gate | Required proof; any failure is `unavailable` |
| --- | --- |
| Exact platform | One kernel/architecture with unified v2, both clone flags, required controllers, pidfd wait/signal, `cgroup.kill`, and no fork-plus-`cgroup.procs` fallback. |
| Safe delegation | An FD-pinned, operation-private, empty valid-domain cgroup under a correctly delegated and controller-bounded parent; limits, type, depth, descendants, and ownership written/read back before spawn. |
| Authority separation | Payload and unrelated same-UID code receive no reachable cgroup mount, directory/control FD, migration right, or cross-operation limit/kill authority. If direct same-UID delegation cannot prove this, a distinct-credential narrow lifecycle owner is required. |
| Atomic release | One `clone3()` with both flags creates the child in the prepared leaf and returns the retained pidfd before any untrusted byte runs; PID reuse tests show no numeric-PID control edge. |
| Independent lifetime | A pre-release lifecycle owner retains exact cgroup handles and an immutable deadline; request process, provider, or agent crash/stop/deadlock cannot disable required kill and cleanup. |
| Tree cancel | Descendants cannot migrate out; operation-affine cancel/timeout uses `cgroup.kill`; adversarial fork, double-fork, `setsid`, subgroup, migration, concurrent-fork/kill, duplicate, and wrong-operation tests pass. |
| Cleanup truth | Reap the initial child, observe `cgroup.events populated=0`, collect bounded final counters, remove the exact leaf, and show no residue over repeated crash cycles. D-state or lost evidence remains pending/unavailable, never clean. |
| Full isolation ledger | The prior filesystem, workspace, network, namespace, executable, FD, environment, IPC/device, core-dump, quota, output, timeout, crash, and cleanup primitive/test matrix still passes. Cgroups supply none of the missing non-cgroup isolation. |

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

Trusted-host/admin execution still requires its exact critical one-operation
approval; an isolated binding, CLI approval, or authority for another resource
cannot satisfy it. Revocation blocks later admission for only the exact
binding. It is not in-flight cancellation; the current operation retains only
its narrow operation-affine signal.

This multi-resource agent authority is a separate Day 1 contract boundary
under ADR-116, not a direct agent-engine-to-provider integration. It has not
been reviewed or implemented. Agentic-engine acceptance remains blocked until
it and both execution contracts pass their gates.

## Durable Provenance And Artifacts

Every pre-effect intent and terminal fact must be specific to:

- caller/origin and, when applicable, exact agent run and engine artifact;
- provider plugin/provider, immutable execution contract, source/sidecar,
  current manifest/runtime generation, and activated runtime artifact revision;
- complete authority scope, exact bound resource and principal/isolation
  policy, approval actor/method/time, and effective finite budget;
- operation/cancellation identity, executable/cwd paths, fixed environment and
  limit policy, an approval-bound canonical operation-plan digest,
  timing/output counts, attributed provider observations, and typed outcome;
  and
- each separately materialized output artifact's exact identity, digest,
  producing resource, operation, and materialization contract, if such a
  contract is later admitted.

The executing provider's activated runtime artifact revision is mandatory
artifact-specific provenance for every execution. This execution-only slice
materializes no output artifacts and records an explicit empty artifact set.
A file left on a host or workspace is not promoted by path inference.

Raw argv, stdout, stderr, environment values, file contents, reusable
credentials, and raw exceptions remain transient and non-durable. Exact argv
is rendered for critical approval but is not silently retained. Instead, the
eventual reviewed contract must freeze a canonical bounded operation-plan
encoding and store its explicit unkeyed SHA-256 digest in the approval,
pre-effect intent, provider request, and terminal fact. The encoded plan binds
the exact provider/contract/resource/artifact/authority snapshot, executable,
argv, cwd, environment policy, limits, and one-operation approval identity.
The host and provider recompute and compare it; the digest is evidence only,
never a resource id, lookup key, bearer authority, or hidden mapping. It makes
no secrecy claim and is one reason secret-bearing argv is forbidden. If a full
durable command transcript becomes required, its retention/redaction contract
must be reviewed explicitly.

## Acceptance Matrix And Disposition

| Acceptance condition | Current result |
| --- | --- |
| Two immutable contracts; claims provider-bound, no request-mode claim | Design pass |
| No silent downgrade or global provider selection | Design pass |
| Trusted host-user CLI boundary and honest no-containment semantics | GO for boundary review only |
| Critical one-shot authority and provenance membrane | Missing review/implementation; activation blocked |
| Administrator one-operation authorization with no reusable credential | Unproven; administrator resource unavailable |
| Trusted-host/admin provider conformance | Not run; production contract inactive |
| Existing systemd-scope isolation candidate | Rejected; preserve NO-GO |
| clone3 plus safely delegated cgroup/lifecycle proof | Leading required candidate; unproven and unimplemented |
| Full isolated-backend adversarial ledger | Not passed; isolated contract unavailable |
| Multiple-provider, multi-resource agent-run authority | Designed here only; Day 1 agent acceptance blocked |
| Provider/authority/resource/runtime-artifact provenance | Required; implementation not present |
| Generated-file artifact provenance | Separate materialization contract required; no path inference |
| Core changes, ADR/package freeze, runner, handler, manifest, activation | None authorized or present |

**GO** for independent contract-boundary and conformance-plan review of both
required tracks in parallel.

**NO-GO** for implementing a runner during this decision pass; automatically
starting another backend; changing Core; allocating an ADR; freezing an
ADR-117 package; or creating a handler, manifest, registered capability, or
production activation.

**NO-GO** for activating either contract until its independent conformance
gate passes. **NO-GO** for Day 1 agentic-engine acceptance until both contracts
and the separately bound multi-resource agent authority pass together.
