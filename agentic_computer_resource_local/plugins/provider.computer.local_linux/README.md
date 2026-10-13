# Local Linux computer: R&D candidate

This separate plugin implements the existing critical
`computer.execute.trusted_host.posix_argv.v1` contract as the current Linux
user. It is trusted-host execution with `containment=none`, not a sandbox.
It imports no macOS provider and supplies no cross-platform fallback.

| Identity | Value |
| --- | --- |
| Plugin | `ai.branespace.provider.computer.local_linux` (`0.1.0`) |
| Provider | `ai.branespace.provider.computer.local_linux.current_user` |
| Logical resource | `local_linux.current_user` |

The current registration gate is deliberately limited to the observed R&D
container envelope: Linux `7.0.12-linuxkit`, kernel build
`#1 SMP PREEMPT Thu Aug 27 14:02:21 UTC 2026`, `aarch64`; non-debug,
GIL-enabled CPython `3.14.7`, build `main / Sep 19 2026 01:05:36`, ABI
`cpython-314-aarch64-linux-gnu`, and the exact checked POSIX launcher source.
Other runtimes fail closed before contributing a handler. Passing these
container tests does not qualify a Linux desktop, another kernel, architecture,
interpreter, or production release. Expanding this envelope requires explicit
native evidence and a source change; there is no runtime override setting.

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
currently `/usr/bin/dash` in the observed envelope. Root ownership, ordinary
Linux permission bits, every route identity, and bounded executable bytes are
checked before and after observation. Executing a later absolute path is not
an atomic executable snapshot and is not protection against host compromise.
No request-time shell or PATH substitution is performed.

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
