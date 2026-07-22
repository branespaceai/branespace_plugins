# Revised Local Computer-Resource Design And Phase 2 Backend Selection

Date: 2026-07-13
Amended: 2026-07-14 for Core repin and supersession clarification
Status: design checkpoint; selected backend unavailable; runner spike blocked
Core evidence pin: `ec13156926164922ad0b42b2cdce408e085ce6c8`
ADR-117 package status: **not authored or frozen**
Production capability status: **absent and inactive**

> Historical backend evidence record. Core ADR-122 at the exact revision in
> `CORE_PIN` is now the sole current architecture authority. The
> systemd-scope rejection remains controlling only for that exact historical
> Debian isolated candidate. Its candidate synchronous CLI surface and
> agent/artifact sequencing are superseded by the current transition sections in
> [`LOCAL_EXECUTION_CONTRACT_DECISION.md`](LOCAL_EXECUTION_CONTRACT_DECISION.md)
> and
> [`NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md`](NEXT_DESIGN_ONLY_CONFORMANCE_PLAN.md).
> Acceptance of Core's current bounded model-only ADR-116 operation, initiated
> through direct CLI or typed HTTP, is not gated by this backend.
> The governing records make direct CLI and typed HTTP coequal through one
> service, make transport authentication distinct from consent/authority,
> require exact execution intent/terminal anchors with Run/Move only for genuine
> agent ancestry, keep supervised standalone materialization eligible, and gate
> captured streams separately from generated workspace-file snapshots. Those
> historical artifact and isolation gates do not govern the ADR-122 macOS
> provider-private mechanics stage. This read-only workspace candidate remains
> rejected and supplies no current macOS conformance evidence.

## 1. Decision At This Checkpoint

Exactly one provider-local isolation-backend candidate was selected and
evaluated:

```text
target OS:  fully updated Debian GNU/Linux 13 (trixie), amd64
backend:    rootless Bubblewrap + provider static preflight verifier,
            launcher, and trampoline + transient systemd user scope /
            unified cgroup v2
payload:    one explicitly selected static x86-64 ELF process tree
workspace:  one explicit absolute path, mounted live and read-only
cwd:        the workspace root; no separate cwd selection
network:    denied
writes:     no ordinary writable filesystem and no scratch filesystem
surface:    synchronous owning local CLI only
result:     bounded transient execution observations only
```

This is one composite backend owned by the local provider. Bubblewrap,
systemd, Landlock, seccomp, and the trampoline are not proposed as shared Core
subsystems or as a universal compute abstraction. No E2B, Modal, Docker,
Azure, remote-execution, or cross-provider backend interface is introduced.

The backend begins in state `unavailable`. Selecting it does not assert that it
works. Any missing primitive or failed adversarial test leaves it unavailable;
there is no unsandboxed or reduced-isolation fallback.

This evaluation found a known P0 failure before runner implementation.
systemd v257's `PIDFDs=ah` transports pidfds to the manager, but
`unit_attach_pids_to_cgroup()` verifies each `PidRef` and then performs cgroup
attachment with its numeric PID; the source explicitly calls that operation
racy because cgroups do not accept pidfds. The bounded launcher must be able to
exit on its timer, parent death, or failure. If it exits between systemd's
verification and numeric `cg_attach`, PID reuse can move an unrelated same-uid
process into the scope. Later membership readback detects collateral movement
only after the effect and cannot make it safe. See the exact
[systemd v257.13 source](https://github.com/systemd/systemd/blob/v257.13/src/core/cgroup.c#L3043-L3053).

The selected composition contains no primitive that prevents reuse across that
manager-internal window. It is therefore **unavailable now**, not merely
unproven. A runner must not call the racy scope-attachment path.

The checkpoint decision is:

- **GO** for this fail-closed design/evidence checkpoint only.
- **NO-GO** for implementing the provider-local runner spike on this selected
  backend. A replacement attachment primitive would be a new backend-design
  decision and must be reviewed before code.
- **NO-GO** for production activation, a provider handler, a plugin manifest
  that provides the capability, or any generic capability invocation path.
- **NO-GO** for authoring or freezing the ADR-117 contract package, schemas,
  semantic-profile digest, or compatibility reference before backend evidence.
- **NO-GO** for agent-engine use or durable generated-file outputs.

This first contract is an **execution-only primitive**. It returns only a
bounded transient result. It does not expose an agent role, materialize files as
Core artifacts, return artifact ids or file manifests, attest workspace
contents, establish durable generated-file provenance, or make a local path
shared truth. Agent use remains blocked on a separately bound agent role.
Generated-file use remains blocked on a separately reviewed artifact
materialization and provenance contract.

No runner is implemented or authorized at this checkpoint.

## 2. Authority And Evidence

Core is used only as read-only evidence at the pinned commit. Its checkout was
clean and `HEAD` matched the pin when this revision was prepared. This plugin
repository must not modify Core or allocate an ADR.

The evidence pass covered Core's `AGENTS.md`,
`BRANESPACE_PROJECT_BLUEPRINT.md`, ADR register, and governing ADRs at the pin.
The governing architecture remains the accepted Core ADR set, especially:

- ADR-004: plugin communication is kernel-mediated;
- ADR-008: installed/enabled/disabled are durable administrative states;
- ADR-012: current activation is a derived durable phase outcome for one exact
  release/manifest identity;
- ADR-016: validated provider/handler contributions are process-local runtime
  facts;
- ADR-023: command admission is explicit;
- ADR-064: contract vocabulary is inert and creates no provider, route,
  selection, or authority;
- ADR-074: provider connection/secret access is operation-scoped (unused here);
- ADR-097: multiplicity requires explicit binding;
- ADR-116: agent runs and computer resources are distinct roles;
- ADR-117: contract packages are inert exact semantic identity; and
- ADR-118: activated runtime artifacts and provider sidecars identify staged
  provider code but are not an OS sandbox or conformance proof.

All capability names, policy ids, JSON shapes, and numeric limits in this file
are working design candidates. They are not an ADR-117 package and must change
if the spike disproves them.

## 3. Candidate First Slice

The working capability name remains `computer.argv.execute`, but no manifest or
contract package is created yet. Candidate semantics are deliberately smaller
than the Phase 1 sketch:

1. The owning local CLI explicitly selects one provider tuple
   `(provider_plugin_id, provider_id)`, one absolute executable path, and one
   absolute workspace path. Core verifies the current tuple; neither field is
   a default or global selection.
2. The workspace path is also the working directory. There is no independent
   cwd field or default.
3. The provider executes one argv vector with no implicit shell and no `PATH`
   lookup.
4. The selected executable must be a static x86-64 ELF. Scripts, shebangs,
   foreign ABIs, `PT_INTERP`, and startup dynamic dependencies are unsupported.
   Its source must itself be effectively executable on an executable mount and
   have no set-id bits or file capabilities.
5. The provider snapshots the selected executable into a sealed executable
   memfd, binds it read-only at one fixed internal path, and executes only that
   path. Failure to prove this sealed-object launch has no temporary-file or
   raw-memfd-exec fallback.
6. The selected ext4 workspace is mounted live and read-only. It is not a
   snapshot, and concurrent host changes are not content-attested.
7. No writable workspace, `/tmp`, home, device filesystem, shared-memory
   filesystem, or other ordinary writable mount is visible.
8. The payload may fork or create threads within the cgroup task limit, but it
   cannot create/join namespaces or replace its process image with a different
   filesystem object. Interpretation/JIT is not transitive code provenance.
9. Network and independent host kernel IPC are denied. Mutation of the
   explicitly live workspace is an accepted host-to-payload input channel, and
   cooperating same-user processes are outside the containment claim.
10. Stdin, total active operation time, stdout, stderr, and one-provider
    concurrency are bounded.
11. No automatic retry occurs after any preparation or payload effect.

The payload environment is exactly `LANG=C`, `LC_ALL=C`,
`HOME=/nonexistent`, `TMPDIR=/nonexistent`, and `PWD=/workspace`; `PATH` and
every inherited/provider variable are absent. V1 accepts no secret reference or
declared secret-bearing field; callers must not use argv, stdin, or the
workspace as a secret transport. The provider cannot infer whether arbitrary
bytes are sensitive, so it redacts all of those fields from durable telemetry.

The candidate limits below are spike inputs, not frozen contract values:

| Boundary | Candidate value and honest semantic |
| --- | --- |
| Executable source bytes | 64 MiB maximum before sealed snapshot |
| Arg count | 128 including payload `argv[0]` |
| One argument | 8,192 UTF-8 bytes |
| Aggregate argv | 65,536 UTF-8 bytes |
| Stdin | 65,536 bytes; larger input rejected before spawn |
| Active-time deadline | 30 s on `CLOCK_MONOTONIC`; host suspend extends it |
| Policy termination | Immediate all-scope `SIGKILL`; no graceful-delivery claim |
| Provider concurrency | one active operation; concurrent request rejected |
| Trusted provider allocation | one 64-MiB memfd; one preflight process with 1-MiB/256-entry mountinfo input, 1-MiB/32-inode private tmpfs, and 4-KiB report; 2-MiB raw payload output; 3-MiB encoded envelope; separately bounded control/config/copy buffers and incremental scan state; outside payload cgroup; no exact RSS claim |
| CPU | `cpu.max` bandwidth equal to at most one CPU; no cumulative CPU-seconds promise |
| Memory | cgroup `memory.max` 512 MiB; documented transient overshoot is not denied |
| Swap | cgroup `memory.swap.max=0` |
| Tasks | cgroup `pids.max=64`; excess creation receives kernel refusal |
| File descriptors | `RLIMIT_NOFILE=64` per payload process, not an aggregate tree quota |
| Ordinary filesystem writes | zero; denied by mount and Landlock policy |
| stdout | 1 MiB retained; first excess initiates tree termination |
| stderr | 1 MiB retained; first excess initiates tree termination |
| Encoded host response | 3 MiB total including base64 and metadata |

Output limits are measured on raw bytes before encoding. The candidate provider
result represents retained stdout/stderr as base64 with exact raw-byte counts;
it does not guess a text encoding. Base64 expansion and the rest of the result
must fit the 3-MiB encoded host response envelope.

The candidate result's bounded shell-encoded `sandbox_status_code` is nullable.
It is present only when the provider receives and validates Bubblewrap's final
monitor-authored JSON status on a normal monitor-controlled terminal path. An
all-scope timeout/cancel/overflow/OOM kill also kills that monitor, so status is
normally absent and must never be synthesized as 137. A separately observed
policy cause remains attributable. Missing/malformed final status without such
an independently observed cause is a typed sandbox failure (and may become
Core-authored `outcome_unknown` if terminal commit/readback is uncertain), not
a guessed payload result. When status is present, it still cannot distinguish
ordinary exit 137 from spontaneous `SIGKILL`.

Quota outcomes are not falsely unified. `pids.max` may return `EAGAIN`,
`RLIMIT_NOFILE` may return `EMFILE`, `cpu.max` throttles, read-only filesystems
return `EROFS` or `EACCES`, memory OOM-group policy kills the group, and the
active-time/output/cancel policies explicitly terminate it. A generic statement that
every limit crossing kills the tree is out of scope.

These remain the smallest recommended contract semantics. The backend pass did
not establish a production-worthy implementation for them: safe process-tree
attachment fails before payload release, so v1 has no available local provider
yet.

## 4. Corrected Core And Provider Ownership

### 4.1 Core owns exact selection, policy, and operation truth

Core must bind:

- the exact caller and owning command origin;
- the explicitly selected provider and provider plugin;
- the exact capability contract/package reference once one is later reviewed;
- the activated manifest, runtime-artifact revision, and provider sidecar;
- the complete scoped authority JSON and current policy;
- the current operation id and one-operation lifetime;
- the pre-effect intent and, when the host remains able to commit it, at most
  one terminal provenance fact; and
- the owning-surface cancellation edge.

For local resources, Core binds the exact executable and workspace **path
strings** and policy. Core may enforce a bounded closed lexical grammar:
UTF-8 already in NFC (validated, never rewritten), NUL-free, absolute, no empty
component, no `.` or `..` component, no root path or trailing separator, at
most 4,095 UTF-8 bytes total, and at most 255 UTF-8 bytes per component. That
validation is not filesystem resolution.

Core must not call `realpath`, walk path components, follow or reject symlinks
using OS metadata, `stat` or open the target objects, inspect mounts, inspect an
ELF, resolve a loader, discover dependencies, create namespaces, prepare a
sandbox, spawn the payload, or claim that a provider-specific filesystem fact
has been independently verified.

### 4.2 The selected local provider owns every OS fact and effect

Only the selected provider owns:

- Linux path resolution and no-follow component walking;
- workspace and executable filesystem-type/mount checks;
- object opening, FD pinning, metadata capture, and pre-spawn revalidation;
- bounded executable copying, memfd sealing, ELF inspection, and rejection of
  dynamic dependencies;
- cgroup, namespace, mount, Landlock, seccomp, rlimit, environment, and FD
  setup;
- stdin delivery, spawn, concurrent output drain, timeout observation, and
  payload termination;
- descendant cleanup, namespace teardown, scope collection, and residue checks;
  and
- bounded provider-authored OS observations and redacted diagnostics.

The provider performs filesystem work only after the Core membrane has admitted
the operation. Immediately before releasing the payload, it revalidates the
path-to-source observations, sealed executable, final sandbox report, and
cgroup properties. A mismatch is a typed pre-spawn failure and creates no
untrusted payload.

Core may validate the closed shape, bounds, and attribution of provider
observations. It does not independently attest that their filesystem content is
true. Provider source review plus backend conformance evidence supports those
claims.

### 4.3 No retained host context or ambient plugin authority

The local provider imports no agent-engine or other plugin module and queries
no plugin registry. It has no agent-engine lifecycle or callback dependency.
The provider receives immutable operation data and one operation-affine
cancellation signal. It receives no generic capability invoker, provider
registry, plugin discovery interface, service locator, raw store, database
connection, vault, event appender, agent callback, or ability to select a new
provider/resource. Retained use after terminalization fails with a fixed
sanitized error.

The provider's use of Linux syscalls and the current user's systemd manager is
provider-local backend behavior. No OS bus, cgroup handle, mount FD, or child
control FD reaches another plugin or the untrusted payload.

## 5. Durable V1 Resource Identity: Explicit Paths

V1 deliberately chooses path-based authority. It does not create a resource
registration mechanism.

Core already has a scoped-permission substrate that stores the complete
canonical authority-scope JSON alongside its schema id and digest
(`branespace/data_layer/sqlite/migrations/0007_scoped_permission_grants.sql` and
`branespace/data_layer/sqlite/permissions/scoped_store.py` at the Core pin).
The computer operation must use that complete JSON, not replace it with opaque
resource ids.

The candidate scope is conceptually:

```json
{
  "schema_version": 1,
  "provider_plugin_id": "ai.branespace.provider.computer.local",
  "provider_id": "ai.branespace.provider.computer.local.argv",
  "capability": "computer.argv.execute",
  "contract_requirement": {
    "steward_plugin_id": "<later-reviewed exact steward plugin id>",
    "contract_id": "<later-reviewed exact contract id>",
    "contract_digest": "<later-reviewed sha256 digest>"
  },
  "provider_host_context_policy": {
    "container_or_nested_user_namespace": "forbidden",
    "user_pid_network_mount_cgroup_namespaces": "same_as_host_pid1",
    "uid_gid_maps": "full_initial_range",
    "namespace_identity": "qualified_dev_inode_receipt_and_per_operation_recheck"
  },
  "executable_path": "/exact/lexically-normalized/absolute/file",
  "workspace_path": "/exact/lexically-normalized/absolute/directory",
  "path_policy": {
    "encoding": "utf8",
    "unicode_normalization": "NFC_required_no_rewrite",
    "nul_bytes": "forbidden",
    "absolute": true,
    "empty_dot_dotdot_components": "forbidden",
    "trailing_separator": "forbidden",
    "root_path": "forbidden",
    "path_max_utf8_bytes": 4095,
    "component_max_utf8_bytes": 255
  },
  "filesystem_policy": {
    "filesystem_type": "ext4",
    "source_idmapped_mounts": "forbidden",
    "host_mount_namespace_max_entries": 256,
    "host_mountinfo_max_bytes": 1048576,
    "preflight_private_tmpfs_max_bytes": 1048576,
    "preflight_private_tmpfs_max_inodes": 32,
    "workspace": "live_read_only",
    "working_directory": "workspace_root",
    "ordinary_writes": "deny_all",
    "scratch": "none",
    "workspace_mount_propagation": "private_recursive",
    "workspace_mount_attributes": ["ro", "nodev", "nosuid", "noexec"],
    "workspace_root_owner": "invoking_user",
    "workspace_root_group_other_or_nonowner_acl_write": "forbidden",
    "workspace_tree_owner": "root_or_invoking_user",
    "workspace_tree_group_other_or_nonowner_acl_write": "forbidden",
    "workspace_special_files_forbidden_at_release": ["fifo", "socket", "character", "block"],
    "workspace_entry_scan_max": 65536,
    "workspace_depth_max": 64
  },
  "argv_policy": {
    "direct_exec": true,
    "implicit_shell": false,
    "path_lookup": false,
    "nul_bytes": "forbidden",
    "minimum_count": 1,
    "argv0": "nonempty_utf8",
    "max_count_including_argv0": 128,
    "one_argument_max_utf8_bytes": 8192,
    "aggregate_max_utf8_bytes": 65536
  },
  "executable_policy": {
    "source_max_bytes": 67108864,
    "source_owner": "root_or_invoking_user",
    "source_group_other_or_nonowner_acl_write": "forbidden",
    "source_effective_execute": true,
    "source_mount": "executable_local_ext4",
    "source_setid_bits": "forbidden",
    "source_file_capabilities": "forbidden",
    "format": "static_elf64_x86_64",
    "shebang": "forbidden",
    "pt_interp": "forbidden",
    "dt_needed": "forbidden",
    "snapshot": "sealed_executable_memfd",
    "required_seals": [
      "exec",
      "future_write",
      "write",
      "grow",
      "shrink",
      "seal"
    ],
    "sandbox_launch": "execve_fixed_read_only_bind_path"
  },
  "environment_policy": {
    "inherit": false,
    "variables": {
      "LANG": "C",
      "LC_ALL": "C",
      "HOME": "/nonexistent",
      "TMPDIR": "/nonexistent",
      "PWD": "/workspace"
    }
  },
  "secrets_policy": {
    "accepted": false,
    "unsupported_secret_transports": ["argv", "stdin", "workspace"]
  },
  "network_policy": {
    "mode": "deny_all",
    "socket_creation": "deny"
  },
  "uts_policy": {
    "hostname": "branespace-sandbox"
  },
  "process_policy": {
    "pid_namespace": "new",
    "tree_ownership": "one_verified_atomic_cgroup_required",
    "scope_attachment": "atomic_identity_to_cgroup_with_no_pid_reuse_window_required",
    "command_identity": "trampoline_self_pidfd_via_scm_rights_on_private_seqpacket",
    "bubblewrap_json_child_pid_role": "sandbox_pid1_reaper_only",
    "command_release": "pidfd_send_signal_to_verified_stopped_trampoline",
    "host_same_uid_cgroup_migration_collusion": "outside_boundary_must_not_be_claimed",
    "namespace_creation_or_join": "deny",
    "process_image_replacement": "selected_fixed_bound_object_only"
  },
  "ipc_device_policy": {
    "host_ipc": "deny",
    "procfs": "none",
    "sysfs": "none",
    "shared_memory_filesystems": "none",
    "devices": "none",
    "pty": "none"
  },
  "resource_policy": {
    "memory_max_bytes": 536870912,
    "swap_max_bytes": 0,
    "tasks_max": 64,
    "cpu_quota_percent_of_one_cpu": 100,
    "nofile_per_process": 64
  },
  "io_policy": {
    "stdin_max_bytes": 65536,
    "stdout_max_bytes": 1048576,
    "stderr_max_bytes": 1048576,
    "sandbox_control_max_bytes": 65536,
    "sandbox_diagnostic_max_bytes": 65536,
    "sandbox_status_max_bytes": 16384,
    "payload_stream_origin": "reserved_fds_3_4_tcb_must_not_write_before_final_exec",
    "encoded_host_response_max_bytes": 3145728
  },
  "timeout_policy": {
    "starts": "provider_handler_entry",
    "active_monotonic_milliseconds": 30000,
    "pre_scope_release_barrier_max_milliseconds": 5000,
    "scope_attach_allowance_milliseconds": 5000,
    "scope_runtime_backstop": "immutable_at_start_remaining_budget_minus_attach_allowance",
    "scope_runtime_randomized_extra_milliseconds": 0,
    "scope_runtime_update": "forbidden",
    "minimum_budget_at_release_milliseconds": 1000,
    "termination": "immediate_all_scope_sigkill"
  },
  "cancellation_policy": {
    "source": "owning_cli_interrupt_only",
    "termination": "immediate_all_scope_sigkill",
    "grant_revocation_is_cancellation": false
  },
  "retry_policy": {
    "automatic_retry_after_preparation_or_effect": false
  },
  "concurrency_policy": {
    "max_active_operations_for_provider": 1,
    "admission": "fixed_per_uid_abstract_unix_bind_guard_before_input_sized_allocation"
  },
  "provider_overhead_policy": {
    "executable_memfd_max_bytes": 67108864,
    "preflight_processes_max": 1,
    "preflight_report_max_bytes": 4096,
    "retained_output_max_bytes": 2097152,
    "encoded_response_max_bytes": 3145728,
    "aggregate_rss_claim": "none",
    "workspace_scan_state": "incremental_bounded",
    "payload_cgroup_covers_provider_overhead": false
  },
  "core_dump_policy": {
    "provider_process_hard_rlimit_core": 0,
    "payload_hard_rlimit_core": 0,
    "host_core_pattern": "non_piped"
  },
  "redaction_provenance_policy": {
    "durable_authority": "complete_paths_and_policy",
    "durable_sensitive_values": "forbidden",
    "argv_os_visibility": "ephemeral_payload_process_only",
    "provider_observations": "bounded_typed_attributed",
    "raw_provider_exceptions": "forbidden",
    "intent": "core_authored_before_provider_os_work",
    "terminal_fact": "at_most_one_core_authored",
    "crash_prefix": "intent_only_allowed_never_success"
  },
  "cleanup_policy": {
    "require_output_eof": true,
    "require_empty_cgroup": true,
    "require_scope_collection": true,
    "unit_reference": "operation_private_dbus_ref_after_exact_ownership_before_release",
    "unit_reference_crash_revocation": "dbus_disconnect_auto_unref",
    "stopped_provider_residue": "bounded_trusted_provider_state_plus_unit_kill_and_emptiness_pending",
    "final_order": "empty_cgroup_readback_then_unref_then_unit_removed_and_absence_then_unsubscribe_and_close_bus",
    "manager_subscription_before_start": true,
    "preopened_provider_only_cgroup_readback_fds": true,
    "stopped_provider_before_child_cleanup": "not_claimed_no_payload_exists",
    "host_provider_created_paths": "none_private_helper_tmpfs_only"
  }
}
```

This is complete for candidate v1 grant-variable resource identity and policy:
there are no unlisted caller-selectable filesystem, process, IPC/device,
timeout, retry, cleanup, redaction, or provenance modes. Byte-level trampoline,
filter, D-Bus, and backend construction details remain fixed semantics of the
later exact contract digest rather than caller choices. Security-relevant fixed
values are repeated above so a stored grant stays inspectable; the contract
must reject any disagreement rather than choose one source silently.

The selected systemd-scope candidate cannot satisfy the stated atomic
`process_policy.scope_attachment` requirement. This template therefore remains
non-authoritative design input and cannot be used to create a grant.

The angle-bracket strings deliberately mark values that do not exist yet. This
is a non-authoritative structural template, not grant data, and **must not be
persisted**. The generic scoped-grant substrate at the pin does not understand
computer fields and would not protect against persisting placeholder strings;
M1's missing schema-specific command validation is the required guard. The
provider-local spike creates no Core grant. A later boundary review and
ADR-117 package freeze must supply the exact contract tuple first.

The non-frozen working schema id is
`computer.argv.execute.authority_scope.v1`. It is a candidate name only, not a
schema or package allocation. Grant/revoke/invoke would fix this value in
trusted command composition; neither the CLI payload nor provider supplies it.

The exact executable and workspace strings and complete policy JSON are the
durable v1 resource identity. Provider plugin id, provider id, capability, and
the later-reviewed exact contract tuple prevent the authority from silently
transferring to a different plugin/provider identity or semantic contract. The
durable grant does not bind a process-local generation; each invocation's
immutable operation snapshot separately binds the current activated manifest,
runtime-artifact revision, and handler-ready generation. The operation requires
exact scope equality with an active grant. There is no executable id, workspace
id, alias, hidden mapping, keyed hash, provider-private registry, global
provider default, or sole-candidate fallback.

Core's existing `authority_scope_digest` is mandatory and is computed and
validated alongside the stored scope. It is an integrity/index value and never
substitutes for inspectable scope JSON or exact JSON equality. The provider may
report an explicitly named unkeyed SHA-256 of the sealed per-operation
executable snapshot as an OS observation; that value is not the grant identity
and creates no lookup mapping.

Path authority is intentionally **path-slot authority at provider resolution**.
For each attempt the provider resolves and opens the object then found at the
selected path; those pinned FDs define the executable snapshot and workspace
object actually used. The final pre-release re-open is a sampled drift check,
not an impossible claim that the host pathname remains atomically equal through
the release instruction. A same-user host writer can rename/replace the path
after the sample without changing the pinned object. The executable bytes are
sealed. The workspace remains a live read-only view of the pinned directory, so
an authorized host writer can change entries/content while the payload runs.
That live mutation is an explicit host-to-payload input channel. A cooperating
same-user process could even add a FIFO after the provider's special-file scan;
v1 does not claim isolation from such a process or call the workspace an IPC-
free channel. The hostile payload alone cannot create that entry. Neither Core
nor provider claims an atomic path lock, workspace snapshot, content
provenance, or same-user collusion boundary.

Revocation prevents later admission but does not erase the complete historical
grant scope or immutable execution provenance. Exact authorized paths therefore
appear in scoped authority/provenance storage and authorized inspection. Argv,
stdin, stdout, stderr, environment values, and workspace file contents do not.
The selected argv is necessarily visible as the untrusted payload's ephemeral
OS process argv while it runs; v1 promises no same-user argv secrecy and forbids
using argv for secrets. It must not be copied into the launcher argv, systemd
unit description, generic logs, or durable facts.

## 6. Five Distinct Boundary Shapes

Conflating these shapes caused the Phase 1 ownership contradiction. They remain
separate:

1. **Owning CLI request.** May name the explicit provider-plugin/provider tuple,
   executable path, workspace path, argv, and bounded stdin. Caller identity
   and `local.cli` origin are trusted composition, not user fields.
2. **Core operation binding.** Contains the exact caller/provider/contract/
   runtime identities and the complete scope snapshot. Path strings are bound,
   not filesystem-verified.
3. **Provider request/context.** Contains argv/stdin plus bound immutable path
   and policy data and a narrow cancellation signal. It contains no selectable
   provider/resource fields or generic host context.
4. **Provider result.** Contains bounded shell-encoded sandbox status, only
   provider-observed policy causes, timing/output/cleanup, and attributed OS
   observations. It does not invent spontaneous signal-vs-exit certainty and
   cannot author Core identities or `outcome_unknown`.
5. **Host public response.** Combines validated bounded provider observations
   with host-authored operation identities and terminal state. Only Core may
   report commit/readback uncertainty as `outcome_unknown`, and it never retries
   the effect automatically.

The execution-only response contains no artifact id, file manifest, durable
content digest for generated files, agent callback, or automatic
result-to-artifact conversion.

## 7. One Missing Operation Membrane, Not Six Subsystems

### M1: computer-execution operation membrane

The production blocker combines the former G1, G2, and G4. The former G3 is
only its owning-surface cancellation edge.

- **Consumer:** the exact current activated, entrypoint-free candidate caller
  plugin `ai.branespace.core.computer_cli`, whose manifest carries the exact
  later-reviewed consumer contract requirement. Trusted CLI composition fixes
  that caller and `local.cli` origin for three dedicated candidate commands:
  `kernel.computer_executions.invoke`,
  `kernel.computer_executions.authority.grant`, and
  `kernel.computer_executions.authority.revoke`; none accepts caller/origin from
  argv or provider data.
- **Provider:** M1 invokes exactly one explicitly selected conforming provider,
  active and handler-ready in the current process. The Phase 2 candidate
  instance is `ai.branespace.provider.computer.local.argv` in
  `ai.branespace.provider.computer.local`; it is not globally selected, and
  other providers may coexist. M1 requires ADR-118's whole intersection:
  trusted exact source package, consumer requirement, provider source
  compatibility reference, exact sidecar, current activated manifest identity
  and runtime generation, policy, and authority. Missing selection, ambiguity,
  or sole availability never selects a provider. Grant/revoke invokes no
  provider.
- **Authority:** grant derives the closed complete scope and mandatory digest
  from the explicit provider-plugin/provider tuple and path selections plus
  Core-derived/verified capability, `high` risk class, contract tuple, fixed
  schema id, and policy. The authoritative provider plugin is re-derived from
  the current descriptor and must equal the selector. Grant requires the
  current full intersection, accepts neither raw scope JSON nor a caller-
  supplied schema/digest, and performs lexical path validation only. Revoke
  remains possible when a provider is disabled, replaced, or unavailable: the
  admitted fixed-caller command takes the inspectable stored provider plugin,
  provider, contract tuple, and path selection, reconstructs the fixed-schema
  full JSON, and requires exactly one stored record. It uses that record's
  Core-authored risk and digest without current handler/runtime availability,
  an opaque resource id, or a hidden provider-id mapping. Ambiguity fails and
  directs the operator to bounded grant inspection. Both facets use the
  existing scoped-grant service/events.
  Invocation requires the existing composite key `(caller_plugin_id,
  capability_name, risk_class, authority_scope_schema_id,
  authority_scope_digest)`, verifies its stored complete JSON exactly, and
  creates an immutable operation snapshot binding current runtime. A provider
  risk change makes an old grant nonmatching. Only the provider resolves or
  verifies OS objects.
- **Lifetime:** a scoped grant is durable policy until explicit revocation; it
  is not a route, bearer token, default, or resource registry. Each admitted
  invocation snapshot authorizes one synchronous command and at most one
  released payload process-tree attempt. Preparation may fail before release.
  No background lease, session, retained control plane, or automatic retry
  exists.
- **Revocation:** grant revocation blocks later admission but does not erase
  historical scope and is not an in-flight cancel API. Before handler call,
  caller/grant/provider/contract/sidecar/runtime drift fails admission. During
  an admitted attempt, only the owning CLI signal may request cancellation.
  Provider path/resource drift before release aborts. Terminalization revokes
  every callback and control handle.
- **Failure:** trusted command/origin denial, exact-intersection or grant
  mismatch, provider unavailability, or failure to durably commit intent causes
  no provider OS work and no payload. After handler call, preparation, spawn,
  timeout, output, cancel, OOM, nonzero-exit, and cleanup outcomes are bounded
  and typed without alternate selection or retry. If Core remains live but
  terminal commit/readback is uncertain, it may return `outcome_unknown`. A
  provider/Core process or host crash may leave only the durable intent and no
  CLI response or terminal fact; restart must never replay that intent.
  Administrative outcomes are atomic: granting an already-active exact record
  is idempotent with no duplicate event; regranting its revoked record requires
  the current full intersection and atomically reactivates it with one grant
  event; revoking a missing or already-revoked record is a typed no-mutation
  result; ambiguous stored selection fails before mutation. Any row/event
  persistence error rolls back both. Grant/revoke never calls a handler or
  performs provider OS work.
- **Provenance:** grant/revoke use the existing scoped permission records/events
  with Core-derived risk class, complete JSON, and mandatory digest. Invocation
  commits a pre-effect intent and, if the host survives to do so, at most one
  terminal fact, with the complete authority scope; exact caller, command
  origin, risk, provider/package/sidecar/current-manifest/runtime/operation/
  cancellation identity; attributed provider observations; and outcome. An
  intent-only crash prefix is not clean success. Argv/stdin/output/environment/
  file contents and raw provider exception text are excluded.

The invocation order is fixed: trusted command/origin admission; exact caller,
provider, contract, runtime, policy, and full grant-scope snapshot; durable
pre-effect intent commit; exact handler call; provider-local prepare,
revalidate, and one-shot release; then host terminal commit/readback. No
provider path lookup or other OS preparation occurs before intent. Grant and
revoke derive or identify the exact scope, use the existing scoped-grant
service, and stop without handler invocation.

M1 is a single computer-execution operation boundary. Its scoped authority,
binding, contract intersection, intent/terminal provenance, and cancellation
edge must be reviewed together. This document does not propose reusable
binding, provenance, cancellation, filesystem, or execution subsystems.

#### Owning-surface cancellation signal

V1 cancellation is only the interrupt signal of the synchronous CLI surface
that owns the current invocation. M1 exposes one operation-affine signal to the
selected provider. Payload-stdin EOF is normal input completion and never
cancels the operation. There is no cancellation service, live-execution
registry, PID API, bearer handle, background lease, or second cancel command.

### Deferred G5 boundary: agent-to-computer role

Agent use remains deferred. A later, separately reviewed agent role would have
to bind one agent run to one exact computer provider and constrained operation
callback without exposing discovery, a generic invoker, or provider selection
to the engine. ADR-116's current model-only `agent.run` context is unchanged.

### Conditional G6 deployment boundary: hostile provider-plugin containment

Core currently loads trusted Python provider code in-process. This spike treats
the reviewed local-provider code plus its static preflight helper, launcher,
and trampoline as trusted same-user components and treats only the selected
payload as hostile. If the deployment
threat model requires containing a malicious or compromised provider plugin,
an out-of-process provider runtime boundary becomes a separate production
blocker. It is not implied by Bubblewrap's payload sandbox or ADR-118 identity.

## 8. Exactly One Target OS And Backend

### 8.1 Reference target

The only selected target is a fully updated **Debian GNU/Linux 13 (trixie)
amd64** host. The release-qualification reference image is Debian 13.6. The
initial qualified package/kernel envelope is:

- Debian's amd64 6.12-series stable kernel with `openat2`, pidfds, executable
  memfd sealing, `open_tree`/`move_mount`, `mount_setattr`,
  `statmount`/unique mount ids, Landlock ABI 6,
  seccomp, namespaces, and unified cgroup v2;
- systemd `257.13-1~deb13u1` user manager;
- Debian Bubblewrap `0.11.0-2+deb13u1`, installed rootless, non-setuid, and
  with no file capabilities. The exact upstream 0.11.0 source implements
  `--ro-bind-fd` and deliberately passes otherwise-unclaimed extra FDs to
  `COMMAND`, while its monitor/PID-1 copies close them. The Debian generated
  manpage omits `--ro-bind-fd`, and Bubblewrap has no `--preserve-fds` option.
  This composition therefore depends on exact-source/binary probes and FD
  census, not on an invented flag or on the Debian security-update label;
- local, non-idmapped ext4 source filesystems for both selected executable and
  workspace, with no nested mounts below the workspace; and
- Core/provider start directly in the qualified host context: full initial
  uid/gid maps and user, PID, network, mount, and cgroup namespace identities
  equal to host PID 1, not a container or nested user namespace; and
- a provider/Core process already running with hard `RLIMIT_CORE=0` and a
  non-piped host `/proc/sys/kernel/core_pattern`, both rechecked before release,
  so request-bearing trusted children and payload cannot reach a core handler.

The point release is context, not a wildcard. Qualification records exact
package versions, installed binary digests, mode/ownership, kernel build,
kernel command line, LSM state, filesystem types, systemd properties, core
configuration, and test results. It also records the recursively inspected ELF
interpreter/`DT_NEEDED` package-and-byte closure for Bubblewrap and the exact
Python/D-Bus client/runtime plus static preflight-helper closure used by the
trusted provider. Inspection
uses static ELF parsing/package manifests, never execution of `ldd` on
untrusted input. A later security build is not accepted solely because its
version is larger; it needs a reviewed qualification run.

Primary platform evidence:

- [Debian 13.6 announcement](https://www.debian.org/News/2026/20260711)
- [Debian trixie Bubblewrap package](https://packages.debian.org/trixie/bubblewrap)
- [Debian trixie systemd package](https://packages.debian.org/trixie/systemd)
- [Debian Bubblewrap manual](https://manpages.debian.org/trixie/bubblewrap/bwrap.1.en.html)
- [Upstream Bubblewrap v0.11.0 source](https://github.com/containers/bubblewrap/blob/v0.11.0/bubblewrap.c)
- [Linux 6.12 Landlock documentation](https://www.kernel.org/doc/html/v6.12/userspace-api/landlock.html)
- [Linux cgroup v2 documentation](https://www.kernel.org/doc/html/v6.12/admin-guide/cgroup-v2.html)
- [Linux `openat2(2)`](https://man7.org/linux/man-pages/man2/openat2.2.html)
- [Linux `memfd_create(2)`](https://man7.org/linux/man-pages/man2/memfd_create.2.html)
- [Linux `open_tree(2)`](https://man7.org/linux/man-pages/man2/open_tree.2.html)
- [Linux `move_mount(2)`](https://man7.org/linux/man-pages/man2/move_mount.2.html)
- [Linux `mount_setattr(2)`](https://man7.org/linux/man-pages/man2/mount_setattr.2.html)
- [Linux `statmount(2)`](https://man7.org/linux/man-pages/man2/statmount.2.html)
- [Linux `listmount(2)`](https://man7.org/linux/man-pages/man2/listmount.2.html)
- [Linux `core(5)`](https://man7.org/linux/man-pages/man5/core.5.html)
- [systemd scope documentation](https://manpages.debian.org/trixie/systemd/systemd.scope.5.en.html)
- [systemd resource-control documentation](https://manpages.debian.org/trixie/systemd/systemd.resource-control.5.en.html)
- [systemd kill documentation](https://manpages.debian.org/trixie/systemd/systemd.kill.5.en.html)
- [systemd D-Bus API](https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.systemd1.html)
- [systemd v257.13 cgroup attachment source](https://github.com/systemd/systemd/blob/v257.13/src/core/cgroup.c#L3043-L3053)

Tests must run on a Debian 13 amd64 VM or host booted with systemd and unified
cgroup v2. Success or failure inside an arbitrary Docker/dev container does not
prove the target's user-namespace, user-manager delegation, cgroup, crash, or
cleanup semantics.

### 8.2 Composite backend

The selected provider-local candidate consists of:

1. a trusted static amd64 launcher/trampoline shipped and reviewed with the
  provider spike, including a bounded provider-local preflight mount verifier;
2. a transient systemd **user scope** created through the user manager's
   `StartTransientUnit` interface around an already-created launcher blocked
   on its bounded release barrier;
3. unified cgroup v2 controls and verified readback;
4. non-setuid Bubblewrap to build exact mount, user, PID, network, IPC, UTS, and
   cgroup namespaces from pre-opened FDs;
5. trusted pre-drop `mount_setattr(2)` steps inside that new user/mount
   namespace to make `/` recursively private and `/workspace` recursively
   `ro,nodev,nosuid,noexec`, followed by privileged `statmount(2)` readback;
6. a Landlock ABI-6 deny-by-default filesystem/signal/abstract-socket domain;
7. an amd64-only seccomp policy; and
8. provider-owned single-flight admission, monotonic timing, concurrent bounded
   I/O, cancellation, and cleanup logic.

Component 2 cannot safely acquire component 3's process-tree authority on the
selected systemd v257 implementation. `PIDFDs=ah` is safe transport and
identity validation, but the manager's final cgroup move is numeric and racy.
Because the launcher must remain bounded and revocable, the provider cannot
promise that its PID remains live across the manager-internal verify-to-attach
window. This is a failed required primitive, so the complete composition is
unavailable and the remainder of this section is a rejected-candidate map, not
runner authorization.

No procfs, sysfs, device filesystem, writable temporary filesystem, scratch,
home, host runtime directory, or host socket is exposed to the payload.
Bubblewrap's construction root is a private tmpfs that is remounted read-only
before release. The outside provider uses host `/proc/<pid>/...` only to
inspect the stopped sandbox process; that host view never reaches the payload.

Bubblewrap is a low-level namespace/mount tool, not the security policy. Its
[own documentation](https://github.com/containers/bubblewrap/blob/main/README.md)
places policy responsibility on its caller. The complete composition above was
the one evaluated candidate; it failed before payload tests.

### 8.3 Why macOS is not selected

macOS Seatbelt/`sandbox-exec` is unavailable for this contract. Apple states
that custom sandbox facilities are unsupported for third-party development and
the profile language is undocumented; supported App Sandbox entitlements are
static code-signing policy, not a supported per-operation arbitrary-argv
sandbox. See [Apple DTS](https://developer.apple.com/forums/thread/661939) and
the [App Sandbox entitlement reference](https://developer.apple.com/library/archive/documentation/Miscellaneous/Reference/EntitlementKeyReference/Chapters/EnablingAppSandbox.html).

Darwin also has no supported rootless equivalent for the required mount/PID/
network/IPC namespaces and cgroup-owned aggregate memory/task/process-tree
boundary. Process groups and rlimits do not close descendant escape and crash
cleanup. The plugin therefore does not contain a macOS fallback. Other Linux
distributions, architectures, container hosts, WSL, and remote systems are also
unavailable until separately selected and reviewed; they are not part of this
spike.

## 9. Provider-Owned Preparation And Release Sequence

The rejected candidate sequence is retained to make the failure boundary and
all otherwise-required tests concrete. It is not implemented, and execution
must stop at the known step-6 blocker:

1. At handler entry the provider starts the 30-second active
   `CLOCK_MONOTONIC` timer, performs the fixed-size qualified host-namespace
   check, and, before any path walk, executable copy, or other input-sized
   allocation, acquires a cross-process single-flight guard. The concrete guard is
   `socket(AF_UNIX, SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK)` bound, but never
   listened on or connected, to the fixed abstract address
   `\0branespace.computer.local.v1.uid.<decimal-euid>`. `EADDRINUSE` means
   typed busy/unavailable; there is no retry or fallback. The socket carries no
   data and is not resource identity, a registry, discovery, or a hidden
   binding. The kernel releases the name on process death; the provider closes
   it at terminal cleanup and explicitly closes it in every spawned child in
   addition to `CLOEXEC`. Address squatting can cause only fail-closed denial
   of service. The later fixed scope name
   `branespace-computer-local-v1.scope` is an independent second collision
   check. The harness is not a Core capability or substitute for M1.
2. The provider accepts only a closed immutable spike-harness configuration
   equivalent to the candidate paths/policy. It verifies the exact target/TCB
   closure and all namespace/LSM/cgroup/syscall probes. It requires exact
   `/proc/self/ns/{user,pid,net,mnt,cgroup}` device/inode equality with PID 1,
   the qualified full initial uid/gid maps, and the same recorded namespace
   receipt, so container/user-namespace launch and network-namespace-split
   admission guards fail closed. It also requires the current process hard
   core limit is zero and `core_pattern` is not a pipe. Incremental
   preparation checks the same operation deadline; expiration never releases a
   payload. Host suspend and uninterruptible kernel I/O are explicit exclusions
   from a real-time disappearance promise.
3. Before cloning any mount namespace/tree, the provider strictly streams its
   trusted `/proc/self/mountinfo` through a fixed parser capped at 1 MiB and 256
   entries. Exceeding either cap, a malformed/duplicate record, or an unreadable
   proc view is unavailability; this bounds both `unshare(CLONE_NEWNS)` and the
   later recursive clone before either kernel allocation. From
   `open("/", O_PATH|O_DIRECTORY|O_CLOEXEC)`, the provider strips each
   validated leading `/` and uses `openat2(2)` with
   `RESOLVE_BENEATH|RESOLVE_NO_SYMLINKS|RESOLVE_NO_MAGICLINKS`. It pins exact
   regular-file/directory FDs and records `statx` device/inode/mount identities.
   Before making any owner or ACL inference, a trusted static provider helper
   is direct-`execve`d at its qualified fixed path with an empty environment,
   no shell, hard zero core limit, and only those O_PATH FDs, a bounded report
   pipe, and its absolute timer. It sets `PR_SET_PDEATHSIG=SIGKILL`, verifies
   its parent and exact FD census, performs
   `unshare(CLONE_NEWUSER)`, writes the exact one-ID self uid/gid maps (including
   `setgroups=deny`), then performs `unshare(CLONE_NEWNS)` so it owns the copied
   mount namespace. A privileged `listmount` of that copied root must still fit
   the 256-entry cap before any recursive clone. It makes `/` recursively private and covers its verified
   `/tmp` mountpoint with a `nodev,nosuid,noexec,size=1M,nr_inodes=32` private
   tmpfs for fixed attach targets. For each
   pinned object it calls
   `open_tree(fd,"",AT_EMPTY_PATH|OPEN_TREE_CLONE|OPEN_TREE_CLOEXEC)`; the
   workspace clone also uses `AT_RECURSIVE`. It attaches each detached clone
   only inside that private tmpfs with `move_mount`, obtains the clone's fresh
   `STATX_MNT_ID_UNIQUE`, and uses privileged `statmount` requesting and
   requiring returned-mask support for `STATMOUNT_MNT_BASIC |
   STATMOUNT_SB_BASIC | STATMOUNT_FS_TYPE | STATMOUNT_MNT_ROOT |
   STATMOUNT_MNT_POINT`, plus bounded `listmount`, to require the exact ext4
   magic/type, `MOUNT_ATTR_IDMAP` absent, expected mount flags, and no nested
   workspace mount. It compares the attached clone's
   device/inode/type and superblock facts to the pinned object; it never
   compares mount IDs across namespaces and never reopens the durable path.
   The helper emits only one fixed-layout report capped at 4 KiB, is
   deadline-bounded, and must exit and be reaped. Qualification must positively prove that this
   exact FD-clone sequence preserves and detects an idmapped ext4 source; if
   cloning hides the attribute or any syscall, field, mapping, census, or
   comparison is unavailable, so is the backend. Only after that report does
   the provider require local non-idmapped ext4, perform its bounded no-follow
   workspace metadata walk (at most 65,536 entries/depth 64), and reject FIFO,
   socket, character, and block entries observed before release.
   The workspace root must be owned by the invoking uid. Every traversed entry
   must be owned by root or that uid, and every non-symlink entry must grant no
   group/other or nonowner POSIX-ACL write permission; symlink parents and
   ownership are checked without following the link. Unknown ACL forms are
   unsupported. Thus the live-mutation exclusion is limited to root and the
   invoking uid, rather than silently permitting a different writable uid.
4. The source executable must have effective execute permission by
   `faccessat2(..., X_OK, AT_EMPTY_PATH|AT_EACCESS)`, reside on an executable
   source mount, be owned by root or the invoking uid, grant no group/other or
   nonowner POSIX-ACL write, and have no set-id bit or file capability. The
   provider copies at most 64 MiB into an
   `MFD_CLOEXEC|MFD_ALLOW_SEALING|MFD_EXEC` memfd and
   applies `F_SEAL_EXEC|F_SEAL_FUTURE_WRITE|F_SEAL_WRITE|F_SEAL_GROW|
   F_SEAL_SHRINK|F_SEAL_SEAL`. It parses the sealed bytes as ELF64/x86-64 and
   rejects shebangs, `PT_INTERP`, `DT_NEEDED`, malformed/foreign files, or any
   failed seal/exec-bind probe. There is no tempfile fallback and no `ldd`.
5. The provider creates bounded, distinct channels: framed configuration plus
   payload stdin; sandbox control/readiness; sandbox diagnostics; payload
   stdout; payload stderr; one command-identity `AF_UNIX SOCK_SEQPACKET`
   socketpair; Bubblewrap JSON status; and a launcher release barrier. A binary
   frame on eventual fd 0 carries argv and declared stdin
   length; raw payload stdin follows it. Payload argv is therefore absent from
   launcher/Bubblewrap argv. Bubblewrap sees sandbox control on fd 1 and
   sandbox diagnostics on fd 2; deliberate non-CLOEXEC fd 3 and fd 4 are
   reserved future payload stdout/stderr, and fd 5 is the command side of the
   identity socket. Passing those three FDs to `COMMAND` uses the reviewed
   exact v0.11.0 source behavior, not a nonexistent `--preserve-fds` option.
   Trusted Bubblewrap setup ancestry and the trampoline transiently hold write
   authority to 3/4, so provenance depends on qualified TCB behavior: any byte
   written there before final payload exec makes the backend unavailable. The
   trusted launcher and Bubblewrap are each started with an explicit empty/fixed
   environment, never the provider environment, and without a shell. It starts
   nonblocking concurrent drains for every helper/payload output channel before
   the launcher can leave its release barrier.
6. **Known unavailable primitive.** The launcher would set
   `PR_SET_PDEATHSIG=SIGKILL`, verify the expected parent to
   close the parent-death race, and blocks in `ppoll` on a one-byte release pipe
   and an absolute `CLOCK_MONOTONIC` timerfd. At launcher creation the provider
   samples `launcher_created_monotonic_us`, computes remaining operation budget
   `R`, and requires `R >= 6,000,000`. The timerfd is armed from that same sample
   for the earlier of the operation deadline and five seconds after creation,
   so a stopped or deadlocked provider cannot strand a pre-scope child. It does
   not use an initial `SIGSTOP`. Before starting the unit, the provider opens a
   dedicated operation-private D-Bus connection, installs the exact signal
   match, and calls systemd Manager `Subscribe()` so `UnitRemoved` cannot race
   subscription. It opens and retains the launcher's pidfd, negotiates Unix-FD
   passing on that connection. The intended call was
   `StartTransientUnit("branespace-computer-local-v1.scope", "fail", ...)`
   with exact D-Bus variants: `PIDFDs=ah([launcher_pidfd])`,
   `MemoryMax=t(536870912)`,
   `MemorySwapMax=t(0)`, `TasksMax=t(64)`,
   `CPUQuotaPerSecUSec=t(1000000)`, `OOMPolicy=s("kill")`,
   `RuntimeMaxUSec=t(R-5000000)`,
   `RuntimeRandomizedExtraUSec=t(0)`,
   `KillMode=s("control-group")`,
   `KillSignal=i(SIGKILL)`, `SendSIGKILL=b(true)`, and
   `CollectMode=s("inactive-or-failed")`. It sets no `Controller`.
   systemd 257 accepts `RuntimeMaxUSec` for a transient scope only while the
   unit is being created; it is immutable after activation. A later
   `SetUnitProperties` update is therefore forbidden rather than assumed.

   That `StartTransientUnit` call is also forbidden for this backend. In
   systemd v257, `PIDFDs=ah` produces pidfd-backed `PidRef` inputs, but the
   manager verifies each reference and then calls numeric `cg_attach` because
   cgroup v2 has no pidfd attach operation. systemd itself identifies the gap
   as racy. The launcher's required timer, parent-death behavior, OOM, or an
   external kill can end it between verification and attachment; its numeric
   PID may then identify an unrelated same-uid process. Holding the pidfd does
   not reserve the number, and post-attach membership readback is too late.
   Direct `PIDs=au(...)` is no safer. No no-reuse invariant spans this
   manager-internal window, so the provider must return backend unavailable
   before starting the unit.

   Steps 7-16 below are conditional requirements that would apply only after a
   separately selected attachment primitive closes this gap. They cannot
   rescue or authorize the rejected scope path.
7. The provider waits for the start job and reads back the effective unit
   properties, `ActiveEnterTimestampMonotonic`, immutable `RuntimeMaxUSec`,
   zero `RuntimeRandomizedExtraUSec`, live launcher membership,
   parent and leaf
   controller ceilings, `memory.max`, `memory.swap.max`,
   `memory.oom.group=1`, `pids.max`, `cpu.max`, and
   `memory.events.local`. Any missing delegation, clamping, collision, wrong
   membership, or unreadable value kills only the retained launcher pidfd and
   leaves the backend unavailable. It requires active entry no later than
   `launcher_created_monotonic_us+5,000,000`, computes
   `scope_expiry=ActiveEnterTimestampMonotonic+RuntimeMaxUSec`, and requires
   `scope_expiry <= operation_deadline`. These checks turn the five-second
   allowance in the immutable start property into a conservative crash
   backstop, not a fresh execution interval. The operation does not acquire
   scope-kill authority until start-job success and exact pidfd
   membership/readback; a
   name collision never authorizes `KillUnit` against the preexisting unit.
   From a provider-preopened cgroup-v2 root FD and the verified relative
   `ControlGroup` property, the provider uses `openat2` with
   `RESOLVE_BENEATH|RESOLVE_NO_SYMLINKS|RESOLVE_NO_MAGICLINKS` to open the exact
   cgroup directory and `cgroup.events`, controller, and local event files with
   no-follow/CLOEXEC provider-only FDs; it verifies the cgroup2
   mount and membership. Only after exact ownership is established, the
   provider calls `RefUnit` on the same private connection and retains the
   cgroup FDs and unit reference through final readback. This closes the race
   in which an empty scope is collected before a new read can start. Connection
   death must revoke the reference automatically. A live but externally
   stopped provider retains its bounded trusted state—guard, pinned FDs,
   memfd, pipes/buffers, pidfds, cgroup FDs, private bus, unit reference, and
   unit metadata/cgroup. The immutable runtime expiry must initiate the
   all-cgroup SIGKILL independently, but cgroup emptiness remains observed or
   pending. No terminal success is emitted until the provider resumes and
   proves cleanup.
   Failure to establish or prove those target semantics kills the retained
   launcher pidfd before release and leaves the backend unavailable. After
   readback and reference acquisition the provider writes exactly one release
   byte. Timeout, EOF, duplication, or any unexpected byte makes the launcher
   exit without running Bubblewrap.
8. The launcher execs the exact
   qualified Bubblewrap with explicit hard namespace flags
   (`--unshare-user`, PID, network, IPC, UTS, and cgroup), `--new-session`,
   `--die-with-parent`, `--hostname branespace-sandbox`, `--clearenv`, exact
   fixed child variables,
   `/workspace` cwd, temporary `--cap-add CAP_SYS_ADMIN` and
   `--cap-add CAP_SETPCAP` for the trusted pre-drop trampoline only,
   and read-only FD binds for the workspace, static trampoline, and sealed
   memfd at exactly
   `/.brane/payload`. A deliberate non-CLOEXEC memfd duplicate exists only for
   Bubblewrap setup and is then consumed/closed. The command is the fixed
   trampoline path. No proc/sys/dev/tmp/home/host-run mount exists; the empty
   root tmpfs is explicitly finalized with last mount operation
   `--remount-ro /`. `--disable-userns` is deliberately absent:
   its second-level user namespace would make the trampoline's capability
   invalid for the ancestor-owned mount namespace. `*-try` flags are forbidden.
   `--unshare-all` is omitted to keep every namespace explicit, not because it
   degrades. The launcher closes every FD except exact stdio, reserved fds 3/4,
   identity fd 5, bind inputs, and bounded status inputs before `execve` of
   Bubblewrap;
   qualification must prove Bubblewrap consumes/closes each special FD, passes
   only reserved 3/4 and identity fd 5 to the trampoline, and leaves no
   unintended copy in any setup helper, outer monitor, or PID 1.
9. The trusted trampoline begins with exactly user-namespace `CAP_SYS_ADMIN`
   and `CAP_SETPCAP`. Before parsing any untrusted configuration, it performs
   two checked recursive `mount_setattr(2)` operations: first `/` with
   `propagation=MS_PRIVATE`, then `/workspace` with
   `MOUNT_ATTR_RDONLY|MOUNT_ATTR_NODEV|MOUNT_ATTR_NOSUID|MOUNT_ATTR_NOEXEC`.
   This severs later host mount propagation before applying attributes. While
   `CAP_SYS_ADMIN` still belongs to the owning user namespace, the trampoline
   obtains `STATX_MNT_ID_UNIQUE` and uses `statmount(2)` to verify private
   propagation plus exact root, workspace, trampoline, and payload mount
   attributes, including `MOUNT_ATTR_IDMAP` absent from every bind. This is an
   independent final check that the Bubblewrap FD-bind path preserved the
   preflight facts. Any unsupported field, idmapped mount, inconsistent mount
   id/tree, or readback failure aborts. It then uses `CAP_SETPCAP` to clear the bounding set and
   permanently clears ambient, inheritable, permitted, and effective
   capability sets. It sets hard
   `RLIMIT_CORE=0`, `RLIMIT_FSIZE=0`, `RLIMIT_MEMLOCK=0`,
   `RLIMIT_RTPRIO=0`, and `RLIMIT_NOFILE=64`.
10. Still before parsing fd 0, the trampoline opens no-follow `O_PATH` rule FDs
    for `/workspace` and `/.brane/payload` plus a separate verifier FD. It
    rechecks the payload's regular type/mode/size/seals/digest/ELF against the
    already captured mount identity. It creates the Landlock ABI-6 ruleset,
    adds workspace
    read/list and exact bound-object execute rules while both `O_PATH` FDs are
    live, sets `PR_SET_NO_NEW_PRIVS`, calls `landlock_restrict_self`, and only
    then closes the ruleset, rule, and verifier FDs. It opens a pidfd for itself
    with `pidfd_open(getpid(), 0)`, then installs the final amd64 seccomp filter
    before parsing the bounded argv frame and leaving the raw stdin suffix for
    the payload. The filter first requires `AUDIT_ARCH_X86_64` and rejects any
    syscall number carrying `__X32_SYSCALL_BIT`; alternate/x32 ABI dispatch is
    never allowed to reach a policy branch. It permits `sendmsg` only when its first argument is
    identity fd 5; it denies every later `pidfd_open`, all socket creation, and
    `sendmmsg`. The remaining deny set includes `execveat`, `clone3`,
    `unshare`, `setns`, `statmount`, `listmount`, namespace flags to `clone`,
    all socket/mount/chroot/IPC, both `memfd_create` and `memfd_secret`, and
    keyring/ptrace/process-vm/pidfd/file-handle/BPF/perf/io_uring calls,
    huge-page allocation forms, all `ioctl`, locks/leases, and limit raising.
    No untrusted byte is parsed with setup capabilities or without the final
    LSM/seccomp restrictions. The trampoline sends exactly one fixed-size
    command-identity frame and exactly one `SCM_RIGHTS` reference to its self
    pidfd over fd 5, closes both its pidfd and fd 5, writes one fixed bounded
    readiness frame to sandbox-control fd 1, and stops itself with `SIGSTOP`.
    The provider uses bounded `recvmsg(MSG_CMSG_CLOEXEC)`, requires exactly one
    frame, one pidfd, then EOF, and treats truncation, extra control messages,
    duplicate messages, or any non-pidfd as backend unavailability. The stopped
    trampoline's exact FD census is then 0, 1, 2, 3, and 4. Fds 3/4 are reserved
    output channels that no trusted process may have written.
11. Bubblewrap's bounded JSON `child-pid` identifies the sandbox PID-namespace
    PID 1/reaper, not the trampoline command. The provider opens and validates a
    pidfd for that reaper only to anchor the process-tree relationship; it never
    uses the JSON number as command or release authority. The command identity
    comes only from the kernel pidfd received on the private identity socket.
    The provider reads its host-visible PID from the provider-side
    `/proc/self/fdinfo/<pidfd>` and proves that it is a live, stopped instance of
    the fixed trampoline, the unique direct command child/PID 2 of the validated
    Bubblewrap reaper, and a member of the exact scope/cgroup and namespace set.
    Numeric child discovery is forbidden. While that trusted command is
    stopped, the provider inspects its host `/proc/<pid>` namespace, mount,
    capability, seccomp, environment, FD, and cgroup views; no procfs is visible
    inside. It performs
    a final **sampled** path/metadata/workspace check, re-reads the executable
    source against the sealed digest, opens the bound object through the
    stopped root to verify all six seals, and rechecks `core_pattern` and every
    scope/controller property. It also proves `/workspace` is recursively
    private and has the four required attributes. FD pinning, not this sample,
    defines the object actually used if a same-user host writer changes a path
    afterward.
12. A locked terminal-state machine either sends one
    `pidfd_send_signal(SIGCONT)` through the received trampoline pidfd or kills
    the whole scope; it can never do both in release order. Immediately before
    that decision the provider re-reads the immutable scope property and
    requires at least one second until both the operation deadline and the
    previously verified `scope_expiry`. No runtime property is updated. The
    clocks and unit timestamp must be proven commensurate by qualification; the
    conservative systemd expiry can precede, but can never extend, the original
    operation deadline. Cancellation, readback failure, or any drift takes the
    kill branch. On continuation, the trampoline `dup3`s fd 3 to payload stdout and
    fd 4 to payload stderr, closes 3/4, emits no further helper bytes, and calls
    exactly `execve("/.brane/payload", argv, envp)` with the fixed five-variable env.
    Seccomp denies `execveat`; Landlock denies process-image replacement by any
    different filesystem object. No raw executable memfd or non-stdio FD
    reaches the payload. A `dup3` or `execve` failure exits without writing to
    either payload stream, so helper diagnostics cannot be mislabeled as
    payload output.
13. From child creation onward, the provider asynchronously writes the framed
    configuration and at-most-65,536-byte stdin suffix while concurrently
    draining sandbox control, sandbox diagnostics, Bubblewrap
    status, payload stdout, and payload stderr in fixed chunks. Control and
    diagnostic streams are independently capped at 64 KiB and JSON status at
    16 KiB; they are reduced to reviewed redacted enums rather than returned as
    raw payload output. It never waits for one stream while neglecting another.
    The operation owns at most one 64-MiB memfd, 2 MiB retained raw payload
    output, a 3-MiB encoded result envelope, bounded pipe/config/copy buffers,
    and incremental bounded scan state; the payload's 512-MiB cgroup does not
    pretend to cover this trusted provider overhead or promise an exact
    aggregate provider RSS.
14. Active-time expiry, first output overflow, or owning-CLI interruption calls
    systemd Manager `KillUnit(unit, "all", SIGKILL)` exactly once. There is no
    TERM/grace claim. The launcher's five-second pre-release barrier and the
    immutable, conservatively derived start-time `RuntimeMaxUSec` independently
    require whole-cgroup SIGKILL initiation no later than the verified expiry
    if the provider dies, stops, or deadlocks after scope creation. Actual
    disappearance remains an observed cleanup gate; host suspend or D-state is
    pending. Signal
    issuance is bounded while the trusted kernel/manager is functioning; clean
    completion is withheld until the cgroup is empty.
15. Bubblewrap reports only shell-encoded status (`n` or `128+n`), so the
    nullable result field is `sandbox_status_code` and cannot distinguish
    ordinary exit 137 from spontaneous SIGKILL. It is present only after a
    valid final monitor-authored JSON object. `KillUnit` and OOM-group kills
    also kill the Bubblewrap monitor, so absent status is expected when a
    separately observed timeout/cancel/overflow/OOM cause explains it. OOM is
    kernel-initiated and merely provider-observed. Missing/malformed final
    status without an independently observed policy cause is sandbox failure;
    no path synthesizes 137.
16. Completion requires Bubblewrap termination, both payload-stream EOFs,
    `cgroup.events populated=0`, dead pidfds, and final controller/event
    readback through the pre-opened cgroup FDs while the operation-private unit
    reference is still live. The provider then closes those FDs, calls
    `UnrefUnit`, and requires the pre-subscribed exact `UnitRemoved` signal plus
    `GetUnit` returning no such unit. It then removes the match, calls
    `Manager.Unsubscribe`, and closes the private bus connection. A D-Bus
    disconnect, missing signal, unsubscribe/close failure, or contradictory
    readback is pending/unavailable, never clean; connection
    death may revoke the reference for safety but cannot fabricate provenance.
    No clean success exists otherwise. After provider crash
    there may be no in-process observer or result; systemd owns the runtime
    kill, the qualification harness performs the post-crash census, and next
    activation rejects a lingering fixed-name scope. No cleanup registry or
    replay mechanism is introduced. At any phase, an externally `SIGSTOP`ed or
    deadlocked provider necessarily retains its own bounded FDs, memory,
    buffers, abstract lock, and any live private-bus reference until that
    trusted process resumes or is terminated. Before release no payload can
    start; after release the independent immutable scope timer initiates the
    in-scope all-cgroup kill by its verified expiry. Cgroup emptiness must still
    be observed and can remain pending. Neither case is mislabeled as cleanup
    of an unschedulable trusted host process.

## 10. Primitive-To-Test Availability Ledger

Every row is mandatory. The selected candidate already fails the process-tree
attachment row on exact-source evidence, so later qualification rows are
requirements for a future replacement design, not authorization to implement
this runner. Neither source review nor a test tier may turn a failed
requirement into a warning.

| Guarantee | Concrete primitive and provider-owned sequence | Mandatory adversarial test | `unavailable` condition |
| --- | --- | --- | --- |
| Exact platform and trusted closure | Exact Debian 13/trixie amd64 kernel/systemd/bwrap/provider/static-preflight-helper/launcher/trampoline/Python-D-Bus closure; provider user/PID/net/mount/cgroup namespaces equal qualified host PID 1 with full initial uid/gid maps; bwrap non-setuid/no caps; unified cgroup v2; required syscalls/LSMs; local non-idmapped ext4; non-piped `core_pattern`. | Independently vary every version/digest/mode/loader/library, OS/arch/kernel/LSM, namespace/map/receipt, cgroup delegation, filesystem/idmap, and core handler before release; launch from a container and each split namespace. | Any mismatch, nested/container context, missing primitive, uninspected dynamic dependency, or weaker probe/readback. |
| Single flight and provider overhead | Fixed host-context gate then per-euid abstract bind before input-sized allocation plus `StartTransientUnit(...,"fail")`; scope-kill authority starts only after successful pidfd membership/readback, so collision kills only the operation's launcher pidfd. Mountinfo is capped at 1 MiB/256 entries before namespace/tree clone; helper tmpfs is 1 MiB/32 inodes. Structural memfd/output/result/control/scan owners are bounded; no RSS claim. | Race provider processes before copy, including split network namespaces that must fail host-context admission; kill/squat guard; mount-namespace/tree bomb above each cap; preseed same-name foreign scope and prove no KillUnit; inspect child FDs; measure structural owners/RSS/FDs/page cache; crash leaving scope. | Multiple eligible owners succeed, nested context proceeds, a namespace/tree clone occurs after cap failure, stale bind survives, guard reaches child, collision falls through or kills preexisting scope, or any input-sized owner exceeds cap. |
| Argv and no shell | Closed UTF-8 bounds; binary fd-0 config frame; direct fixed-path `execve`; no command string, shell, `PATH`, expansion, or argv in launcher/bwrap command lines. | Metacharacters, quotes, backticks, `$()`, whitespace/empty args, exact boundaries, embedded NUL, shell/script selection, and process-command-line inspection. | Expansion/concatenation occurs, invalid/oversize data reaches exec, or argv appears outside payload's own cmdline/config pipe. |
| Executable source, snapshot, and process-image identity | `openat2`; root-or-user ownership, no nonowner write ACL, effective `X_OK`, executable non-idmapped ext4 mount, no set-id/caps; bounded `MFD_EXEC` copy; all six seals; static-ELF parse; read-only bind only at `/.brane/payload`; Landlock execute for that object; seccomp denies `execveat`; direct `execve` path. | Race source components/bytes; idmapped source; wrong owner/group/other/ACL write, non-executable/ACL-denied/noexec/set-id/capability source; malformed/script/dynamic/foreign ELF; missing seal; raw memfd `execveat`/`fexecve`, `/proc/*/fd`, workspace/alternate-path exec, bind substitution, and self re-exec. | Source mount idmap is present/unreadable, source policy, bind/seal/digest/ELF/Landlock association, or exact-byte test fails; any different filesystem object replaces the process image. |
| Workspace identity, cwd, and path races | `openat2` pins the explicit non-root directory; invoking-user root; every traversed owner root/user and every non-symlink denies nonowner write; local non-idmapped ext4/no nested mount; read-only FD bind at sole cwd; final re-open is sampled drift detection, not atomic pathname locking. | Root/oversize path; idmapped ext4; writable or other-uid descendant/ACL; swap/rename/delete parents before/after sample; symlink/magic-link/FUSE/NFS/nested mounts; `..`/absolute escapes; live same-user mutation; verify pinned use or pre-release abort. | Mount idmap is present/unreadable, a lexical/tree-owner/ACL rule fails, different FD is mounted, escape succeeds, or implementation claims continuous path equality. |
| Filesystem visibility | Private bwrap root tmpfs is remounted read-only and exposes only fixed trampoline/payload binds and `/workspace`; no proc/sys/dev/tmp/home/host-run; outside provider inspects stopped host PID; Landlock allows workspace read/list and selected-object execute only. | Read host home/etc/siblings/runtime sockets; enumerate from a static fixture without proc; outside compare target mount namespace exactly; attempt proc magic-link and supervisor-FD access. | Any unbound host hierarchy, writable construction-root path, or unexpected mount/FD is reachable. |
| Writes and scratch | Recursive workspace `ro,nodev,nosuid,noexec`, read-only empty root, no writable ordinary mount/scratch; Landlock denies all writes/create/remove/refer/truncate; `RLIMIT_FSIZE=0`; seccomp denies lock/lease, metadata mutation and all ioctl. Quotas are exactly zero. | Create/write/truncate/rename/unlink/link/symlink/chmod/chown/xattr/time/mknod, memfd-to-path, lock/lease, freeze/thaw and `FS_IOC_*` attempts on every visible path. | Any ordinary filesystem mutation or persistent allocation succeeds, or a request asks for writes/scratch. |
| Live workspace special files and host cooperation | Bounded no-follow scan rejects FIFO/socket/char/block entries observed before release; recursive `MS_PRIVATE` then `ro,nodev,nosuid,noexec` blocks later mount propagation and use of later devices/executables. Same-user regular-file change/FIFO insertion remains an explicit excluded input/collusion channel. | Seed every special type; attempt other-uid writable descendants; after release create host submounts, FUSE mounts, and automounts below workspace and prove none propagates; verify same-user regular changes and document FIFO collusion. | Preexisting special files release, nonowner mutation is possible, a later mount propagates, a device/executable becomes usable, payload creates an entry, or public semantics overclaim same-user isolation. |
| Network and sockets | New network namespace, no payload socket, no resolver config/socket mount, seccomp denies `socket/socketpair` and io_uring; Landlock scopes abstract sockets. The provider-created fd-5 `SOCK_SEQPACKET` identity channel exists only in trusted setup, permits one constrained self-pidfd send, and is closed before stop/release. | IPv4/6 TCP/UDP, raw/packet/netlink, DNS, loopback, abstract/path Unix, inherited/received sockets, metadata endpoints; verify fd 5 is closed and socket syscalls denied before payload exec. | Payload inherits/creates/uses a socket, exchanges packets/DNS, or reaches a host endpoint absent the explicitly excluded workspace collusion. |
| IPC and shared memory | New IPC namespace; no shm/mqueue/proc mount; seccomp denies SysV/POSIX IPC, keyrings, memfd and `SHM_HUGETLB`/`MFD_HUGETLB`/`MAP_HUGETLB`; Landlock signal scope. | Known host IPC ids, shm/mqueue/keyring/hugepage forms, host-pid signals, and seeded inherited handles. | Any host IPC object/handle is reachable or an allocation bypasses cgroup accounting. |
| Devices and PTY | No dev/devpts/device bind or controlling terminal; `--new-session`; workspace special files rejected at sample and mount `nodev`; all ioctl/mknod denied; stdio pipes. Literal invisibility after same-user live mutation is not claimed. | Seed/open char/block nodes in workspace; `/dev/mem`, disks, kmsg, input/audio/GPU/KVM/FUSE/tty/ptmx; `TIOCSTI`; `isatty`; inherited device FD. | Any device/PTY is inherited, created, or usable. |
| Process tree, command identity, and kill ownership | **Failed primitive:** systemd v257 accepts `PIDFDs=ah`, verifies the pidfd-backed `PidRef`, then writes its numeric PID to `cgroup.procs`. The required bounded launcher can die inside that manager-internal window; neither its retained pidfd nor later cgroup readback prevents collateral attachment after PID reuse. The later PID-namespace/reaper, trampoline self-pidfd, hidden cgroupfs, and KillUnit design cannot repair an already misattached host process. | Exact v257.13 source audit is dispositive. A forced verify/exit/PID-reuse/attach trace on a disposable VM may characterize impact but cannot qualify the backend. Any replacement must first prove an atomic identity-to-cgroup operation or a real no-reuse invariant, then run malformed pidfd, parent/PID2, fork/setsid/migration, kill, and same-uid-collusion fixtures. | **Present now:** unrelated numeric identity can be attached and later killed. Backend unavailable; do not implement or invoke the runner. |
| Inherited FDs and host context | During setup the trampoline has only fd 0, helper fds 1/2, reserved output fds 3/4, identity fd 5, and its short-lived self-pidfd; it closes the last two before stopping. After `dup3` the payload has exactly 0/1/2. Bubblewrap consumes bind FDs; JSON status, manager subscription, pidfds, and pre-opened cgroup readback FDs stay provider-side; no proc exists inside. | Seed every provider FD class/marker; inspect launcher, every bwrap helper/monitor/PID1, stopped trampoline, and payload; verify guard, barrier/timer, bind/status/cgroup/Core handles never cross their stage; inject pre-exec bytes on 3/4 and require unavailability. | Any unexpected handle reaches a later stage, fd 5/self-pidfd survives the stopped census, trusted setup writes a reserved output stream, or payload has other than exact stdio. |
| Environment and secrets | Provider `execve`s launcher/bwrap with explicit empty/fixed env; bwrap clear/setenv; trampoline constructs exactly `LANG`, `LC_ALL`, `HOME`, `TMPDIR`, `PWD`; no `PATH`, secret field, resolver, runtime/home mount. | Seed provider env with unique cloud/SSH/API markers; inspect launcher/bwrap/trampoline/payload environ, FDs, mounts, process descriptions, logs, result. | Any inherited marker/secret reaches payload/helper metadata, or a secret input is accepted. |
| Privilege and syscall surface | Without `--disable-userns`, temporary userns `CAP_SYS_ADMIN\|CAP_SETPCAP` owns the mount namespace, applies attributes, verifies unique mount ids/attributes/propagation with privileged `statmount`, then clears bounding/all cap sets; NNP/Landlock/final amd64 seccomp precede config parsing. The filter requires `AUDIT_ARCH_X86_64`, rejects the x32 syscall bit, and denies later statmount/listmount plus reviewed dangerous classes including `memfd_create` and `memfd_secret`. | Prove mount_setattr/statmount in the owning userns and exact tree readback; try the rejected second-level layout; read every cap set; parse malformed frames; exercise each syscall/argument class, x32/alternate ABI, both memfd syscalls, namespace creation, re-exec, and fork. | Mount ownership/tree/readback is wrong, config is parsed before confinement, a forbidden call/ABI succeeds, any cap survives release, or filter bytes differ. |
| Core dumps and crash leakage | Core/provider must already have hard `RLIMIT_CORE=0`; launcher/bwrap inherit it; trampoline reasserts zero; raising denied; non-piped `core_pattern` checked at activation/release; no writable sandbox path. | Crash marker-bearing provider child, launcher, bwrap, trampoline and payload via signals/assert/abort; inspect filesystem, `coredumpctl`, journal, kernel logs, provider metadata. | A core handler runs, marker/process memory is persisted, sysctl/limit drifts, or hard limit can be raised. |
| Memory and swap | Exact D-Bus variants/readback yield leaf `memory.max=512M`, `memory.swap.max=0`, `memory.oom.group=1`; effective parent ceilings and `memory.events.local` checked; descendants only. | Anonymous/file/pipe/slab/metadata pressure, all hugepage forms, forked allocators, OOM during setup/exec/output/kill and simultaneous cancel/timeout. | Controller/readback missing, swap occurs, bypass exists, or OOM cleanup/attribution is false. Provider memfd/buffers are tested separately above. |
| Tasks | `TasksMax=t(64)` and verified `pids.max=64`; all descendants stay in scope. Excess creation receives kernel refusal, not an invented kill semantic. | Process/thread bombs, rapid churn, nested-namespace attempts, concurrent limit races. | Limit can be raised/bypassed, task escapes, or result labels refusal as a different semantic. |
| File descriptors | Hard per-process `RLIMIT_NOFILE=64`; pids/memory bounds contain aggregate damage. No tree-wide FD quota claim. | Open/dup/pipe/event/inotify loops in one/many children; raising attempts; expect per-process `EMFILE`. | Limit can be raised, unexpected FD appears, or contract calls it aggregate. |
| CPU | `CPUQuotaPerSecUSec=t(1000000)` with verified `cpu.max` constrains bandwidth to one CPU; realtime and limit changes denied; `cpu.stat` telemetry only. | Multi-process/thread burners, affinity/realtime attempts, fork churn, repeated throttle measurements. | Effective bandwidth exceeds qualified tolerance, readback absent, or realtime succeeds. |
| Stdin | fd-0 frame declares at most 65,536 raw bytes; trampoline consumes only frame/argv and payload sees exact suffix/EOF; provider writes asynchronously. Payload EOF is never cancellation. | Oversize/zero/binary/NUL input, partial frame/write, child not reading, interrupt during write, normal early EOF. | Oversize reaches payload, framing bytes leak, provider blocks without timer handling, or EOF cancels. |
| Total active timeout and kill | Provider monotonic deadline starts at entry. At launcher creation `R >= 6s`; its barrier is `min(deadline,creation+5s)`, and immutable start-time `RuntimeMaxUSec=R-5s`. Verified active entry is within the allowance and `scope_expiry=active_enter+RuntimeMax <= deadline`; release needs at least 1s to both expiries. No property update is attempted. Provider calls `KillUnit(all,SIGKILL)` at the original deadline while live. | Slow source/read/scan/setup; stop/deadlock/crash provider before scope, during setup, and after release; reject `R<6s`; delay active entry across 5s; mutate/read-only property attempts; sleep/CPU/fork/stalled output; vary D-Bus latency/timestamps; host suspend/D-state; prove clock equivalence and no post-setup interval reset. | Any payload releases after either expiry, clocks differ, a barrier/property/readback is absent, immutable RuntimeMax can extend the entry deadline, a live provider omits deadline kill, or pending is called cleaned. |
| Owning cancellation | One operation-affine CLI interrupt; locked state chooses pre-release abort or exact `KillUnit(all,SIGKILL)` once; duplicates are idempotent. Grant revoke and payload stdin EOF are not cancellation. | Interrupt at every setup/release/output/exit boundary, simultaneous normal exit/timeout/OOM, repeat/wrong-operation signal, stdin EOF. | Cross-operation effect, release after prior interrupt, graceful semantic claim, descendant leak, or EOF/revoke cancels. |
| Output bounds | The preflight fact report has a 4-KiB fixed-layout cap. Reserved fd3/fd4 pipes are empty at the stopped census and swapped to stdio only at final exec; trusted setup is prohibited from writing them. Sandbox control/diagnostic/status have separate 64/64/16-KiB caps; all five runtime streams drain concurrently. Raw payload streams independently cap at 1 MiB; first excess kills; base64 result/metadata cap at 3 MiB. | Overflow/truncate/multiply the preflight report; force every helper/monitor/PID1/trampoline phase to attempt a pre-exec byte; infinite/alternating/blocked payload and helper streams; exact cap edges; invalid UTF-8; descendants retaining pipes; late diagnostics and exec failure; verify only payload fixture markers enter payload output. | A report violates its layout/cap, a reserved pipe is nonempty before release, writer provenance is ambiguous, a helper byte enters payload output, drain deadlocks/grows, retained/encoded cap is exceeded, or overflow succeeds. |
| Status honesty | Nullable shell-encoded `sandbox_status_code` comes only from a validated final monitor JSON object. All-scope/OOM kills also kill the monitor, so an independently observed policy cause plus absent status is valid; unexplained missing/malformed status is sandbox failure. No 137 synthesis or spontaneous signal-vs-exit claim. | Normal exit 137 versus SIGKILL; timeout/cancel/overflow/OOM with absent final JSON; all signals; monitor/policy-kill races; missing, malformed, duplicate, extra, or future JSON objects. | Status is fabricated/required after monitor kill, unexplained absence becomes success, unknown data is accepted, or result claims raw wait/signal certainty. |
| Provider/supervisor crash | Pre-release launcher `PDEATHSIG` plus absolute five-second barrier; bwrap `--die-with-parent` is only a partial monitor edge and never the whole-tree cleanup claim. The fixed scope/cgroup has immutable conservative RuntimeMax no later than the entry deadline and no Controller. The operation-private D-Bus unit reference auto-revokes on connection death. A stopped provider retains bounded trusted FDs/memory/buffers/guard/reference plus unit state and reports no terminal result. | SIGKILL/SIGSTOP/deadlock provider at every phase; before-child stop/deadlock must release no payload; kill launcher/bwrap/monitor/PID1 independently; drop the private bus; logout/bus/user-manager restart must never report success; inject host suspend/D-state; scope/guard collision, OOM matrix, crash after payload exit. | Crash replays/releases twice/reports success, connection death fails to unref, a pre-scope child survives its barrier, partial PDEATH edges are treated as tree cleanup, RuntimeMax fails to initiate all-cgroup SIGKILL by verified expiry while the manager functions, or nonempty/D-state state is called cleaned. |
| Cleanup and residue | Before start, an operation-private bus installs the exact match and `Manager.Subscribe`; after exact owned-start proof and before release it takes `RefUnit` and opens no-follow provider-only cgroup directory/event/controller FDs from verified ControlGroup. Final EOF/dead-pidfd/`populated=0`/counters are read while referenced; FDs close, `UnrefUnit` runs, exact UnitRemoved/GetUnit absence follow, then match removal, `Manager.Unsubscribe`, and bus close. The preflight helper writes only a private tmpfs. | Race instant exit/GC against subscribe/ref/open; disconnect the private bus at each phase and prove auto-unref; stop/deadlock provider and account for all bounded retained trusted state, required kill initiation, and observed-or-pending sandbox emptiness; 1,000 success/error/limit cycles including subscription/connection census; guard owner death/squatting; fixed-name reuse and process/scope/mount/FD/path census. | Subscription, exact-owned reference, cgroup FD, connection-death revocation, unsubscribe/connection cleanup, or final ordering cannot be proven; evidence is contradictory/lost; host residue/guard accumulates after a schedulable terminal path; retry occurs; or clean terminal precedes every gate. Unschedulable provider/manager/D-state uncertainty stays pending. |
| Redaction and provenance | Complete authority paths/policy/risk are intentionally durable; bounded attributed observations only; argv/stdin/output/env/file contents/raw exceptions excluded. Payload argv is the sole documented ephemeral OS-visibility exception. | Unique markers in every sensitive field; inspect DB/events/traces/logs/exceptions/unit descriptions/helper and payload argv/environ/status/config. Marker may occur only in transient authorized response, fd-0 pipe, and payload cmdline/memory. | Marker leaks elsewhere or provider forges Core identity/terminal facts. |

## 11. Unsupported Claims Are Removed, Not Deferred At Runtime

The candidate contract and backend do **not** claim:

- writable persistent workspace or scratch isolation;
- cumulative bytes written, per-file byte quota, or directory-entry quota;
- a uniform tree-kill result for every resource limit;
- exact cumulative aggregate CPU seconds;
- an aggregate tree-wide FD controller;
- storage I/O bandwidth, latency, or byte-throughput QoS;
- zero transient overshoot of cgroup `memory.max`;
- that the payload cgroup covers the trusted provider's executable memfd,
  output buffers, interpreter baseline, or preparation memory;
- process disappearance at an exact real-time instant after `SIGKILL`, during
  host suspend, or while the kernel holds a task in uninterruptible I/O;
- graceful TERM delivery or a grace period;
- exact distinction between spontaneous signal death and ordinary
  `128+signal` exit status;
- atomic equality between a mutable host path and the pinned object through
  the release instruction;
- immutable or content-attested workspace contents;
- an IPC-free live workspace in the presence of a cooperating same-user host
  writer;
- absolute cgroup task ownership against a cooperating same-uid host process
  with access to delegated `cgroup.procs`;
- arbitrary filesystem types or nested/FUSE/network mount semantics;
- scripts, shebangs, dynamic ELF, loader/RPATH/RUNPATH/`$ORIGIN`, `dlopen` or
  NSS dependency closure;
- transitive code provenance for bytes interpreted or JIT-compiled by the
  selected program;
- safety from Linux kernel vulnerabilities or microarchitectural side channels;
- survival guarantees if the trusted kernel/systemd user manager fails;
- isolation from a malicious same-user provider/Core process or cooperating
  same-user workspace/cgroup actor; or
- durable generated-file output, agent use, remote execution, containers,
  cloud resources, GPU allocation, or a cross-provider compute abstraction.

If review adds any of those as v1 guarantees, this selected backend is
unavailable until a concrete primitive and adversarial qualification prove it.
The implementation must not silently weaken the guarantee to make a test pass.

## 12. Required Core Interaction Classification

Classification is:

1. already supported by a public Core mechanism;
2. properly plugin-local; or
3. a missing cross-plugin/kernel-mediated contract. Every current-v1
   **operational** class-3 row below is one inseparable component of M1, not a
   reusable subsystem. Deferred and conditional non-v1 markers follow the
   table and are not claimed current gaps.

| Interaction | Class | Exact disposition at the Core pin |
| --- | --- | --- |
| Inert exact contract package identity and bounded source inspection | 1 | ADR-117 provides the mechanism; this checkpoint authors no package/schema/digest. |
| Installed/enabled/disabled administrative lifecycle | 1 | ADR-008 and its public lifecycle service provide durable administrative state; state alone neither selects nor authorizes. |
| Exact current activation identity/catalog | 1 | ADR-012 derives current activation for one exact release/manifest/runtime-artifact identity; activation is still inert. |
| Process-local validated runtime contributions | 1 | ADR-016 provides provider/handler contribution validation; no contribution is loaded here. |
| Runtime-artifact staging/revision and exact provider contract sidecar | 1 | ADR-118 provides bounded runtime identity facts, not sandbox/conformance/publisher proof. |
| Multiple installed/active provider possibilities | 1 | ADR-097 permits multiplicity. Mere presence, ordering, or sole candidacy never selects this provider. |
| Generic command admission primitive | 1 | ADR-023 supplies pre-dispatch admission; M1 still needs the computer-specific commands and fixed sequence. |
| Complete scoped-grant JSON, mandatory canonical digest, grant/revoke lifecycle, and snapshot read | 1 | The scoped permission domain/service/port/store and migration 0007 already provide this public substrate. |
| Validated provider descriptor, handler registration, and exact process-local lookup | 1 | Public runtime mechanisms supply these facts. The generic invocation surface/envelope is expressly unused and never exposed to a plugin. |
| Secret/connection resolution | 1 | ADR-074 exists but is unused: v1 rejects secret fields/references and calls no resolver. |
| Linux no-follow path resolution, FD pinning, filesystem/mount checks, and pre-release revalidation | 2 | Provider-local only; Core binds strings/policy and must not attest these OS facts. |
| Executable snapshot, seals, static-ELF/dependency inspection, and exact-byte launch | 2 | Provider-local selected-Debian behavior with no temporary/path-search fallback. |
| Namespace/mount/Landlock/seccomp/cgroup/rlimit construction and readiness readback | 2 | Properly provider-local, but the selected systemd scope attachment fails the ledger; no shared compute abstraction or runnable backend results. |
| Spawn, stdin/output bounds, monotonic timeout, all-scope termination, crash backstop, and residue cleanup | 2 | Properly provider-local conditional mechanics; they are unreachable until a safe attachment backend is selected. |
| Mapping the one owning cancellation signal to the exact scope/pidfd | 2 | Properly provider-local conditional termination mechanics; no cancel registry, PID API, or reusable service. |
| Bounded/redacted provider OS observations | 2 | Provider authors only attributed typed observations; it cannot author Core identity, terminal truth, or `outcome_unknown`. |
| Dedicated grant/revoke/invoke commands and fixed effect ordering | 3 | M1 component: trusted CLI/caller/origin, derived scope, intent-before-handler, and no generic invocation surface. |
| Computer-specific scope schema, grant derivation, exact equality, and path/policy binding | 3 | M1 component: the generic scoped-grant substrate has no computer semantics. This adds no registry or opaque resource id. |
| Explicit provider selection and exact caller/source/sidecar/current-runtime/policy/authority intersection | 3 | M1 component deliberately left to a concrete operation by ADR-097/118. No default/fallback. |
| Owning-surface cancellation identity, lifetime, and revocation edge | 3 | M1 component delivering one operation-affine signal; not a cancellation subsystem. |
| Pre-effect intent plus crash-honest at-most-one terminal execution fact | 3 | M1 component; generic post-effect trace is insufficient and an intent-only crash prefix is possible. |
| Closed provider result validation and host-authored public response | 3 | M1 component; only Core can combine identities with observations or report live commit/readback uncertainty. |
There is exactly one current missing cross-plugin/kernel-mediated contract:
M1, specified above with exact consumer, provider, authority, lifetime,
revocation, failure, and provenance.

At this historical checkpoint, three non-v1 boundary markers were intentionally
not classified as current required interactions or claimed Core gaps: the
agent-to-computer role (ADR-116 remains model-only), artifact materialization/
provenance (a workspace path is never durable output), and conditional hostile
provider-plugin out-of-process containment. The later decision makes the first
two independent Day 1 computer-capable product gates without hiding either in
M1; the third remains conditional on the provider trust model.

Backend release qualification and the reviewed distribution receipt are
provider/deployment evidence outside Core's public mechanisms. ADR-117/118
digests remain identity/drift controls and must not be promoted to publisher
authentication.

## 13. Threat Model

### Overview

This repository currently contains design records only. The planned privileged
surface is a trusted same-user provider that converts one admitted operation
into one hostile local process-tree attempt. The assets are all host files and
devices outside the explicit workspace, credentials and IPC endpoints, network
reachability, other processes, Core/plugin state, system availability, and the
integrity of authority/provenance records.

The primary security invariant is: a released payload can produce at most the
declared read-only, no-network, quota-constrained effect represented by the
complete admitted scope, subject only to the explicit live-workspace/same-user
and trusted-TCB exclusions, and a terminal result cannot claim stronger
isolation or cleaner cleanup than the provider actually observed.

The selected backend cannot currently establish the process-tree boundary
needed before release. Its systemd attachment race can move an unrelated
same-uid process into the would-be scope, where later quota or kill policy could
affect it. The threat model therefore yields backend unavailability, not a
residual-risk acceptance.

### Threat Model, Trust Boundaries, And Assumptions

Actors and input ownership:

- **Operator/owning CLI:** trusted to choose provider and path-based scope, but
  can make mistakes. Explicit selection is not evidence that the backend works.
- **Core/M1:** trusted to bind caller/provider/contract/runtime/scope, record
  intent/terminal facts, and expose only the owning cancellation edge.
- **Local provider, static preflight helper, launcher, and trampoline:**
  reviewed first-party, same-user trusted computing base. A malicious provider
  component is outside the selected model unless the conditional deployment
  boundary is implemented.
- **Executable, argv, stdin, workspace names/content, and descendants:**
  untrusted and deliberately adversarial.
- **Linux kernel, systemd user manager, and qualified Debian packages:** trusted
  enforcement base. A kernel/manager escape is outside containment assumptions
  but is a critical vulnerability.
- **Other same-user host processes:** not a tenant boundary. They can mutate a
  live user-owned workspace, add a cooperating FIFO after the sample, and—if
  the exact user-manager delegation is writable to that uid—move a sandbox task
  through host-side `cgroup.procs`. The design still proves the payload has no
  cgroupfs/FD with which to migrate itself and qualifies exact Debian
  permissions, but it does not claim VM-like isolation or absolute task
  ownership against an already-compromised or cooperating user session.
- **Other local uids:** not trusted to mutate the workspace. The bounded walk
  rejects any traversed entry owned by another uid and any non-symlink entry
  writable through group/other/nonowner ACL authority. A process of any uid can
  squat the abstract admission address and cause fail-closed denial of service,
  but that grants no operation authority.

Trust boundaries are:

1. owning CLI selection to M1 admission;
2. durable complete scope to current-operation exact snapshot;
3. Core binding to provider-local path interpretation;
4. provider process to systemd scope/cgroup manager;
5. provider/launcher to Bubblewrap namespace construction;
6. trusted trampoline to untrusted sealed ELF release;
7. untrusted payload to kernel-enforced filesystem/network/IPC/process/resource
   boundaries;
8. payload streams to bounded provider result;
9. provider observations to Core-attributed terminal provenance; and
10. owning cancellation/crash to descendant termination and cleanup.

Assumptions and exclusions:

- Core and the reviewed provider run under the user's account and are not
  already malicious.
- The exact qualified Debian/kernel/systemd/bwrap/trampoline/seccomp release is
  admitted by a deployment trust decision outside plugin ids and ADR digests.
- The workspace is live read-only input, not an immutable snapshot. Its content
  may change and is never durably attested. A same-user cooperating writer is
  an explicit communication exclusion, not a containment success.
- A cooperating same-uid host process performing an externally authorized
  cgroup migration is likewise excluded. Qualification must separately prove
  an unassisted payload cannot see or write cgroup controls; any public process
  tree claim is scoped to absence of that host collaborator.
- A provider process externally stopped or deadlocked at any phase necessarily
  retains its bounded trusted memory, FDs, buffers, address lock, and any unit
  reference until resumed or terminated. No finite cleanup of an unschedulable
  trusted process is claimed. Before release no payload can start; afterward
  the independent scope timer owns whole-cgroup kill initiation in the in-scope
  model without a cooperating same-uid host migrator. Emptiness is observed or
  pending, and unit metadata may remain referenced while the provider is
  stopped.
- Static ELF startup avoids a filesystem loader/dependency closure. The payload
  remains untrusted and may interpret input internally; initial executable
  identity is not transitive code provenance.
- No secrets are intentionally placed in request fields or the workspace.
- No procfs is mounted inside the sandbox. The trusted provider's host procfs
  inspection is provider-local and never becomes payload authority.
- A non-piped host core pattern and hard zero core limit are qualified. The
  trusted kernel and systemd user manager, including RuntimeMax processing, are
  assumed functioning; their failure is not mislabeled as payload containment.
- Namespace isolation is not a VM and does not address microarchitectural side
  channels or unknown kernel vulnerabilities.

### Attack Surface, Mitigations, And Attacker Stories

| Attacker story | Required mitigation and test |
| --- | --- |
| Replace a selected path after authorization or inspection | Path strings authorize provider resolution; `openat2` and FD binds pin the actually used objects; sealed bytes fix the executable; a final sampled check detects but does not claim to atomically exclude later same-user replacement. |
| Use an idmapped ext4 source to disguise the real writer | Before owner/ACL inference, the provider's bounded user/mount-namespace helper FD-clones each pinned source and requires privileged `statmount` to report no `MOUNT_ATTR_IDMAP`; the trampoline repeats the check on final binds. A positive idmapped fixture must be rejected. |
| Supply shell metacharacters or a shebang | Argv stays a vector; no shell/path lookup; scripts/shebangs and dynamic loaders are rejected. Metacharacters remain argument bytes. |
| Traverse from workspace through symlink, magic link, nested mount, later host submount, or proc FD path | No-follow root open, exact FD bind, nested-mount rejection, recursive private propagation, no proc mount, private read-only root, Landlock, and adversarial replacement/submount tests. |
| Modify host files through workspace, temp, device, hardlink, xattr, or lock | No writable ordinary mount/scratch, recursive read-only attributes, Landlock rights, zero file-size limit, syscall denials, and lock/lease/ioctl tests. |
| Cooperating host writer inserts a live FIFO | Explicitly outside the same-user boundary; pre-release special files reject, but post-sample collusion is documented and must never be advertised as IPC-free. |
| Exfiltrate via internet, loopback, DNS, netlink, or a Unix socket inside workspace | Network namespace plus all socket creation denied, inherited socket census, Landlock abstract-socket scope, and explicit pathname-socket test. |
| Launcher exits during systemd's pidfd-verify-to-numeric-cgroup-attach window | No mitigation exists in the selected candidate. The pidfd does not reserve the numeric PID; later readback is detection after collateral movement. This is the known P0 that makes the backend unavailable before runner implementation. |
| Escape lifecycle with double fork, setsid, stop, or cgroup migration after a safe attach | Conditional downstream requirements are PID-namespace reaping, trampoline self-pidfd proof, hidden cgroup FS, namespace syscall denial, immediate all-group SIGKILL initiation, and an observed empty-cgroup terminal gate. They do not compensate for the failed initial attachment. |
| A cooperating same-uid host process moves a task through delegated `cgroup.procs` | Explicitly outside the same-user boundary. Qualification records exact Debian user-manager cgroup permissions, proves an unassisted payload has no cgroup path/FD or migration syscall route, exercises a cooperating-host fixture, and scopes every tree-ownership claim accordingly. |
| Reach host IPC/device/TTY/tracing interfaces | IPC/network namespaces, no shm/mqueue/dev/PTY mounts, close FDs, Landlock signal scope, seccomp denial of keyring/ptrace/process-vm/BPF/perf/io_uring/device controls. |
| Exhaust memory, tasks, FDs, CPU, output buffer, or trusted provider memory | cgroup memory/swap/tasks/CPU bandwidth; per-process NOFILE; zero writes; bounded drains; single-flight and structural provider-allocation caps; honest exclusions for provider baseline and storage QoS. |
| Crash to a host core handler and leak memory | Non-piped `core_pattern`, hard `RLIMIT_CORE=0`, limit-raising denial, marker-bearing crash fixtures, and coredump/journal/storage inspection. |
| Provider dies or stops and leaves payload running | If safe initial attachment existed, the five-second pre-Bubblewrap launcher barrier, explicitly partial parent-death edges, PID namespace, immutable `R-5s` RuntimeMax, private-bus reference revocation, crash/stop injection, and no-replay rule would apply. They remain conditional and do not authorize this backend. |
| Bubblewrap or trampoline bytes are presented as payload output | Reserved fd 3/4 pipes must remain empty throughout trusted setup and are swapped to stdio only at final exec; helper streams remain separate and bounded; forced pre-exec writes, late diagnostics, and exec failure are provenance tests. |
| Provider forges selected identity or clean success | Core authors identities and intent/terminal state; provider supplies attributed observations only; success requires cleanup/readback; M1 validates exact scope. |
| Another plugin gains execution through discovery/default selection | No plugin imports/discovery/invoker; exact owning caller and explicit provider binding; multiplicity never implies selection. |
| Treat an ADR-118 artifact revision as sandbox/publisher proof | Separate out-of-band release qualification and trust receipt; runtime identity is recorded but never substitutes for backend evidence. |

### Severity Calibration

- **Critical:** payload reads/writes arbitrary host credentials or devices;
  bypasses network denial to exfiltrate; escapes the PID/cgroup boundary; gains
  host process control; a PID-reuse race attaches an unrelated host process to
  quota/kill policy; or a forged operation bypasses exact scoped authority.
- **High:** path race executes bytes different from the inspected sealed
  object; RuntimeMax fails to initiate whole-cgroup SIGKILL while the trusted
  manager functions, or a schedulable descendant remains while cleanup reports
  success; memory/task controls are absent while readiness reports
  available; a core handler captures payload memory; or terminal provenance
  claims clean success despite incomplete cleanup.
- **Medium:** bounded sensitive request/output content enters durable logs; a
  per-process limit is mislabeled aggregate; cleanup leaks bounded scopes/FDs
  without payload survival; or a pre-spawn error exposes provider path metadata
  outside authorized inspection.
- **Low:** bounded non-secret diagnostics differ from the design or readiness
  is overly conservative without creating a weaker execution path.

A malicious same-user provider/Core process, a user deliberately attacking
their own kernel, and microarchitectural leakage remain outside this slice. They
must not be used to downgrade defects that violate an in-scope payload boundary.

## 14. Acceptance Matrix

### 14.1 This design checkpoint

| Requirement | Checkpoint result |
| --- | --- |
| Core remains read-only at exact pin | Pass; pin is also retained in `CORE_PIN`. |
| No Core modification or ADR allocation | Pass. |
| Host/provider ownership contradiction removed | Pass; Core binds strings/policy, provider owns every OS verification/effect. |
| Durable resource identity resolved | Pass; complete explicit path/policy JSON, no opaque ids or registry. |
| G1/G2/G4 consolidated and G3 narrowed | Pass; one M1 plus owning-surface signal. |
| Exactly one OS/backend selected | Pass as selection discipline; the sole Debian 13/trixie amd64 composite is now rejected/unavailable. |
| Atomic process-to-cgroup attachment | **Fail:** systemd v257 validates the pidfd and then attaches its numeric PID; no no-reuse invariant spans that window. |
| Every backend guarantee has primitive/test/fail-closed condition | Pass as fail-closed analysis; the failed attachment primitive makes the whole backend unavailable before runner code. |
| Unsupported guarantees removed | Pass; atomic path equality, graceful/finite kill, storage QoS, dynamic payload, aggregate CPU/FD, same-user collusion, and provider-cgroup claims are explicit non-features. |
| Execution-only scope explicit | Pass; agent and durable-file consumers remain separately blocked. |
| ADR-117 package/schema/digest not frozen | Pass. |
| No runner/manifest/handler/active capability | Pass at this checkpoint. |

### 14.2 Mandatory future spike gates

The first row is a known failure, not pending evidence. All later rows are
conditional requirements for a newly selected design that first replaces the
attachment primitive.

| Priority | Gate | Required evidence | Failure disposition |
| --- | --- | --- | --- |
| P0 | Atomic process-tree attachment | One concrete identity-to-cgroup primitive with no PID-reuse window, or a proven invariant that keeps the exact task identity non-reusable across the entire enforcing operation. systemd v257 `PIDFDs=ah` does not meet this requirement. | **Known failure: selected backend rejected; runner forbidden.** |
| P0 | Reference image/TCB | Reproducible fully updated Debian 13 amd64 VM manifest with exact package/binary/loader/library/static-preflight-helper/Python-D-Bus/kernel/LSM/filesystem/core-handler facts. | Backend unavailable. |
| P0 | Release trust | Reviewed source/build receipt for provider trampoline/filter and exact Debian package lineage. | Do not run payload. |
| P0 | Readiness probes after safe attachment exists | Provider initial user/PID/net/mount/cgroup namespace receipt and full maps; immutable RuntimeMax plus zero randomized extra; operation-private unit reference/disconnect revocation; helper/sandbox userns and mount-namespace ownership; each payload namespace; mount_setattr/statmount readback; exact v0.11.0 bind-fd/fd3-5 behavior with helper/monitor/PID1 closure and trampoline self-pidfd handoff; memfd fixed launch; Landlock rule-FD association; pre-parse seccomp; core-dump/controller gates. | Backend unavailable. |
| P0 | Executable/path races | Source execute policy, every path race, raw-memfd/alternate-object exec denial, fixed bind/digest/seal equality, and honest sampled-path semantics pass. | Backend unavailable. |
| P0 | Filesystem/workspace | Exact no-proc mount view; provider-helper FD-clone rejection of a positive idmapped-ext4 fixture before owner inference; trampoline idmap recheck; private root and recursively private/attributed workspace; post-release mount/FUSE/automount propagation denial; no outside read/write or other-uid-writable entry; no nested/non-ext4 scope; special-file rejection and documented same-user channel. | Backend unavailable. |
| P0 | Network/IPC/device/PTY/FD/env | Every prohibited channel is absent/denied; all sandbox PID FD tables and exact helper/payload environments pass marker tests. | Backend unavailable. |
| P0 | Process/crash/cleanup after safe attachment exists | Fork/setsid/stop/crash/deadlock/manager matrix, pre-Bubblewrap launcher barrier, exact command-pidfd proof, pre-start manager subscription, exact-owned private-bus unit reference with disconnect auto-revocation, referenced final cgroup readback, Unref/UnitRemoved/absence proof, and 1,000-cycle census yield no false success or accumulating residue; stopped-provider and D-state unit emptiness remains pending after required kill initiation. | Backend unavailable. |
| P0 | Memory/tasks/CPU/FD | Actual cgroup/rlimit values and honest behaviors match candidate semantics; no stronger label is returned. | Backend unavailable or semantics revised before package work. |
| P0 | Single flight/overhead | Fixed host-context gate and abstract bind precede input-sized allocation; cross-process and split-namespace races admit one eligible owner; owner death leaves no stale bind; 1-MiB/256-entry mountinfo and 1-MiB/32-inode helper-tmpfs caps reject mount bombs before clone; fixed scope collision fails; every structural allocation owner stays capped. | Backend unavailable. |
| P0 | Timeout/cancel/output/status | Total-preparation timer, five-second pre-Bubblewrap launcher barrier, immutable start-time `RuntimeMax=R-5s`, zero randomized extra, verified active-enter/expiry no later than the entry deadline, no live property update, immediate-kill races, stdin-EOF distinction, reserved-output/helper-stream provenance, bounded concurrent drains, and shell-encoded-status ambiguity are idempotent and honest. | Backend unavailable. |
| P0 | Core dump/redaction | Marker crashes create no coredump/journal/storage capture; only explicit scope/policy is durable; payload argv exception is exactly documented. | Backend unavailable. |
| P0 | Execution-only | No artifact id/manifest/materialization, workspace write, agent callback, generic invoker, or result conversion exists. | Reject design/implementation. |
| P1 | Diagnostics | Unavailable/pre-spawn/terminal diagnostics are bounded, stable, attributable, and contain no raw exception text. | Not release-qualified. |
| P1 | Repeatability | Independent clean-VM runs produce the same availability decision and no flaky isolation pass. | Not release-qualified. |

The current matrix cannot pass because its first gate has no primitive. A later
replacement design passing every row would establish only provider-local
backend feasibility; it still could not activate a production capability.

## 15. Delivery Order And Stop Point

The order is now:

1. **Completed here:** initialize this plugin repository, retain the Core pin,
   revise the design, evaluate exactly one backend, and reject it on a known
   fail-closed process-attachment gap.
2. **Next only with new direction:** perform a design-only selection pass for
   exactly one replacement Debian attachment/backend primitive. Do not treat a
   transient service, direct delegated cgroup, or `CLONE_INTO_CGROUP` as an
   implicit fallback; each would change the selected composition and needs its
   own complete primitive/test map.
3. Review that replacement boundary before implementing probes or a test-only
   runner/trampoline harness. Do not create Core integration or a production
   manifest.
4. Only after the replacement passes the complete qualification ledger may M1
   be submitted as one contract-boundary review.
5. Only after that review may an inert ADR-117 package be authored and its
   schemas/digests frozen.
6. Production implementation/activation would additionally require M1 in
   Core, exact package/runtime intersection, distribution trust, all P0 gates,
   and an explicit activation review.

Agent use additionally requires the deferred bound agent role. Durable
generated-file use additionally requires an artifact materialization and
provenance contract. Production execution activation, if it ever occurs, would
authorize neither one automatically.

This checkpoint intentionally stops before step 2. The repository contains no
runner spike.

## 16. Go / No-Go

**GO** for the revised, fail-closed design record and backend-selection result.

**NO-GO** for implementing the runner spike on the selected Debian
13/trixie/systemd-scope composite. Its pidfd-to-numeric-cgroup attachment race
is a known failed mandatory primitive, so the backend is unavailable now.

**NO-GO** for silently substituting another attachment mechanism. A replacement
requires a new exactly-one-backend design and review before implementation.

**NO-GO** for Core changes, ADR allocation, ADR-117 package freeze, provider
registration, an active production capability, generic invocation, agent use,
or durable generated-file output.

The production boundary remains closed until M1 is reviewed as one operation
membrane. Backend evidence is necessary, but it cannot authorize that contract
or activation by itself.
