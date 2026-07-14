# Phase 1: Default Local Computer-Resource Plugin Design And Feasibility

> Historical record, accepted directionally on 2026-07-13. Its detailed
> ownership, authority, gap decomposition, and backend-neutral claims are
> superseded by the historical backend evidence in
> [`REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md`](REVISED_DESIGN_AND_PHASE_2_BACKEND_SELECTION.md)
> and the governing decisions in
> [`LOCAL_EXECUTION_CONTRACT_DECISION.md`](LOCAL_EXECUTION_CONTRACT_DECISION.md)
> and
> [`NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md`](NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md).
> Do not implement from this historical record. In particular, its earlier
> package-GO, relative-cwd, writable-workspace/quota, G1-G6 decomposition, and
> absolute argv-redaction details are withdrawn; only the governing records
> above govern current work. The historical revision rejects its selected backend
> and does not authorize a runner spike. Acceptance of ADR-116's current bounded
> model-only operation, now initiated through direct CLI or typed HTTP, is not
> gated by this computer-resource work.
> The governing records additionally make those two future computer surfaces
> coequal, keep transport authentication separate from consent/authority, and
> require both captured-stream and generated workspace-file artifact source
> gates on the exact Debian GNU/Linux 13.6 amd64 target; this body is not current
> authority for those subjects.

Date: 2026-07-12
Evidence repinned: 2026-07-14
Status: non-authoritative design and feasibility record
Core evidence pin: `ec13156926164922ad0b42b2cdce408e085ce6c8`
Production capability status: **inactive**

## 1. Executive Decision

The smallest candidate for a production-worthy vertical slice is one explicitly
bound, workspace-isolated, synchronous argv execution attempt on the local
machine:

```text
trusted local command
-> exact caller and exact local provider binding
-> exact contract, runtime-artifact, policy, and authority intersection
-> host-authored immutable execution scope
-> one sandboxed process-tree attempt with no implicit shell
-> bounded stdin, time, stdout, and stderr
-> cancellation and process-tree cleanup
-> host-authored intent and terminal provenance
-> transient typed result
```

The shared contract should describe only that bounded argv effect. The local
provider should own local executable resolution, OS-specific isolation,
subprocess management, network denial, cleanup, and redacted diagnostics. It
must not become an abstraction over E2B, Modal, Docker, Azure, remote machines,
or every future computer-resource implementation.

The feasibility result is split:

- **GO** for an inert contract package, provider-local implementation spike,
  deterministic validators, adversarial isolation tests, and a non-production
  conformance harness.
- **NO-GO** for production activation at the pinned Core revision under this
  design's security bar. Core permits ordinary generic capability invocation,
  but does not yet provide the stricter exact computer-execution operation
  membrane, scoped resource authority, pre-effect/terminal execution
  provenance, or cancellation semantics elected here.
- **NO-GO** for agent-engine consumption. The accepted `agent.run` profile is
  model-only and exposes no computer-resource callback. Agent integration is a
  separate later contract, not part of the first vertical slice.

No Core file is changed by this record, no ADR is allocated, and no production
capability is registered or activated.

## 2. Scope, Authority, And Evidence

This analysis read Core as an immutable Git revision. The working Core checkout
was clean and its `HEAD` equalled the requested pin. Evidence references below
are therefore of the form `Core@ec131569:<path>:<lines>`.

Architecture authority is limited to Accepted ADRs. The ADR register says
Proposed ADRs cannot authorize implementation or production activation, and
design/feasibility records are explicitly non-authoritative
(`docs/adr/README.md:8-22,35-50,86-98`). The task-specific dependency map is:

```text
plugin lifecycle/contracts:
ADR-007 -> ADR-008 -> ADR-012 -> ADR-013 -> ADR-016 -> ADR-064 -> ADR-117 -> ADR-118

capability execution:
ADR-010 -> ADR-023 -> ADR-028 -> ADR-034

multiplicity and agent separation:
ADR-097 -> ADR-115 -> ADR-116
```

The register itself says computer-resource orchestration remains plugin behavior
over independently bound contracts (`docs/adr/README.md:172-186`). ADR-116
assigns provider-specific configuration, secret references, allocation,
isolation claims, execution, synchronization, cleanup, and redacted diagnostics
to computer-resource plugins
(`docs/adr/ADR-116-distinct-bounded-agent-run-capability-and-durable-single-move-boundary.md:284-308`).

The analysis also followed the exact normative companions incorporated by
ADR-117 and ADR-118. In particular:

- contract packages and their source references are inert and do not route,
  authorize, bind, or invoke
  (`docs/superpowers/specs/2026-07-11-capability-contract-package-and-declared-compatibility-reference-boundary.md:15-23`);
- exact contract semantics include effects, errors, lifecycle, cardinality,
  provenance, and cancellation, not just JSON shape
  (`docs/adr/ADR-117-versioned-capability-contract-package-and-declared-compatibility-reference-boundary.md:31-34,165-178`); and
- a runtime-artifact revision identifies staged plugin bytes but is not a
  sandbox and does not attest absolute files, native dependencies, the network,
  or external processes
  (`docs/adr/ADR-118-activated-runtime-artifact-revision-and-provider-contract-sidecar-boundary.md:97-123`).

## 3. Proposed Contract Invariants

These are the security requirements elected for `computer.argv.execute.v1`.
They do not retroactively prohibit Core's ordinary sole-provider routing or
generic synchronous capability path for other contracts.

1. The local provider is a plugin, not kernel behavior and not an agent-engine
   module.
2. No plugin imports another plugin, reads its registry, calls its services,
   mutates its tables, or shares implementation state.
3. No caller or provider receives a generic capability invoker, service
   locator, raw store, handler, registry, database connection, or vault.
4. Availability is not selection. Installation, enablement, activation, being
   first-party, being bundled, or being the sole installed candidate does not
   make the local provider authoritative.
5. Every effect uses an exact, host-authored, operation-scoped binding and
   authority plan. Provider identity and authority are not payload fields.
6. Effective risk comes from the admitted provider contract, never from caller
   input. The proposed v1 provider is high-risk and always requires its exact
   scoped authority.
7. No implicit shell is used. The provider calls an argv API with the resolved
   executable as the actual first argument and never constructs a command
   string.
8. Executable selection, argv, working directory, filesystem scope,
   environment, secrets, stdin, timeout, output bounds, network access,
   cancellation, cleanup, redaction, and provenance are separate validated
   boundaries. None is inferred from the current process, repository, user
   shell, `PATH`, environment, or provider settings.
9. An unenforceable restriction fails closed before spawn. A label such as
   `network=denied` or `workspace-only` is never accepted as proof.
10. Provider work occurs outside Core database transactions. Core remains the
    only author of shared lifecycle and provenance facts.
11. Request content, argv, environment values, stdin, stdout, stderr, file
    contents, and secrets do not enter generic logs or metadata-only durable
    facts.
12. A timeout, cancellation, output-limit termination, provider crash, cleanup
    failure, or commit uncertainty never triggers an automatic retry.

These follow the Interaction Membrane and no-ambient-invoker rules in ADR-004
(`docs/adr/ADR-004-plugin-communication-is-kernel-mediated.md:17-45,47-85`),
explicit binding rules in ADR-097
(`docs/adr/ADR-097-plugin-multiplicity-and-binding-boundary.md:21-33,79-101,158-187`),
and the restricted provider context plus permanent agent-role boundary in
ADR-116
(`docs/adr/ADR-116-distinct-bounded-agent-run-capability-and-durable-single-move-boundary.md:216-230,284-314`).

## 4. Boundary Decomposition

### 4.1 Inert shared contract steward

Use a separately installable, entrypoint-free steward plugin:

```text
plugin id:         ai.branespace.core.computer_resources
capability family: computer.argv.execute
contract id:       computer.argv.execute.v1
semantic profile:  computer.argv.execute.semantics.workspace_isolated.v1
request schema:    computer.argv.execute.request.v1
response schema:   computer.argv.execute.response.v1
```

The steward declares the ADR-117 package but does not declare
`provides: computer.argv.execute`, has no runtime entrypoint, and receives no
authority. Its ownership is schema stewardship, not provider monopoly. This is
the same separation ADR-117 uses for `core.models` and concrete model providers
(`docs/adr/ADR-117-versioned-capability-contract-package-and-declared-compatibility-reference-boundary.md:226-246`).

ADR-117 does not require a separate steward plugin; this is a deliberate design
choice. The security invariant justifies separating the shared meaning before a
second provider exists: the contract is the reviewed authority membrane, not a
claim that all compute backends are interchangeable. If boundary review finds
that independent stewardship adds no value, the local provider may steward the
same exact package in its manifest without merging contract semantics into its
runtime code. In either packaging, the contract must not acquire allocation,
image, VM, container, GPU, cloud region, billing, remote transport, or agent-loop
fields.

### 4.2 Provider-specific local plugin

Use a distinct provider plugin:

```text
plugin id:   ai.branespace.provider.computer.local
provider id: ai.branespace.provider.computer.local.argv
capability:  computer.argv.execute
risk:        high
```

The provider manifest references the exact steward package and declares every
runtime module in `runtime_artifacts`. Runtime registration contributes one
handler through the public registration API
(`branespace/app/services/plugin_runtime/commands.py:176-200`) and one matching
ADR-118 claim (`branespace/app/services/plugin_runtime/commands.py:236-268`).
Core derives the provider plugin, capability, activated manifest digest, and
runtime-artifact revision during sidecar materialization; plugin code cannot
supply them (`docs/adr/ADR-118-activated-runtime-artifact-revision-and-provider-contract-sidecar-boundary.md:138-179`).

The local plugin may support only hosts for which its one selected isolation
backend proves the v1 filesystem, network, process, IPC, crash, and resource
contract. Unsupported hosts fail runtime contribution or operation readiness as
the host state `unavailable`; they do not degrade to an unsandboxed subprocess.

### 4.3 Dedicated caller plugin and surface

The first concrete consumer is an entrypoint-free declarative caller plugin:

```text
plugin id:   ai.branespace.core.computer_cli
requires:    computer.argv.execute
accepts:     exact ai.branespace.core.computer_resources / computer.argv.execute.v1 digest
entrypoint:  none
surface:     local.cli only
commands:    kernel.computer_executions.invoke
             kernel.computer_executions.authority.grant
             kernel.computer_executions.authority.revoke
```

It follows the ordinary install, enable, and activate lifecycle. Runtime loading
publishes its active caller requirement but no handler or provider. The command
origin is host-authored `local.cli`; the caller plugin id is fixed by trusted CLI
composition rather than accepted from argv or provider payload. This exact
caller is the v1 permission/authority subject. V1 adds no HTTP route, Web Shell
handoff, or background surface. The grant/revoke commands accept the same
explicit provider/executable/workspace selections, derive the closed authority
scope themselves, and accept neither raw scope JSON nor a caller-supplied
digest.

### 4.4 Why this is not a universal computer abstraction

`computer.argv.execute.v1` means exactly one bounded process-tree attempt using
argv semantics. A future container, remote POSIX host, or other provider may
implement the exact package only if it can honor every semantic clause. E2B,
Modal, Docker, Azure, a GPU batch service, a persistent VM, or a remote desktop
may expose different capabilities and contracts instead. Core should not invent
a common allocation object, lifecycle, settings shape, or fallback router for
them.

## 5. Recommended First Contract

### 5.1 Digest-bound semantic profile

The production target is the ADR-117 package's exact semantic-profile identity:

```text
computer.argv.execute.semantics.workspace_isolated.v1
```

It is synchronous from the caller's perspective, makes one spawn attempt, owns
one process tree, and has no retry, continuation, streaming, PTY, interactive
session, background worker, package installation, nested provider call, or
agent behavior. Its first surface is one dedicated `local.cli` command. V1 adds
no HTTP, Web Shell, or background invocation surface.

ADR-118 does not add a generic execution-profile field to a sidecar. The sidecar
references `computer.argv.execute.v1`; that package digest already commits to
this exact semantic profile. G1 must enforce the complete package intersection
rather than adding a provider-authored profile claim.

### 5.2 Trusted CLI command request

The dedicated command accepts this transport-neutral app-service input from
trusted CLI composition:

```json
{
  "schema_version": 1,
  "provider_id": "ai.branespace.provider.computer.local.argv",
  "executable_path": "/reviewed/absolute/program",
  "workspace_path": "/explicit/absolute/workspace",
  "argv": ["argument-one", "argument-two"],
  "working_directory": "relative/path",
  "stdin_text": "optional UTF-8 text"
}
```

The fixed caller plugin and host-authored `local.cli` origin are not request
fields. `provider_id`, `executable_path`, and `workspace_path` are mandatory and
never defaulted. Command admission and bounded syntax checks precede filesystem
resolution, contract intersection, authority reads, intent, or spawn. These
sensitive command values are frozen for the current operation but are neither
logged nor persisted.

### 5.3 Provider request

The provider-facing request is deliberately not the authority plan:

```json
{
  "schema_version": 1,
  "argv": ["argument-one", "argument-two"],
  "working_directory": "relative/path",
  "stdin_text": "optional UTF-8 text",
  "metadata": {}
}
```

Rules:

- `argv` contains arguments after `argv[0]`. The future reviewed Core operation
  binding supplies the selected executable; the provider constructs
  `[resolved_executable, *argv]`.
- `working_directory` is a relative POSIX path within the bound workspace. An
  empty value means the bound workspace root because the contract says so; it is
  not a provider default.
- `stdin_text` is optional and finite. Omission means immediate EOF.
- `metadata` is present only as the exact empty object in v1.
- Provider, plugin, capability, executable path, filesystem roots, environment,
  secrets, network, limits, handler, route, binding, authority, lifecycle, and
  fallback fields are rejected in the request.

Provisional hard maxima to freeze before package-digest review:

| Dimension | Proposed v1 maximum |
| --- | ---: |
| arguments | 128 |
| one argument | 8,192 UTF-8 bytes |
| aggregate argv | 65,536 UTF-8 bytes |
| relative working directory | 1,024 UTF-8 bytes and 16 segments |
| stdin | 65,536 UTF-8 bytes |
| wall time | 30,000 ms |
| CPU time | 30,000 ms |
| resident memory | 536,870,912 bytes |
| processes in the execution tree | 64 |
| open file descriptors | 256 |
| additional workspace bytes written | 1,073,741,824 bytes |
| one created or extended file | 268,435,456 bytes |
| new workspace filesystem entries | 10,000 |
| stdout | 1,048,576 bytes |
| stderr | 1,048,576 bytes |
| termination grace | 1,000 ms before forced kill |

The ADR-117 closed schema can express the structural limits, but aggregate byte
budgets and relative-path semantics also need bounded host validation. Generic
JSON-object acceptance is not sufficient.

### 5.4 Host-authored execution binding

The provider receives an immutable context that is created only after the exact
operation membrane succeeds. Conceptually it contains:

```text
schema/profile identity
original caller plugin id
selected provider id and plugin id
capability and risk
contract steward/id/digest
activated manifest digest
runtime-artifact revision
workspace scope id and verified root
executable id, verified absolute path, and stable fingerprint/digest
fixed filesystem policy
fixed clean-environment policy
fixed no-secret policy
fixed stdin/time/output and OS-resource budgets
fixed network-denied policy
binding digest
authority-scope schema id and digest
host execution id
cancellation callback/state
```

This context is data plus narrow host operations, not a retained host context or
generic invoker. It exposes no provider registry, connection/secret resolver,
event appender, or ability to select a different executable, workspace,
provider, contract, or policy.

V1 persists no universal binding profile, provider default, executable alias,
workspace setting, or precedence rule. The dedicated CLI operation supplies the
exact caller, provider, executable, and workspace selections for each attempt;
the host resolves and materializes them before any effect.

The binding and authority digests commit only to bounded non-content identities,
opaque executable/workspace scope ids, policy versions, and budgets. They do
not commit to or reveal raw paths, argv, stdin, environment values, or output.
The complete request remains frozen in memory for the one attempt and is
destroyed with the operation scope; no deterministic content fingerprint is
persisted.

### 5.5 Provider result

The provider returns bounded observations only:

```json
{
  "schema_version": 1,
  "state": "exited",
  "exit_code": 0,
  "stdout_text": "bounded UTF-8 output",
  "stderr_text": "bounded UTF-8 output",
  "stdout_bytes": 19,
  "stderr_bytes": 0,
  "stdout_truncated": false,
  "stderr_truncated": false,
  "duration_ms": 12,
  "cleanup_state": "completed",
  "metadata": {}
}
```

`state` is one of `exited`, `spawn_failed`, `timed_out`, `cancelled`,
`output_limit`, `output_invalid`, `resource_limit`, or `cleanup_failed`.
Optional `exit_code` and `termination_signal` appear only when observed. Invalid
UTF-8 output terminates the attempt as `output_invalid`; v1
does not carry arbitrary binary output. `outcome_unknown` is never a provider
result because provider code cannot observe Core commit/readback certainty.

The provider cannot author caller/provider/binding/authority identities. Core
wraps those from the admitted operation and validates the provider observations
before writing terminal provenance or returning the public response.

### 5.6 Host public response

The dedicated app service returns a separate host-owned DTO. Pre-effect states
are `command_denied`, `payload_invalid`, `unavailable`, `not_bound`,
`authority_denied`, and `intent_record_failed`; none carries provider output.
After an attempt it carries the validated provider result plus host execution,
provider, contract, binding, authority, and terminal-fact identities. Core may
instead return `provider_failed` when the handler raises or `outcome_unknown`
when terminal commit or readback certainty is lost. The host never synthesizes
a successful provider result for either state.

The ADR-117 package response schema governs the provider result. The host public
DTO is a command/app-service contract, just as ADR-116 distinguishes its
provider result from public response; it is not smuggled into the package or
authored by the provider.

### 5.7 Local execution semantics

- **Executable:** selected explicitly by the trusted command and resolved by the
  host into the operation binding. No `PATH` search, alias, settings default,
  environment selection, or caller-supplied `executable=` override. V1 permits
  only reviewed native executables outside the writable workspace and rejects
  scripts/shebangs; a future script profile must bind interpreter and script as
  separate identities. The provider verifies the executable and required
  read-only loader/dependency set immediately before spawn and records the
  observed fingerprints.
- **Argv:** pass a sequence to the OS API with `shell=False`. Reject NUL,
  non-Unicode-scalar text, over-budget values, and an attempt to smuggle a
  provider/executable override.
- **Working directory:** resolve by no-follow component walking beneath the
  bound workspace. Reject absolute paths, `..`, symlink components, missing or
  non-directory targets, replacement, and detected mutation.
- **Filesystem:** exactly one bound workspace is read/write, required executable
  and runtime dependencies are read-only, and a private temporary directory is
  ephemeral. Everything else is denied by the selected OS isolation backend.
  The provider enforces additional-written-byte, per-file, and new-entry quotas
  rather than measuring only after damage. Authorized workspace mutations are
  immediate and non-transactional: they may survive exit failure, timeout,
  cancellation, provider failure, or Core crash and are never implicitly rolled
  back. The provider fails closed if it cannot prove these semantics.
- **Environment:** start from an empty environment. Supply only fixed
  contract-defined locale plus ephemeral `HOME` and temporary-directory values.
  Do not inherit `PATH`, proxy variables, credentials, language runtime hooks,
  loader variables, shell startup variables, or the Core process environment.
- **Secrets:** no secret refs or secret values in v1. The provider does not call
  `require_default_connection`, and the child cannot see host secret stores
  through its filesystem or environment scope.
- **Stdin:** copy bounded UTF-8 text to a pipe, close it deterministically, and
  treat a broken pipe as an observation rather than a reason to retry.
- **Timeout:** use a monotonic deadline. Expiry terminates the exact process
  tree, drains or closes bounded pipes, escalates after the fixed grace period,
  and returns `timed_out` only after cleanup is observed.
- **Resource limits:** enforce the contract's CPU-time, resident-memory,
  process-count, open-file, and workspace-write ceilings through the selected
  platform backend. Crossing one terminates the owned tree as `resource_limit`;
  an unavailable limit mechanism makes the provider unavailable before spawn.
- **Descriptors, devices, and IPC:** close every inherited descriptor except the
  deliberately created stdio/control endpoints. Expose no host devices, PTY,
  shared-memory segment, host IPC namespace, tracing/debug interface, or
  `ptrace`-equivalent authority. The child may use only process-local IPC created
  inside its isolated lifetime.
- **Output:** drain stdout and stderr concurrently into bounded byte buffers.
  Crossing either limit terminates the tree and returns `output_limit`; never
  buffer unbounded data or deadlock on one full pipe.
- **Network:** deny IP and Unix-domain network access in v1; do not expose
  pre-existing host sockets through the workspace or other mounts. Ordinary
  inherited stdin/stdout/stderr pipes are not network authority. Environment
  cleanup alone is not isolation. If the platform backend cannot enforce the
  denial, readiness and execution fail.
- **Cancellation:** accept only the host-owned execution cancellation signal.
  Never accept a PID, process-group id, bearer token, or cancellation flag from
  the provider request.
- **Cleanup:** own the entire process tree and ephemeral directory. On every
  terminal path, terminate descendants, close file descriptors, drain/close
  pipes, and remove ephemeral state. Cleanup failure is visible and prevents a
  normal success claim. The selected backend must couple the isolated lifetime
  to its supervisor so provider/Core death causes kernel-enforced tree teardown,
  or must provide a separately reviewed durable reattach-and-reap design. V1
  chooses teardown and does not recover/replay a crashed attempt.
- **Redaction:** stdout/stderr are explicit transient result content delivered
  only to the authorized caller; they are not diagnostics and are not persisted
  by this capability. All errors, logs, traces, and inspection output use fixed
  codes and counts. They never include argv, stdin, output, environment, paths
  beyond approved bounded identities, exception text, or secret-like host data.
- **Provenance:** provider observations include only bounded measurements. Core
  owns the exact caller/provider/contract/runtime/binding/authority identities,
  the pre-spawn intent, terminal state, cancellation actor, and durable relation
  to a parent operation when one exists.

## 6. Required Core Interaction Inventory

Classification:

1. already supported by a public Core mechanism;
2. properly plugin-local; or
3. a missing cross-plugin/kernel-mediated contract.

| Interaction | Class | Evidence and decision |
| --- | --- | --- |
| Inert contract package and closed request/response schemas | 1 | ADR-064 admits honest capability contracts; ADR-117 and its companion provide exact package identity, grammar, digests, bounded schemas, and source inspection. |
| Entrypoint-free declarative caller with exact requirement | 1 | Existing active-plugin descriptors and manifest `requires`/contract requirements support a caller that publishes no handler. The fixed `computer_cli` identity is properly contract-specific composition. |
| Source discovery | 1 | Data-only discovery is inert and performs no import, registration, grant, binding, or invocation (`ADR-064:21-38`). |
| Install, enable, and activate exact release | 1 | Existing plugin lifecycle applies; none of these phases selects or invokes the provider. |
| Runtime artifact staging and revision pin | 1 | ADR-118 stages, hashes, verifies, and loads declared runtime bytes (`ADR-118:55-123`). |
| Provider registration and exact handler publication | 1 | `RuntimeRegistrationContext.provide_capability` contributes the four-field descriptor plus handler (`plugin_runtime/commands.py:176-200`). |
| Provider contract sidecar | 1 | `declare_provider_contract` plus ADR-118 atomically bind exact provider/runtime/package identity, but not authority (`ADR-118:125-179,201-221`). |
| Multiple active computer providers | 1 | Multiplicity is valid; explicit ordinary routes exist and ambiguous routes fail (`ADR-028:58-89`; `ADR-097:35-57`). |
| Explicit production provider binding | 3 | Generic routing may validly choose a sole candidate for ordinary contracts. This high-risk contract elects ADR-097's exact operation-plan mode and rejects that fallback. The current generic binding plan is inspection, not execution authority. |
| Command admission for a dedicated computer operation | 3 | ADR-023 supplies the public policy primitive, but no `kernel.computer_executions.invoke` descriptor/service exists. Existing generic CLI/HTTP commands are not the required exact operation membrane. |
| Generic selected-provider permission | 1 | The current broker validates active caller requirement, selected provider, provider risk, and coarse grant (`ADR-010:23-39`; `ADR-028:91-134`). It is supporting substrate only. |
| Exact executable/workspace/network/resource authority | 3 | The generic grant key is only caller + capability + risk. A narrower provider/resource/operation scope requires its own accepted schema (`ADR-010:23-32`). |
| Exact ADR-117/118 consumer/provider/runtime intersection | 3 | ADR-118 explicitly defers enforcement to a later operation boundary (`ADR-118:201-221`). |
| Immutable JSON envelope and exact handler lookup | 1 | Generic invocation freezes JSON, revalidates routing/permission/handler, calls the exact handler, and revokes its context (`ADR-034:20-95`; `capability_invocations/queries.py:230-405`). Useful for a harness, not sufficient for production execution. |
| Dedicated command request and public response DTOs | 3 | Core has generic envelopes, but the selected provider/executable/workspace command and outcome-unknown public contract are computer-operation-specific and absent at the pin. |
| Local executable resolution and fingerprinting | 2 | Provider-specific local behavior; Core must bind the approved identity but should not implement OS path mechanics. |
| OS process isolation and filesystem enforcement | 2 | Provider-specific local implementation. Core's Python plugin runtime is trusted code and is not a sandbox (`ADR-016:66-68`). |
| Clean environment construction | 2 | Provider-specific process behavior constrained by the reviewed operation binding. |
| CPU/memory/process/FD/disk quotas, IPC/device isolation, and parent-death teardown | 2 | These are selected-OS runner mechanics. Failure to prove them makes the provider unavailable; Core should not universalize their implementation. |
| Bundled-release source trust receipt | 2, out-of-band | ADR-117/118 provide identity, not publisher authentication. Distribution policy must pin and admit the audited first-party source before activation. |
| Secret resolution | 1, unused | ADR-074 provides operation-scoped provider-owned connection/secret resolution. V1 rejects secrets and must not call it. Future environment-secret injection needs a separately reviewed computer contract. |
| Bounded stdin, monotonic timeout, concurrent output capture, process-tree cleanup | 2 | All are local subprocess mechanics and contract conformance. Generic invocation does not imply them (`ADR-034:97-99`). |
| Cross-boundary cancellation by owning caller/run | 3 | Generic invocation has no cancellation contract or host-owned execution identity. |
| Generic metadata-only capability trace | 1 | ADR-034 records one post-operation trace without payload/response content (`ADR-034:130-166`). It remains useful secondary audit data. |
| Pre-effect intent and trustworthy terminal execution provenance | 3 | Generic trace happens after the provider effect and cannot attest executable, sandbox, bounds, cleanup, or parent causality. Provider contexts have no event appender. |
| Transient typed response | 1 + 2 | Core can wrap bounded JSON; provider must bound output before returning. The dedicated operation must add stricter aggregate response limits. |
| Durable output artifact | Not required | V1 returns transient text only. Later material output should use the independently authorized artifact/object contracts, not private files presented as shared truth. |
| Agent-engine to computer-resource invocation | 3, deferred | Current `AgentRunProviderInvocationContext` exposes only `invoke_bound_model_inference`; ADR-116 requires a future typed role. |
| Provider-private database or migration | Not required | V1 needs no durable provider state. Execution state must not be hidden in a plugin database. |

## 7. Exact Missing Core Contracts

### Gap G1: exact computer-execution operation membrane

This is the principal production blocker.

- **Consumer:** `kernel.computer_executions.invoke` from host-authored
  `local.cli`, acting for the exact active entrypoint-free
  `ai.branespace.core.computer_cli` caller whose activated manifest requires
  `computer.argv.execute` and the exact package. Later consumers must use a
  reviewed operation boundary rather than private calls.
- **Provider:** one explicitly selected, active, handler-ready
  `computer.argv.execute` provider whose activated manifest contains the exact
  source reference and whose loaded runtime publishes the matching ADR-118
  sidecar and artifact revision.
- **Authority:** a host-derived closed `computer.argv.execute.authority_scope.v1`
  and binding digest covering caller, provider, risk, contract, runtime
  generation, executable identity, workspace, filesystem, clean environment,
  no-secret rule, stdin/time/output and OS-resource budgets, network policy,
  cancellation, and cleanup. The caller supplies neither raw scope JSON nor a
  digest. A coarse generic grant does not substitute.
- **Lifetime:** one admitted operation and one process-tree attempt. The binding
  and any callback are immutable, operation-affine, and non-reusable. Revalidate
  immediately before pre-effect intent and immediately before spawn.
- **Revocation:** command/permission/binding/sidecar/runtime drift before spawn
  fails closed. Provider return/raise, terminal cleanup, cancellation, authority
  revocation, or process restart invalidates every callback and prepared state.
  Provider/Core death also triggers the provider-local kernel-enforced lifetime
  coupling so the process tree cannot outlive loss of its control handle.
  Retained use returns a fixed sanitized error.
- **Failure:** missing explicit provider, ambiguous binding, absent or mismatched
  contract intersection, stale runtime, denied scope, invalid request, missing
  handler, or unenforceable restriction creates no process and no execution
  lifecycle. After spawn, timeout/cancel/output/provider/cleanup/commit failures
  never fall back or retry. Commit uncertainty returns `outcome_unknown`.
- **Provenance:** the host records exact execution id, caller, command origin,
  provider/plugin/capability/risk, package identity/digest, activated manifest,
  runtime-artifact revision, binding and authority digests, executable identity
  digest, scope/budget identifiers, and parent causal identity. Raw argv,
  environment, stdin, outputs, secret refs/values, and exception text are absent.

The membrane must enforce ADR-118's exact intersection in the selected scope:

```text
trusted exact source package
AND consumer contract requirement
AND provider source compatibility reference
AND exact provider runtime sidecar
AND activated manifest and runtime generation
AND policy and authority
```

ADR-118 says a later exact-contract consumer must enforce this intersection
within its own accepted operation scope (`ADR-118:207-221`). Core does not apply
it to generic invocation at the pin. This design elects that stricter mode; the
missing piece is the reviewed computer-operation consumer.

### Gap G2: exact computer execution authority and binding service

This could be implemented as part of G1 but is listed separately because generic
permission must not be mistaken for resource authority.

- **Consumer:** the dedicated computer-execution app service on behalf of the
  admitted original caller.
- **Provider:** the exact selected provider and one host-resolved executable and
  workspace scope; no provider-selected downstream resource.
- **Authority:** host-derived exact equality over the complete operation plan.
  The trusted command accepts explicit selections, resolves them against current
  runtime and policy, and derives the canonical scope. No wildcard in v1, no
  global provider default, no “only provider” fallback, and no executable or
  workspace choice from settings/environment.
- **Lifetime:** a contract-specific grant may remain durable policy until
  revoked, but the admission decision and materialized binding authorize only
  the current attempt. Neither is a bearer token, durable route, retained
  capability handle, profile, or future default.
- **Revocation:** grant revocation, caller/provider deactivation, sidecar or
  artifact drift, workspace/executable identity change, cancellation, or
  terminal state revokes the operation. Revocation after an external effect
  prevents further work but cannot erase the effect.
- **Failure:** unresolved, ambiguous, invalid, unavailable, or changed binding
  produces a bounded non-executing result. No alternate provider or executable
  is silently selected.
- **Provenance:** the canonical binding and authority digests, plus the exact
  identities they commit to, appear in pre-effect and terminal facts and in
  bounded inspection.

### Gap G3: cancellation and live execution control

Provider-local timeout and direct signal cleanup are feasible now, but generic
Core invocation provides no host-owned cancellation callback or terminal
semantics. V1 supports only cancellation of the currently owning synchronous
CLI invocation; a second concurrent cancel command is deferred and would need
its own supervisor/concurrency design.

- **Consumer:** the trusted CLI signal adapter owning the synchronous operation.
  A later dedicated cancellation command or owning run/move service is a new
  consumer and is not implied by v1.
- **Provider:** the exact selected computer provider's operation-scoped live
  process controller, reached only through its narrow host callback; never by a
  caller PID.
- **Authority:** the already admitted exact execution id, original
  ownership/binding, and current authority. The host translates the owning CLI
  interrupt into the callback. Cancellation is not a generic capability payload
  and not a bearer token.
- **Lifetime:** from successful pre-spawn admission until terminal cleanup.
  Cancellation after terminal state is an idempotent `already_terminal` result.
- **Revocation:** terminalization, handler return, or ownership loss invalidates
  the live control handle. Provider/Core death invokes the provider-local
  parent-death/job coupling and tears down the process tree. A cancel request
  revokes new child actions and begins termination.
- **Failure:** bounded v1 states are `unavailable`, `cancel_requested`,
  `cancelled`, `already_terminal`, and `cleanup_failed`. A cancel failure never
  authorizes an unbound kill or retry.
- **Provenance:** host-authored cancel actor/origin, execution/binding digest,
  request and observation times, termination escalation, final cancellation and
  cleanup state. Do not persist PID, process-group id, raw signal tokens, or
  provider exception text.

ADR-034 expressly says generic invocation does not imply cancellation, timeout,
background execution, or concurrency (`ADR-034:97-99`).

### Gap G4: execution-specific durable provenance

- **Consumer:** the user/auditor and, when applicable, an owning job/run/move or
  later artifact/message producer.
- **Provider:** the selected provider returns typed observations; Core validates
  them and authors non-forgeable identities and lifecycle facts.
- **Authority:** a dedicated host-owned metadata sink available only to the G1
  service, not exposed as a generic provider event appender.
- **Lifetime:** exactly one pre-effect intent before spawn and exactly one
  terminal closure after the observed attempt. Append authority ends when the
  operation scope closes.
- **Revocation:** retained sink calls fail. Terminal facts are immutable; later
  cancellation or inspection cannot rewrite them.
- **Failure:** intent append failure prevents spawn. Malformed or over-budget
  provider observations fail terminal validation. Terminal commit uncertainty
  returns `outcome_unknown` and never reinvokes the provider. Generic trace
  failure remains separately visible.
- **Provenance:** execution id; caller/command; exact provider, package, sidecar,
  manifest, and artifact revision; binding/authority digests over non-content
  scope identities; executable fingerprint; filesystem/network/environment/
  secret policy identifiers; stdin/time/output/OS-resource budgets; start/end/
  duration; exit/signal/timeout/cancel/truncation/cleanup/redaction states; and
  optional parent job/run/move relation. No raw request or deterministic digest
  of argv, stdin, environment, paths, outputs, or other low-entropy content is
  durable.

The existing `kernel.capability.invocation.traced` fact is post-effect,
metadata-only, and intentionally not an invocation table, response store, queue,
lease, or retry record (`ADR-034:130-166`). It cannot be promoted by convention
into this stronger proof.

### Gap G5: later bound agent-to-computer role

This gap does not block a standalone first slice, but it blocks agent-engine use.

- **Consumer:** one exact agent-engine provider admitted under a future
  versioned `agent.run` profile, acting for the original caller and current
  run/move.
- **Provider:** one exact separately installed computer-resource provider
  selected by Core; never discovered or imported by the engine.
- **Authority:** conjunctive original-caller and agent-engine authority for the
  same provider, package, executable/resource scope, budget, and binding digest.
  The engine gets only a narrow bound-computer callback, not a generic invoker,
  provider id field, registry, connection resolver, or vault.
- **Lifetime:** a finite callback/attempt budget inside one admitted agent
  operation. Dynamic engine continuation does not enlarge the pre-bound role or
  resource authority set.
- **Revocation:** run cancellation/terminal state, handler return, budget
  exhaustion, grant revocation, provider drift, or cardinality violation revokes
  future calls and cancels an admitted live attempt under G3.
- **Failure:** missing or ambiguous binding fails before engine or computer
  effects. Child failure cannot be converted into successful host provenance;
  no implicit fallback or repair replay.
- **Provenance:** a host-authored relation links exact parent job/run/move and
  role-binding digest to each computer intent and terminal fact. Later use of
  output by a model is a separate context/lineage decision.

ADR-116's current provider context exposes only
`invoke_bound_model_inference(payload)` and explicitly excludes a generic
invoker (`ADR-116:216-230`). Its v1 profile must not be reinterpreted.

### Conditional gap G6: hostile provider-plugin containment

Core loads trusted Python provider code in-process. ADR-016 and ADR-118 explicitly
say this is not a security sandbox. If the product requirement “no ambient
authority” includes containment of a malicious or compromised provider plugin
itself, rather than only preventing ambient cross-plugin/Core authority, an
additional out-of-process provider runtime contract is required.

- **Consumer:** Core's local isolation policy.
- **Provider:** one specifically defined local-provider worker protocol, not a
  universal container/cloud runtime.
- **Authority:** only the selected operation data and explicit OS resources; no
  Core-process filesystem, environment, network, vault, registry, database, or
  services.
- **Lifetime:** preferably one worker per operation, otherwise one verified
  runtime generation with per-operation channels.
- **Revocation:** terminate the worker/process tree and invalidate every IPC
  handle.
- **Failure:** inability to start or verify containment fails before child
  execution.
- **Provenance:** runtime-artifact revision, worker protocol/executable identity,
  operation binding, and terminal worker state.

For the recommended first slice, trusted audited first-party provider Python is
an explicit assumption. The trust root is an out-of-band bundled-release
receipt that pins the reviewed source release and artifact digests; the
`ai.branespace.*` name, ADR-117 package digest, and ADR-118 artifact revision do
not authenticate a publisher. The local operator activates only releases
admitted by that distribution policy. The child process still must be isolated.
If this same-user runtime trust assumption is rejected, G6 becomes a production
blocker alongside G1-G4.

## 8. Threat Model

### Overview

The repository will contain an inert shared contract and a first-party local
provider that can cause code execution on the user's machine. The primary assets
are user files, credentials, network identity, local services, Core's database
and event truth, plugin/runtime integrity, availability, and trustworthy audit
provenance. The principal security objective is that one explicitly authorized
operation causes at most the exact bounded process effect the host admitted.

### Threat Model, Trust Boundaries, And Assumptions

Actors:

- **Trusted local operator/surface:** may request and approve a bounded operation
  but cannot manufacture command origin, provider identity, authority, or host
  provenance.
- **Declarative CLI caller plugin:** fixed, entrypoint-free, and trusted only as
  the exact authority subject. The local operator controls its command request;
  the plugin contributes no runtime code.
- **Future agent engine:** potentially buggy or adversarial at the contract
  boundary. It has no provider discovery, route, process, registry, vault, or
  generic cancellation authority; agent consumption remains deferred.
- **Local provider plugin:** audited first-party code trusted at the Core
  in-process boundary for v1. Its child-process containment claims are not
  trusted without conformance evidence.
- **Selected executable/child process:** untrusted. It may deliberately attempt
  filesystem escape, network access, fork/daemon escape, resource exhaustion,
  secret discovery, output flooding, signal manipulation, and provenance
  confusion.
- **Other source-discovered/installed but unloaded plugins:** inert and
  untrusted as authority claims. Their presence or failure must not change the
  selected plan.
- **Other runtime-loaded Python plugins:** not selection authorities, but they
  share the user's OS process authority and therefore must be admitted as
  same-user trusted code. A malicious loaded plugin can bypass this child
  sandbox and is outside v1 unless G6 is implemented.

Trust boundaries:

1. local surface -> command admission;
2. caller payload -> typed request validation;
3. installed multiplicity -> exact host binding;
4. generic grant -> exact resource authority;
5. source compatibility claim -> runtime sidecar and exact scoped intersection;
6. Core -> trusted in-process provider handler;
7. provider -> untrusted child process and OS sandbox;
8. child stdout/stderr -> bounded transient response;
9. provider observations -> host-validated durable provenance;
10. live execution -> cancellation and terminal cleanup.

Assumptions:

- The OS kernel and chosen isolation primitive enforce their documented local
  boundaries.
- Core and the audited provider process run as the user; v1 does not defend
  against an already-compromised same-user Core/provider process or hostile
  kernel/admin.
- The provider source/release is admitted by an out-of-band bundled-distribution
  trust receipt. Core package/artifact digests provide identity and drift
  detection, not publisher authentication.
- Executables admitted by v1 reside outside the writable workspace and can be
  stably identified under the chosen platform threat model.
- No secrets are intentionally placed in the workspace or request. Workspace
  content is still sensitive and may appear in authorized transient output.
- Unsupported platforms fail closed. “Best effort sandbox” is out of scope.

Security invariants:

- no process before exact command, binding, contract, authority, and intent;
- no provider/executable/workspace/network choice from untrusted payload;
- no implicit shell or inherited host environment;
- no access outside the proved filesystem/network scope;
- one process tree, one attempt, bounded input/time/output, no retry;
- cancellation addresses the host execution id, never a caller PID;
- cleanup completes or success is withheld;
- durable facts contain identities, digests, counts, and states, not content;
- provider and result content cannot forge host provenance.

### Attack Surface, Mitigations, And Attacker Stories

| Attack story | Required control |
| --- | --- |
| Caller supplies `sh -c`, metacharacters, or an `executable=` override | Executable is host-bound; argv is a sequence; no shell/string API; override fields rejected. Explicitly selecting a shell is outside v1. |
| Caller escapes workspace through `..`, absolute paths, or symlinks | Relative closed path grammar, no-follow resolution, stable directory verification, and OS sandbox root enforcement. |
| Child reads `~/.ssh`, browser data, Core DB, environment credentials, or secret vault | Empty environment, ephemeral home/temp, no secret callback, and deny-by-default filesystem mounts. |
| Child reaches metadata endpoints, local services, or the internet | Enforced network-denied isolation; proxy-variable removal alone is insufficient. |
| Child forks, daemonizes, ignores termination, or leaves descendants | Provider owns an isolated process tree/namespace and escalates termination before cleanup. |
| Child floods stdout/stderr or deadlocks pipes | Concurrent drains, per-stream byte ceilings, process-tree termination on overflow. |
| Child consumes CPU, memory, file descriptors, or process slots | Enforced CPU-time, resident-memory, open-file, and process-count ceilings plus monotonic wall deadline and process-tree termination. |
| Another plugin becomes the provider through load order or sole-candidate fallback | Exact host binding; no implicit route; unrelated providers are inert possibilities. |
| Provider retains context or cancellation control | Operation-affine callbacks are revoked on return/raise/terminal state; retained use fails sanitized. |
| Provider or child forges selected provider, executable, or success provenance | Core authors identities and validates observations; intent precedes spawn; terminal commit uses binding/authority digests. |
| Trace failure causes a duplicate run | No retry or reinvocation for provenance repair; `outcome_unknown` is explicit. |
| Output leaks into logs/events | Output is transient response content only; diagnostics and durable facts are fixed and metadata-only. |
| Runtime sidecar is treated as a sandbox/conformance proof | G1 intersects identity with policy/authority, while provider isolation has independent conformance evidence. |

Out of scope attacker stories are a malicious OS kernel/admin, a Core process
already compromised with the user's full authority, and hostile same-user
tampering outside the selected provider's enforceable model. A malicious
runtime-loaded plugin is also out of scope only while the explicit same-user
runtime trust assumption holds; otherwise conditional gap G6 applies.

### Severity Calibration

- **Critical:** an unapproved or incorrectly bound caller can execute a process;
  a child escapes the sandbox to read credentials or mutate arbitrary host
  files; network denial can be bypassed to exfiltrate data; cancellation can kill
  an unrelated process; or secret material enters durable facts.
- **High:** exact provider/executable/workspace authority can be widened; a
  process tree survives timeout/cancel; contract/sidecar drift is ignored; an
  execution effect occurs without pre-effect intent; or cleanup failure is
  reported as success.
- **Medium:** output or argv leaks into local diagnostics without reaching a
  durable/public surface; bounds permit material local denial of service but the
  sandbox holds; terminal provenance is incomplete while the outcome remains
  honestly unknown.
- **Low:** bounded diagnostic inconsistency, unavailable-state confusion, or
  inspection truncation that exposes no content, grants no authority, and cannot
  change execution.

## 9. Acceptance Matrix

`P0` blocks production activation. `P1` blocks the advertised v1 quality bar but
not inert contract work.

| Priority | Boundary | Acceptance evidence | Failure expectation |
| --- | --- | --- | --- |
| P0 | Core pin | Tests run against exact immutable Core pin and record it. | Pin mismatch stops conformance. |
| P0 | No Core modification | Core status stays clean; no ADR number is allocated. | Any Core edit invalidates this Phase 1 boundary. |
| P0 | Contract review | Exact semantic profile, schemas, limits, canonical digests, and differential vectors are reviewed. | Provider remains inactive. |
| P0 | Caller identity | Activated entrypoint-free `ai.branespace.core.computer_cli` carries the exact consumer requirement; CLI composition fixes caller and `local.cli` origin. | Caller/origin override is denied before deep work. |
| P0 | Distribution trust | Out-of-band bundled-release receipt pins reviewed source and artifact identities; tests prove plugin ids/digests alone are not treated as publisher authentication. | Untrusted release is not activated. |
| P0 | Contract intersection | Selected operation proves consumer requirement + provider reference + sidecar + artifact generation + policy + authority. | No spawn. |
| P0 | Explicit binding | Exact provider is required even when it is the only candidate; two-provider tests never select by order. | Missing/ambiguous binding is non-executing. |
| P0 | Exact authority | Host derives scope from explicit selection; caller cannot supply risk, scope, digest, or binding. | Denied/invalid scope creates no intent or process. |
| P0 | Command order | Command denial precedes payload parsing and local deep work; all other admission precedes intent/spawn. | Bounded denial, no mutation. |
| P0 | Executable | No `PATH`; exact reviewed native executable and loader/dependency set outside writable workspace; scripts/shebangs rejected; identities revalidated pre-spawn. | Drift/replacement stops spawn. |
| P0 | Argv/no shell | Sequence API with `shell=False`; no command string; shell executable outside v1. | Metacharacters remain literal argv data. |
| P0 | Working directory | Absolute/parent/symlink/replacement vectors cannot escape bound workspace. | No spawn. |
| P0 | Filesystem | Adversarial child cannot read/write outside declared mounts or persist through temporary paths. Exact byte/file/entry quotas stop writes before overflow. Tests prove authorized workspace mutations may survive every failure and are never rolled back implicitly. | Escape/overflow is denied; existing authorized mutations remain honestly visible. |
| P0 | Environment/secrets | Child sees only fixed clean variables and no host credentials, secret refs, or vault access. | Forbidden injection is rejected. |
| P0 | Network | Child cannot reach loopback, LAN, internet, DNS, host Unix sockets, or platform metadata services; no host socket is exposed through the workspace. | Attempt denied; unsupported backend unavailable. |
| P0 | Stdin | Exact 65,536-byte boundary, EOF behavior, broken pipe, Unicode-scalar and NUL cases. | Over-budget request rejected pre-spawn. |
| P0 | Timeout/process tree | Deadline kills stubborn parent and descendants; no daemon survives; no retry. | `timed_out` only after cleanup observation. |
| P0 | Cancellation | Owning CLI interrupt reaches only the current host execution callback; provider request cannot name a PID or handle; terminal interruption is idempotent. | No unbound signal/kill. |
| P0 | Crash containment | Kill the provider/Core supervisor during fork/exec/output/termination phases; kernel lifetime coupling tears down every descendant without a recovery replay. | No orphan survives; durable state is closed or honestly incomplete. |
| P0 | Descriptors/devices/IPC | Child inherits only deliberate stdio/control FDs and cannot access host devices, PTYs, shared-memory/IPC namespaces, debug/trace APIs, or `ptrace` equivalents. | Forbidden channel is absent or denied. |
| P0 | Output bounds | Concurrent stdout/stderr flood, one-sided flood, invalid UTF-8, exact boundaries, and pipe deadlock tests. | Tree terminates; bounded response; no unbounded allocation. |
| P0 | Cleanup | Success, spawn failure, timeout, cancel, output overflow, provider raise, and crash paths close FDs and remove temp state. | Cleanup failure withholds success. |
| P0 | Intent/terminal facts | Intent is durable before spawn; one validated terminal closure or honest `outcome_unknown`; no reinvocation. | Missing intent prevents effect. |
| P0 | Provenance | Host identities/digests cannot be forged; executable/binding/authority/runtime facts match actual attempt. | Mismatch fails terminal validation. |
| P0 | Redaction | Unique markers in argv/stdin/output/environment/workspace do not occur in DB, events, traces, logs, inspection, or exceptions. | Leak fails gate. |
| P0 | Retention/revocation | Retained provider context/callback/cancel handle fails after return, raise, terminalization, and restart. | Fixed sanitized error. |
| P0 | Platform readiness | One named OS/backend maps every filesystem, network, process, resource, FD, IPC, crash, and cleanup guarantee to a concrete tested primitive; inability to enforce any semantic is unavailable, never fallback. | No unsandboxed degradation. |
| P0 | Agent isolation | Provider package imports no agent engine; engine packages are not searched or inspected; current `agent.run` cannot invoke it. | Architecture test fails build. |
| P0 | Resource exhaustion | Selected OS backend proves the fixed CPU, memory, open-file, process-count, workspace-byte, per-file, and entry-count limits. | `resource_limit` terminal state and cleanup. |
| P1 | Generic trace | One bounded secondary capability trace records outcome without content; trace failure never retries. | Underlying outcome preserved. |
| P1 | Restart inspection | Artifact revision, sidecar, provider readiness, and terminal provenance remain bounded and inspectable after restart. | Fixed unavailable/structural diagnostics. |

## 10. Alternatives Considered

### Use generic capability invocation as production path

Rejected. It accepts generic JSON, permits sole-provider ordinary routing, uses
capability/risk-only grants, does not enforce exact ADR-117/118 intersection,
provides no cancellation, and writes only a post-effect metadata trace. ADR-034
expressly leaves timeout and cancellation undefined.

### Put subprocess code in the agent-engine plugin

Rejected. It directly violates ADR-004 and ADR-116, couples resource authority
to one engine, prevents independent provider binding, and would turn engine
private types/defaults into ambient authority.

### Give an engine a generic capability invoker

Rejected. ADR-004 explicitly forbids it. A future engine receives only finite,
typed, bound role callbacks under a reviewed profile.

### Auto-select the bundled/default local provider

Rejected. “Default” may mean bundled, recommended, or explicitly chosen by UX;
it cannot mean globally selected. Even one available provider remains unbound
for this authoritative operation.

### Start with an unsandboxed process but label its scope

Rejected for production. A declared restriction is not enforcement. A separate
future `full_host_user` contract could honestly request broad authority and
would require a stronger risk/approval decision; it is outside this slice.

### Add Docker/cloud/resource-allocation fields now

Rejected. They solve different provider contracts and would freeze a universal
abstraction without a concrete second consumer.

### Persist executions in a provider-private database

Rejected. It would hide lifecycle and provenance from Core. The provider may
use ephemeral implementation state only; shared execution facts are
kernel-mediated.

## 11. Delivery Sequence And Activation Gate

Phase 2 may proceed without production authority:

1. Select exactly one OS/isolation backend and implement a test-only runner
   spike with no manifest contribution. Map every P0 filesystem, network,
   process, IPC, crash, quota, and cleanup claim to a concrete primitive.
2. Run adversarial backend tests and revise or reject the provisional semantics
   and limits. Phase 1 has not proved any OS backend production-capable.
3. Only after backend feasibility is demonstrated, author the inert steward
   manifest and exact ADR-117 package.
4. Independently reproduce semantic/schema/package digests and contract vectors.
5. Prototype command/provider/public validation and provider observations without Core
   writes or agent imports.
6. Submit G1-G4 as one bounded contract-boundary review. The review decides
   whether existing ADRs can be narrowly amended or whether a new architecture
   decision passes Core's admission gate; this repository does not allocate it.
7. Only after the reviewed Core operation membrane exists, run cross-repository
   lifecycle, restart, adversarial, revocation, and provenance conformance.

Production activation requires all of the following:

```text
exact contract package reviewed
AND named OS/backend production proof passes
AND bundled-release trust receipt is verified
AND provider-local isolation proof passes
AND G1 exact operation membrane exists
AND G2 exact binding/authority exists
AND G3 cancellation exists
AND G4 durable provenance exists
AND every P0 acceptance row passes against a release pin
AND no global/default selection is introduced
AND same-user runtime trust is explicitly accepted or G6 is implemented
```

Agent-engine consumption additionally requires G5 under a new future
`agent.run` profile. It is not part of the standalone activation gate and must
not delay keeping the provider independent.

## 12. Final Go/No-Go Recommendation

**Recommendation: conditional GO for design-to-conformance work; explicit
NO-GO for production activation at Core
`ec13156926164922ad0b42b2cdce408e085ce6c8`.**

The plugin boundary is architecturally feasible and the provider-specific
implementation is appropriately plugin-local. No OS/backend feasibility proof
was performed in Phase 1, so the proposed workspace-isolated profile remains a
candidate, not a demonstrated production implementation. Core already supplies
most inert lifecycle and identity machinery. The remaining gaps are not
incidental helpers: they are the authority, revocation, and provenance membrane
for arbitrary local process effects. Activating through the generic capability
path would fall below this design's production risk bar by relying on a coarse
grant and a post-effect trace.

Do not add `provides: computer.argv.execute` to a production-enabled release,
do not register a production handler, and do not expose the capability to an
agent engine until the contract boundary and all P0 evidence have been reviewed.
