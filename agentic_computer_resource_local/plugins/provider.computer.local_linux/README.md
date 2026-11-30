# Local Linux computer: R&D candidate

This separate plugin implements the existing critical
`computer.execute.trusted_host.posix_argv.v1` contract as the current Linux
user. It is trusted-host execution with `containment=none`, not a sandbox.
It imports no macOS provider and supplies no cross-platform fallback.

| Identity | Value |
| --- | --- |
| Plugin | `ai.branespace.provider.computer.local_linux` (`0.2.3`) |
| Provider | `ai.branespace.provider.computer.local_linux.current_user` |
| Logical resource | `local_linux.current_user` |

The application’s verified Linux x86-64 and ARM64 CPython executables are
eligible on a Linux host with the required process facilities. Registration
checks the non-debug, GIL-enabled GNU CPython 3.14 ABI and executable digest,
the exact private POSIX launcher, an ordinary current principal, and the
kernel’s exact-PID wait operations. Signal zero checks the current PID and,
when it can be addressed individually, the group bearing that PID. That group
may be absent until a new session is created. The provider also observes
immediate EOF on a private nonblocking pipe using the launch selector.
Registration starts no process.

The launcher instruments CPython’s error pipe and adopts the exact child PID.
Its Python function, signature and native fork/exec implementation must remain
compatible for the provider to distinguish a failed launch from an uncertain
operation. The executable digests identify the qualified native implementation.
A different interpreter requires independent native conformance.

The packaged path reads no distribution identifier. Core and the provider still
measure the full running kernel release, build, architecture, principal and
system shell when resolving a resource. A change requires a fresh binding
and approval. Real execution, termination and cancellation are verified in
the native owner suite on each tested system.

The portable CPython 3.14.8 ARM64 executable used with Debian 13 on LinuxKit is
also recognized by its measured digest. The earlier portable CPython 3.14.7
record identifies only the non-debug GIL-enabled ARM64 build
`main / Sep 19 2026 01:05:36` on `7.0.12-linuxkit` build
`#1 SMP PREEMPT Thu Aug 27 14:02:21 UTC 2026`. That legacy pairing remains
available under the same passive checks. It is separate from the packaged
interpreter delivered with Branespace 0.1.0.

On 2026-11-30, both native Ubuntu 24.04 runners used their architecture's
application-selected Python, glibc 2.39, kernel `7.0.0-1020-azure` and an
installed Core wheel. All 41 owner tests passed on each host with zero skips.
They exercised actual staged-provider supervision, exact child completion,
cancellation and no replay. A separate regression changed the observed kernel
release and build and checked that Core refused the old binding. An actual
kernel upgrade across a reboot remains a separate installed-system check.
[x86-64 rehearsal](https://github.com/branespaceai/branespace/actions/runs/46443909801/job/141936027816)
and [ARM64 rehearsal](https://github.com/branespaceai/branespace/actions/runs/46443909801/job/141936028286).

Version `0.2.1` passed all 43 Linux owner tests with the same provider and
test bytes on six host/kernel combinations. The Canonical Ubuntu Desktop
24.04.5.1 live image ran GNOME on x86-64 with `7.0.0-31-generic`; the two
Ubuntu Azure hosts used `7.0.0-1020-azure`. CentOS Stream 10 booted its signed
`6.12.0-284.el10` kernel on x86-64 and aarch64 and the later signed
`6.12.0-289.el10` kernel on aarch64. Each run used the packaged interpreter,
an installed Core wheel and an ordinary user, with zero skips. Both real EL
kernel builds produced fresh matching host and provider facts. Within each
run, the controlled stale-binding test separately varied only the previously
sealed kernel release or build and verified rejection.
[Ubuntu Desktop](https://github.com/branespaceai/branespace/actions/runs/46447286875),
[CentOS x86-64](https://github.com/branespaceai/branespace/actions/runs/46447286974),
and [both Ubuntu Azure hosts](https://github.com/branespaceai/branespace/actions/runs/46447202652).

On 2026-10-15 the portable CPython 3.14.8 and LinuxKit 7.0.14 pair passed 27 focused tests with zero skips against the
installed Core `b2264f457591d18ecd8b5e16bb197432b5da4780` and portable Python
3.14.8 in Debian 13, as uid/gid 65534 with external networking disconnected.
Coverage included source admission/principal/shell regressions, real literal
argv and binary streams, sealed environment/EOF stdin, deadline/output limits,
pre-cancellation, launch failure, competing-reaper uncertainty, exact staged
Core supervision, operation-affine cancellation and parent/worker death.
The private CPython launcher implementation still matched. This is R&D
conformance evidence; the macOS release verifier and Linux qualification were
not run. Diagnostics remain under
`/private/tmp/branespace-linux-provider-20261015` on the development machine.

The provider independently reads bounded `/proc/thread-self/status` and the
current thread's user-namespace identity, cross-checks real/effective/saved IDs
and groups through syscalls, and refuses root, differing filesystem IDs or
active inherited, permitted, effective, or ambient capabilities. The capability
bounding set and NoNewPrivs are retained as principal facts. This check creates
no privilege restriction: an approved child still has the account's ambient
opportunities, and may cause effects that outlive execution. Core independently
proves its host/principal binding and supplies each operation's exact authority.

Resource discovery follows the fixed `/bin/sh` system path through at most 16
symlinks and 128 components. It advertises the exact resolved executable,
observed as `/usr/bin/dash` on Ubuntu and Debian and `/usr/bin/bash` on CentOS.
Root ownership, ordinary
Linux permission bits, every route identity, and bounded executable bytes are
checked before and after observation. Executing a later absolute path is not
an atomic executable snapshot and is not protection against host compromise.
No request-time shell or PATH substitution is performed.

Version `0.1.2` corrects false shell revision changes caused by unrelated entries
in a parent directory. The advertised revision retains every directory's device,
inode, mode and owner, plus complete symlink/executable identity and executable
bytes. Directory size, link count and timestamps are excluded from that revision
because they also describe unrelated children. Full before/after observations
still reject concurrent route changes; real executable, symlink, ownership,
permission or directory replacement still invalidates the resource. Core's exact
mounted-declaration and permission checks are unchanged. The revised plugin must
be installed and activated normally; an existing loaded release is not patched.

The correction passed 34 focused tests without skips on the second native pair
above, including seven new shell-identity tests. A controlled installed Firefox
comparison reproduced the first-turn rejection with `0.1.1`; normally activated
`0.1.2` completed fresh onboarding and four explicit conversations across
background handoff, Stop/Resume and a test-user service-manager restart. Browser
bindings and unsent drafts survived without automatic message replay. The exact
filesystem trigger in the earlier intermittent incident remains unobserved.
Private R&D evidence is under
`/private/tmp/branespace-linux-shell-identity-20261015` on the development machine.
This does not qualify a release or widen the native admission envelope.

One attempt uses literal argv, an explicit cwd, a closed environment, EOF stdin,
bounded binary streams, and one exact direct child. Error-pipe evidence separates
known launch failure from uncertainty. Cancellation/deadline signals and
`waitid`/exact `waitpid` observations preserve custody; uncertain effects are
never retried. Core's dedicated supervisor provides exact staged loading,
operation-affine cancellation, parent-loss handling and current authority.
The private modules separate launch, custody, streams and execution; none is a
forwarding wrapper or shared runtime with another plugin.

The initial slice does not provide artifact acquisition, PTYs, background
sessions, administrator execution, workspace isolation or remote resources.
A user must still select this exact logical resource and grant the required
Core authority; installation, discovery and native tests grant nothing.

Focused tests are under `tests/linux` in the repository root. They distinguish
source-validation tests from native execution and Core-supervisor tests.
The latter require the exact envelope and otherwise skip; a skip is not native
support evidence. The existing macOS release verifier does not qualify Linux.
No compatibility pins, release artifacts, live homes or production activation
are updated by this R&D slice.
